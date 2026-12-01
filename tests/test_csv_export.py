import tempfile
import unittest
from pathlib import Path
import xml.etree.ElementTree as ET

from scripts.ecdict_data import (
    DictRecord,
    LoadStats,
    iter_csv_records,
    parse_csv_exam_tags,
    parse_exchange,
    unescape_csv_text,
)
from scripts.export_ecdict_styled import main as export_main
from scripts.export_ecdict_styled import render_record


class CsvDataTests(unittest.TestCase):
    def test_unescape_csv_text_handles_literal_and_real_newlines(self):
        self.assertEqual(
            unescape_csv_text(r"n. 释放\nvt. 发布\r\n[计] 版本"),
            "n. 释放\nvt. 发布\n[计] 版本",
        )
        self.assertEqual(unescape_csv_text("line1\r\nline2"), "line1\nline2")

    def test_parse_csv_exam_tags_orders_and_deduplicates(self):
        self.assertEqual(
            parse_csv_exam_tags("gre ielts cet4 zk gk cet4 unknown"),
            ("中考", "高考", "CET4", "IELTS", "GRE"),
        )

    def test_parse_exchange_supports_all_codes_and_lemma(self):
        irregular = parse_exchange("p:took/d:taken/i:taking/3:takes", "take")
        self.assertEqual(
            irregular.forms,
            (
                ("过去式", "took"),
                ("过去分词", "taken"),
                ("现在分词", "taking"),
                ("第三人称单数", "takes"),
            ),
        )
        self.assertIsNone(irregular.lemma)

        regular = parse_exchange(
            "d:released/i:releasing/p:released/s:releases/3:releases",
            "release",
        )
        self.assertEqual(
            regular.forms,
            (
                ("过去式 / 过去分词", "released"),
                ("现在分词", "releasing"),
                ("第三人称单数 / 复数", "releases"),
            ),
        )

        inflected = parse_exchange("0:take/1:p", "took")
        self.assertEqual(inflected.lemma, "take")
        self.assertEqual(inflected.lemma_relation, "过去式")

        # Self-referencing lemma is suppressed.
        self_ref = parse_exchange("0:take/1:p/r:taker/t:takest", "Take")
        self.assertIsNone(self_ref.lemma)
        self.assertEqual(self_ref.forms, (("比较级", "taker"), ("最高级", "takest")))

    def test_iter_csv_records_applies_changes_and_appends_news_without_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = root / "base.csv"
            changes = root / "changes.csv"
            news = root / "news.csv"

            base.write_text(
                "word,phonetic,definition,translation,pos,collins,oxford,tag,bnc,frq,exchange,detail,audio\n"
                "two,tu:,n. the number 2,\"num. 二, 二个\",,5,,zk gk,60,80,,,\n"
                "'ammiyya,,,,\"\",,,,,0,0,,,\n"
                "Taliban,,n. militia,塔利班,,,,,0,6947,,,\n",
                encoding="utf-8",
            )
            changes.write_text(
                "id,word,translation\n"
                "91,'ammiyya,阿拉伯语口语；非标准阿拉伯语\n",
                encoding="utf-8",
            )
            news.write_text(
                "id,word,translation\n"
                "3402565,aapke,印地语“你的”\n"
                "3402566,two,不应覆盖已存在的基础词条\n",
                encoding="utf-8",
            )

            stats = LoadStats()
            records = list(
                iter_csv_records(
                    base,
                    patch_changes=changes,
                    patch_news=news,
                    stats=stats,
                )
            )
            by_word = {record.word: record for record in records}

            self.assertEqual(stats.base_rows, 3)
            self.assertEqual(stats.patched_rows, 1)
            self.assertEqual(stats.added_rows, 1)
            self.assertEqual(list(by_word.keys()), ["two", "'ammiyya", "Taliban", "aapke"])
            self.assertEqual(by_word["'ammiyya"].translation, "阿拉伯语口语；非标准阿拉伯语")
            self.assertEqual(by_word["two"].translation, "num. 二, 二个")
            self.assertEqual(by_word["two"].bnc, 60)
            self.assertEqual(by_word["two"].frq, 80)
            self.assertIsNone(by_word["Taliban"].bnc)
            self.assertEqual(by_word["Taliban"].frq, 6947)
            self.assertEqual(by_word["aapke"].translation, "印地语“你的”")


class CsvRenderAndExportTests(unittest.TestCase):
    def test_render_record_outputs_v2_oxford_structure(self):
        record = DictRecord(
            word="release",
            phonetic="ri'li:s",
            translation="n. 释放, 发泄\nvt. 释放, 发布\nn. 发布\n[计] 版本, 发布",
            definition="n. the act of freeing\nv. let go",
            collins=5,
            oxford=True,
            exam_tags=("考研", "CET4"),
            bnc=1232,
            frq=1120,
            exchange="d:released/p:released/i:releasing/3:releases/s:releases",
        )
        rendered = render_record(record)
        self.assertTrue(rendered.startswith('<div class="entry-root">'))
        self.assertIn('<h1 class="headword">release</h1>', rendered)
        self.assertIn('<span class="ipa">rɪˈliːs</span>', rendered)
        self.assertIn('<span class="ipa-pipe ipa-pipe-open">|</span>', rendered)
        self.assertIn('<span class="pos-letter">A.</span>n.<span class="pos-cn">名词</span>', rendered)
        self.assertIn('<span class="pos-letter">B.</span>vt.<span class="pos-cn">及物动词</span>', rendered)
        self.assertIn('<span class="sense-num">①</span>', rendered)
        self.assertIn('<span class="sense-num">②</span>', rendered)
        self.assertIn('<span class="domain-tag">(计算机)</span>', rendered)
        self.assertIn('<section class="en-block">', rendered)
        self.assertIn('<span class="en-pos">n.</span>the act of freeing', rendered)
        self.assertIn('<footer class="entry-footer">', rendered)
        self.assertIn(
            '<span class="inflect-item"><span class="inflect-role">过去式/分词</span>'
            '<a class="inflect-link" href="x-dictionary:d:released">released</a></span>',
            rendered,
        )
        self.assertIn(
            '<span class="inflect-item"><span class="inflect-role">三单/复数</span>'
            '<a class="inflect-link" href="x-dictionary:d:releases">releases</a></span>',
            rendered,
        )
        self.assertIn(
            '<span class="exam-item">考研</span><span class="dot-sep">·</span>'
            '<span class="exam-item">CET4</span>',
            rendered,
        )
        self.assertIn('<span class="index-item">Oxford 3000</span>', rendered)
        self.assertIn('<span class="index-item">Collins 5★</span>', rendered)
        self.assertIn('<span class="index-item">BNC #1232</span>', rendered)
        self.assertIn('<span class="index-item">当代语料 #1120</span>', rendered)
        self.assertLess(rendered.index("BNC #1232"), rendered.index("当代语料 #1120"))
        self.assertNotIn("pos-continuation", rendered)

    def test_render_record_falls_back_to_english_when_chinese_missing(self):
        record = DictRecord(word="foo", definition="n. a placeholder term")
        rendered = render_record(record)
        self.assertIn('<h2 class="pos-heading">n.<span class="pos-cn">名词</span></h2>', rendered)
        self.assertIn("a placeholder term", rendered)
        self.assertNotIn('class="en-block"', rendered)

        wordnet_fallback = render_record(
            DictRecord(word="abbreviated", definition="s cut short in duration")
        )
        self.assertIn('<h2 class="pos-heading">adj.<span class="pos-cn">形容词</span></h2>', wordnet_fallback)
        self.assertIn("cut short in duration", wordnet_fallback)

    def test_render_english_definitions_normalizes_wordnet_pos_and_protects_article_a(self):
        licence = render_record(
            DictRecord(
                word="licence",
                translation="n. 执照",
                definition=(
                    "n excessive freedom; lack of due restraint\n"
                    "v authorize officially\n"
                    "s. forsaken by owner\n"
                    "s free from constraint\n"
                    "a. facing away from the axis\n"
                    "a of or relating to licensing\n"
                    "r. by surprise\n"
                    "r with competence"
                ),
            )
        )
        self.assertIn('<li><span class="en-pos">n.</span>excessive freedom; lack of due restraint</li>', licence)
        self.assertIn('<li><span class="en-pos">v.</span>authorize officially</li>', licence)
        self.assertIn('<li><span class="en-pos">adj.</span>forsaken by owner</li>', licence)
        self.assertIn('<li><span class="en-pos">adj.</span>free from constraint</li>', licence)
        self.assertIn('<li><span class="en-pos">adj.</span>facing away from the axis</li>', licence)
        self.assertIn('<li><span class="en-pos">adj.</span>of or relating to licensing</li>', licence)
        self.assertIn('<li><span class="en-pos">adv.</span>by surprise</li>', licence)
        self.assertIn('<li><span class="en-pos">adv.</span>with competence</li>', licence)

        # Standalone indefinite article "a " must NOT be misclassified as adj.
        standalone = render_record(
            DictRecord(
                word="8o8",
                translation="n. 一种俱乐部舞蹈",
                definition="a type of dance popular in clubs",
            )
        )
        self.assertIn("<li>a type of dance popular in clubs</li>", standalone)
        self.assertNotIn('<span class="en-pos">adj.</span>', standalone)

    def test_render_record_renders_lemma_banner_without_empty_footer(self):
        record = DictRecord(
            word="took",
            phonetic="tuk",
            translation="take的过去式",
            exchange="0:take/1:p",
        )
        rendered = render_record(record)
        self.assertIn('class="lemma-banner"', rendered)
        self.assertIn('href="x-dictionary:d:take"', rendered)
        self.assertIn("过去式", rendered)
        self.assertNotIn("<footer", rendered)

    def test_render_record_handles_un_na_and_web_classification(self):
        cardstock = render_record(
            DictRecord(
                word="cardstock",
                phonetic="kɑ:d stɔk",
                translation="un. 卡片材料\n[网络] 卡片纸；标准卡片",
            )
        )
        self.assertIn('<h2 class="pos-heading">un.<span class="pos-cn">不可数名词</span></h2>', cardstock)
        self.assertIn('class="loose-item sense-web-secondary"', cardstock)

        blockchain = render_record(
            DictRecord(
                word="blockchain",
                phonetic="blɒkt'ʃeɪn",
                translation="na. (脚踏车等的)车链\n[网络] 块环链",
            )
        )
        self.assertIn('<h2 class="pos-heading">na.<span class="pos-cn">名词 / 形容词</span></h2>', blockchain)
        self.assertIn('class="loose-item sense-web-secondary"', blockchain)

        github = render_record(
            DictRecord(
                word="GitHub",
                translation="[网络] 源码托管；开源项目",
            )
        )
        self.assertIn('class="loose-item sense-web-only"', github)
        self.assertNotIn('class="pos-section"', github)

    def test_end_to_end_csv_export_writes_valid_xml_with_front_matter(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            csv_file = root / "sample.csv"
            changes_file = root / "changes.csv"
            news_file = root / "news.csv"
            xml_file = root / "out.xml"

            csv_file.write_text(
                "word,phonetic,definition,translation,pos,collins,oxford,tag,bnc,frq,exchange,detail,audio\n"
                "release,ri'li:s,n. freeing\\nv. publish,\"n. 释放, 发泄\\n[计] 版本\",,5,1,cet4 ky,1232,1120,p:released/d:released,,\n"
                "missing_zh,,,\"\",,,,,0,0,,,\n",
                encoding="utf-8",
            )
            changes_file.write_text(
                "id,word,translation\n1,missing_zh,[医] 补全释义\n",
                encoding="utf-8",
            )
            news_file.write_text(
                "id,word,translation\n2,brandnew,[化] 新词条\n",
                encoding="utf-8",
            )

            count = export_main(
                csv_file,
                xml_file,
                source_format="auto",
                patch_changes=changes_file,
                patch_news=news_file,
            )
            self.assertEqual(count, 3)

            tree = ET.parse(xml_file)
            ns = {"d": "http://www.apple.com/DTDs/DictionaryService-1.0.rng"}
            entries = tree.getroot().findall("d:entry", ns)
            self.assertEqual(len(entries), 4)  # 3 dictionary entries + front_back_matter

            front = entries[-1]
            self.assertEqual(front.get("id"), "front_back_matter")
            self.assertEqual(front.findall("d:index", ns), [])
            xml_text = xml_file.read_text(encoding="utf-8")
            self.assertIn('<span class="domain-tag">(医学)</span>', xml_text)
            self.assertIn('<span class="domain-tag">(化学)</span>', xml_text)
            self.assertIn('class="entry-root front-matter"', xml_text)

    def test_patch_flags_rejected_for_mdx_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(ValueError):
                export_main(
                    root / "demo.mdx",
                    root / "out.xml",
                    patch_changes=root / "changes.csv",
                )


if __name__ == "__main__":
    unittest.main()
