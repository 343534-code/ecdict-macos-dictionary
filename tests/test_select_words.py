import csv
import tempfile
import unittest
from pathlib import Path

from semantic_cleanup.select_words import (
    analyze_csv_row,
    eligible_lemma,
    export_csv_subset,
    select_from_csv,
    select_pro_tiers,
    write_word_list,
)


def _row(word, *, trans="n. 测试", definition="a test", phonetic="test", pos="n:100",
         collins="", oxford="", tag="", bnc="0", frq="0", exchange=""):
    return {
        "word": word, "phonetic": phonetic, "definition": definition, "translation": trans,
        "pos": pos, "collins": collins, "oxford": oxford, "tag": tag,
        "bnc": bnc, "frq": frq, "exchange": exchange, "detail": "", "audio": "",
    }


class SelectWordsTests(unittest.TestCase):
    def test_lemma_guard_filters_proper_acronyms_and_pure_inflections(self):
        self.assertFalse(eligible_lemma(analyze_csv_row(_row("London", bnc="100"), 1)))
        self.assertFalse(eligible_lemma(analyze_csv_row(_row("C", bnc="50", trans="[计] C语言"), 2)))
        self.assertFalse(eligible_lemma(analyze_csv_row(_row("USA", bnc="80"), 3)))
        self.assertFalse(eligible_lemma(analyze_csv_row(_row("walked", bnc="400", exchange="0:walk/1:pd"), 4)))
        self.assertFalse(eligible_lemma(analyze_csv_row(_row("empty", trans="", bnc="100"), 5)))
        # Independent Oxford/Collins>=3 headwords with 0: back-reference remain eligible
        self.assertTrue(eligible_lemma(analyze_csv_row(
            _row("building", oxford="1", bnc="300", exchange="0:build/1:i/s:buildings"), 6
        )))

    def test_four_tier_separation_of_bnc_and_frq(self):
        rows = [
            (1, _row("release", oxford="1", collins="5", bnc="1232", frq="1120", tag="cet4")),
            (2, _row("compiler", bnc="9357", frq="20822", trans="n. [计] 编译器")),
            (3, _row("cache", bnc="10655", frq="8893", tag="gre", collins="1")),
            (4, _row("depreciation", bnc="9213", frq="15213", tag="toefl")),
            (5, _row("obscuregre", bnc="0", frq="0", tag="gre")),
            (6, _row("goodgre", bnc="13000", frq="14000", tag="gre")),
            (7, _row("dualrank", bnc="8000", frq="9000")),
            (8, _row("onesidegre", bnc="16000", frq="8000", tag="gre", collins="1")),
            (9, _row("paleontology", bnc="0", frq="22667", tag="gre", trans="n. 古生物学\\n[医] 古生物学")),
        ]
        tiers, ranked = select_pro_tiers(rows)
        words_by_tier = [{x["word"] for x in t} for t in tiers]
        self.assertEqual(words_by_tier[0], {"release"})
        self.assertEqual(words_by_tier[1], {"compiler", "dualrank"})
        self.assertEqual(words_by_tier[2], {"depreciation"})
        # cache (BNC<=15k & frq<=15k), goodgre, and curated Issue #9 anchor paleontology enter Tier 4
        self.assertEqual(words_by_tier[3], {"cache", "goodgre", "paleontology"})
        # Unranked pure GRE and single-side-only GRE (BNC > 15k, Collins=1) are excluded
        self.assertNotIn("obscuregre", {x["word"] for x in ranked})
        self.assertNotIn("onesidegre", {x["word"] for x in ranked})
        # Verify BNC and frq remain distinct fields
        rel = next(x for x in ranked if x["word"] == "release")
        self.assertEqual(rel["bnc"], 1232)
        self.assertEqual(rel["frq"], 1120)

    def test_select_from_csv_presets_and_lossless_subset(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            src = root / "mini.csv"
            fields = ["word", "phonetic", "definition", "translation", "pos", "collins",
                      "oxford", "tag", "bnc", "frq", "exchange", "detail", "audio"]
            sample_rows = [
                _row("release", oxford="1", collins="5", bnc="1232", frq="1120", tag="cet4 toefl",
                     pos="n:32/v:68", trans="n. 释放\\nvt. 发布\\nvt. 放走"),
                _row("bank", oxford="1", collins="4", bnc="406", frq="663", tag="zk gk"),
                _row("run", oxford="1", collins="5", bnc="208", frq="202", pos="v:85/n:15",
                     trans="v. 跑\\nv. 经营\\nn. 奔跑"),
                _row("algorithm", bnc="6819", frq="8230", trans="n. [计] 算法"),
                _row("theatre", oxford="1", phonetic="", bnc="1500", frq="1800"),
                _row("ignored_tail", bnc="0", frq="0"),
            ]
            with src.open("w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=fields)
                writer.writeheader()
                writer.writerows(sample_rows)

            res = select_from_csv(src, preset="pro10k")
            self.assertEqual(res["selected_count"], 5)
            self.assertEqual(res["external_calls"], 0)
            words_file = root / "words.txt"
            write_word_list(res, words_file)
            loaded = [ln for ln in words_file.read_text(encoding="utf-8").splitlines() if not ln.startswith("#")]
            self.assertEqual(set(loaded), {"release", "bank", "run", "algorithm", "theatre"})

            subset = root / "subset.csv"
            written = export_csv_subset(src, subset, {"release", "algorithm"})
            self.assertEqual(written, 2)
            with subset.open(encoding="utf-8", newline="") as f:
                sub_rows = list(csv.DictReader(f))
            self.assertEqual([r["word"] for r in sub_rows], ["release", "algorithm"])
            # Non-overwrite safety on word list
            with self.assertRaises(FileExistsError):
                write_word_list(res, words_file)


if __name__ == "__main__":
    unittest.main()
