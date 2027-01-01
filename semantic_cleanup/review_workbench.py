"""Zero-dependency, 100% offline local review & preview workbench for semantic v2.0/v2.1/v2.2.

Binds strictly to 127.0.0.1 using Python's stdlib http.server.
Loads dictionary-source/MyDictionary.css read-only for faithful Dictionary.app & Look Up preview,
writes append-only hash-bound approvals.jsonl, and generates/verifies batch_signoff.json.
"""

from __future__ import annotations

import argparse
from collections import OrderedDict
from datetime import datetime, timezone
import html
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from .pipeline_v2 import sha
from .raw_snapshot import digest, encode

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CSS_PATH = REPO_ROOT / "dictionary-source" / "MyDictionary.css"
CIRCLED_NUMS = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"

REVIEW_CHECKS: tuple[tuple[str, str], ...] = (
    ("sense_boundaries", "义项边界（归并/拆分合理，无遗漏或幻觉）"),
    ("example_matches_sense", "例句/搭配归属（例句匹配对应义项、中英地道）"),
    ("definition_originality", "英文释义原创（≤15 词单句，无商业词典抄袭）"),
    ("source_metadata_accuracy", "来源元数据忠实（BNC/当代语料独立，零篡改）"),
    ("pronunciation_accuracy", "音标与领域标规范（无西里尔乱码/臆造地区）"),
    ("learning_priority", "排序合理（常用义 → 考试常见义 → 专业义）"),
    ("native_lookup_layout", "原生排版可读（Dictionary.app 与 380px 窄浮窗）"),
    ("etymology_accuracy", "词根拆解准确（构词透明且真实，基础词为 null，零伪词源）"),
)
REVIEW_CHECK_KEYS = frozenset(key for key, _ in REVIEW_CHECKS)

FATAL_ERROR_CODES: tuple[tuple[str, str], ...] = (
    ("hallucinated_sense", "幻觉义项 / 语义错误"),
    ("missing_core_sense", "遗漏核心高频义项"),
    ("example_sense_mismatch", "例句错挂义项 / 翻译失真"),
    ("copyright_copying", "疑似抄袭商业词典原文（零容忍）"),
    ("metadata_tampering", "元数据篡改或错误（零容忍）"),
    ("english_grammar_error", "英文释义语法或表达硬伤"),
    ("collocation_unnatural", "生造或不自然搭配"),
    ("false_etymology", "伪词源 / 机械错拆词根"),
)
FATAL_ERROR_KEYS = frozenset(key for key, _ in FATAL_ERROR_CODES)

ETYMOLOGY_KIND_LABELS: dict[str, str] = {
    "prefix": "前缀",
    "root": "词根",
    "suffix": "后缀",
    "combining_form": "构词成分",
    "stem": "词干",
}

RED_WARNINGS = frozenset({
    "more_than_five_senses",
    "low_self_reported_confidence",
    "duplicate_record_metadata_conflict_first_record_retained",
    "design_example_not_production_data",
    "exchange_requires_review",
    "bnc_unavailable_or_invalid",
    "frq_unavailable_or_invalid",
    "coca_unavailable_or_invalid",
    "collins_unavailable_or_invalid",
    "oxford_unrecognized",
    "tag_unrecognized",
    "raw_source_not_verified",
})

POS_CN_LABELS: dict[str, str] = {
    "n.": "名词", "v.": "动词", "vt.": "及物动词", "vi.": "不及物动词",
    "adj.": "形容词", "adv.": "副词", "prep.": "介词", "conj.": "连词",
    "pron.": "代词", "aux.": "助动词", "num.": "数词", "interj.": "感叹词",
    "art.": "冠词", "abbr.": "缩写", "det.": "限定词", "modal.": "情态动词",
    "phr.": "短语", "prefix.": "前缀", "suffix.": "后缀",
}


def _sense_num_badge(num: int) -> str:
    if 1 <= num <= len(CIRCLED_NUMS):
        return CIRCLED_NUMS[num - 1]
    return f"{num}."


def _escape_gloss(text: str) -> str:
    return html.escape(text).replace("；", '<span class="sep">；</span>')


def render_candidate_preview_html(
    item: dict[str, Any],
    *,
    theme: str = "light",
    mode: str = "app",
    font_style: str = "editorial-serif",
    css_href: str = "/assets/MyDictionary.css",
) -> str:
    """Render a v2.0/v2.1/v2.2 candidate using authentic MyDictionary.css markup (XSS-safe)."""
    candidate = item["candidate"]
    is_dark = theme == "dark"
    is_lookup = mode == "lookup"
    style_cls = "entry-style-editorial-sans" if font_style == "editorial-sans" else "entry-style-editorial-serif"

    # Header: headword + IPA + badges
    word_html = f'<h1 class="headword">{html.escape(candidate["word"])}</h1>'
    pron_parts = []
    for pron in candidate.get("pronunciation", []):
        raw_ipa = pron["ipa"].strip("/")
        region = pron.get("region", "unspecified")
        region_html = f'<span class="ipa-region">{html.escape(region)}</span> ' if region != "unspecified" else ""
        pron_parts.append(
            f'<span class="ipa-unit">{region_html}'
            f'<span class="ipa-pipe ipa-pipe-open">|</span>'
            f'<span class="ipa">{html.escape(raw_ipa)}</span>'
            f'<span class="ipa-pipe ipa-pipe-close">|</span></span>'
        )
    pron_html = (
        f'<div class="pronunciation">{"<span class=\"ipa-sep\">·</span>".join(pron_parts)}</div>'
        if pron_parts else ""
    )

    freq = candidate.get("frequency") or {}
    badges = []
    if freq.get("oxford_3000"):
        badges.append('<span class="badge">Oxford 3000</span>')
    if freq.get("collins") is not None and freq["collins"] > 0:
        badges.append(f'<span class="badge">Collins {int(freq["collins"])}★</span>')
    badges_html = f'<span class="badges">{"".join(badges)}</span>' if badges else ""

    # Group senses by POS preserving order
    grouped: OrderedDict[str, list[dict[str, Any]]] = OrderedDict()
    for sense in candidate.get("senses", []):
        grouped.setdefault(sense["pos"], []).append(sense)

    pos_sections = []
    for idx, (pos, senses) in enumerate(grouped.items()):
        cn_label = POS_CN_LABELS.get(pos, "")
        cn_html = f'<span class="pos-cn">{html.escape(cn_label)}</span>' if cn_label else ""
        letter_html = f'<span class="pos-letter">{chr(65 + idx)}.</span>' if len(grouped) > 1 else ""
        sense_items = []
        for sense in senses:
            num_html = f'<span class="sense-num">{_sense_num_badge(sense["sense_number"])}</span>'
            dom = sense.get("domain")
            dom_html = f'<span class="semantic-domain">[{html.escape(dom)}]</span>' if dom else ""
            en_def = f'<span class="english-definition">{html.escape(sense["english_definition"])}</span>'
            cn_def = f'<span class="gloss">{dom_html}{_escape_gloss(sense["chinese_definition"])}</span>'

            ex_blocks = []
            for ex in sense.get("examples", []):
                ex_blocks.append(
                    '<div class="semantic-example">'
                    f'<span class="example-english">{html.escape(ex["english"])}</span>'
                    f'<span class="example-chinese">{html.escape(ex["chinese"])}</span>'
                    '</div>'
                )

            col_items = []
            for col in sense.get("collocations") or []:
                col_items.append(
                    '<span class="collocation-chip">'
                    f'<strong>{html.escape(col["phrase"])}</strong> '
                    f'<span class="collocation-cn">{html.escape(col["chinese"])}</span>'
                    '</span>'
                )
            col_html = (
                f'<div class="semantic-collocations"><span class="colloc-label">搭配</span>{"".join(col_items)}</div>'
                if col_items else ""
            )

            note_html = "".join(
                f'<span class="usage-note">注：{html.escape(note)}</span>'
                for note in sense.get("usage_notes", [])
            )

            sense_items.append(
                f'<li class="sense-item">{num_html}'
                f'<div class="semantic-content">{cn_def}{en_def}{"".join(ex_blocks)}{col_html}{note_html}</div>'
                '</li>'
            )
        pos_sections.append(
            '<section class="pos-section">'
            f'<h2 class="pos-heading">{letter_html}{html.escape(pos)}{cn_html}</h2>'
            f'<ol class="sense-list">{"".join(sense_items)}</ol>'
            '</section>'
        )

    # Optional v2.2 entry-level etymology block (hidden cleanly when null/absent)
    etym = candidate.get("etymology")
    etym_html = ""
    if isinstance(etym, dict) and etym.get("parts"):
        part_chips = []
        for piece in etym["parts"]:
            kind_cn = ETYMOLOGY_KIND_LABELS.get(piece.get("kind", ""), piece.get("kind", ""))
            part_chips.append(
                '<span class="etym-part">'
                f'<strong class="etym-morpheme">{html.escape(piece["part"])}</strong>'
                f'<span class="etym-kind">{html.escape(kind_cn)}</span>'
                f'<span class="etym-meaning">{html.escape(piece["meaning"])}</span>'
                '</span>'
            )
        joined_parts = '<span class="etym-plus">+</span>'.join(part_chips)
        summary_html = html.escape(etym.get("summary", ""))
        etym_html = (
            '<section class="etymology-block">'
            '<div class="footer-row etym-row">'
            '<span class="footer-k">构词</span>'
            '<div class="footer-v etym-body">'
            f'<div class="etym-parts">{joined_parts}</div>'
            f'<p class="etym-summary">{summary_html}</p>'
            '</div></div></section>'
        )

    # Footer: morphology, exam tags, independent BNC & frq (当代语料)
    footer_rows = []
    morph = candidate.get("morphology") or []
    if morph:
        morph_bits = [
            f'<span class="inflect-item"><span class="inflect-role">{html.escape(m["label"])}</span>'
            f'<span class="inflect-link">{html.escape(m["form"])}</span></span>'
            for m in morph
        ]
        footer_rows.append(
            '<div class="footer-row"><span class="footer-k">词形</span>'
            f'<div class="footer-v">{"<span class=\"dot-sep\">·</span>".join(morph_bits)}</div></div>'
        )
    exam_tags = candidate.get("exam_tags") or []
    if exam_tags:
        exam_bits = [f'<span class="exam-item">{html.escape(t)}</span>' for t in exam_tags]
        footer_rows.append(
            '<div class="footer-row"><span class="footer-k">大纲</span>'
            f'<div class="footer-v">{"<span class=\"dot-sep\">·</span>".join(exam_bits)}</div></div>'
        )
    freq_bits = []
    if freq.get("bnc") is not None:
        freq_bits.append(f'<span class="index-item index-frequency">BNC {int(freq["bnc"])}</span>')
    if freq.get("frq") is not None:
        freq_bits.append(f'<span class="index-item index-frequency">当代语料 {int(freq["frq"])}</span>')
    if freq.get("coca") is not None:
        freq_bits.append(f'<span class="index-item index-frequency">COCA {int(freq["coca"])}</span>')
    if freq_bits:
        footer_rows.append(
            '<div class="footer-row"><span class="footer-k">索引</span>'
            f'<div class="footer-v">{"<span class=\"dot-sep\">·</span>".join(freq_bits)}</div></div>'
        )
    footer_html = f'<footer class="entry-footer">{"".join(footer_rows)}</footer>' if footer_rows else ""

    html_cls = ' class="apple_client-panel"' if is_lookup else ""
    theme_vars = (
        """
        html { color-scheme: dark; background: #1d1d1f; }
        html.apple_client-panel { background: #262629; }
        :root, html.apple_client-panel {
          --fg-primary: rgb(242, 242, 242);
          --fg-secondary: rgb(160, 160, 160);
          --fg-tertiary: rgb(112, 112, 112);
          --fg-rule: rgb(61, 61, 61);
          --fg-dot: rgb(88, 88, 88);
          --tag-bg: rgba(255, 255, 255, 0.11);
          --tag-fg: rgba(255, 255, 255, 0.78);
        }
        """
        if is_dark
        else """
        html { color-scheme: light; background: #ffffff; }
        html.apple_client-panel { background: #f6f6f7; }
        :root, html.apple_client-panel {
          --fg-primary: rgb(18, 18, 18);
          --fg-secondary: rgb(102, 102, 102);
          --fg-tertiary: rgb(152, 152, 152);
          --fg-rule: rgb(222, 222, 222);
          --fg-dot: rgb(204, 204, 204);
          --tag-bg: rgba(0, 0, 0, 0.065);
          --tag-fg: rgb(78, 78, 78);
        }
        """
    )

    return f"""<!doctype html>
<html lang="zh-CN"{html_cls}>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(candidate["word"])} · 离线预览</title>
  <link rel="stylesheet" href="{html.escape(css_href)}">
  <style>
    {theme_vars}
    body {{ min-height: 100vh; }}
    .semantic-collocations {{
      margin-top: 4px;
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      gap: 4px 8px;
      font-size: 12px;
      color: var(--fg-secondary);
    }}
    .colloc-label {{
      padding: 0 5px;
      border-radius: 3px;
      background: var(--tag-bg);
      color: var(--tag-fg);
      font-size: 10px;
      font-weight: 500;
    }}
    .collocation-chip {{
      display: inline-block;
    }}
    .collocation-chip strong {{
      color: var(--fg-primary);
      font-weight: 500;
    }}
    .collocation-cn {{
      color: var(--fg-tertiary);
    }}
    .etymology-block {{
      margin-top: 14px;
      padding-top: 10px;
      border-top: 1px dashed var(--fg-rule);
      font-family: var(--font-ui);
      font-size: 12.5px;
      line-height: 1.5;
      color: var(--fg-secondary);
    }}
    .etym-parts {{
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      gap: 4px 5px;
    }}
    .etym-part {{
      display: inline-flex;
      align-items: baseline;
      gap: 4px;
      padding: 1px 6px;
      border: 1px solid var(--fg-rule);
      border-radius: 4px;
    }}
    .etym-morpheme {{
      color: var(--fg-primary);
      font-weight: 600;
    }}
    .etym-kind {{
      font-size: 10.5px;
      color: var(--fg-tertiary);
    }}
    .etym-meaning {{
      color: var(--fg-secondary);
    }}
    .etym-plus {{
      color: var(--fg-tertiary);
      font-size: 11px;
    }}
    .etym-summary {{
      margin: 5px 0 0;
      color: var(--fg-secondary);
      font-size: 12px;
      line-height: 1.48;
    }}
    .apple_client-panel .etymology-block {{
      margin-top: 9px;
      padding-top: 7px;
      font-size: 11.5px;
      line-height: 1.42;
    }}
    .apple_client-panel .etym-part {{
      padding: 0.5px 5px;
    }}
    .apple_client-panel .etym-summary {{
      margin-top: 3px;
      font-size: 11px;
    }}
  </style>
</head>
<body>
  <article class="entry-root {style_cls}">
    <header class="entry-header">{word_html}{pron_html}{badges_html}</header>
    {"".join(pos_sections)}
    {etym_html}
    {footer_html}
  </article>
</body>
</html>"""


class ReviewSession:
    """Verified offline review session bound to immutable review.jsonl & candidate hashes."""

    def __init__(
        self,
        review_dir: Path,
        *,
        requests_dir: Path | None = None,
        css_path: Path = DEFAULT_CSS_PATH,
    ) -> None:
        self.review_dir = Path(review_dir)
        self.css_path = Path(css_path)
        self._lock = threading.Lock()

        manifest_path = self.review_dir / "manifest.json"
        review_path = self.review_dir / "review.jsonl"
        if not manifest_path.is_file() or not review_path.is_file():
            raise FileNotFoundError("review_dir must contain manifest.json and review.jsonl")

        self.manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        actual_review_sha = digest(review_path)
        if actual_review_sha != self.manifest.get("review_sha256"):
            raise ValueError("review.jsonl SHA-256 does not match manifest.json")
        self.review_sha256 = actual_review_sha

        self.items: list[dict[str, Any]] = []
        self.by_id: dict[str, dict[str, Any]] = {}
        with review_path.open(encoding="utf-8") as stream:
            for line_no, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                row = json.loads(line)
                cid = row["custom_id"]
                expected_hash = sha(row["candidate"])
                if expected_hash != row["candidate_sha256"]:
                    raise ValueError(f"line {line_no}: candidate_sha256 mismatch for {cid}")
                if cid in self.by_id:
                    raise ValueError(f"duplicate custom_id in review.jsonl: {cid}")
                entry = {
                    "index": len(self.items),
                    "custom_id": cid,
                    "word": row["candidate"]["word"],
                    "candidate_sha256": row["candidate_sha256"],
                    "candidate": row["candidate"],
                    "assessment": row["assessment"],
                    "raw_records": [],
                    "metadata_warnings": [],
                }
                self.items.append(entry)
                self.by_id[cid] = entry

        # Optional or auto-discovered verified requests_dir for raw immutable context
        self.requests_dir: Path | None = None
        req_candidate = Path(requests_dir) if requests_dir is not None else (self.review_dir.parent / "requests")
        if req_candidate.is_dir() and (req_candidate / "requests.jsonl").is_file():
            req_sha = digest(req_candidate / "requests.jsonl")
            if req_sha == self.manifest.get("requests_sha256"):
                self.requests_dir = req_candidate
                self._attach_raw_requests(req_candidate / "requests.jsonl")
            elif requests_dir is not None:
                raise ValueError("requests_dir requests.jsonl SHA-256 does not match review manifest")

        self.approvals_path = self.review_dir / "approvals.jsonl"
        self.signoff_path = self.review_dir / "batch_signoff.json"
        self.active_approvals: dict[str, dict[str, Any]] = {}
        self.approval_history: dict[str, list[dict[str, Any]]] = {}
        self.stale_approvals: list[dict[str, Any]] = []
        self._load_approvals()

    def _attach_raw_requests(self, requests_jsonl: Path) -> None:
        with requests_jsonl.open(encoding="utf-8") as stream:
            for line in stream:
                if not line.strip():
                    continue
                req = json.loads(line)
                item = self.by_id.get(req["custom_id"])
                if item is not None:
                    item["raw_records"] = req.get("raw_records", [])
                    item["metadata_warnings"] = req.get("metadata_warnings", [])

    def _load_approvals(self) -> None:
        self.active_approvals.clear()
        self.approval_history.clear()
        self.stale_approvals.clear()
        if not self.approvals_path.is_file():
            return
        with self.approvals_path.open(encoding="utf-8") as stream:
            for line in stream:
                if not line.strip():
                    continue
                rec = json.loads(line)
                cid = rec.get("custom_id")
                item = self.by_id.get(cid)
                is_current = (
                    item is not None
                    and rec.get("candidate_sha256") == item["candidate_sha256"]
                    and rec.get("review_sha256") == self.review_sha256
                )
                if is_current:
                    self.active_approvals[cid] = rec
                    self.approval_history.setdefault(cid, []).append(rec)
                else:
                    self.stale_approvals.append(rec)

    def has_red_warning(self, item: dict[str, Any]) -> bool:
        reasons = set(item["assessment"].get("review_reasons", [])) | set(item.get("metadata_warnings", []))
        return bool(reasons & RED_WARNINGS)

    def record_decision(
        self,
        custom_id: str,
        *,
        decision: str,
        reviewer: str,
        checked_items: list[str] | None = None,
        fatal_errors: list[str] | None = None,
        notes: str = "",
    ) -> dict[str, Any]:
        if custom_id not in self.by_id:
            raise ValueError(f"unknown custom_id: {custom_id}")
        if decision not in ("approved", "rejected", "fatal"):
            raise ValueError("decision must be approved, rejected, or fatal")
        reviewer_clean = reviewer.strip()
        if not reviewer_clean:
            raise ValueError("reviewer name is required")
        checks = list(dict.fromkeys(checked_items or []))
        if any(c not in REVIEW_CHECK_KEYS for c in checks):
            raise ValueError("unknown review check key")
        fatals = list(dict.fromkeys(fatal_errors or []))
        if any(f not in FATAL_ERROR_KEYS for f in fatals):
            raise ValueError("unknown fatal error code")
        if decision == "fatal" and not fatals:
            fatals = ["hallucinated_sense"]
        if decision == "approved" and fatals:
            raise ValueError("approved decision cannot include fatal_errors")

        item = self.by_id[custom_id]
        record = {
            "schema_version": "1",
            "word": item["word"],
            "custom_id": custom_id,
            "candidate_sha256": item["candidate_sha256"],
            "review_sha256": self.review_sha256,
            "decision": decision,
            "checked_items": checks,
            "fatal_errors": fatals,
            "reviewer": reviewer_clean,
            "reviewed_at": datetime.now(timezone.utc).isoformat(),
            "notes": notes.strip(),
        }
        with self._lock:
            with self.approvals_path.open("a", encoding="utf-8", newline="\n") as stream:
                stream.write(encode(record) + "\n")
                stream.flush()
            self.active_approvals[custom_id] = record
            self.approval_history.setdefault(custom_id, []).append(record)
        return record

    def stats(self) -> dict[str, Any]:
        total = len(self.items)
        reviewed = len(self.active_approvals)
        approved = sum(1 for r in self.active_approvals.values() if r["decision"] == "approved")
        rejected = sum(1 for r in self.active_approvals.values() if r["decision"] == "rejected")
        fatal = sum(1 for r in self.active_approvals.values() if r["decision"] == "fatal")
        copyright_hits = sum(
            1 for r in self.active_approvals.values() if "copyright_copying" in r.get("fatal_errors", [])
        )
        tamper_hits = sum(
            1 for r in self.active_approvals.values() if "metadata_tampering" in r.get("fatal_errors", [])
        )
        flagged = sum(1 for item in self.items if self.has_red_warning(item))
        approved_rate = round(approved / reviewed, 4) if reviewed else 0.0
        non_fatal_rate = round((reviewed - fatal) / reviewed, 4) if reviewed else 0.0
        return {
            "total_candidates": total,
            "reviewed_count": reviewed,
            "unreviewed_count": total - reviewed,
            "approved_count": approved,
            "rejected_count": rejected,
            "fatal_count": fatal,
            "flagged_count": flagged,
            "stale_approvals_ignored": len(self.stale_approvals),
            "approved_rate": approved_rate,
            "non_fatal_rate": non_fatal_rate,
            "copyright_violations": copyright_hits,
            "metadata_tampering_violations": tamper_hits,
        }

    def generate_batch_signoff(
        self,
        *,
        reviewer: str,
        min_pass_rate: float = 0.95,
        min_reviewed: int = 1,
        notes: str = "",
    ) -> dict[str, Any]:
        reviewer_clean = reviewer.strip()
        if not reviewer_clean:
            raise ValueError("reviewer name is required")
        if not (0.0 < min_pass_rate <= 1.0):
            raise ValueError("min_pass_rate must be in (0, 1]")
        if min_reviewed < 1:
            raise ValueError("min_reviewed must be >= 1")

        with self._lock:
            if not self.approvals_path.is_file() or not self.active_approvals:
                raise ValueError("cannot generate signoff before recording at least one active review decision")
            st = self.stats()
            gate_passed = (
                st["reviewed_count"] >= min_reviewed
                and st["non_fatal_rate"] >= min_pass_rate
                and st["approved_rate"] >= min_pass_rate
                and st["copyright_violations"] == 0
                and st["metadata_tampering_violations"] == 0
            )
            reviewed_hashes = {
                cid: {
                    "word": rec["word"],
                    "candidate_sha256": rec["candidate_sha256"],
                    "decision": rec["decision"],
                }
                for cid, rec in sorted(self.active_approvals.items())
            }
            core = {
                "signoff_version": "1",
                "snapshot_sha256": self.manifest["snapshot_sha256"],
                "requests_sha256": self.manifest["requests_sha256"],
                "review_sha256": self.review_sha256,
                "approvals_sha256": digest(self.approvals_path),
                "reviewer": reviewer_clean,
                "signed_at": datetime.now(timezone.utc).isoformat(),
                "notes": notes.strip(),
                "gate_thresholds": {
                    "min_pass_rate": min_pass_rate,
                    "min_reviewed": min_reviewed,
                    "zero_copyright_copying": True,
                    "zero_metadata_tampering": True,
                },
                "stats": st,
                "gate_passed": gate_passed,
                "reviewed_candidate_hashes": reviewed_hashes,
            }
            signoff = {"signoff_sha256": sha(core), **core}
            self.signoff_path.write_text(encode(signoff) + "\n", encoding="utf-8")
            return signoff

    def list_summary(self) -> list[dict[str, Any]]:
        result = []
        for item in self.items:
            cid = item["custom_id"]
            app = self.active_approvals.get(cid)
            result.append({
                "index": item["index"],
                "custom_id": cid,
                "word": item["word"],
                "candidate_sha256": item["candidate_sha256"],
                "schema_version": item["candidate"]["schema_version"],
                "sense_count": len(item["candidate"]["senses"]),
                "has_red_warning": self.has_red_warning(item),
                "review_reasons": item["assessment"]["review_reasons"],
                "decision": app["decision"] if app else None,
            })
        return result


def verify_batch_signoff(review_dir: Path) -> dict[str, Any]:
    """Cryptographically verify batch_signoff.json against live review.jsonl and approvals.jsonl."""
    session = ReviewSession(review_dir)
    if not session.signoff_path.is_file():
        raise FileNotFoundError(f"missing batch_signoff.json in {review_dir}")
    signoff = json.loads(session.signoff_path.read_text(encoding="utf-8"))
    core = {k: v for k, v in signoff.items() if k != "signoff_sha256"}
    if sha(core) != signoff.get("signoff_sha256"):
        raise ValueError("batch_signoff.json internal signoff_sha256 mismatch (tampered)")
    if signoff.get("review_sha256") != session.review_sha256:
        raise ValueError("signoff review_sha256 does not match current review.jsonl (stale signoff)")
    if signoff.get("requests_sha256") != session.manifest.get("requests_sha256"):
        raise ValueError("signoff requests_sha256 does not match manifest")
    if signoff.get("snapshot_sha256") != session.manifest.get("snapshot_sha256"):
        raise ValueError("signoff snapshot_sha256 does not match manifest")
    if not session.approvals_path.is_file() or signoff.get("approvals_sha256") != digest(session.approvals_path):
        raise ValueError("signoff approvals_sha256 does not match current approvals.jsonl")
    for cid, binding in signoff.get("reviewed_candidate_hashes", {}).items():
        item = session.by_id.get(cid)
        if item is None or item["candidate_sha256"] != binding.get("candidate_sha256"):
            raise ValueError(f"stale or mismatched candidate_sha256 for {cid}")
        active = session.active_approvals.get(cid)
        if active is None or active["decision"] != binding.get("decision"):
            raise ValueError(f"decision mismatch between approvals.jsonl and signoff for {cid}")
    return {
        "verified": True,
        "gate_passed": bool(signoff["gate_passed"]),
        "signoff_sha256": signoff["signoff_sha256"],
        "review_sha256": signoff["review_sha256"],
        "reviewed_count": signoff["stats"]["reviewed_count"],
        "approved_rate": signoff["stats"]["approved_rate"],
        "non_fatal_rate": signoff["stats"]["non_fatal_rate"],
    }


verify_signoff = verify_batch_signoff


def _workbench_page_html(default_reviewer: str) -> str:
    checks_json = json.dumps(REVIEW_CHECKS, ensure_ascii=False)
    fatals_json = json.dumps(FATAL_ERROR_CODES, ensure_ascii=False)
    red_json = json.dumps(sorted(RED_WARNINGS), ensure_ascii=False)
    reviewer_escaped = html.escape(default_reviewer)
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>ECDICT 语义层离线审核与预览工作台（127.0.0.1）</title>
  <style>
    * {{ box-sizing: border-box; }}
    :root {{
      --bg: #f5f5f7; --panel: #ffffff; --border: #e2e2e7; --fg: #1d1d1f; --muted: #6e6e73;
      --accent: #0066cc; --green: #1e7e34; --red: #c62828; --amber: #b26a00;
      --red-bg: #fdecea; --amber-bg: #fff4e0; --green-bg: #e8f5e9;
    }}
    body {{
      margin: 0; font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Helvetica Neue", sans-serif;
      background: var(--bg); color: var(--fg); font-size: 13px; height: 100vh; display: flex; flex-direction: column;
    }}
    .topbar {{
      display: flex; flex-wrap: wrap; align-items: center; gap: 10px; padding: 8px 14px;
      background: var(--panel); border-bottom: 1px solid var(--border);
    }}
    .topbar h1 {{ margin: 0; font-size: 14px; font-weight: 600; }}
    .pill {{ padding: 2px 8px; border-radius: 999px; font-size: 11.5px; background: #eeeef2; color: var(--fg); }}
    .pill.pass {{ background: var(--green-bg); color: var(--green); font-weight: 600; }}
    .pill.fail {{ background: var(--red-bg); color: var(--red); font-weight: 600; }}
    .spacer {{ flex: 1; }}
    .btn {{
      border: 1px solid var(--border); background: var(--panel); color: var(--fg);
      border-radius: 6px; padding: 5px 10px; font-size: 12px; cursor: pointer;
    }}
    .btn:hover {{ background: #f0f0f4; }}
    .btn.primary {{ background: var(--accent); color: #fff; border-color: var(--accent); }}
    .btn.approve {{ background: var(--green); color: #fff; border-color: var(--green); }}
    .btn.reject {{ background: var(--amber); color: #fff; border-color: var(--amber); }}
    .btn.fatal {{ background: var(--red); color: #fff; border-color: var(--red); }}
    .workspace {{
      flex: 1; display: grid; grid-template-columns: 230px 330px minmax(380px, 1fr) 310px;
      min-height: 0; overflow: hidden;
    }}
    .pane {{
      background: var(--panel); border-right: 1px solid var(--border);
      display: flex; flex-direction: column; min-height: 0; overflow: hidden;
    }}
    .pane:last-child {{ border-right: none; }}
    .pane-head {{
      padding: 8px 12px; border-bottom: 1px solid var(--border); font-weight: 600;
      font-size: 12px; color: var(--muted); display: flex; align-items: center; gap: 6px; flex-wrap: wrap;
    }}
    .pane-body {{ flex: 1; overflow-y: auto; padding: 10px 12px; }}
    .word-list {{ list-style: none; margin: 0; padding: 0; }}
    .word-row {{
      padding: 7px 10px; border-bottom: 1px solid #f0f0f4; cursor: pointer;
      display: flex; align-items: center; justify-content: space-between; gap: 6px;
    }}
    .word-row:hover {{ background: #f7f7fa; }}
    .word-row.active {{ background: #e8f1fb; font-weight: 600; }}
    .tag {{ font-size: 10.5px; padding: 1px 6px; border-radius: 4px; display: inline-block; margin: 2px 3px 2px 0; }}
    .tag.red {{ background: var(--red-bg); color: var(--red); }}
    .tag.amber {{ background: var(--amber-bg); color: var(--amber); }}
    .tag.green {{ background: var(--green-bg); color: var(--green); }}
    .kv {{ margin-bottom: 8px; }}
    .kv-label {{ font-size: 11px; color: var(--muted); margin-bottom: 2px; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11px; word-break: break-all; }}
    pre.raw-box {{
      background: #f7f7fa; border: 1px solid var(--border); border-radius: 6px;
      padding: 8px; white-space: pre-wrap; word-break: break-word; font-size: 12px; margin: 4px 0 8px;
    }}
    .preview-stage {{
      flex: 1; overflow: auto; background: #e9e9ee; display: flex; justify-content: center; padding: 16px;
    }}
    .preview-frame {{
      border: 1px solid #cfcfd6; border-radius: 10px; background: #fff;
      box-shadow: 0 6px 24px rgba(0, 0, 0, 0.10); transition: width 0.18s ease;
      height: calc(100vh - 135px); width: 640px; max-width: 100%;
    }}
    .preview-frame.lookup {{ width: 380px; border-radius: 12px; }}
    .check-item {{ display: flex; align-items: flex-start; gap: 6px; margin-bottom: 6px; line-height: 1.4; }}
    textarea, input[type=text], select {{
      width: 100%; padding: 5px 8px; border: 1px solid var(--border); border-radius: 6px; font-size: 12px;
    }}
    .action-bar {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 6px; margin-top: 8px; }}
    .kbd {{
      display: inline-block; padding: 0 4px; border: 1px solid rgba(255,255,255,0.45);
      border-radius: 3px; font-size: 10px; margin-left: 3px;
    }}
    .status-toast {{ font-size: 11.5px; color: var(--accent); margin-top: 6px; min-height: 16px; }}
  </style>
</head>
<body>
  <header class="topbar">
    <h1>🧠 语义层离线审核工作台</h1>
    <span id="stat-progress" class="pill">加载中…</span>
    <span id="stat-rate" class="pill">合格率 --</span>
    <span id="stat-stale" class="pill" style="display:none"></span>
    <div class="spacer"></div>
    <label style="font-size:12px;color:var(--muted)">审核人</label>
    <input id="reviewer" type="text" value="{reviewer_escaped}" style="width:110px">
    <button class="btn primary" id="btn-signoff">生成 batch_signoff.json</button>
  </header>

  <main class="workspace">
    <section class="pane">
      <div class="pane-head">
        <input id="search" type="text" placeholder="过滤词头…" style="flex:1">
        <select id="filter-mode" style="margin-top:4px">
          <option value="all">全部词条</option>
          <option value="unreviewed">仅未审</option>
          <option value="flagged">仅红标告警</option>
          <option value="approved">已通过</option>
          <option value="rejected">已驳回 / Fatal</option>
        </select>
      </div>
      <div class="pane-body" style="padding:0"><ul id="word-list" class="word-list"></ul></div>
    </section>

    <section class="pane">
      <div class="pane-head">左栏 · 不可变源数据与告警</div>
      <div id="left-pane" class="pane-body"></div>
    </section>

    <section class="pane">
      <div class="pane-head">
        <span>中栏 · MyDictionary.css 真实预览</span>
        <div class="spacer"></div>
        <button class="btn" id="toggle-theme">亮色 / 暗色</button>
        <button class="btn" id="toggle-mode">Dictionary.app 宽栏</button>
        <button class="btn" id="toggle-font">宋/黑体</button>
      </div>
      <div class="preview-stage">
        <iframe id="preview-frame" class="preview-frame" title="dictionary preview"></iframe>
      </div>
    </section>

    <section class="pane">
      <div class="pane-head">右栏 · 8 维核查与哈希绑定签字</div>
      <div class="pane-body">
        <div class="kv">
          <div class="kv-label">8 维检查清单（快捷键：A 通过 / R 驳回 / F 致命 / N 下一条）</div>
          <div id="checks-box"></div>
        </div>
        <div class="kv">
          <div class="kv-label">致命缺陷（选 Fatal 时必勾，版权/篡改零容忍）</div>
          <div id="fatals-box"></div>
        </div>
        <div class="kv">
          <div class="kv-label">审核备注</div>
          <textarea id="notes" rows="3" placeholder="记录义项边界、例句贴合度或修订建议…"></textarea>
        </div>
        <div class="action-bar">
          <button class="btn approve" id="btn-approve">通过<span class="kbd">A</span></button>
          <button class="btn reject" id="btn-reject">驳回<span class="kbd">R</span></button>
          <button class="btn fatal" id="btn-fatal">Fatal<span class="kbd">F</span></button>
        </div>
        <div style="display:flex;gap:6px;margin-top:6px">
          <button class="btn" style="flex:1" id="btn-prev">← 上一条 (P)</button>
          <button class="btn" style="flex:1" id="btn-next">下一条 (N) →</button>
        </div>
        <div id="toast" class="status-toast"></div>
        <div class="kv" style="margin-top:10px;border-top:1px solid var(--border);padding-top:8px">
          <div class="kv-label">当前词条哈希签字记录（append-only）</div>
          <div id="history-box" class="mono" style="color:var(--muted)"></div>
        </div>
      </div>
    </section>
  </main>

  <script>
    const REVIEW_CHECKS = {checks_json};
    const FATAL_CODES = {fatals_json};
    const RED_SET = new Set({red_json});
    let allItems = [];
    let filtered = [];
    let currentId = null;
    let currentDetail = null;
    let theme = "light";
    let mode = "app";
    let fontStyle = "editorial-serif";

    function el(tag, attrs, text) {{
      const node = document.createElement(tag);
      if (attrs) Object.entries(attrs).forEach(([k, v]) => node.setAttribute(k, v));
      if (text !== undefined) node.textContent = text;
      return node;
    }}

    function initCheckboxes() {{
      const cb = document.getElementById("checks-box");
      REVIEW_CHECKS.forEach(([key, label]) => {{
        const wrap = el("label", {{class: "check-item"}});
        const inp = el("input", {{type: "checkbox", name: "check", value: key, checked: "checked"}});
        wrap.append(inp, el("span", null, label));
        cb.append(wrap);
      }});
      const fb = document.getElementById("fatals-box");
      FATAL_CODES.forEach(([key, label]) => {{
        const wrap = el("label", {{class: "check-item"}});
        const inp = el("input", {{type: "checkbox", name: "fatal", value: key}});
        wrap.append(inp, el("span", null, label));
        fb.append(wrap);
      }});
    }}

    async function fetchJSON(url, opts) {{
      const res = await fetch(url, opts);
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || ("HTTP " + res.status));
      return data;
    }}

    function renderStats(st) {{
      document.getElementById("stat-progress").textContent =
        `已审 ${{st.reviewed_count}} / ${{st.total_candidates}}（通过 ${{st.approved_count}} · 驳回 ${{st.rejected_count}} · Fatal ${{st.fatal_count}}）`;
      const rateEl = document.getElementById("stat-rate");
      if (st.reviewed_count === 0) {{
        rateEl.textContent = "合格率 --（门槛 ≥ 95%）";
        rateEl.className = "pill";
      }} else {{
        const pct = (st.non_fatal_rate * 100).toFixed(1);
        const ok = st.non_fatal_rate >= 0.95 && st.copyright_violations === 0 && st.metadata_tampering_violations === 0;
        rateEl.textContent = `无致命合格率 ${{pct}}%（门槛 ≥ 95%）`;
        rateEl.className = "pill " + (ok ? "pass" : "fail");
      }}
      const stale = document.getElementById("stat-stale");
      if (st.stale_approvals_ignored > 0) {{
        stale.style.display = "inline-block";
        stale.textContent = `已隔离旧哈希签字 ${{st.stale_approvals_ignored}} 条`;
        stale.className = "pill fail";
      }}
    }}

    function applyFilter() {{
      const q = document.getElementById("search").value.trim().toLowerCase();
      const fm = document.getElementById("filter-mode").value;
      filtered = allItems.filter(it => {{
        if (q && !it.word.toLowerCase().includes(q)) return false;
        if (fm === "unreviewed" && it.decision !== null) return false;
        if (fm === "flagged" && !it.has_red_warning) return false;
        if (fm === "approved" && it.decision !== "approved") return false;
        if (fm === "rejected" && !(it.decision === "rejected" || it.decision === "fatal")) return false;
        return true;
      }});
      const ul = document.getElementById("word-list");
      ul.innerHTML = "";
      filtered.forEach(it => {{
        const li = el("li", {{class: "word-row" + (it.custom_id === currentId ? " active" : "")}});
        const left = el("span", null, `${{it.index + 1}}. ${{it.word}}`);
        const right = el("span");
        if (it.has_red_warning) right.append(el("span", {{class: "tag red"}}, "!"));
        if (it.decision === "approved") right.append(el("span", {{class: "tag green"}}, "过"));
        else if (it.decision === "rejected") right.append(el("span", {{class: "tag amber"}}, "驳"));
        else if (it.decision === "fatal") right.append(el("span", {{class: "tag red"}}, "致命"));
        li.append(left, right);
        li.onclick = () => selectItem(it.custom_id);
        ul.append(li);
      }});
    }}

    function updatePreview() {{
      if (!currentId) return;
      const frame = document.getElementById("preview-frame");
      frame.className = "preview-frame" + (mode === "lookup" ? " lookup" : "");
      frame.src = `/preview/${{encodeURIComponent(currentId)}}?theme=${{theme}}&mode=${{mode}}&font=${{fontStyle}}`;
      document.getElementById("toggle-theme").textContent = theme === "dark" ? "当前：暗色" : "当前：亮色";
      document.getElementById("toggle-mode").textContent = mode === "lookup" ? "三指查询 380px" : "Dictionary.app 宽栏";
      document.getElementById("toggle-font").textContent = fontStyle === "editorial-sans" ? "无衬线黑体" : "精装宋体";
    }}

    function renderLeftPane(data) {{
      const box = document.getElementById("left-pane");
      box.innerHTML = "";
      const c = data.candidate;
      const a = data.assessment;
      const meta = el("div", {{class: "kv"}});
      meta.append(
        el("div", {{class: "kv-label"}}, "词头 / 契约版本 / 来源校验"),
        el("div", null, `${{c.word}} · schema v${{c.schema_version}} · raw_verified=${{a.raw_source_verified}}`),
        el("div", {{class: "kv-label", style: "margin-top:6px"}}, "candidate_sha256（签字强绑定）"),
        el("div", {{class: "mono"}}, data.candidate_sha256),
        el("div", {{class: "kv-label", style: "margin-top:6px"}}, "custom_id"),
        el("div", {{class: "mono"}}, data.custom_id),
      );
      box.append(meta);

      const warnWrap = el("div", {{class: "kv"}});
      warnWrap.append(el("div", {{class: "kv-label"}}, "审核与元数据告警（红=高危 / 黄=提示）"));
      const reasons = [...new Set([...(a.review_reasons || []), ...(data.metadata_warnings || [])])];
      reasons.forEach(r => {{
        warnWrap.append(el("span", {{class: "tag " + (RED_SET.has(r) ? "red" : "amber")}}, r));
      }});
      box.append(warnWrap);

      const rawWrap = el("div", {{class: "kv"}});
      rawWrap.append(el("div", {{class: "kv-label"}}, "不可变 ECDICT 原始记录（严格区分 BNC 与 当代语料 frq）"));
      if (data.raw_records && data.raw_records.length > 0) {{
        data.raw_records.forEach((rec, i) => {{
          const lines = [
            `entry_id: ${{rec.entry_id}}`,
            `phonetic: ${{rec.phonetic || "(无)"}} | pos: ${{rec.pos || "(无)"}}`,
            `oxford: ${{rec.oxford || ""}} | collins: ${{rec.collins || ""}} | tags: ${{rec.tags || ""}}`,
            `BNC: ${{rec.bnc || 0}} | 当代语料(frq): ${{rec.frq || 0}} | exchange: ${{rec.exchange || ""}}`,
            `--- translation_raw ---`,
            (rec.translation_raw || "").replace(/\\\\n/g, "\\n"),
            `--- definition ---`,
            (rec.definition || "").replace(/\\\\n/g, "\\n"),
          ];
          rawWrap.append(el("pre", {{class: "raw-box"}}, lines.join("\\n")));
        }});
      }} else {{
        rawWrap.append(el("pre", {{class: "raw-box"}}, "未附加 requests_dir，仅展示锁定字段：\\n" + JSON.stringify({{
          pronunciation: c.pronunciation, morphology: c.morphology,
          exam_tags: c.exam_tags, frequency: c.frequency, provenance: c.provenance
        }}, null, 2)));
      }}
      box.append(rawWrap);
    }}

    function renderHistory(hist) {{
      const box = document.getElementById("history-box");
      if (!hist || hist.length === 0) {{
        box.textContent = "尚无针对当前 candidate_sha256 的签字记录。";
        return;
      }}
      box.innerHTML = "";
      hist.slice().reverse().forEach(r => {{
        const line = `${{r.reviewed_at}} | ${{r.decision}} | ${{r.reviewer}} | fatals=${{(r.fatal_errors||[]).join(",")||"-"}} | ${{r.notes||""}}`;
        box.append(el("div", {{style: "margin-bottom:4px"}}, line));
      }});
    }}

    async function selectItem(cid) {{
      currentId = cid;
      applyFilter();
      const data = await fetchJSON(`/api/item/${{encodeURIComponent(cid)}}`);
      currentDetail = data;
      renderLeftPane(data);
      updatePreview();
      document.querySelectorAll('input[name="fatal"]').forEach(el => {{ el.checked = false; }});
      document.getElementById("notes").value = "";
      if (data.active_approval) {{
        const app = data.active_approval;
        const checkedSet = new Set(app.checked_items || []);
        document.querySelectorAll('input[name="check"]').forEach(el => {{ el.checked = checkedSet.has(el.value); }});
        const fatalSet = new Set(app.fatal_errors || []);
        document.querySelectorAll('input[name="fatal"]').forEach(el => {{ el.checked = fatalSet.has(el.value); }});
        document.getElementById("notes").value = app.notes || "";
      }} else {{
        document.querySelectorAll('input[name="check"]').forEach(el => {{ el.checked = true; }});
      }}
      renderHistory(data.history || []);
    }}

    function moveStep(delta) {{
      if (!filtered.length) return;
      const idx = filtered.findIndex(x => x.custom_id === currentId);
      const next = idx < 0 ? 0 : Math.max(0, Math.min(filtered.length - 1, idx + delta));
      selectItem(filtered[next].custom_id);
    }}

    async function submitDecision(decision) {{
      if (!currentId) return;
      const reviewer = document.getElementById("reviewer").value.trim();
      if (!reviewer) {{ alert("请先填写审核人姓名"); return; }}
      const checked_items = [...document.querySelectorAll('input[name="check"]:checked')].map(x => x.value);
      let fatal_errors = [...document.querySelectorAll('input[name="fatal"]:checked')].map(x => x.value);
      if (decision === "approved") fatal_errors = [];
      const notes = document.getElementById("notes").value;
      try {{
        const res = await fetchJSON("/api/review", {{
          method: "POST",
          headers: {{"Content-Type": "application/json"}},
          body: JSON.stringify({{custom_id: currentId, decision, reviewer, checked_items, fatal_errors, notes}})
        }});
        document.getElementById("toast").textContent = `已写入 approvals.jsonl：${{res.record.word}} → ${{decision}}`;
        await reloadState(false);
        moveStep(1);
      }} catch (err) {{
        document.getElementById("toast").textContent = "保存失败：" + err.message;
      }}
    }}

    async function reloadState(autoSelect) {{
      const data = await fetchJSON("/api/items");
      allItems = data.items;
      renderStats(data.stats);
      applyFilter();
      if (autoSelect && filtered.length) {{
        await selectItem(filtered[0].custom_id);
      }} else if (currentId) {{
        const detail = await fetchJSON(`/api/item/${{encodeURIComponent(currentId)}}`);
        renderHistory(detail.history || []);
      }}
    }}

    initCheckboxes();
    document.getElementById("search").oninput = applyFilter;
    document.getElementById("filter-mode").onchange = applyFilter;
    document.getElementById("toggle-theme").onclick = () => {{ theme = theme === "light" ? "dark" : "light"; updatePreview(); }};
    document.getElementById("toggle-mode").onclick = () => {{ mode = mode === "app" ? "lookup" : "app"; updatePreview(); }};
    document.getElementById("toggle-font").onclick = () => {{ fontStyle = fontStyle === "editorial-serif" ? "editorial-sans" : "editorial-serif"; updatePreview(); }};
    document.getElementById("btn-approve").onclick = () => submitDecision("approved");
    document.getElementById("btn-reject").onclick = () => submitDecision("rejected");
    document.getElementById("btn-fatal").onclick = () => submitDecision("fatal");
    document.getElementById("btn-prev").onclick = () => moveStep(-1);
    document.getElementById("btn-next").onclick = () => moveStep(1);
    document.getElementById("btn-signoff").onclick = async () => {{
      const reviewer = document.getElementById("reviewer").value.trim();
      if (!reviewer) {{ alert("请先填写审核人姓名"); return; }}
      try {{
        const res = await fetchJSON("/api/signoff", {{
          method: "POST",
          headers: {{"Content-Type": "application/json"}},
          body: JSON.stringify({{reviewer, min_pass_rate: 0.95, min_reviewed: 1}})
        }});
        const s = res.signoff;
        alert(`batch_signoff.json 已生成！\\ngate_passed: ${{s.gate_passed}}\\nreviewed: ${{s.stats.reviewed_count}}\\nnon_fatal_rate: ${{(s.stats.non_fatal_rate*100).toFixed(1)}}%\\nsignoff_sha256: ${{s.signoff_sha256}}`);
      }} catch (err) {{
        alert("生成放行单失败：" + err.message);
      }}
    }};

    document.addEventListener("keydown", (e) => {{
      const tag = (e.target && e.target.tagName || "").toUpperCase();
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      const k = e.key.toLowerCase();
      if (k === "a") {{ e.preventDefault(); submitDecision("approved"); }}
      else if (k === "r") {{ e.preventDefault(); submitDecision("rejected"); }}
      else if (k === "f") {{ e.preventDefault(); submitDecision("fatal"); }}
      else if (k === "n" || e.key === "ArrowRight") {{ e.preventDefault(); moveStep(1); }}
      else if (k === "p" || e.key === "ArrowLeft") {{ e.preventDefault(); moveStep(-1); }}
    }});

    reloadState(true);
  </script>
</body>
</html>"""


def create_workbench_server(
    session: ReviewSession,
    *,
    port: int = 8765,
    default_reviewer: str = "maintainer",
) -> ThreadingHTTPServer:
    """Create a loopback-only (127.0.0.1) stdlib HTTP server for local offline review."""
    page_bytes = _workbench_page_html(default_reviewer).encode("utf-8")

    class WorkbenchHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            return

        def _send_bytes(self, status: int, content_type: str, payload: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(payload)

        def _send_json(self, status: int, data: dict[str, Any]) -> None:
            self._send_bytes(status, "application/json; charset=utf-8", json.dumps(data, ensure_ascii=False).encode("utf-8"))

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path
            if path == "/" or path == "/index.html":
                self._send_bytes(HTTPStatus.OK, "text/html; charset=utf-8", page_bytes)
            elif path == "/assets/MyDictionary.css":
                if not session.css_path.is_file():
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "MyDictionary.css not found"})
                    return
                self._send_bytes(HTTPStatus.OK, "text/css; charset=utf-8", session.css_path.read_bytes())
            elif path == "/api/items":
                self._send_json(HTTPStatus.OK, {"items": session.list_summary(), "stats": session.stats()})
            elif path.startswith("/api/item/"):
                cid = unquote(path[len("/api/item/"):])
                item = session.by_id.get(cid)
                if item is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "unknown custom_id"})
                    return
                self._send_json(HTTPStatus.OK, {
                    **item,
                    "active_approval": session.active_approvals.get(cid),
                    "history": session.approval_history.get(cid, []),
                })
            elif path.startswith("/preview/"):
                cid = unquote(path[len("/preview/"):])
                item = session.by_id.get(cid)
                if item is None:
                    self._send_bytes(HTTPStatus.NOT_FOUND, "text/plain; charset=utf-8", b"Not found")
                    return
                qs = parse_qs(parsed.query)
                theme = qs.get("theme", ["light"])[0]
                mode = qs.get("mode", ["app"])[0]
                font_style = qs.get("font", ["editorial-serif"])[0]
                rendered = render_candidate_preview_html(item, theme=theme, mode=mode, font_style=font_style)
                self._send_bytes(HTTPStatus.OK, "text/html; charset=utf-8", rendered.encode("utf-8"))
            else:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            try:
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
            except (ValueError, UnicodeDecodeError) as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"invalid JSON body: {exc}"})
                return

            if parsed.path == "/api/review":
                try:
                    record = session.record_decision(
                        body.get("custom_id", ""),
                        decision=body.get("decision", ""),
                        reviewer=body.get("reviewer", ""),
                        checked_items=body.get("checked_items"),
                        fatal_errors=body.get("fatal_errors"),
                        notes=body.get("notes", ""),
                    )
                    self._send_json(HTTPStatus.OK, {"record": record, "stats": session.stats()})
                except ValueError as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            elif parsed.path == "/api/signoff":
                try:
                    signoff = session.generate_batch_signoff(
                        reviewer=body.get("reviewer", ""),
                        min_pass_rate=float(body.get("min_pass_rate", 0.95)),
                        min_reviewed=int(body.get("min_reviewed", 1)),
                        notes=body.get("notes", ""),
                    )
                    self._send_json(HTTPStatus.OK, {"signoff": signoff})
                except (ValueError, TypeError) as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            else:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})

    return ThreadingHTTPServer(("127.0.0.1", port), WorkbenchHandler)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    serve = sub.add_parser("serve", help="Start loopback-only (127.0.0.1) offline review workbench")
    serve.add_argument("review_dir", type=Path, help="Output directory from pipeline_v2 collect")
    serve.add_argument("--requests-dir", type=Path, help="Optional verified requests directory")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--reviewer", default="maintainer")

    sign = sub.add_parser("signoff", help="Generate batch_signoff.json from recorded approvals.jsonl")
    sign.add_argument("review_dir", type=Path)
    sign.add_argument("--reviewer", required=True)
    sign.add_argument("--min-pass-rate", type=float, default=0.95)
    sign.add_argument("--min-reviewed", type=int, default=1)
    sign.add_argument("--notes", default="")

    verify = sub.add_parser("verify-signoff", help="Cryptographically verify batch_signoff.json")
    verify.add_argument("review_dir", type=Path)

    args = parser.parse_args()
    if args.command == "verify-signoff":
        print(encode(verify_batch_signoff(args.review_dir)))
        return
    if args.command == "signoff":
        session = ReviewSession(args.review_dir)
        result = session.generate_batch_signoff(
            reviewer=args.reviewer,
            min_pass_rate=args.min_pass_rate,
            min_reviewed=args.min_reviewed,
            notes=args.notes,
        )
        print(encode(result))
        return

    session = ReviewSession(args.review_dir, requests_dir=args.requests_dir)
    server = create_workbench_server(session, port=args.port, default_reviewer=args.reviewer)
    host, actual_port = server.server_address
    print(f"Offline Semantic Review Workbench listening at http://{host}:{actual_port}/ (127.0.0.1 only, Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
