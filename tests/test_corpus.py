import json
from pathlib import Path
import unittest

from rtkey.corpus import build_corpus_stats, build_corpus_stats_for_chars, load_corpus


FIXTURES = Path(__file__).parent / "fixtures"


class CorpusTests(unittest.TestCase):
    def test_normalization_and_ngrams(self) -> None:
        stats = build_corpus_stats("Ab!a", max_skip_distance=1)
        self.assertEqual(stats.normalized_text, "ab!a")
        self.assertEqual(stats.unigrams["a"], 2)
        self.assertEqual(stats.bigrams["ab"], 1)
        self.assertEqual(stats.bigrams["b!"], 1)
        self.assertEqual(stats.bigrams["!a"], 1)
        self.assertEqual(stats.trigrams["ab!"], 1)
        self.assertEqual(stats.trigrams["b!a"], 1)
        self.assertEqual(stats.skipgrams[1]["a!"], 1)
        self.assertEqual(stats.skipgrams[1]["ba"], 1)

    def test_digits_and_spaces_match_reference_tokenization(self) -> None:
        stats = build_corpus_stats("a,b 12 c.d", max_skip_distance=1)
        self.assertEqual(stats.normalized_text, "a,b12c.d")
        self.assertEqual(stats.bigrams["a,"], 1)
        self.assertEqual(stats.bigrams[",b"], 1)
        self.assertEqual(stats.bigrams["12"], 1)
        self.assertNotIn("b1", stats.bigrams)
        self.assertEqual(stats.bigrams["c."], 1)
        self.assertEqual(stats.bigrams[".d"], 1)

    def test_empty_corpus_fails(self) -> None:
        with self.assertRaisesRegex(ValueError, "supported characters"):
            build_corpus_stats("")

    def test_digit_only_corpus_is_supported(self) -> None:
        stats = build_corpus_stats("1234")
        self.assertEqual(stats.normalized_text, "1234")
        self.assertEqual(stats.bigrams["12"], 1)
        self.assertEqual(stats.bigrams["23"], 1)
        self.assertEqual(stats.bigrams["34"], 1)

    def test_symbol_specific_corpus_stats_keep_only_requested_chars(self) -> None:
        stats = build_corpus_stats_for_chars("ab12-3401 cd", {"0", "1", "2", "3", "4"}, max_skip_distance=1)

        self.assertEqual(stats.normalized_text, "123401")
        self.assertEqual(stats.bigrams["12"], 1)
        self.assertNotIn("23", stats.bigrams)
        self.assertEqual(stats.bigrams["34"], 1)
        self.assertEqual(stats.bigrams["40"], 1)
        self.assertEqual(stats.bigrams["01"], 1)

    def test_fixture_corpus_loads(self) -> None:
        stats = load_corpus(FIXTURES / "corpus.txt", max_skip_distance=1)
        self.assertGreater(stats.total_chars, 0)

    def test_load_corpus_reuses_cached_result_until_file_changes(self) -> None:
        path = FIXTURES / "_tmp_cached_corpus.txt"
        try:
            path.write_text("alpha beta", encoding="utf-8")

            first = load_corpus(path, max_skip_distance=1)
            second = load_corpus(path, max_skip_distance=1)
            self.assertIs(first, second)

            path.write_text("alpha beta gamma", encoding="utf-8")
            third = load_corpus(path, max_skip_distance=1)

            self.assertIsNot(first, third)
            self.assertGreater(third.total_chars, first.total_chars)
        finally:
            if path.exists():
                path.unlink()

    def test_load_corpus_prefers_json_sidecar(self) -> None:
        path = FIXTURES / "_tmp_preprocessed_corpus.txt"
        sidecar = path.with_suffix(".json")
        try:
            path.write_text("alpha beta gamma", encoding="utf-8")
            sidecar.write_text(
                json.dumps(
                    {
                        "normalized_text": "",
                        "total_chars": 12,
                        "unigrams": {"a": 7, "b": 3, "c": 2},
                        "bigrams": {"ab": 4},
                        "skipgrams": {"1": {"ac": 2}},
                        "trigrams": {"abc": 1},
                    }
                ),
                encoding="utf-8",
            )

            stats = load_corpus(path, max_skip_distance=1)

            self.assertEqual(stats.total_chars, 12)
            self.assertEqual(stats.unigrams["a"], 7)
            self.assertEqual(stats.bigrams["ab"], 4)
            self.assertEqual(stats.skipgrams[1]["ac"], 2)
            self.assertEqual(stats.trigrams["abc"], 1)
        finally:
            if sidecar.exists():
                sidecar.unlink()
            if path.exists():
                path.unlink()

    def test_easy_fixture_bigrams_are_hand_checkable(self) -> None:
        stats = load_corpus(FIXTURES / "corpus_easy.txt", max_skip_distance=1)
        self.assertEqual(stats.normalized_text, "ajajaqaq")
        self.assertEqual(sum(stats.bigrams.values()), 7)
        self.assertEqual(stats.bigrams["aj"], 2)
        self.assertEqual(stats.bigrams["ja"], 2)
        self.assertEqual(stats.bigrams["aq"], 2)
        self.assertEqual(stats.bigrams["qa"], 1)


if __name__ == "__main__":
    unittest.main()
