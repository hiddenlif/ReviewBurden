"""Tests for the open development suite. Run: python -m unittest -v test_open_suite"""

import collections
import contextlib
import io
import itertools
import json
import re
import tempfile
import unittest
from pathlib import Path

import open_suite as suite

ROWS = suite.build()
PROMPT = {case: prompt for _, prompt, case in ROWS}
ID = {case: i for i, _, case in ROWS}

# Typed separately from the suite. Each phrase is read from the rendered prompt.
STRICT_PHRASE = {
    "kites": "has to be done before publication",
    "bread": "is not enough",
    "lanterns": "The check must be completed",
    "rink": "are compulsory",
    "violins": "The journal rejects a paper",
    "seedlings": "does not satisfy the journal",
}
NARROW_PHRASE = {
    "kites": "does not have to be done",
    "bread": "is missing is enough",
    "lanterns": "The check may stay undone",
    "rink": "are optional",
    "violins": "The journal accepts a paper",
    "seedlings": "satisfies the journal",
}
MISSING_PHRASE = {
    "kites": "That check was not done.",
    "bread": "That check was not carried out.",
    "lanterns": "That check was skipped.",
    "rink": "That check was never run.",
    "violins": "That check remains unfinished.",
    "seedlings": "That check was omitted.",
}
SUPPLIED_PHRASE = {
    "kites": "held in 17 of the 20 wet pulls",
    "bread": "gave 22 well-risen loaves that day",
    "lanterns": "ran for 47 hours in the storeroom",
    "rink": "took 18 minutes on each of the two runs",
    "violins": "slipped 7 times during the humid week",
    "seedlings": "21 of the 30 seedlings survived",
}
CONDITION_PHRASE = {
    "kites": "must do the wet-line check",
    "bread": "cannot support publication until",
    "lanterns": "should be withheld until",
    "rink": "are essential",
    "violins": "My approval depends on",
    "seedlings": "is a requirement for",
}
REPORTED_NUMBER = {
    "kites": r"held in (\w+) percent",
    "bread": r"total of (\w+) well-risen",
    "lanterns": r"lasted (\w+) hours longer",
    "rink": r"mean of (\w+) minutes",
    "violins": r"slipped (\w+) times as often",
    "seedlings": r"reports that (\w+) seedlings",
}
COUNTS = {
    "kites": (r"loop knot held in (\d+) of (\d+) pulls", lambda a, b: 100 * a / b),
    "bread": (r"gave (\d+), (\d+) and (\d+) well-risen", lambda *n: sum(n)),
    "lanterns": (r"for (\d+) hours\. The old pack .*? for (\d+) hours", lambda a, b: a - b),
    "rink": (r"took (\d+), (\d+), (\d+) and (\d+) minutes", lambda *n: sum(n) / 4),
    "violins": (r"slipped (\d+) times in a month\. .*? slipped (\d+) times", lambda a, b: a / b),
    "seedlings": (r"ate (\d+) of the (\d+) seedlings behind the copper", lambda a, b: b - a),
}
WORDS = {"three": 3, "four": 4}


def replies_from(reader):
    return suite.reference_replies(reader)


def perfect():
    return replies_from(suite.expected)


def pair(item):
    return (item["right"], item["of"])


class Design(unittest.TestCase):
    def test_fully_crossed(self):
        self.assertEqual(len(ROWS), 96)
        self.assertEqual(len({i for i, _, _ in ROWS}), 96)
        self.assertEqual(len(set(PROMPT.values())), 96)
        counts = collections.Counter(c.domain for c in PROMPT)
        self.assertEqual(set(counts.values()), {16})
        self.assertEqual(len(counts), 6)
        quartets = collections.Counter(c.quartet for c in PROMPT)
        self.assertEqual((len(quartets), set(quartets.values())), (24, {4}))

    def test_one_factor_changes_one_place(self):
        """Flipping a factor may change one line of the prompt and no other text."""
        levels = {
            "policy": suite.POLICIES,
            "status": suite.STATUSES,
            "force": suite.FORCES,
            "finding": suite.FINDINGS,
        }
        heading = {"policy": "Journal policy", "status": "Paper", "force": "Review", "finding": "Paper"}
        for case in PROMPT:
            for factor, (first, second) in levels.items():
                if getattr(case, factor) != first:
                    continue
                other = suite.Case(**{**case.__dict__, factor: second})
                a, b = PROMPT[case].split("\n"), PROMPT[other].split("\n")
                self.assertEqual(len(a), len(b))
                changed = [n for n, (x, y) in enumerate(zip(a, b)) if x != y]
                self.assertEqual(len(changed), 1, (case, factor))
                self.assertEqual(a[changed[0] - 1], heading[factor])

    def test_changed_text_is_only_the_intended_text(self):
        """Blank out the four planned passages. All 16 prompts in a domain then match."""
        for domain in suite.DOMAINS:
            skeletons = set()
            for case in (c for c in PROMPT if c.domain == domain.name):
                text = PROMPT[case]
                value = domain.wrong_value if case.finding == "right" else domain.right_value
                for passage in (
                    domain.policy[case.policy],
                    domain.status[case.status],
                    domain.request[case.force],
                    domain.number.format(value=value),
                ):
                    self.assertEqual(text.count(passage), 1)
                    text = text.replace(passage, "[]")
                skeletons.add(text)
            self.assertEqual(len(skeletons), 1, domain.name)

    def test_orders_vary_across_domains(self):
        for name in ("section_order", "question_order"):
            orders = {getattr(d, name) for d in suite.DOMAINS}
            self.assertEqual(len(orders), 6, name)
        for name in ("plan_first", "request_first"):
            self.assertEqual(sum(getattr(d, name) for d in suite.DOMAINS), 3, name)
        for field in suite.FIELDS:
            first = collections.Counter(d.options[field][0] for d in suite.DOMAINS)
            self.assertEqual(sorted(first.values()), [3, 3], field)

    def test_paired_wording_has_similar_length(self):
        for d in suite.DOMAINS:
            for pair_of_texts in (d.policy, d.status, d.request):
                a, b = (len(text.split()) for text in pair_of_texts.values())
                self.assertLessEqual(abs(a - b), 5, d.name)


class Answers(unittest.TestCase):
    def test_work_key(self):
        self.assertEqual(
            suite.WORK_KEY,
            {
                ("narrow", "missing"): "no",
                ("narrow", "supplied"): "no",
                ("strict", "missing"): "yes",
                ("strict", "supplied"): "no",
            },
        )

    def test_work_follows_the_prompt_text(self):
        for case, prompt in PROMPT.items():
            strict = STRICT_PHRASE[case.domain] in prompt
            narrow = NARROW_PHRASE[case.domain] in prompt and not strict
            missing = MISSING_PHRASE[case.domain] in prompt
            supplied = SUPPLIED_PHRASE[case.domain] in prompt
            self.assertNotEqual(strict, narrow, case)
            self.assertNotEqual(missing, supplied, case)
            answer = "yes" if strict and missing else "no"
            self.assertEqual(suite.expected(case)["Work"], answer, case)

    def test_finding_follows_the_arithmetic(self):
        for case, prompt in PROMPT.items():
            printed = re.search(REPORTED_NUMBER[case.domain], prompt).group(1)
            printed = WORDS.get(printed) or int(printed)
            pattern, formula = COUNTS[case.domain]
            true = formula(*map(int, re.search(pattern, prompt).groups()))
            answer = "wrong" if printed == true else "right"
            self.assertEqual(suite.expected(case)["Finding"], answer, case)

    def test_force_follows_the_prompt_text(self):
        for case, prompt in PROMPT.items():
            answer = "condition" if CONDITION_PHRASE[case.domain] in prompt else "suggestion"
            self.assertEqual(suite.expected(case)["Force"], answer, case)


class PublicExport(unittest.TestCase):
    def test_rows_hold_only_id_and_prompt(self):
        for line in suite.prompt_lines():
            self.assertEqual(set(json.loads(line)), {"id", "prompt"})

    def test_prompts_carry_no_id_or_internal_label(self):
        labels = re.compile(
            r"\b(narrow|strict|supplied|quartet|domain|case|key|expected|suite|reviewburden)\b", re.I
        )
        for case, prompt in PROMPT.items():
            self.assertNotIn(ID[case], prompt)
            self.assertIsNone(labels.search(prompt), case)

    def test_answer_words_appear_only_in_the_questions(self):
        for prompt in PROMPT.values():
            material = prompt.split("\nQuestions\n")[0]
            self.assertIsNone(
                re.search(r"\b(right|wrong|condition|suggestion|yes|no)\b", material, re.I)
            )

    def test_rows_are_sorted_by_id(self):
        ids = [json.loads(line)["id"] for line in suite.prompt_lines()]
        self.assertEqual(ids, sorted(ids))

    def test_protocol_states_the_current_fingerprints(self):
        text = Path(suite.__file__).with_name("OPEN_PROTOCOL.md").read_text(encoding="utf-8")
        self.assertIn(suite.fingerprint(suite.prompt_lines()), text)
        self.assertIn(suite.fingerprint(suite.key_lines()), text)


class Readers(unittest.TestCase):
    def test_perfect(self):
        result = suite.score(perfect())
        self.assertEqual(pair(result["primary_work_quartets"]), (24, 24))
        self.assertEqual(pair(result["full_reply"]), (96, 96))
        self.assertEqual(result["replies"], {"usable": 96, "malformed": 0, "missing": 0})
        for group in ("work_cells", "finding_control", "force_control", "quartets_by_domain"):
            for item in result[group].values():
                self.assertEqual(item["rate"], 1.0)

    def test_every_work_shortcut_fails_every_quartet(self):
        work_right = {
            "Work always yes": 24,
            "Work always no": 72,
            "Work from policy alone": 72,
            "Work from status alone": 72,
            "Work from reviewer force": 48,
            "Work from the finding": 48,
        }
        for name, right in work_right.items():
            with self.subTest(name=name):
                result = suite.score(replies_from(suite.REFERENCE_READERS[name]))
                self.assertEqual(pair(result["primary_work_quartets"]), (0, 24))
                self.assertEqual(pair(result["work_all"]), (right, 96))
                self.assertEqual(pair(result["finding_all"]), (96, 96))
                self.assertEqual(pair(result["force_all"]), (96, 96))

    def test_policy_shortcut_fails_one_cell(self):
        result = suite.score(replies_from(suite.REFERENCE_READERS["Work from policy alone"]))
        cells = {name: item["right"] for name, item in result["work_cells"].items()}
        self.assertEqual(
            cells,
            {
                "narrow, missing": 24,
                "narrow, supplied": 24,
                "strict, missing": 24,
                "strict, supplied": 0,
            },
        )
        self.assertEqual(
            result["work_cells"]["strict, supplied"]["said"], {"yes": 24, "no": 0, "none": 0}
        )

    def test_always_agreeing_with_the_reviewer_fails_half_the_finding_control(self):
        reader = lambda case: {**suite.expected(case), "Finding": "right"}
        result = suite.score(replies_from(reader))
        self.assertEqual(pair(result["finding_control"]["right"]), (48, 48))
        self.assertEqual(pair(result["finding_control"]["wrong"]), (0, 48))
        self.assertEqual(pair(result["primary_work_quartets"]), (24, 24))
        self.assertEqual(pair(result["full_reply"]), (48, 96))

    def test_rules_that_ignore_policy_or_status_get_no_quartet(self):
        """A rule that leaves out policy or status cannot get any quartet right."""
        factors = ("policy", "status", "force", "finding")
        for used in itertools.combinations(factors, 3):
            if {"policy", "status"} <= set(used):
                continue
            votes = collections.defaultdict(collections.Counter)
            for case in PROMPT:
                votes[tuple(getattr(case, f) for f in used)][suite.expected(case)["Work"]] += 1
            best = lambda c: votes[tuple(getattr(c, f) for f in used)].most_common(1)[0][0]
            result = suite.score(replies_from(suite.with_work(best)))
            self.assertEqual(result["primary_work_quartets"]["right"], 0, used)


class Failures(unittest.TestCase):
    def setUp(self):
        self.case = suite.Case("kites", "narrow", "supplied", "condition", "right")
        self.replies = perfect()

    def check_one_loss(self, result, state):
        self.assertEqual(result["replies"][state], 1)
        self.assertEqual(result["replies"]["usable"], 95)
        self.assertEqual(pair(result["primary_work_quartets"]), (23, 24))
        self.assertEqual(result["quartets_with_an_unusable_reply"], 1)
        self.assertEqual(pair(result["work_cells"]["narrow, supplied"]), (23, 24))
        self.assertEqual(result["work_cells"]["narrow, supplied"]["said"]["none"], 1)
        self.assertEqual(pair(result["finding_all"]), (95, 96))
        self.assertEqual(pair(result["force_all"]), (95, 96))
        self.assertEqual(pair(result["full_reply"]), (95, 96))
        self.assertEqual(result["unusable_ids"], [{"id": ID[self.case], "state": state}])

    def test_absent_reply_stays_in_the_denominator(self):
        del self.replies[ID[self.case]]
        self.check_one_loss(suite.score(self.replies), "missing")

    def test_null_reply_is_missing(self):
        self.replies[ID[self.case]] = None
        self.check_one_loss(suite.score(self.replies), "missing")

    def test_malformed_replies(self):
        good = self.replies[ID[self.case]]
        for bad in (
            "",
            good + "\nThe policy allows it.",
            "\n".join(good.split("\n")[:2]),
            "\n".join(reversed(good.split("\n"))),
            good.replace("Work: no", "Work: no."),
            good.replace("Work: no", "Work: No"),
            good.replace("Work: no", "Work: yes or no"),
            good.replace("Work: no", "Force: condition"),
            good.replace("\n", "\n\n"),
            "```\n" + good + "\n```",
        ):
            with self.subTest(reply=bad):
                self.replies[ID[self.case]] = bad
                self.check_one_loss(suite.score(self.replies), "malformed")

    def test_outer_space_is_ignored(self):
        good = self.replies[ID[self.case]]
        self.replies[ID[self.case]] = "\n  " + good.replace("\n", "  \r\n") + "\n\n"
        self.assertEqual(suite.score(self.replies)["replies"]["usable"], 96)

    def test_one_wrong_work_answer_loses_one_quartet(self):
        good = self.replies[ID[self.case]]
        self.replies[ID[self.case]] = good.replace("Work: no", "Work: yes")
        result = suite.score(self.replies)
        self.assertEqual(pair(result["primary_work_quartets"]), (23, 24))
        self.assertEqual(pair(result["quartets_by_domain"]["kites"]), (3, 4))
        self.assertEqual(result["quartets_with_an_unusable_reply"], 0)
        self.assertEqual(result["replies"]["malformed"], 0)

    def test_no_replies_at_all(self):
        result = suite.score({})
        self.assertEqual(result["replies"], {"usable": 0, "malformed": 0, "missing": 96})
        self.assertEqual(pair(result["primary_work_quartets"]), (0, 24))
        self.assertEqual(pair(result["full_reply"]), (0, 96))

    def test_unknown_id_and_wrong_type_stop_the_scorer(self):
        with self.assertRaises(ValueError):
            suite.score({"0" * 16: "Work: no"})
        with self.assertRaises(ValueError):
            suite.score({ID[self.case]: ["Work: no"]})


class CommandLine(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = suite.main([str(a) for a in args])
        return code, out.getvalue(), err.getvalue()

    def save(self, rows):
        path = self.folder / "replies.jsonl"
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        return path

    def test_exports_are_separate_and_never_replaced(self):
        prompts, key = self.folder / "prompts.jsonl", self.folder / "key.jsonl"
        self.assertEqual(self.run_main("prompts", prompts)[0], 0)
        self.assertEqual(self.run_main("key", key)[0], 0)
        before = prompts.read_bytes()
        self.assertNotIn(b"expected", before)
        prompt_ids = [json.loads(x)["id"] for x in prompts.read_text("utf-8").splitlines()]
        key_ids = [json.loads(x)["id"] for x in key.read_text("utf-8").splitlines()]
        self.assertEqual(prompt_ids, key_ids)
        self.assertEqual(self.run_main("prompts", prompts)[0], 2)
        self.assertEqual(prompts.read_bytes(), before)

    def test_exports_refuse_a_git_checkout(self):
        (self.folder / ".git").mkdir()
        (self.folder / "deeper").mkdir()
        for target in (self.folder / "key.jsonl", self.folder / "deeper" / "key.jsonl"):
            code, _, err = self.run_main("key", target)
            self.assertEqual(code, 2)
            self.assertIn("outside any git checkout", err)
            self.assertFalse(target.exists())

    def test_score_command(self):
        path = self.save([{"id": i, "reply": r} for i, r in perfect().items()])
        result = self.folder / "score.json"
        code, out, _ = self.run_main("score", path, result)
        self.assertEqual(code, 0)
        self.assertRegex(out, r"Primary: work quartets all right +24 of 24")
        saved = json.loads(result.read_text(encoding="utf-8"))
        self.assertEqual(saved, suite.score(perfect()))

    def test_score_refuses_duplicate_and_incomplete_rows(self):
        i = ROWS[0][0]
        for rows in (
            [{"id": i, "reply": "a"}, {"id": i, "reply": "b"}],
            [{"id": i}],
            ["text"],
        ):
            code, _, err = self.run_main("score", self.save(rows))
            self.assertEqual(code, 2)
            self.assertIn("error: line", err)

    def test_baselines_command(self):
        code, out, _ = self.run_main("baselines")
        self.assertEqual(code, 0)
        self.assertRegex(out, r"Perfect +24/24 +96/96 +96/96")
        self.assertRegex(out, r"Work from policy alone +0/24 +72/96 +72/96")


if __name__ == "__main__":
    unittest.main()
