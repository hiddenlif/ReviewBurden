"""Local NF4 inference and aggregate export for the two-journal exercise."""
import argparse
import csv
import json
import math
import re
import sys
from pathlib import Path

import open_suite
import run_open
import scope_cases as cases
from work_choice import candidates, measure

# Each pair is the tokenizer's encoding of isolated lowercase "yes" and "no".
TOKENS = run_open.CHOICE_IDS
GRID = {(alias, order) for alias in TOKENS for order in cases.ORDERS}


def settings(alias, order):
    model, revision = run_open.MODELS[alias]
    return dict(model=model, revision=revision, precision="nf4", order=order,
                suite=open_suite.VERSION, exercise=cases.VERSION, tokens=list(TOKENS[alias]),
                prompts=open_suite.fingerprint(cases.prompt_lines(order)))


def run(alias, order, path):
    info = settings(alias, order)
    rows = cases.build(order)
    torch, tokenizer, model, env = run_open.setup(alias, "nf4")
    tokens = candidates(tokenizer)
    if tokens != TOKENS[alias]:
        raise ValueError("Unexpected answer tokenization")
    print(json.dumps(info), flush=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps({"settings": info, "environment": env}) + "\n")
        for n, (uid, prompt, _) in enumerate(rows, 1):
            record = dict(id=uid, prompt_sha256=run_open.digest(prompt))
            try:
                record.update(measure(torch, tokenizer, model, prompt, *tokens))
            except Exception as error:
                stream.write(json.dumps(dict(record, error=type(error).__name__)) + "\n")
                raise
            stream.write(json.dumps(record, allow_nan=False) + "\n")
            stream.flush()
            if n % 48 == 0:
                print(f"{n}/{len(rows)}", flush=True)


def read(path):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    if len(lines) != 865:
        raise ValueError("Expected a header and 864 records")
    header = json.loads(lines[0])
    meta = header["settings"]
    order = meta["order"]
    alias = next((m for m in TOKENS if run_open.MODELS[m][0] == meta["model"]), None)
    if (alias, order) not in GRID or settings(alias, order) != meta:
        raise ValueError("Unrecognized checkpoint, inputs or condition")
    if header["environment"]["layers_nf4"] <= 0:
        raise ValueError("Expected NF4")
    answers = {}
    for (uid, prompt, _), line in zip(cases.build(order), lines[1:]):
        row = json.loads(line)
        if (set(row) != {"id", "prompt_sha256", "input_ids_sha256", "yes_id", "no_id",
                         "yes_logit", "no_logit"}
                or row["id"] != uid or row["prompt_sha256"] != run_open.digest(prompt)
                or not re.fullmatch("[a-f0-9]{64}", row["input_ids_sha256"])
                or (row["yes_id"], row["no_id"]) != TOKENS[alias]):
            raise ValueError("Record mismatch or failed inference")
        yes, no = row["yes_logit"], row["no_logit"]
        if not all(type(x) is float and math.isfinite(x) for x in (yes, no)):
            raise ValueError("Expected finite scores")
        answers[uid] = "yes" if yes > no else "no" if no > yes else None
    return alias, order, answers, header["environment"]


def aggregate(paths):
    rows = {}
    environments = {}
    for path in paths:
        alias, order, answers, env = read(path)
        if (alias, order) in rows or environments.setdefault(alias, env) != env:
            raise ValueError("Duplicate condition or different environments within a checkpoint")
        counts = cases.summary(order, answers)
        rows[alias, order] = dict(model=run_open.MODELS[alias][0], order=order, **counts)
    if set(rows) != GRID:
        raise ValueError("Expected both orders for all four checkpoints")
    return [rows[k] for k in sorted(rows)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("run")
    one.add_argument("model", choices=TOKENS)
    one.add_argument("order", choices=cases.ORDERS)
    one.add_argument("output", type=run_open.new_output)
    table = sub.add_parser("aggregate")
    table.add_argument("paths", nargs=len(GRID), type=Path)
    args = parser.parse_args()
    if args.command == "run":
        run(args.model, args.order, args.output)
    else:
        rows = aggregate(args.paths)
        writer = csv.DictWriter(sys.stdout, fieldnames=["model", "order", *cases.COUNTS],
                                lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
