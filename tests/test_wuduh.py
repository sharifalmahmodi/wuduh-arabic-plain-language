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
