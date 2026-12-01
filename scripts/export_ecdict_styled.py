#!/usr/bin/env python3
"""Export ECDICT CSV or MDX entries to styled Apple Dictionary XHTML."""
from __future__ import annotations

from contextlib import nullcontext
from html import unescape
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape, quoteattr
import argparse
import plistlib
import re
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.ecdict_data import (
    DictRecord,
    ExchangeInfo,
    LoadStats,
    MDX_EXAM_LABELS,
    iter_csv_records,
    parse_exchange,
    parse_mdx_metadata,
)
from semantic_cleanup import SemanticStore

try:
    from readmdict import MDX
except ImportError:  # CSV exports and unit tests run without the MDX reader.
    MDX = None

marker = re.compile(r"`([1-4])`")
breaks = re.compile(r"<\s*/?br\s*/?\s*>", re.I)
spaces = re.compile(r"[ \t\f\v]+")
xml_illegal_chars = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")
cjk_comma = re.compile(
    r"(?:(?<=[\u3400-\u9fff）])|(?<=[\u3400-\u9fff]\))),\s*(?=[\u3400-\u9fff])"
)
# Recognize standard English POS markers, including high-frequency un. / na.
# Guard with (?![A-Za-z]) so abbreviations like a.m. or comb.form are not split.
# Deliberately exclude st. (Saint/statement) and pr. (proverb) to avoid false hits.
part_of_speech = re.compile(
    r"^(?P<pos>n|v[ti]?|a(?:dj)?|ad(?:v)?|prep|conj|pron|aux|num|"
    r"int(?:erj)?|art|abbr|det|modal|phr|ph|pref(?:ix)?|suf(?:f|fix)?|"
    r"comb|pl|un|na|vbl)\.(?![A-Za-z])",
    re.I,
)
mdx_lemma_pattern = re.compile(
    r"^原型:\s*(?:.+?\s+是\s+(?P<lemma>.+?)\s+的(?P<relation>.+)|(?P<plain>.+))$"
)

# Kept exported for backwards compatibility with existing callers/tests.
exam_labels = MDX_EXAM_LABELS

# Faithful Chinese auxiliary annotations for common POS tags (omitted when absent).
POS_CN_LABELS: dict[str, str] = {
    "n.": "名词",
    "vt.": "及物动词",
    "vi.": "不及物动词",
    "v.": "动词",
    "a.": "形容词",
    "adj.": "形容词",
    "ad.": "副词",
    "adv.": "副词",
    "prep.": "介词",
    "conj.": "连词",
    "pron.": "代词",
    "interj.": "感叹词",
    "int.": "感叹词",
    "abbr.": "缩写",
    "num.": "数词",
    "art.": "冠词",
    "aux.": "助动词",
    "un.": "不可数名词",
    "na.": "名词 / 形容词",
    "det.": "限定词",
    "modal.": "情态动词",
    "phr.": "短语",
    "ph.": "短语",
    "pref.": "前缀",
    "prefix.": "前缀",
    "suf.": "后缀",
    "suff.": "后缀",
    "suffix.": "后缀",
    "pl.": "复数",
}

SUBJECT_LABELS: dict[str, str] = {
    "[计]": "[计算机]",
    "[医]": "[医学]",
    "[法]": "[法律]",
    "[经]": "[经济]",
    "[化]": "[化学]",
    "[物]": "[物理]",
    "[电]": "[电工]",
    "[机]": "[机械]",
    "[建]": "[建筑]",
    "[生]": "[生物]",
    "[数]": "[数学]",
    "[财]": "[财经]",
    "[植]": "[植物]",
    "[动]": "[动物]",
    "[昆]": "[昆虫]",
}

# Anchor subject expansion at boundaries so inline CJK alternations such as
# "五十个人[物]", "交流[电]放大器", or "风速表[计]" are never corrupted.
subject_label_pattern = re.compile(
    r"(?:^|(?<=[\s；;，,。(（)）\]]))"
    + "(?:"
    + "|".join(re.escape(label) for label in SUBJECT_LABELS)
    + ")"
)

KNOWN_DOMAIN_TAGS: frozenset[str] = frozenset(
    {
        # Expanded subject labels
        "计算机",
        "医学",
        "法律",
        "经济",
        "化学",
        "物理",
        "电工",
        "机械",
        "建筑",
        "生物",
        "数学",
        "财经",
        "植物",
        "动物",
        "昆虫",
        # High-frequency native ECDICT domain / source / register labels
        "网络",
        "地名",
        "人名",
        "口语",
        "俚语",
        "电子",
        "生化",
        "通信",
        "金融",
        "地质",
        "中医",
        "古语",
        "贸易",
        "统计",
        "电影",
        "矿业",
        "油气",
        "解剖",
        "税收",
        "会计",
        "矿物",
        "美国英语",
        "英国英语",
        "主英国英语",
        "美国俚语",
        "美国口语",
        "谚语",
    }
)
leading_bracket_tag = re.compile(r"^\[([^\[\]]{1,12})\]\s*")

COMPACT_INFLECTION_LABELS: dict[str, str] = {
    "过去式 / 过去分词": "过去式/分词",
    "第三人称单数 / 复数": "三单/复数",
    "第三人称单数": "三单",
}


def strip_xml_illegal_chars(value: str) -> str:
    """Remove characters prohibited by XML 1.0 so DDK validation never aborts."""
    return xml_illegal_chars.sub("", value)


def clean(s: str) -> str:
    s = strip_xml_illegal_chars(unescape(s).replace("\r", ""))
    return spaces.sub(" ", s).strip()


def normalize_definition_punctuation(value: str) -> str:
    """Use a Chinese semicolon between glosses and expand compact domain tags."""
    value = cjk_comma.sub("；", value)
    return subject_label_pattern.sub(lambda m: SUBJECT_LABELS[m.group(0)], value)


def extract_leading_domain_tags(text: str) -> tuple[list[str], str]:
    """Extract known structured leading [domain] tags without swallowing gloss text."""
    tags: list[str] = []
    rest = text
    while True:
        match = leading_bracket_tag.match(rest)
        if not match:
            break
        tag = match.group(1)
        remainder = rest[match.end():]
        if tag not in KNOWN_DOMAIN_TAGS or not remainder.strip():
            break
        tags.append(tag)
        rest = remainder
    return tags, rest


def render_domain_tags_html(tags: list[str]) -> str:
    """Render structured domain/source tags with soft Oxford parentheses."""
    return "".join(f'<span class="domain-tag">({escape(tag)})</span>' for tag in tags)


def render_gloss_html(text: str) -> str:
    """Escape gloss text and wrap fullwidth Chinese semicolons for optical tightening."""
    return escape(text).replace("；", '<span class="sep">；</span>')


def normalize_ipa_symbols(value: str) -> str:
    """Modernize ECDICT's compact phonetic notation into IPA code points."""
    value = value.replace("ә", "ə").replace("'", "ˈ").replace(":", "ː")
    # ECDICT encodes secondary stress with an inline comma before a non-space char.
    value = re.sub(r",(?=\S)", "ˌ", value)
    # ECDICT's legacy spelling uses ae/i/u for æ/ɪ/ʊ. Long vowels retain ː.
    value = value.replace("ae", "æ")
    value = re.sub(r"(?<![ɪ])i(?!ː)", "ɪ", value)
    value = re.sub(r"(?<![ʊ])u(?!ː)", "ʊ", value)
    return value


def normalize_pronunciation_variants(value: str) -> list[str]:
    """Normalize safe legacy IPA symbols and split alternate pronunciations."""
    value = value.strip()
    if len(value) >= 2 and (
        (value[0] == "[" and value[-1] == "]")
        or (value[0] == "/" and value[-1] == "/")
        or (value[0] == "|" and value[-1] == "|")
    ):
        value = value[1:-1].strip()
    value = normalize_ipa_symbols(value)
    # Split ". " variant boundaries (e.g. "li:d. led") while keeping syllable dots ("'sel.fi").
    value = re.sub(r"\.\s+", "; ", value)
    variants: list[str] = []
    for raw_variant in value.split(";"):
        cleaned = raw_variant.strip().strip("/|").strip()
        if cleaned:
            variants.append(cleaned)
    return variants


def normalize_pronunciation(value: str) -> str:
    """Return normalized variants formatted in pure Oxford vertical-bar style."""
    variants = normalize_pronunciation_variants(value)
    if not variants:
        return ""
    return f"| {'; '.join(variants)} |"


def render_pronunciation_html(value: str) -> str:
    """Render pure Oxford vertical-bar IPA without fabricating regional labels."""
    variants = normalize_pronunciation_variants(value)
    if not variants:
        return ""
    if len(variants) == 1:
        inner = (
            '<span class="ipa-unit">'
            '<span class="ipa-pipe ipa-pipe-open">|</span>'
            f'<span class="ipa">{escape(variants[0])}</span>'
            '<span class="ipa-pipe ipa-pipe-close">|</span>'
            "</span>"
        )
        return f'<h3 class="pronunciation">{inner}</h3>'

    units: list[str] = []
    last_index = len(variants) - 1
    for idx, variant in enumerate(variants):
        prefix = '<span class="ipa-pipe ipa-pipe-open">|</span>' if idx == 0 else ""
        suffix = (
            '<span class="ipa-pipe ipa-pipe-close">|</span>'
            if idx == last_index
            else '<span class="ipa-sep">;</span>'
        )
        units.append(
            f'<span class="ipa-unit">{prefix}<span class="ipa">{escape(variant)}</span>{suffix}</span>'
        )
    return f'<h3 class="pronunciation">{"".join(units)}</h3>'


def format_rank_items(oxford: bool, collins: int | None) -> list[str]:
    """Return ordered Oxford 3000 and Collins star rating text fragments."""
    labels: list[str] = []
    if oxford:
        labels.append("Oxford 3000")
    if isinstance(collins, int) and 1 <= collins <= 5:
        labels.append(f"Collins {collins}★")
    return labels


def parse_mdx_rank_marker(value: str) -> tuple[bool, int | None] | None:
    """Parse the MDX's compact Oxford/Collins marker ('-K3', '-5', etc.)."""
    match = re.fullmatch(r"-?(K)?([1-5])?", value)
    if not match or not any(match.groups()):
        return None
    oxford = bool(match.group(1))
    collins = int(match.group(2)) if match.group(2) else None
    return oxford, collins


def format_frequency_parts(bnc: int | None, frq: int | None) -> list[str]:
    """Format corpus ranks in accurate BNC / Contemporary Corpus order."""
    parts: list[str] = []
    if bnc is not None:
        parts.append(f"BNC #{bnc}")
    if frq is not None:
        parts.append(f"当代语料 #{frq}")
    return parts


def circled_number(index: int) -> str:
    """Return a compact dictionary sense number for grouped definitions."""
    symbols = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
    return symbols[index - 1] if index <= len(symbols) else f"{index}."


def pos_letter_label(index: int) -> str:
    """Return uppercase Oxford section lettering (A., B., ...) for multi-POS entries."""
    if index < 26:
        return f"{chr(ord('A') + index)}."
    return f"{index + 1}."


def render_pos_groups(groups: dict[str, list[str]], plain_senses: list[str]) -> str:
    """Render semantically nested POS sections and optional loose domain section."""
    sections: list[str] = []
    multi_pos = len(groups) >= 2
    for pos_index, (pos, definitions) in enumerate(groups.items()):
        letter_html = (
            f'<span class="pos-letter">{pos_letter_label(pos_index)}</span>'
            if multi_pos
            else ""
        )
        pos_cn = POS_CN_LABELS.get(pos.lower())
        pos_cn_html = f'<span class="pos-cn">{escape(pos_cn)}</span>' if pos_cn else ""
        heading = f'<h2 class="pos-heading">{letter_html}{escape(pos)}{pos_cn_html}</h2>'

        single_sense = len(definitions) == 1
        items: list[str] = []
        for sense_index, definition in enumerate(definitions, 1):
            tags, body = extract_leading_domain_tags(definition)
            gloss_inner = f"{render_domain_tags_html(tags)}{render_gloss_html(body)}"
            if single_sense:
                items.append(
                    f'<li class="sense-item single"><span class="gloss">{gloss_inner}</span></li>'
                )
            else:
                items.append(
                    '<li class="sense-item">'
                    f'<span class="sense-num">{circled_number(sense_index)}</span>'
                    f'<span class="gloss">{gloss_inner}</span></li>'
                )
        sections.append(
            f'<section class="pos-section">{heading}'
            f'<ol class="sense-list">{"".join(items)}</ol></section>'
        )

    if plain_senses:
        parsed_loose: list[tuple[list[str], str, bool]] = []
        for definition in plain_senses:
            tags, body = extract_leading_domain_tags(definition)
            is_web = bool(tags and tags[0] == "网络")
            parsed_loose.append((tags, body, is_web))

        has_standard_senses = bool(groups) or any(
            not is_web for _, _, is_web in parsed_loose
        )
        loose_items: list[str] = []
        for tags, body, is_web in parsed_loose:
            if is_web:
                item_class = (
                    "loose-item sense-web-secondary"
                    if has_standard_senses
                    else "loose-item sense-web-only"
                )
            else:
                item_class = "loose-item"
            tags_html = render_domain_tags_html(tags)
            loose_items.append(
                f'<li class="{item_class}">{tags_html}'
                f'<span class="gloss">{render_gloss_html(body)}</span></li>'
            )
        sections.append(
            '<section class="loose-section">'
            '<h2 class="loose-heading">领域补充</h2>'
            f'<ul class="loose-list">{"".join(loose_items)}</ul></section>'
        )

    return "".join(sections)


def _compact_inflection_label(label: str) -> str:
    return COMPACT_INFLECTION_LABELS.get(label, label)


def render_lemma_banner(lemma: str | None, lemma_relation: str | None = None) -> str:
    """Render a light single-line lemma shortcut banner beneath the headword."""
    if not lemma:
        return ""
    target = f"x-dictionary:d:{quote(lemma, safe='')}"
    relation_html = (
        f'<span class="dot-sep">·</span>'
        f'<span class="lemma-relation">{escape(_compact_inflection_label(lemma_relation))}</span>'
        if lemma_relation
        else ""
    )
    return (
        '<div class="lemma-banner">'
        '<span class="lemma-arrow">→</span>'
        '<span class="lemma-label">原型</span>'
        f'<a class="inflect-link" href={quoteattr(target)}>{escape(lemma)}</a>'
        f"{relation_html}</div>"
    )


def render_inflections_row(
    forms: list[tuple[str, str]] | tuple[tuple[str, str], ...],
) -> str:
    """Render clickable inflection links as a quiet footer row."""
    if not forms:
        return ""
    parts: list[str] = []
    for label, form in forms:
        target = f"x-dictionary:d:{quote(form, safe='')}"
        compact_label = _compact_inflection_label(label)
        parts.append(
            '<span class="inflect-item">'
            f'<span class="inflect-role">{escape(compact_label)}</span>'
            f'<a class="inflect-link" href={quoteattr(target)}>{escape(form)}</a>'
            "</span>"
        )
    joined = '<span class="dot-sep">·</span>'.join(parts)
    return (
        '<div class="footer-row footer-row-inflections">'
        '<span class="footer-k">词形</span>'
        f'<span class="footer-v">{joined}</span></div>'
    )


def render_exams_row(tags: tuple[str, ...] | list[str]) -> str:
    """Render exam outline tags as a quiet dot-separated footer row."""
    if not tags:
        return ""
    joined = '<span class="dot-sep">·</span>'.join(
        f'<span class="exam-item">{escape(label)}</span>' for label in tags
    )
    return (
        '<div class="footer-row footer-row-exams">'
        '<span class="footer-k">大纲</span>'
        f'<span class="footer-v">{joined}</span></div>'
    )


def render_index_row(
    *,
    oxford: bool = False,
    collins: int | None = None,
    bnc: int | None = None,
    frq: int | None = None,
) -> str:
    """Render combined ranks + corpus frequency index row with clean XSLT hooks."""
    rank_items = format_rank_items(oxford, collins)
    freq_items = format_frequency_parts(bnc, frq)
    if not rank_items and not freq_items:
        return ""
    segments: list[str] = []
    if rank_items:
        ranks_inner = '<span class="dot-sep">·</span>'.join(
            f'<span class="index-item">{escape(item)}</span>' for item in rank_items
        )
        segments.append(f'<span class="index-ranks">{ranks_inner}</span>')
    if rank_items and freq_items:
        segments.append('<span class="dot-sep index-join">·</span>')
    if freq_items:
        freq_inner = '<span class="dot-sep">·</span>'.join(
            f'<span class="index-item">{escape(item)}</span>' for item in freq_items
        )
        segments.append(f'<span class="index-frequency">{freq_inner}</span>')
    return (
        '<div class="footer-row footer-row-index">'
        '<span class="footer-k">索引</span>'
        f'<span class="footer-v">{"".join(segments)}</span></div>'
    )


def render_entry_footer(
    *,
    forms: list[tuple[str, str]] | tuple[tuple[str, str], ...] = (),
    exam_tags: tuple[str, ...] | list[str] = (),
    oxford: bool = False,
    collins: int | None = None,
    bnc: int | None = None,
    frq: int | None = None,
    extra_meta: list[str] | tuple[str, ...] = (),
) -> str:
    """Render the quiet monochrome footer; omit completely when no rows exist."""
    rows: list[str] = []
    if inflections_row := render_inflections_row(forms):
        rows.append(inflections_row)
    if exams_row := render_exams_row(exam_tags):
        rows.append(exams_row)
    if index_row := render_index_row(
        oxford=oxford, collins=collins, bnc=bnc, frq=frq
    ):
        rows.append(index_row)
    for meta_text in extra_meta:
        rows.append(
            '<div class="footer-row footer-row-meta">'
            '<span class="footer-k">备注</span>'
            f'<span class="footer-v">{escape(meta_text)}</span></div>'
        )
    if not rows:
        return ""
    return f'<footer class="entry-footer">{"".join(rows)}</footer>'


def _parse_mdx_inflection_line(
    value: str,
) -> tuple[list[tuple[str, str]], str | None, str | None] | None:
    """Parse MDX '时态:', '级别:', or '原型:' line into labeled forms / lemma."""
    if value.startswith("时态:"):
        forms = [form.strip() for form in value.removeprefix("时态:").split(",")]
        forms = [form for form in forms if form]
        if not forms:
            return None
        if len(forms) == 4:
            labels = ("过去式", "过去分词", "现在分词", "第三人称单数")
        elif len(forms) == 3:
            labels = ("过去式 / 过去分词", "现在分词", "第三人称单数")
        else:
            # A very small number of upstream entries use this field for generic
            # word forms rather than a complete four-form verb paradigm.
            labels = tuple("词形" for _ in forms)
        return list(zip(labels, forms)), None, None

    if value.startswith("级别:"):
        forms = [form.strip() for form in value.removeprefix("级别:").split(",")]
        forms = [form for form in forms if form]
        if not forms:
            return None
        if len(forms) == 2:
            labels = ("比较级", "最高级")
        else:
            labels = tuple("词形" for _ in forms)
        return list(zip(labels, forms)), None, None

    if value.startswith("原型:"):
        match = mdx_lemma_pattern.fullmatch(value)
        if not match:
            return None
        lemma = (match.group("lemma") or match.group("plain") or "").strip()
        relation = (match.group("relation") or "").strip() or None
        if not lemma:
            return None
        return [], lemma, relation

    return None


def render_inflections(value: str) -> str | None:
    """Render an MDX tense/degree/lemma line into v2.0 inflection or lemma markup."""
    parsed = _parse_mdx_inflection_line(value)
    if parsed is None:
        return None
    forms, lemma, relation = parsed
    parts = [
        part
        for part in (render_lemma_banner(lemma, relation), render_inflections_row(forms))
        if part
    ]
    return "".join(parts) or None


def render_exchange_inflections(exchange: ExchangeInfo) -> tuple[str, str]:
    """Render structured CSV exchange info into (lemma_banner_html, footer_row_html)."""
    return (
        render_lemma_banner(exchange.lemma, exchange.lemma_relation),
        render_inflections_row(exchange.forms),
    )


WORDNET_EN_POS_MAP = {
    "n": "n.",
    "v": "v.",
    "a": "adj.",
    "s": "adj.",
    "r": "adv.",
}
wordnet_dotted_pos = re.compile(r"^(?P<pos>[nvasr])\.(?![A-Za-z])\s*(?P<body>.+)$")
wordnet_bare_pos = re.compile(r"^(?P<pos>[nvsr])\s+(?P<body>.+)$")
wordnet_bare_adj = re.compile(r"^a\s+(?P<body>.+)$")


def _parse_english_definition_line(
    line: str, *, allow_bare_adj: bool = False
) -> tuple[str | None, str]:
    """Extract and normalize a WordNet / standard English POS prefix when present."""
    if match := wordnet_dotted_pos.match(line):
        return WORDNET_EN_POS_MAP[match.group("pos")], match.group("body").strip()
    if match := part_of_speech.match(line):
        raw_pos = match.group("pos").lower()
        return WORDNET_EN_POS_MAP.get(raw_pos, f"{raw_pos}."), line[match.end():].strip()
    if match := wordnet_bare_pos.match(line):
        return WORDNET_EN_POS_MAP[match.group("pos")], match.group("body").strip()
    if allow_bare_adj and (match := wordnet_bare_adj.match(line)):
        return "adj.", match.group("body").strip()
    return None, line


def render_english_definitions(definition_text: str) -> str:
    """Render native WordNet English definitions inside an optional detail block."""
    lines = [clean(line) for line in strip_xml_illegal_chars(definition_text).splitlines()]
    lines = [line for line in lines if line]
    if not lines:
        return ""
    has_bare_wn = any(wordnet_bare_pos.match(line) for line in lines)
    items: list[str] = []
    for line in lines:
        pos, body = _parse_english_definition_line(line, allow_bare_adj=has_bare_wn)
        if pos and body:
            items.append(
                f'<li><span class="en-pos">{escape(pos)}</span>{escape(body)}</li>'
            )
        else:
            items.append(f"<li>{escape(line)}</li>")
    return (
        '<section class="en-block">'
        '<h3 class="en-heading">英文释义</h3>'
        f'<ul class="en-list">{"".join(items)}</ul></section>'
    )


def _split_definition_lines(
    text: str, *, allow_wordnet_pos: bool = False
) -> tuple[dict[str, list[str]], list[str]]:
    """Split multi-line definitions into POS-grouped and unlabelled senses."""
    pos_groups: dict[str, list[str]] = {}
    plain_senses: list[str] = []
    cleaned_lines = [
        clean(raw_line)
        for raw_line in strip_xml_illegal_chars(text).splitlines()
    ]
    cleaned_lines = [line for line in cleaned_lines if line]
    has_bare_wn = allow_wordnet_pos and any(
        wordnet_bare_pos.match(line) for line in cleaned_lines
    )
    for line in cleaned_lines:
        if allow_wordnet_pos:
            pos, body = _parse_english_definition_line(line, allow_bare_adj=has_bare_wn)
            if pos and body:
                pos_groups.setdefault(pos, []).append(
                    normalize_definition_punctuation(body)
                )
            else:
                plain_senses.append(normalize_definition_punctuation(line))
        elif match := part_of_speech.match(line):
            pos = match.group("pos").lower() + "."
            definition = normalize_definition_punctuation(line[match.end():].strip())
            pos_groups.setdefault(pos, []).append(definition)
        else:
            plain_senses.append(normalize_definition_punctuation(line))
    return pos_groups, plain_senses


def render_semantic_rank_badges(frequency: dict[str, object]) -> str:
    labels = []
    if frequency.get("oxford_3000"):
        labels.append("Oxford 3000")
    if isinstance(frequency.get("collins"), int) and frequency["collins"]:
        labels.append(f"Collins {frequency['collins']}★")
    return (
        '<span class="badges study-ranks">'
        + "".join(f'<span class="badge badge-rank">{label}</span>' for label in labels)
        + "</span>"
        if labels
        else ""
    )


def render_semantic_inflections(forms: list[dict[str, str]]) -> str:
    if not forms:
        return ""
    chips = []
    for form in forms:
        word = form["form"]
        target = f"x-dictionary:d:{quote(word, safe='')}"
        chips.append(
            f'<a class="inflection" href={quoteattr(target)}>'
            f'<span class="inflection-kind">{escape(form["label"])}</span>'
            f'<span class="inflection-word">{escape(word)}</span></a>'
        )
    return '<div class="inflections"><span class="inflections-title">词形：</span>' + "".join(chips) + "</div>"


def render_semantic_entry(entry: dict[str, object]) -> str:
    """Render a validated semantic overlay in the experimental learner layout."""
    word = str(entry["word"])
    pronunciation = entry["pronunciation"]
    variants = []
    labels = ("英", "美") if len(pronunciation) == 2 else (None,) * len(pronunciation)
    for label, value in zip(labels, pronunciation):
        variants.append(
            '<span class="pronunciation-variant">'
            + (f'<span class="pronunciation-label">{label}</span>' if label else "")
            + f'<span class="ipa">{escape(value)}</span></span>'
        )
    pronunciation_html = f'<h3 class="pronunciation">{"".join(variants)}</h3>' if variants else ""
    frequency = entry["frequency"]
    header = (
        f'<div class="entry-header"><h1>{escape(word)}</h1>{pronunciation_html}'
        f'{render_semantic_rank_badges(frequency)}</div>'
    )

    groups: dict[str, list[dict[str, object]]] = {}
    for sense in entry["senses"]:
        groups.setdefault(sense["pos"], []).append(sense)
    rendered_groups = []
    for pos, senses in groups.items():
        rendered_senses = []
        for sense in senses:
            domain = f'<span class="semantic-domain">[{escape(sense["domain"])}]</span>' if sense.get("domain") else ""
            notes = "".join(f'<span class="usage-note">{escape(note)}</span>' for note in sense["usage_notes"])
            examples = "".join(
                '<div class="semantic-example"><span class="example-english">'
                f'{escape(example["english"])}</span><span class="example-chinese">{escape(example["chinese"])}</span></div>'
                for example in sense["examples"]
            )
            rendered_senses.append(
                '<div class="sense semantic-sense">'
                f'<span class="sense-number">{circled_number(sense["sense_number"])}</span>'
                '<span class="semantic-content">'
                f'{domain}<span class="english-definition">{escape(sense["english_definition"])}</span>'
                f'<span class="definition">{escape(sense["chinese_definition"])}</span>{notes}{examples}'
                "</span></div>"
            )
        rendered_groups.append(
            f'<div class="pos-group"><span class="pos">{escape(pos)}</span>'
            f'<div class="pos-definitions">{"".join(rendered_senses)}</div></div>'
        )
    core = '<div class="core-senses core-senses-divided">' + "".join(rendered_groups) + "</div>"

    exam_tags = entry["exam_tags"]
    exams = (
        '<div class="exam-outline"><span class="exam-title">考试：</span>'
        f'<span class="exam-list">{" · ".join(escape(tag) for tag in exam_tags)}</span></div>'
        if exam_tags
        else ""
    )
    frequency_parts = []
    if frequency.get("bnc") is not None:
        frequency_parts.append(f'BNC {frequency["bnc"]}')
    if frequency.get("coca") is not None:
        frequency_parts.append(f'COCA {frequency["coca"]}')
    frequency_html = (
        '<div class="study-meta"><span class="frequency-label">词频：</span>'
        f'<span class="frequency-text">{" · ".join(frequency_parts)}</span></div>'
        if frequency_parts
        else ""
    )
    return header + core + render_semantic_inflections(entry["morphology"]) + exams + frequency_html


def render_record(record: DictRecord) -> str:
    """Render a normalized ECDICT CSV record to styled Apple Dictionary XHTML."""
    word = clean(record.word)
    pronunciation_html = render_pronunciation_html(clean(record.phonetic)) if record.phonetic else ""
    header = (
        '<header class="entry-header">'
        f'<h1 class="headword">{escape(word)}</h1>'
        f"{pronunciation_html}</header>"
    )

    exchange = parse_exchange(record.exchange, word)
    lemma_banner = render_lemma_banner(exchange.lemma, exchange.lemma_relation)

    has_chinese = bool(record.translation.strip())
    primary_text = record.translation if has_chinese else record.definition
    pos_groups, plain_senses = _split_definition_lines(
        primary_text, allow_wordnet_pos=not has_chinese
    )

    en_block = (
        render_english_definitions(record.definition)
        if has_chinese and record.definition.strip()
        else ""
    )
    footer = render_entry_footer(
        forms=exchange.forms,
        exam_tags=record.exam_tags,
        oxford=record.oxford,
        collins=record.collins,
        bnc=record.bnc,
        frq=record.frq,
    )

    if not any((pos_groups, plain_senses, lemma_banner, en_block, footer)):
        plain_senses.append("（无释义）")

    core = render_pos_groups(pos_groups, plain_senses)
    return f'<div class="entry-root">{header}{lemma_banner}{core}{en_block}{footer}</div>'


def render(key: str, raw: bytes) -> str:
    """Render a legacy ECDICT 1.0.28 MDX entry to styled Apple Dictionary XHTML."""
    key = clean(key)
    text = strip_xml_illegal_chars(breaks.sub("\n", raw.decode("utf-8", "replace")))
    # MDX stylesheet markers: 1=headword, 3=phonetic, 4=metadata.
    text = marker.sub(lambda m: f"\u0001{m.group(1)}\u0001", text)
    chunks = re.split(r"(\u0001[1-4]\u0001)", text)
    style = "0"
    pronunciations: list[str] = []
    pos_groups: dict[str, list[str]] = {}
    plain_senses: list[str] = []
    extra_meta: list[str] = []
    exam_tags: list[str] = []
    oxford = False
    collins: int | None = None
    bnc: int | None = None
    frq: int | None = None
    inflection_forms: list[tuple[str, str]] = []
    inflection_lemma: str | None = None
    inflection_lemma_relation: str | None = None

    for chunk in chunks:
        hit = re.fullmatch(r"\u0001([1-4])\u0001", chunk)
        if hit:
            style = hit.group(1)
            continue
        for line in chunk.splitlines():
            line = clean(line)
            if not line:
                continue
            if style == "1":
                continue  # the Apple Dictionary heading is emitted below
            if style == "3":
                if rendered_pr := render_pronunciation_html(line):
                    pronunciations.append(rendered_pr)
            elif style == "4" and (parsed_rank := parse_mdx_rank_marker(line)):
                rank_oxford, rank_collins = parsed_rank
                oxford = oxford or rank_oxford
                if rank_collins is not None:
                    collins = rank_collins
            elif style == "4" and (parsed_meta := parse_mdx_metadata(line)):
                tags, parsed_bnc, parsed_frq = parsed_meta
                for tag in tags:
                    if tag not in exam_tags:
                        exam_tags.append(tag)
                if parsed_bnc is not None:
                    bnc = parsed_bnc
                if parsed_frq is not None:
                    frq = parsed_frq
            elif (
                style == "4"
                or line.startswith(("时态:", "级别:", "原型:"))
            ) and (parsed_inflection := _parse_mdx_inflection_line(line)):
                forms, lemma, relation = parsed_inflection
                inflection_forms.extend(forms)
                if lemma and not inflection_lemma:
                    inflection_lemma = lemma
                    inflection_lemma_relation = relation
            elif style == "4":
                extra_meta.append(line)
            elif match := part_of_speech.match(line):
                pos = match.group("pos").lower() + "."
                definition = normalize_definition_punctuation(line[match.end():].strip())
                pos_groups.setdefault(pos, []).append(definition)
            else:
                definition = normalize_definition_punctuation(line)
                plain_senses.append(definition)

    lemma_banner = render_lemma_banner(inflection_lemma, inflection_lemma_relation)
    footer = render_entry_footer(
        forms=inflection_forms,
        exam_tags=exam_tags,
        oxford=oxford,
        collins=collins,
        bnc=bnc,
        frq=frq,
        extra_meta=extra_meta,
    )

    if not any((pos_groups, plain_senses, lemma_banner, footer)):
        plain_senses.append("（无释义）")

    header = (
        '<header class="entry-header">'
        f'<h1 class="headword">{escape(key)}</h1>'
        f'{"".join(pronunciations)}</header>'
    )
    core = render_pos_groups(pos_groups, plain_senses)
    return f'<div class="entry-root">{header}{lemma_banner}{core}{footer}</div>'


def read_bundle_version() -> str:
    """Read CFBundleShortVersionString from dictionary-source/MyInfo.plist."""
    plist_path = PROJECT_ROOT / "dictionary-source" / "MyInfo.plist"
    if plist_path.exists():
        with plist_path.open("rb") as stream:
            data = plistlib.load(stream)
        version = str(data.get("CFBundleShortVersionString") or "").strip()
        if version:
            return version
    return "2.0.0"


def render_front_matter_body(version: str, source_label: str) -> str:
    """Render inner XHTML for the Front/Back Matter informational page."""
    return (
        '<div class="entry-root front-matter">'
        '<header class="front-header">'
        f'<h1 class="headword">ECDICT 简明英汉字典</h1>'
        f'<span class="front-version">v{escape(version)}</span>'
        "</header>"
        f'<p class="front-lead">基于开源项目 skywind3000/ECDICT（{escape(source_label)}）构建的 macOS 原生离线英汉词典，支持 Dictionary.app 与系统三指查询。</p>'
        '<section class="front-section">'
        "<h2>词典偏好设置</h2>"
        "<p>在「词典」→「设置…」（Command-,）中选中本词典，即可按个人阅读习惯实时调整：</p>"
        "<ul>"
        "<li><strong>排版风格与密度</strong>：支持「全衬线辞书风（Songti SC 宋体正文，默认）」与「现代无衬线正文（PingFang SC）」，以及「标准 / 紧凑」两档行距密度。</li>"
        "<li><strong>音标与释义层次</strong>：可开关国际音标（IPA）、次要「网络」释义（仅含网络释义的词条始终保留，避免空白）及 WordNet 原文英文释义。</li>"
        "<li><strong>学习元数据底栏</strong>：可分别控制词形变化与原型跳转、考试大纲标签、词汇评级与语料库词频；全部关闭时自动省略底栏。</li>"
        "</ul>"
        "</section>"
        '<section class="front-section">'
        "<h2>索引与词频口径</h2>"
        "<ul>"
        "<li><strong>Oxford 3000</strong>：牛津 3000 核心词汇标记。</li>"
        "<li><strong>Collins 1★–5★</strong>：柯林斯词频星级，星数越高越常用。</li>"
        "<li><strong>BNC</strong>：英国国家语料库（British National Corpus）词频排名，数字越小越常见。</li>"
        "<li><strong>当代语料</strong>：ECDICT 收录的当代语料库（frq）词频排名，数字越小越常见。</li>"
        "</ul>"
        "</section>"
        '<section class="front-section">'
        "<h2>来源与许可证</h2>"
        "<p>上游词典数据来自 skywind3000/ECDICT（Copyright © 2017 Linwei 及社区贡献者），本仓库保留 MIT License 许可声明。本项目为非官方 macOS 转换版本，与 Apple Inc. 及原作者无隶属关系。</p>"
        "</section>"
        "</div>"
    )


def render_front_matter(version: str, source_label: str) -> str:
    """Render the Dictionary.app Front/Back Matter informational entry."""
    return (
        '<d:entry id="front_back_matter" d:title="关于 ECDICT 简明英汉字典">'
        f"{render_front_matter_body(version, source_label)}"
        "</d:entry>\n"
    )


def detect_source_format(source: Path, requested: str) -> str:
    if requested != "auto":
        return requested
    suffix = source.suffix.lower()
    if suffix == ".csv":
        return "csv"
    if suffix == ".mdx":
        return "mdx"
    raise ValueError(
        f"无法根据扩展名判断源文件格式（{source.name}）；请通过 --format csv 或 --format mdx 显式指定。"
    )


def main(
    source: Path,
    destination: Path,
    semantic_db: Path | None = None,
    *,
    source_format: str = "auto",
    patch_changes: Path | None = None,
    patch_news: Path | None = None,
    ecdict_version: str | None = None,
    include_front_matter: bool = True,
) -> int:
    resolved_format = detect_source_format(source, source_format)
    if resolved_format == "mdx" and (patch_changes or patch_news):
        raise ValueError("--patch-changes 与 --patch-news 仅支持 CSV 输入源。")

    semantic_context = SemanticStore(semantic_db) if semantic_db else nullcontext(None)
    bundle_version = read_bundle_version()
    exported = 0
    stats = LoadStats()

    with semantic_context as semantic_store, destination.open(
        "w", encoding="utf-8", buffering=1024 * 1024
    ) as out:
        out.write('<?xml version="1.0" encoding="UTF-8"?>\n')
        out.write(
            '<d:dictionary xmlns="http://www.w3.org/1999/xhtml" '
            'xmlns:d="http://www.apple.com/DTDs/DictionaryService-1.0.rng">\n'
        )
        if resolved_format == "csv":
            default_label = (
                "CSV + 2026-10 社区修订补丁"
                if (patch_changes or patch_news)
                else "CSV 词库"
            )
            for ordinal, record in enumerate(
                iter_csv_records(
                    source,
                    patch_changes=patch_changes,
                    patch_news=patch_news,
                    stats=stats,
                ),
                1,
            ):
                key = clean(record.word)
                if not key:
                    continue
                semantic_entry = semantic_store.get(key) if semantic_store else None
                body = (
                    render_semantic_entry(semantic_entry)
                    if semantic_entry
                    else render_record(record)
                )
                out.write(
                    f'<d:entry id="ecdict_{ordinal}" d:title={quoteattr(key)}>'
                    f"<d:index d:value={quoteattr(key)}/>"
                )
                out.write(f"{body}</d:entry>\n")
                exported += 1
                if exported % 100000 == 0:
                    print(f"exported {exported}", file=sys.stderr, flush=True)
            print(
                f"CSV export complete: total={exported} "
                f"(base={stats.base_rows}, patched={stats.patched_rows}, added={stats.added_rows})",
                file=sys.stderr,
                flush=True,
            )
        else:
            default_label = "1.0.28 MDX"
            if MDX is None:
                raise RuntimeError(
                    "缺少 readmdict；MDX 导出请先运行 `python3 -m pip install -r requirements.txt`，"
                    "或改用无需 C 扩展的 CSV 源（--format csv）。"
                )
            mdx = MDX(str(source))
            for ordinal, (raw_key, raw_value) in enumerate(mdx.items(), 1):
                key = clean(raw_key.decode("utf-8", "replace"))
                if not key:
                    continue
                semantic_entry = semantic_store.get(key) if semantic_store else None
                body = (
                    render_semantic_entry(semantic_entry)
                    if semantic_entry
                    else render(key, raw_value)
                )
                out.write(
                    f'<d:entry id="ecdict_{ordinal}" d:title={quoteattr(key)}>'
                    f"<d:index d:value={quoteattr(key)}/>"
                )
                out.write(f"{body}</d:entry>\n")
                exported += 1
                if exported % 100000 == 0:
                    print(f"exported {exported}", file=sys.stderr, flush=True)

        if include_front_matter:
            out.write(render_front_matter(bundle_version, ecdict_version or default_label))
        out.write("</d:dictionary>\n")
    return exported


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="ECDICT CSV 或 MDX 源文件")
    parser.add_argument("destination", type=Path, help="Apple Dictionary XML 输出路径")
    parser.add_argument(
        "--format",
        choices=("auto", "csv", "mdx"),
        default="auto",
        help="显式指定输入格式（默认根据扩展名自动判断）",
    )
    parser.add_argument(
        "--patch-changes",
        type=Path,
        help="可选：上游 changes.csv 释义补丁路径（仅 CSV 模式）",
    )
    parser.add_argument(
        "--patch-news",
        type=Path,
        help="可选：上游 news.csv 新增词条路径（仅 CSV 模式）",
    )
    parser.add_argument(
        "--ecdict-version",
        help="写入前言与附录页的数据源版本说明",
    )
    parser.add_argument(
        "--no-front-matter",
        action="store_true",
        help="不输出 front_back_matter 说明词条",
    )
    parser.add_argument(
        "--semantic-db",
        type=Path,
        help="validated semantic_entries.sqlite overlay",
    )
    arguments = parser.parse_args()
    main(
        arguments.source,
        arguments.destination,
        arguments.semantic_db,
        source_format=arguments.format,
        patch_changes=arguments.patch_changes,
        patch_news=arguments.patch_news,
        ecdict_version=arguments.ecdict_version,
        include_front_matter=not arguments.no_front_matter,
    )
