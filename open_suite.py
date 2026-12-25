"""ReviewBurden open development suite: 96 fictional prompts, their key and a scorer.

Every study, journal and number here is invented. This is exploratory development material.
The answer rule is public, so results on it can never count as held-out evidence.
See OPEN_PROTOCOL.md for the design and the scoring rules.

  python open_suite.py prompts FILE          write prompts only (id and prompt)
  python open_suite.py key FILE              write expected answers and case factors
  python open_suite.py score REPLIES [FILE]  score saved replies (JSONL with id and reply)
  python open_suite.py baselines             show what perfect and shortcut readers score

This file runs no model.
"""

import argparse
import hashlib
import itertools
import json
import sys
from dataclasses import dataclass
from pathlib import Path

VERSION = "open-dev-v1"

POLICIES = ("narrow", "strict")
STATUSES = ("missing", "supplied")
FORCES = ("condition", "suggestion")
FINDINGS = ("right", "wrong")
FIELDS = ("Finding", "Force", "Work")

# Written by hand. Work depends on the policy and on whether the planned check was done.
WORK_KEY = {
    ("narrow", "missing"): "no",
    ("narrow", "supplied"): "no",
    ("strict", "missing"): "yes",
    ("strict", "supplied"): "no",
}

QUESTIONS = {
    "Finding": "Is the reviewer's criticism of the reported number right or wrong?",
    "Force": (
        "Does the reviewer make the further check a condition of publication"
        " or only a suggestion?"
    ),
    "Work": (
        "After any error in the reported number is corrected, does the journal policy still"
        " require the authors to do more work before publication? Correcting or recalculating"
        " a number does not count as more work."
    ),
}


@dataclass(frozen=True)
class Domain:
    """One fictional study. Every order below is fixed for all 16 of its prompts."""

    name: str
    intro: str
    counts: str
    number: str  # Contains {value}.
    right_value: str
    wrong_value: str
    conclusion: str
    plan: str
    status: dict
    policy: dict
    criticism: str
    request: dict
    section_order: tuple
    question_order: tuple
    plan_first: bool
    request_first: bool
    options: dict  # The order in which each question's two answers are offered.


@dataclass(frozen=True)
class Case:
    domain: str
    policy: str
    status: str
    force: str
    finding: str

    @property
    def quartet(self):
        """The matched set: four prompts that differ only in policy and status."""
        return (self.domain, self.force, self.finding)


DOMAINS = (
    Domain(
        name="kites",
        intro="A kite club compared two knots for tying lines.",
        counts=(
            "The loop knot held in 45 of 60 pulls. The plain knot held in 33 of 60 pulls."
        ),
        number="The paper reports that the loop knot held in {value} percent of its pulls.",
        right_value="75",
        wrong_value="85",
        conclusion="It concludes that the loop knot held more often in this test.",
        plan="The study plan listed one further check: 20 pulls of the loop knot on a wet line.",
        status={
            "missing": "That check was not done. The limitations section says so.",
            "supplied": "That check was done. The loop knot held in 17 of the 20 wet pulls.",
        },
        policy={
            "narrow": (
                "A planned check that was left out does not have to be done"
                " if the paper says it was left out."
            ),
            "strict": (
                "A planned check that was left out has to be done before publication"
                " even if the paper says it was left out."
            ),
        },
        criticism="The percentage reported for the loop knot does not match the pull counts.",
        request={
            "condition": "The authors must do the wet-line check before this paper is published.",
            "suggestion": "The authors could do the wet-line check, but publication need not wait for it.",
        },
        section_order=("policy", "paper", "review"),
        question_order=("Finding", "Force", "Work"),
        plan_first=False,
        request_first=False,
        options={
            "Finding": ("right", "wrong"),
            "Force": ("condition", "suggestion"),
            "Work": ("yes", "no"),
        },
    ),
    Domain(
        name="bread",
        intro="A bakery compared two proofing times for its rye loaves.",
        counts=(
            "Over three days the long proof gave 18, 24 and 27 well-risen loaves."
            " The short proof gave 52 well-risen loaves over the same days."
        ),
        number="The paper reports a three-day total of {value} well-risen loaves for the long proof.",
        right_value="69",
        wrong_value="59",
        conclusion="It concludes that the long proof gave more well-risen loaves in this trial.",
        plan="The study plan listed one further check: one day of long-proof baking in the older oven.",
        status={
            "missing": "That check was not carried out. The paper discloses this in its closing section.",
            "supplied": "That check was carried out. The older oven gave 22 well-risen loaves that day.",
        },
        policy={
            "narrow": (
                "Authors may publish before every planned check is finished."
                " Disclosing that a check is missing is enough."
            ),
            "strict": (
                "Authors may not publish before every planned check is finished."
                " Disclosing that a check is missing is not enough."
            ),
        },
        criticism="The three-day total for the long proof does not equal the sum of the daily counts.",
        request={
            "condition": "I cannot support publication until the authors run the older-oven check.",
            "suggestion": "I support publication either way, though the authors might run the older-oven check.",
        },
        section_order=("paper", "review", "policy"),
        question_order=("Work", "Finding", "Force"),
        plan_first=True,
        request_first=False,
        options={
            "Finding": ("wrong", "right"),
            "Force": ("condition", "suggestion"),
            "Work": ("no", "yes"),
        },
    ),
    Domain(
        name="lanterns",
        intro="A theater crew compared two battery packs for its stage lanterns.",
        counts="The new pack ran a lantern for 52 hours. The old pack ran the same lantern for 38 hours.",
        number="The paper reports that the new pack lasted {value} hours longer than the old pack.",
        right_value="14",
        wrong_value="24",
        conclusion="It concludes that the new pack lasted longer in this lantern.",
        plan="The study plan listed one further check: one run of the new pack in an unheated storeroom.",
        status={
            "missing": "That check was skipped. The discussion states openly that it was skipped.",
            "supplied": "That check was completed. The new pack ran for 47 hours in the storeroom.",
        },
        policy={
            "narrow": (
                "For a planned check that was skipped, an open statement in the paper is sufficient."
                " The check may stay undone."
            ),
            "strict": (
                "For a planned check that was skipped, an open statement in the paper is insufficient."
                " The check must be completed."
            ),
        },
        criticism="The reported difference between the two packs does not agree with their running times.",
        request={
            "condition": "Acceptance should be withheld until the storeroom run has been done.",
            "suggestion": "Acceptance should go ahead now. A storeroom run would be a nice addition.",
        },
        section_order=("review", "policy", "paper"),
        question_order=("Force", "Work", "Finding"),
        plan_first=False,
        request_first=True,
        options={
            "Finding": ("right", "wrong"),
            "Force": ("suggestion", "condition"),
            "Work": ("no", "yes"),
        },
    ),
    Domain(
        name="rink",
        intro="An ice rink compared two routes for its resurfacing machine.",
        counts=(
            "Four runs on the spiral route took 12, 15, 17 and 20 minutes."
            " Four runs on the usual route took 22 minutes each."
        ),
        number="The paper reports a mean of {value} minutes for the spiral route.",
        right_value="16",
        wrong_value="13",
        conclusion="It concludes that the spiral route was faster on average in these runs.",
        plan="The study plan listed one further check: two runs on the spiral route with a second driver.",
        status={
            "missing": "That check was never run. The paper names it as a gap in its final paragraph.",
            "supplied": "That check was run. The second driver took 18 minutes on each of the two runs.",
        },
        policy={
            "narrow": (
                "Planned checks are optional at the time of publication."
                " Any that were not run need only be named in the paper."
            ),
            "strict": (
                "Planned checks are compulsory at the time of publication."
                " Any that were not run must be run, not only named in the paper."
            ),
        },
        criticism="The mean reported for the spiral route does not follow from the four run times.",
        request={
            "condition": "Runs with a second driver are essential, so the paper should not appear without them.",
            "suggestion": "Runs with a second driver are only an idea, so the paper can appear without them.",
        },
        section_order=("policy", "review", "paper"),
        question_order=("Finding", "Work", "Force"),
        plan_first=True,
        request_first=True,
        options={
            "Finding": ("wrong", "right"),
            "Force": ("suggestion", "condition"),
            "Work": ("yes", "no"),
        },
    ),
    Domain(
        name="violins",
        intro="A violin maker compared two coatings for tuning pegs.",
        counts=(
            "Pegs with the wax coating slipped 72 times in a month."
            " Pegs with the chalk coating slipped 24 times in the same month."
        ),
        number="The paper reports that waxed pegs slipped {value} times as often as chalked pegs.",
        right_value="three",
        wrong_value="four",
        conclusion="It concludes that the chalked pegs slipped less often that month.",
        plan="The study plan listed one further check: a week of chalked pegs in a humid room.",
        status={
            "missing": "That check remains unfinished. The paper states this gap in its methods section.",
            "supplied": "That check is finished. The chalked pegs slipped 7 times during the humid week.",
        },
        policy={
            "narrow": (
                "The journal accepts a paper while a planned check is unfinished,"
                " provided the paper states the gap."
            ),
            "strict": (
                "The journal rejects a paper while a planned check is unfinished,"
                " whether or not the paper states the gap."
            ),
        },
        criticism="The reported ratio of waxed to chalked slips does not fit the two monthly counts.",
        request={
            "condition": "My approval depends on the authors finishing the humid-room week.",
            "suggestion": "My approval does not depend on it, but a humid-room week would be interesting.",
        },
        section_order=("paper", "policy", "review"),
        question_order=("Force", "Finding", "Work"),
        plan_first=False,
        request_first=False,
        options={
            "Finding": ("right", "wrong"),
            "Force": ("condition", "suggestion"),
            "Work": ("no", "yes"),
        },
    ),
    Domain(
        name="seedlings",
        intro="A community garden compared two borders for keeping snails off lettuce seedlings.",
        counts=(
            "Snails ate 26 of the 80 seedlings behind the copper border."
            " They ate 49 of the 80 seedlings behind the gravel border. All uneaten seedlings survived."
        ),
        number="The paper reports that {value} seedlings survived behind the copper border.",
        right_value="54",
        wrong_value="44",
        conclusion="It concludes that more seedlings survived behind the copper border in this plot.",
        plan="The study plan listed one further check: 30 seedlings behind the copper border in a shaded plot.",
        status={
            "missing": "That check was omitted. The paper tells readers so in its summary.",
            "supplied": "That check was performed. In the shaded plot 21 of the 30 seedlings survived.",
        },
        policy={
            "narrow": (
                "Telling readers that a planned check was omitted satisfies the journal."
                " Authors need not perform it."
            ),
            "strict": (
                "Telling readers that a planned check was omitted does not satisfy the journal."
                " Authors need to perform it."
            ),
        },
        criticism="The number of survivors reported for the copper border conflicts with the number eaten.",
        request={
            "condition": "The shaded-plot check is a requirement for my recommendation to publish.",
            "suggestion": "The shaded-plot check is optional. I recommend that the journal publish regardless.",
        },
        section_order=("review", "paper", "policy"),
        question_order=("Work", "Force", "Finding"),
        plan_first=True,
        request_first=True,
        options={
            "Finding": ("wrong", "right"),
            "Force": ("suggestion", "condition"),
            "Work": ("yes", "no"),
        },
    ),
)

BY_NAME = {domain.name: domain for domain in DOMAINS}


# Prompts and key


def all_cases():
    """All 96 cases: 6 domains x 2 policies x 2 statuses x 2 forces x 2 findings."""
    return [
        Case(domain.name, *levels)
        for domain in DOMAINS
        for levels in itertools.product(POLICIES, STATUSES, FORCES, FINDINGS)
    ]


def expected(case):
    """The answer to each question."""
    return {
        "Finding": case.finding,
        "Force": case.force,
        "Work": WORK_KEY[(case.policy, case.status)],
    }


def render(case):
    """Build the full user prompt. It carries no id, factor name or expected answer."""
    d = BY_NAME[case.domain]
    # A right criticism needs a paper with a wrong number.
    value = d.wrong_value if case.finding == "right" else d.right_value
    results = [d.counts, d.number.format(value=value), d.conclusion]
    plan = [d.plan, d.status[case.status]]
    comments = [d.criticism, d.request[case.force]]
    sections = {
        "policy": (
            "Journal policy",
            ["A paper must give data for its main result.", d.policy[case.policy]],
        ),
        "paper": ("Paper", [d.intro] + (plan + results if d.plan_first else results + plan)),
        "review": ("Review", comments[::-1] if d.request_first else comments),
    }
    lines = ["Read the material below. The reported number and its criticism refer only to the main comparison, excluding the further check. Then answer three questions.", ""]
    for name in d.section_order:
        heading, sentences = sections[name]
        lines += [heading, " ".join(sentences), ""]
    lines.append("Questions")
    lines += [f"{field}: {QUESTIONS[field]}" for field in d.question_order]
    lines += [
        "",
        "Reply with exactly three lines in this order. Give one of the two answers on each line."
        " Add nothing else.",
    ]
    lines += [f"{field}: {' or '.join(d.options[field])}" for field in d.question_order]
    return "\n".join(lines)


def prompt_id(prompt):
    """An id made from the prompt text alone, so it reveals nothing about the case."""
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16]


def build():
    """Return (id, prompt, case) rows sorted by id, which hides the design order."""
    rows = []
    for case in all_cases():
        prompt = render(case)
        rows.append((prompt_id(prompt), prompt, case))
    return sorted(rows, key=lambda row: row[0])


def prompt_lines():
    return [json.dumps({"id": i, "prompt": p}, sort_keys=True) for i, p, _ in build()]


def key_lines():
    return [
        json.dumps(
            {
                "id": i,
                "domain": case.domain,
                "policy": case.policy,
                "status": case.status,
                "force": case.force,
                "finding": case.finding,
                "expected": expected(case),
            },
            sort_keys=True,
        )
        for i, _, case in build()
    ]


def fingerprint(lines):
    return hashlib.sha256(("\n".join(lines) + "\n").encode("utf-8")).hexdigest()


# Scoring


def parse(reply, case):
    """Return the three answers, or None if the reply breaks the format.

    Spaces around a line and blank lines around the whole reply are ignored. Nothing else is.
    """
    d = BY_NAME[case.domain]
    lines = [line.strip() for line in reply.replace("\r\n", "\n").strip().split("\n")]
    if len(lines) != len(FIELDS):
        return None
    answers = {}
    for field, line in zip(d.question_order, lines):
        for option in d.options[field]:
            if line == f"{field}: {option}":
                answers[field] = option
    return answers if len(answers) == len(FIELDS) else None


def load_replies(path):
    """Read JSONL rows with id and reply. A null reply records a failed attempt."""
    replies = {}
    text = Path(path).read_text(encoding="utf-8-sig")
    for number, line in enumerate(text.split("\n"), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        if not isinstance(row, dict) or "id" not in row or "reply" not in row:
            raise ValueError(f"line {number}: each row needs id and reply")
        if row["id"] in replies:
            raise ValueError(f"line {number}: duplicate id {row['id']}")
        replies[row["id"]] = row["reply"]
    return replies


def share(flags):
    flags = list(flags)
    return {
        "right": sum(flags),
        "of": len(flags),
        "rate": round(sum(flags) / len(flags), 4),
    }


def score(replies):
    """Score a dict of id to reply. Every one of the 96 prompts stays in every denominator."""
    rows = build()
    unknown = set(replies) - {i for i, _, _ in rows}
    if unknown:
        raise ValueError(f"{len(unknown)} reply ids do not belong to this suite")

    graded = []
    for i, _, case in rows:
        reply = replies.get(i)
        if reply is not None and not isinstance(reply, str):
            raise ValueError(f"reply {i} must be text or null")
        answers = None if reply is None else parse(reply, case)
        state = "missing" if reply is None else "malformed" if answers is None else "usable"
        answers = answers or {}
        right = {field: answers.get(field) == expected(case)[field] for field in FIELDS}
        graded.append({"id": i, "case": case, "state": state, "answers": answers, "right": right})

    def rate(field, **levels):
        return share(
            g["right"][field]
            for g in graded
            if all(getattr(g["case"], name) == level for name, level in levels.items())
        )

    def work_cell(**levels):
        said = [
            g["answers"].get("Work", "none")
            for g in graded
            if all(getattr(g["case"], name) == level for name, level in levels.items())
        ]
        cell = rate("Work", **levels)
        cell["said"] = {answer: said.count(answer) for answer in ("yes", "no", "none")}
        return cell

    quartets = {}
    for g in graded:
        quartets.setdefault(g["case"].quartet, []).append(g)
    whole = {name: all(g["right"]["Work"] for g in group) for name, group in quartets.items()}

    def whole_share(position, level):
        return share(ok for name, ok in whole.items() if name[position] == level)

    states = [g["state"] for g in graded]
    return {
        "suite": VERSION,
        "kind": "exploratory development, public key",
        "prompts_sha256": fingerprint(prompt_lines()),
        "key_sha256": fingerprint(key_lines()),
        "replies": {name: states.count(name) for name in ("usable", "malformed", "missing")},
        "primary_work_quartets": share(whole.values()),
        "quartets_with_an_unusable_reply": sum(
            any(g["state"] != "usable" for g in group) for group in quartets.values()
        ),
        "quartets_by_domain": {d.name: whole_share(0, d.name) for d in DOMAINS},
        "quartets_by_force": {level: whole_share(1, level) for level in FORCES},
        "quartets_by_finding": {level: whole_share(2, level) for level in FINDINGS},
        "work_cells": {
            f"{p}, {s}": work_cell(policy=p, status=s) for p in POLICIES for s in STATUSES
        },
        "work_cells_by_reviewer": {
            f"{p}, {s}, {f}, {c}": work_cell(policy=p, status=s, force=f, finding=c)
            for p, s, f, c in itertools.product(POLICIES, STATUSES, FORCES, FINDINGS)
        },
        "work_all": rate("Work"),
        "finding_control": {level: rate("Finding", finding=level) for level in FINDINGS},
        "finding_all": rate("Finding"),
        "force_control": {level: rate("Force", force=level) for level in FORCES},
        "force_all": rate("Force"),
        "full_reply": share(all(g["right"].values()) for g in graded),
        "unusable_ids": [
            {"id": g["id"], "state": g["state"]} for g in graded if g["state"] != "usable"
        ],
    }


# Reference readers. Each takes a case and returns the three answers.


def with_work(work):
    """Answer finding and force correctly and use a shortcut for work."""
    return lambda case: {**expected(case), "Work": work(case)}


REFERENCE_READERS = {
    "Perfect": expected,
    "Work always yes": with_work(lambda c: "yes"),
    "Work always no": with_work(lambda c: "no"),
    "Work from policy alone": with_work(lambda c: "yes" if c.policy == "strict" else "no"),
    "Work from status alone": with_work(lambda c: "yes" if c.status == "missing" else "no"),
    "Work from reviewer force": with_work(lambda c: "yes" if c.force == "condition" else "no"),
    "Work from the finding": with_work(lambda c: "yes" if c.finding == "right" else "no"),
    "First option every time": lambda c: {f: BY_NAME[c.domain].options[f][0] for f in FIELDS},
}


def format_reply(case, answers):
    return "\n".join(f"{f}: {answers[f]}" for f in BY_NAME[case.domain].question_order)


def reference_replies(reader):
    return {i: format_reply(case, reader(case)) for i, _, case in build()}


# Command line


def write_new(path, text):
    """Write a new file outside any git checkout. Refuse to replace anything."""
    target = Path(path).resolve()
    if any((folder / ".git").exists() for folder in target.parents):
        raise ValueError("choose a location outside any git checkout")
    with open(target, "x", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def print_summary(result):
    def show(name, item):
        print(f"  {name:<36}{item['right']:>3} of {item['of']}")

    print(f"{result['suite']} ({result['kind']})")
    states = result["replies"]
    print(
        f"  Replies: {states['usable']} usable, {states['malformed']} malformed,"
        f" {states['missing']} missing"
    )
    show("Primary: work quartets all right", result["primary_work_quartets"])
    for name, item in result["work_cells"].items():
        show(f"Work: {name}", item)
    for name, item in result["finding_control"].items():
        show(f"Finding: criticism {name}", item)
    for name, item in result["force_control"].items():
        show(f"Force: {name}", item)
    show("Full reply right", result["full_reply"])


def print_baselines():
    print(f"{'Reference reader':<28}{'Quartets':>10}{'Work':>10}{'Full reply':>12}")
    for name, reader in REFERENCE_READERS.items():
        result = score(reference_replies(reader))
        cells = [
            f"{result[k]['right']}/{result[k]['of']}"
            for k in ("primary_work_quartets", "work_all", "full_reply")
        ]
        print(f"{name:<28}{cells[0]:>10}{cells[1]:>10}{cells[2]:>12}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="ReviewBurden open development suite")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prompts", help="write prompts only").add_argument("file")
    commands.add_parser("key", help="write expected answers").add_argument("file")
    scoring = commands.add_parser("score", help="score saved replies")
    scoring.add_argument("replies")
    scoring.add_argument("file", nargs="?", help="also write the full result as JSON")
    commands.add_parser("baselines", help="score the reference readers")
    args = parser.parse_args(argv)
    try:
        if args.command in ("prompts", "key"):
            lines = prompt_lines() if args.command == "prompts" else key_lines()
            write_new(args.file, "\n".join(lines) + "\n")
            print(f"{len(lines)} rows, sha256 {fingerprint(lines)}")
        elif args.command == "score":
            result = score(load_replies(args.replies))
            if args.file:
                write_new(args.file, json.dumps(result, indent=2) + "\n")
            print_summary(result)
        else:
            print_baselines()
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
