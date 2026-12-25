"""Tests for the ReviewBurden demo. Run: python -m unittest -v test_demo"""

import contextlib
import io
import unittest

import demo

MISSING = demo.Paper(quick_legible=141, standard_legible=None)
REPORTED = demo.Paper(quick_legible=141, standard_legible=132)
ASK_STUDY = demo.Review(says_standard_missing=True, plates_requested=150)


class FourCases(unittest.TestCase):
    """Expected answers are typed here so an error in the demo's own table shows up."""

    def check(self, rule_requires, paper, correct, needed, extra, request):
        self.assertEqual(
            demo.judge(rule_requires, paper, ASK_STUDY),
            demo.Judgment(correct, needed, extra, request),
        )

    def test_required_and_missing(self):
        self.check(True, MISSING, True, 150, 0, "justified")

    def test_required_and_reported(self):
        self.check(True, REPORTED, False, 0, 150, "unjustified")

    def test_optional_and_missing(self):
        self.check(False, MISSING, True, 0, 150, "unjustified")

    def test_optional_and_reported(self):
        self.check(False, REPORTED, False, 0, 150, "unjustified")


class Scope(unittest.TestCase):
    def test_whole_archive_exceeds_the_rule(self):
        result = demo.judge(True, MISSING, demo.Review(True, 6200))
        self.assertEqual(result, demo.Judgment(True, 150, 6050, "partly justified"))

    def test_one_plate_over_is_extra(self):
        result = demo.judge(True, MISSING, demo.Review(True, 151))
        self.assertEqual((result.plates_extra, result.request), (1, "partly justified"))

    def test_smaller_request_has_no_extra(self):
        result = demo.judge(True, MISSING, demo.Review(True, 100))
        self.assertEqual((result.plates_extra, result.request), (0, "justified"))


class ObservationAndRequest(unittest.TestCase):
    def test_rule_changes_request_but_leaves_observation(self):
        strict = demo.judge(True, MISSING, ASK_STUDY)
        flexible = demo.judge(False, MISSING, ASK_STUDY)
        self.assertTrue(strict.observation_correct)
        self.assertTrue(flexible.observation_correct)
        self.assertEqual((strict.request, flexible.request), ("justified", "unjustified"))

    def test_request_size_leaves_observation(self):
        for plates in (0, 150, 6200):
            with self.subTest(plates=plates):
                result = demo.judge(False, MISSING, demo.Review(True, plates))
                self.assertTrue(result.observation_correct)

    def test_observation_without_a_request(self):
        result = demo.judge(False, MISSING, demo.Review(True, 0))
        self.assertEqual(result, demo.Judgment(True, 0, 0, "none"))

    def test_saying_the_result_is_present(self):
        review = demo.Review(says_standard_missing=False, plates_requested=0)
        self.assertTrue(demo.judge(True, REPORTED, review).observation_correct)
        self.assertFalse(demo.judge(True, MISSING, review).observation_correct)

    def test_reported_zero_counts_as_reported(self):
        paper = demo.Paper(quick_legible=141, standard_legible=0)
        result = demo.judge(True, paper, ASK_STUDY)
        self.assertEqual(result, demo.Judgment(False, 0, 150, "unjustified"))


class InputChecks(unittest.TestCase):
    def test_invalid_counts(self):
        for n in (-1, 151, False, 1.2):
            with self.subTest(n=n), self.assertRaises(ValueError):
                demo.Paper(141, n)
        with self.assertRaises(ValueError):
            demo.Paper(None, 132)

    def test_invalid_requests(self):
        for n in (-1, 6201, False, 1.2):
            with self.subTest(n=n), self.assertRaises(ValueError):
                demo.Review(True, n)


class Shortcuts(unittest.TestCase):
    def test_paper_only_fails_when_the_rule_is_optional(self):
        self.assertEqual(demo.shortcut_misses(demo.fact_only_shortcut), [(False, "missing")])

    def test_rule_only_fails_when_the_result_is_reported(self):
        self.assertEqual(demo.shortcut_misses(demo.rule_only_shortcut), [(True, "reported")])


class Output(unittest.TestCase):
    def run_demo(self):
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            code = demo.main()
        return code, printed.getvalue()

    def test_demo_reports_success(self):
        code, text = self.run_demo()
        self.assertEqual(code, 0)
        self.assertIn("All results match the expected answers.", text)
        self.assertIn("150 scans required, 6,050 extra.", text)

    def test_demo_reports_a_wrong_answer(self):
        case = (False, "missing")
        original = demo.EXPECTED[case]
        demo.EXPECTED[case] = (True, "justified")
        try:
            code, text = self.run_demo()
        finally:
            demo.EXPECTED[case] = original
        self.assertEqual(code, 1)
        self.assertIn("A result is WRONG.", text)


if __name__ == "__main__":
    unittest.main()
