from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

from scripts.ecdict_data import DictRecord
from scripts.export_ecdict_styled import render, render_record


ROOT = Path(__file__).resolve().parents[1]
PREFS_HTML = ROOT / "dictionary-source" / "MyDictionary_prefs.html"
XSL_FILE = ROOT / "dictionary-source" / "MyDictionary.xsl"
INFO_PLIST = ROOT / "dictionary-source" / "MyInfo.plist"
INSTALL_SH = ROOT / "scripts" / "install.sh"

XSLT_NS = {"xsl": "http://www.w3.org/1999/XSL/Transform"}
XHTML_NS = {"x": "http://www.w3.org/1999/xhtml"}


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

        self.assertEqual(html_version, "2")
        self.assertEqual(
            html_keys,
            {
                "pronunciation",
                "display-ranks",
                "display-en-def",
                "display-inflections",
                "display-exams",
                "display-frequency",
            },
        )

        with INFO_PLIST.open("rb") as stream:
            plist_data = plistlib.load(stream)
        default_prefs = plist_data["DCSDictionaryDefaultPrefs"]
        self.assertEqual(default_prefs["version"], html_version)
        self.assertEqual(set(default_prefs.keys()) - {"version"}, html_keys)
        self.assertEqual(default_prefs["display-en-def"], "0")
        self.assertEqual(default_prefs["pronunciation"], "0")

        xsl_tree = ET.parse(XSL_FILE)
        xsl_params = {
            param.get("name")
            for param in xsl_tree.findall("xsl:param", XSLT_NS)
            if param.get("name")
        }
        self.assertEqual(xsl_params, html_keys)


@unittest.skipUnless(shutil.which("xsltproc"), "xsltproc is required for XSLT transformation tests")
class PreferenceXsltTransformTests(unittest.TestCase):
    def setUp(self):
        record = DictRecord(
            word="release",
            phonetic="ri'li:s",
            translation="n. 释放, 发泄\nvt. 发布",
            definition="n. the act of freeing",
            collins=5,
            oxford=True,
            exam_tags=("考研", "CET4"),
            bnc=1232,
            frq=1120,
            exchange="p:released/d:released/i:releasing/3:releases",
        )
        self.body = render_record(record)
        self.entry_with_ns = (
            '<d:entry xmlns="http://www.w3.org/1999/xhtml" '
            'xmlns:d="http://www.apple.com/DTDs/DictionaryService-1.0.rng" '
            f'id="ecdict_1" d:title="release">{self.body}</d:entry>'
        )
        self.entry_no_ns = (
            '<d:entry xmlns:d="http://www.apple.com/DTDs/DictionaryService-1.0.rng" '
            f'id="ecdict_1" d:title="release">{self.body}</d:entry>'
        )

    def test_defaults_keep_core_details_and_hide_english_definitions(self):
        for xml_input in (self.entry_with_ns, self.entry_no_ns):
            with self.subTest(has_ns="xhtml" in xml_input):
                out = run_xslt(xml_input)
                self.assertIn("rɪˈliːs", out)
                self.assertIn("Oxford 3000", out)
                self.assertIn('class="inflections"', out)
                self.assertIn('class="exam-outline"', out)
                self.assertIn('class="study-meta"', out)
                self.assertIn('class="entry-details"', out)
                self.assertNotIn('class="en-definitions"', out)

    def test_enabling_english_definitions_shows_wordnet_block(self):
        out = run_xslt(self.entry_with_ns, {"display-en-def": "1"})
        self.assertIn('class="en-definitions"', out)
        self.assertIn("the act of freeing", out)

    def test_each_preference_toggle_hides_only_its_own_section(self):
        out_no_pr = run_xslt(self.entry_with_ns, {"pronunciation": "1"})
        self.assertNotIn('class="pronunciation"', out_no_pr)
        self.assertIn("Oxford 3000", out_no_pr)

        out_no_ranks = run_xslt(self.entry_with_ns, {"display-ranks": "0"})
        self.assertNotIn("Oxford 3000", out_no_ranks)
        self.assertIn('class="pronunciation"', out_no_ranks)

        out_no_infl = run_xslt(self.entry_with_ns, {"display-inflections": "0"})
        self.assertNotIn('class="inflections"', out_no_infl)
        self.assertIn('class="exam-outline"', out_no_infl)

        out_no_exams = run_xslt(self.entry_with_ns, {"display-exams": "0"})
        self.assertNotIn('class="exam-outline"', out_no_exams)
        self.assertIn('class="study-meta"', out_no_exams)

        out_no_freq = run_xslt(self.entry_with_ns, {"display-frequency": "0"})
        self.assertNotIn('class="study-meta"', out_no_freq)
        self.assertIn('class="exam-outline"', out_no_freq)

    def test_disabling_all_detail_prefs_omits_entry_details_wrapper(self):
        params = {
            "display-en-def": "0",
            "display-inflections": "0",
            "display-exams": "0",
            "display-frequency": "0",
        }
        for xml_input in (self.entry_with_ns, self.entry_no_ns):
            with self.subTest(has_ns="xhtml" in xml_input):
                out = run_xslt(xml_input, params)
                self.assertNotIn('class="entry-details"', out)
                self.assertIn("释放；发泄", out)

    def test_ungated_meta_keeps_entry_details_even_when_all_detail_prefs_off(self):
        mdx_body = render("sample", "`4`自定义注记\nn. 示例".encode())
        xml_input = (
            '<d:entry xmlns="http://www.w3.org/1999/xhtml" '
            'xmlns:d="http://www.apple.com/DTDs/DictionaryService-1.0.rng" '
            f'id="ecdict_2" d:title="sample">{mdx_body}</d:entry>'
        )
        out = run_xslt(
            xml_input,
            {
                "display-en-def": "0",
                "display-inflections": "0",
                "display-exams": "0",
                "display-frequency": "0",
            },
        )
        self.assertIn('class="entry-details"', out)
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
