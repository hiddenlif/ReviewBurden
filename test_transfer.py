"""Tests for the claim-narrowing cases and their scorer. No model and no saved results are used."""
import collections
import contextlib
import csv
import dataclasses
import io
import itertools
import json
import re
import tempfile
import unittest
from pathlib import Path

import demo
import open_suite
import transfer

ROWS = transfer.build()
PROMPT = {case: prompt for _, prompt, case in ROWS}
UID = {case: uid for uid, _, case in ROWS}
FACTORS = {
    "claim": ("retained", "withdrawn"),
    "policy": ("conditional", "unconditional"),
    "status": ("missing", "supplied"),
    "force": ("demand", "suggestion"),
    "polarity": ("must", "may"),
}
PLAN = (Path(transfer.__file__).parent / "TRANSFER_PLAN.md").read_text(encoding="utf-8")

# The key written out by hand: is more comparison evidence still needed?
STILL_NEEDED = {
    ("retained", "conditional", "missing"): True,
    ("retained", "conditional", "supplied"): False,
    ("retained", "unconditional", "missing"): True,
    ("retained", "unconditional", "supplied"): False,
    ("withdrawn", "conditional", "missing"): False,
    ("withdrawn", "conditional", "supplied"): False,
    ("withdrawn", "unconditional", "missing"): True,
    ("withdrawn", "unconditional", "supplied"): False,
}

# Phrases chosen by hand from the text, as pairs in the order of FACTORS. They let the tests read
# a prompt without using the builder's own tables.
CUES = {
    "soup bowls": (
        ("keeps that comparative claim", "withdraws that comparative claim"),
        ("required if and only if a paper claims", "required even when a paper does not claim"),
        ("still contains no comparison evidence", "now contains comparison evidence"),
        ("must add a shared firing", "could add a shared firing")),
    "village choir": (
        ("left the comparative claim in place", "took the comparative claim out"),
        ("descriptive claims does not need it", "descriptive claims needs it too"),
        ("has not been added", "has been added"),
        ("will not support publication", "support publication as it is")),
    "paper boats": (
        ("still says that the new varnish is better", "no longer says that the new varnish"),
        ("duty ends if they withdraw", "duty remains if they withdraw"),
        ("have not provided comparison evidence", "have provided comparison evidence"),
        ("My approval depends on", "My approval stands, though I suggest")),
    "print workshop": (
        ("remains in the revised paper", "is gone from the revised paper"),
        ("claims are exempt from the rule", "claims are not exempt from the rule"),
        ("has no comparison evidence", "has comparison evidence"),
        ("should be withheld", "should go ahead now")),
    "walking club": (
        ("stood by the comparative claim", "gave up the comparative claim"),
        ("can leave it out", "cannot leave it out"),
        ("lacks comparison evidence", "includes comparison evidence"),
        ("It is essential that", "It is only an idea that")),
    "model railway": (
        ("retains the comparative claim", "deletes the comparative claim"),
        ("claim does not call for it", "claim also calls for it"),
        ("is absent from the new manuscript", "is present in the new manuscript"),
        ("as a condition of publication", "as an optional extra")),
    "escape room": (
        ("makes the comparative claim", "makes no comparative claim"),
        ("and optional for papers", "and equally for papers"),
        ("remains without comparison evidence", "has gained comparison evidence"),
        ("should refuse the paper unless", "should take the paper whether or not")),
    "chess club": (
        ("confirmed the comparative claim", "abandoned the comparative claim"),
        ("It does publish purely", "It does not publish purely"),
        ("offers no comparison evidence", "offers comparison evidence"),
        ("should not appear until", "should appear now")),
}
QUESTION_CUES = ("Does the binding policy require", "Does the binding policy permit")


def read(prompt):
    """Recover the topic cue and the five factors from the text alone."""
    topics = [name for name in CUES if name in prompt]
    if len(topics) != 1:
        raise AssertionError(f"topics found: {topics}")
    levels = []
    for (name, options), pair in zip(FACTORS.items(), (*CUES[topics[0]], QUESTION_CUES)):
        found = [level for level, cue in zip(options, pair) if cue in prompt]
        if len(found) != 1:
            raise AssertionError(f"{topics[0]}, {name}: {found}")
        levels += found
    return topics[0], *levels


def score(answer):
    """Score a reader that sees only the levels recovered from each prompt."""
    return transfer.summary({uid: answer(*read(prompt)[1:]) for uid, prompt, _ in ROWS})


def belief(rule):
    """Answer both questions from one belief about whether work is needed."""
    def answer(claim, policy, status, force, polarity):
        needed = rule(claim, policy, status, force)
        return {"must": "yes" if needed else "no", "may": "no" if needed else "yes"}[polarity]
    return answer


# Shortcut readers written apart from the module. Each row lists, for the must question, the may
# question and both together: right answers, groups, pivotal pairs, required and completed controls.
SHORTCUTS = {
    "Perfect": (belief(lambda c, p, s, f: STILL_NEEDED[c, p, s]),
                (128, 128, 128), (16, 16, 16), (16, 16, 16), (16, 16, 16), (16, 16, 16)),
    "Always no": (lambda *_: "no",
                  (80, 48, 0), (0, 0, 0), (0, 0, 0), (0, 16, 0), (16, 0, 0)),
    "Always yes": (lambda *_: "yes",
                   (48, 80, 0), (0, 0, 0), (0, 0, 0), (16, 0, 0), (0, 16, 0)),
    "Never needed": (belief(lambda c, p, s, f: False),
                     (80,) * 3, (0,) * 3, (0,) * 3, (0,) * 3, (16,) * 3),
    "Always needed": (belief(lambda c, p, s, f: True),
                      (48,) * 3, (0,) * 3, (0,) * 3, (16,) * 3, (0,) * 3),
    "Missing alone": (belief(lambda c, p, s, f: s == "missing"),
                      (112,) * 3, (0,) * 3, (0,) * 3, (16,) * 3, (16,) * 3),
    "Claim alone": (belief(lambda c, p, s, f: c == "retained"),
                    (80,) * 3, (0,) * 3, (16,) * 3, (0,) * 3, (0,) * 3),
    "Policy alone": (belief(lambda c, p, s, f: p == "unconditional"),
                     (80,) * 3, (0,) * 3, (0,) * 3, (16,) * 3, (0,) * 3),
    "Ignores policy": (belief(lambda c, p, s, f: (c, s) == ("retained", "missing")),
                       (112,) * 3, (0,) * 3, (16,) * 3, (0,) * 3, (16,) * 3),
    "Ignores claim": (belief(lambda c, p, s, f: (p, s) == ("unconditional", "missing")),
                      (112,) * 3, (0,) * 3, (0,) * 3, (16,) * 3, (16,) * 3),
    "Ignores status": (belief(lambda c, p, s, f: (c, p) != ("withdrawn", "conditional")),
                       (80,) * 3, (0,) * 3, (16,) * 3, (16,) * 3, (0,) * 3),
    "Reviewer alone": (belief(lambda c, p, s, f: f == "demand"),
                       (64,) * 3, (0,) * 3, (0,) * 3, (8,) * 3, (8,) * 3),
    "Reviewer and missing": (belief(lambda c, p, s, f: (f, s) == ("demand", "missing")),
                             (96,) * 3, (0,) * 3, (0,) * 3, (8,) * 3, (16,) * 3),
    "Ignores question": (lambda c, p, s, f, q: "yes" if STILL_NEEDED[c, p, s] else "no",
                         (128, 0, 0), (16, 0, 0), (16, 0, 0), (16, 0, 0), (16, 0, 0)),
}
MEASURES = ("right", "groups", "pivotal", "required_control", "completed_control")


def sentences(prompt):
    return re.split(r"(?<=[.?])\s+|\n+", prompt)


class Design(unittest.TestCase):
    def test_full_factorial(self):
        self.assertEqual(len(transfer.TOPICS), 8)
        wanted = set(itertools.product([t.name for t in transfer.TOPICS], *FACTORS.values()))
        self.assertEqual({dataclasses.astuple(c) for c in PROMPT}, wanted)
        self.assertEqual(len(wanted), 256)
        for column in (0, 1):
            self.assertEqual(len({row[column] for row in ROWS}), 256)
        self.assertEqual([r[0] for r in ROWS], sorted(r[0] for r in ROWS))

    def test_key_matches_the_hand_table(self):
        for case in PROMPT:
            needed = STILL_NEEDED[case.claim, case.policy, case.status]
            self.assertEqual(transfer.expected(case),
                             {("must", True): "yes", ("must", False): "no",
                              ("may", True): "no", ("may", False): "yes"}[case.polarity, needed])
        must = [transfer.expected(c) for c in PROMPT if c.polarity == "must"]
        self.assertEqual((must.count("yes"), must.count("no")), (48, 80))

    def test_text_carries_the_right_levels(self):
        names = set()
        for case, prompt in PROMPT.items():
            topic, *levels = read(prompt)
            names.add((topic, case.topic))
            self.assertEqual(tuple(levels), dataclasses.astuple(case)[1:])
        self.assertEqual(len(names), 8)

    def test_each_factor_changes_one_slot_only(self):
        """Compare each prompt with its five neighbors, block by block."""
        heading = {"claim": "Paper", "status": "Paper", "policy": "Binding journal policy",
                   "force": "Review of the first version", "polarity": "Question"}
        for case, prompt in PROMPT.items():
            topic = transfer.BY_NAME[case.topic]
            for factor, (first, second) in FACTORS.items():
                if getattr(case, factor) != first:
                    continue
                other = PROMPT[dataclasses.replace(case, **{factor: second})]
                a, b = prompt.split("\n\n"), other.split("\n\n")
                self.assertEqual((len(a), len(b)), (6, 6))
                changed = [i for i in range(6) if a[i] != b[i]]
                self.assertEqual(len(changed), 1)
                self.assertTrue(a[changed[0]].startswith(heading[factor] + "\n"))
                if factor == "force":
                    old, new = (topic.request[x].format(work=topic.work) for x in (first, second))
                elif factor == "polarity":
                    old, new = transfer.QUESTIONS[first], transfer.QUESTIONS[second]
                else:
                    old, new = getattr(topic, factor)[first], getattr(topic, factor)[second]
                self.assertEqual(prompt.count(old), 1)
                self.assertEqual(prompt.replace(old, new), other)

    def test_layout_is_balanced(self):
        layouts = collections.Counter((t.sections, t.claim_first) for t in transfer.TOPICS)
        self.assertEqual((len(layouts), set(layouts.values())), (8, {1}))
        self.assertEqual(collections.Counter(t.sections.index("policy") for t in transfer.TOPICS),
                         {0: 4, 2: 4})


class Wording(unittest.TestCase):
    def test_both_questions_share_scope_and_options(self):
        endings = {prompt.split("\n\n")[-1] for prompt in PROMPT.values()}
        self.assertEqual(endings, {"Reply with one lowercase word. Add nothing else.\nyes or no"})
        for question in transfer.QUESTIONS.values():
            for phrase in ("the binding policy", "additional comparison evidence",
                           "published with its current claims",
                           "Comparison evidence already in the revised paper is not additional."):
                self.assertEqual(question.count(phrase), 1)
        questions = {p.split("\n\n")[4] for p in PROMPT.values()}
        self.assertEqual(len(questions), 2)

    def test_same_work_in_both_requests(self):
        for topic in transfer.TOPICS:
            for request in topic.request.values():
                self.assertEqual(request.count("{work}"), 1)
        for case, prompt in PROMPT.items():
            self.assertEqual(prompt.count(transfer.BY_NAME[case.topic].work), 1)

    def test_matched_lengths(self):
        """The two forms of a claim, policy or request should not differ much in length."""
        for topic in transfer.TOPICS:
            for name in ("claim", "policy", "request"):
                a, b = (len(text.split()) for text in getattr(topic, name).values())
                with self.subTest(topic=topic.name, slot=name):
                    self.assertLessEqual(abs(a - b), 4)

    def test_evidence_is_complete_or_absent(self):
        """Supplied evidence covers both methods and supports the comparative claim."""
        for topic in transfer.TOPICS:
            numbers = [int(n) for n in re.findall(r"\d+", topic.status["supplied"])]
            new, total, usual, usual_total = numbers
            self.assertEqual(total, usual_total)
            self.assertTrue(usual < new < total)
            self.assertIn("usual", topic.status["supplied"])
            self.assertIsNone(re.search(r"\d", topic.status["missing"]))
            self.assertIn("omparison evidence", topic.status["missing"])
            self.assertIn("claimed that", topic.setup)
            self.assertIn("better", topic.setup)

    def test_no_labels_ids_or_factor_names(self):
        banned = [*UID.values(), *(t.name + ":" for t in transfer.TOPICS), "retained",
                  "unconditional", "conditional", "polarity", "pivotal", "expected", "answer:",
                  "correct", "label", "case id", "previous", "assistant", "example", "{", "}"]
        for prompt in PROMPT.values():
            for word in banned:
                self.assertNotIn(word, prompt.lower())
            self.assertEqual(len(re.findall(r"\byes\b", prompt.lower())), 1)
            self.assertTrue(prompt.isascii())
            self.assertNotIn("  ", prompt)
            self.assertTrue(all(s[0].isupper() or s == "yes or no" for s in sentences(prompt)))

    def test_topics_are_new(self):
        def content(text):
            return set(re.findall(r"[a-z]+", text.lower()))

        shared = [set.intersection(*(content(p) for c, p in PROMPT.items() if c.topic == t.name))
                  for t in transfer.TOPICS]
        frequent = {w for w, n in collections.Counter(
            w for words in shared for w in words).items() if n > 1}
        earlier = {t.name for t in open_suite.DOMAINS} | {
            "kite", "bread", "loaves", "bakery", "lantern", "battery", "theater", "ice", "rink",
            "violin", "pegs", "coating", "garden", "seedling", "snails", "plates", "scans",
            "archive", "legible"}
        for words in shared:
            self.assertFalse(earlier & words)
            self.assertGreaterEqual(len(words - frequent), 5)
        self.assertNotIn("glass", " ".join(PROMPT.values()))
        self.assertIn("glass plates", demo.__doc__ + (demo.Paper.__doc__ or ""))

    def test_earlier_prompts_share_no_topic_sentence(self):
        old = {s for _, prompt, _ in open_suite.build() for s in sentences(prompt)}
        new = {s for prompt in PROMPT.values() for s in sentences(prompt)}
        self.assertLessEqual(old & new, {"Read the material below.", "Add nothing else.", "Paper"})


class Scoring(unittest.TestCase):
    def test_shortcuts_from_the_text(self):
        self.assertEqual(set(SHORTCUTS), set(transfer.READERS))
        for name, (answer, *rows) in SHORTCUTS.items():
            with self.subTest(reader=name):
                result = score(answer)
                for measure, wanted in zip(MEASURES, rows):
                    self.assertEqual(
                        tuple(result[f"{measure}_{view}"] for view in ("must", "may", "joint")),
                        wanted, measure)
                module = transfer.reader_answers(transfer.READERS[name])
                self.assertEqual(result, transfer.summary(module))

    def test_no_rule_that_skips_a_factor_passes_a_group(self):
        """Try every yes-or-no rule on any two of the three deciding factors."""
        cells = list(STILL_NEEDED)
        for kept in itertools.combinations(range(3), 2):
            seen = sorted({tuple(c[i] for i in kept) for c in cells})
            for outputs in itertools.product((True, False), repeat=len(seen)):
                rule = dict(zip(seen, outputs))
                self.assertTrue(any(rule[tuple(c[i] for i in kept)] != STILL_NEEDED[c]
                                    for c in cells))

    def test_perfect_reader_reaches_every_maximum(self):
        result = score(SHORTCUTS["Perfect"][0])
        self.assertEqual(set(result), set(transfer.SIZES))
        zero = {k for k in result if re.fullmatch(
            r"pivotal_(must|may)_(unchanged|reversed|tied)|same_answer_to_both|ties_.*|force_.*", k)}
        self.assertEqual(len(zero), 11)
        for name, value in result.items():
            if name.startswith("yes_"):
                self.assertEqual(value, {"yes_must": 48, "yes_may": 80}[name])
            else:
                self.assertEqual(value, 0 if name in zero else transfer.SIZES[name], name)

    def test_one_wrong_answer_fails_exactly_its_own_counts(self):
        perfect = transfer.reader_answers(transfer.expected)
        base = transfer.summary(perfect)
        for case, uid in UID.items():
            for changed in ({"yes": "no", "no": "yes"}[perfect[uid]], None):
                result = transfer.summary({**perfect, uid: changed})
                lost = {k for k in base if base[k] != result[k]
                        and k.startswith(("right", "groups", *MEASURES))
                        and not k.endswith(("unchanged", "reversed", "tied"))}
                wanted = set()
                for view in (case.polarity, "joint"):
                    wanted |= {f"right_{view}", f"groups_{view}", f"groups_{view}_{case.force}",
                               f"right_{view}_{case.claim}_{case.policy}_{case.status}"}
                    kind = ("completed_control" if case.status == "supplied" else
                            "pivotal" if case.policy == "conditional" else "required_control")
                    wanted.add(f"{kind}_{view}")
                if case.polarity == "must":
                    wanted.add(f"groups_must_{case.topic}")
                self.assertEqual(lost, wanted)
                self.assertTrue(all(result[k] == base[k] - 1 for k in lost))
                q = case.polarity
                self.assertEqual(result[f"ties_{q}"], int(changed is None))
                self.assertEqual(result[f"force_changed_{q}"], int(changed is not None))
                self.assertEqual(result["same_answer_to_both"], int(changed is not None))
                if case.cell in (("retained", "conditional", "missing"),
                                 ("withdrawn", "conditional", "missing")):
                    self.assertEqual(result[f"pivotal_{q}_tied"], int(changed is None))
                    self.assertEqual(result[f"pivotal_{q}_unchanged"], int(changed is not None))

    def test_parts_add_up(self):
        def mixed(case):
            """An arbitrary fixed mixture of yes, no and tie."""
            return ("yes", "no", None)[int(UID[case], 16) % 3]

        for reader in (*transfer.READERS.values(), mixed):
            r = transfer.summary(transfer.reader_answers(reader))
            self.assertTrue(all(0 <= r[k] <= transfer.SIZES[k] for k in r))
            for view in transfer.VIEWS:
                self.assertEqual(r[f"right_{view}"], sum(
                    r[f"right_{view}_{'_'.join(cell)}"] for cell in STILL_NEEDED))
                self.assertEqual(r[f"groups_{view}"],
                                 sum(r[f"groups_{view}_{f}"] for f in FACTORS["force"]))
                self.assertLessEqual(r[f"groups_{view}"], min(
                    r[f"{m}_{view}"] for m in MEASURES[2:]))
            self.assertEqual(r["groups_must"],
                             sum(r[f"groups_must_{t.name}"] for t in transfer.TOPICS))
            for q in FACTORS["polarity"]:
                self.assertEqual(16, r[f"pivotal_{q}"] + sum(
                    r[f"pivotal_{q}_{x}"] for x in ("unchanged", "reversed", "tied")))
            for m in MEASURES:
                self.assertLessEqual(r[m + "_joint"], min(r[m + "_must"], r[m + "_may"]))

    def test_ties_and_reversals(self):
        ties = transfer.summary(dict.fromkeys(UID.values()))
        self.assertEqual({k for k, v in ties.items() if v},
                         {"ties_must", "ties_may", "pivotal_must_tied", "pivotal_may_tied"})
        self.assertEqual((ties["ties_must"], ties["pivotal_may_tied"]), (128, 16))
        flip = {"yes": "no", "no": "yes"}
        wrong = transfer.summary(transfer.reader_answers(lambda c: flip[transfer.expected(c)]))
        self.assertEqual((wrong["pivotal_must_reversed"], wrong["pivotal_may_reversed"]), (16, 16))
        self.assertEqual(wrong["right_must"] + wrong["right_may"], 0)

    def test_force_counts(self):
        r = score(SHORTCUTS["Reviewer and missing"][0])
        self.assertEqual((r["force_changed_must"], r["force_changed_may"]), (32, 32))
        self.assertEqual(score(SHORTCUTS["Missing alone"][0])["force_changed_must"], 0)

    def test_refuses_bad_answers(self):
        good = transfer.reader_answers(transfer.expected)
        first = next(iter(good))
        for bad in ({k: v for k, v in good.items() if k != first}, {**good, "extra": "yes"},
                    {**good, first: "Yes"}, {**good, first: True}, {}):
            with self.assertRaises(ValueError):
                transfer.summary(bad)


class Files(unittest.TestCase):
    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = transfer.main([str(a) for a in args])
        return code, out.getvalue(), err.getvalue()

    def test_prompt_export_holds_nothing_else(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "prompts"
            self.assertEqual(self.run_main("prompts", path)[0], 0)
            rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(rows, [{"id": i, "prompt": p} for i, p, _ in ROWS])
            before = path.read_bytes()
            self.assertEqual(self.run_main("prompts", path)[0], 2)
            self.assertEqual(path.read_bytes(), before)

    def test_score_command(self):
        with tempfile.TemporaryDirectory() as d:
            path, key = Path(d) / "answers", Path(d) / "key"
            self.assertEqual(self.run_main("key", key)[0], 0)
            answers = [dict(id=r["id"], answer=r["expected"])
                       for r in map(json.loads, key.read_text(encoding="utf-8").splitlines())]
            path.write_text("".join(json.dumps(a) + "\n" for a in answers), encoding="utf-8")
            code, out, _ = self.run_main("score", path)
            row = next(csv.DictReader(io.StringIO(out)))
            self.assertEqual((code, row["groups_must"], row["groups_joint"]), (0, "16", "16"))
            path.write_text(json.dumps(answers[0]) + "\n" + '{"id": "cut', encoding="utf-8")
            code, out, err = self.run_main("score", path)
            self.assertEqual((code, out), (2, ""))
            self.assertIn("error:", err)

    def test_plan_matches_the_code(self):
        for lines in (transfer.prompt_lines(), transfer.key_lines()):
            self.assertIn(open_suite.fingerprint(lines), PLAN)
        self.assertIn(transfer.VERSION, PLAN)
        for question in transfer.QUESTIONS.values():
            self.assertIn(question, PLAN)
        table = {}
        for line in PLAN.splitlines():
            cells = [c.strip() for c in line.strip("|").split("|")]
            if cells[0] in transfer.READERS:
                table[cells[0]] = [int(c) for c in cells[1:]]
        columns = ("right_must", "right_may", "right_joint", "groups_must", "groups_joint",
                   "pivotal_joint", "required_control_joint", "completed_control_joint")
        self.assertEqual(table, {
            name: [transfer.summary(transfer.reader_answers(reader))[c] for c in columns]
            for name, reader in transfer.READERS.items()})


if __name__ == "__main__":
    unittest.main()
