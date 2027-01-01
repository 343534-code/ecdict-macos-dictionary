import json
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from semantic_cleanup.pipeline_v2 import collect, prepare
from semantic_cleanup.raw_snapshot import create_snapshot, encode
from semantic_cleanup.review_workbench import (
    ReviewSession,
    create_workbench_server,
    render_candidate_preview_html,
    verify_batch_signoff,
)


EXAMPLES = Path(__file__).resolve().parents[1] / "semantic_cleanup" / "examples-v2"


class ReviewWorkbenchTests(unittest.TestCase):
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
                "word": "bank",
                "translation": "n. 银行；河岸",
                "definition": "a financial institution\nland along a river",
                "phonetic": "bæŋk",
                "bnc": "406",
                "frq": "663",
                "oxford": "1",
            },
        ]
        source.write_text("\n".join(encode(r) for r in rows) + "\n", encoding="utf-8")
        self.snapshot = self.root / "snapshot"
        create_snapshot(source, self.snapshot, source_format="jsonl", version="workbench-test")
        self.requests_dir = self.root / "requests"
        prepare(self.snapshot, self.requests_dir, limit=2)
        reqs = [json.loads(ln) for ln in (self.requests_dir / "requests.jsonl").read_text(encoding="utf-8").splitlines()]

        responses = []
        for req in reqs:
            word = req["locked_fields"]["word"]
            fixture = json.loads((EXAMPLES / f"{word}.json").read_text(encoding="utf-8"))
            for sense in fixture["senses"]:
                sense["source_entry_ids"] = [r["entry_id"] for r in req["raw_records"]]
            if word == "release":
                fixture["senses"][0]["examples"] = [
                    {"english": "The prisoner won early release.", "chinese": "囚犯获得提前释放。", "origin": "ai_original"}
                ]
                fixture["senses"][3]["collocations"] = [
                    {"phrase": "press release", "chinese": "新闻稿", "origin": "ai_original"}
                ]
                out_obj = {
                    "senses": fixture["senses"],
                    "etymology": {
                        "parts": [
                            {"part": "re-", "kind": "prefix", "meaning": "向后；松回"},
                            {"part": "leas", "kind": "root", "meaning": "放松"},
                        ],
                        "summary": "re-（松回）+ leas（放松）→ 释放，引申为发布。",
                        "origin": "ai_original",
                    },
                }
            else:
                out_obj = {"senses": fixture["senses"], "etymology": None}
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

    def test_end_to_end_session_approvals_signoff_and_tamper_detection(self):
        session = ReviewSession(self.review_dir)
        self.assertEqual(len(session.items), 2)
        # Auto-discovered sibling requests_dir with matching SHA-256
        self.assertEqual(session.requests_dir, self.requests_dir)
        self.assertEqual(len(session.items[0]["raw_records"]), 1)

        cid0 = session.items[0]["custom_id"]
        cid1 = session.items[1]["custom_id"]
        rec0 = session.record_decision(
            cid0,
            decision="approved",
            reviewer="alice",
            checked_items=["sense_boundaries", "example_matches_sense"],
            notes="looks clean",
        )
        self.assertEqual(rec0["candidate_sha256"], session.items[0]["candidate_sha256"])
        session.record_decision(cid1, decision="approved", reviewer="alice")

        signoff = session.generate_batch_signoff(reviewer="alice", min_pass_rate=0.95, min_reviewed=2)
        self.assertTrue(signoff["gate_passed"])
        verified = verify_batch_signoff(self.review_dir)
        self.assertTrue(verified["verified"])
        self.assertTrue(verified["gate_passed"])

        # Stale approval with mismatched candidate_sha256 is ignored on reload
        stale = dict(rec0, candidate_sha256="0" * 64)
        with (self.review_dir / "approvals.jsonl").open("a", encoding="utf-8") as f:
            f.write(encode(stale) + "\n")
        reloaded = ReviewSession(self.review_dir)
        self.assertEqual(reloaded.stats()["stale_approvals_ignored"], 1)
        # Signoff verification now fails because approvals.jsonl changed after signoff
        with self.assertRaises(ValueError):
            verify_batch_signoff(self.review_dir)

    def test_fatal_decision_blocks_gate_and_tampered_review_rejected(self):
        session = ReviewSession(self.review_dir)
        cid0 = session.items[0]["custom_id"]
        session.record_decision(
            cid0,
            decision="fatal",
            reviewer="alice",
            fatal_errors=["copyright_copying"],
        )
        signoff = session.generate_batch_signoff(reviewer="alice", min_pass_rate=0.95, min_reviewed=1)
        self.assertFalse(signoff["gate_passed"])
        self.assertEqual(signoff["stats"]["copyright_violations"], 1)

        # Tampering with review.jsonl breaks ReviewSession integrity check immediately
        with (self.review_dir / "review.jsonl").open("a", encoding="utf-8") as f:
            f.write(" ")
        with self.assertRaises(ValueError):
            ReviewSession(self.review_dir)

    def test_preview_html_uses_mydictionary_css_lookup_mode_etymology_and_no_coca(self):
        session = ReviewSession(self.review_dir)
        rel = next(it for it in session.items if it["word"] == "release")
        rendered = render_candidate_preview_html(rel, theme="dark", mode="lookup", font_style="editorial-sans")
        self.assertIn('/assets/MyDictionary.css', rendered)
        self.assertIn('class="apple_client-panel"', rendered)
        self.assertIn("entry-style-editorial-sans", rendered)
        self.assertIn("press release", rendered)
        self.assertIn("The prisoner won early release.", rendered)
        self.assertIn("etymology-block", rendered)
        self.assertIn("re-", rendered)
        self.assertIn("前缀", rendered)
        self.assertIn("松开束缚" if "松开束缚" in rendered else "释放，引申为发布", rendered)
        self.assertIn("BNC 1232", rendered)
        self.assertIn("当代语料 1120", rendered)
        self.assertNotIn("COCA", rendered)

        # When etymology is null (or omitted in v2.0/v2.1), etymology-block must be hidden
        bank = next(it for it in session.items if it["word"] == "bank")
        rendered_bank = render_candidate_preview_html(bank, theme="light", mode="app")
        self.assertNotIn('<section class="etymology-block">', rendered_bank)

        # Legacy v2.0/v2.1 candidate without etymology key renders cleanly without etymology-block
        legacy_item = {
            "candidate": {k: v for k, v in bank["candidate"].items() if k != "etymology"},
        }
        legacy_item["candidate"]["schema_version"] = "2.1"
        self.assertNotIn('<section class="etymology-block">', render_candidate_preview_html(legacy_item))

        # 8-dim review checks (including etymology_accuracy) and false_etymology fatal code
        rec = session.record_decision(
            rel["custom_id"],
            decision="fatal",
            reviewer="alice",
            checked_items=["sense_boundaries", "etymology_accuracy"],
            fatal_errors=["false_etymology"],
        )
        self.assertIn("false_etymology", rec["fatal_errors"])
        self.assertIn("etymology_accuracy", rec["checked_items"])

    def test_loopback_http_server_endpoints(self):
        session = ReviewSession(self.review_dir)
        server = create_workbench_server(session, port=0, default_reviewer="tester")
        host, port = server.server_address
        self.assertEqual(host, "127.0.0.1")
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        base = f"http://127.0.0.1:{port}"
        with urlopen(f"{base}/") as resp:
            self.assertEqual(resp.status, 200)
            body = resp.read().decode("utf-8")
            self.assertIn("语义层离线审核工作台", body)

        with urlopen(f"{base}/assets/MyDictionary.css") as resp:
            self.assertEqual(resp.status, 200)
            self.assertIn(".entry-root", resp.read().decode("utf-8"))

        with urlopen(f"{base}/api/items") as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(len(payload["items"]), 2)
            cid = payload["items"][0]["custom_id"]

        with urlopen(f"{base}/preview/{cid}?theme=light&mode=lookup") as resp:
            self.assertEqual(resp.status, 200)
            self.assertIn("apple_client-panel", resp.read().decode("utf-8"))

        req = Request(
            f"{base}/api/review",
            data=json.dumps({"custom_id": cid, "decision": "approved", "reviewer": "tester"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(req) as resp:
            saved = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(saved["record"]["decision"], "approved")
            self.assertEqual(saved["stats"]["approved_count"], 1)

        sign_req = Request(
            f"{base}/api/signoff",
            data=json.dumps({"reviewer": "tester", "min_pass_rate": 0.95, "min_reviewed": 1}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(sign_req) as resp:
            signed = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(signed["signoff"]["gate_passed"])

        self.assertTrue(verify_batch_signoff(self.review_dir)["verified"])

        with self.assertRaises(HTTPError) as ctx:
            urlopen(f"{base}/api/item/does-not-exist")
        self.assertEqual(ctx.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
