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
cjk_comma = re.compile(r"(?<=[\u3400-\u9fff]),\s*(?=[\u3400-\u9fff])")
part_of_speech = re.compile(
    r"^(?P<pos>n|v[ti]?|a(?:dj)?|ad(?:v)?|prep|conj|pron|aux|num|"
    r"int(?:erj)?|art|abbr|det|modal|phr|pref(?:ix)?|suf(?:fix)?|"
    r"comb|pl)\.",
    re.I,
)
mdx_lemma_pattern = re.compile(
    r"^原型:\s*(?:.+?\s+是\s+(?P<lemma>.+?)\s+的(?P<relation>.+)|(?P<plain>.+))$"
)

# Kept exported for backwards compatibility with existing callers/tests.
exam_labels = MDX_EXAM_LABELS

SUBJECT_LABELS = {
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
}
subject_label_pattern = re.compile(
    "|".join(re.escape(label) for label in SUBJECT_LABELS)
)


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


def normalize_ipa_symbols(value: str) -> str:
    """Modernize ECDICT's compact phonetic notation into IPA code points."""
    value = value.replace("ә", "ə").replace("'", "ˈ").replace(":", "ː")
    # ECDICT's legacy spelling uses ae/i/u for æ/ɪ/ʊ. Long vowels retain ː.
    value = value.replace("ae", "æ")
    value = re.sub(r"(?<![ɪ])i(?!ː)", "ɪ", value)
    value = re.sub(r"(?<![ʊ])u(?!ː)", "ʊ", value)
    return value


def normalize_pronunciation_variants(value: str) -> list[str]:
    """Normalize safe legacy symbols and split alternate pronunciations."""
    value = value.strip()
    if value.startswith("[") and value.endswith("]"):
        value = value[1:-1].strip()
    if value.startswith("/") and value.endswith("/"):
        value = value[1:-1].strip()
    value = normalize_ipa_symbols(value)
    value = re.sub(r"\.\s+(?=ˈ)", "; ", value)
    return [
        f"/{variant.strip().strip('/')}/"
        for variant in value.split(";")
        if variant.strip()
    ]


def normalize_pronunciation(value: str) -> str:
    """Return normalized variants as compact display text."""
    return "  ".join(normalize_pronunciation_variants(value))


def render_pronunciation_html(value: str) -> str:
    """Render normalized phonetic variants with optional UK/US labels."""
    normalized = normalize_pronunciation_variants(value)
    if not normalized:
        return ""
    labels = ("英", "美") if len(normalized) == 2 else (None,) * len(normalized)
    variants = "".join(
        '<span class="pronunciation-variant">'
        + (f'<span class="pronunciation-label">{label}</span>' if label else "")
        + f'<span class="ipa">{escape(variant)}</span></span>'
        for label, variant in zip(labels, normalized)
    )
    return f'<h3 class="pronunciation">{variants}</h3>' if variants else ""


def render_rank_badges_from_values(oxford: bool, collins: int | None) -> str:
    """Render Oxford 3000 and Collins star rating badges."""
    labels: list[str] = []
    if oxford:
        labels.append("Oxford 3000")
    if isinstance(collins, int) and 1 <= collins <= 5:
        labels.append(f"Collins {collins}★")
    if not labels:
        return ""
    badges = "".join(
        f'<span class="badge badge-rank">{label}</span>' for label in labels
    )
    return f'<span class="badges study-ranks">{badges}</span>'


def render_rank_badges(value: str) -> str | None:
    """Expand the MDX's compact Oxford/Collins marker into study badges."""
    match = re.fullmatch(r"-?(K)?([1-5])?", value)
    if not match or not any(match.groups()):
        return None
    oxford = bool(match.group(1))
    collins = int(match.group(2)) if match.group(2) else None
    rendered = render_rank_badges_from_values(oxford, collins)
    return rendered or None


def format_frequency_parts(bnc: int | None, frq: int | None) -> list[str]:
    """Format corpus ranks in accurate BNC / Contemporary Corpus order."""
    parts: list[str] = []
    if bnc is not None:
        parts.append(f"BNC #{bnc}")
    if frq is not None:
        parts.append(f"当代语料 #{frq}")
    return parts


def render_metadata_badges(value: str) -> str | None:
    """Expand exam tags and BNC/contemporary ranks from an MDX metadata line."""
    parsed = parse_mdx_metadata(value)
    if parsed is None:
        return None
    tags, bnc, frq = parsed
    badges = [
        f'<span class="badge badge-exam">{escape(label)}</span>' for label in tags
    ]
    for label in format_frequency_parts(bnc, frq):
        badges.append(
            f'<span class="badge badge-frequency">{escape(label)}</span>'
        )
    return f'<div class="badges meta-badges">{"".join(badges)}</div>'


def render_metadata_sections(
    tags: tuple[str, ...],
    bnc: int | None,
    frq: int | None,
) -> tuple[str | None, str | None]:
    """Render corpus frequency text and exam outline section from parsed fields."""
    frequency_parts = format_frequency_parts(bnc, frq)
    frequency_text = " · ".join(frequency_parts)
    exam_labels_text = " · ".join(escape(label) for label in tags)

    study = (
        f'<span class="frequency-text">{escape(frequency_text)}</span>'
        if frequency_text
        else None
    )
    footer = (
        '<div class="exam-outline"><span class="exam-title">考试：</span>'
        f'<span class="exam-list">{exam_labels_text}</span></div>'
        if exam_labels_text
        else None
    )
    return study, footer


def render_metadata_groups(value: str) -> tuple[str | None, str | None] | None:
    """Render corpus ranks as secondary text and exams as subdued labels."""
    parsed = parse_mdx_metadata(value)
    if parsed is None:
        return None
    tags, bnc, frq = parsed
    return render_metadata_sections(tags, bnc, frq)


def circled_number(index: int) -> str:
    """Return a compact dictionary sense number for grouped definitions."""
    symbols = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
    return symbols[index - 1] if index <= len(symbols) else f"{index}."


def render_pos_groups(groups: dict[str, list[str]], plain_senses: list[str]) -> str:
    """Render each part of speech once, numbering only distinct source lines."""
    rendered_groups, continuations = [], []
    sequence = 0
    for pos, definitions in groups.items():
        numbered = len(definitions) > 1
        for index, definition in enumerate(definitions, 1):
            continuation = index > 1
            group_class = "pos-group pos-continuation" if continuation else "pos-group"
            pos_class = "pos continuation-pos" if continuation else "pos"
            sense = (
                '<div class="sense">'
                + (
                    f'<span class="sense-number">{circled_number(index)}</span>'
                    if numbered
                    else ""
                )
                + f'<span class="definition">{escape(definition)}</span></div>'
            )
            group = (
                f'<div class="{group_class}" style="order:{sequence}">'
                f'<span class="{pos_class}">{escape(pos)}</span>'
                f'<div class="pos-definitions">{sense}</div></div>'
            )
            (continuations if continuation else rendered_groups).append(group)
            sequence += 1
    rendered_groups.extend(continuations)
    rendered_groups.extend(
        f'<div class="sense loose-sense" style="order:{sequence}">{escape(definition)}</div>'
        for definition in plain_senses
    )
    return "".join(rendered_groups)


def _render_inflection_chips(
    forms: list[tuple[str, str]] | tuple[tuple[str, str], ...],
    *,
    lemma: str | None = None,
    lemma_relation: str | None = None,
) -> str:
    chips: list[str] = []
    if lemma:
        target = f"x-dictionary:d:{quote(lemma, safe='')}"
        kind = f"原型（{lemma_relation}）" if lemma_relation else "原型"
        chips.append(
            f'<a class="inflection inflection-lemma" href={quoteattr(target)}>'
            f'<span class="inflection-kind">{escape(kind)}</span>'
            f'<span class="inflection-word">{escape(lemma)}</span></a>'
        )
    for label, form in forms:
        target = f"x-dictionary:d:{quote(form, safe='')}"
        chips.append(
            f'<a class="inflection" href={quoteattr(target)}>'
            f'<span class="inflection-kind">{escape(label)}</span>'
            f'<span class="inflection-word">{escape(form)}</span></a>'
        )
    if not chips:
        return ""
    return (
        '<div class="inflections"><span class="inflections-title">词形变化</span>'
        f'{"".join(chips)}</div>'
    )


def _parse_mdx_inflection_line(value: str) -> tuple[list[tuple[str, str]], str | None, str | None] | None:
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
    """Render the MDX's flattened verb/degree/lemma forms as labelled chips."""
    parsed = _parse_mdx_inflection_line(value)
    if parsed is None:
        return None
    forms, lemma, relation = parsed
    rendered = _render_inflection_chips(forms, lemma=lemma, lemma_relation=relation)
    return rendered or None


def render_exchange_inflections(exchange: ExchangeInfo) -> str:
    """Render structured CSV exchange info as clickable inflection & lemma chips."""
    return _render_inflection_chips(
        exchange.forms,
        lemma=exchange.lemma,
        lemma_relation=exchange.lemma_relation,
    )


def render_english_definitions(definition_text: str) -> str:
    """Render native WordNet English definitions inside an optional detail block."""
    lines = [clean(line) for line in strip_xml_illegal_chars(definition_text).splitlines()]
    lines = [line for line in lines if line]
    if not lines:
        return ""
    items: list[str] = []
    for line in lines:
        if match := part_of_speech.match(line):
            pos = match.group("pos") + "."
            body = line[match.end():].strip()
            items.append(
                f'<div class="en-definition"><span class="en-pos">{escape(pos)}</span> '
                f'<span class="en-text">{escape(body)}</span></div>'
            )
        else:
            items.append(
                f'<div class="en-definition"><span class="en-text">{escape(line)}</span></div>'
            )
    return (
        '<div class="en-definitions">'
        '<div class="en-definitions-title">英文释义</div>'
        f'{"".join(items)}</div>'
    )


def _split_definition_lines(text: str) -> tuple[dict[str, list[str]], list[str]]:
    """Split multi-line definitions into POS-grouped and unlabelled senses."""
    pos_groups: dict[str, list[str]] = {}
    plain_senses: list[str] = []
    for raw_line in strip_xml_illegal_chars(text).splitlines():
        line = clean(raw_line)
        if not line:
            continue
        if match := part_of_speech.match(line):
            pos = match.group("pos") + "."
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
    """Render a validated semantic overlay in the compact learner layout."""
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
    rank_badges_html = render_rank_badges_from_values(record.oxford, record.collins)
    header = (
        f'<div class="entry-header"><h1>{escape(word)}</h1>'
        f"{pronunciation_html}{rank_badges_html}</div>"
    )

    has_chinese = bool(record.translation.strip())
    primary_text = record.translation if has_chinese else record.definition
    pos_groups, plain_senses = _split_definition_lines(primary_text)

    en_def_html = (
        render_english_definitions(record.definition)
        if has_chinese and record.definition.strip()
        else ""
    )
    inflection_html = render_exchange_inflections(parse_exchange(record.exchange, word))
    study_span, exam_html = render_metadata_sections(record.exam_tags, record.bnc, record.frq)
    study_html = (
        f'<div class="study-meta"><span class="frequency-label">词频：</span>{study_span}</div>'
        if study_span
        else ""
    )

    details_parts = [part for part in (en_def_html, inflection_html, exam_html, study_html) if part]
    if not any((pos_groups, plain_senses, details_parts)):
        plain_senses.append("（无释义）")

    core_content = render_pos_groups(pos_groups, plain_senses)
    core = f'<div class="core-senses">{core_content}</div>' if core_content else ""
    details = (
        f'<div class="entry-details">{"".join(details_parts)}</div>'
        if details_parts
        else ""
    )
    return header + core + details


def render(key: str, raw: bytes) -> str:
    """Render a legacy ECDICT 1.0.28 MDX entry to styled Apple Dictionary XHTML."""
    key = clean(key)
    text = strip_xml_illegal_chars(breaks.sub("\n", raw.decode("utf-8", "replace")))
    # MDX stylesheet markers: 1=headword, 3=phonetic, 4=metadata.
    text = marker.sub(lambda m: f"\u0001{m.group(1)}\u0001", text)
    chunks = re.split(r"(\u0001[1-4]\u0001)", text)
    style = "0"
    pronunciations, rank_badges, frequency_parts = [], [], []
    pos_groups: dict[str, list[str]] = {}
    plain_senses, metadata_parts, exam_parts = [], [], []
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
            elif style == "4" and (badges := render_rank_badges(line)):
                rank_badges.append(badges)
            elif style == "4" and (groups := render_metadata_groups(line)):
                study, footer = groups
                if study:
                    frequency_parts.append(study)
                if footer:
                    exam_parts.append(footer)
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
                metadata_parts.append(f'<div class="meta">{escape(line)}</div>')
            elif match := part_of_speech.match(line):
                pos = match.group("pos") + "."
                definition = normalize_definition_punctuation(line[match.end():].strip())
                pos_groups.setdefault(pos, []).append(definition)
            else:
                definition = normalize_definition_punctuation(line)
                plain_senses.append(definition)

    inflection_html = _render_inflection_chips(
        inflection_forms,
        lemma=inflection_lemma,
        lemma_relation=inflection_lemma_relation,
    )
    inflection_parts = [inflection_html] if inflection_html else []

    if not any((pos_groups, plain_senses, inflection_parts, metadata_parts, exam_parts, frequency_parts)):
        plain_senses.append("（无释义）")

    header = (
        f'<div class="entry-header"><h1>{escape(key)}</h1>'
        f'{"".join(pronunciations)}{"".join(rank_badges)}</div>'
    )
    study_meta = "".join(frequency_parts)
    study = (
        f'<div class="study-meta"><span class="frequency-label">词频：</span>{study_meta}</div>'
        if study_meta
        else ""
    )
    core_content = render_pos_groups(pos_groups, plain_senses)
    core = f'<div class="core-senses">{core_content}</div>' if core_content else ""
    details_list = inflection_parts + exam_parts + ([study] if study else []) + metadata_parts
    details = "".join(details_list)
    return header + core + (f'<div class="entry-details">{details}</div>' if details else "")


def read_bundle_version() -> str:
    """Read CFBundleShortVersionString from dictionary-source/MyInfo.plist."""
    plist_path = PROJECT_ROOT / "dictionary-source" / "MyInfo.plist"
    if plist_path.exists():
        with plist_path.open("rb") as stream:
            data = plistlib.load(stream)
        version = str(data.get("CFBundleShortVersionString") or "").strip()
        if version:
            return version
    return "1.3.0"


def render_front_matter(version: str, source_label: str) -> str:
    """Render the Dictionary.app Front/Back Matter informational entry."""
    return (
        '<d:entry id="front_back_matter" d:title="关于 ECDICT 简明英汉字典">'
        '<div class="front-matter">'
        f"<h1>ECDICT 简明英汉字典 v{escape(version)}</h1>"
        f'<p class="front-lead">基于开源项目 skywind3000/ECDICT（{escape(source_label)}）转换而成的 macOS 离线英汉词典。</p>'
        "<h2>词典偏好设置</h2>"
        "<p>可在「词典」→「设置…」（Command-,）中选中本词典，按个人习惯自由显示或隐藏音标、评级徽章、英文释义（WordNet 原文）、词形变化与原型跳转、考试大纲标签以及语料库词频。</p>"
        "<h2>徽章与词频说明</h2>"
        "<ul>"
        "<li><strong>Oxford 3000</strong>：牛津 3000 核心词汇标记。</li>"
        "<li><strong>Collins 1★–5★</strong>：柯林斯词频星级，星数越高越常用。</li>"
        "<li><strong>BNC</strong>：英国国家语料库（British National Corpus）词频排名，数字越小越常见。</li>"
        "<li><strong>当代语料</strong>：ECDICT 收录的当代语料库（frq）词频排名，数字越小越常见。</li>"
        "</ul>"
        "<h2>来源与许可证</h2>"
        "<p>上游词典数据来自 skywind3000/ECDICT（Copyright © 2017 Linwei 及社区贡献者），本仓库保留 MIT License 许可声明。本项目为非官方 macOS 转换版本，与 Apple Inc. 及原作者无隶属关系。</p>"
        "</div></d:entry>\n"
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
