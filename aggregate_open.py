"""Check run_open.py logs and print counts, without exporting any reply text.

  python aggregate_open.py LOG LOG ...    CSV from six original or four follow-up logs
  python aggregate_open.py --detail LOG   JSON for one complete or partial log
"""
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
    """Return the runs in one whole grid. Both orders of a model must share all other settings."""
    return [run for run, _ in read_grid(files)]


def read_grid(files):
    files = list(files)
    logs = [load_log(p) for p in files]
    runs = [complete(p, *log) for p, log in zip(files, logs)]
    conditions = {r[:3] for r in runs}
    if len(conditions) != len(runs) or conditions not in (PLANNED, FOLLOWUP):
        raise ValueError("Supply either all six original runs or all four follow-up runs exactly once")
    settings = {}
    for (model, precision, _, _), (_, info, _, _) in zip(runs, logs):
        first = settings.setdefault((model, precision), info)
        changed = sorted(k for k in first.keys() | info.keys()
                         if k != "order" and (k not in first or k not in info or first[k] != info[k]))
        if changed:
            raise ValueError(f"The two orders of {model} {precision} differ in: {', '.join(changed)}")
    return sorted((run, log[3]) for run, log in zip(runs, logs))


def read_run(path):
    """Return (model, precision, order, replies) for one complete run without failures."""
    return complete(path, *load_log(path))


def complete(path, run, info, failures, capped):
    name, total = Path(path).name, len(suite.build())
    if len(run[3]) != total:
        raise ValueError(f"{name}: incomplete run with {len(run[3])} of {total} records. "
                         "Use --detail to count the rest as misses")
    if failures:
        raise ValueError(f"{name}: failed run. Use --detail to count failures as misses")
    return run


def load_log(path):
    """Verify every record in one log. Return (run, settings, failures, capped count).

    A run is (model, precision, order, replies). A recorded failure has a null reply. Omitted
    prompts have no entry. Any record that cannot be verified makes the whole log invalid.
    """
    name = Path(path).name
    try:
        lines = Path(path).read_text(encoding="utf-8-sig").split("\n")
    except UnicodeDecodeError:
        raise ValueError(f"{name}: not a UTF-8 text file") from None
    if lines[-1] == "":
        lines.pop()
    if not lines:
        raise ValueError(f"{name}: no records")
    cases = {uid: (n, text) for n, (uid, text, _) in enumerate(suite.build())}
    info, last, replies, failures, capped = None, -1, {}, {}, 0
    for number, line in enumerate(lines, 1):
        def bad(reason):
            return ValueError(f"{name}, line {number}: {reason}")

        try:
            row = json.loads(line)
        except ValueError:
            raise bad("damaged or cut-off record. Keep this log unchanged. To score the other "
                      "records, use a copy without this line") from None
        if not isinstance(row, dict) or not {"id", "run", "prompt_sha256", "reply"} <= row.keys():
            raise bad("not a run_open.py record")
        if info is None:
            info = row["run"]
            problem = settings_problem(info)
            if problem:
                raise bad(problem)
        if row["run"] != info:
            raise bad("run settings differ from the first record")
        uid, reply = row["id"], row["reply"]
        if not isinstance(uid, str) or uid not in cases:
            raise bad("unknown id")
        position, text = cases[uid]
        if position <= last:
            raise bad("repeated id or wrong row order")
        last = position
        if row["prompt_sha256"] != digest(stimulus(text, info["order"])):
            raise bad("prompt hash does not match this id and evidence order")
        if "error" in row:
            # The runner records only an exception name. Refuse free text here.
            error = row["error"]
            if reply is not None or not isinstance(error, str) or not error.isidentifier():
                raise bad("invalid failure record")
            failures[uid] = error
        elif not isinstance(reply, str):
            raise bad("neither a text reply nor a recorded failure")
        else:
            tokens = row.get("tokens")
            if (not isinstance(tokens, list) or not 1 <= len(tokens) <= LIMIT
                    or not all(type(t) is int and t >= 0 for t in tokens)
                    or any(t in info["stops"] for t in tokens[:-1])):
                raise bad("invalid completion tokens")
            if tokens[-1] not in info["stops"]:
                if len(tokens) < LIMIT:
                    raise bad("completion has no stop token before the cap")
                capped += 1
        replies[uid] = reply
    model = next(k for k, pair in MODELS.items() if pair == (info["checkpoint"], info["revision"]))
    return (model, info["precision"], info["order"], replies), info, failures, capped


def settings_problem(info):
    """Return a reason to refuse these run settings, or None. run_open.py writes every field."""
    def is_count(value):
        return type(value) is int and value >= 0

    def is_name(value):
        return isinstance(value, str) and value != ""

    if not isinstance(info, dict):
        return "run settings are missing"
    if (info.get("checkpoint"), info.get("revision")) not in MODELS.values():
        return "unknown checkpoint or revision"
    if info.get("order") not in ("original", "reversed"):
        return "unknown evidence order"
    if info.get("suite") != suite.VERSION or info.get("limit") != LIMIT:
        return "different suite version or token limit"
    layers, precision = info.get("layers_nf4"), info.get("precision")
    if precision not in ("nf4", "bf16"):
        return "unknown precision"
    if not is_count(layers) or (layers > 0) != (precision == "nf4"):
        return f"4-bit layer count is missing or does not match {precision}"
    packages, stops = info.get("packages"), info.get("stops")
    if (not all(is_name(info.get(k)) for k in ("python", "gpu", "cuda"))
            or not isinstance(packages, dict) or not packages
            or not all(is_name(v) for v in packages.values())):
        return "software or GPU details are missing"
    if (not isinstance(stops, list) or not stops or not all(map(is_count, stops))
            or not is_count(info.get("pad"))):
        return "stop or padding tokens are missing"
    return None


def detail(path):
    """Score one verified log. Failed and omitted prompts stay in every denominator as misses."""
    (*_, replies), info, failures, capped = load_log(path)
    omitted = [uid for uid, _, _ in suite.build() if uid not in replies]
    return dict(
        run=info, capped=capped,
        records=dict(expected=len(replies) + len(omitted), recorded=len(replies),
                     answered=len(replies) - len(failures), failed=len(failures),
                     omitted=len(omitted), complete=not failures and not omitted),
        failures=[dict(id=uid, error=error) for uid, error in failures.items()],
        omitted_ids=omitted,
        scores=suite.score(replies))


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


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check run_open.py logs and print counts")
    parser.add_argument("files", nargs="*", type=Path, metavar="LOG",
                        help="all six original or all four follow-up logs, printed as CSV")
    parser.add_argument("--detail", type=Path, metavar="LOG",
                        help="one complete or partial log, printed as JSON")
    args = parser.parse_args(argv)
    if bool(args.files) == (args.detail is not None):
        parser.error("supply either the logs of a whole grid or --detail with one log")
    try:
        if args.detail is not None:
            print(json.dumps(detail(args.detail), indent=2))
            return
        rows = [dict(summary(*r), capped=n) for r, n in read_grid(args.files)]
    except (OSError, ValueError) as error:
        parser.exit(2, f"error: {error}\n")
    writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    main()
