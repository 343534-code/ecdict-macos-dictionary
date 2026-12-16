import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

from scripts.ecdict_data import DictRecord
from scripts.export_ecdict_styled import render, render_record


ROOT = Path(__file__).resolve().parents[1]
PREFS_HTML = ROOT / "dictionary-source" / "MyDictionary_prefs.html"
XSL_FILE = ROOT / "dictionary-source" / "MyDictionary.xsl"
INFO_PLIST = ROOT / "dictionary-source" / "MyInfo.plist"
CSS_FILE = ROOT / "dictionary-source" / "MyDictionary.css"
INSTALL_SH = ROOT / "scripts" / "install.sh"

XSLT_NS = {"xsl": "http://www.w3.org/1999/XSL/Transform"}
XHTML_NS = {"x": "http://www.w3.org/1999/xhtml"}


def wrap_entry(body: str, *, with_ns: bool = True, entry_id: str = "ecdict_1", title: str = "sample") -> str:
    xmlns = 'xmlns="http://www.w3.org/1999/xhtml" ' if with_ns else ""
    return (
        f'<d:entry {xmlns}xmlns:d="http://www.apple.com/DTDs/DictionaryService-1.0.rng" '
        f'id="{entry_id}" d:title="{title}">{body}</d:entry>'
    )


def run_xslt(entry_xml: str, params: dict[str, str] | None = None) -> str:
    cmd = ["xsltproc"]
    for key, value in (params or {}).items():
        cmd.extend(["--stringparam", key, value])
    cmd.extend([str(XSL_FILE), "-"])
    proc = subprocess.run(
        cmd,
        input=entry_xml,
        text=True,
        capture_output=True,
        check=True,
    )
    return proc.stdout


def extract_element_text(xml_output: str, class_token: str) -> str:
    """Parse XSLT output and return concatenated text of the first element matching class_token."""
    # Strip XHTML 1.1 DOCTYPE so ElementTree parses offline without fetching DTDs.
    cleaned = re.sub(r"<!DOCTYPE[^>]+>", "", xml_output, count=1)
    root = ET.fromstring(cleaned)
    for elem in root.iter():
        cls = f" {(elem.get('class') or '').strip()} "
        if f" {class_token} " in cls:
            return "".join(elem.itertext())
    return ""


class PreferenceContractTests(unittest.TestCase):
    def test_prefs_html_plist_and_xsl_keys_are_in_sync(self):
        prefs_tree = ET.parse(PREFS_HTML)
        html_keys: set[str] = set()
        html_inputs: list[tuple[str, str, str]] = []
        html_version: str | None = None
        # Apple Dictionary.app GetPrefs.js / SetPrefs.js scans <div class="query"> descendants.
        parent_map = {child: parent for parent in prefs_tree.iter() for child in parent}
        for inp in prefs_tree.findall(".//x:input", XHTML_NS):
            ancestor = parent_map.get(inp)
            found_query_div = False
            while ancestor is not None:
                if ancestor.tag == "{http://www.w3.org/1999/xhtml}div":
                    found_query_div = ancestor.get("class") == "query"
                    break
                ancestor = parent_map.get(ancestor)
            self.assertTrue(
                found_query_div,
                "Dictionary.app requires every preference <input> to live inside <div class=\"query\">",
            )
            input_type = inp.get("type") or ""
            name = inp.get("name") or ""
            value = inp.get("value") or ""
            if input_type == "hidden" and name == "version":
                html_version = value
            elif input_type == "radio" and name:
                # SetPrefs.js treats any key containing '-' as a checkbox via /(.*)-(.*)/.
                self.assertNotIn("-", name, f"Radio name {name!r} must not contain '-'")
                html_keys.add(name)
                html_inputs.append((input_type, name, value))
            elif input_type == "checkbox" and name and value:
                # Apple SetPrefs.js uses greedy /(.*)-(.*)/, so extra hyphens break checkbox hydration.
                self.assertNotIn("-", name, f"Checkbox name {name!r} must not contain '-'")
                self.assertNotIn("-", value, f"Checkbox value {value!r} must not contain '-'")
                html_keys.add(f"{name}-{value}")
                html_inputs.append((input_type, name, value))

        expected_keys = {
            "typography",
            "density",
            "pronunciation",
            "display-web",
            "display-ranks",
            "display-endef",
            "display-inflections",
            "display-exams",
            "display-frequency",
        }
        self.assertEqual(html_version, "4")
        self.assertEqual(html_keys, expected_keys)

        with INFO_PLIST.open("rb") as stream:
            plist_data = plistlib.load(stream)
        self.assertEqual(
            plist_data["CFBundleIdentifier"],
            "com.ecdict.dictionary.concise-english-chinese",
        )
        self.assertEqual(plist_data["CFBundleShortVersionString"], "2.0.0")
        default_prefs = plist_data["DCSDictionaryDefaultPrefs"]
        self.assertEqual(default_prefs["version"], html_version)
        self.assertEqual(set(default_prefs.keys()) - {"version"}, html_keys)
        self.assertEqual(default_prefs["typography"], "0")
        self.assertEqual(default_prefs["density"], "0")
        self.assertEqual(default_prefs["pronunciation"], "0")
        self.assertEqual(default_prefs["display-web"], "1")
        self.assertEqual(default_prefs["display-endef"], "0")

        # Simulate Apple SetPrefs.js greedy /(.*)-(.*)/ hydration for every non-version key.
        for pref_key, pref_val in default_prefs.items():
            if pref_key == "version":
                continue
            m = re.match(r"^(.*)-(.*)$", pref_key)
            if m:
                target_type, target_name, target_value = "checkbox", m.group(1), m.group(2)
            else:
                target_type, target_name, target_value = "radio", pref_key, pref_val
            self.assertIn(
                (target_type, target_name, target_value),
                html_inputs,
                f"Apple SetPrefs.js could not hydrate preference {pref_key!r}={pref_val!r}",
            )

        xsl_tree = ET.parse(XSL_FILE)
        xsl_params = {
            param.get("name")
            for param in xsl_tree.findall("xsl:param", XSLT_NS)
            if param.get("name")
        }
        self.assertEqual(xsl_params, html_keys)

    def test_production_css_enforces_v2_oxford_and_edge_case_constraints(self):
        css = CSS_FILE.read_text(encoding="utf-8")
        # System dark mode media query, zero data-theme dependence, zero hardcoded page bg.
        self.assertIn("@media (prefers-color-scheme: dark)", css)
        self.assertNotIn("data-theme", css)
        self.assertNotRegex(css, r"(?:html|body|\.entry-root)\s*\{[^}]*background(?:-color)?\s*:")
        # No legacy .pos-continuation or Flex order hack.
        self.assertNotIn(".pos-continuation", css)
        self.assertNotRegex(css, r"(?<![A-Za-z-])order\s*:")
        # Mandatory edge-case fixes.
        self.assertIn("minmax(26px, max-content) minmax(0, 1fr)", css)
        self.assertIn(".pos-section + .loose-section", css)
        self.assertRegex(css, r"\.loose-item\s*\{\s*display:\s*block;\s*\}")
        self.assertRegex(css, r"\.domain-tag\s*\{[^}]*margin-right:\s*6px;")
        # Production .en-block must stay visible when XSLT emits it.
        self.assertRegex(css, r"\.en-block\s*\{[^}]*display:\s*block;")
        # Oxford full-window margins, ui-serif 500 headword & bold Songti default (no antialiased thinning),
        # Apple SF ss07 IPA, halt punctuation, Style C footer key tag, atomic wrapping, and Look Up contrast.
        self.assertIn("padding: 26px 32px 28px;", css)
        self.assertIn("--font-gloss-serif: ui-serif,", css)
        self.assertIn('font-feature-settings: "ss07";', css)
        self.assertIn('font-feature-settings: "halt";', css)
        self.assertNotIn("-webkit-font-smoothing: antialiased;", css)
        self.assertRegex(css, r"\.footer-row\s*\{[^}]*grid-template-columns:\s*max-content minmax\(0, 1fr\);")
        self.assertRegex(css, r"\.footer-row\s*\{[^}]*align-items:\s*start;")
        self.assertRegex(css, r"\.inflect-item,\s*\.exam-item,\s*\.index-item\s*\{[^}]*display:\s*inline-block;")
        self.assertIn(".dot-sep::after", css)
        self.assertRegex(css, r"\.footer-k\s*\{[^}]*background:\s*var\(--tag-bg\);")
        self.assertIn("--fg-primary: rgb(242, 242, 242);", css)
        self.assertIn("--fg-primary: rgba(255, 255, 255, 0.95);", css)
        self.assertIn("--tag-bg: rgba(255, 255, 255, 0.11);", css)
        self.assertIn("html.apple_client-panel", css)
        # Compact density overrides must follow both base and .apple_client-panel defaults.
        self.assertIn(".apple_client-panel .entry-root.entry-density-compact", css)
        self.assertGreater(
            css.index(".apple_client-panel .entry-root.entry-density-compact"),
            css.index(".apple_client-panel .entry-root"),
        )


@unittest.skipUnless(shutil.which("xsltproc"), "xsltproc is required for XSLT transformation tests")
class PreferenceXsltTransformTests(unittest.TestCase):
    def setUp(self):
        record = DictRecord(
            word="release",
            phonetic="ri'li:s",
            translation="n. 释放, 发泄\nvt. 发布\n[计] 版本\n[网络] 发行版",
            definition="n. the act of freeing",
            collins=5,
            oxford=True,
            exam_tags=("考研", "CET4"),
            bnc=1232,
            frq=1120,
            exchange="p:released/d:released/i:releasing/3:releases",
        )
        self.body = render_record(record)
        self.entry_with_ns = wrap_entry(self.body, with_ns=True, title="release")
        self.entry_no_ns = wrap_entry(self.body, with_ns=False, title="release")

    def test_defaults_inject_classes_keep_core_details_and_hide_en_block(self):
        for xml_input in (self.entry_with_ns, self.entry_no_ns):
            with self.subTest(has_ns="xhtml" in xml_input):
                out = run_xslt(xml_input)
                self.assertIn(
                    'class="entry-root entry-style-editorial-serif entry-density-standard"',
                    out,
                )
                self.assertIn("rɪˈliːs", out)
                self.assertIn("Oxford 3000", out)
                self.assertIn("发行版", out)
                self.assertIn('class="footer-row footer-row-inflections"', out)
                self.assertIn('class="footer-row footer-row-exams"', out)
                self.assertIn('class="footer-row footer-row-index"', out)
                self.assertIn('class="entry-footer"', out)
                self.assertNotIn('class="en-block"', out)

    def test_typography_and_density_radios_inject_expected_classes(self):
        out = run_xslt(self.entry_with_ns, {"typography": "1", "density": "1"})
        self.assertIn(
            'class="entry-root entry-style-editorial-sans entry-density-compact"',
            out,
        )

    def test_enabling_english_definitions_shows_wordnet_block(self):
        out = run_xslt(self.entry_with_ns, {"display-endef": "1"})
        self.assertIn('class="en-block"', out)
        self.assertIn("the act of freeing", out)

    def test_each_preference_toggle_hides_only_its_own_section(self):
        out_no_pr = run_xslt(self.entry_with_ns, {"pronunciation": "1"})
        self.assertNotIn('class="pronunciation"', out_no_pr)
        self.assertIn("Oxford 3000", out_no_pr)

        out_no_infl = run_xslt(self.entry_with_ns, {"display-inflections": "0"})
        self.assertNotIn("footer-row-inflections", out_no_infl)
        self.assertIn("footer-row-exams", out_no_infl)

        out_no_exams = run_xslt(self.entry_with_ns, {"display-exams": "0"})
        self.assertNotIn("footer-row-exams", out_no_exams)
        self.assertIn("footer-row-index", out_no_exams)

    def test_lemma_banner_follows_display_inflections(self):
        took_xml = wrap_entry(
            render_record(
                DictRecord(word="took", phonetic="tuk", translation="take的过去式", exchange="0:take/1:p")
            ),
            title="took",
        )
        self.assertIn('class="lemma-banner"', run_xslt(took_xml))
        self.assertNotIn('class="lemma-banner"', run_xslt(took_xml, {"display-inflections": "0"}))

    def test_secondary_web_toggle_omits_empty_loose_section_and_protects_web_only(self):
        # 1) Mixed entry with both [计] and secondary [网络]: keeps .loose-section & [计].
        out_mixed = run_xslt(self.entry_with_ns, {"display-web": "0"})
        self.assertIn('class="loose-section"', out_mixed)
        self.assertIn("版本", out_mixed)
        self.assertNotIn("发行版", out_mixed)

        # 2) Entry whose loose-section has ONLY secondary [网络]: omits entire .loose-section!
        cardstock_body = render_record(
            DictRecord(
                word="cardstock",
                phonetic="kɑ:d stɔk",
                translation="un. 卡片材料\n[网络] 卡片纸；标准卡片",
            )
        )
        for with_ns in (True, False):
            with self.subTest(case="cardstock", with_ns=with_ns):
                out_card = run_xslt(
                    wrap_entry(cardstock_body, with_ns=with_ns, title="cardstock"),
                    {"display-web": "0"},
                )
                self.assertIn("卡片材料", out_card)
                self.assertNotIn("卡片纸", out_card)
                self.assertNotIn("loose-section", out_card)
                self.assertNotIn("领域补充", out_card)

        # 3) Web-only entry (GitHub): .sense-web-only is NEVER hidden.
        github_body = render_record(
            DictRecord(word="GitHub", translation="[网络] 源码托管；开源项目")
        )
        out_gh = run_xslt(wrap_entry(github_body, title="GitHub"), {"display-web": "0"})
        self.assertIn('class="loose-section"', out_gh)
        self.assertIn("源码托管", out_gh)

    def test_index_row_leaves_zero_stray_separator_dots_in_all_combinations(self):
        for with_ns in (True, False):
            xml_input = self.entry_with_ns if with_ns else self.entry_no_ns
            with self.subTest(with_ns=with_ns):
                # Both ON -> join dot present
                both = run_xslt(xml_input, {"display-ranks": "1", "display-frequency": "1"})
                self.assertIn("index-join", both)
                self.assertEqual(
                    extract_element_text(both, "footer-row-index"),
                    "索引Oxford 3000·Collins 5★·BNC #1232·当代语料 #1120",
                )

                # Ranks ON, Frequency OFF -> NO join dot, NO trailing ·
                ranks_only = run_xslt(xml_input, {"display-ranks": "1", "display-frequency": "0"})
                self.assertNotIn("index-join", ranks_only)
                self.assertNotIn("BNC", ranks_only)
                ranks_text = extract_element_text(ranks_only, "footer-row-index")
                self.assertEqual(ranks_text, "索引Oxford 3000·Collins 5★")
                self.assertFalse(ranks_text.endswith("·"))

                # Ranks OFF, Frequency ON -> NO join dot, NO leading ·
                freq_only = run_xslt(xml_input, {"display-ranks": "0", "display-frequency": "1"})
                self.assertNotIn("index-join", freq_only)
                self.assertNotIn("Oxford 3000", freq_only)
                freq_text = extract_element_text(freq_only, "footer-row-index")
                self.assertEqual(freq_text, "索引BNC #1232·当代语料 #1120")
                self.assertFalse(freq_text.removeprefix("索引").startswith("·"))

                # Both OFF -> entire index row omitted
                neither = run_xslt(xml_input, {"display-ranks": "0", "display-frequency": "0"})
                self.assertNotIn("footer-row-index", neither)

    def test_single_side_index_omits_footer_when_its_side_is_toggled_off(self):
        ranks_only_entry = wrap_entry(
            render_record(DictRecord(word="core", translation="n. 核心", oxford=True)),
            title="core",
        )
        # Even though display-frequency=1, entry has no frequency -> footer must vanish.
        out = run_xslt(ranks_only_entry, {"display-ranks": "0", "display-frequency": "1"})
        self.assertNotIn("footer-row-index", out)
        self.assertNotIn("<footer", out)

        freq_only_entry = wrap_entry(
            render_record(DictRecord(word="taliban", translation="n. 塔利班", frq=6947)),
            title="taliban",
        )
        out2 = run_xslt(freq_only_entry, {"display-ranks": "1", "display-frequency": "0"})
        self.assertNotIn("footer-row-index", out2)
        self.assertNotIn("<footer", out2)

    def test_disabling_all_footer_prefs_omits_footer_element_completely(self):
        params = {
            "display-inflections": "0",
            "display-exams": "0",
            "display-ranks": "0",
            "display-frequency": "0",
        }
        for xml_input in (self.entry_with_ns, self.entry_no_ns):
            with self.subTest(has_ns="xhtml" in xml_input):
                out = run_xslt(xml_input, params)
                self.assertNotIn("<footer", out)
                self.assertNotIn("entry-footer", out)
                self.assertIn("释放", out)

    def test_ungated_mdx_meta_keeps_footer_even_when_all_footer_prefs_off(self):
        mdx_body = render("sample", "`4`自定义注记\nn. 示例".encode())
        xml_input = wrap_entry(mdx_body, entry_id="ecdict_2", title="sample")
        out = run_xslt(
            xml_input,
            {
                "display-inflections": "0",
                "display-exams": "0",
                "display-ranks": "0",
                "display-frequency": "0",
            },
        )
        self.assertIn('class="entry-footer"', out)
        self.assertIn("自定义注记", out)

    def test_footer_atomic_items_upgrade_legacy_dom_without_double_wrapping_new_dom(self):
        # 1) New export XML already contains atomic wrappers: XSLT must not double-wrap.
        for xml_input in (self.entry_with_ns, self.entry_no_ns):
            with self.subTest(mode="new", has_ns="xhtml" in xml_input):
                out = run_xslt(xml_input)
                self.assertEqual(out.count('class="inflect-item"'), 3)
                self.assertEqual(out.count('class="exam-item"'), 2)
                self.assertEqual(out.count('class="index-item"'), 4)
                self.assertNotIn('xmlns=""', out)

        # 2) Legacy compiled Body.data flat footer markup: XSLT must wrap atomically & keep lemma links intact.
        legacy_body = (
            '<div class="entry-root">'
            '<header class="entry-header"><h1 class="headword">released</h1></header>'
            '<div class="lemma-banner"><span class="lemma-arrow">→</span>'
            '<span class="lemma-label">原型</span>'
            '<a class="inflect-link" href="x-dictionary:d:release">release</a></div>'
            '<footer class="entry-footer">'
            '<div class="footer-row footer-row-inflections"><span class="footer-k">词形</span>'
            '<span class="footer-v">'
            '<span class="inflect-role">过去式/分词</span><a class="inflect-link" href="x-dictionary:d:released">released</a>'
            '<span class="dot-sep">·</span>'
            '<span class="inflect-role">三单/复数</span><a class="inflect-link" href="x-dictionary:d:releases">releases</a>'
            '</span></div>'
            '<div class="footer-row footer-row-exams"><span class="footer-k">大纲</span>'
            '<span class="footer-v">考研 · CET4 · GRE</span></div>'
            '<div class="footer-row footer-row-index"><span class="footer-k">索引</span>'
            '<span class="footer-v">'
            '<span class="index-ranks">Oxford 3000<span class="dot-sep">·</span>Collins 5★</span>'
            '<span class="dot-sep index-join">·</span>'
            '<span class="index-frequency">BNC #1232<span class="dot-sep">·</span>当代语料 #1120</span>'
            '</span></div></footer></div>'
        )
        for with_ns in (True, False):
            with self.subTest(mode="legacy", with_ns=with_ns):
                out = run_xslt(wrap_entry(legacy_body, with_ns=with_ns, title="released"))
                self.assertEqual(out.count('class="inflect-item"'), 2)
                self.assertIn(
                    '<span class="inflect-item"><span class="inflect-role">三单/复数</span>'
                    '<a class="inflect-link" href="x-dictionary:d:releases">releases</a></span>',
                    out,
                )
                # Lemma banner link must remain untouched (not wrapped or dropped).
                self.assertIn(
                    '<span class="lemma-label">原型</span>'
                    '<a class="inflect-link" href="x-dictionary:d:release">release</a>',
                    out,
                )
                self.assertEqual(out.count('class="exam-item"'), 3)
                self.assertIn(
                    '<span class="exam-item">考研</span><span class="dot-sep">·</span>'
                    '<span class="exam-item">CET4</span><span class="dot-sep">·</span>'
                    '<span class="exam-item">GRE</span>',
                    out,
                )
                self.assertEqual(out.count('class="index-item"'), 4)
                self.assertIn('<span class="index-item">当代语料 #1120</span>', out)
                self.assertNotIn('xmlns=""', out)

    def test_english_definitions_xslt_normalizes_legacy_wordnet_pos_safely(self):
        legacy_mixed = (
            '<div class="entry-root">'
            '<header class="entry-header"><h1 class="headword">licence</h1></header>'
            '<section class="en-block"><h3 class="en-heading">英文释义</h3><ul class="en-list">'
            '<li>n excessive freedom</li>'
            '<li>v authorize officially</li>'
            '<li>s. forsaken by owner</li>'
            '<li>s free from constraint</li>'
            '<li><span class="en-pos">a.</span>facing away</li>'
            '<li>a of or relating to licensing</li>'
            '<li>r. by surprise</li>'
            '<li>r with competence</li>'
            '</ul></section></div>'
        )
        for with_ns in (True, False):
            with self.subTest(case="mixed", with_ns=with_ns):
                out = run_xslt(
                    wrap_entry(legacy_mixed, with_ns=with_ns, title="licence"),
                    {"display-endef": "1"},
                )
                self.assertIn('<li><span class="en-pos">n.</span>excessive freedom</li>', out)
                self.assertIn('<li><span class="en-pos">v.</span>authorize officially</li>', out)
                self.assertIn('<li><span class="en-pos">adj.</span>forsaken by owner</li>', out)
                self.assertIn('<li><span class="en-pos">adj.</span>free from constraint</li>', out)
                self.assertIn('<li><span class="en-pos">adj.</span>facing away</li>', out)
                self.assertIn('<li><span class="en-pos">adj.</span>of or relating to licensing</li>', out)
                self.assertIn('<li><span class="en-pos">adv.</span>by surprise</li>', out)
                self.assertIn('<li><span class="en-pos">adv.</span>with competence</li>', out)
                self.assertNotIn('xmlns=""', out)

        legacy_article = (
            '<div class="entry-root">'
            '<header class="entry-header"><h1 class="headword">8o8</h1></header>'
            '<section class="en-block"><h3 class="en-heading">英文释义</h3><ul class="en-list">'
            '<li>a type of dance popular in clubs</li>'
            '</ul></section></div>'
        )
        out_art = run_xslt(
            wrap_entry(legacy_article, with_ns=True, title="8o8"),
            {"display-endef": "1"},
        )
        self.assertIn("<li>a type of dance popular in clubs</li>", out_art)
        self.assertNotIn('class="en-pos"', out_art)


class InstallerCliSmokeTests(unittest.TestCase):
    def _make_fake_bundle(self, directory: Path, version: str) -> Path:
        bundle = directory / "ECDICT 简明英汉字典.dictionary"
        contents = bundle / "Contents"
        contents.mkdir(parents=True, exist_ok=True)
        with (contents / "Info.plist").open("wb") as stream:
            plistlib.dump(
                {
                    "CFBundleIdentifier": "com.ecdict.dictionary.concise-english-chinese",
                    "CFBundleShortVersionString": version,
                },
                stream,
            )
        return bundle

    def test_install_script_help_works_in_chinese_and_english(self):
        zh = subprocess.run(
            ["/bin/bash", str(INSTALL_SH), "--lang", "zh", "--help"],
            text=True,
            capture_output=True,
            check=True,
        )
        for flag in ("--status", "--version", "--open", "--no-open", "--uninstall"):
            self.assertIn(flag, zh.stdout)

        en = subprocess.run(
            ["/bin/bash", str(INSTALL_SH), "--lang=en", "--help"],
            text=True,
            capture_output=True,
            check=True,
        )
        self.assertIn("Usage: install.sh", en.stdout)
        for flag in ("--status", "--version", "--open", "--no-open", "--uninstall"):
            self.assertIn(flag, en.stdout)

    def test_install_script_rejects_unknown_argument_and_invalid_version(self):
        proc = subprocess.run(
            ["/bin/bash", str(INSTALL_SH), "--lang", "en", "--bogus"],
            text=True,
            capture_output=True,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("Unknown argument", proc.stderr)

        missing_ver = subprocess.run(
            ["/bin/bash", str(INSTALL_SH), "--lang", "en", "--version"],
            text=True,
            capture_output=True,
        )
        self.assertNotEqual(missing_ver.returncode, 0)
        self.assertIn("--version requires", missing_ver.stderr)

        bad_ver = subprocess.run(
            ["/bin/bash", str(INSTALL_SH), "--lang", "en", "--version=v2.0.0;bad"],
            text=True,
            capture_output=True,
        )
        self.assertNotEqual(bad_ver.returncode, 0)
        self.assertIn("Invalid version tag", bad_ver.stderr)

    @unittest.skipUnless(sys.platform == "darwin", "macOS-only installer runtime test")
    def test_status_compares_local_and_remote_versions_and_degrades_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            install_dir = root / "Dictionaries"
            install_dir.mkdir()
            sys_missing = root / "NoSystemDict.dictionary"
            release_json = root / "release.json"

            base_env = {
                **os.environ,
                "ECDICT_INSTALL_DIR": str(install_dir),
                "ECDICT_SYSTEM_DICTIONARY": str(sys_missing),
                "ECDICT_RELEASE_API_URL": release_json.as_uri(),
            }

            # 1) Not installed + remote v2.0.0
            release_json.write_text(json.dumps({"tag_name": "v2.0.0"}), encoding="utf-8")
            res = subprocess.run(
                ["/bin/bash", str(INSTALL_SH), "--lang", "zh", "--status"],
                env=base_env,
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertIn("未安装", res.stdout)
            self.assertIn("远端最新版本：v2.0.0", res.stdout)

            # 2) Installed v1.2.1 vs remote v1.10.0 -> numeric semver update available
            self._make_fake_bundle(install_dir, "1.2.1")
            release_json.write_text(json.dumps({"tag_name": "v1.10.0"}), encoding="utf-8")
            res = subprocess.run(
                ["/bin/bash", str(INSTALL_SH), "--lang", "zh", "--status"],
                env=base_env,
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertIn("可更新至 v1.10.0", res.stdout)

            # 3) Up to date (v2.0.0 == v2.0.0) in English
            self._make_fake_bundle(install_dir, "2.0.0")
            release_json.write_text(json.dumps({"tag_name": "v2.0.0"}), encoding="utf-8")
            res = subprocess.run(
                ["/bin/bash", str(INSTALL_SH), "--lang", "en", "--status"],
                env=base_env,
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertIn("up to date (v2.0.0)", res.stdout)

            # 4) Local version newer than remote release (v2.0.0 > v1.3.0)
            release_json.write_text(json.dumps({"tag_name": "v1.3.0"}), encoding="utf-8")
            res = subprocess.run(
                ["/bin/bash", str(INSTALL_SH), "--lang", "zh", "--status"],
                env=base_env,
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertIn("高于远端最新正式版（v1.3.0）", res.stdout)

            # 5) Offline graceful degradation still exits 0 and shows local status
            offline_env = {**base_env, "ECDICT_RELEASE_API_URL": (root / "missing.json").as_uri()}
            res = subprocess.run(
                ["/bin/bash", str(INSTALL_SH), "--lang", "zh", "--status"],
                env=offline_env,
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertIn("已安装 v2.0.0", res.stdout)
            self.assertIn("暂无法获取", res.stdout)

    @unittest.skipUnless(sys.platform == "darwin", "macOS-only installer runtime test")
    def test_end_to_end_versioned_install_sha_verification_backup_and_uninstall(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage_dir = root / "stage"
            install_dir = root / "Dictionaries"
            sys_missing = root / "NoSystemDict.dictionary"
            stage_dir.mkdir()
            install_dir.mkdir()

            # Build a minimal valid .dictionary ZIP and matching SHA256SUMS.txt
            fake_bundle = self._make_fake_bundle(stage_dir, "2.0.0")
            zip_name = "ECDICT-macOS-Dictionary-v2.0.0.zip"
            zip_path = root / zip_name
            subprocess.run(
                ["/usr/bin/ditto", "-c", "-k", "--norsrc", "--keepParent", str(fake_bundle), str(zip_path)],
                check=True,
            )
            digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
            checksum_path = root / "SHA256SUMS.txt"
            checksum_path.write_text(f"{digest}  {zip_name}\n", encoding="utf-8")

            release_json = root / "release-v2.0.0.json"
            release_json.write_text(
                json.dumps(
                    {
                        "tag_name": "v2.0.0",
                        "assets": [
                            {"browser_download_url": zip_path.as_uri()},
                            {"browser_download_url": checksum_path.as_uri()},
                        ],
                    }
                ),
                encoding="utf-8",
            )

            env = {
                **os.environ,
                "ECDICT_INSTALL_DIR": str(install_dir),
                "ECDICT_SYSTEM_DICTIONARY": str(sys_missing),
                "ECDICT_RELEASE_API_URL": release_json.as_uri(),
                "ECDICT_SKIP_RESTART": "1",
                "ECDICT_SKIP_SPACE_CHECK": "1",
            }

            # 1) Install with --version 2.0.0 (normalizes to v2.0.0) & --no-open
            res = subprocess.run(
                ["/bin/bash", str(INSTALL_SH), "--lang", "zh", "--version", "2.0.0", "--no-open"],
                env=env,
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertIn("v2.0.0", res.stdout)
            self.assertIn("SHA-256 校验通过", res.stdout)
            self.assertIn("安装完成：v2.0.0", res.stdout)
            installed_plist = install_dir / "ECDICT 简明英汉字典.dictionary" / "Contents" / "Info.plist"
            self.assertTrue(installed_plist.is_file())

            # 2) Corrupted SHA256SUMS.txt is rejected
            checksum_path.write_text(f"{'0' * 64}  {zip_name}\n", encoding="utf-8")
            bad = subprocess.run(
                ["/bin/bash", str(INSTALL_SH), "--lang", "en", "--version=v2.0.0", "--no-open"],
                env=env,
                text=True,
                capture_output=True,
            )
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn("SHA-256 verification failed", bad.stderr)

            # 3) Uninstall cleanly removes installed bundle
            uninstall = subprocess.run(
                ["/bin/bash", str(INSTALL_SH), "--lang", "zh", "--uninstall"],
                env=env,
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertIn("已卸载用户级词典", uninstall.stdout)
            self.assertFalse((install_dir / "ECDICT 简明英汉字典.dictionary").exists())


if __name__ == "__main__":
    unittest.main()
