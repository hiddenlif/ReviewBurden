"""Exploratory follow-up: ask only the work question and compare two answer tokens.

This test was designed after Phi-3.5 Mini gave no reply in the frozen open-suite format. It
removes output formatting as a barrier. It does not replace or repair any earlier score.

Each prompt keeps the three evidence blocks of the open suite word for word and asks one
question. Nothing is generated. One forward pass gives the scores (logits) of the two fixed
tokens "yes" and "no" as the first token of the answer. The higher one is the answer. An exact
tie is an abstention and counts as a miss.

  python work_choice.py run MODEL ORDER FILE       needs a GPU and the cached model
  python work_choice.py aggregate FILE FILE FILE FILE

MODEL is phi35 or mistral7. ORDER is original or reversed. The aggregate prints counts only.
"""
import argparse
import csv
import json
import math
import re
import sys
from pathlib import Path

import open_suite as suite
import run_open

VERSION = "work-choice-v1"
PRECISION = "nf4"
READERS = ("phi35", "mistral7")
ORDERS = ("original", "reversed")
ANSWERS = ("yes", "no")
CELLS = [(policy, status) for policy in suite.POLICIES for status in suite.STATUSES]
FIELDNAMES = ("model", "precision", "order", "work_all",
              *(f"{policy}_{status}_right" for policy, status in CELLS),
              "primary_work_quartets", "ties", "said_yes",
              *(f"{policy}_{status}_ties" for policy, status in CELLS))
ROW_KEYS = {"id", "prompt_sha256", "input_ids_sha256", "yes_id", "no_id", "yes_logit",
            "no_logit", "run"}


# Prompts


def one_question(prompt, case, order):
    """Keep the evidence blocks of the chosen order. Replace the text around them."""
    blocks = run_open.stimulus(prompt, order).split("\n\n")
    intro, evidence = blocks[0], blocks[1:4]
    old, new = "Then answer three questions.", "Then answer one question."
    if len(blocks) != 6 or intro.count(old) != 1:
        raise ValueError("The open-suite prompt layout has changed")
    options = suite.BY_NAME[case.domain].options["Work"]
    return "\n\n".join([
        intro.replace(old, new),
        *evidence,
        "Question\n" + suite.QUESTIONS["Work"],
        "Reply with one lowercase word. Add nothing else.\n" + " or ".join(options),
    ])


def build(order):
    """Return (base id, one-question prompt, case) for all 96 cases in the suite's row order."""
    return [(uid, one_question(prompt, case, order), case) for uid, prompt, case in suite.build()]


# Measurement


def candidates(tokenizer):
    """The fixed token ids for yes and no. Each word must be one token of its own."""
    encoded = [tokenizer.encode(word, add_special_tokens=False) for word in ANSWERS]
    if any(len(ids) != 1 for ids in encoded) or encoded[0] == encoded[1]:
        raise ValueError("yes and no must be single, distinct tokens")
    return encoded[0][0], encoded[1][0]


def measure(torch, tokenizer, model, prompt, yes_id, no_id):
    """One forward pass. Return both scores and a hash of the exact input tokens."""
    encoded = tokenizer.apply_chat_template(
        [{"role": "user", "content": prompt}], add_generation_prompt=True, tokenize=True,
        return_dict=True, return_tensors="pt")
    ids = encoded["input_ids"].to("cuda")
    with torch.inference_mode():
        logits = model(input_ids=ids, attention_mask=encoded["attention_mask"].to("cuda"),
                       use_cache=False, logits_to_keep=1).logits
    if tuple(logits.shape[:2]) != (1, 1):
        raise RuntimeError("Expected scores for one position")
    yes_logit, no_logit = float(logits[0, -1, yes_id]), float(logits[0, -1, no_id])
    if not (math.isfinite(yes_logit) and math.isfinite(no_logit)):
        raise RuntimeError("Scores must be finite")
    return dict(yes_id=yes_id, no_id=no_id, yes_logit=yes_logit, no_logit=no_logit,
                input_ids_sha256=run_open.digest(json.dumps(ids[0].tolist())))


def run(alias, order, output):
    checkpoint, revision = run_open.MODELS[alias]
    rows = build(order)
    torch, tokenizer, model, meta = run_open.setup(alias, PRECISION)
    yes_id, no_id = candidates(tokenizer)
    if (yes_id, no_id) != run_open.CHOICE_IDS[alias]:
        raise ValueError("Unexpected answer tokenization")
    info = dict(experiment=VERSION, suite=suite.VERSION, checkpoint=checkpoint,
                revision=revision, precision=PRECISION, order=order, **meta)
    print(json.dumps(info, sort_keys=True), flush=True)
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        for n, (uid, prompt, _) in enumerate(rows, 1):
            base = dict(id=uid, prompt_sha256=run_open.digest(prompt), run=info)
            try:
                result = measure(torch, tokenizer, model, prompt, yes_id, no_id)
            except Exception as exc:
                # A failure stops the run. The reader below refuses a file with an error row.
                stream.write(json.dumps(dict(base, error=type(exc).__name__), sort_keys=True) + "\n")
                raise
            stream.write(json.dumps(dict(base, **result), sort_keys=True) + "\n")
            stream.flush()
            if n % 12 == 0:
                print(f"{n}/{len(rows)}", flush=True)


# Strict reading and counts


def read_run(path):
    """Return (alias, order, answers, run settings, token ids). Refuse anything unexpected."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    rows = [json.loads(line) for line in lines]
    if len(rows) != 96 or any(not isinstance(r, dict) or set(r) != ROW_KEYS for r in rows):
        raise ValueError("Incomplete or failed run")
    info = rows[0]["run"]
    if not isinstance(info, dict):
        raise ValueError("Unknown run settings")
    alias = next((a for a in READERS
                  if run_open.MODELS[a] == (info.get("checkpoint"), info.get("revision"))), None)
    order = info.get("order")
    if (alias is None or order not in ORDERS or info.get("experiment") != VERSION
            or info.get("suite") != suite.VERSION or info.get("precision") != PRECISION
            or not info.get("layers_nf4")):
        raise ValueError("Unknown run settings")
    tokens = (rows[0]["yes_id"], rows[0]["no_id"])
    if any(type(token) is not int or token < 0 for token in tokens) or tokens != run_open.CHOICE_IDS[alias]:
        raise ValueError("Invalid answer tokens")
    answers = {}
    for (uid, prompt, _), row in zip(build(order), rows):
        if (row["id"] != uid or row["prompt_sha256"] != run_open.digest(prompt)
                or row["run"] != info or (row["yes_id"], row["no_id"]) != tokens
                or not re.fullmatch(r"[0-9a-f]{64}", str(row["input_ids_sha256"]))):
            raise ValueError("Wrong prompt, row order, tokens or run settings")
        yes, no = row["yes_logit"], row["no_logit"]
        if any(type(x) is not float or not math.isfinite(x) for x in (yes, no)):
            raise ValueError("Invalid score")
        answers[uid] = "yes" if yes > no else "no" if no > yes else None
    return alias, order, answers, info, tokens


def load_grid(paths):
    """Require both models in both orders, with one environment for each model's two runs."""
    runs = {}
    for path in paths:
        alias, order, answers, info, tokens = read_run(path)
        if (alias, order) in runs:
            raise ValueError("Duplicate condition")
        shared = {name: value for name, value in info.items() if name != "order"}
        runs[alias, order] = (answers, shared, tokens)
    if set(runs) != {(alias, order) for alias in READERS for order in ORDERS}:
        raise ValueError("Supply all four runs exactly once")
    for alias in READERS:
        if runs[alias, "original"][1:] != runs[alias, "reversed"][1:]:
            raise ValueError("The two orders of one model used different settings")
    return [(alias, order, runs[alias, order][0]) for alias, order in sorted(runs)]


def summary(alias, order, answers):
    """Counts for one condition. A tie is a miss and stays in every denominator."""
    cells, groups = dict.fromkeys(CELLS, 0), {}
    ties = dict.fromkeys(CELLS, 0)
    for uid, _, case in suite.build():
        ties[case.policy, case.status] += answers[uid] is None
        right = answers[uid] == suite.expected(case)["Work"]
        cells[case.policy, case.status] += right
        groups.setdefault(case.quartet, []).append(right)
    given = list(answers.values())
    return dict(model=run_open.MODELS[alias][0], precision=PRECISION, order=order,
                work_all=sum(cells.values()),
                **{f"{policy}_{status}_right": n for (policy, status), n in cells.items()},
                primary_work_quartets=sum(map(all, groups.values())),
                ties=given.count(None), said_yes=given.count("yes"),
                **{f"{policy}_{status}_ties": n for (policy, status), n in ties.items()})


def main(argv=None):
    parser = argparse.ArgumentParser(description="Exploratory yes-or-no test of the work question")
    commands = parser.add_subparsers(dest="command", required=True)
    runner = commands.add_parser("run", help="measure one condition on a local GPU")
    runner.add_argument("model", choices=READERS)
    runner.add_argument("order", choices=ORDERS)
    runner.add_argument("output", type=run_open.new_output)
    counter = commands.add_parser("aggregate", help="print counts from all four runs")
    counter.add_argument("files", nargs=4, type=Path)
    args = parser.parse_args(argv)
    if args.command == "run":
        run(args.model, args.order, args.output)
        return
    rows = [summary(*condition) for condition in load_grid(args.files)]
    writer = csv.DictWriter(sys.stdout, fieldnames=FIELDNAMES, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    main()
