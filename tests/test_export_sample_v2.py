import hashlib
import json
from pathlib import Path
import plistlib
import re
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

from semantic_cleanup.export_sample_v2 import (
    BUNDLE_IDENTIFIER,
    BUNDLE_VERSION,
    DISPLAY_NAME,
    export_verified_sample,
    load_verified_pack,
    render_dictionary_xml,
    render_info_plist,
)
from semantic_cleanup.pipeline_v2 import collect, prepare
from semantic_cleanup.raw_snapshot import create_snapshot, encode
from semantic_cleanup.review_workbench import ReviewSession

EXAMPLES = Path(__file__).resolve().parents[1] / "semantic_cleanup" / "examples-v2"


class ExportSampleV2Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        source = self.root / "source.jsonl"
        rows = [
            {
                "word": "release",
                "translation": "n. 释放；发布\nvt. 释放；发行",
                "definition": "to let go free\nto publish",
                "phonetic": "ri'li:s",
                "bnc": "1232",
                "frq": "1120",
                "oxford": "1",
                "collins": "5",
                "tag": "cet4 cet6 toefl",
                "exchange": "p:released/i:releasing/3:releases",
            },
            {
                "word": "paleontology",
                "translation": "n. 古生物学",
                "definition": "the study of fossils",
                "phonetic": ".pæliɒn'tɒl\u04d9dʒi",
                "bnc": "0",
                "frq": "22667",
                "tag": "gre",
            },
        ]
        source.write_text("\n".join(encode(r) for r in rows) + "\n", encoding="utf-8")
        self.snapshot = self.root / "snapshot"
        create_snapshot(source, self.snapshot, source_format="jsonl", version="export-test")
        self.requests_dir = self.root / "requests"
        prepare(self.snapshot, self.requests_dir, limit=2)
        reqs = [
            json.loads(ln)
            for ln in (self.requests_dir / "requests.jsonl").read_text(encoding="utf-8").splitlines()
        ]

        responses = []
        for req in reqs:
            word = req["locked_fields"]["word"]
            entry_ids = [r["entry_id"] for r in req["raw_records"]]
            if word == "release":
                fixture = json.loads((EXAMPLES / "release.json").read_text(encoding="utf-8"))
                for s in fixture["senses"]:
                    s["source_entry_ids"] = entry_ids
                fixture["senses"][0]["examples"] = [
                    {"english": "Early release was granted.", "chinese": "提前释放获批。", "origin": "ai_original"}
                ]
                fixture["senses"][3]["collocations"] = [
                    {"phrase": "press release", "chinese": "新闻稿", "origin": "ai_original"}
                ]
                out_obj = {"senses": fixture["senses"], "etymology": None}
            else:
                out_obj = {
                    "senses": [
                        {
                            "sense_id": "n-paleontology",
                            "pos": "n.",
                            "sense_number": 1,
                            "english_definition": "the scientific study of ancient life through fossils",
                            "chinese_definition": "古生物学",
                            "domain": "古生物学",
                            "learning_priority": "specialist",
                            "confidence": 0.96,
                            "source_entry_ids": entry_ids,
                            "examples": [
                                {
                                    "english": "She studied paleontology at university.",
                                    "chinese": "她在大学主修古生物学。",
                                    "origin": "ai_original",
                                }
                            ],
                            "usage_notes": [],
                            "collocations": [
                                {"phrase": "vertebrate paleontology", "chinese": "脊椎动物古生物学", "origin": "ai_original"}
                            ],
                        }
                    ],
                    "etymology": {
                        "parts": [
                            {"part": "paleo-", "kind": "combining_form", "meaning": "古老的"},
                            {"part": "ont-", "kind": "root", "meaning": "存在物、生物"},
                            {"part": "-logy", "kind": "suffix", "meaning": "……学"},
                        ],
                        "summary": "paleo-（古老的）+ ont-（生物）+ -logy（学科）→ 研究古代生物化石的学科。",
                        "origin": "ai_original",
                    },
                }
            responses.append(encode({"custom_id": req["custom_id"], "output": out_obj}))

        resp_path = self.root / "responses.jsonl"
        resp_path.write_text("\n".join(responses) + "\n", encoding="utf-8")
        self.review_dir = self.root / "review"
        collect(
            self.snapshot,
            self.requests_dir,
            resp_path,
            self.review_dir,
            generator="offline-fixture-not-model-call",
            generator_version="1",
        )

    def _approve_all_and_signoff(self):
        session = ReviewSession(self.review_dir)
        for item in session.items:
            session.record_decision(item["custom_id"], decision="approved", reviewer="shixiang")
        session.generate_batch_signoff(reviewer="shixiang", min_pass_rate=0.95, min_reviewed=len(session.items))

    def test_unsigned_unreviewed_rejected_and_tampered_packs_blocked(self):
        # 1. Missing batch_signoff.json
        with self.assertRaises(FileNotFoundError):
            load_verified_pack(self.review_dir)

        # 2. Only 1 of 2 reviewed -> unreviewed needs_review blocks export
        session = ReviewSession(self.review_dir)
        session.record_decision(session.items[0]["custom_id"], decision="approved", reviewer="shixiang")
        session.generate_batch_signoff(reviewer="shixiang", min_pass_rate=0.95, min_reviewed=1)
        with self.assertRaises(ValueError):
            load_verified_pack(self.review_dir)

        # 3. Rejected entry blocks gate and export
        session.record_decision(session.items[1]["custom_id"], decision="rejected", reviewer="shixiang")
        session.generate_batch_signoff(reviewer="shixiang", min_pass_rate=0.95, min_reviewed=2)
        with self.assertRaises(ValueError):
            load_verified_pack(self.review_dir)

        # 4. Approve all, then tamper signoff -> refused
        session.record_decision(session.items[1]["custom_id"], decision="approved", reviewer="shixiang")
        session.generate_batch_signoff(reviewer="shixiang", min_pass_rate=0.95, min_reviewed=2)
        signoff_path = self.review_dir / "batch_signoff.json"
        data = json.loads(signoff_path.read_text(encoding="utf-8"))
        data["reviewer"] = "forged"
        signoff_path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(ValueError):
            load_verified_pack(self.review_dir)

    def test_xml_plist_wellformed_isolated_and_trademark_free(self):
        self._approve_all_and_signoff()
        items, _, signoff = load_verified_pack(self.review_dir)

        xml_text = render_dictionary_xml(items, signoff)
        plist_text = render_info_plist()

        xml_file = self.root / "sample.xml"
        plist_file = self.root / "Info.plist"
        xml_file.write_text(xml_text, encoding="utf-8")
        plist_file.write_text(plist_text, encoding="utf-8")

        # Cross-platform XML well-formedness & structure check (always runs on Linux/macOS)
        tree = ET.parse(xml_file)
        self.assertTrue(tree.getroot().tag.endswith("dictionary"))
        if shutil.which("xmllint"):
            subprocess.run(["xmllint", "--noout", str(xml_file)], check=True, capture_output=True)

        # Cross-platform Plist parsing & bundle isolation check (always runs on Linux/macOS)
        plist_data = plistlib.loads(plist_text.encode("utf-8"))
        self.assertEqual(plist_data["CFBundleIdentifier"], BUNDLE_IDENTIFIER)
        self.assertEqual(plist_data["CFBundleDisplayName"], DISPLAY_NAME)
        self.assertEqual(plist_data["CFBundleShortVersionString"], BUNDLE_VERSION)
        self.assertNotEqual(plist_data["CFBundleIdentifier"], "com.ecdict.dictionary.concise-english-chinese")
        if shutil.which("plutil"):
            subprocess.run(["plutil", "-lint", str(plist_file)], check=True, capture_output=True)

        # Licensing, BNC/frq separation, etymology/collocation/example rendering
        self.assertIn("Copyright (c) 2017 Linwei", xml_text)
        self.assertIn("MIT License", xml_text)
        self.assertIn("Princeton WordNet", xml_text)
        self.assertIn("BNC 1232", xml_text)
        self.assertIn("当代语料 1120", xml_text)
        self.assertIn("核心 3000", xml_text)
        self.assertIn("paleo-", xml_text)
        self.assertIn("press release", xml_text)
        self.assertIn("Early release was granted.", xml_text)
        self.assertIn('d:value="released"', xml_text)

        # Zero COCA, Oxford, 牛津 anywhere in XML or plist
        for forbidden in ("COCA", "Oxford", "牛津"):
            self.assertNotIn(forbidden.lower(), xml_text.lower())
            self.assertNotIn(forbidden.lower(), plist_text.lower())

    def test_sqlite_mdict_html_booklet_and_checksums(self):
        self._approve_all_and_signoff()
        dist = self.root / "dist"
        result = export_verified_sample(self.review_dir, dist, build_macos_dict=False)
        self.assertEqual(result["entry_count"], 2)
        self.assertEqual(result["external_calls"], 0)

        # Verify SQLite entries, inflections, and meta
        db = sqlite3.connect(dist / "ecdict-sample500-v2.2.sqlite")
        try:
            meta = dict(db.execute("SELECT key, value FROM meta").fetchall())
            self.assertEqual(meta["bundle_id"], BUNDLE_IDENTIFIER)
            self.assertEqual(meta["signoff_sha256"], result["signoff_sha256"])
            self.assertEqual(meta["entry_count"], "2")
            rows = db.execute("SELECT word, bnc, frq, has_etymology, collocation_count FROM entries ORDER BY word").fetchall()
            self.assertEqual(rows, [("paleontology", None, 22667, 1, 1), ("release", 1232, 1120, 0, 1)])
            inf = db.execute("SELECT form_lower, word FROM inflections WHERE form_lower = 'released'").fetchall()
            self.assertEqual(inf, [("released", "release")])
        finally:
            db.close()

        # Verify MDict source & CSS + zero trademarks/COCA
        mdx_txt = (dist / "ecdict-sample500-v2.2.mdx.txt").read_text(encoding="utf-8")
        mdx_css = (dist / "ecdict-sample500.css").read_text(encoding="utf-8")
        html_booklet = (dist / "ecdict-sample500-preview.html").read_text(encoding="utf-8")

        self.assertIn("</>\n", mdx_txt)
        self.assertIn("@@@LINK=release\n", mdx_txt)
        self.assertIn("paleontology\n", mdx_txt)
        self.assertIn("paleo-", html_booklet)
        self.assertIn("lookup-panel", html_booklet)

        forbidden_re = re.compile(r"coca|oxford|牛津|apple", re.I)
        for label, text in (("mdx.txt", mdx_txt), ("css", mdx_css), ("preview.html", html_booklet)):
            self.assertIsNone(forbidden_re.search(text), f"forbidden string found in {label}: {forbidden_re.findall(text)}")

        # Cross-platform SHA256SUMS.txt verification via stdlib hashlib (always runs on Linux/macOS)
        sha_lines = (dist / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(sha_lines), 4)
        for line in sha_lines:
            expected_hex, filename = line.split("  ", 1)
            target_file = dist / filename
            self.assertTrue(target_file.is_file(), f"missing checksummed artifact: {filename}")
            actual_hex = hashlib.sha256(target_file.read_bytes()).hexdigest()
            self.assertEqual(actual_hex, expected_hex, f"SHA-256 mismatch for {filename}")
        if shutil.which("shasum"):
            subprocess.run(["shasum", "-a", "256", "-c", "SHA256SUMS.txt"], cwd=dist, check=True, capture_output=True)


if __name__ == "__main__":
    unittest.main()
