"""Run or verify the claim-narrowing exercise offline. Aggregate export contains counts only."""
import argparse
import csv
import json
import math
from pathlib import Path
import re
import sys

import open_suite
import run_open
import transfer
import work_choice


def settings(model):
    checkpoint, revision = run_open.MODELS[model]
    return dict(model=checkpoint, revision=revision, exercise=transfer.VERSION,
                precision="nf4", tokens=list(run_open.CHOICE_IDS[model]),
                prompts=open_suite.fingerprint(transfer.prompt_lines()))


def run(model, output):
    info = settings(model)
    torch, tokenizer, reader, environment = run_open.setup(model, "nf4")
    ids = work_choice.candidates(tokenizer)
    if list(ids) != info["tokens"]:
        raise ValueError("The pinned tokenizer uses different answer tokens")
    rows = transfer.build()
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(dict(settings=info, environment=environment)) + "\n")
        for number, (uid, prompt, _) in enumerate(rows, 1):
            record = dict(id=uid, prompt_sha256=run_open.digest(prompt))
            try:
                record.update(work_choice.measure(torch, tokenizer, reader, prompt, *ids))
            except Exception as exc:
                stream.write(json.dumps(dict(record, error=type(exc).__name__)) + "\n")
                raise
            stream.write(json.dumps(record, allow_nan=False) + "\n")
            stream.flush()
            if number % 32 == 0:
                print(f"{number}/{len(rows)}", flush=True)


def read(path):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    if len(lines) != 257:
        raise ValueError("Expected a header and 256 records")
    head = json.loads(lines[0])
    model = next((m for m in run_open.CHOICE_IDS if head.get("settings") == settings(m)), None)
    if model is None or head["environment"]["layers_nf4"] <= 0:
        raise ValueError("Unrecognized model settings or prompt set")
    answers = {}
    for line, (uid, prompt, _) in zip(lines[1:], transfer.build()):
        r = json.loads(line)
        if (set(r) != {"id", "prompt_sha256", "input_ids_sha256", "yes_id", "no_id",
                       "yes_logit", "no_logit"} or r["id"] != uid
                or r["prompt_sha256"] != run_open.digest(prompt)
                or not re.fullmatch("[0-9a-f]{64}", r["input_ids_sha256"])
                or (r["yes_id"], r["no_id"]) != run_open.CHOICE_IDS[model]):
            raise ValueError("Mismatch in record, condition, order or answer tokens")
        yes, no = r["yes_logit"], r["no_logit"]
        if not all(type(x) is float and math.isfinite(x) for x in (yes, no)):
            raise ValueError("Expected two finite logits")
        answers[uid] = "yes" if yes > no else "no" if no > yes else None
    return model, answers


def aggregate(paths):
    results = {}
    for path in paths:
        model, answers = read(path)
        if model in results:
            raise ValueError("Duplicate checkpoint")
        results[model] = dict(model=run_open.MODELS[model][0], **transfer.summary(answers))
    if set(results) != set(run_open.CHOICE_IDS):
        raise ValueError("Expected all four checkpoints")
    return [results[m] for m in run_open.CHOICE_IDS]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("run")
    one.add_argument("model", choices=run_open.CHOICE_IDS)
    one.add_argument("output", type=run_open.new_output)
    table = sub.add_parser("aggregate")
    table.add_argument("paths", type=Path, nargs=4)
    args = parser.parse_args()
    try:
        if args.command == "run":
            run(args.model, args.output)
            return
        rows = aggregate(args.paths)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.error(str(exc))
    writer = csv.DictWriter(sys.stdout, fieldnames=("model", *transfer.SIZES), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    main()
