"""Cryptographically gated offline multi-format exporter for verified semantic v2.2 packs.

Enforces mandatory review_workbench.verify_signoff() before emitting any artifact.
Outputs 4 standalone formats + SHA256SUMS.txt into a new or specified work/dist directory:
  1. macOS native .dictionary (compiled via Dictionary Development Kit) + .zip
  2. Verified offline SQLite database (entries + inflections + meta with full SHA-256 provenance)
  3. Standard MDict source bundle (.mdx.txt + standalone .css)
  4. Single-file interactive offline HTML trial booklet

Zero external network calls. Strictly separates BNC and frq (当代语料); zero COCA or third-party
trademarks in visible output.
"""

from __future__ import annotations

import argparse
from collections import OrderedDict
from datetime import datetime, timezone
import html
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import tempfile
from typing import Any
from xml.sax.saxutils import escape, quoteattr

from .candidate_v2 import validate_candidate
from .raw_snapshot import digest
from .review_workbench import ETYMOLOGY_KIND_LABELS, POS_CN_LABELS, ReviewSession, verify_signoff

BUNDLE_IDENTIFIER = "com.ecdict.macos.sample500"
DISPLAY_NAME = "ECDICT 精编试读版（500词）"
BUNDLE_VERSION = "0.1.0-sample500"
DDK_TOOL_DIR = Path("/Applications/Utilities/Dictionary Development Kit")
DDK_BUILD_SCRIPT = DDK_TOOL_DIR / "bin" / "build_dict.sh"

CIRCLED_NUMS = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
XML_ILLEGAL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")
FEATURED_WORDS: tuple[str, ...] = (
    "paleontology",
    "release",
    "equilibrium",
    "bank",
    "break",
    "depreciation",
    "discretionary",
    "protocol",
    "algorithm",
    "hypothesis",
)

LICENSE_NOTICE_PLAIN = (
    "ECDICT 精编学习试读版（500 核心词，AI 辅助精编）。"
    "上游基础语料源自 skywind3000/ECDICT，Copyright (c) 2017 Linwei 及社区贡献者（MIT License）；"
    "英文参考释义遵循 Princeton WordNet License。"
    "本试读版为独立开源衍生版本，与上游原作者及任何操作系统或商业词典出版商无隶属或官方背书关系。"
)


def _clean_xml_text(text: str) -> str:
    return XML_ILLEGAL_RE.sub("", text)


def _sense_num_badge(num: int) -> str:
    if 1 <= num <= len(CIRCLED_NUMS):
        return CIRCLED_NUMS[num - 1]
    return f"{num}."


def _escape_gloss_xhtml(text: str) -> str:
    return escape(_clean_xml_text(text)).replace("；", '<span class="sep">；</span>')


def _safe_entry_id(word: str, index: int) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", word).strip("_")[:48] or "entry"
    return f"e_{index:04d}_{slug}"


def load_verified_pack(review_dir: Path) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    """Verify cryptographic signoff and return approved entries, manifest, and signoff metadata.

    Raises ValueError / FileNotFoundError if signoff is missing, tampered, failed gate, or if any
    entry in review.jsonl lacks an active hash-bound approval.
    """
    review_dir = Path(review_dir)
    verification = verify_signoff(review_dir)
    if not verification.get("verified"):
        raise ValueError("batch_signoff.json verification failed")
    if not verification.get("gate_passed"):
        raise ValueError("batch_signoff.json did not pass quality gate; export aborted")

    session = ReviewSession(review_dir)
    signoff = json.loads(session.signoff_path.read_text(encoding="utf-8"))
    if session.stale_approvals:
        raise ValueError("stale hash-mismatched approvals present; re-sign cleanly before export")

    approved_items: list[dict[str, Any]] = []
    reviewed_hashes = signoff.get("reviewed_candidate_hashes", {})
    for item in session.items:
        cid = item["custom_id"]
        active = session.active_approvals.get(cid)
        if active is None:
            raise ValueError(f"unreviewed needs_review entry blocked from export: {item['word']} ({cid})")
        if active.get("decision") != "approved":
            raise ValueError(f"non-approved entry ({active.get('decision')}) blocked from export: {item['word']} ({cid})")
        binding = reviewed_hashes.get(cid)
        if not binding or binding.get("candidate_sha256") != item["candidate_sha256"] or binding.get("decision") != "approved":
            raise ValueError(f"signoff hash binding mismatch for {item['word']} ({cid})")
        validate_candidate(item["candidate"])
        approved_items.append(item)

    if not approved_items:
        raise ValueError("no approved entries available for export")
    return approved_items, session.manifest, signoff


def build_standalone_css(*, include_lookup_client_panel: bool = True) -> str:
    """Four-level monochrome hardcover CSS inspired by MyDictionary.css (zero trademarks)."""
    panel_selector = ".apple_client-panel" if include_lookup_client_panel else ".lookup-panel"
    namespace_line = (
        '@namespace d url(http://www.apple.com/DTDs/DictionaryService-1.0.rng);\n'
        if include_lookup_client_panel
        else ""
    )
    d_entry_rules = (
        "d|entry {\n  display: block;\n  padding: 0;\n}\n\n"
        "d|entry + d|entry {\n  margin-top: 8px;\n  border-top: 1px solid var(--fg-rule);\n}\n\n"
        if include_lookup_client_panel
        else ""
    )
    return f"""@charset "UTF-8";
{namespace_line}
/* =========================================================================
   ECDICT 精编试读版（500词）— 四级纸墨精装辞书排版（支持亮/暗色与窄浮窗）
   ========================================================================= */

html {{
  color-scheme: light dark;
}}

:root {{
  --fg-primary: rgb(18, 18, 18);
  --fg-secondary: rgb(102, 102, 102);
  --fg-tertiary: rgb(152, 152, 152);
  --fg-rule: rgb(222, 222, 222);
  --fg-dot: rgb(204, 204, 204);
  --tag-bg: rgba(0, 0, 0, 0.065);
  --tag-fg: rgb(78, 78, 78);
  --font-headword: ui-serif, Georgia, "Times New Roman", "Songti SC", "STSong", serif;
  --font-ipa: system-ui, BlinkMacSystemFont, "Helvetica Neue", "Lucida Grande", sans-serif;
  --font-ui: "Helvetica Neue", system-ui, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", sans-serif;
  --font-gloss-serif: ui-serif, "Songti SC", "STSong", Georgia, serif;
  --font-gloss-sans: "PingFang SC", "Hiragino Sans GB", system-ui, "Helvetica Neue", sans-serif;
}}

@media (prefers-color-scheme: dark) {{
  :root {{
    --fg-primary: rgb(242, 242, 242);
    --fg-secondary: rgb(160, 160, 160);
    --fg-tertiary: rgb(112, 112, 112);
    --fg-rule: rgb(61, 61, 61);
    --fg-dot: rgb(88, 88, 88);
    --tag-bg: rgba(255, 255, 255, 0.11);
    --tag-fg: rgba(255, 255, 255, 0.78);
  }}
}}

body {{
  margin: 0;
  padding: 0;
  box-sizing: border-box;
  color: var(--fg-primary);
  font-family: var(--font-ui);
  text-rendering: optimizeLegibility;
}}

{d_entry_rules}.entry-root {{
  display: block;
  box-sizing: border-box;
  --font-gloss: var(--font-gloss-serif);
  --gloss-weight: 500;
  --num-font: var(--font-ui);
  padding: 24px 30px 26px;
  color: var(--fg-primary);
  font-family: var(--font-ui);
  font-size: 14.5px;
  line-height: 1.54;
  font-feature-settings: "halt";
  text-rendering: optimizeLegibility;
}}

.entry-root.entry-style-editorial-sans {{
  --font-gloss: var(--font-gloss-sans);
}}

.entry-header {{
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  column-gap: 11px;
  row-gap: 4px;
  margin: 0 0 14px;
}}

.headword {{
  margin: 0;
  font-family: var(--font-headword);
  font-size: 23px;
  font-weight: 500;
  line-height: 1.2;
  color: var(--fg-primary);
  overflow-wrap: anywhere;
}}

.pronunciation {{
  margin: 0;
  display: inline-flex;
  flex-wrap: wrap;
  align-items: baseline;
  font-family: var(--font-ipa);
  font-size: 14.5px;
  font-weight: 400;
  line-height: 1.35;
  color: var(--fg-secondary);
  font-feature-settings: "ss07";
  font-variant-ligatures: none;
  font-synthesis: none;
}}

.ipa-unit {{ white-space: nowrap; }}
.ipa-pipe {{ color: var(--fg-tertiary); user-select: none; }}
.ipa-pipe-open {{ margin-right: 4px; }}
.ipa-pipe-close {{ margin-left: 4px; }}
.ipa-sep {{ color: var(--fg-tertiary); margin: 0 6px 0 2px; }}

.badges {{
  display: inline-flex;
  flex-wrap: wrap;
  gap: 5px;
}}

.badge {{
  display: inline-block;
  padding: 1px 7px;
  border: 1px solid var(--fg-rule);
  border-radius: 999px;
  color: var(--fg-secondary);
  font-size: 11px;
  font-weight: 500;
}}

.pos-section {{ display: block; }}
.pos-section + .pos-section {{ margin-top: 15px; }}

.pos-heading {{
  margin: 0 0 6px;
  font-family: var(--font-ui);
  font-size: 14px;
  font-weight: 500;
  line-height: 1.35;
  color: var(--fg-secondary);
}}

.pos-letter {{ font-weight: 700; margin-right: 4px; }}
.pos-cn {{ font-weight: 400; font-size: 12.5px; color: var(--fg-tertiary); margin-left: 6px; }}

.sense-list {{ list-style: none; margin: 0; padding: 0 0 0 10px; }}

.sense-item {{
  display: grid;
  grid-template-columns: 20px minmax(0, 1fr);
  align-items: baseline;
  column-gap: 4px;
}}

.sense-item + .sense-item {{ margin-top: 8px; }}

.sense-num {{
  font-family: var(--num-font);
  font-size: 14px;
  color: var(--fg-secondary);
  user-select: none;
}}

.semantic-content {{ min-width: 0; }}

.gloss {{
  display: block;
  font-family: var(--font-gloss);
  font-size: 15.5px;
  font-weight: var(--gloss-weight);
  color: var(--fg-primary);
  line-height: 1.56;
  font-feature-settings: "halt";
  line-break: strict;
}}

.gloss .sep {{
  font-weight: 400;
  color: var(--fg-tertiary);
  margin-right: -0.22em;
}}

.semantic-domain {{
  display: inline-block;
  margin-right: 5px;
  font-family: var(--font-ui);
  font-size: 12px;
  font-weight: 600;
  color: var(--fg-tertiary);
}}

.english-definition {{
  display: block;
  margin: 2px 0 0;
  font-family: var(--font-ui);
  font-size: 13px;
  line-height: 1.44;
  color: var(--fg-secondary);
}}

.semantic-example {{
  display: block;
  margin: 6px 0 2px;
  padding-left: 9px;
  border-left: 2px solid var(--fg-rule);
  font-family: var(--font-ui);
  font-size: 12.5px;
  line-height: 1.46;
  color: var(--fg-secondary);
}}

.example-english {{ display: block; color: var(--fg-primary); }}
.example-chinese {{ display: block; color: var(--fg-secondary); }}

.semantic-collocations {{
  margin-top: 5px;
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 4px 8px;
  font-size: 12px;
  color: var(--fg-secondary);
}}

.colloc-label {{
  padding: 0.5px 5px;
  border-radius: 3px;
  background: var(--tag-bg);
  color: var(--tag-fg);
  font-size: 10px;
  font-weight: 500;
}}

.collocation-chip {{ display: inline-block; }}
.collocation-phrase {{ color: var(--fg-primary); font-weight: 500; }}
.collocation-cn {{ color: var(--fg-tertiary); margin-left: 3px; }}

.usage-note {{
  display: block;
  margin-top: 3px;
  font-size: 12px;
  color: var(--fg-tertiary);
}}

.etymology-block {{
  margin-top: 15px;
  padding-top: 11px;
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

.etym-morpheme {{ color: var(--fg-primary); font-weight: 600; }}
.etym-kind {{ font-size: 10.5px; color: var(--fg-tertiary); }}
.etym-meaning {{ color: var(--fg-secondary); }}
.etym-plus {{ color: var(--fg-tertiary); font-size: 11px; }}
.etym-summary {{ margin: 5px 0 0; color: var(--fg-secondary); font-size: 12px; line-height: 1.48; }}

.entry-footer {{
  margin-top: 15px;
  padding-top: 11px;
  border-top: 1px solid var(--fg-rule);
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-family: var(--font-ui);
  font-size: 12.5px;
  line-height: 1.52;
  color: var(--fg-secondary);
}}

.footer-row {{
  display: grid;
  grid-template-columns: max-content minmax(0, 1fr);
  align-items: start;
  column-gap: 8px;
}}

.footer-k {{
  display: inline-block;
  margin-top: 1.5px;
  padding: 1px 6px;
  border-radius: 3px;
  background: var(--tag-bg);
  color: var(--tag-fg);
  font-size: 10.5px;
  font-weight: 500;
  line-height: 1.3;
  white-space: nowrap;
}}

.footer-v {{ color: var(--fg-secondary); min-width: 0; }}
.inflect-item, .exam-item, .index-item {{ display: inline-block; vertical-align: top; }}
.index-frequency {{ font-variant-numeric: tabular-nums; }}
.inflect-role {{ color: var(--fg-tertiary); margin-right: 4px; }}
.inflect-word {{ color: var(--fg-primary); font-weight: 500; }}
.dot-sep {{ color: var(--fg-dot); margin: 0 5px; }}

/* Compact narrow popover mode (380px Look Up panel) */
{panel_selector} .entry-root {{
  padding: 10px 14px 12px;
  font-size: 13px;
  line-height: 1.42;
}}

{panel_selector} .entry-header {{ column-gap: 8px; margin-bottom: 8px; }}
{panel_selector} .headword {{ font-size: 17.5px; }}
{panel_selector} .pronunciation {{ font-size: 12.5px; }}
{panel_selector} .pos-section + .pos-section {{ margin-top: 8px; }}
{panel_selector} .pos-heading {{ margin: 0 0 3px; font-size: 12.5px; }}
{panel_selector} .pos-letter, {panel_selector} .pos-cn {{ display: none; }}
{panel_selector} .sense-list {{ padding-left: 0; }}
{panel_selector} .sense-item {{ grid-template-columns: 16px minmax(0, 1fr); column-gap: 2px; }}
{panel_selector} .sense-item + .sense-item {{ margin-top: 4px; }}
{panel_selector} .sense-num {{ font-size: 12px; }}
{panel_selector} .gloss {{ font-size: 14px; line-height: 1.44; }}
{panel_selector} .english-definition {{ font-size: 12px; }}
{panel_selector} .semantic-example {{ margin: 4px 0 1px; font-size: 11.5px; }}
{panel_selector} .semantic-collocations {{ font-size: 11px; margin-top: 3px; }}
{panel_selector} .etymology-block {{ margin-top: 9px; padding-top: 7px; font-size: 11.5px; }}
{panel_selector} .etym-summary {{ font-size: 11px; margin-top: 3px; }}
{panel_selector} .entry-footer {{ margin-top: 9px; padding-top: 7px; gap: 4px; font-size: 11.5px; }}
{panel_selector} .footer-k {{ font-size: 10px; }}

/* Front Matter */
.front-matter {{ max-width: 46em; line-height: 1.64; }}
.front-header {{
  display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 10px;
  padding-bottom: 10px; border-bottom: 1px solid var(--fg-rule); margin-bottom: 12px;
}}
.front-version {{ font-size: 12.5px; color: var(--fg-tertiary); }}
.front-lead {{ margin: 0 0 12px; color: var(--fg-secondary); font-size: 13.5px; }}
.front-section + .front-section {{ margin-top: 12px; padding-top: 10px; border-top: 1px solid var(--fg-rule); }}
.front-matter h2 {{ margin: 0 0 5px; font-family: var(--font-headword); font-size: 15px; font-weight: 700; color: var(--fg-primary); }}
.front-matter p, .front-matter ul {{ margin: 4px 0; color: var(--fg-secondary); font-size: 13px; }}
.front-matter ul {{ padding-left: 1.3em; }}
.front-matter li {{ margin: 3px 0; }}
.front-matter strong {{ color: var(--fg-primary); font-weight: 600; }}
"""


def render_entry_inner_xhtml(candidate: dict[str, Any]) -> str:
    """Render a verified v2.2 candidate to clean, trademark-free XHTML."""
    word = _clean_xml_text(candidate["word"])
    word_html = f'<h1 class="headword">{escape(word)}</h1>'

    pron_parts = []
    for pron in candidate.get("pronunciation", []):
        raw_ipa = _clean_xml_text(pron["ipa"].strip("/"))
        if not raw_ipa:
            continue
        pron_parts.append(
            '<span class="ipa-unit">'
            '<span class="ipa-pipe ipa-pipe-open">|</span>'
            f'<span class="ipa">{escape(raw_ipa)}</span>'
            '<span class="ipa-pipe ipa-pipe-close">|</span>'
            "</span>"
        )
    pron_html = (
        f'<div class="pronunciation">{"<span class=\"ipa-sep\">·</span>".join(pron_parts)}</div>'
        if pron_parts
        else ""
    )

    freq = candidate.get("frequency") or {}
    badges = []
    if freq.get("oxford_3000"):
        badges.append('<span class="badge">核心 3000</span>')
    if freq.get("collins") is not None and int(freq["collins"]) > 0:
        badges.append(f'<span class="badge">星级 {int(freq["collins"])}★</span>')
    badges_html = f'<span class="badges">{"".join(badges)}</span>' if badges else ""

    grouped: OrderedDict[str, list[dict[str, Any]]] = OrderedDict()
    for sense in candidate.get("senses", []):
        grouped.setdefault(sense["pos"], []).append(sense)

    pos_sections = []
    for idx, (pos, senses) in enumerate(grouped.items()):
        cn_label = POS_CN_LABELS.get(pos, "")
        cn_html = f'<span class="pos-cn">{escape(cn_label)}</span>' if cn_label else ""
        letter_html = f'<span class="pos-letter">{chr(65 + idx)}.</span>' if len(grouped) > 1 else ""
        sense_items = []
        for sense in senses:
            num_html = f'<span class="sense-num">{_sense_num_badge(sense["sense_number"])}</span>'
            dom = sense.get("domain")
            dom_html = f'<span class="semantic-domain">[{escape(_clean_xml_text(dom))}]</span>' if dom else ""
            cn_def = f'<span class="gloss">{dom_html}{_escape_gloss_xhtml(sense["chinese_definition"])}</span>'
            en_def = f'<span class="english-definition">{escape(_clean_xml_text(sense["english_definition"]))}</span>'

            ex_blocks = []
            for ex in sense.get("examples", []):
                ex_blocks.append(
                    '<div class="semantic-example">'
                    f'<span class="example-english">{escape(_clean_xml_text(ex["english"]))}</span>'
                    f'<span class="example-chinese">{escape(_clean_xml_text(ex["chinese"]))}</span>'
                    "</div>"
                )

            col_items = []
            for col in sense.get("collocations") or []:
                col_items.append(
                    '<span class="collocation-chip">'
                    f'<span class="collocation-phrase">{escape(_clean_xml_text(col["phrase"]))}</span>'
                    f'<span class="collocation-cn">{escape(_clean_xml_text(col["chinese"]))}</span>'
                    "</span>"
                )
            col_html = (
                f'<div class="semantic-collocations"><span class="colloc-label">搭配</span>{"".join(col_items)}</div>'
                if col_items
                else ""
            )

            note_html = "".join(
                f'<span class="usage-note">注：{escape(_clean_xml_text(note))}</span>'
                for note in sense.get("usage_notes", [])
            )

            sense_items.append(
                f'<li class="sense-item">{num_html}'
                f'<div class="semantic-content">{cn_def}{en_def}{"".join(ex_blocks)}{col_html}{note_html}</div>'
                "</li>"
            )
        pos_sections.append(
            '<section class="pos-section">'
            f'<h2 class="pos-heading">{letter_html}{escape(pos)}{cn_html}</h2>'
            f'<ol class="sense-list">{"".join(sense_items)}</ol>'
            "</section>"
        )

    etym = candidate.get("etymology")
    etym_html = ""
    if isinstance(etym, dict) and etym.get("parts"):
        part_chips = []
        for piece in etym["parts"]:
            kind_cn = ETYMOLOGY_KIND_LABELS.get(piece.get("kind", ""), piece.get("kind", ""))
            part_chips.append(
                '<span class="etym-part">'
                f'<span class="etym-morpheme">{escape(_clean_xml_text(piece["part"]))}</span>'
                f'<span class="etym-kind">{escape(kind_cn)}</span>'
                f'<span class="etym-meaning">{escape(_clean_xml_text(piece["meaning"]))}</span>'
                "</span>"
            )
        etym_html = (
            '<section class="etymology-block">'
            '<div class="footer-row">'
            '<span class="footer-k">构词</span>'
            '<div class="footer-v">'
            f'<div class="etym-parts">{"<span class=\"etym-plus\">+</span>".join(part_chips)}</div>'
            f'<p class="etym-summary">{escape(_clean_xml_text(etym.get("summary", "")))}</p>'
            "</div></div></section>"
        )

    footer_rows = []
    morph = candidate.get("morphology") or []
    if morph:
        morph_bits = [
            f'<span class="inflect-item"><span class="inflect-role">{escape(m["label"])}</span>'
            f'<span class="inflect-word">{escape(_clean_xml_text(m["form"]))}</span></span>'
            for m in morph
        ]
        footer_rows.append(
            '<div class="footer-row"><span class="footer-k">词形</span>'
            f'<div class="footer-v">{"<span class=\"dot-sep\">·</span>".join(morph_bits)}</div></div>'
        )

    exam_tags = candidate.get("exam_tags") or []
    if exam_tags:
        exam_bits = [f'<span class="exam-item">{escape(t)}</span>' for t in exam_tags]
        footer_rows.append(
            '<div class="footer-row"><span class="footer-k">大纲</span>'
            f'<div class="footer-v">{"<span class=\"dot-sep\">·</span>".join(exam_bits)}</div></div>'
        )

    # Strictly distinguish BNC and frq (当代语料); NEVER emit COCA
    freq_bits = []
    if freq.get("bnc") is not None:
        freq_bits.append(f'<span class="index-item index-frequency">BNC {int(freq["bnc"])}</span>')
    if freq.get("frq") is not None:
        freq_bits.append(f'<span class="index-item index-frequency">当代语料 {int(freq["frq"])}</span>')
    if freq_bits:
        footer_rows.append(
            '<div class="footer-row"><span class="footer-k">索引</span>'
            f'<div class="footer-v">{"<span class=\"dot-sep\">·</span>".join(freq_bits)}</div></div>'
        )

    footer_html = f'<footer class="entry-footer">{"".join(footer_rows)}</footer>' if footer_rows else ""

    return (
        '<div class="entry-root">'
        f'<header class="entry-header">{word_html}{pron_html}{badges_html}</header>'
        f'{"".join(pos_sections)}'
        f"{etym_html}"
        f"{footer_html}"
        "</div>"
    )


def render_front_matter_xhtml(entry_count: int, signoff: dict[str, Any]) -> str:
    sign_short = signoff["signoff_sha256"][:16]
    return (
        '<div class="entry-root front-matter">'
        '<header class="front-header">'
        f'<h1 class="headword">{escape(DISPLAY_NAME)}</h1>'
        f'<span class="front-version">v{escape(BUNDLE_VERSION)}</span>'
        "</header>"
        f'<p class="front-lead">ECDICT 精编学习试读版（{entry_count} 核心词，AI 辅助精编），采用独立标识符 '
        f'<code>{escape(BUNDLE_IDENTIFIER)}</code>，可与 340 万词全量开源词典完全并存、互不覆盖。</p>'
        '<section class="front-section">'
        "<h2>内容特色（schema-v2.2）</h2>"
        "<ul>"
        "<li><strong>语义分级义项</strong>：按英文真实语义重构词性与义项边界，辅以简洁原创学习者英文释义。</li>"
        "<li><strong>原创双语例句与高频搭配</strong>：每词提供 1–2 条现代地道双语例句及高频自然搭配。</li>"
        "<li><strong>透明构词拆解</strong>：针对构词透明的学术/多音节词（如 paleontology、equilibrium、depreciation）提供拉丁/希腊词根词缀拆解；基础单音节词留空，严禁伪词源。</li>"
        "</ul>"
        "</section>"
        '<section class="front-section">'
        "<h2>索引与词频口径</h2>"
        "<ul>"
        "<li><strong>核心 3000 / 星级 1★–5★</strong>：继承自上游 ECDICT 核心词与星级标记，星数越高越常用。</li>"
        "<li><strong>BNC</strong>：英国国家语料库（British National Corpus）词频排名，数字越小越常见。</li>"
        "<li><strong>当代语料</strong>：ECDICT 当代语料库（frq）词频排名，与 BNC 严格区分。</li>"
        "</ul>"
        "</section>"
        '<section class="front-section">'
        "<h2>版权、许可与非官方声明</h2>"
        "<p>上游词典基础数据源自开源项目 skywind3000/ECDICT，保留 <strong>Copyright (c) 2017 Linwei</strong> 及社区贡献者之 <strong>MIT License</strong> 许可；"
        "上游英文释义参考保留 <strong>Princeton WordNet License</strong> 版权声明。</p>"
        "<p>本试读版经离线语义管线 AI 辅助精编与维护者复核放行（放行哈希前缀 "
        f"<code>{escape(sign_short)}</code>），为独立非官方开源衍生词库，与上游原作者及任何操作系统或商业词典出版商无隶属或官方背书关系。</p>"
        "</section>"
        "</div>"
    )


def render_dictionary_xml(items: list[dict[str, Any]], signoff: dict[str, Any]) -> str:
    """Build complete well-formed macOS DictionaryServices XHTML source XML."""
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>\n',
        '<d:dictionary xmlns="http://www.w3.org/1999/xhtml" '
        'xmlns:d="http://www.apple.com/DTDs/DictionaryService-1.0.rng">\n',
        '<d:entry id="front_back_matter" d:title="关于 ECDICT 精编试读版（500词）">\n',
        render_front_matter_xhtml(len(items), signoff),
        "\n</d:entry>\n",
    ]
    headword_set = {item["candidate"]["word"].lower() for item in items}
    for idx, item in enumerate(items, 1):
        cand = item["candidate"]
        word = _clean_xml_text(cand["word"])
        eid = _safe_entry_id(word, idx)
        indexes = [f'<d:index d:value={quoteattr(word)}/>']
        seen_idx = {word.lower()}
        for morph in cand.get("morphology") or []:
            form = _clean_xml_text(morph["form"]).strip()
            low = form.lower()
            if form and low not in seen_idx and low not in headword_set:
                indexes.append(f'<d:index d:value={quoteattr(form)} d:title={quoteattr(f"{form} ({word})")}/>')
                seen_idx.add(low)
        parts.append(
            f'<d:entry id={quoteattr(eid)} d:title={quoteattr(word)}>\n'
            f'{"".join(indexes)}\n'
            f'{render_entry_inner_xhtml(cand)}\n'
            "</d:entry>\n"
        )
    parts.append("</d:dictionary>\n")
    return "".join(parts)


def render_info_plist() -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
\t<key>CFBundleDevelopmentRegion</key>
\t<string>English</string>
\t<key>CFBundleIdentifier</key>
\t<string>{escape(BUNDLE_IDENTIFIER)}</string>
\t<key>CFBundleDisplayName</key>
\t<string>{escape(DISPLAY_NAME)}</string>
\t<key>CFBundleName</key>
\t<string>{escape(DISPLAY_NAME)}</string>
\t<key>CFBundleShortVersionString</key>
\t<string>{escape(BUNDLE_VERSION)}</string>
\t<key>DCSDictionaryCopyright</key>
\t<string>{escape(LICENSE_NOTICE_PLAIN)}</string>
\t<key>DCSDictionaryManufacturerName</key>
\t<string>ECDICT Community</string>
\t<key>DCSDictionaryFrontMatterReferenceID</key>
\t<string>front_back_matter</string>
\t<key>DCSDictionaryUseSystemAppearance</key>
\t<true/>
</dict>
</plist>
"""


def export_sqlite(
    items: list[dict[str, Any]],
    manifest: dict[str, Any],
    signoff: dict[str, Any],
    output_sqlite: Path,
) -> Path:
    """Write verified offline SQLite database (entries, inflections, meta)."""
    if output_sqlite.exists():
        output_sqlite.unlink()
    output_sqlite.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(output_sqlite)
    try:
        with conn:
            conn.executescript(
                """
                CREATE TABLE meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE entries (
                    word TEXT PRIMARY KEY,
                    word_lower TEXT NOT NULL,
                    custom_id TEXT NOT NULL UNIQUE,
                    candidate_sha256 TEXT NOT NULL,
                    schema_version TEXT NOT NULL,
                    ipa TEXT NOT NULL,
                    bnc INTEGER,
                    frq INTEGER,
                    collins INTEGER,
                    core_3000 INTEGER NOT NULL,
                    exam_tags TEXT NOT NULL,
                    has_etymology INTEGER NOT NULL,
                    sense_count INTEGER NOT NULL,
                    example_count INTEGER NOT NULL,
                    collocation_count INTEGER NOT NULL,
                    payload_json TEXT NOT NULL
                );
                CREATE TABLE inflections (
                    form_lower TEXT NOT NULL,
                    word TEXT NOT NULL,
                    label TEXT NOT NULL,
                    PRIMARY KEY (form_lower, word, label)
                );
                CREATE INDEX idx_entries_word_lower ON entries(word_lower);
                CREATE INDEX idx_entries_bnc ON entries(bnc);
                CREATE INDEX idx_entries_frq ON entries(frq);
                CREATE INDEX idx_inflections_form ON inflections(form_lower);
                """
            )
            meta_rows = [
                ("bundle_id", BUNDLE_IDENTIFIER),
                ("display_name", DISPLAY_NAME),
                ("version", BUNDLE_VERSION),
                ("schema_version", "2.2"),
                ("entry_count", str(len(items))),
                ("snapshot_sha256", manifest["snapshot_sha256"]),
                ("requests_sha256", manifest["requests_sha256"]),
                ("review_sha256", manifest["review_sha256"]),
                ("approvals_sha256", signoff["approvals_sha256"]),
                ("signoff_sha256", signoff["signoff_sha256"]),
                ("reviewer", signoff["reviewer"]),
                ("signed_at", signoff["signed_at"]),
                ("signoff_notes", signoff.get("notes", "")),
                ("exported_at", datetime.now(timezone.utc).isoformat()),
                ("license_notice", LICENSE_NOTICE_PLAIN),
            ]
            conn.executemany("INSERT INTO meta(key, value) VALUES (?, ?)", meta_rows)

            entry_rows = []
            inflect_rows = set()
            for item in items:
                cand = item["candidate"]
                freq = cand.get("frequency") or {}
                ipa = "; ".join(p["ipa"] for p in cand.get("pronunciation", []))
                ex_cnt = sum(len(s.get("examples", [])) for s in cand["senses"])
                col_cnt = sum(len(s.get("collocations") or []) for s in cand["senses"])
                entry_rows.append((
                    cand["word"],
                    cand["word"].lower(),
                    item["custom_id"],
                    item["candidate_sha256"],
                    cand["schema_version"],
                    ipa,
                    freq.get("bnc"),
                    freq.get("frq"),
                    freq.get("collins"),
                    1 if freq.get("oxford_3000") else 0,
                    json.dumps(cand.get("exam_tags", []), ensure_ascii=False),
                    1 if cand.get("etymology") else 0,
                    len(cand["senses"]),
                    ex_cnt,
                    col_cnt,
                    json.dumps(cand, ensure_ascii=False, sort_keys=True, separators=(",", ":")),
                ))
                for m in cand.get("morphology") or []:
                    form = m["form"].strip().lower()
                    if form:
                        inflect_rows.add((form, cand["word"], m["label"]))

            conn.executemany(
                """
                INSERT INTO entries(
                    word, word_lower, custom_id, candidate_sha256, schema_version,
                    ipa, bnc, frq, collins, core_3000, exam_tags, has_etymology,
                    sense_count, example_count, collocation_count, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                entry_rows,
            )
            conn.executemany(
                "INSERT OR IGNORE INTO inflections(form_lower, word, label) VALUES (?, ?, ?)",
                sorted(inflect_rows),
            )
    finally:
        conn.close()
    return output_sqlite


def export_mdict_source(
    items: list[dict[str, Any]],
    signoff: dict[str, Any],
    mdx_txt_path: Path,
    css_path: Path,
) -> tuple[Path, Path]:
    """Export standard MDict source (.mdx.txt using </> terminator) + standalone CSS."""
    css_name = css_path.name
    css_path.write_text(build_standalone_css(include_lookup_client_panel=False), encoding="utf-8", newline="\n")

    headwords = {item["candidate"]["word"].lower() for item in items}
    link_tag = f'<link rel="stylesheet" type="text/css" href="{escape(css_name)}"/>'
    blocks = [
        f"关于本词典\n{link_tag}\n{render_front_matter_xhtml(len(items), signoff)}\n</>\n"
    ]
    redirect_seen: set[str] = set()
    for item in items:
        cand = item["candidate"]
        word = _clean_xml_text(cand["word"])
        blocks.append(f"{word}\n{link_tag}\n{render_entry_inner_xhtml(cand)}\n</>\n")
        for m in cand.get("morphology") or []:
            form = _clean_xml_text(m["form"]).strip()
            low = form.lower()
            if form and low not in headwords and low not in redirect_seen:
                blocks.append(f"{form}\n@@@LINK={word}\n</>\n")
                redirect_seen.add(low)

    mdx_txt_path.write_text("".join(blocks), encoding="utf-8", newline="\n")
    return mdx_txt_path, css_path


def export_html_booklet(
    items: list[dict[str, Any]],
    signoff: dict[str, Any],
    output_html: Path,
) -> Path:
    """Export a 100% offline single-file interactive HTML trial booklet."""
    css_text = build_standalone_css(include_lookup_client_panel=False)
    etym_total = sum(1 for it in items if it["candidate"].get("etymology"))
    col_total = sum(1 for it in items if any(s.get("collocations") for s in it["candidate"]["senses"]))
    ex_total = sum(len(s.get("examples", [])) for it in items for s in it["candidate"]["senses"])

    records = []
    for it in items:
        c = it["candidate"]
        etym = c.get("etymology")
        etym_search = ""
        if isinstance(etym, dict):
            etym_search = " ".join(p["part"] + " " + p["meaning"] for p in etym.get("parts", [])) + " " + etym.get("summary", "")
        morph_search = " ".join(m["form"] for m in c.get("morphology") or [])
        gloss_search = " ".join(s["chinese_definition"] + " " + s["english_definition"] for s in c["senses"])
        records.append({
            "word": c["word"],
            "has_etym": bool(etym),
            "has_col": any(bool(s.get("collocations")) for s in c["senses"]),
            "has_ex": any(bool(s.get("examples")) for s in c["senses"]),
            "featured": c["word"] in FEATURED_WORDS,
            "search": f"{c['word']} {morph_search} {gloss_search} {' '.join(c.get('exam_tags', []))} {etym_search}".lower(),
            "html": render_entry_inner_xhtml(c),
        })

    # Escape </script> defensively inside embedded JSON
    data_json = json.dumps(records, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    featured_json = json.dumps([w for w in FEATURED_WORDS if any(r["word"] == w for r in records)], ensure_ascii=False)
    front_html = render_front_matter_xhtml(len(items), signoff)

    page = f"""<!doctype html>
<html lang="zh-CN" data-theme="light">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(DISPLAY_NAME)} · 离线交互试读册</title>
  <style>
{css_text}
    /* Booklet Shell (zero external assets) */
    * {{ box-sizing: border-box; }}
    html[data-theme="light"] {{
      color-scheme: light;
      --shell-bg: #f4f4f6;
      --card-bg: #ffffff;
      --card-lookup-bg: #f8f8fa;
      --border: #e0e0e6;
      --fg-primary: rgb(18, 18, 18);
      --fg-secondary: rgb(102, 102, 102);
      --fg-tertiary: rgb(152, 152, 152);
      --fg-rule: rgb(222, 222, 222);
      --fg-dot: rgb(204, 204, 204);
      --tag-bg: rgba(0, 0, 0, 0.065);
      --tag-fg: rgb(78, 78, 78);
    }}
    html[data-theme="dark"] {{
      color-scheme: dark;
      --shell-bg: #141416;
      --card-bg: #1d1d1f;
      --card-lookup-bg: #252529;
      --border: #333338;
      --fg-primary: rgb(242, 242, 242);
      --fg-secondary: rgb(160, 160, 160);
      --fg-tertiary: rgb(112, 112, 112);
      --fg-rule: rgb(61, 61, 61);
      --fg-dot: rgb(88, 88, 88);
      --tag-bg: rgba(255, 255, 255, 0.11);
      --tag-fg: rgba(255, 255, 255, 0.78);
    }}
    body {{
      background: var(--shell-bg);
      color: var(--fg-primary);
      min-height: 100vh;
      display: flex;
      flex-direction: column;
    }}
    .shell-bar {{
      position: sticky; top: 0; z-index: 10;
      display: flex; flex-wrap: wrap; align-items: center; gap: 8px 10px;
      padding: 10px 18px;
      background: var(--card-bg);
      border-bottom: 1px solid var(--border);
    }}
    .shell-title {{ font-weight: 600; font-size: 14px; }}
    .shell-meta {{ font-size: 12px; color: var(--fg-secondary); }}
    .shell-spacer {{ flex: 1; }}
    .shell-btn {{
      padding: 5px 10px; border-radius: 6px; border: 1px solid var(--border);
      background: transparent; color: var(--fg-primary); font-size: 12px; cursor: pointer;
    }}
    .shell-btn.active {{ background: var(--tag-bg); font-weight: 600; }}
    .shell-layout {{
      flex: 1; max-width: 1120px; width: 100%; margin: 0 auto;
      display: grid; grid-template-columns: 270px minmax(0, 1fr); gap: 18px;
      padding: 18px; align-items: start;
    }}
    @media (max-width: 780px) {{
      .shell-layout {{ grid-template-columns: 1fr; }}
    }}
    .sidebar {{
      background: var(--card-bg); border: 1px solid var(--border); border-radius: 10px;
      overflow: hidden; position: sticky; top: 62px; max-height: calc(100vh - 82px);
      display: flex; flex-direction: column;
    }}
    .side-controls {{ padding: 10px; border-bottom: 1px solid var(--border); }}
    .search-input {{
      width: 100%; padding: 7px 10px; border: 1px solid var(--border); border-radius: 7px;
      background: var(--shell-bg); color: var(--fg-primary); font-size: 13px;
    }}
    .filter-row {{ display: flex; flex-wrap: wrap; gap: 4px; margin-top: 8px; }}
    .chip {{
      font-size: 11px; padding: 2px 7px; border-radius: 999px; border: 1px solid var(--border);
      background: transparent; color: var(--fg-secondary); cursor: pointer;
    }}
    .chip.active {{ background: var(--tag-bg); color: var(--fg-primary); font-weight: 600; }}
    .word-list {{
      list-style: none; margin: 0; padding: 0; overflow-y: auto; flex: 1;
    }}
    .word-item {{
      padding: 7px 12px; border-bottom: 1px solid var(--border); cursor: pointer;
      display: flex; justify-content: space-between; align-items: center; font-size: 13px;
    }}
    .word-item:hover {{ background: var(--tag-bg); }}
    .word-item.active {{ background: var(--tag-bg); font-weight: 600; }}
    .mini-tag {{ font-size: 10px; padding: 0.5px 5px; border-radius: 3px; background: var(--tag-bg); color: var(--tag-fg); }}
    .stage {{ display: flex; flex-direction: column; gap: 14px; align-items: center; }}
    .featured-bar {{
      width: 100%; display: flex; flex-wrap: wrap; align-items: center; gap: 6px;
      font-size: 12px; color: var(--fg-secondary);
    }}
    .entry-card {{
      width: 100%; max-width: 680px; background: var(--card-bg);
      border: 1px solid var(--border); border-radius: 12px;
      box-shadow: 0 4px 18px rgba(0,0,0,0.06); transition: max-width 0.16s ease;
    }}
    .entry-card.lookup-panel {{
      max-width: 380px; background: var(--card-lookup-bg);
    }}
    details.about-card {{
      width: 100%; max-width: 680px; background: var(--card-bg);
      border: 1px solid var(--border); border-radius: 10px; padding: 10px 16px;
      font-size: 12.5px; color: var(--fg-secondary);
    }}
    details.about-card summary {{ cursor: pointer; font-weight: 600; color: var(--fg-primary); }}
  </style>
</head>
<body>
  <header class="shell-bar">
    <span class="shell-title">{html.escape(DISPLAY_NAME)}</span>
    <span class="shell-meta">v{html.escape(BUNDLE_VERSION)} · {len(items)} 词 · {etym_total} 词根拆解 · {ex_total} 双语例句 · {col_total} 含搭配</span>
    <div class="shell-spacer"></div>
    <button class="shell-btn" id="btn-theme">亮色 / 暗色</button>
    <button class="shell-btn" id="btn-width">宽栏 / 380px 窄浮窗</button>
    <button class="shell-btn" id="btn-font">精装宋体 / 黑体</button>
  </header>

  <main class="shell-layout">
    <aside class="sidebar">
      <div class="side-controls">
        <input id="search" class="search-input" type="search" placeholder="搜索 500 词 / 词形 / 中文释义 / 词根…">
        <div class="filter-row" id="filters">
          <button class="chip active" data-filter="all">全部 ({len(items)})</button>
          <button class="chip" data-filter="featured">标杆精选</button>
          <button class="chip" data-filter="etym">含词根 ({etym_total})</button>
          <button class="chip" data-filter="col">含搭配 ({col_total})</button>
        </div>
      </div>
      <ul id="word-list" class="word-list"></ul>
    </aside>

    <section class="stage">
      <div class="featured-bar" id="featured-bar"><span>标杆速览：</span></div>
      <div id="entry-card" class="entry-card"></div>
      <details class="about-card">
        <summary>关于本试读版、词频口径与开源许可声明</summary>
        {front_html}
      </details>
    </section>
  </main>

  <script>
    const ENTRIES = {data_json};
    const FEATURED = {featured_json};
    let activeFilter = "all";
    let currentWord = FEATURED[0] || (ENTRIES[0] && ENTRIES[0].word) || "";
    let narrowMode = false;
    let sansFont = false;

    const byWord = new Map(ENTRIES.map(e => [e.word, e]));
    const listEl = document.getElementById("word-list");
    const cardEl = document.getElementById("entry-card");
    const searchEl = document.getElementById("search");

    function renderEntry(word) {{
      const rec = byWord.get(word);
      if (!rec) return;
      currentWord = word;
      cardEl.innerHTML = rec.html;
      cardEl.className = "entry-card" + (narrowMode ? " lookup-panel" : "");
      const root = cardEl.querySelector(".entry-root");
      if (root && sansFont) root.classList.add("entry-style-editorial-sans");
      renderList();
    }}

    function renderList() {{
      const q = searchEl.value.trim().toLowerCase();
      const matched = ENTRIES.filter(e => {{
        if (activeFilter === "featured" && !e.featured) return false;
        if (activeFilter === "etym" && !e.has_etym) return false;
        if (activeFilter === "col" && !e.has_col) return false;
        if (q && !e.search.includes(q)) return false;
        return true;
      }});
      listEl.innerHTML = "";
      matched.forEach(e => {{
        const li = document.createElement("li");
        li.className = "word-item" + (e.word === currentWord ? " active" : "");
        const span = document.createElement("span");
        span.textContent = e.word;
        li.appendChild(span);
        if (e.has_etym) {{
          const tag = document.createElement("span");
          tag.className = "mini-tag";
          tag.textContent = "词根";
          li.appendChild(tag);
        }}
        li.onclick = () => renderEntry(e.word);
        listEl.appendChild(li);
      }});
    }}

    const fb = document.getElementById("featured-bar");
    FEATURED.forEach(w => {{
      const btn = document.createElement("button");
      btn.className = "chip";
      btn.textContent = w;
      btn.onclick = () => renderEntry(w);
      fb.appendChild(btn);
    }});

    document.querySelectorAll("#filters .chip").forEach(btn => {{
      btn.onclick = () => {{
        activeFilter = btn.dataset.filter;
        document.querySelectorAll("#filters .chip").forEach(b => b.classList.toggle("active", b === btn));
        renderList();
      }};
    }});
    searchEl.oninput = renderList;

    document.getElementById("btn-theme").onclick = () => {{
      const cur = document.documentElement.getAttribute("data-theme");
      document.documentElement.setAttribute("data-theme", cur === "dark" ? "light" : "dark");
    }};
    document.getElementById("btn-width").onclick = () => {{
      narrowMode = !narrowMode;
      renderEntry(currentWord);
    }};
    document.getElementById("btn-font").onclick = () => {{
      sansFont = !sansFont;
      renderEntry(currentWord);
    }};

    renderEntry(currentWord);
  </script>
</body>
</html>
"""
    output_html.write_text(page, encoding="utf-8", newline="\n")
    return output_html


def compile_macos_dictionary(
    xml_text: str,
    css_text: str,
    plist_text: str,
    dist_dir: Path,
    *,
    ddk_build_script: Path = DDK_BUILD_SCRIPT,
) -> tuple[Path, Path]:
    """Validate XML via xmllint, compile macOS .dictionary via DDK, and create clean .zip."""
    if not ddk_build_script.is_file():
        raise FileNotFoundError(f"Dictionary Development Kit build script not found: {ddk_build_script}")

    with tempfile.TemporaryDirectory(prefix="ecdict-sample500-ddk-") as tmp:
        work = Path(tmp)
        xml_path = work / "ECDICT-Sample500.xml"
        css_path = work / "Sample500.css"
        plist_path = work / "Info.plist"
        obj_dir = work / "objects"

        xml_path.write_text(xml_text, encoding="utf-8", newline="\n")
        css_path.write_text(css_text, encoding="utf-8", newline="\n")
        plist_path.write_text(plist_text, encoding="utf-8", newline="\n")

        subprocess.run(["xmllint", "--noout", str(xml_path)], check=True, capture_output=True, text=True)
        subprocess.run(["plutil", "-lint", str(plist_path)], check=True, capture_output=True, text=True)

        env = os.environ.copy()
        env["DICT_BUILD_TOOL_DIR"] = str(ddk_build_script.parent.parent)
        env["DICT_DEV_KIT_OBJ_DIR"] = str(obj_dir)
        subprocess.run(
            [str(ddk_build_script), "-v", "10.11", DISPLAY_NAME, str(xml_path), str(css_path), str(plist_path)],
            check=True,
            cwd=work,
            env=env,
            capture_output=True,
            text=True,
        )

        built_dict = obj_dir / f"{DISPLAY_NAME}.dictionary"
        if not built_dict.is_dir():
            raise RuntimeError(f"expected compiled dictionary bundle missing: {built_dict}")

        dist_dir.mkdir(parents=True, exist_ok=True)
        target_dict = dist_dir / f"{DISPLAY_NAME}.dictionary"
        if target_dict.exists():
            shutil.rmtree(target_dict)
        subprocess.run(
            ["ditto", "--noextattr", "--norsrc", str(built_dict), str(target_dict)],
            check=True,
            capture_output=True,
            text=True,
        )

        target_zip = dist_dir / "ECDICT-Sample500-v2.2-macOS.zip"
        if target_zip.exists():
            target_zip.unlink()
        subprocess.run(
            ["zip", "-r", "-q", "-X", target_zip.name, target_dict.name],
            check=True,
            cwd=dist_dir,
            capture_output=True,
            text=True,
        )
        return target_dict, target_zip


def export_verified_sample(
    review_dir: Path,
    dist_dir: Path,
    *,
    build_macos_dict: bool = True,
) -> dict[str, Any]:
    """Run full verified export (4 formats + SHA256SUMS.txt) after mandatory signoff check."""
    items, manifest, signoff = load_verified_pack(review_dir)
    dist_dir = Path(dist_dir)
    dist_dir.mkdir(parents=True, exist_ok=True)

    # 1. SQLite
    sqlite_path = export_sqlite(items, manifest, signoff, dist_dir / "ecdict-sample500-v2.2.sqlite")

    # 2. MDict source + CSS
    mdx_txt_path, mdx_css_path = export_mdict_source(
        items,
        signoff,
        dist_dir / "ecdict-sample500-v2.2.mdx.txt",
        dist_dir / "ecdict-sample500.css",
    )

    # 3. Single-file offline HTML booklet
    html_path = export_html_booklet(items, signoff, dist_dir / "ecdict-sample500-preview.html")

    # 4. macOS .dictionary + .zip (optional skip for unit tests without DDK)
    dict_path: Path | None = None
    zip_path: Path | None = None
    if build_macos_dict:
        xml_text = render_dictionary_xml(items, signoff)
        mac_css = build_standalone_css(include_lookup_client_panel=True)
        plist_text = render_info_plist()
        dict_path, zip_path = compile_macos_dictionary(xml_text, mac_css, plist_text, dist_dir)

    checksum_targets = [p for p in (zip_path, sqlite_path, mdx_txt_path, mdx_css_path, html_path) if p is not None]
    sha_lines = [f"{digest(path)}  {path.name}" for path in checksum_targets]
    sha_path = dist_dir / "SHA256SUMS.txt"
    sha_path.write_text("\n".join(sha_lines) + "\n", encoding="utf-8", newline="\n")

    artifacts = {}
    for path in checksum_targets + [sha_path]:
        artifacts[path.name] = {"bytes": path.stat().st_size, "sha256": digest(path)}
    if dict_path is not None:
        dict_bytes = sum(p.stat().st_size for p in dict_path.rglob("*") if p.is_file())
        artifacts[dict_path.name] = {"bytes": dict_bytes, "type": "directory_bundle"}

    return {
        "bundle_id": BUNDLE_IDENTIFIER,
        "display_name": DISPLAY_NAME,
        "version": BUNDLE_VERSION,
        "entry_count": len(items),
        "signoff_sha256": signoff["signoff_sha256"],
        "review_sha256": manifest["review_sha256"],
        "external_calls": 0,
        "dist_dir": str(dist_dir),
        "artifacts": artifacts,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review_dir", type=Path, help="Verified review directory containing batch_signoff.json")
    parser.add_argument("dist_dir", type=Path, help="Output directory under semantic_cleanup/work/")
    parser.add_argument("--skip-macos-dict", action="store_true", help="Skip DDK .dictionary compilation")
    args = parser.parse_args()
    result = export_verified_sample(args.review_dir, args.dist_dir, build_macos_dict=not args.skip_macos_dict)
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
