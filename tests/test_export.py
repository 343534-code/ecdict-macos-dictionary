import unittest
import xml.etree.ElementTree as ET

from scripts.export_ecdict_styled import (
    extract_leading_domain_tags,
    format_frequency_parts,
    format_rank_items,
    normalize_definition_punctuation,
    normalize_ipa_symbols,
    normalize_pronunciation,
    normalize_pronunciation_variants,
    parse_mdx_rank_marker,
    render,
    render_index_row,
    render_inflections,
    render_pronunciation_html,
)


class RankAndFrequencyTests(unittest.TestCase):
    def test_parse_mdx_rank_marker_handles_oxford_and_collins(self):
        self.assertEqual(parse_mdx_rank_marker("-K3"), (True, 3))
        self.assertEqual(parse_mdx_rank_marker("-5"), (False, 5))
        self.assertEqual(parse_mdx_rank_marker("-K"), (True, None))
        self.assertIsNone(parse_mdx_rank_marker("(中高 80/60)"))

    def test_format_rank_and_frequency_items(self):
        self.assertEqual(format_rank_items(True, 5), ["Oxford 3000", "Collins 5★"])
        self.assertEqual(format_rank_items(False, 3), ["Collins 3★"])
        self.assertEqual(format_rank_items(False, None), [])
        self.assertEqual(
            format_frequency_parts(1232, 1120),
            ["BNC #1232", "当代语料 #1120"],
        )
        self.assertEqual(format_frequency_parts(None, 6947), ["当代语料 #6947"])
        self.assertEqual(format_frequency_parts(8906, None), ["BNC #8906"])

    def test_render_index_row_only_emits_join_dot_when_both_sides_exist(self):
        both = render_index_row(oxford=True, collins=5, bnc=1232, frq=1120)
        self.assertIn('class="index-ranks"', both)
        self.assertIn('class="dot-sep index-join"', both)
        self.assertIn('class="index-frequency"', both)

        ranks_only = render_index_row(oxford=True, collins=3)
        self.assertIn('class="index-ranks"', ranks_only)
        self.assertNotIn("index-join", ranks_only)
        self.assertNotIn("index-frequency", ranks_only)

        freq_only = render_index_row(bnc=60, frq=80)
        self.assertIn('class="index-frequency"', freq_only)
        self.assertNotIn("index-join", freq_only)
        self.assertNotIn("index-ranks", freq_only)

        self.assertEqual(render_index_row(), "")

    def test_render_mdx_respects_upstream_frq_bnc_order_and_all_exams(self):
        # Upstream dictutils.py writes (tags frq/bnc): two has frq=80, bnc=60.
        rendered = render("two", "`3`[tu:] `4`-K5`2`\nnum. 二, 二个\n`4`(中高 80/60)".encode())
        self.assertIn("Oxford 3000", rendered)
        self.assertIn("Collins 5★", rendered)
        self.assertIn("BNC #60", rendered)
        self.assertIn("当代语料 #80", rendered)
        self.assertLess(rendered.index("BNC #60"), rendered.index("当代语料 #80"))
        self.assertIn(
            '<span class="exam-item">中考</span><span class="dot-sep">·</span>'
            '<span class="exam-item">高考</span>',
            rendered,
        )
        self.assertNotIn("-K5", rendered)

    def test_render_mdx_partial_frequency_with_dash_placeholders(self):
        frq_only = render("Taliban", "n. 塔利班\n`4`(6947/-)".encode())
        self.assertIn("当代语料 #6947", frq_only)
        self.assertNotIn("BNC", frq_only)

        bnc_only = render("sample", "n. 示例\n`4`(中高 -/8906)".encode())
        self.assertIn(
            '<span class="exam-item">中考</span><span class="dot-sep">·</span>'
            '<span class="exam-item">高考</span>',
            bnc_only,
        )
        self.assertIn("BNC #8906", bnc_only)
        self.assertNotIn("当代语料", bnc_only)


class PhoneticTests(unittest.TestCase):
    def test_legacy_phonetic_symbols_and_secondary_stress_are_normalized(self):
        self.assertEqual(normalize_ipa_symbols("ri'li:s"), "rɪˈliːs")
        self.assertEqual(
            normalize_ipa_symbols(",ælfə'betikəl; ,ælfə'betik"),
            "ˌælfəˈbetɪkəl; ˌælfəˈbetɪk",
        )
        # Comma followed by space is NOT converted to secondary stress.
        self.assertEqual(normalize_ipa_symbols("tə, tʊ"), "tə, tʊ")

    def test_pure_oxford_vertical_bar_phonetics_without_fabricated_labels(self):
        self.assertEqual(normalize_pronunciation("[gә'rɑ:ʒ]"), "| gəˈrɑːʒ |")
        self.assertEqual(
            normalize_pronunciation("[gә'rɑ:ʒ. 'gærɑ:ʒ]"),
            "| gəˈrɑːʒ; ˈgærɑːʒ |",
        )
        self.assertEqual(
            normalize_pronunciation_variants("li:d. led"),
            ["liːd", "led"],
        )
        # Syllable dot without trailing space is preserved inside one variant.
        self.assertEqual(
            normalize_pronunciation_variants("'sel.fi"),
            ["ˈsel.fɪ"],
        )

        rendered = render_pronunciation_html(",ælfə'betikəl; ,ælfə'betik")
        self.assertIn('<span class="ipa-unit">', rendered)
        self.assertIn('<span class="ipa-pipe ipa-pipe-open">|</span>', rendered)
        self.assertIn('<span class="ipa">ˌælfəˈbetɪkəl</span>', rendered)
        self.assertIn('<span class="ipa-sep">;</span>', rendered)
        self.assertIn('<span class="ipa">ˌælfəˈbetɪk</span>', rendered)
        self.assertIn('<span class="ipa-pipe ipa-pipe-close">|</span>', rendered)
        self.assertNotIn("英", rendered)
        self.assertNotIn("美", rendered)
        self.assertNotIn("/ˌælfə", rendered)


class SemanticNestedLayoutTests(unittest.TestCase):
    def test_nested_pos_grouping_removes_pos_continuation_and_css_order(self):
        rendered = render(
            "release",
            "n. 释放, 发泄\nvt. 释放, 解除\nn. 发布\n[计] 版本, 发布\n`4`(研 1120/1232)".encode(),
        )
        root = ET.fromstring(f"<root>{rendered}</root>")
        complete = "".join(root.itertext())
        self.assertIn("A.n.名词", complete)
        self.assertIn("B.vt.及物动词", complete)
        self.assertIn("①释放；发泄", complete)
        self.assertIn("②发布", complete)
        self.assertIn("(计算机)版本；发布", complete)
        self.assertIn("BNC #1232", complete)
        self.assertIn("当代语料 #1120", complete)

        # Clean nested semantic DOM: no .pos-continuation, no inline order: hack.
        self.assertNotIn("pos-continuation", rendered)
        self.assertNotIn("style=\"order:", rendered)
        self.assertNotIn("d:priority=", rendered)
        # All n. senses are grouped together BEFORE vt.
        self.assertLess(rendered.index("②</span>"), rendered.index("vt.<span"))
        self.assertIn('<section class="pos-section">', rendered)
        self.assertIn('<section class="loose-section">', rendered)
        self.assertIn('<span class="sep">；</span>', rendered)

    def test_single_pos_omits_pos_letter_and_single_sense_omits_number(self):
        rendered = render("absolutization", "n. 绝对化".encode())
        self.assertIn('<h2 class="pos-heading">n.<span class="pos-cn">名词</span></h2>', rendered)
        self.assertNotIn('class="pos-letter"', rendered)
        self.assertIn('<li class="sense-item single">', rendered)
        self.assertNotIn('class="sense-num"', rendered)
        self.assertNotIn("<footer", rendered)

    def test_extended_and_high_frequency_pos_markers_are_recognized(self):
        cases = (
            ("un.", "un. 卡片材料", "不可数名词"),
            ("na.", "na. (脚踏车等的)车链", "名词 / 形容词"),
            ("interj.", "interj. 喂, 你好", "感叹词"),
            ("suff.", "suff. 表示性质", "后缀"),
            ("suf.", "suf. 表示性质", "后缀"),
            ("ph.", "ph. 固定短语", "短语"),
            ("pref.", "pref. 表示前缀", "前缀"),
            ("pl.", "pl. 复数形式", "复数"),
            ("vbl.", "vbl. 动词派生形式", None),
            ("comb.", "comb. 构词成分", None),
        )
        for pos, sample, expected_cn in cases:
            with self.subTest(pos=pos):
                rendered = render("test", sample.encode())
                self.assertIn(f'<h2 class="pos-heading">{pos}', rendered)
                if expected_cn:
                    self.assertIn(f'<span class="pos-cn">{expected_cn}</span>', rendered)
                else:
                    self.assertNotIn('class="pos-cn"', rendered)

    def test_non_pos_abbreviations_are_not_misclassified_as_pos(self):
        for text in ("a.m. 上午", "st. 圣徒", "pr. 谚语"):
            with self.subTest(text=text):
                rendered = render("test", text.encode())
                self.assertNotIn('class="pos-section"', rendered)
                self.assertIn('class="loose-section"', rendered)

    def test_chinese_enumeration_uses_semicolon_without_corrupting_english(self):
        self.assertEqual(
            normalize_definition_punctuation("车库, 汽车修理厂, 机库"),
            "车库；汽车修理厂；机库",
        )
        self.assertEqual(
            normalize_definition_punctuation("精华(药品的有效成分), 精神"),
            "精华(药品的有效成分)；精神",
        )
        self.assertEqual(
            normalize_definition_punctuation("HTTP, 网络协议"),
            "HTTP, 网络协议",
        )

    def test_subject_labels_expand_to_domain_tags_safely(self):
        cases = (
            ("[计] 版本, 发布", "(计算机)", "版本"),
            ("[医] 戊酸, 缬草酸", "(医学)", "戊酸"),
            ("[化] 丁苯", "(化学)", "丁苯"),
            ("[法] 社会责任", "(法律)", "社会责任"),
            ("[经] 实际收入", "(经济)", "实际收入"),
            ("[物] 量子", "(物理)", "量子"),
            ("[电] 电视系统", "(电工)", "电视系统"),
            ("[机] 齿轮", "(机械)", "齿轮"),
            ("[建] 拱门", "(建筑)", "拱门"),
            ("[生] 细胞", "(生物)", "细胞"),
            ("[数] 函数", "(数学)", "函数"),
            ("[财] 资产", "(财经)", "资产"),
            ("[植] 红杉", "(植物)", "红杉"),
            ("[动] 哺乳动物", "(动物)", "哺乳动物"),
            ("[昆] 甲虫", "(昆虫)", "甲虫"),
        )
        for source, expected_tag, expected_body in cases:
            with self.subTest(source=source):
                rendered = render("term", source.encode())
                self.assertIn(f'<span class="domain-tag">{expected_tag}</span>', rendered)
                self.assertIn(expected_body, rendered)

    def test_inline_cjk_alternations_are_never_corrupted_by_subject_expansion(self):
        samples = (
            "五十个人[物]",
            "交流[电]放大器",
            "风速表[计]",
            "并列泛函[数]",
            "研究者[生]",
        )
        for sample in samples:
            with self.subTest(sample=sample):
                self.assertEqual(normalize_definition_punctuation(sample), sample)

    def test_extract_leading_domain_tags_handles_multi_tags_and_ignores_morpheme_brackets(self):
        self.assertEqual(
            extract_leading_domain_tags("[数学][通信] 混叠"),
            (["数学", "通信"], "混叠"),
        )
        self.assertEqual(
            extract_leading_domain_tags("[医学] [垂体]前叶样激素"),
            (["医学"], "[垂体]前叶样激素"),
        )

    def test_secondary_web_senses_are_distinguished_from_web_only_entries(self):
        mixed = render("cardstock", "un. 卡片材料\n[网络] 卡片纸；标准卡片".encode())
        self.assertIn('class="loose-item sense-web-secondary"', mixed)
        self.assertNotIn("sense-web-only", mixed)

        web_only = render("GitHub", "[网络] 源码托管；开源项目".encode())
        self.assertIn('class="loose-item sense-web-only"', web_only)
        self.assertNotIn("sense-web-secondary", web_only)

    def test_missing_optional_fields_do_not_leave_empty_sections(self):
        rendered = render("garage door opener", "n. 车库门开启装置".encode())
        self.assertIn('<h1 class="headword">garage door opener</h1>', rendered)
        self.assertNotIn('class="pronunciation"', rendered)
        self.assertNotIn('class="lemma-banner"', rendered)
        self.assertNotIn('class="entry-footer"', rendered)

    def test_xml_control_characters_are_stripped(self):
        rendered = render("ctrl\x00word", b"n. \x07hello\x0bworld")
        ET.fromstring(f"<root>{rendered}</root>")
        self.assertIn('<h1 class="headword">ctrlword</h1>', rendered)
        self.assertIn("helloworld", rendered)


class InflectionTests(unittest.TestCase):
    def test_regular_and_irregular_verbs_render_quiet_footer_row(self):
        regular = render_inflections("时态: abandoned, abandoning, abandons")
        self.assertIsNotNone(regular)
        self.assertIn("过去式/分词", regular)
        self.assertIn("现在分词", regular)
        self.assertIn("三单", regular)
        for form in ("abandoned", "abandoning", "abandons"):
            self.assertIn(
                f'<a class="inflect-link" href="x-dictionary:d:{form}">{form}</a>',
                regular,
            )

        irregular = render_inflections("时态: took, taken, taking, takes")
        self.assertIsNotNone(irregular)
        for label in ("过去式", "过去分词", "现在分词", "三单"):
            self.assertIn(label, irregular)

    def test_degree_and_lemma_lines_render_links_and_lemma_banner(self):
        degree = render_inflections("级别: bigger, biggest")
        self.assertIsNotNone(degree)
        self.assertIn("比较级", degree)
        self.assertIn("最高级", degree)
        self.assertIn('href="x-dictionary:d:bigger"', degree)

        lemma = render_inflections("原型: took 是 take 的过去式")
        self.assertIsNotNone(lemma)
        self.assertIn('class="lemma-banner"', lemma)
        self.assertIn('href="x-dictionary:d:take"', lemma)
        self.assertIn("过去式", lemma)

    def test_single_entry_separates_lemma_banner_from_footer_inflections(self):
        rendered = render(
            "better",
            "`4`时态: bettered, bettering, betters\n级别: better, best\n原型: better 是 good 的比较级".encode(),
        )
        self.assertEqual(rendered.count('class="lemma-banner"'), 1)
        self.assertEqual(rendered.count('class="footer-row footer-row-inflections"'), 1)
        self.assertIn('href="x-dictionary:d:good"', rendered)
        self.assertIn("比较级", rendered)
        self.assertIn("过去式/分词", rendered)

    def test_non_inflection_metadata_is_ignored(self):
        self.assertIsNone(render_inflections("备注: something"))


if __name__ == "__main__":
    unittest.main()
