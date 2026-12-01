from pathlib import Path
import plistlib
import re
import shutil
import subprocess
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
        html_version: str | None = None
        for inp in prefs_tree.findall(".//x:input", XHTML_NS):
            input_type = inp.get("type")
            name = inp.get("name")
            value = inp.get("value")
            if input_type == "hidden" and name == "version":
                html_version = value
            elif input_type == "radio" and name:
                html_keys.add(name)
            elif input_type == "checkbox" and name and value:
                html_keys.add(f"{name}-{value}")

        expected_keys = {
            "typography",
            "density",
            "pronunciation",
            "display-web",
            "display-ranks",
            "display-en-def",
            "display-inflections",
            "display-exams",
            "display-frequency",
        }
        self.assertEqual(html_version, "3")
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
        self.assertEqual(default_prefs["display-en-def"], "0")

        xsl_tree = ET.parse(XSL_FILE)
        xsl_params = {
            param.get("name")
            for param in xsl_tree.findall("xsl:param", XSLT_NS)
            if param.get("name")
        }
        self.assertEqual(xsl_params, html_keys)

    def test_production_css_enforces_v2_oxford_and_edge_case_constraints(self):
        css = CSS_FILE.read_text(encoding="utf-8")
        # System dark mode media query, zero data-theme dependence, zero hardcoded bg.
        self.assertIn("@media (prefers-color-scheme: dark)", css)
        self.assertNotIn("data-theme", css)
        self.assertNotIn("background:", css)
        self.assertNotIn("background-color:", css)
        # No legacy .pos-continuation or Flex order hack.
        self.assertNotIn(".pos-continuation", css)
        self.assertNotRegex(css, r"(?<![A-Za-z-])order\s*:")
        # Mandatory edge-case fixes.
        self.assertIn("minmax(32px, max-content) minmax(0, 1fr)", css)
        self.assertIn(".pos-section + .loose-section", css)
        self.assertRegex(css, r"\.loose-item\s*\{\s*display:\s*block;\s*\}")
        self.assertRegex(css, r"\.domain-tag\s*\{[^}]*margin-right:\s*6px;")
        # Production .en-block must stay visible when XSLT emits it.
        self.assertRegex(css, r"\.en-block\s*\{[^}]*display:\s*block;")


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
                    'class="entry-root entry-style-editorial-sans entry-density-standard"',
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
            'class="entry-root entry-style-editorial-serif entry-density-compact"',
            out,
        )

    def test_enabling_english_definitions_shows_wordnet_block(self):
        out = run_xslt(self.entry_with_ns, {"display-en-def": "1"})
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


class InstallerCliSmokeTests(unittest.TestCase):
    def test_install_script_help_works_in_chinese_and_english(self):
        zh = subprocess.run(
            ["bash", str(INSTALL_SH), "--lang", "zh", "--help"],
            text=True,
            capture_output=True,
            check=True,
        )
        self.assertIn("--status", zh.stdout)
        self.assertIn("--uninstall", zh.stdout)

        en = subprocess.run(
            ["bash", str(INSTALL_SH), "--lang=en", "--help"],
            text=True,
            capture_output=True,
            check=True,
        )
        self.assertIn("Usage: install.sh", en.stdout)
        self.assertIn("--uninstall", en.stdout)

    def test_install_script_rejects_unknown_argument(self):
        proc = subprocess.run(
            ["bash", str(INSTALL_SH), "--lang", "en", "--bogus"],
            text=True,
            capture_output=True,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("Unknown argument", proc.stderr)


if __name__ == "__main__":
    unittest.main()
