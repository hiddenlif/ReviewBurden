"""Post hoc check: how much do missing answer labels change the open-suite scores?

This analysis was added after the first 7B condition returned many replies with the three
answers but no labels. It was planned only for the later Phi and Mistral follow-up. The strict score stays primary.

A reply that fails the strict format is recovered only when it holds exactly three bare answer
words, one per line, in the order the prompt asked for. Case must match exactly. Whitespace
follows the strict rules. Every other unusable reply stays unusable and stays in the counts.

Run: python format_check.py followed by six original or four follow-up log paths.
"""
import argparse
import csv
import sys
from pathlib import Path

import open_suite as suite
from run_open import MODELS

FIELDNAMES = (
    "model", "precision", "order", "bare_recovered", "still_unusable",
    "strict_work", "relaxed_work", "strict_full_reply", "relaxed_full_reply",
    "strict_quartets", "relaxed_quartets",
)


def add_labels(reply, case):
    """Return a labeled copy of a bare three-word reply, or None if it is anything else."""
    domain = suite.BY_NAME[case.domain]
    # The same whitespace steps as open_suite.parse.
    lines = [line.strip() for line in reply.replace("\r\n", "\n").strip().split("\n")]
    if len(lines) != len(domain.question_order):
        return None
    if any(word not in domain.options[f] for f, word in zip(domain.question_order, lines)):
        return None
    return "\n".join(f"{f}: {word}" for f, word in zip(domain.question_order, lines))


def relax(replies):
    """Return (new replies, number recovered). Only recovered replies differ from the input."""
    relaxed, recovered = dict(replies), 0
    for uid, _, case in suite.build():
        reply = replies.get(uid)
        if reply is None or suite.parse(reply, case) is not None:
            continue
        labeled = add_labels(reply, case)
        if labeled is not None:
            relaxed[uid] = labeled
            recovered += 1
    return relaxed, recovered


def summary(alias, precision, order, replies):
    """One row of counts. Both columns of each pair come from open_suite.score."""
    relaxed_replies, recovered = relax(replies)
    strict, relaxed = suite.score(replies), suite.score(relaxed_replies)
    row = dict(model=MODELS[alias][0], precision=precision, order=order,
               bare_recovered=recovered,
               still_unusable=relaxed["replies"]["malformed"] + relaxed["replies"]["missing"])
    for name, key in (("work", "work_all"), ("full_reply", "full_reply"),
                      ("quartets", "primary_work_quartets")):
        row["strict_" + name] = strict[key]["right"]
        row["relaxed_" + name] = relaxed[key]["right"]
    return row


def main():
    parser = argparse.ArgumentParser(
        description="Post hoc check of unlabeled answers. The strict score stays primary.")
    parser.add_argument("files", nargs="+", type=Path, help="six original or four follow-up files")
    args = parser.parse_args()
    if len(args.files) not in (4, 6):
        parser.error("expected six original files or four follow-up files")
    from aggregate_open import load_grid

    rows = [summary(*run) for run in load_grid(args.files)]
    writer = csv.DictWriter(sys.stdout, fieldnames=FIELDNAMES, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    main()
