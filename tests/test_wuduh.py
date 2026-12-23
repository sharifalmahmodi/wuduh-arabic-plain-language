import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from wuduh.audit import audit_document, compare_documents
from wuduh.cli import main
from wuduh.model import ReadabilityModel, band
from wuduh.normalize import arabic_share, normalize, split_sentences, tokens

ROOT = os.path.join(os.path.dirname(__file__), "..")
MODEL = ReadabilityModel.load()


def read_example(name):
    with open(os.path.join(ROOT, "examples", name), encoding="utf-8") as fh:
        return fh.read()


class NormalizeTests(unittest.TestCase):
    def test_folds_variants_and_digits(self):
        self.assertEqual(normalize("المدرسةُ ٣"), "المدرسه 3")
        self.assertEqual(normalize("أإآ"), "ااا")

    def test_tokens_keep_numbers(self):
        self.assertIn("25", tokens("خذ 25 مل"))

    def test_sentence_split(self):
        sents = split_sentences("اذهب إلى البيت. اشرب الماء؟\n\n- خذ الدواء")
        self.assertEqual(len(sents), 3)

    def test_arabic_share(self):
        self.assertGreater(arabic_share("مرحبا بالعالم"), 0.9)
        self.assertEqual(arabic_share("hello"), 0.0)


class ModelTests(unittest.TestCase):
    def test_easy_sentence_scores_below_hard(self):
        easy = MODEL.predict("الولد يلعب في الحديقة مع أصدقائه.")
        hard = MODEL.predict(
            "تستدعي المعالجة المنهجية للظواهر الاجتماعية المعقدة استحضار "
            "الأطر النظرية المتعددة وتفكيك البنى المؤسسية المهيمنة.")
        self.assertLess(easy.level, hard.level)

    def test_prediction_bounds_and_interval(self):
        pred = MODEL.predict("اذهب إلى المدرسة في الصباح وخذ كتابك معك.")
        self.assertTrue(1 <= pred.low <= pred.level <= pred.high <= 19)

    def test_oov_marks_uncertain(self):
        pred = MODEL.predict("زقزقة بلبلية خرنوبية متلألئة غامضة")
        self.assertTrue(pred.uncertain or pred.oov_ratio > 0.3)

    def test_band_mapping(self):
        self.assertIn("primary", band(5))
        self.assertIn("postgraduate", band(18))

    def test_model_meta_has_measured_metrics(self):
        self.assertIn("model_test", MODEL.meta)
        self.assertLess(MODEL.meta["model_test"]["mae"],
                        MODEL.meta["baseline_majority_level_12_test"]["mae"])


class AuditTests(unittest.TestCase):
    def test_plain_example_passes_at_target_11(self):
        audit = audit_document(read_example("patient-instructions-plain.txt"),
                               MODEL, {"target_level": 11})
        self.assertEqual(audit.verdict, "PASS")

    def test_plain_example_is_far_easier_than_hard(self):
        plain = audit_document(read_example("patient-instructions-plain.txt"), MODEL)
        hard = audit_document(read_example("patient-instructions-hard.txt"), MODEL)
        self.assertLess(plain.mean_level, hard.mean_level - 3)

    def test_hard_example_does_not_pass(self):
        audit = audit_document(read_example("patient-instructions-hard.txt"), MODEL)
        self.assertIn(audit.verdict, {"REVIEW", "FAIL"})
        self.assertGreater(audit.mean_level, 9)

    def test_compare_shows_improvement(self):
        result = compare_documents(read_example("patient-instructions-hard.txt"),
                                   read_example("patient-instructions-plain.txt"), MODEL)
        self.assertTrue(result["improved"])
        self.assertLess(result["delta_mean_level"], 0)

    def test_empty_document_rejected(self):
        with self.assertRaises(ValueError):
            audit_document("   \n  ", MODEL)

    def test_long_sentence_flagged(self):
        text = " ".join(["كلمة"] * 40) + "."
        audit = audit_document(text, MODEL)
        self.assertTrue(any(f.startswith("long_sentence")
                            for s in audit.sentences for f in s.flags))

    def test_policy_target_changes_verdict(self):
        text = read_example("patient-instructions-hard.txt")
        strict = audit_document(text, MODEL, {"target_level": 6})
        lenient = audit_document(text, MODEL, {"target_level": 19})
        self.assertGreater(strict.pct_above_target, lenient.pct_above_target)

    def test_to_dict_is_json_serializable(self):
        audit = audit_document(read_example("patient-instructions-plain.txt"), MODEL)
        json.dumps(audit.to_dict(), ensure_ascii=False)


SINGLE_HARD = (
    "تستدعي المعالجة المنهجية للظواهر الاجتماعية المعقدة استحضار الأطر النظرية "
    "المتعددة وتفكيك البنى المؤسسية المهيمنة وإعادة تشكيل منظومات الإنتاج "
    "المعرفي المعاصرة برمتها."
)
VARIED_FILLERS = [
    "اشرب الماء", "كل الخبز", "نم جيدا", "امش قليلا", "اغسل يديك",
    "اجلس هنا", "افتح النافذة", "خذ وقتك", "ابتسم اليوم", "تنفس بعمق",
]


class GateRobustnessTests(unittest.TestCase):
    """0.2.0: word-weighted verdict must resist filler gaming."""

    def test_identical_fillers_do_not_flip_hard_sentence_to_pass(self):
        alone = audit_document(SINGLE_HARD, MODEL)
        self.assertEqual(alone.verdict, "FAIL")
        gamed = audit_document(
            SINGLE_HARD + " " + " ".join(["اشرب الماء."] * 5), MODEL)
        # Sentence-count metrics alone would pass this (mean ~7.9, 16.7%
        # of sentences above target); 67.7% of the words are still hard.
        self.assertNotEqual(gamed.verdict, "PASS")
        self.assertEqual(gamed.verdict, "FAIL")
        self.assertAlmostEqual(gamed.pct_words_above_target, 67.7, places=1)
        self.assertGreater(gamed.word_weighted_mean_level, 12)

    def test_varied_fillers_do_not_dilute_hard_example(self):
        fillers = [VARIED_FILLERS[i % len(VARIED_FILLERS)] + "."
                   for i in range(15)]
        audit = audit_document(
            read_example("patient-instructions-hard.txt") + " "
            + " ".join(fillers), MODEL)
        self.assertEqual(audit.verdict, "FAIL")
        self.assertAlmostEqual(audit.pct_words_above_target, 76.0, places=1)
        self.assertAlmostEqual(audit.word_weighted_mean_level, 12.53, places=2)
        self.assertTrue(any("of words" in r for r in audit.reasons))

    def test_word_metrics_on_controls(self):
        plain11 = audit_document(read_example("patient-instructions-plain.txt"),
                                 MODEL, {"target_level": 11})
        self.assertEqual(plain11.verdict, "PASS")
        self.assertAlmostEqual(plain11.word_weighted_mean_level, 9.50, places=2)
        self.assertAlmostEqual(plain11.pct_words_above_target, 20.6, places=1)
        plain9 = audit_document(read_example("patient-instructions-plain.txt"),
                                MODEL)
        self.assertEqual(plain9.verdict, "REVIEW")
        hard9 = audit_document(read_example("patient-instructions-hard.txt"),
                               MODEL)
        self.assertEqual(hard9.verdict, "FAIL")
        self.assertAlmostEqual(hard9.pct_words_above_target, 100.0, places=1)

    def test_word_policy_key_override_and_default_slack(self):
        plain = read_example("patient-instructions-plain.txt")
        # Default word policy = sentence policy + 5 (25%): plain@11 passes
        # although 20.6% of its words are above target.
        self.assertEqual(
            audit_document(plain, MODEL, {"target_level": 11}).verdict, "PASS")
        # An explicit stricter word policy is honoured.
        strict = audit_document(plain, MODEL, {
            "target_level": 11, "max_pct_words_above_target": 10.0})
        self.assertNotEqual(strict.verdict, "PASS")
        self.assertTrue(any("of words" in r for r in strict.reasons))
        # Raising the sentence policy raises the derived word default too.
        derived = audit_document(plain, MODEL, {
            "target_level": 9, "max_pct_above_target": 40.0})
        self.assertFalse(any("of words" in r for r in derived.reasons))

    def test_to_dict_and_compare_include_word_metrics(self):
        audit = audit_document(read_example("patient-instructions-plain.txt"),
                               MODEL, {"target_level": 11})
        data = audit.to_dict()
        self.assertIn("word_weighted_mean_level", data)
        self.assertIn("pct_words_above_target", data)
        result = compare_documents(
            read_example("patient-instructions-hard.txt"),
            read_example("patient-instructions-plain.txt"), MODEL)
        self.assertIn("word_weighted_mean_level", result["before"])
        self.assertIn("pct_words_above_target", result["after"])
        self.assertLess(result["delta_word_weighted_mean_level"], 0)
        self.assertLess(result["delta_pct_words_above_target"], 0)
        self.assertTrue(result["improved"])


class CliTests(unittest.TestCase):
    def test_cli_audit_plain_exit_zero(self):
        code = main(["audit", os.path.join(ROOT, "examples",
                                           "patient-instructions-plain.txt"),
                     "--target", "11"])
        self.assertEqual(code, 0)

    def test_cli_model_info(self):
        self.assertEqual(main(["model-info"]), 0)


if __name__ == "__main__":
    unittest.main()
