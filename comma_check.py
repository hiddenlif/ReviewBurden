"""Post hoc diagnostic: what do replies with three comma-separated answers score?

This rule was written after the first Phi condition returned many replies on one line with commas.
It was not planned for any run. It does not replace the strict primary score or the format check,
and neither of those scores changes.

The format check runs first. A reply that is still unusable is then recovered only when the whole
reply is one line with exactly three bare answer options, separated by commas, in the order the
prompt asked for. Case must match exactly. Spaces and tabs around an answer are allowed, as is
whitespace around the whole reply. A reply with any other text stays unusable, even if it opens
with three valid answers. All 96 prompts stay in every count.

Run: python comma_check.py followed by the six original run files or the four follow-up files
"""
import argparse
import csv
import sys
from pathlib import Path

import format_check
import open_suite as suite
from run_open import MODELS

FIELDNAMES = (
    "model", "precision", "order", "comma_recovered", "still_unusable",
    "comma_work", "comma_full_reply", "comma_quartets", "affected_quartets",
)


def split_commas(reply, case):
    """Return a labeled copy of a bare comma-separated reply, or None if it is anything else."""
    domain = suite.BY_NAME[case.domain]
    # Only spaces and tabs are removed here, so a line break inside the reply is never accepted.
    words = [word.strip(" \t") for word in reply.strip().split(",")]
    if len(words) != len(domain.question_order):
        return None
    if any(word not in domain.options[f] for f, word in zip(domain.question_order, words)):
        return None
    return "\n".join(f"{f}: {word}" for f, word in zip(domain.question_order, words))


def recover(replies):
    """Apply the format check, then the comma rule. Return (new replies, comma recoveries)."""
    recovered_replies, _ = format_check.relax(replies)
    recovered = 0
    for uid, _, case in suite.build():
        reply = recovered_replies.get(uid)
        if reply is None or suite.parse(reply, case) is not None:
            continue
        labeled = split_commas(reply, case)
        if labeled is not None:
            recovered_replies[uid] = labeled
            recovered += 1
    return recovered_replies, recovered


def summary(alias, precision, order, replies):
    """One row of counts after both steps, scored by open_suite.score on all 96 prompts."""
    recovered_replies, recovered = recover(replies)
    result = suite.score(recovered_replies)
    return dict(
        model=MODELS[alias][0], precision=precision, order=order,
        comma_recovered=recovered,
        still_unusable=result["replies"]["malformed"] + result["replies"]["missing"],
        comma_work=result["work_all"]["right"],
        comma_full_reply=result["full_reply"]["right"],
        comma_quartets=result["primary_work_quartets"]["right"],
        affected_quartets=result["quartets_with_an_unusable_reply"],
    )


def main():
    parser = argparse.ArgumentParser(
        description="Post hoc check of comma-separated answers. The strict score stays primary.")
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
