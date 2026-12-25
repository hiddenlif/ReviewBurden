"""Rebuild aggregate rows from completed run_open.py output, without exporting any text."""
import argparse
import csv
import json
import sys
from pathlib import Path

import open_suite as suite
from run_open import MODELS, LIMIT, digest, stimulus


PLANNED = {(model, precision, order)
           for model, precision in (("qwen3", "nf4"), ("qwen7", "nf4"), ("qwen3", "bf16"))
           for order in ("original", "reversed")}


FOLLOWUP = {(model, "nf4", order) for model in ("phi35", "mistral7")
            for order in ("original", "reversed")}


def load_grid(files):
    runs = [read_run(p) for p in files]
    conditions = {r[:3] for r in runs}
    if len(conditions) != len(runs) or conditions not in (PLANNED, FOLLOWUP):
        raise ValueError("Supply either all six original runs or all four follow-up runs exactly once")
    return sorted(runs)


def read_run(path):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    cases = suite.build()
    if len(lines) != len(cases):
        raise ValueError("Incomplete run. Use open_suite.py score to include missing rows")
    rows = [json.loads(line) for line in lines]
    info = rows[0]["run"]
    model = next((k for k, pair in MODELS.items()
                  if pair == (info["checkpoint"], info["revision"])), None)
    order, precision = info["order"], info["precision"]
    if (model is None or order not in ("original", "reversed")
            or precision not in ("bf16", "nf4") or info["suite"] != suite.VERSION
            or info["limit"] != LIMIT):
        raise ValueError("Unknown run settings")
    replies = {}
    for (uid, text, _), row in zip(cases, rows):
        if (row["id"] != uid or row["run"] != info
                or row["prompt_sha256"] != digest(stimulus(text, order))):
            raise ValueError("Wrong prompt, row order or run settings")
        if "error" in row or not isinstance(row.get("reply"), str):
            raise ValueError("Failed run. Use open_suite.py score to include failures")
        replies[uid] = row["reply"]
    return model, precision, order, replies


def summary(model, precision, order, replies):
    result = suite.score(replies)
    row = dict(model=MODELS[model][0], precision=precision, order=order)
    for key in ("primary_work_quartets", "work_all", "finding_all", "force_all", "full_reply"):
        row[key] = result[key]["right"]
    for field in ("finding", "force"):
        for level, value in result[field + "_control"].items():
            row[field + "_when_" + level] = value["right"]
    row.update(result["replies"])
    row["affected_quartets"] = result["quartets_with_an_unusable_reply"]
    for name, cell in result["work_cells"].items():
        prefix = name.replace(", ", "_")
        row[prefix + "_right"] = cell["right"]
        row[prefix + "_invalid"] = cell["said"]["none"]
    for name, value in result["quartets_by_domain"].items():
        row[name + "_quartets"] = value["right"]
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    rows = [summary(*r) for r in load_grid(args.files)]
    writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    main()
