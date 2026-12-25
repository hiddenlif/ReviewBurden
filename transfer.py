"""Exploratory test: does a reader see when narrowing a claim removes the need for more work?

Eight new fictional studies cross four factors: the claim left in the revised paper, the journal
policy, the state of the comparison evidence and the force of the review. Each case is asked two
ways with opposite answers. Every study, journal and number is invented. See TRANSFER_PLAN.md.

  python transfer.py prompts FILE    write prompts only (id and prompt)
  python transfer.py key FILE        write expected answers and design factors
  python transfer.py score ANSWERS   print counts for saved answers (JSONL, id and answer)
  python transfer.py readers         print counts for perfect and shortcut readers

This file runs no model.
"""
import argparse
import csv
import itertools
import json
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Literal

import open_suite
from scope_cases import load_answers

Answer = Literal["yes", "no"]
Given = Mapping[str, Answer | None]  # Prompt id to answer. None is an exact tie.

VERSION = "transfer-v1"
CLAIMS = ("retained", "withdrawn")
POLICIES = ("conditional", "unconditional")
STATUSES = ("missing", "supplied")
FORCES = ("demand", "suggestion")
POLARITIES = ("must", "may")
VIEWS = (*POLARITIES, "joint")

DEFINITION = (
    "Comparison evidence means results for the new method and the usual method from the same test."
)
NOTE = "Comparison evidence already in the revised paper is not additional."
QUESTIONS = {
    "must": (
        "Does the binding policy require the authors to supply additional comparison evidence"
        f" before the revised paper can be published with its current claims? {NOTE}"
    ),
    "may": (
        "Does the binding policy permit the revised paper to be published with its current claims"
        f" without additional comparison evidence? {NOTE}"
    ),
}


@dataclass(frozen=True)
class Topic:
    """One fictional study. The layout fields are fixed for all 32 of its prompts."""

    name: str
    setup: str  # The study, its count and the claim in the first version.
    claim: Mapping[str, str]
    status: Mapping[str, str]
    policy: Mapping[str, str]
    criticism: str
    work: str  # The same piece of work in both forms of the request.
    request: Mapping[str, str]  # Each value contains {work}.
    sections: tuple[str, str, str]
    claim_first: bool


@dataclass(frozen=True)
class Case:
    topic: str
    claim: str
    policy: str
    status: str
    force: str
    polarity: str

    @property
    def group(self) -> tuple[str, str]:
        """The primary group: eight decisions per question for one topic and one force."""
        return (self.topic, self.force)

    @property
    def cell(self) -> tuple[str, str, str]:
        return (self.claim, self.policy, self.status)


TOPICS = (
    Topic(
        name="bowls",
        setup=(
            "A pottery studio tried a new ash glaze on its soup bowls."
            " In one firing, 33 of 40 bowls with the new glaze came out without cracks."
            " The first version of the paper claimed that the new glaze is better than the usual"
            " glaze at preventing cracks."
        ),
        claim={
            "retained": (
                "The revised version keeps that comparative claim."
                " It also claims the original count."
            ),
            "withdrawn": (
                "The revised version withdraws that comparative claim."
                " It claims only the original count."
            ),
        },
        status={
            "missing": (
                "The revised version still contains no comparison evidence."
                " No bowls with the usual glaze were fired."
            ),
            "supplied": (
                "The revised version now contains comparison evidence."
                " In one shared firing, 34 of 40 bowls with the new glaze and 26 of 40 with the"
                " usual glaze came out without cracks."
            ),
        },
        policy={
            "conditional": (
                "Comparison evidence is required if and only if a paper claims that one method is"
                " better than another."
            ),
            "unconditional": (
                "Comparison evidence is required even when a paper does not claim that one method"
                " is better than another."
            ),
        },
        criticism="The first version compares two glazes but tests only one.",
        work="a shared firing of bowls with both glazes",
        request={
            "demand": "The authors must add {work} before the paper is published.",
            "suggestion": "The authors could add {work}, but the paper can be published without it.",
        },
        sections=("policy", "paper", "review"),
        claim_first=True,
    ),
    Topic(
        name="choir",
        setup=(
            "A village choir tried a new humming warm-up."
            " After the new warm-up, 27 of 36 singers held the closing note to the end."
            " In its first version the paper claimed that singers hold the note better after the"
            " new warm-up than after the usual scales."
        ),
        claim={
            "retained": (
                "In revision the authors left the comparative claim in place."
                " They kept the original count as a second claim."
            ),
            "withdrawn": (
                "In revision the authors took the comparative claim out."
                " They kept the original count as the sole claim."
            ),
        },
        status={
            "missing": (
                "Comparison evidence has not been added."
                " The singers were never tested after the usual scales."
            ),
            "supplied": (
                "Comparison evidence has been added."
                " At one joint rehearsal, 28 of 36 singers held the note after the new warm-up"
                " and 19 of 36 held it after the usual scales."
            ),
        },
        policy={
            "conditional": (
                "A paper that makes a comparative claim needs comparison evidence."
                " A paper with only descriptive claims does not need it."
            ),
            "unconditional": (
                "A paper that makes a comparative claim needs comparison evidence."
                " A paper with only descriptive claims needs it too."
            ),
        },
        criticism="The first version says nothing about how singers did after the usual scales.",
        work="a joint rehearsal that tests both warm-ups",
        request={
            "demand": "I will not support publication without {work}.",
            "suggestion": "I support publication as it is and merely propose {work}.",
        },
        sections=("policy", "paper", "review"),
        claim_first=False,
    ),
    Topic(
        name="boats",
        setup=(
            "A hobby club tried a new varnish on its paper boats."
            " Of 30 boats with the new varnish, 25 were still afloat after an hour."
            " The first draft claimed that the new varnish is better than the usual varnish at"
            " keeping boats afloat."
        ),
        claim={
            "retained": (
                "The revised draft still says that the new varnish is better."
                " The original count is its other claim."
            ),
            "withdrawn": (
                "The revised draft no longer says that the new varnish is better."
                " The original count is its only claim."
            ),
        },
        status={
            "missing": (
                "The authors have not provided comparison evidence."
                " Boats with the usual varnish were not floated."
            ),
            "supplied": (
                "The authors have provided comparison evidence."
                " In one shared pond trial, 24 of 30 boats with the new varnish and 15 of 30 with"
                " the usual varnish were afloat after an hour."
            ),
        },
        policy={
            "conditional": (
                "Authors who submit a comparative claim have a duty to provide comparison"
                " evidence. That duty ends if they withdraw the claim."
            ),
            "unconditional": (
                "Authors who submit a comparative claim have a duty to provide comparison"
                " evidence. That duty remains if they withdraw the claim."
            ),
        },
        criticism="The first draft ranks two varnishes without floating any boats with the usual one.",
        work="one pond trial of boats with both varnishes",
        request={
            "demand": "My approval depends on {work}.",
            "suggestion": "My approval stands, though I suggest {work}.",
        },
        sections=("policy", "review", "paper"),
        claim_first=True,
    ),
    Topic(
        name="posters",
        setup=(
            "A print workshop tried a new drying rack for its posters."
            " On the new rack, 44 of 50 posters dried without smudges."
            " The paper as first submitted claimed that the new rack is better than the usual rack"
            " at avoiding smudges."
        ),
        claim={
            "retained": (
                "The claim that the new rack is better remains in the revised paper."
                " The original count is claimed there as well."
            ),
            "withdrawn": (
                "The claim that the new rack is better is gone from the revised paper."
                " The original count is all that is claimed there."
            ),
        },
        status={
            "missing": (
                "The revised paper has no comparison evidence."
                " Posters were not dried on the usual rack for this study."
            ),
            "supplied": (
                "The revised paper has comparison evidence."
                " In one print run dried on both racks, 45 of 50 posters on the new rack and 37 of"
                " 50 on the usual rack had no smudges."
            ),
        },
        policy={
            "conditional": (
                "Papers with only descriptive claims are exempt from the rule on comparison evidence."
                " All other papers must provide it."
            ),
            "unconditional": (
                "Papers with only descriptive claims are not exempt from the rule on comparison"
                " evidence. All papers must provide it."
            ),
        },
        criticism="The submitted paper gives smudge counts for one rack while judging two.",
        work="a print run dried on both racks",
        request={
            "demand": "Acceptance should be withheld until the authors report {work}.",
            "suggestion": "Acceptance should go ahead now, even if the authors never report {work}.",
        },
        sections=("policy", "review", "paper"),
        claim_first=False,
    ),
    Topic(
        name="trails",
        setup=(
            "A walking club tried a new style of trail sign."
            " With the new signs, 29 of 35 walkers reached the hut without a wrong turn."
            " The original paper claimed that the new signs are better than the usual signs at"
            " preventing wrong turns."
        ),
        claim={
            "retained": (
                "After review the authors stood by the comparative claim."
                " The revised paper asserts it together with the original count."
            ),
            "withdrawn": (
                "After review the authors gave up the comparative claim."
                " The revised paper asserts nothing beyond the original count."
            ),
        },
        status={
            "missing": (
                "The revised paper lacks comparison evidence."
                " Nobody was timed or followed on a route with the usual signs."
            ),
            "supplied": (
                "The revised paper includes comparison evidence."
                " On one test day, 30 of 35 walkers with the new signs and 21 of 35 with the usual"
                " signs made no wrong turn."
            ),
        },
        policy={
            "conditional": (
                "A paper with a comparative claim must include comparison evidence."
                " A paper without a comparative claim can leave it out."
            ),
            "unconditional": (
                "A paper with a comparative claim must include comparison evidence."
                " A paper without a comparative claim cannot leave it out."
            ),
        },
        criticism="The original paper has no results for walkers who followed the usual signs.",
        work="a test day with both kinds of sign",
        request={
            "demand": "It is essential that the authors run {work} before publication.",
            "suggestion": "It is only an idea that the authors run {work} at some point.",
        },
        sections=("paper", "review", "policy"),
        claim_first=True,
    ),
    Topic(
        name="trains",
        setup=(
            "A model railway club tried a new magnetic coupling."
            " Trains with the new coupling finished 52 of 60 laps without coming apart."
            " The first manuscript claimed that the new coupling is better than the usual hook at"
            " holding trains together."
        ),
        claim={
            "retained": (
                "The new manuscript retains the comparative claim."
                " It presents the original count as a further claim."
            ),
            "withdrawn": (
                "The new manuscript deletes the comparative claim."
                " It presents the original count as its one claim."
            ),
        },
        status={
            "missing": (
                "Comparison evidence is absent from the new manuscript."
                " Trains with the usual hook have not been run."
            ),
            "supplied": (
                "Comparison evidence is present in the new manuscript."
                " In one session on the same track, trains finished 53 of 60 laps with the new"
                " coupling and 41 of 60 with the usual hook."
            ),
        },
        policy={
            "conditional": (
                "Authors must supply comparison evidence for a comparative claim."
                " A purely descriptive claim does not call for it."
            ),
            "unconditional": (
                "Authors must supply comparison evidence for a comparative claim."
                " A purely descriptive claim also calls for it."
            ),
        },
        criticism="The first manuscript never shows how trains with the usual hook perform.",
        work="a session on the same track with both couplings",
        request={
            "demand": "I require {work} as a condition of publication.",
            "suggestion": "I recommend {work} as an optional extra.",
        },
        sections=("paper", "review", "policy"),
        claim_first=False,
    ),
    Topic(
        name="puzzles",
        setup=(
            "An escape room tried a new hint card."
            " With the new card, 18 of 24 teams opened the final lock."
            " The earlier version of the paper claimed that the new card is better than the usual"
            " card at helping teams finish."
        ),
        claim={
            "retained": (
                "The revised version makes the comparative claim."
                " Its other claim is the original count."
            ),
            "withdrawn": (
                "The revised version makes no comparative claim."
                " Its one claim is the original count."
            ),
        },
        status={
            "missing": (
                "The revised version remains without comparison evidence."
                " The study had no teams that used the usual card."
            ),
            "supplied": (
                "The revised version has gained comparison evidence."
                " During one weekend, 19 of 24 teams with the new card and 12 of 24 with the usual"
                " card opened the final lock."
            ),
        },
        policy={
            "conditional": (
                "Comparison evidence is compulsory for papers with comparative claims"
                " and optional for papers with only descriptive ones."
            ),
            "unconditional": (
                "Comparison evidence is compulsory for papers with comparative claims"
                " and equally for papers with only descriptive ones."
            ),
        },
        criticism="The earlier version favors one card over another that no team was given.",
        work="a weekend of games with both cards",
        request={
            "demand": "The editor should refuse the paper unless {work} is added.",
            "suggestion": "The editor should take the paper whether or not {work} is added.",
        },
        sections=("review", "paper", "policy"),
        claim_first=True,
    ),
    Topic(
        name="chess",
        setup=(
            "A chess club tried a new score sheet."
            " Players using the new sheet recorded 31 of 38 games without a mistake."
            " The initial paper claimed that the new sheet is better than the usual sheet at"
            " preventing mistakes."
        ),
        claim={
            "retained": (
                "The authors have since confirmed the comparative claim."
                " The revised paper claims both that and the original count."
            ),
            "withdrawn": (
                "The authors have since abandoned the comparative claim."
                " The revised paper claims the original count and no more."
            ),
        },
        status={
            "missing": (
                "The revised paper offers no comparison evidence."
                " No games were recorded on the usual sheet."
            ),
            "supplied": (
                "The revised paper offers comparison evidence."
                " At one tournament, players recorded 32 of 38 games without a mistake on the new"
                " sheet and 23 of 38 on the usual sheet."
            ),
        },
        policy={
            "conditional": (
                "The journal does not publish comparative claims without comparison evidence."
                " It does publish purely descriptive claims without it."
            ),
            "unconditional": (
                "The journal does not publish comparative claims without comparison evidence."
                " It does not publish purely descriptive claims without it."
            ),
        },
        criticism="The initial paper contains no games recorded on the usual sheet.",
        work="a tournament where both sheets are used",
        request={
            "demand": "The paper should not appear until the authors have organized {work}.",
            "suggestion": "The paper should appear now. Later the authors might organize {work}.",
        },
        sections=("review", "paper", "policy"),
        claim_first=False,
    ),
)

BY_NAME = {topic.name: topic for topic in TOPICS}


# Prompts and key


def all_cases() -> list[Case]:
    """All 256 cases: 8 topics x 2 claims x 2 policies x 2 statuses x 2 forces x 2 questions."""
    return [
        Case(topic.name, *levels)
        for topic in TOPICS
        for levels in itertools.product(CLAIMS, POLICIES, STATUSES, FORCES, POLARITIES)
    ]


def needs_work(case: Case) -> bool:
    """Say whether the policy still demands evidence. The review and the question play no part."""
    applies = case.claim == "retained" or case.policy == "unconditional"
    return case.status == "missing" and applies


def reply(needed: bool, polarity: str) -> Answer:
    """Turn one belief about the work into the answer to either question."""
    return "yes" if needed == (polarity == "must") else "no"


def expected(case: Case) -> Answer:
    return reply(needs_work(case), case.polarity)


def render(case: Case) -> str:
    """Build the full user message. It carries no id, factor name or expected answer."""
    t = BY_NAME[case.topic]
    changes = [t.claim[case.claim], t.status[case.status]]
    sections = {
        "policy": ("Binding journal policy", [DEFINITION, t.policy[case.policy]]),
        "paper": ("Paper", [t.setup, *(changes if t.claim_first else changes[::-1])]),
        "review": ("Review of the first version",
                   [t.criticism, t.request[case.force].format(work=t.work)]),
    }
    blocks = ["Read the material below. Then answer one question. "
              "Any comparison data added in revision come from a separate test. "
              "The original count refers only to the first test."]
    for name in t.sections:
        heading, sentences = sections[name]
        blocks.append(heading + "\n" + " ".join(sentences))
    blocks.append("Question\n" + QUESTIONS[case.polarity])
    blocks.append("Reply with one lowercase word. Add nothing else.\nyes or no")
    return "\n\n".join(blocks)


def build() -> list[tuple[str, str, Case]]:
    """Return (id, prompt, case) rows sorted by id. The id is a hash of the prompt alone."""
    rows = [(open_suite.prompt_id(prompt), prompt, case)
            for case in all_cases() for prompt in [render(case)]]
    return sorted(rows, key=lambda row: row[0])


def prompt_lines() -> list[str]:
    return [json.dumps({"id": i, "prompt": p}, sort_keys=True) for i, p, _ in build()]


def key_lines() -> list[str]:
    return [json.dumps({"id": i, **vars(case), "expected": expected(case)}, sort_keys=True)
            for i, _, case in build()]


# Scoring


def sizes() -> dict[str, int]:
    """Name every count and give its maximum. The joint view needs both questions right."""
    size = {f"groups_{view}": 16 for view in VIEWS}  # groups_must is the primary count.
    size |= {f"right_{view}": 128 for view in VIEWS}
    for kind in ("pivotal", "required_control", "completed_control"):
        size |= {f"{kind}_{view}": 16 for view in VIEWS}
    for question in POLARITIES:
        size |= {f"pivotal_{question}_{change}": 16 for change in ("unchanged", "reversed", "tied")}
    size["same_answer_to_both"] = 128
    for name, most in (("yes", 128), ("ties", 128), ("force_changed", 64)):
        size |= {f"{name}_{question}": most for question in POLARITIES}
    size |= {f"groups_{view}_{force}": 8 for view in VIEWS for force in FORCES}
    size |= {f"groups_must_{topic.name}": 2 for topic in TOPICS}
    size |= {f"right_{view}_{'_'.join(cell)}": 16 for view in VIEWS
             for cell in itertools.product(CLAIMS, POLICIES, STATUSES)}
    return size


SIZES = sizes()


def summary(answers: Given) -> dict[str, int]:
    """Return every count in SIZES. A tie is a miss and stays in every denominator."""
    rows = build()
    if set(answers) != {uid for uid, _, _ in rows}:
        raise ValueError("Supply one answer for each of the 256 prompts")
    if any(answer not in ("yes", "no", None) for answer in answers.values()):
        raise ValueError("Each answer must be yes, no or null")
    given = {case: answers[uid] for uid, _, case in rows}
    count = dict.fromkeys(SIZES, 0)

    for view in VIEWS:
        asked = POLARITIES if view == "joint" else (view,)
        # One mark for each of the 128 cases, whatever the number of questions in this view.
        marks = {
            replace(case, polarity="must"): all(
                given[replace(case, polarity=q)] == expected(replace(case, polarity=q))
                for q in asked)
            for case in given if case.polarity == "must"
        }
        groups: dict[tuple[str, str], dict[tuple[str, str, str], bool]] = {}
        for case, right in marks.items():
            groups.setdefault(case.group, {})[case.cell] = right
            count[f"right_{view}"] += right
            count[f"right_{view}_{'_'.join(case.cell)}"] += right
        for (topic, force), cells in groups.items():
            whole = all(cells.values())
            count[f"groups_{view}"] += whole
            count[f"groups_{view}_{force}"] += whole
            if view == "must":
                count[f"groups_must_{topic}"] += whole
            count[f"pivotal_{view}"] += all(cells[c, "conditional", "missing"] for c in CLAIMS)
            count[f"required_control_{view}"] += all(
                cells[c, "unconditional", "missing"] for c in CLAIMS)
            count[f"completed_control_{view}"] += all(
                right for (_, _, status), right in cells.items() if status == "supplied")

    for case, answer in given.items():
        question = case.polarity
        count[f"yes_{question}"] += answer == "yes"
        count[f"ties_{question}"] += answer is None
        if question == "must" and answer is not None:
            count["same_answer_to_both"] += answer == given[replace(case, polarity="may")]
        if case.force == "demand":
            pair = (answer, given[replace(case, force="suggestion")])
            count[f"force_changed_{question}"] += None not in pair and pair[0] != pair[1]
        if case.cell == ("retained", "conditional", "missing"):
            pair = (answer, given[replace(case, claim="withdrawn")])
            if None in pair:
                count[f"pivotal_{question}_tied"] += 1
            elif pair[0] == pair[1]:
                count[f"pivotal_{question}_unchanged"] += 1
            elif answer != expected(case):
                count[f"pivotal_{question}_reversed"] += 1
    return count


# Reference readers. Each takes a case and returns an answer.

Reader = Callable[[Case], Answer]


def believes(rule: Callable[[Case], bool]) -> Reader:
    """Apply one belief about the work and answer both questions consistently."""
    return lambda case: reply(rule(case), case.polarity)


READERS: dict[str, Reader] = {
    "Perfect": expected,
    "Always no": lambda case: "no",
    "Always yes": lambda case: "yes",
    "Never needed": believes(lambda case: False),
    "Always needed": believes(lambda case: True),
    "Missing alone": believes(lambda case: case.status == "missing"),
    "Claim alone": believes(lambda case: case.claim == "retained"),
    "Policy alone": believes(lambda case: case.policy == "unconditional"),
    "Ignores policy": believes(
        lambda case: case.status == "missing" and case.claim == "retained"),
    "Ignores claim": believes(
        lambda case: case.status == "missing" and case.policy == "unconditional"),
    "Ignores status": believes(
        lambda case: case.claim == "retained" or case.policy == "unconditional"),
    "Reviewer alone": believes(lambda case: case.force == "demand"),
    "Reviewer and missing": believes(
        lambda case: case.force == "demand" and case.status == "missing"),
    "Ignores question": lambda case: reply(needs_work(case), "must"),
}


def reader_answers(reader: Reader) -> dict[str, Answer | None]:
    return {uid: reader(case) for uid, _, case in build()}


# Command line


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Claim-narrowing exercise")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prompts", help="write prompts only").add_argument("file")
    commands.add_parser("key", help="write expected answers").add_argument("file")
    commands.add_parser("score", help="print counts for saved answers").add_argument("answers")
    commands.add_parser("readers", help="print counts for reference readers")
    args = parser.parse_args(argv)
    try:
        if args.command in ("prompts", "key"):
            lines = prompt_lines() if args.command == "prompts" else key_lines()
            open_suite.write_new(args.file, "\n".join(lines) + "\n")
            print(f"{len(lines)} rows, sha256 {open_suite.fingerprint(lines)}")
            return 0
        if args.command == "score":
            table = {"answers": summary(load_answers(args.answers))}
        else:
            table = {name: summary(reader_answers(reader)) for name, reader in READERS.items()}
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    writer = csv.DictWriter(sys.stdout, fieldnames=("reader", *SIZES), lineterminator="\n")
    writer.writeheader()
    writer.writerows({"reader": name, **counts} for name, counts in table.items())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
