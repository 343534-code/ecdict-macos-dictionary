import json
from pathlib import Path
import tempfile
import unittest

from semantic_cleanup.pipeline_v2 import INSTRUCTIONS, collect, merge_chunks, metadata, prepare, split_chunks
from semantic_cleanup.raw_snapshot import create_snapshot, encode


class PipelineV2Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        source = self.root / "source.jsonl"
        rows = [
            {"word": "release", "translation": "n. 释放；发布", "phonetic": "ri'li:s",
             "bnc": "1120", "frq": "1232", "tag": "cet4 cet6", "exchange": "p:released/i:releasing"},
            {"word": "bank", "translation": "银行；河岸", "oxford": "1"},
            {"word": "release", "translation": "vt. 释放；发行", "bnc": "1121"},
        ]
        source.write_text("\n".join(encode(r) for r in rows) + "\n", encoding="utf-8")
        self.snapshot = self.root / "snapshot"
        create_snapshot(source, self.snapshot, source_format="jsonl", version="local-test")
        self.bundle = self.root / "requests"
        prepare(self.snapshot, self.bundle, limit=2)
        self.requests = [json.loads(line) for line in (self.bundle / "requests.jsonl").read_text().splitlines()]

    def response(self, index=0):
        request = self.requests[index]
        example = Path(__file__).resolve().parents[1] / "semantic_cleanup" / "examples-v2" / (request["locked_fields"]["word"] + ".json")
        entry = json.loads(example.read_text())
        for sense in entry["senses"]:
            sense["source_entry_ids"] = [r["entry_id"] for r in request["raw_records"]]
        return {"custom_id": request["custom_id"], "output": {"senses": entry["senses"]}}

    def collect_lines(self, lines):
        source = self.root / "responses.jsonl"
        source.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return collect(self.snapshot, self.bundle, source, self.root / "results",
                       generator="offline-fixture-not-model-call", generator_version="1")

    def test_end_to_end_candidates_remain_unapproved_and_metadata_is_locked(self):
        result = self.collect_lines([encode(self.response(0)), encode(self.response(1))])
        self.assertEqual(result["needs_review"], 2)
        self.assertEqual(result["rejected"], 0)
        self.assertEqual(result["missing_responses"], [])
        self.assertEqual(result["production_eligible"], 0)
        row = json.loads((self.root / "results" / "review.jsonl").read_text().splitlines()[0])
        self.assertEqual(row["candidate"]["frequency"]["frq"], 1232)
        self.assertIsNone(row["candidate"]["frequency"]["coca"])
        self.assertTrue(row["assessment"]["raw_source_verified"])
        self.assertIn("duplicate_record_metadata_conflict_first_record_retained", row["assessment"]["review_reasons"])

    def test_nonadjacent_duplicate_words_grouped_in_one_request(self):
        self.assertEqual(len(self.requests), 2)
        self.assertEqual(len(self.requests[0]["raw_records"]), 2)
        self.assertNotEqual(self.requests[0]["custom_id"], self.requests[1]["custom_id"])

    def test_deterministic_request_ids(self):
        target = self.root / "second"
        prepare(self.snapshot, target, limit=2)
        self.assertEqual((self.bundle / "requests.jsonl").read_bytes(), (target / "requests.jsonl").read_bytes())

    def test_bad_line_does_not_drop_later_valid_response(self):
        result = self.collect_lines(["not json", encode(self.response())])
        self.assertEqual(result["rejected"], 1)
        self.assertEqual(result["needs_review"], 1)
        self.assertEqual(len(result["missing_responses"]), 1)

    def test_duplicate_and_unknown_response_ids_rejected(self):
        valid = self.response()
        unknown = self.response(1)
        unknown["custom_id"] = "unknown"
        result = self.collect_lines([encode(valid), encode(valid), encode(unknown)])
        self.assertEqual(result["rejected"], 2)
        self.assertEqual(result["needs_review"], 1)

    def test_model_cannot_supply_frequency_or_provenance(self):
        row = self.response()
        row["output"]["frequency"] = {"bnc": 1}
        result = self.collect_lines([encode(row)])
        self.assertEqual(result["rejected"], 1)
        self.assertEqual(result["needs_review"], 0)

    def test_wrong_sense_source_rejected(self):
        row = self.response()
        row["output"]["senses"][0]["source_entry_ids"] = ["f" * 64 + ":99"]
        self.assertEqual(self.collect_lines([encode(row)])["rejected"], 1)

    def test_tampered_request_bundle_rejected_before_outputs(self):
        with (self.bundle / "requests.jsonl").open("a") as stream:
            stream.write(" ")
        with self.assertRaises(ValueError):
            self.collect_lines([encode(self.response())])
        self.assertFalse((self.root / "results").exists())

    def test_limit_missing_words_and_existing_output(self):
        with self.assertRaises(ValueError):
            prepare(self.snapshot, self.root / "bad", limit=5001)
        with self.assertRaises(ValueError):
            prepare(self.snapshot, self.root / "missing", words=["absent"])
        with self.assertRaises(FileExistsError):
            prepare(self.snapshot, self.bundle, limit=2)

    def test_safe_metadata_conversion_and_no_region_inference(self):
        fixed, notes = metadata({"word": "x", "tags": "中高 cet4", "exchange": "时态: foo, bar",
                                "phonetic": "gə'rɑ:ʒ; 'gærɑ:ʒ", "bnc": "0", "frq": "50"})
        self.assertEqual(fixed["exam_tags"], ["中考", "高考", "CET4"])
        self.assertEqual(fixed["morphology"], [])
        self.assertIn("exchange_requires_review", notes)
        self.assertIsNone(fixed["frequency"]["bnc"])
        self.assertIsNone(fixed["frequency"]["coca"])
        self.assertEqual([p["region"] for p in fixed["pronunciation"]], ["unspecified", "unspecified"])
        self.assertEqual(fixed["pronunciation"][0]["ipa"], "/gəˈrɑːʒ/")

    def test_metadata_v21_fixes_cyrillic_schwa_zero_rank_and_lemma_exchange(self):
        fixed, notes = metadata({
            "word": "building",
            "phonetic": "'bildiŋ; k\u04d9m'pail\u04d9",
            "bnc": "0",
            "frq": 0,
            "exchange": "0:build/1:i/s:buildings",
        })
        self.assertEqual(fixed["pronunciation"][1]["ipa"], "/kəmˈpailə/")
        self.assertNotIn("\u04d9", fixed["pronunciation"][1]["ipa"])
        self.assertIsNone(fixed["frequency"]["bnc"])
        self.assertIsNone(fixed["frequency"]["frq"])
        self.assertEqual(fixed["morphology"], [{"label": "复数", "form": "buildings"}])
        self.assertEqual(notes, [])

        # Truly invalid frequency values and malformed exchange still warn
        _, bad_notes = metadata({
            "word": "bad",
            "bnc": "-5",
            "frq": "abc",
            "exchange": "0:/1:xyz/f:foo",
        })
        self.assertIn("bnc_unavailable_or_invalid", bad_notes)
        self.assertIn("frq_unavailable_or_invalid", bad_notes)
        self.assertIn("exchange_requires_review", bad_notes)

    def test_pipeline_prepares_v22_schema_prompt_and_accepts_etymology(self):
        self.assertEqual(self.requests[0]["locked_fields"]["schema_version"], "2.2")
        self.assertEqual(self.requests[0]["prompt_version"], "semantic-v2-3")
        self.assertIn("etymology", self.requests[0]["output_schema"]["properties"])
        self.assertIn("paleontology", INSTRUCTIONS)
        self.assertIn("folk etymology", INSTRUCTIONS)
        self.assertIn("press release", INSTRUCTIONS)

        # Response 0: v2.2 with 2 examples, collocations, and transparent etymology
        row0 = self.response(0)
        row0["output"]["senses"][0]["examples"] = [
            {"english": "Early release was granted.", "chinese": "提前释放获批。", "origin": "ai_original"}
        ]
        row0["output"]["senses"][3]["collocations"] = [
            {"phrase": "release a product", "chinese": "发布产品", "origin": "ai_original"}
        ]
        row0["output"]["etymology"] = {
            "parts": [
                {"part": "re-", "kind": "prefix", "meaning": "向后；松回"},
                {"part": "leas", "kind": "root", "meaning": "放松"},
            ],
            "summary": "re-（松回）+ leas（放松）→ 松开束缚、释放，引申为发布。",
            "origin": "ai_original",
        }
        # Response 1: v2.2 with explicit null etymology (monosyllabic basic word)
        row1 = self.response(1)
        row1["output"]["etymology"] = None

        result = self.collect_lines([encode(row0), encode(row1)])
        self.assertEqual(result["needs_review"], 2)
        self.assertEqual(result["rejected"], 0)
        self.assertEqual(result["production_eligible"], 0)
        lines = [json.loads(ln) for ln in (self.root / "results" / "review.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(lines[0]["candidate"]["schema_version"], "2.2")
        self.assertEqual(lines[0]["assessment"]["schema_version"], "2.2")
        self.assertEqual(len(lines[0]["candidate"]["etymology"]["parts"]), 2)
        self.assertIsNone(lines[1]["candidate"]["etymology"])

    def test_split_and_merge_chunks_end_to_end(self):
        chunks_dir = self.root / "chunks"
        split_res = split_chunks(self.bundle, chunks_dir, chunk_size=1)
        self.assertEqual(split_res["chunk_count"], 2)
        self.assertEqual(split_res["total_requests"], 2)
        self.assertEqual([c["file"] for c in split_res["chunks"]], ["chunk_01.jsonl", "chunk_02.jsonl"])
        self.assertEqual(split_res["external_calls"], 0)

        resp_dir = self.root / "chunk_responses"
        resp_dir.mkdir()
        (resp_dir / "resp_01.jsonl").write_text(encode(self.response(0)) + "\n", encoding="utf-8")
        (resp_dir / "resp_02.jsonl").write_text(encode(self.response(1)) + "\n", encoding="utf-8")

        merged_file = self.root / "merged_responses.jsonl"
        review_out = self.root / "merged_review"
        merge_res = merge_chunks(
            [resp_dir],
            merged_file,
            snapshot=self.snapshot,
            requests_dir=self.bundle,
            collect_output=review_out,
            generator="offline-fixture-not-model-call",
            generator_version="1",
        )
        self.assertEqual(merge_res["source_file_count"], 2)
        self.assertEqual(merge_res["merged_lines"], 2)
        self.assertEqual(merge_res["collect_result"]["needs_review"], 2)
        self.assertEqual(merge_res["collect_result"]["rejected"], 0)
        self.assertEqual(merge_res["collect_result"]["production_eligible"], 0)


if __name__ == "__main__":
    unittest.main()
