"""Compare work answers under original and reversed evidence order."""
import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

from aggregate_open import load_grid
from run_open import MODELS
from open_suite import build, parse


def compare(original, reversed_order):
    counts = Counter()
    for uid, _, case in build():
        pair = [parse(replies[uid], case) if replies.get(uid) is not None else None
                for replies in (original, reversed_order)]
        if None in pair:
            counts["unusable"] += 1
        else:
            counts[pair[0]["Work"] + "_to_" + pair[1]["Work"]] += 1
    return {k: counts[k] for k in ("yes_to_yes", "no_to_no", "yes_to_no", "no_to_yes", "unusable")}


def paired_rows(runs):
    groups = {}
    for model, precision, order, replies in runs:
        group = groups.setdefault((model, precision), {})
        if order in group:
            raise ValueError("duplicate order")
        group[order] = replies
    for (model, precision), group in sorted(groups.items()):
        if group.keys() != {"original", "reversed"}:
            raise ValueError("both orders required for each model and precision")
        yield dict(model=MODELS[model][0], precision=precision, **compare(group["original"], group["reversed"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    rows = list(paired_rows(load_grid(args.files)))
    writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    main()
