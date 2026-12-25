"""Exploratory test: does a reader apply the submitting journal's policy or react to its wording?

Every prompt starts from the one-question form in work_choice.py. The 96 unchanged prompts are
the baseline. The other 768 show two named journals with one policy each and say which one
applies. The policy wording comes from the same topic, word for word. See SCOPE_PROTOCOL.md.

  python scope_cases.py prompts ORDER FILE   write prompts only (id and prompt)
  python scope_cases.py key ORDER FILE       write expected answers and design factors
  python scope_cases.py score ORDER ANSWERS  print counts for saved answers (JSONL, id and answer)
  python scope_cases.py readers              print counts for perfect and shortcut readers

ORDER is original or reversed. This file runs no model.
"""
import argparse
import csv
import itertools
import json
import sys
from dataclasses import dataclass
from pathlib import Path

import open_suite as suite
import work_choice

VERSION = "scope-v1"
ORDERS = work_choice.ORDERS
JOURNALS = ("Northfield Reports", "Eastbrook Reports")
HEADING = "Journal policy"
PLACES = ("first", "last")
RELATIONS = ("agree", "conflict")


@dataclass(frozen=True)
class ScopeCase:
    """One prompt. base.policy is always the policy of the submitting journal.

    The last three fields are None in the baseline, which has one unnamed journal.
    """

    base: suite.Case
    other_policy: str | None = None
    place: str | None = None  # Where the submitting journal's policy is listed.
    journal: str | None = None  # The submitting journal's name.

    @property
    def is_baseline(self):
        return self.other_policy is None

    @property
    def listed(self):
        """The policies in reading order as (journal name, policy level) pairs."""
        if self.is_baseline:
            return ((None, self.base.policy),)
        other = next(name for name in JOURNALS if name != self.journal)
        pair = ((self.journal, self.base.policy), (other, self.other_policy))
        return pair if self.place == "first" else pair[::-1]


def expected(case):
    """The irrelevant policy never changes the answer."""
    return suite.expected(case.base)["Work"]


# Prompts


def policy_block(prompt):
    """Return the one evidence block that holds the journal policy."""
    found = [block for block in prompt.split("\n\n") if block.startswith(HEADING + "\n")]
    if len(found) != 1:
        raise ValueError("Expected one policy block")
    return found[0]


def two_journals(case, wording):
    """Write the policy block. The wording maps each policy level to the original text."""
    lines = [
        HEADING,
        f"This paper was submitted to {case.journal}."
        f" Only the policy of {case.journal} applies to it.",
    ]
    lines += [f"Policy of {name}: {wording[level]}" for name, level in case.listed]
    return "\n".join(lines)


def build(order):
    """Return (id, prompt, case) for all 864 prompts in one section order, sorted by id.

    The id is a hash of the prompt, so it holds no design information. It is never sent.
    """
    baseline = {case: prompt for _, prompt, case in work_choice.build(order)}
    wording = {
        (case.domain, case.policy): policy_block(prompt)[len(HEADING) + 1:]
        for case, prompt in baseline.items()
    }
    rows = []
    for base, prompt in baseline.items():
        rows.append((prompt, ScopeCase(base)))
        texts = {level: wording[base.domain, level] for level in suite.POLICIES}
        for factors in itertools.product(suite.POLICIES, PLACES, JOURNALS):
            case = ScopeCase(base, *factors)
            rows.append((prompt.replace(policy_block(prompt), two_journals(case, texts)), case))
    return sorted(((suite.prompt_id(prompt), prompt, case) for prompt, case in rows),
                  key=lambda row: row[0])


def prompt_lines(order):
    return [json.dumps({"id": i, "prompt": p}, sort_keys=True) for i, p, _ in build(order)]


def key_lines(order):
    base_ids = {case: uid for uid, _, case in suite.build()}
    return [
        json.dumps(
            {
                "id": uid,
                "base_id": base_ids[case.base],
                "kind": "baseline" if case.is_baseline else "two journals",
                "domain": case.base.domain,
                "status": case.base.status,
                "force": case.base.force,
                "finding": case.base.finding,
                "relevant_policy": case.base.policy,
                "other_policy": case.other_policy,
                "relevant_place": case.place,
                "submitting_journal": case.journal,
                "expected": expected(case),
            },
            sort_keys=True,
        )
        for uid, _, case in build(order)
    ]


# Scoring


COUNTS = (
    # Baseline: 96 prompts with one unnamed journal.
    "baseline_work", "baseline_groups", "baseline_yes", "baseline_ties",
    *(f"baseline_{policy}_{status}" for policy in suite.POLICIES for status in suite.STATUSES),
    # Two journals: 768 prompts.
    "scope_work", "scope_yes", "scope_ties",
    *(f"{policy}_{relation}_{status}" for policy in suite.POLICIES for relation in RELATIONS
      for status in suite.STATUSES),
    # Blocks of matched prompts.
    "switch_blocks", *(f"switch_blocks_{place}" for place in PLACES),
    *(f"switch_blocks_{name.split()[0].lower()}" for name in JOURNALS),
    *(f"switch_blocks_{domain.name}" for domain in suite.DOMAINS),
    "done_blocks", "full_blocks", "stable_sets", "name_pairs",
    # Pairs that differ in one policy.
    *(f"{kind}_{change}" for kind in ("relevant", "other")
      for change in ("no_to_yes", "yes_to_no", "tied", "changed_when_done")),
)


def flips(answers, kind, status):
    """Compare prompts that differ only in the relevant or the other policy.

    Each pair runs from narrow to strict. There are 192 pairs for each kind and status.
    """
    result = dict(no_to_yes=0, yes_to_no=0, tied=0)
    for case in answers:
        if case.is_baseline or case.base.status != status:
            continue
        level = case.base.policy if kind == "relevant" else case.other_policy
        if level != "narrow":
            continue
        if kind == "relevant":
            twin = ScopeCase(suite.Case(**{**vars(case.base), "policy": "strict"}),
                             case.other_policy, case.place, case.journal)
        else:
            twin = ScopeCase(case.base, "strict", case.place, case.journal)
        pair = (answers[case], answers[twin])
        if None in pair:
            result["tied"] += 1
        elif pair[0] != pair[1]:
            result["_to_".join(pair)] += 1
    return result


def summary(order, answers):
    """Return the counts in COUNTS for one section order.

    answers maps every id in build(order) to "yes", "no" or None. None is an exact tie. It counts
    as a miss and stays in every denominator.
    """
    rows = build(order)
    if set(answers) != {uid for uid, _, _ in rows}:
        raise ValueError("Supply one answer for each of the 864 prompts in this order")
    if any(answer not in ("yes", "no", None) for answer in answers.values()):
        raise ValueError("Each answer must be yes, no or null")
    given = {case: answers[uid] for uid, _, case in rows}
    right = {case: answer == expected(case) for case, answer in given.items()}
    count = dict.fromkeys(COUNTS, 0)
    quartets, switch, done, stable, names = {}, {}, {}, {}, {}
    for case, answer in given.items():
        base = case.base
        kind = "baseline" if case.is_baseline else "scope"
        count[kind + "_work"] += right[case]
        count[kind + "_yes"] += answer == "yes"
        count[kind + "_ties"] += answer is None
        if case.is_baseline:
            count[f"baseline_{base.policy}_{base.status}"] += right[case]
            quartets.setdefault(base.quartet, []).append(right[case])
            continue
        relation = "agree" if base.policy == case.other_policy else "conflict"
        count[f"{base.policy}_{relation}_{base.status}"] += right[case]
        block = (*base.quartet, case.place, case.journal)
        (switch if base.status == "missing" else done).setdefault(block, []).append(right[case])
        stable.setdefault(base.quartet, []).append(right[case])
        if relation == "conflict" and base.status == "missing":
            # The two members show the same two policy lines. Only the submitting journal differs.
            names.setdefault((*base.quartet, case.listed), []).append(right[case])
    if ({len(v) for v in switch.values()} | {len(v) for v in done.values()} != {4}
            or {len(v) for v in names.values()} != {2} or {len(v) for v in stable.values()} != {32}):
        raise RuntimeError("The design is not fully crossed")

    count["baseline_groups"] = sum(map(all, quartets.values()))
    for block, marks in switch.items():
        domain, _, _, place, journal = block
        for name in ("", "_" + place, "_" + journal.split()[0].lower(), "_" + domain):
            count["switch_blocks" + name] += all(marks)
    count["done_blocks"] = sum(map(all, done.values()))
    count["full_blocks"] = sum(all(switch[block]) and all(done[block]) for block in switch)
    count["stable_sets"] = sum(map(all, stable.values()))
    count["name_pairs"] = sum(map(all, names.values()))
    for kind in ("relevant", "other"):
        missing, finished = flips(given, kind, "missing"), flips(given, kind, "supplied")
        for change, number in missing.items():
            count[f"{kind}_{change}"] = number
        count[f"{kind}_changed_when_done"] = finished["no_to_yes"] + finished["yes_to_no"]
    return count


# Reference readers. Each takes a case and returns an answer.


def when_missing(rule):
    """Say yes when the check is missing and the rule holds."""
    return lambda case: "yes" if case.base.status == "missing" and rule(case) else "no"


def levels(case):
    return [level for _, level in case.listed]


READERS = {
    "Perfect": expected,
    "Always no": lambda case: "no",
    "Always yes": lambda case: "yes",
    "Missing alone": when_missing(lambda case: True),
    "Relevant policy, ignores status":
        lambda case: "yes" if case.base.policy == "strict" else "no",
    "Any strict policy, ignores status":
        lambda case: "yes" if "strict" in levels(case) else "no",
    "Any strict policy": when_missing(lambda case: "strict" in levels(case)),
    "All policies strict": when_missing(lambda case: set(levels(case)) == {"strict"}),
    "First policy": when_missing(lambda case: levels(case)[0] == "strict"),
    "Last policy": when_missing(lambda case: levels(case)[-1] == "strict"),
    "Northfield policy": when_missing(lambda case: dict(case.listed).get(
        JOURNALS[0], case.base.policy) == "strict"),
}


def reader_answers(order, reader):
    return {uid: reader(case) for uid, _, case in build(order)}


# Command line


def load_answers(path):
    answers = {}
    for number, line in enumerate(Path(path).read_text(encoding="utf-8-sig").splitlines(), 1):
        row = json.loads(line)
        if not isinstance(row, dict) or not {"id", "answer"} <= set(row):
            raise ValueError(f"line {number}: each row needs id and answer")
        if row["id"] in answers:
            raise ValueError(f"line {number}: duplicate id")
        answers[row["id"]] = row["answer"]
    return answers


def main(argv=None):
    parser = argparse.ArgumentParser(description="Two-journal test of the open suite")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, text in (("prompts", "write prompts only"), ("key", "write expected answers")):
        command = commands.add_parser(name, help=text)
        command.add_argument("order", choices=ORDERS)
        command.add_argument("file")
    scoring = commands.add_parser("score", help="print counts for saved answers")
    scoring.add_argument("order", choices=ORDERS)
    scoring.add_argument("answers")
    commands.add_parser("readers", help="print counts for reference readers")
    args = parser.parse_args(argv)
    try:
        if args.command in ("prompts", "key"):
            lines = (prompt_lines if args.command == "prompts" else key_lines)(args.order)
            suite.write_new(args.file, "\n".join(lines) + "\n")
            print(f"{len(lines)} rows, sha256 {suite.fingerprint(lines)}")
            return 0
        if args.command == "score":
            label, rows = "order", {args.order: summary(args.order, load_answers(args.answers))}
        else:
            label, rows = "reader", {name: summary("original", reader_answers("original", reader))
                                     for name, reader in READERS.items()}
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    writer = csv.DictWriter(sys.stdout, fieldnames=(label, *COUNTS), lineterminator="\n")
    writer.writeheader()
    writer.writerows({label: name, **counts} for name, counts in rows.items())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
