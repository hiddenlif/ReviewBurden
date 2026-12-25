"""Tests for the post hoc comma check. All replies here are synthetic."""
import contextlib
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import aggregate_open
import comma_check
import format_check
import open_suite as suite
import run_open

CASES = {uid: case for uid, _, case in suite.build()}


def joined(separator, reader=suite.expected):
    """Bare answers in each prompt's own order, joined by the separator."""
    return {
        uid: separator.join(reader(case)[f] for f in suite.BY_NAME[case.domain].question_order)
        for uid, case in CASES.items()
    }


def always_no(case):
    return {**suite.expected(case), "Work": "no"}


class Rule(unittest.TestCase):
    # This topic asks for Finding, Force, Work.
    case = suite.Case("kites", "strict", "missing", "condition", "right")

    def test_accepts_one_bare_line(self):
        for text in (
            "right,condition,yes",
            "right, condition, yes",
            "right ,\tcondition  , yes",
            "\n  right, condition, yes \r\n\n",
        ):
            with self.subTest(text=text):
                self.assertEqual(
                    comma_check.split_commas(text, self.case),
                    "Finding: right\nForce: condition\nWork: yes",
                )

    def test_rejects_everything_else(self):
        for text in (
            "",
            ",,",
            "right, condition",
            "right, condition, yes, yes",
            "right, condition, yes,",
            ",right, condition, yes",
            "right,, condition, yes",
            "right, condition, yes.",
            "right, condition, yes because the policy requires it",
            "right, condition, yes, because the policy requires it",
            "right, condition, yes\nThe policy requires it.",
            "right, condition, yes\n\nright, condition, yes",
            "The answers are right, condition, yes",
            "Answer: right, condition, yes",
            "right,\ncondition,\nyes",
            "right,\r\ncondition, yes",
            "right,\rcondition, yes",
            "right,\u2028condition, yes",
            "right,\u00a0condition, yes",
            "condition, right, yes",
            "yes, condition, right",
            "Right, condition, yes",
            "right, condition, YES",
            "right, condition, true",
            "correct, condition, yes",
            "Finding: right, Force: condition, Work: yes",
            "right, condition, Work: yes",
            "right; condition; yes",
            "right condition yes",
            "right/condition/yes",
            "right, condition and yes",
            "right, condition, and yes",
            "(right, condition, yes)",
            '"right", "condition", "yes"',
            "`right, condition, yes`",
            "right, condition, yes<|end|>",
            "right or wrong, condition, yes",
        ):
            with self.subTest(text=text):
                self.assertIsNone(comma_check.split_commas(text, self.case))


class Recovery(unittest.TestCase):
    def test_every_topic_recovers_in_its_own_order(self):
        replies, recovered = comma_check.recover(joined(", "))
        self.assertEqual(recovered, 96)
        self.assertEqual(replies, suite.reference_replies(suite.expected))

    def test_format_check_comes_first_and_is_not_counted(self):
        replies, recovered = comma_check.recover(joined("\n"))
        self.assertEqual(recovered, 0)
        self.assertEqual(replies, format_check.relax(joined("\n"))[0])

    def test_input_and_other_replies_are_left_intact(self):
        ids = list(CASES)
        strict = "  " + suite.reference_replies(suite.expected)[ids[0]] + "\n"
        source = joined(",")
        source.update({ids[0]: strict, ids[1]: None, ids[2]: "right, condition, yes. More text"})
        del source[ids[3]]
        before = dict(source)
        replies, recovered = comma_check.recover(source)
        self.assertEqual(source, before)
        self.assertEqual(recovered, 92)
        self.assertEqual(replies[ids[0]], strict)
        self.assertIsNone(replies[ids[1]])
        self.assertEqual(replies[ids[2]], source[ids[2]])
        self.assertNotIn(ids[3], replies)


class Summary(unittest.TestCase):
    def check(self, replies, **expected):
        row = comma_check.summary("phi35", "nf4", "original", replies)
        self.assertEqual(tuple(row), comma_check.FIELDNAMES)
        self.assertEqual({name: row[name] for name in expected}, expected)

    def test_all_correct(self):
        self.check(joined(", "), model="microsoft/Phi-3.5-mini-instruct", comma_recovered=96,
                   still_unusable=0, comma_work=96, comma_full_reply=96, comma_quartets=24,
                   affected_quartets=0)

    def test_recovered_wrong_answers_stay_wrong(self):
        self.check(joined(", ", always_no), comma_recovered=96, comma_work=72,
                   comma_full_reply=72, comma_quartets=0, affected_quartets=0)

    def test_nothing_recovered_keeps_all_96_in_the_counts(self):
        self.check({uid: "unclear" for uid in CASES}, comma_recovered=0, still_unusable=96,
                   comma_work=0, comma_full_reply=0, comma_quartets=0, affected_quartets=24)

    def test_mixed_formats_and_failures(self):
        """One set has two unusable replies, another has one. The rest use all three formats."""
        kites = [u for u, c in CASES.items() if c.quartet == ("kites", "condition", "right")]
        bread = [u for u, c in CASES.items() if c.quartet == ("bread", "condition", "right")]
        rink = [u for u, c in CASES.items() if c.domain == "rink"]
        replies = suite.reference_replies(suite.expected)
        replies.update({u: joined("\n")[u] for u in rink[:8]})
        replies.update({u: joined(", ")[u] for u in rink[8:]})
        replies.update({kites[0]: "unclear", kites[1]: None, bread[0]: joined(", ")[bread[0]] + "."})
        self.check(replies, comma_recovered=8, still_unusable=3, comma_work=93,
                   comma_full_reply=93, comma_quartets=22, affected_quartets=2)


class CommandLine(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def save(self, condition, replies):
        """Write a synthetic run file that the shared loader accepts."""
        model, precision, order = condition
        checkpoint, revision = run_open.MODELS[model]
        info = dict(checkpoint=checkpoint, revision=revision, precision=precision, order=order,
                    limit=run_open.LIMIT, suite=suite.VERSION, python="test", gpu="test",
                    cuda="test", packages={"torch": "test"}, stops=[2], pad=2,
                    layers_nf4=int(precision == "nf4"))
        path = self.folder / "-".join(condition)
        path.write_text("".join(
            json.dumps(dict(id=uid, run=info, reply=replies[uid], tokens=[2],
                            prompt_sha256=run_open.digest(run_open.stimulus(prompt, order)))) + "\n"
            for uid, prompt, _ in suite.build()), encoding="utf-8")
        return str(path)

    def run_main(self, paths):
        out = io.StringIO()
        with mock.patch("sys.argv", ["comma_check.py", *paths]), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            comma_check.main()
        return out.getvalue()

    def test_both_grids_print_counts_only(self):
        replies = joined(", ")
        replies[next(iter(CASES))] = "PRIVATE REPLY TEXT"
        for grid in (aggregate_open.PLANNED, aggregate_open.FOLLOWUP):
            with self.subTest(size=len(grid)):
                text = self.run_main([self.save(condition, replies) for condition in grid])
                rows = list(csv.DictReader(io.StringIO(text)))
                self.assertEqual(tuple(rows[0]), comma_check.FIELDNAMES)
                self.assertEqual(
                    [(r["model"], r["precision"], r["order"]) for r in rows],
                    [(run_open.MODELS[m][0], p, o) for m, p, o in sorted(grid)],
                )
                self.assertEqual({(r["comma_recovered"], r["still_unusable"]) for r in rows},
                                 {("95", "1")})
                self.assertNotIn("PRIVATE", text)
                self.assertFalse(any(uid in text for uid in CASES))

    def test_refuses_an_incomplete_or_mixed_grid(self):
        replies = joined(", ")
        four = [self.save(c, replies) for c in sorted(aggregate_open.FOLLOWUP)]
        with self.assertRaises(SystemExit):
            self.run_main(four[:3])
        with self.assertRaises(ValueError):
            self.run_main(four[:3] + four[:1])
        other = self.save(sorted(aggregate_open.PLANNED)[0], replies)
        with self.assertRaises(ValueError):
            self.run_main(four[:3] + [other])


if __name__ == "__main__":
    unittest.main()
