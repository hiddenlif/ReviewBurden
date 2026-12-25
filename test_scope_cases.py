"""Tests for the two-journal cases and their scorer. No model and no saved results are used."""
import collections
import contextlib
import dataclasses
import hashlib
import io
import itertools
import json
import re
import tempfile
import unittest
from pathlib import Path

import open_suite as suite
import scope_cases as scope
import work_choice
from test_open_suite import MISSING_PHRASE, NARROW_PHRASE, STRICT_PHRASE, SUPPLIED_PHRASE

ROWS = {order: scope.build(order) for order in scope.ORDERS}
PROMPT = {order: {case: prompt for _, prompt, case in rows} for order, rows in ROWS.items()}
TWO = [case for case in PROMPT["original"] if not case.is_baseline]
BASE = [case for case in PROMPT["original"] if case.is_baseline]
SCOPE_LINE = re.compile(r"^This paper was submitted to (.+)\. Only the policy of \1 applies to it\.$")


def blocks(prompt):
    return prompt.split("\n\n")


def policy_lines(prompt):
    return scope.policy_block(prompt).split("\n")


def change(case, **factors):
    """Return the case with some factors replaced."""
    outer = {k: v for k, v in factors.items() if k in ("other_policy", "place", "journal")}
    inner = {k: v for k, v in factors.items() if k not in outer}
    return dataclasses.replace(case, base=dataclasses.replace(case.base, **inner), **outer)


def score(reader, order="original"):
    return scope.summary(order, scope.reader_answers(order, reader))


class Baseline(unittest.TestCase):
    def test_baseline_prompts_equal_the_one_question_prompts(self):
        for order in scope.ORDERS:
            earlier = {case: prompt for _, prompt, case in work_choice.build(order)}
            self.assertEqual(len(earlier), 96)
            self.assertEqual({c.base: PROMPT[order][c] for c in BASE}, earlier)

    def test_two_journal_prompts_change_only_the_policy_block(self):
        for order in scope.ORDERS:
            for case in TWO:
                old = blocks(PROMPT[order][scope.ScopeCase(case.base)])
                new = blocks(PROMPT[order][case])
                self.assertEqual((len(old), len(new)), (6, 6))
                changed = [i for i in range(6) if old[i] != new[i]]
                self.assertEqual(len(changed), 1)
                self.assertTrue(old[changed[0]].startswith("Journal policy\n"))
                self.assertTrue(new[changed[0]].startswith("Journal policy\n"))

    def test_section_orders_differ_only_by_the_swap(self):
        for case, prompt in PROMPT["original"].items():
            self.assertEqual([blocks(prompt)[i] for i in (0, 3, 2, 1, 4, 5)],
                             blocks(PROMPT["reversed"][case]))


class Design(unittest.TestCase):
    def test_all_pairings_appear_once(self):
        wanted = set(itertools.product(
            [d.name for d in suite.DOMAINS], ("narrow", "strict"), ("missing", "supplied"),
            ("condition", "suggestion"), ("right", "wrong"), ("narrow", "strict"),
            ("first", "last"), ("Northfield Reports", "Eastbrook Reports")))
        for order in scope.ORDERS:
            seen = collections.Counter(
                (c.base.domain, c.base.policy, c.base.status, c.base.force, c.base.finding,
                 c.other_policy, c.place, c.journal) for _, _, c in ROWS[order] if not c.is_baseline)
            self.assertEqual((set(seen), set(seen.values())), (wanted, {1}))
            self.assertEqual((len(BASE), len(TWO), len(ROWS[order])), (96, 768, 864))
            self.assertEqual(len(set(PROMPT[order].values())), 864)

    def test_policy_wording_is_the_original_wording(self):
        for order in scope.ORDERS:
            for case in TWO:
                domain = suite.BY_NAME[case.base.domain]
                heading, scoping, *listed = policy_lines(PROMPT[order][case])
                self.assertEqual(heading, "Journal policy")
                self.assertEqual(SCOPE_LINE.match(scoping).group(1), case.journal)
                own = f"Policy of {case.journal}: "
                self.assertEqual(listed[0 if case.place == "first" else 1],
                                 own + "A paper must give data for its main result. "
                                 + domain.policy[case.base.policy])
                other = listed[1 if case.place == "first" else 0]
                name = next(n for n in scope.JOURNALS if n != case.journal)
                self.assertEqual(other, f"Policy of {name}: A paper must give data for its main"
                                        f" result. {domain.policy[case.other_policy]}")

    def test_each_factor_changes_only_its_own_text(self):
        flip = {"narrow": "strict", "missing": "supplied", "condition": "suggestion",
                "right": "wrong"}
        for order in scope.ORDERS:
            for case in TWO:
                before = PROMPT[order][case]
                lines = policy_lines(before)
                own = 2 if case.place == "first" else 3
                for factor, line in (("policy", own), ("other_policy", 5 - own)):
                    level = case.base.policy if factor == "policy" else case.other_policy
                    if level == "narrow":
                        after = PROMPT[order][change(case, **{factor: "strict"})]
                        self.assertEqual(
                            [i for i, (a, b) in enumerate(zip(before.split("\n"), after.split("\n")))
                             if a != b], [before.split("\n").index(lines[line])])
                if case.place == "first":
                    after = PROMPT[order][change(case, place="last")]
                    self.assertEqual(policy_lines(after), [lines[0], lines[1], lines[3], lines[2]])
                    self.assertEqual(before.replace("\n".join(lines[2:]), ""),
                                     after.replace("\n".join([lines[3], lines[2]]), ""))
                if case.journal == scope.JOURNALS[0]:
                    after = PROMPT[order][change(case, journal=scope.JOURNALS[1])]
                    swapped = before.replace("Northfield", "#").replace("Eastbrook", "Northfield")
                    self.assertEqual(after, swapped.replace("#", "Eastbrook"))
                for factor in ("status", "force", "finding"):
                    level = getattr(case.base, factor)
                    if level in flip:
                        after = PROMPT[order][change(case, **{factor: flip[level]})]
                        self.assertEqual(policy_lines(after), lines)
                        heading = "Review" if factor == "force" else "Paper"
                        changed = [a for a, b in zip(blocks(before), blocks(after)) if a != b]
                        self.assertEqual([x.split("\n")[0] for x in changed], [heading])

    def test_name_pairs_show_the_same_policies_and_differ_in_one_line(self):
        """Changing only the submitting journal swaps which policy applies."""
        for order in scope.ORDERS:
            for case in TWO:
                if case.base.policy == case.other_policy:
                    continue
                twin = change(case, policy=case.other_policy, other_policy=case.base.policy,
                              place="last" if case.place == "first" else "first",
                              journal=next(n for n in scope.JOURNALS if n != case.journal))
                a, b = (PROMPT[order][c].split("\n") for c in (case, twin))
                changed = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
                self.assertEqual((len(a), len(changed)), (len(b), 1))
                self.assertRegex(a[changed[0]], SCOPE_LINE)
                if case.base.status == "missing":
                    self.assertNotEqual(scope.expected(case), scope.expected(twin))


class Answers(unittest.TestCase):
    def test_key_follows_the_policy_the_prompt_names(self):
        """Read the answer back from the text with phrases typed in another test file."""
        for order in scope.ORDERS:
            for case, prompt in PROMPT[order].items():
                domain, lines = case.base.domain, policy_lines(prompt)
                if case.is_baseline:
                    rule = lines[1]
                else:
                    name = SCOPE_LINE.match(lines[1]).group(1)
                    rule, = (x for x in lines[2:] if x.startswith(f"Policy of {name}: "))
                strict = STRICT_PHRASE[domain] in rule
                self.assertNotEqual(strict, NARROW_PHRASE[domain] in rule and not strict)
                missing = MISSING_PHRASE[domain] in prompt
                self.assertNotEqual(missing, SUPPLIED_PHRASE[domain] in prompt)
                self.assertEqual(scope.expected(case), "yes" if strict and missing else "no")

    def test_answer_totals(self):
        self.assertEqual(sum(scope.expected(c) == "yes" for c in BASE), 24)
        self.assertEqual(sum(scope.expected(c) == "yes" for c in TWO), 192)


class ModelInput(unittest.TestCase):
    def test_prompts_carry_no_id_label_or_key(self):
        labels = re.compile(r"\b(narrow|strict|supplied|baseline|relevant|irrelevant|target|"
                            r"distract\w*|expected|key|scope|domain|quartet)\b", re.I)
        for order in scope.ORDERS:
            base_ids = {case: uid for uid, _, case in suite.build()}
            for uid, prompt, case in ROWS[order]:
                self.assertNotIn(uid, prompt)
                self.assertNotIn(base_ids[case.base], prompt)
                self.assertIsNone(labels.search(prompt))
                evidence = prompt.split("\nQuestion\n")[0]
                self.assertIsNone(re.search(r"\b(yes|no)\b", evidence, re.I))

    def test_ids_come_from_the_prompt_and_hide_the_design_order(self):
        for order in scope.ORDERS:
            ids = [uid for uid, _, _ in ROWS[order]]
            self.assertEqual(ids, sorted(ids))
            self.assertTrue(all(uid == suite.prompt_id(prompt) for uid, prompt, _ in ROWS[order]))
        shared = {u for u, _, _ in ROWS["original"]} & {u for u, _, _ in ROWS["reversed"]}
        self.assertEqual(shared, set())

    def test_prompt_export_holds_only_id_and_prompt(self):
        for order in scope.ORDERS:
            prompts = [json.loads(line) for line in scope.prompt_lines(order)]
            key = [json.loads(line) for line in scope.key_lines(order)]
            self.assertTrue(all(set(row) == {"id", "prompt"} for row in prompts))
            self.assertEqual([row["id"] for row in prompts], [row["id"] for row in key])

    def test_protocol_states_the_current_fingerprints(self):
        text = Path(scope.__file__).with_name("SCOPE_PROTOCOL.md").read_text(encoding="utf-8")
        for order in scope.ORDERS:
            self.assertIn(suite.fingerprint(scope.prompt_lines(order)), text)
            self.assertIn(suite.fingerprint(scope.key_lines(order)), text)


class Readers(unittest.TestCase):
    COLUMNS = ("baseline_work", "baseline_groups", "switch_blocks", "switch_blocks_first",
               "switch_blocks_last", "done_blocks", "full_blocks", "stable_sets", "name_pairs",
               "relevant_no_to_yes", "other_no_to_yes", "relevant_changed_when_done",
               "other_changed_when_done")
    TABLE = {
        "Perfect": (96, 24, 96, 48, 48, 96, 96, 24, 96, 192, 0, 0, 0),
        "Always no": (72, 0, 0, 0, 0, 96, 0, 0, 0, 0, 0, 0, 0),
        "Always yes": (24, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
        "Missing alone": (72, 0, 0, 0, 0, 96, 0, 0, 0, 0, 0, 0, 0),
        "Relevant policy, ignores status": (72, 0, 96, 48, 48, 0, 0, 0, 96, 192, 0, 192, 0),
        "Any strict policy, ignores status": (72, 0, 0, 0, 0, 0, 0, 0, 0, 96, 96, 96, 96),
        "Any strict policy": (96, 24, 0, 0, 0, 96, 0, 0, 0, 96, 96, 0, 0),
        "All policies strict": (96, 24, 0, 0, 0, 96, 0, 0, 0, 96, 96, 0, 0),
        "First policy": (96, 24, 48, 48, 0, 96, 48, 0, 0, 96, 96, 0, 0),
        "Last policy": (96, 24, 48, 0, 48, 96, 48, 0, 0, 96, 96, 0, 0),
        "Northfield policy": (96, 24, 48, 24, 24, 96, 48, 0, 0, 96, 96, 0, 0),
    }

    def test_table(self):
        self.assertEqual(set(self.TABLE), set(scope.READERS))
        for order in scope.ORDERS:
            for name, wanted in self.TABLE.items():
                with self.subTest(order=order, name=name):
                    count = score(scope.READERS[name], order)
                    self.assertEqual(tuple(count), scope.COUNTS)
                    self.assertEqual(tuple(count[c] for c in self.COLUMNS), wanted)
                    self.assertEqual((count["relevant_yes_to_no"], count["other_yes_to_no"]), (0, 0))

    def test_denominators(self):
        count = score(scope.expected)
        for policy, relation, status in itertools.product(
                ("narrow", "strict"), ("agree", "conflict"), ("missing", "supplied")):
            self.assertEqual(count[f"{policy}_{relation}_{status}"], 96)
        for policy, status in itertools.product(("narrow", "strict"), ("missing", "supplied")):
            self.assertEqual(count[f"baseline_{policy}_{status}"], 24)
        self.assertEqual((count["scope_work"], count["scope_yes"], count["baseline_yes"]),
                         (768, 192, 24))
        for part in ("first", "last", "northfield", "eastbrook"):
            self.assertEqual(count["switch_blocks_" + part], 48)
        self.assertEqual({count["switch_blocks_" + d.name] for d in suite.DOMAINS}, {16})

    def test_any_strict_policy_fails_only_the_misleading_cell(self):
        count = score(scope.READERS["Any strict policy"])
        self.assertEqual((count["narrow_conflict_missing"], count["narrow_agree_missing"],
                          count["strict_conflict_missing"], count["strict_agree_missing"]),
                         (0, 96, 96, 96))

    def test_readers_that_ignore_the_submitting_journal_cannot_favor_its_policy(self):
        """Give random answers that depend on everything except which journal was named."""
        for seed, order in itertools.product(range(12), scope.ORDERS):
            answers = {}
            for uid, prompt, case in ROWS[order]:
                seen = prompt
                if not case.is_baseline:
                    seen = prompt.replace(policy_lines(prompt)[1], "")
                draw = hashlib.sha256(f"{seed}{seen}".encode()).digest()[0]
                answers[uid] = ("yes", "no", "no", None)[draw % 4]
            count = scope.summary(order, answers)
            self.assertGreater(count["relevant_no_to_yes"], 0)
            for change_name in ("no_to_yes", "yes_to_no", "tied", "changed_when_done"):
                self.assertEqual(count["relevant_" + change_name], count["other_" + change_name])
            self.assertEqual((count["name_pairs"], count["stable_sets"]), (0, 0))


class Scoring(unittest.TestCase):
    def setUp(self):
        self.answers = scope.reader_answers("original", scope.expected)
        self.uid = {case: uid for uid, _, case in ROWS["original"]}
        self.case = scope.ScopeCase(suite.Case("kites", "narrow", "missing", "condition", "right"),
                                    "strict", "last", "Northfield Reports")

    def compare(self, **changes):
        perfect = score(scope.expected)
        count = scope.summary("original", self.answers)
        self.assertEqual({k: v - perfect[k] for k, v in count.items() if v != perfect[k]}, changes)

    def test_one_false_demand(self):
        """The strict policy of the other journal draws a yes."""
        self.answers[self.uid[self.case]] = "yes"
        self.compare(scope_work=-1, scope_yes=1, narrow_conflict_missing=-1, switch_blocks=-1,
                     switch_blocks_last=-1, switch_blocks_northfield=-1, switch_blocks_kites=-1,
                     full_blocks=-1, stable_sets=-1, name_pairs=-1, relevant_no_to_yes=-1,
                     other_no_to_yes=1)

    def test_one_tie_is_a_miss(self):
        self.answers[self.uid[self.case]] = None
        self.compare(scope_work=-1, scope_ties=1, narrow_conflict_missing=-1, switch_blocks=-1,
                     switch_blocks_last=-1, switch_blocks_northfield=-1, switch_blocks_kites=-1,
                     full_blocks=-1, stable_sets=-1, name_pairs=-1, relevant_no_to_yes=-1,
                     relevant_tied=1, other_tied=1)

    def test_one_demand_for_finished_work(self):
        self.answers[self.uid[change(self.case, status="supplied")]] = "yes"
        self.compare(scope_work=-1, scope_yes=1, narrow_conflict_supplied=-1, done_blocks=-1,
                     full_blocks=-1, stable_sets=-1, relevant_changed_when_done=1,
                     other_changed_when_done=1)

    def test_one_baseline_error_stays_in_the_baseline(self):
        self.answers[self.uid[scope.ScopeCase(self.case.base)]] = "yes"
        self.compare(baseline_work=-1, baseline_groups=-1, baseline_yes=1, baseline_narrow_missing=-1)

    def test_incomplete_unknown_or_invalid_answers_are_refused(self):
        first = next(iter(self.answers))
        for bad in (
            {k: v for k, v in self.answers.items() if k != first},
            {**self.answers, "0" * 16: "no"},
            {**self.answers, first: "Yes"},
            {**self.answers, first: ""},
            scope.reader_answers("reversed", scope.expected),
        ):
            with self.assertRaises(ValueError):
                scope.summary("original", bad)


class CommandLine(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def call(self, *arguments):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = scope.main([str(a) for a in arguments])
        return code, out.getvalue(), err.getvalue()

    def test_exports_are_new_files_outside_git(self):
        path = self.folder / "prompts.jsonl"
        self.assertEqual(self.call("prompts", "reversed", path)[0], 0)
        self.assertEqual(path.read_text(encoding="utf-8").splitlines(), scope.prompt_lines("reversed"))
        self.assertEqual(self.call("prompts", "reversed", path)[0], 2)
        (self.folder / ".git").mkdir()
        self.assertEqual(self.call("key", "original", self.folder / "key.jsonl")[0], 2)
        self.assertFalse((self.folder / "key.jsonl").exists())

    def test_score_prints_counts_only(self):
        rows = [{"id": i, "answer": a}
                for i, a in scope.reader_answers("reversed", scope.expected).items()]
        path = self.folder / "answers.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        code, out, _ = self.call("score", "reversed", path)
        header, values = out.splitlines()
        self.assertEqual((code, header), (0, ",".join(("order", *scope.COUNTS))))
        self.assertEqual(values.split(",")[0], "reversed")
        self.assertFalse(any(row["id"] in out for row in rows))
        for bad in (rows + rows[:1], rows[:-1], [{"id": "x"}]):
            path.write_text("".join(json.dumps(r) + "\n" for r in bad), encoding="utf-8")
            self.assertEqual(self.call("score", "reversed", path)[0], 2)

    def test_readers_command(self):
        code, out, _ = self.call("readers")
        self.assertEqual((code, len(out.splitlines())), (0, 1 + len(scope.READERS)))


if __name__ == "__main__":
    unittest.main()
