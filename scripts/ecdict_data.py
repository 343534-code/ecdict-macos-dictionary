#!/usr/bin/env python3
"""Data loaders and parsers for ECDICT CSV, patch CSVs, and legacy MDX files."""

from __future__ import annotations

from dataclasses import dataclass
import csv
from pathlib import Path
import re
from typing import Iterator


EXAM_LABEL_ORDER = (
    "中考",
    "高考",
    "考研",
    "CET4",
    "CET6",
    "TOEFL",
    "IELTS",
    "GRE",
)

MDX_EXAM_LABELS = {
    "中": "中考",
    "高": "高考",
    "研": "考研",
    "四": "CET4",
    "六": "CET6",
    "托": "TOEFL",
    "雅": "IELTS",
    # The upstream marker refers to the GRE “红宝书” word list.
    "宝": "GRE",
}

CSV_EXAM_LABELS = {
    "zk": "中考",
    "gk": "高考",
    "ky": "考研",
    "cet4": "CET4",
    "cet6": "CET6",
    "toefl": "TOEFL",
    "ielts": "IELTS",
    "gre": "GRE",
}

EXCHANGE_DERIVE_LABELS = {
    "p": "过去式",
    "d": "过去分词",
    "i": "现在分词",
    "3": "第三人称单数",
    "s": "复数",
    "r": "比较级",
    "t": "最高级",
}

# Upstream dictutils.py formats MDX frequency metadata as:
#   (<compact-tags> <frq>/<bnc>)  or  (<frq>/<bnc>)  or  (<compact-tags>)
# where either frq or bnc may be '-' when unavailable.
MDX_METADATA_RE = re.compile(
    r"^\((?:(?P<tags>[中高研四六托雅宝]+)(?:\s+(?P<frq1>\d+|-)/(?P<bnc1>\d+|-))?"
    r"|(?P<frq2>\d+|-)/(?P<bnc2>\d+|-))\)$"
)


@dataclass(slots=True)
class DictRecord:
    """Normalized representation of an ECDICT dictionary entry."""

    word: str
    phonetic: str = ""
    translation: str = ""
    definition: str = ""
    collins: int | None = None
    oxford: bool = False
    exam_tags: tuple[str, ...] = ()
    bnc: int | None = None
    frq: int | None = None
    exchange: str = ""


@dataclass(slots=True)
class ExchangeInfo:
    """Structured inflections and optional lemma reference from ECDICT exchange."""

    forms: tuple[tuple[str, str], ...] = ()
    lemma: str | None = None
    lemma_relation: str | None = None


@dataclass(slots=True)
class LoadStats:
    """Summary counters collected while streaming ECDICT CSV records."""

    base_rows: int = 0
    patched_rows: int = 0
    added_rows: int = 0
    skipped_empty_rows: int = 0


def unescape_csv_text(value: str | None) -> str:
    """Expand ECDICT CSV literal \\n escapes into real newlines."""
    if not value:
        return ""
    return (
        value.replace("\\r\\n", "\n")
        .replace("\\n", "\n")
        .replace("\\r", "")
        .replace("\r\n", "\n")
        .replace("\r", "")
    )


def parse_positive_int(value: object) -> int | None:
    """Parse a strictly positive integer; treat 0, '-', empty, and invalid as None."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    text = str(value).strip()
    if not text or text == "-" or not text.isascii() or not text.isdigit():
        return None
    number = int(text)
    return number if number > 0 else None


def parse_collins(value: object) -> int | None:
    """Parse Collins star rating (1-5); treat 0 or missing as None."""
    number = parse_positive_int(value)
    if number is not None and 1 <= number <= 5:
        return number
    return None


def parse_oxford(value: object) -> bool:
    """Parse Oxford 3000 flag from CSV values ('1', 1, True)."""
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value == 1
    if isinstance(value, str):
        return value.strip() == "1"
    return False


def parse_csv_exam_tags(value: str | None) -> tuple[str, ...]:
    """Normalize space-separated ECDICT CSV tag tokens in canonical order."""
    if not value:
        return ()
    found: set[str] = set()
    for token in value.strip().split():
        label = CSV_EXAM_LABELS.get(token.lower())
        if label:
            found.add(label)
        elif token and all(ch in MDX_EXAM_LABELS for ch in token):
            for ch in token:
                found.add(MDX_EXAM_LABELS[ch])
    return tuple(label for label in EXAM_LABEL_ORDER if label in found)


def parse_mdx_metadata(
    value: str,
) -> tuple[tuple[str, ...], int | None, int | None] | None:
    """Parse MDX metadata line '(<tags> <frq>/<bnc>)' accurately.

    Returns ``(exam_tags, bnc, frq)`` or ``None`` if *value* is not valid
    ECDICT metadata. Note that upstream ``dictutils.py`` writes ``frq/bnc``
    (contemporary corpus rank first, BNC rank second), and uses ``-`` when one
    of the two ranks is absent.
    """
    match = MDX_METADATA_RE.fullmatch(value.strip())
    if not match:
        return None
    raw_tags = match.group("tags") or ""
    tags: list[str] = []
    for ch in raw_tags:
        label = MDX_EXAM_LABELS[ch]
        if label not in tags:
            tags.append(label)

    raw_frq = match.group("frq1") if match.group("frq1") is not None else match.group("frq2")
    raw_bnc = match.group("bnc1") if match.group("bnc1") is not None else match.group("bnc2")
    frq = parse_positive_int(raw_frq)
    bnc = parse_positive_int(raw_bnc)

    if not tags and bnc is None and frq is None:
        return None
    return tuple(tags), bnc, frq


def _describe_lemma_relation(code: str) -> str | None:
    """Turn an ECDICT '1:' relation code into a concise Chinese description."""
    code = code.strip().lower()
    if not code:
        return None
    if "p" in code and "d" in code:
        return "过去式 / 过去分词"
    if "s" in code and "3" in code:
        return "第三人称单数 / 复数"
    parts: list[str] = []
    for key in ("p", "d", "i", "3", "s", "r", "t"):
        if key in code:
            parts.append(EXCHANGE_DERIVE_LABELS[key])
    return " / ".join(parts) if parts else None


def parse_exchange(value: str | None, headword: str = "") -> ExchangeInfo:
    """Parse structured ECDICT CSV exchange string into labeled forms and lemma."""
    if not value:
        return ExchangeInfo()
    mapping: dict[str, str] = {}
    for item in value.strip().split("/"):
        code, sep, form = item.partition(":")
        code = code.strip().lower()
        form = form.strip()
        if sep and code and form and code not in mapping:
            mapping[code] = form

    forms: list[tuple[str, str]] = []
    past = mapping.get("p")
    participle = mapping.get("d")
    if past and participle and past == participle:
        forms.append(("过去式 / 过去分词", past))
    else:
        if past:
            forms.append(("过去式", past))
        if participle:
            forms.append(("过去分词", participle))

    if "i" in mapping:
        forms.append(("现在分词", mapping["i"]))

    third = mapping.get("3")
    plural = mapping.get("s")
    if third and plural and third == plural:
        forms.append(("第三人称单数 / 复数", third))
    else:
        if third:
            forms.append(("第三人称单数", third))
        if plural:
            forms.append(("复数", plural))

    if "r" in mapping:
        forms.append(("比较级", mapping["r"]))
    if "t" in mapping:
        forms.append(("最高级", mapping["t"]))

    lemma: str | None = None
    lemma_relation: str | None = None
    raw_lemma = mapping.get("0")
    if raw_lemma and raw_lemma.casefold() != headword.strip().casefold():
        lemma = raw_lemma
        lemma_relation = _describe_lemma_relation(mapping.get("1", ""))

    return ExchangeInfo(
        forms=tuple(forms),
        lemma=lemma,
        lemma_relation=lemma_relation,
    )


def _load_patch_map(path: Path) -> dict[str, dict[str, str]]:
    """Load a patch CSV (changes.csv or news.csv) keyed by exact word."""
    patches: dict[str, dict[str, str]] = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or "word" not in reader.fieldnames:
            raise ValueError(f"补丁 CSV 缺少 word 列：{path}")
        for row in reader:
            word = (row.get("word") or "").strip()
            if not word:
                continue
            patches[word] = {k: (v or "") for k, v in row.items() if k is not None}
    return patches


def _row_to_record(row: dict[str, str]) -> DictRecord | None:
    word = (row.get("word") or "").strip()
    if not word:
        return None
    return DictRecord(
        word=word,
        phonetic=(row.get("phonetic") or "").strip(),
        translation=unescape_csv_text(row.get("translation")),
        definition=unescape_csv_text(row.get("definition")),
        collins=parse_collins(row.get("collins")),
        oxford=parse_oxford(row.get("oxford")),
        exam_tags=parse_csv_exam_tags(row.get("tag") or row.get("tags")),
        bnc=parse_positive_int(row.get("bnc")),
        frq=parse_positive_int(row.get("frq")),
        exchange=(row.get("exchange") or "").strip(),
    )


def iter_csv_records(
    source: Path,
    *,
    patch_changes: Path | None = None,
    patch_news: Path | None = None,
    stats: LoadStats | None = None,
) -> Iterator[DictRecord]:
    """Stream ECDICT CSV records with optional 2026-10 changes/news patch overlay."""
    changes_map = _load_patch_map(patch_changes) if patch_changes else {}
    news_map = _load_patch_map(patch_news) if patch_news else {}
    seen_words: set[str] = set()

    with source.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or "word" not in reader.fieldnames:
            raise ValueError(f"ECDICT CSV 缺少 word 列：{source}")
        for raw_row in reader:
            row = {k: (v or "") for k, v in raw_row.items() if k is not None}
            word = row.get("word", "").strip()
            if not word:
                if stats is not None:
                    stats.skipped_empty_rows += 1
                continue
            if stats is not None:
                stats.base_rows += 1
            if news_map:
                seen_words.add(word)
            patch = changes_map.get(word)
            if patch is not None:
                for key, value in patch.items():
                    if key in ("id", "word"):
                        continue
                    if value.strip():
                        row[key] = value
                if stats is not None:
                    stats.patched_rows += 1
            record = _row_to_record(row)
            if record is not None:
                yield record

    for word, patch in news_map.items():
        if word in seen_words:
            continue
        record = _row_to_record(patch)
        if record is not None:
            if stats is not None:
                stats.added_rows += 1
            yield record
