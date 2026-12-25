"""Tests for the post hoc format check. All replies here are synthetic."""
import contextlib
import csv
import io
import unittest
from unittest import mock

import aggregate_open
import format_check
import open_suite as suite
from run_open import MODELS

ALIAS = next(iter(MODELS))
CASES = {uid: case for uid, _, case in suite.build()}


def labeled(reader=suite.expected):
    return suite.reference_replies(reader)


def bare(reader=suite.expected):
    """The same answers with the labels left out."""
    return {
        uid: "\n".join(reader(case)[f] for f in suite.BY_NAME[case.domain].question_order)
        for uid, case in CASES.items()
    }


def always_no(case):
    return {**suite.expected(case), "Work": "no"}


class Recovery(unittest.TestCase):
    def setUp(self):
        # This topic asks for Finding, Force, Work.
        self.case = suite.Case("kites", "strict", "missing", "condition", "right")

    def test_every_topic_recovers_in_its_own_order(self):
        relaxed, recovered = format_check.relax(bare())
        self.assertEqual(recovered, 96)
        self.assertEqual(relaxed, labeled())

    def test_whitespace_rules_match_the_strict_parser(self):
        for text in ("right\ncondition\nyes", "\n\n right \r\n\tcondition\r\nyes  \n\n"):
            with self.subTest(text=text):
                self.assertEqual(
                    format_check.add_labels(text, self.case),
                    "Finding: right\nForce: condition\nWork: yes",
                )

    def test_everything_else_is_rejected(self):
        for text in (
            "",
            "right",
            "right\ncondition",
            "right\ncondition\nyes\nyes",
            "right\ncondition\nyes\nThe policy requires it.",
            "Answers\nright\ncondition\nyes",
            "right condition yes",
            "right, condition, yes",
            "condition\nright\nyes",
            "yes\ncondition\nright",
            "Finding: right\ncondition\nyes",
            "right\ncondition\nWork: yes",
            "Right\ncondition\nyes",
            "right\ncondition\nYES",
            "right\n\ncondition\nyes",
            "right\ncondition\n\nyes",
            "right\n\nyes",
            "correct\ncondition\nyes",
            "right\nrequired\nyes",
            "right\ncondition\ntrue",
            "right\ncondition\nyes.",
            "- right\n- condition\n- yes",
            "1. right\n2. condition\n3. yes",
            "right or wrong\ncondition\nyes",
            "```\nright\ncondition\nyes\n```",
            "right\ncondition\nyes<|im_end|>",
            "right\rcondition\ryes",
        ):
            with self.subTest(text=text):
                self.assertIsNone(format_check.add_labels(text, self.case))

    def test_strict_replies_are_left_intact(self):
        replies = {uid: "\n " + text.replace("\n", " \r\n") + "\n" for uid, text in labeled().items()}
        relaxed, recovered = format_check.relax(replies)
        self.assertEqual((relaxed, recovered), (replies, 0))

    def test_unrecovered_and_missing_replies_are_left_intact(self):
        ids = list(CASES)
        replies = bare()
        replies[ids[0]] = None
        replies[ids[1]] = "No labels and no answer"
        del replies[ids[2]]
        before = dict(replies)
        relaxed, recovered = format_check.relax(replies)
        self.assertEqual(replies, before)
        self.assertEqual(recovered, 93)
        self.assertIsNone(relaxed[ids[0]])
        self.assertEqual(relaxed[ids[1]], "No labels and no answer")
        self.assertNotIn(ids[2], relaxed)


class Summary(unittest.TestCase):
    def row(self, replies):
        return format_check.summary(ALIAS, "nf4", "original", replies)

    def check(self, row, **expected):
        self.assertEqual({name: row[name] for name in expected}, expected)

    def test_all_bare_and_correct(self):
        row = self.row(bare())
        self.assertEqual(tuple(row), format_check.FIELDNAMES[:5] + (
            "strict_work", "relaxed_work", "strict_full_reply", "relaxed_full_reply",
            "strict_quartets", "relaxed_quartets"))
        self.check(row, model=MODELS[ALIAS][0], bare_recovered=96, still_unusable=0,
                   strict_work=0, relaxed_work=96, strict_full_reply=0, relaxed_full_reply=96,
                   strict_quartets=0, relaxed_quartets=24)

    def test_recovered_wrong_answers_stay_wrong(self):
        self.check(self.row(bare(always_no)), bare_recovered=96, relaxed_work=72,
                   relaxed_full_reply=72, relaxed_quartets=0)

    def test_strict_replies_score_the_same_both_ways(self):
        self.check(self.row(labeled(always_no)), bare_recovered=0, still_unusable=0,
                   strict_work=72, relaxed_work=72, strict_full_reply=72, relaxed_full_reply=72,
                   strict_quartets=0, relaxed_quartets=0)

    def test_one_bare_one_malformed_one_missing(self):
        target = suite.Case("kites", "narrow", "missing", "condition", "right").quartet
        other = suite.Case("bread", "narrow", "missing", "condition", "right").quartet
        first = next(uid for uid, case in CASES.items() if case.quartet == target)
        second, third = [uid for uid, case in CASES.items() if case.quartet == other][:2]
        replies = labeled()
        replies[first], replies[second], replies[third] = bare()[first], "unclear", None
        self.check(self.row(replies), bare_recovered=1, still_unusable=2,
                   strict_work=93, relaxed_work=94, strict_full_reply=93, relaxed_full_reply=94,
                   strict_quartets=22, relaxed_quartets=23)


class CommandLine(unittest.TestCase):
    def run_main(self, paths, grid):
        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.object(aggregate_open, "load_grid", create=True, return_value=grid) as load,
            mock.patch("sys.argv", ["format_check.py", *paths]),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            format_check.main()
        return out.getvalue(), load

    def test_prints_counts_only(self):
        secret = "PRIVATE REPLY TEXT"
        replies = bare()
        replies[next(iter(CASES))] = secret
        grid = [(ALIAS, "bf16", "original", replies), (ALIAS, "nf4", "reversed", labeled())]
        text, load = self.run_main(list("abcdef"), grid)
        self.assertEqual([str(p) for p in load.call_args.args[0]], list("abcdef"))
        rows = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(tuple(rows[0]), format_check.FIELDNAMES)
        self.assertEqual([r["order"] for r in rows], ["original", "reversed"])
        self.assertEqual([r["bare_recovered"] for r in rows], ["95", "0"])
        self.assertEqual({r["model"] for r in rows}, {MODELS[ALIAS][0]})
        self.assertNotIn(secret, text)
        self.assertFalse(any(uid in text for uid in CASES))

    def test_rejects_invalid_grid_sizes(self):
        for count in (0, 5, 7):
            with self.subTest(count=count), self.assertRaises(SystemExit):
                self.run_main(["x"] * count, [])


if __name__ == "__main__":
    unittest.main()
