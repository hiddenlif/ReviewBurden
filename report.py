"""Rebuild the result tables from aggregate counts. No model or private records needed."""

import argparse
import csv
from collections import defaultdict
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODELS = ("3B", "7B")
SAMPLES = {"development": 35, "primary": 35, "secondary": 84}
ARMS = ("neutral", "checklist", "alone", "policy_first", "count_first")
SETS = 216


def read_csv(path, header):
    with path.open(encoding="ascii", newline="") as stream:
        rows = csv.reader(stream)
        if next(rows, None) != header.split():
            raise ValueError(f"Unexpected header in {path.name}")
        yield from rows


def read_counts(path, header, keys, limits):
    table = {}
    for a, b, *values in read_csv(path, header):
        if (a, b) in table:
            raise ValueError(f"Duplicate row in {path.name}")
        counts = tuple(map(int, values))
        if len(counts) != len(limits) or any(x < 0 or x > n for x, n in zip(counts, limits)):
            raise ValueError(f"Out-of-range counts in {path.name}")
        table[a, b] = counts
    if table.keys() != set(keys):
        raise ValueError(f"Unexpected comparison in {path.name}")
    return table


def group_policy(path):
    """Count successes on each pair and on the intersection, preserving dependence."""
    groups = defaultdict(dict)
    header = ("model condition missing_permissive missing_strict "
              "reported_permissive reported_strict frequency")
    for model, arm, a, b, c, d, n in read_csv(path, header):
        patterns = groups[model, arm]
        bits = tuple(map(int, (a, b, c, d)))
        if not set(bits) <= {0, 1} or bits in patterns or int(n) <= 0:
            raise ValueError("Invalid or repeated correctness pattern")
        patterns[bits] = int(n)
    if groups.keys() != set(product(MODELS, ARMS)):
        raise ValueError("Unexpected policy conditions")
    summary = {}
    for key, patterns in groups.items():
        if sum(patterns.values()) != SETS:
            raise ValueError(f"Expected {SETS} sets for {key}")
        switches = sum(n for bits, n in patterns.items() if all(bits[:2]))
        complete = sum(n for bits, n in patterns.items() if all(bits[2:]))
        all_four = patterns.get((1, 1, 1, 1), 0)
        strict_misses = sum(n for bits, n in patterns.items() if not bits[3])
        summary[key] = switches, complete, all_four, strict_misses
    return summary


def render(folder):
    scores = read_counts(folder / "scores.csv", "sample model matched constant answers",
                         product(SAMPLES, MODELS), (84, 84, 84))
    policy = group_policy(folder / "policy_patterns.csv")
    keys = list(product(MODELS, ARMS[:3]))
    facts = read_counts(folder / "facts.csv",
                        "model condition number judgment both_number_wrong both_wrong",
                        keys, (72, 72, 72, 72))
    swaps = read_counts(folder / "swaps.csv",
                        "model condition pages table_pairs review_pairs blocks",
                        keys, (288, 144, 144, 72))
    lines = ["# ReviewBurden results", "",
             "Generated from [aggregate counts](data/). See [Methods](METHODS.md) "
             "for definitions and limits.", ""]

    def table(title, note, columns, rows):
        lines.extend(["## " + title, "", note, ""])
        lines.append("| " + " | ".join(columns) + " |")
        lines.append("| " + " | ".join(["---"] * len(columns)) + " |")
        for row in rows:
            lines.append("| " + " | ".join(map(str, row)) + " |")
        lines.append("")

    summary = []
    for s, n in SAMPLES.items():
        a, b = (scores[s, model] for model in MODELS)
        if a[1:] != b[1:] or a[2] != n or max(a + b) > n:
            raise ValueError(f"Inconsistent denominator or reference in {s}")
        summary.append([s.title(), a[0], b[0], a[1], n])
    table("Two fictional studies",
          "The constant reference uses the most frequent answer for each question "
          "after seeing the key. Scores count matches.",
          ["Sample", "3B", "7B", "Constant", "Answers per model"], summary)
    decisions = read_counts(folder / "publication.csv",
                            "model sample required_yes required_no optional_yes optional_no",
                            product(MODELS, ["heldout"]), (1, 1, 16, 16))
    publication = []
    for model in MODELS:
        tp, fn, fp, tn = decisions[model, "heldout"]
        if tp + fn != 1 or fp + tn != 16:
            raise ValueError("The held-out publication counts must cover 1 required and 16 optional")
        publication.append([model, tp, fn, fp, tn, tp + tn])
    table("Publication decisions on the held-out paper",
          "One question across five primary and twelve secondary pages. Each reader saw the "
          "same 17 cases. Only one required more work. These decisions already contribute "
          "to the totals above.",
          ["Model", "Required, said yes", "Required, said no", "Optional, said yes",
           "Optional, said no", "Matches / 17"], publication)
    table("Exploratory policy checks",
          "Each column is out of 216. A set passes only if both pairs pass. "
          "Strict misses count errors under the strict policy when work was already complete. "
          "Lower is better in that column.",
          ["Model", "Condition", "Switch pairs", "Completed pairs", "All four", "Strict misses"],
          ([s, arm.replace("_", " "), *policy[s, arm]] for s, arm in product(MODELS, ARMS)))
    table("Exploratory factual checks",
          "Each column counts pairs with both judgments correct out of 72. "
          "The final two columns share their confirming pages.",
          ["Model", "Condition", "Number only", "Judgment only",
           "Both claimed, number wrong", "Both claimed, both wrong"],
          ([s, arm, *facts[s, arm]] for s, arm in keys))
    table("Exploratory row swaps",
          "An entire block passes only when all four judgments are right. The pairs overlap.",
          ["Model", "Condition", "Pages / 288", "Table pairs / 144",
           "Review pairs / 144", "Blocks / 72"],
          ([s, arm, *swaps[s, arm]] for s, arm in keys))
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare with the saved report")
    args = parser.parse_args()
    report = render(ROOT / "data")
    output = ROOT / "RESULTS.md"
    if args.check:
        if report != output.read_text(encoding="utf-8"):
            raise SystemExit("RESULTS.md differs from the aggregate data.")
        print("All tables match the aggregate data.")
    else:
        output.write_text(report, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
