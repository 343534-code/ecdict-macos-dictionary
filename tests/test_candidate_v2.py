import json
from pathlib import Path
import tempfile
import unittest

from jsonschema import Draft202012Validator

from semantic_cleanup.candidate_v2 import SCHEMA, assess_candidate, validate_candidate
from semantic_cleanup.raw_snapshot import create_snapshot, verify_snapshot
from semantic_cleanup.schema import SemanticValidationError
from semantic_cleanup.store import SemanticStore


EXAMPLES = Path(__file__).resolve().parents[1] / "semantic_cleanup" / "examples-v2"


def sample(word="release"):
    return json.loads((EXAMPLES / f"{word}.json").read_text(encoding="utf-8"))


class CandidateV2Tests(unittest.TestCase):
    def test_schema_and_examples_are_valid_and_not_production_approved(self):
        Draft202012Validator.check_schema(SCHEMA)
        for word in ("release", "bank", "break"):
            with self.subTest(word=word):
                entry = sample(word)
                self.assertEqual(validate_candidate(entry), entry)
                report = assess_candidate(entry)
                self.assertFalse(report["production_eligible"])
                self.assertIn("design_example_not_production_data", report["review_reasons"])

    def test_confidence_is_required_finite_numeric_and_bounded(self):
        for value in (None, True, "0.9", -0.1, 1.1, float("nan"), float("inf")):
            with self.subTest(value=value):
                entry = sample()
                entry["senses"][0]["confidence"] = value
                with self.assertRaises(SemanticValidationError):
                    validate_candidate(entry)
        entry = sample()
        del entry["senses"][0]["confidence"]
        with self.assertRaises(SemanticValidationError):
            validate_candidate(entry)

    def test_more_than_five_total_senses_go_to_review_without_truncation(self):
        entry = sample()
        for index in (3, 4):
            extra = dict(entry["senses"][0], sense_id=f"extra-{index}", sense_number=index,
                         english_definition=f"a distinct meaning number {index}")
            entry["senses"].append(extra)
        result = assess_candidate(entry)
        self.assertIn("more_than_five_senses", result["review_reasons"])
        self.assertEqual(len(validate_candidate(entry)["senses"]), 6)

    def test_all_pos_require_contiguous_integer_numbering(self):
        for value in (0, 2, True, 1.0):
            entry = sample()
            entry["senses"][2]["sense_number"] = value
            with self.subTest(value=value), self.assertRaises(SemanticValidationError):
                validate_candidate(entry)

    def test_overlong_or_multiple_sentence_english_rejected(self):
        for definition in (" ".join(["word"] * 16), "To go free. To publish something."):
            entry = sample()
            entry["senses"][0]["english_definition"] = definition
            with self.assertRaises(SemanticValidationError):
                validate_candidate(entry)

    def test_duplicate_glosses_and_invalid_separators_rejected(self):
        for text in ("释放；释放", "释放、发布", "释放;发布", "释放；", "English only"):
            entry = sample()
            entry["senses"][0]["chinese_definition"] = text
            with self.subTest(text=text), self.assertRaises(SemanticValidationError):
                validate_candidate(entry)

    def test_unrelated_bank_and_break_senses_remain_separate(self):
        self.assertEqual([s["chinese_definition"] for s in validate_candidate(sample("bank"))["senses"]],
                         ["银行", "河岸"])
        self.assertEqual(len(validate_candidate(sample("break"))["senses"]), 3)

    def test_duplicate_english_and_ids_rejected(self):
        for key in ("sense_id", "english_definition"):
            entry = sample()
            entry["senses"][1][key] = entry["senses"][0][key]
            with self.assertRaises(SemanticValidationError):
                validate_candidate(entry)

    def test_bilingual_example_pairs_and_entry_budget(self):
        entry = sample()
        entry["senses"][0]["examples"] = entry["senses"][3]["examples"]
        with self.assertRaises(SemanticValidationError):
            validate_candidate(entry)
        entry = sample()
        del entry["senses"][3]["examples"][0]["chinese"]
        with self.assertRaises(SemanticValidationError):
            validate_candidate(entry)

    def test_frequency_missingness_and_invalid_types(self):
        self.assertIsNone(validate_candidate(sample())["frequency"]["frq"])
        for value in (-1, 0, True, "100"):
            entry = sample()
            entry["frequency"]["bnc"] = value
            with self.subTest(value=value), self.assertRaises(SemanticValidationError):
                validate_candidate(entry)

    def test_bad_provenance_refs_and_model_claimed_approval_rejected(self):
        entry = sample()
        entry["senses"][0]["source_entry_ids"] = ["a" * 64 + ":1"]
        with self.assertRaises(SemanticValidationError):
            validate_candidate(entry)
        entry = sample()
        entry["review_status"] = "approved"
        with self.assertRaises(SemanticValidationError):
            validate_candidate(entry)

    def test_low_confidence_and_high_confidence_both_need_independent_review(self):
        entry = sample()
        entry["senses"][0]["confidence"] = 0.4
        self.assertIn("low_self_reported_confidence", assess_candidate(entry)["review_reasons"])
        for sense in entry["senses"]:
            sense["confidence"] = 1.0
        self.assertFalse(assess_candidate(entry)["production_eligible"])

    def test_raw_source_binding_to_phase1_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "raw.jsonl"
            source.write_text('{"word":"release","translation":"释放"}\n')
            manifest = create_snapshot(source, root / "snapshot", source_format="jsonl", version="test")
            verify_snapshot(root / "snapshot")
            row = json.loads((root / "snapshot" / "raw_entries.jsonl").read_text())
            entry = sample()
            entry["provenance"].update(source_sha256=manifest["source_sha256"],
                                       raw_entry_ids=[row["entry_id"]], ecdict_version="test")
            for sense in entry["senses"]:
                sense["source_entry_ids"] = [row["entry_id"]]
            report = assess_candidate(entry, raw_entries={row["entry_id"]: row})
            self.assertTrue(report["raw_source_verified"])
            self.assertFalse(report["production_eligible"])
            entry["word"] = "bank"
            with self.assertRaises(SemanticValidationError):
                assess_candidate(entry, raw_entries={row["entry_id"]: row})

    def test_v2_cannot_enter_legacy_store(self):
        with tempfile.TemporaryDirectory() as folder:
            with SemanticStore(Path(folder) / "semantic.sqlite", writable=True) as store:
                with self.assertRaises(SemanticValidationError):
                    store.upsert_many([sample()])
                v21 = sample()
                v21["schema_version"] = "2.1"
                with self.assertRaises(SemanticValidationError):
                    store.upsert_many([v21])
                self.assertIsNone(store.get("release"))

    def test_v21_allows_up_to_two_examples_and_rejects_excess(self):
        entry = sample()
        entry["schema_version"] = "2.1"
        # Two examples across two distinct senses are allowed in v2.1
        entry["senses"][0]["examples"] = [
            {
                "english": "The prisoner won early release.",
                "chinese": "这名囚犯获得了提前释放。",
                "origin": "ai_original",
            }
        ]
        validated = validate_candidate(entry)
        self.assertEqual(validated["schema_version"], "2.1")
        self.assertEqual(assess_candidate(entry)["schema_version"], "2.1")

        # Two examples inside a single sense must still be rejected (maxItems: 1)
        bad_single = sample()
        bad_single["schema_version"] = "2.1"
        bad_single["senses"][3]["examples"].append(entry["senses"][0]["examples"][0])
        with self.assertRaises(SemanticValidationError):
            validate_candidate(bad_single)

        # Three examples across an entry must be rejected in v2.1
        entry["senses"][1]["examples"] = [
            {
                "english": "Read the press release carefully.",
                "chinese": "仔细阅读这份新闻稿。",
                "origin": "ai_original",
            }
        ]
        with self.assertRaises(SemanticValidationError):
            validate_candidate(entry)

    def test_v21_collocations_validation_and_v20_rejection(self):
        entry = sample()
        entry["schema_version"] = "2.1"
        entry["senses"][3]["collocations"] = [
            {"phrase": "press release", "chinese": "新闻稿", "origin": "ai_original"},
            {"phrase": "release a statement", "chinese": "发表声明", "origin": "human_original"},
        ]
        self.assertEqual(len(validate_candidate(entry)["senses"][3]["collocations"]), 2)

        # Empty collocations array is valid
        entry["senses"][0]["collocations"] = []
        validate_candidate(entry)

        # Collocations are rejected on legacy schema_version 2.0
        legacy = sample()
        legacy["senses"][0]["collocations"] = [{"phrase": "early release", "chinese": "提前释放", "origin": "ai_original"}]
        with self.assertRaises(SemanticValidationError):
            validate_candidate(legacy)

        # >3 collocations per sense rejected
        too_many = sample()
        too_many["schema_version"] = "2.1"
        too_many["senses"][0]["collocations"] = [
            {"phrase": f"release term {i}", "chinese": f"搭配{i}", "origin": "ai_original"}
            for i in range(4)
        ]
        with self.assertRaises(SemanticValidationError):
            validate_candidate(too_many)

        # Duplicate phrase, non-Chinese translation, non-English phrase, and unknown field rejected
        bad_cases = [
            [{"phrase": "Press Release", "chinese": "新闻稿", "origin": "ai_original"},
             {"phrase": "press release.", "chinese": "官方新闻稿", "origin": "ai_original"}],
            [{"phrase": "press release", "chinese": "press release", "origin": "ai_original"}],
            [{"phrase": "12345", "chinese": "数字", "origin": "ai_original"}],
            [{"phrase": "press release", "chinese": "新闻稿", "origin": "ai_original", "extra": 1}],
        ]
        for cols in bad_cases:
            bad = sample()
            bad["schema_version"] = "2.1"
            bad["senses"][0]["collocations"] = cols
            with self.subTest(cols=cols), self.assertRaises(SemanticValidationError):
                validate_candidate(bad)

    def test_v22_etymology_valid_null_and_rejections(self):
        # Null etymology on v2.2 is valid (monosyllabic / opaque words)
        entry_null = sample("bank")
        entry_null["schema_version"] = "2.2"
        entry_null["etymology"] = None
        self.assertIsNone(validate_candidate(entry_null)["etymology"])
        report = assess_candidate(entry_null)
        self.assertEqual(report["schema_version"], "2.2")
        self.assertIn("etymology_accuracy", report["review_checks"])
        self.assertEqual(len(report["review_checks"]), 8)

        # Structured transparent etymology on v2.2 is valid
        entry = sample("release")
        entry["schema_version"] = "2.2"
        entry["etymology"] = {
            "parts": [
                {"part": "re-", "kind": "prefix", "meaning": "向后；再次"},
                {"part": "leas", "kind": "root", "meaning": "放松、松开（源自拉丁语 laxare）"},
            ],
            "summary": "re-（向后/松回）+ leas（放松）→ 松开束缚、释放，引申为对外发布。",
            "origin": "ai_original",
        }
        validated = validate_candidate(entry)
        self.assertEqual(len(validated["etymology"]["parts"]), 2)

        # Legacy v2.0 / v2.1 candidates must reject etymology field
        for old_ver in ("2.0", "2.1"):
            legacy = sample()
            legacy["schema_version"] = old_ver
            legacy["etymology"] = None
            with self.subTest(old_ver=old_ver), self.assertRaises(SemanticValidationError):
                validate_candidate(legacy)

        # Legacy store must still reject v2.2
        with tempfile.TemporaryDirectory() as folder:
            with SemanticStore(Path(folder) / "semantic.sqlite", writable=True) as store:
                with self.assertRaises(SemanticValidationError):
                    store.upsert_many([entry])

        # Invalid etymology cases must all be rejected
        bad_etymologies = [
            {"parts": [], "summary": "空构词", "origin": "ai_original"},
            {"parts": [{"part": f"p{i}", "kind": "root", "meaning": "义"} for i in range(7)],
             "summary": "超上限", "origin": "ai_original"},
            {"parts": [{"part": "re-", "kind": "unknown_kind", "meaning": "再"}],
             "summary": "非法类型", "origin": "ai_original"},
            {"parts": [{"part": "---", "kind": "prefix", "meaning": "无字母"}],
             "summary": "非法词缀", "origin": "ai_original"},
            {"parts": [{"part": "re-", "kind": "prefix", "meaning": "back"}],
             "summary": "缺中文词义", "origin": "ai_original"},
            {"parts": [{"part": "re-", "kind": "prefix", "meaning": "再"},
                       {"part": "RE-", "kind": "prefix", "meaning": "重复"}],
             "summary": "重复词缀", "origin": "ai_original"},
            {"parts": [{"part": "re-", "kind": "prefix", "meaning": "再"}],
             "summary": "English summary only", "origin": "ai_original"},
            {"parts": [{"part": "re-", "kind": "prefix", "meaning": "再"}],
             "summary": "中" * 181, "origin": "ai_original"},
            {"parts": [{"part": "re-", "kind": "prefix", "meaning": "再"}],
             "summary": "带额外字段", "origin": "ai_original", "extra": True},
        ]
        for bad_etym in bad_etymologies:
            bad = sample()
            bad["schema_version"] = "2.2"
            bad["etymology"] = bad_etym
            with self.subTest(bad_etym=bad_etym), self.assertRaises(SemanticValidationError):
                validate_candidate(bad)


if __name__ == "__main__":
    unittest.main()
