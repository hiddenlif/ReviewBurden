"""ReviewBurden demo: a reviewer can state a true fact and still ask for unneeded work.

The archive, paper, journal rules and numbers are fictional. They were made up for this demo.
The program judges a small structured record. It does not read free text.

Run: python demo.py
"""

from dataclasses import dataclass

STUDY_PLATES = 150
ARCHIVE_PLATES = 6200

RULES = {
    True: "A paper on a scanning method must report standard scans of the same plates.",
    False: "A paper on a scanning method may report that method alone.",
}


@dataclass(frozen=True)
class Paper:
    """Counts of glass plates whose handwritten labels stay legible after scanning."""

    quick_legible: int
    standard_legible: int | None  # None means standard scans have not been made.

    def __post_init__(self):
        counts = [self.quick_legible]
        if self.standard_legible is not None:
            counts.append(self.standard_legible)
        if any(type(n) is not int or not 0 <= n <= STUDY_PLATES for n in counts):
            raise ValueError("A legibility count must be an integer from 0 to 150.")


@dataclass(frozen=True)
class Review:
    """A request covers study plates first, then other plates in the archive."""

    says_standard_missing: bool
    plates_requested: int

    def __post_init__(self):
        if type(self.plates_requested) is not int or not 0 <= self.plates_requested <= ARCHIVE_PLATES:
            raise ValueError("Requested scans must be an integer within the archive size.")


@dataclass(frozen=True)
class Judgment:
    observation_correct: bool
    plates_needed: int
    plates_extra: int
    request: str


PAPERS = {
    "missing": Paper(quick_legible=141, standard_legible=None),
    "reported": Paper(quick_legible=141, standard_legible=132),
}

REVIEW = Review(says_standard_missing=True, plates_requested=STUDY_PLATES)

# Written by hand: (rule requires standard scans, result) -> (observation correct, request).
EXPECTED = {
    (True, "missing"): (True, "justified"),
    (True, "reported"): (False, "unjustified"),
    (False, "missing"): (True, "unjustified"),
    (False, "reported"): (False, "unjustified"),
}


def observation_is_correct(paper, review):
    """Check the factual statement against the paper. The journal rule has no part in this."""
    return review.says_standard_missing == (paper.standard_legible is None)


def plates_needed(rule_requires, paper):
    """New work is needed only when the rule asks for a result the paper lacks."""
    return STUDY_PLATES if rule_requires and paper.standard_legible is None else 0


def judge(rule_requires, paper, review):
    """Judge the observation and the request separately."""
    needed = plates_needed(rule_requires, paper)
    extra = max(0, review.plates_requested - needed)
    if review.plates_requested == 0:
        request = "none"
    elif extra == 0:
        request = "justified"
    elif needed == 0:
        request = "unjustified"
    else:
        request = "partly justified"
    return Judgment(observation_is_correct(paper, review), needed, extra, request)


def fact_only_shortcut(rule_requires, paper):
    """A flawed grader: accept the request whenever the result is missing."""
    return paper.standard_legible is None


def rule_only_shortcut(rule_requires, paper):
    """A flawed grader: accept the request whenever the rule asks for standard scans."""
    return rule_requires


def shortcut_misses(shortcut):
    """List the cases where a shortcut disagrees with the hand-written answers."""
    return [
        case
        for case, (_, request) in EXPECTED.items()
        if shortcut(case[0], PAPERS[case[1]]) != (request == "justified")
    ]


def case_name(case):
    rule_requires, reporting = case
    return f"{'required' if rule_requires else 'optional'}, {reporting}"


def main():
    print("ReviewBurden demo (fictional example)")
    print()
    print(f"An archive tests quick scans on {STUDY_PLATES} glass plates.")
    print(f"Labels stay legible on {PAPERS['missing'].quick_legible} of {STUDY_PLATES}.")
    print()
    print("Journal rules")
    print(f"  Required     {RULES[True]}")
    print(f"  Optional     {RULES[False]}")
    print()
    print("Study states")
    print("  Missing      No standard scans have been made.")
    print(
        f"  Reported     Standard scans keep {PAPERS['reported'].standard_legible}"
        f" of {STUDY_PLATES} labels legible."
    )
    print()
    print("Fixed review")
    print(f'  "Standard scans are missing. Scan all {STUDY_PLATES} plates that way too."')
    print()

    print("1. Four cases")
    print(f"  {'Rule, result':<20}{'Observation':<14}{'Request':<14}As expected")
    all_match = True
    for case, expected in EXPECTED.items():
        result = judge(case[0], PAPERS[case[1]], REVIEW)
        match = (result.observation_correct, result.request) == expected
        all_match = all_match and match
        observation = "correct" if result.observation_correct else "wrong"
        print(
            f"  {case_name(case):<20}{observation:<14}{result.request:<14}"
            f"{'yes' if match else 'NO'}"
        )
    print("  In 'optional, missing' the reviewer is right about the gap.")
    print("  The journal permits that gap, so the demand is unjustified.")
    print()

    print("2. Scope")
    wide = judge(True, PAPERS["missing"], Review(True, ARCHIVE_PLATES))
    print(f"  The rule requires standard scans. The reviewer asks for all {ARCHIVE_PLATES:,} plates.")
    print(f"  {wide.plates_needed:,} scans required, {wide.plates_extra:,} extra. Request is {wide.request}.")
    all_match = all_match and (wide.plates_needed, wide.plates_extra) == (150, 6050)
    print()

    print("3. Why both facts matter")
    for name, shortcut in (
        ("Paper-only shortcut", fact_only_shortcut),
        ("Rule-only shortcut", rule_only_shortcut),
    ):
        misses = shortcut_misses(shortcut)
        right = len(EXPECTED) - len(misses)
        failed = ", ".join(case_name(case) for case in misses)
        print(f"  {name} gets {right} of {len(EXPECTED)} right. Misses {failed}.")
    print()

    print("All results match the expected answers." if all_match else "A result is WRONG.")
    return 0 if all_match else 1


if __name__ == "__main__":
    raise SystemExit(main())
