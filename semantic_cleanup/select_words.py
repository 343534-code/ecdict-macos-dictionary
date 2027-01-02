"""Deterministic, 100% offline stratified word selector for ECDICT CSV corpora.

Strictly separates BNC and frq (contemporary corpus rank); never conflates frq with COCA.
Never modifies source CSVs or makes network calls.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
from typing import Iterable


DOMAIN_RE = re.compile(r"\[([^\[\]\s]{1,8})\]")
REAL_DOMAINS = frozenset({
    "计", "医", "法", "经", "化", "物", "电", "机", "建", "生", "数", "财",
    "植", "动", "昆", "体", "军", "语", "乐", "音", "天", "农",
    "地质", "金融", "通信", "电子", "生化", "统计", "会计", "税收", "贸易", "解剖",
})
PROPER_OR_PLACE_RE = re.compile(r"\[(人名|地名)\]")
POS_LINE_RE = re.compile(r"(?:^|\\n|\n)\s*([a-z]{1,6}\.)\s", re.I)
ALPHA_HEADWORD_RE = re.compile(r"^[A-Za-z][A-Za-z'\- ]*$")
OWN_INFLECTION_CODES = frozenset({"p", "d", "i", "3", "s", "r", "t"})
CORE_EXAM_TAGS = frozenset({"zk", "gk", "cet4", "cet6", "ky", "toefl", "ielts"})
AUX_MODAL_WORDS = frozenset({
    "be", "have", "do", "will", "would", "can", "could", "shall", "should",
    "may", "might", "must", "ought", "dare", "need",
})
STOP_FUNC_POS = frozenset({"art.", "prep.", "conj.", "pron.", "aux.", "modal.", "det.", "interj.", "num."})
STOP_WORDS = frozenset({
    "the", "a", "an", "and", "or", "but", "not", "no", "yes", "if", "so", "as", "at", "by",
    "for", "from", "in", "into", "of", "off", "on", "out", "over", "to", "up", "with",
    "that", "this", "these", "those", "there", "here", "then", "now", "all", "any", "one",
    "two", "some", "each", "both", "more", "most", "very", "just", "only", "also", "too",
    "than", "when", "where", "who", "what", "which", "how", "why", "he", "she", "it", "we",
    "they", "you", "i", "me", "him", "her", "us", "them", "my", "your", "his", "its", "our", "their",
})

BENCHMARK_ANCHORS: tuple[str, ...] = (
    "release", "bank", "break", "take", "set", "run", "make", "get", "charge", "spring",
    "yield", "protocol", "algorithm", "equilibrium", "inflation", "cache", "compiler",
    "depreciation", "address", "subject",
)

# Issue #9 academic etymology benchmarks included in the 500-word Sample Edition
SAMPLE500_EXTRA_ANCHORS: tuple[str, ...] = (
    "paleontology", "anthropology", "archaeology", "autobiography", "hypothesis",
)
SAMPLE500_ANCHORS: tuple[str, ...] = BENCHMARK_ANCHORS + SAMPLE500_EXTRA_ANCHORS
CURATED_TIER4_ANCHORS: frozenset[str] = frozenset({"paleontology"})

DOMAIN_GROUPS: tuple[tuple[str, frozenset[str], int, int], ...] = (
    # (label, domain tags, sample500_quota, sample50_quota)
    ("domain_cs", frozenset({"计"}), 25, 2),
    ("domain_med", frozenset({"医"}), 20, 2),
    ("domain_law", frozenset({"法"}), 20, 2),
    ("domain_econ", frozenset({"经", "财", "金融", "贸易"}), 15, 2),
    ("domain_stem", frozenset({"化", "物", "电", "机", "建", "生", "数"}), 20, 2),
)

EXAM_GROUPS_500: tuple[tuple[str, frozenset[str], int], ...] = (
    ("exam_zk_gk", frozenset({"zk", "gk"}), 35),
    ("exam_cet_ky", frozenset({"cet4", "cet6", "ky"}), 50),
    ("exam_toefl_ielts", frozenset({"toefl", "ielts"}), 45),
    ("exam_gre", frozenset({"gre"}), 20),
)


def file_sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _parse_pos_rank(val: str | int | None) -> int | None:
    if val is None or val == "":
        return None
    if type(val) is int:
        return val if val > 0 else None
    if isinstance(val, str) and val.isascii() and val.isdigit():
        num = int(val)
        return num if num > 0 else None
    return None


def _parse_collins(val: str | int | None) -> int | None:
    if val is None or val == "":
        return None
    if type(val) is int:
        return val if 0 <= val <= 5 else None
    if isinstance(val, str) and val.isascii() and val.isdigit():
        num = int(val)
        return num if 0 <= num <= 5 else None
    return None


def _parse_pos_shares(pos_str: str) -> dict[str, int]:
    shares: dict[str, int] = {}
    if not pos_str:
        return shares
    for piece in pos_str.split("/"):
        if ":" in piece:
            key, raw_val = piece.split(":", 1)
            if raw_val.isdigit():
                shares[key] = int(raw_val)
    return shares


def analyze_csv_row(row: dict[str, str], ordinal: int) -> dict:
    """Extract deterministic selection features from a raw ECDICT CSV row."""
    word = row.get("word", "")
    translation = row.get("translation", "") or ""
    definition = row.get("definition", "") or ""
    phonetic = row.get("phonetic", "") or ""
    exchange = row.get("exchange", "") or ""
    tag_raw = row.get("tag", "") or ""
    pos_raw = row.get("pos", "") or ""

    oxford = str(row.get("oxford", "")).strip() == "1"
    collins = _parse_collins(row.get("collins"))
    bnc = _parse_pos_rank(row.get("bnc"))
    frq = _parse_pos_rank(row.get("frq"))
    tags = [t for t in tag_raw.split() if t]

    exch_map: dict[str, str] = {}
    if exchange:
        for part in exchange.split("/"):
            if ":" in part:
                k, v = part.split(":", 1)
                exch_map[k] = v
    own_inf = [k for k in exch_map if k in OWN_INFLECTION_CODES]
    has_lemma_ptr = "0" in exch_map

    trans_lines = [ln.strip() for ln in re.split(r"\\n|\r?\n", translation) if ln.strip()]
    def_lines = [ln.strip() for ln in re.split(r"\\n|\r?\n", definition) if ln.strip()]
    domains_all = sorted(set(m for m in DOMAIN_RE.findall(translation) if m in REAL_DOMAINS))
    domains_line1 = sorted(set(m for m in DOMAIN_RE.findall(trans_lines[0]) if m in REAL_DOMAINS)) if trans_lines else []
    domains_top2 = sorted(set(m for m in DOMAIN_RE.findall(" ".join(trans_lines[:2])) if m in REAL_DOMAINS))
    has_proper_or_place_marker = bool(PROPER_OR_PLACE_RE.search(translation))

    pos_matches = [p.lower() for p in POS_LINE_RE.findall(translation)]
    pos_shares = _parse_pos_shares(pos_raw)
    verb_share = pos_shares.get("v", 0)
    noun_share = pos_shares.get("n", 0)
    first_pos = pos_matches[0] if pos_matches else ""
    is_primary_verb = (verb_share >= 25) or (first_pos in ("v.", "vt.", "vi."))

    is_alpha = bool(ALPHA_HEADWORD_RE.fullmatch(word))
    is_proper = bool(word) and word[0].isupper() and not word.isupper()
    is_abbr = bool(word) and word.isupper()
    is_func = (word.lower() in AUX_MODAL_WORDS) or (word.lower() in STOP_WORDS) or (first_pos in STOP_FUNC_POS)

    return {
        "ordinal": ordinal,
        "word": word,
        "oxford": oxford,
        "collins": collins,
        "tags": tags,
        "bnc": bnc,
        "frq": frq,
        "has_phonetic": bool(phonetic.strip()),
        "has_translation": bool(translation.strip()),
        "has_lemma_ptr": has_lemma_ptr,
        "own_inf_count": len(own_inf),
        "domains_all": domains_all,
        "domains_line1": domains_line1,
        "domains_top2": domains_top2,
        "has_proper_or_place_marker": has_proper_or_place_marker,
        "is_primary_verb": is_primary_verb,
        "verb_share": verb_share,
        "noun_share": noun_share,
        "trans_lines": len(trans_lines),
        "def_lines": len(def_lines),
        "is_alpha": is_alpha,
        "is_proper": is_proper,
        "is_abbr": is_abbr,
        "is_multiword": (" " in word) or ("-" in word),
        "is_func": is_func,
    }


def eligible_lemma(item: dict) -> bool:
    """Lemma Guard: exclude non-lexical, proper nouns, all-caps symbols, and pure inflected forms."""
    if not item["has_translation"] or not item["is_alpha"]:
        return False
    if item["is_proper"] or item["is_abbr"]:
        return False
    if item["has_lemma_ptr"] and item["own_inf_count"] == 0 and not item["oxford"] and (item["collins"] or 0) < 3:
        return False
    return True


def _rank_key(tier_idx: int, item: dict) -> tuple:
    best_rank = min(item["bnc"] or 999999, item["frq"] or 999999)
    return (
        tier_idx,
        0 if item["oxford"] else 1,
        -(item["collins"] or 0),
        -len(item["tags"]),
        best_rank,
        item["word"],
    )


def select_pro_tiers(rows: Iterable[tuple[int, dict[str, str]]]) -> tuple[list[list[dict]], list[dict]]:
    """Apply Lemma Guard + 4-tier stratified union (strictly separating BNC and frq)."""
    candidates: list[dict] = []
    for ordinal, row in rows:
        item = analyze_csv_row(row, ordinal)
        if not eligible_lemma(item):
            continue
        # Early pre-filter for speed: must satisfy at least one tier ceiling
        if (
            item["oxford"]
            or (item["collins"] or 0) >= 1
            or item["tags"]
            or (item["bnc"] is not None and item["bnc"] <= 15000)
            or (item["frq"] is not None and item["frq"] <= 15000)
        ):
            candidates.append(item)

    tiers: list[list[dict]] = [[], [], [], []]
    seen: set[str] = set()

    # Tier 1: Oxford 3000 OR Collins >= 3★
    for item in candidates:
        if item["oxford"] or (item["collins"] or 0) >= 3:
            tiers[0].append(item)
            seen.add(item["word"])

    # Tier 2: BNC <= 5k OR (BNC <= 10k AND frq <= 10k) OR (BNC <= 10k AND top-2 domain marker)
    for item in candidates:
        if item["word"] in seen:
            continue
        bnc, frq = item["bnc"], item["frq"]
        if (
            (bnc is not None and bnc <= 5000)
            or (bnc is not None and bnc <= 10000 and frq is not None and frq <= 10000)
            or (bnc is not None and bnc <= 10000 and bool(item["domains_top2"]))
        ):
            tiers[1].append(item)
            seen.add(item["word"])

    # Tier 3: zk/gk/cet4/cet6/ky/toefl/ielts AND (Collins >= 1★ OR BNC <= 12k OR frq <= 12k)
    for item in candidates:
        if item["word"] in seen:
            continue
        if any(t in CORE_EXAM_TAGS for t in item["tags"]) and (
            (item["collins"] or 0) >= 1
            or (item["bnc"] is not None and item["bnc"] <= 12000)
            or (item["frq"] is not None and item["frq"] <= 12000)
        ):
            tiers[2].append(item)
            seen.add(item["word"])

    # Tier 4: GRE AND (Collins >= 2★ OR (BNC <= 15k AND frq <= 15k)), plus curated Issue #9 academic anchors
    for item in candidates:
        if item["word"] in seen:
            continue
        bnc, frq = item["bnc"], item["frq"]
        if item["word"] in CURATED_TIER4_ANCHORS or (
            "gre" in item["tags"] and (
                (item["collins"] or 0) >= 2
                or (bnc is not None and bnc <= 15000 and frq is not None and frq <= 15000)
            )
        ):
            tiers[3].append(item)
            seen.add(item["word"])

    ranked: list[dict] = []
    for tier_idx, group in enumerate(tiers):
        for item in sorted(group, key=lambda x: _rank_key(tier_idx, x)):
            item["tier"] = tier_idx + 1
            ranked.append(item)
    return tiers, ranked


def _is_clean_domain_term(item: dict, dom_set: frozenset[str], *, strict: bool = False) -> bool:
    if item["is_func"] or len(item["word"]) < 4 or not item["word"].islower():
        return False
    if item["has_proper_or_place_marker"]:
        return False
    if strict and (item["has_lemma_ptr"] or item["word"].endswith(("ing", "ed", "ly"))):
        return False
    in_line1 = bool(set(item["domains_line1"]) & dom_set)
    in_top2 = bool(set(item["domains_top2"]) & dom_set)
    bnc_ok = item["bnc"] is None or item["bnc"] > 800
    if in_line1 and bnc_ok:
        return True
    if in_top2 and not item["oxford"] and (item["bnc"] is None or item["bnc"] > 2000):
        if strict:
            return item["noun_share"] >= 50 and (item["collins"] is not None or bool(item["tags"]))
        return item["collins"] is not None or bool(item["tags"])
    return False


def _add_bucket(
    pool_selected: list[dict],
    used: set[str],
    bucket_counts: dict[str, int],
    candidates: Iterable[dict],
    quota: int,
    bucket_name: str,
) -> int:
    added = 0
    for item in candidates:
        if item["word"] in used:
            continue
        used.add(item["word"])
        copied = dict(item, bucket=bucket_name)
        pool_selected.append(copied)
        added += 1
        if added >= quota:
            break
    bucket_counts[bucket_name] = added
    return added


def select_sample50(pro_ranked: list[dict]) -> tuple[list[dict], dict[str, int]]:
    """50-word high-difficulty internal benchmark: 20 anchors + 15 poly verbs + 10 domain + 5 edge."""
    by_word = {item["word"]: item for item in pro_ranked}
    selected: list[dict] = []
    used: set[str] = set()
    counts: dict[str, int] = {}

    # 1. 20 benchmark anchors
    anchors = [by_word[w] for w in BENCHMARK_ANCHORS if w in by_word]
    _add_bucket(selected, used, counts, anchors, 20, "0_anchors")

    # 2. 15 high-frequency polysemous lexical verbs
    poly_verbs = sorted(
        [
            x for x in pro_ranked
            if not x["is_func"] and x["is_primary_verb"]
            and (x["trans_lines"] >= 3 or x["def_lines"] >= 4)
            and (x["oxford"] or (x["collins"] or 0) >= 3 or (x["bnc"] is not None and x["bnc"] <= 3000))
        ],
        key=lambda x: (x["bnc"] or 999999, -x["trans_lines"], x["word"]),
    )
    _add_bucket(selected, used, counts, poly_verbs, 15, "1_polysemous_verbs")

    # 3. 10 crisp domain/specialist terms (2 per domain group; prefer learner-relevant exam/Collins terms)
    for label, dom_set, _, q50 in DOMAIN_GROUPS:
        strict_cands = sorted(
            [x for x in pro_ranked if _is_clean_domain_term(x, dom_set, strict=True)],
            key=lambda x: (
                0 if (x["tags"] and (x["collins"] or 0) >= 1) else (1 if (x["tags"] or (x["collins"] or 0) >= 1) else 2),
                0 if (set(x["domains_line1"]) & dom_set) else 1,
                x["bnc"] or 999999,
                x["word"],
            ),
        )
        added = _add_bucket(selected, used, counts, strict_cands, q50, f"2_{label}")
        if added < q50:
            relaxed = sorted(
                [x for x in pro_ranked if _is_clean_domain_term(x, dom_set, strict=False)],
                key=lambda x: (0 if (set(x["domains_line1"]) & dom_set) else 1, x["bnc"] or 999999, x["word"]),
            )
            counts[f"2_{label}"] += _add_bucket(selected, used, {}, relaxed, q50 - added, f"2_{label}")

    # 4. 5 edge/boundary words: 2 no-phonetic + 1 multiword/hyphen + 1 lemma-overlap (0:) + 1 5-form inflection
    no_ph = sorted(
        [x for x in pro_ranked if not x["has_phonetic"] and not x["is_func"]],
        key=lambda x: (0 if x["oxford"] else 1, -(x["collins"] or 0), x["bnc"] or 999999, x["word"]),
    )
    _add_bucket(selected, used, counts, no_ph, 2, "3a_edge_no_phonetic")

    multiword = sorted(
        [x for x in pro_ranked if x["is_multiword"]],
        key=lambda x: (0 if x["oxford"] else 1, x["bnc"] or 999999, x["word"]),
    )
    _add_bucket(selected, used, counts, multiword, 1, "3b_edge_multiword")

    lemma_overlap = sorted(
        [x for x in pro_ranked if x["has_lemma_ptr"] and not x["is_func"]],
        key=lambda x: (0 if x["oxford"] else 1, x["bnc"] or 999999, x["word"]),
    )
    _add_bucket(selected, used, counts, lemma_overlap, 1, "3c_edge_lemma_overlap")

    rich_inf = sorted(
        [x for x in pro_ranked if x["own_inf_count"] >= 5 and not x["is_func"] and not x["is_primary_verb"]],
        key=lambda x: (x["bnc"] or 999999, x["word"]),
    )
    _add_bucket(selected, used, counts, rich_inf, 1, "3d_edge_rich_inflection")

    return selected, counts


def select_sample500(pro_ranked: list[dict]) -> tuple[list[dict], dict[str, int]]:
    """500-word Sample Edition: 25 anchors (incl. paleontology) + 125 poly verbs + 150 exam + 100 domain + 100 edge."""
    by_word = {item["word"]: item for item in pro_ranked}
    selected: list[dict] = []
    used: set[str] = set()
    counts: dict[str, int] = {}

    _add_bucket(selected, used, counts, [by_word[w] for w in SAMPLE500_ANCHORS if w in by_word], 25, "0_anchors")

    poly_verbs = sorted(
        [
            x for x in pro_ranked
            if not x["is_func"] and x["is_primary_verb"]
            and (x["trans_lines"] >= 3 or x["def_lines"] >= 4)
            and (x["oxford"] or (x["collins"] or 0) >= 3 or (x["bnc"] is not None and x["bnc"] <= 3000))
        ],
        key=lambda x: (x["bnc"] or 999999, -x["trans_lines"], x["word"]),
    )
    _add_bucket(selected, used, counts, poly_verbs, 125, "1_polysemous_verbs")

    no_ph = sorted(
        [x for x in pro_ranked if not x["has_phonetic"] and not x["is_func"]],
        key=lambda x: (0 if x["oxford"] else 1, -(x["collins"] or 0), x["bnc"] or 999999, x["word"]),
    )
    _add_bucket(selected, used, counts, no_ph, 40, "4a_no_phonetic")

    multiword = sorted(
        [x for x in pro_ranked if x["is_multiword"]],
        key=lambda x: (0 if x["oxford"] else 1, x["bnc"] or 999999, x["word"]),
    )
    _add_bucket(selected, used, counts, multiword, 25, "4b1_multiword_hyphen")

    lemma_overlap = sorted(
        [x for x in pro_ranked if x["has_lemma_ptr"] and not x["is_func"]],
        key=lambda x: (0 if x["oxford"] else 1, x["bnc"] or 999999, x["word"]),
    )
    _add_bucket(selected, used, counts, lemma_overlap, 20, "4b2_lemma_overlap")

    rich_inf = sorted(
        [x for x in pro_ranked if x["own_inf_count"] >= 5 and not x["is_func"] and not x["is_primary_verb"]],
        key=lambda x: (x["bnc"] or 999999, x["word"]),
    )
    _add_bucket(selected, used, counts, rich_inf, 15, "4b3_rich_inflection")

    for label, dom_set, q500, _ in DOMAIN_GROUPS:
        strict_cands = sorted(
            [x for x in pro_ranked if _is_clean_domain_term(x, dom_set, strict=True)],
            key=lambda x: (
                0 if (x["tags"] and (x["collins"] or 0) >= 1) else (1 if (x["tags"] or (x["collins"] or 0) >= 1) else 2),
                0 if (set(x["domains_line1"]) & dom_set) else 1,
                x["bnc"] or 999999,
                x["word"],
            ),
        )
        added = _add_bucket(selected, used, counts, strict_cands, q500, f"3_{label}")
        if added < q500:
            relaxed = sorted(
                [x for x in pro_ranked if _is_clean_domain_term(x, dom_set, strict=False)],
                key=lambda x: (0 if (set(x["domains_line1"]) & dom_set) else 1, x["bnc"] or 999999, x["word"]),
            )
            counts[f"3_{label}"] += _add_bucket(selected, used, {}, relaxed, q500 - added, f"3_{label}")

    for label, tag_set, q500 in EXAM_GROUPS_500:
        cands = sorted(
            [
                x for x in pro_ranked
                if not x["is_func"] and (set(x["tags"]) & tag_set)
                and (x["bnc"] is None or x["bnc"] >= 300)
            ],
            key=lambda x: (x["bnc"] or 999999, -(x["collins"] or 0), x["word"]),
        )
        _add_bucket(selected, used, counts, cands, q500, f"2_{label}")

    return selected, counts


def iter_csv_with_ordinals(csv_path: Path) -> Iterable[tuple[int, dict[str, str]]]:
    with csv_path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        for ordinal, row in enumerate(reader, 1):
            yield ordinal, row


def export_csv_subset(source_csv: Path, target_csv: Path, words: set[str]) -> int:
    """Losslessly copy matching CSV rows (preserving exact columns and values)."""
    target_csv.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    with source_csv.open(encoding="utf-8-sig", newline="") as src, target_csv.open("x", encoding="utf-8", newline="") as dst:
        reader = csv.DictReader(src)
        if not reader.fieldnames:
            raise ValueError("source CSV has no header")
        writer = csv.DictWriter(dst, fieldnames=reader.fieldnames)
        writer.writeheader()
        for row in reader:
            if row["word"] in words:
                writer.writerow(row)
                written += 1
    return written


def select_from_csv(
    csv_path: Path,
    *,
    preset: str = "sample50",
    limit: int | None = None,
) -> dict:
    """Run deterministic selection directly from an immutable ECDICT CSV."""
    source_hash = file_sha256(csv_path)
    tiers, pro_ranked = select_pro_tiers(iter_csv_with_ordinals(csv_path))
    if preset == "sample50":
        selected, buckets = select_sample50(pro_ranked)
    elif preset == "sample500":
        selected, buckets = select_sample500(pro_ranked)
    elif preset == "pro10k":
        cap = limit if limit is not None else 10000
        selected = [dict(x, bucket=f"tier_{x['tier']}") for x in pro_ranked[:cap]]
        buckets = {f"tier_{i + 1}": sum(1 for x in selected if x["tier"] == i + 1) for i in range(4)}
    elif preset == "pro_full":
        selected = [dict(x, bucket=f"tier_{x['tier']}") for x in pro_ranked]
        buckets = {f"tier_{i + 1}": len(tiers[i]) for i in range(4)}
    else:
        raise ValueError(f"unsupported preset: {preset}")

    if limit is not None and preset != "pro10k":
        selected = selected[:limit]

    strata = {
        "total": len(selected),
        "polysemous_verbs": sum(
            1 for x in selected
            if not x["is_func"] and x["is_primary_verb"] and (x["trans_lines"] >= 3 or x["def_lines"] >= 4)
        ),
        "exam_tagged": sum(1 for x in selected if x["tags"]),
        "domain_tagged": sum(1 for x in selected if x["domains_all"]),
        "no_phonetic": sum(1 for x in selected if not x["has_phonetic"]),
        "complex_morphology": sum(
            1 for x in selected if x["own_inf_count"] >= 4 or x["has_lemma_ptr"] or x["is_multiword"]
        ),
    }

    return {
        "selector_version": "1",
        "preset": preset,
        "source_name": csv_path.name,
        "source_sha256": source_hash,
        "pro_tier_counts": [len(t) for t in tiers],
        "pro_full_count": len(pro_ranked),
        "selected_count": len(selected),
        "bucket_counts": buckets,
        "strata_coverage": strata,
        "external_calls": 0,
        "entries": [
            {
                "word": x["word"],
                "ordinal": x["ordinal"],
                "tier": x["tier"],
                "bucket": x["bucket"],
                "bnc": x["bnc"],
                "frq": x["frq"],
                "oxford": x["oxford"],
                "collins": x["collins"],
                "tags": x["tags"],
                "domains": x["domains_all"],
                "has_phonetic": x["has_phonetic"],
            }
            for x in selected
        ],
    }


def write_word_list(result: dict, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# preset: {result['preset']}",
        f"# source: {result['source_name']} (sha256={result['source_sha256']})",
        f"# selected_count: {result['selected_count']}",
        f"# buckets: {json.dumps(result['bucket_counts'], ensure_ascii=False, sort_keys=True)}",
    ]
    lines.extend(entry["word"] for entry in result["entries"])
    with output_path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write("\n".join(lines) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_csv", type=Path, help="Path to immutable ECDICT stardict.csv")
    parser.add_argument("words_out", type=Path, help="New output path for selected word list (.txt)")
    parser.add_argument(
        "--preset",
        choices=("sample50", "sample500", "pro10k", "pro_full"),
        default="sample50",
    )
    parser.add_argument("--limit", type=int, help="Optional cap on selected words")
    parser.add_argument("--metadata-out", type=Path, help="Optional JSON manifest output path")
    parser.add_argument("--csv-subset-out", type=Path, help="Optional lossless CSV subset output path")
    args = parser.parse_args()

    result = select_from_csv(args.source_csv, preset=args.preset, limit=args.limit)
    write_word_list(result, args.words_out)
    if args.csv_subset_out:
        word_set = {entry["word"] for entry in result["entries"]}
        written = export_csv_subset(args.source_csv, args.csv_subset_out, word_set)
        result["csv_subset_rows"] = written
        result["csv_subset_sha256"] = file_sha256(args.csv_subset_out)
    if args.metadata_out:
        args.metadata_out.parent.mkdir(parents=True, exist_ok=True)
        with args.metadata_out.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")

    summary = {k: v for k, v in result.items() if k != "entries"}
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
