"""Rebuild the tables for the two-journal exercise from aggregate data."""
import argparse
import csv
from pathlib import Path

import open_suite
import run_open
import scope_cases

ROOT = Path(__file__).resolve().parent
LABELS = {"qwen3": "Qwen 3B", "qwen7": "Qwen 7B", "phi35": "Phi Mini", "mistral7": "Mistral 7B"}


def read(path):
    aliases = {run_open.MODELS[k][0]: k for k in LABELS}
    results = {}
    with path.open(encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ["model", "order", *scope_cases.COUNTS]:
            raise ValueError("Unexpected headers")
        for row in reader:
            key = (aliases.get(row.pop("model")), row.pop("order"))
            if key in results or None in row:
                raise ValueError("Duplicate or misaligned row")
            n = {k: int(v) for k, v in row.items()}
            validate(n)
            results[key] = n
    conditions = [(m, order) for m in LABELS for order in scope_cases.ORDERS]
    if set(conditions) != set(results):
        raise ValueError("Expected eight conditions")
    return [(LABELS[m], order, results[m, order]) for m, order in conditions]


def validate(n):
    def require(test):
        if not test:
            raise ValueError("Inconsistent count in the two-journal table")

    require(all(v >= 0 for v in n.values()))
    for kind, size in (("scope", 768), ("baseline", 96)):
        require(max(n[kind + "_work"], n[kind + "_yes"]) + n[kind + "_ties"] <= size)
    for prefix, relations, size, limit in (("baseline_", ("",), 24, "baseline_work"),
                                            ("", ("agree_", "conflict_"), 96, "scope_work")):
        cells = [n[prefix + policy + "_" + relation + status]
                 for policy in ("narrow", "strict") for relation in relations
                 for status in ("missing", "supplied")]
        require(max(cells) <= size and sum(cells) == n[limit])
    require(n["baseline_groups"] <= 24)
    require(max(0, n["baseline_work"] - 72) <= n["baseline_groups"] <= n["baseline_work"] // 4)
    for suffixes, size in ((("first", "last"), 48), (("northfield", "eastbrook"), 48),
                           ([d.name for d in open_suite.DOMAINS], 16)):
        split = [n["switch_blocks_" + suffix] for suffix in suffixes]
        require(sum(split) == n["switch_blocks"] and max(split) <= size)
    switch, done, full = n["switch_blocks"], n["done_blocks"], n["full_blocks"]
    require(max(switch, done, n["name_pairs"]) <= 96)
    require(switch + done - 96 <= full <= min(switch, done))
    require(4 * n["stable_sets"] <= full)
    for side in ("relevant_", "other_"):
        require(sum(n[side + k] for k in ("no_to_yes", "yes_to_no", "tied")) <= 192)
        require(n[side + "changed_when_done"] <= 192)


def render(path):
    rows = read(path)
    lines = ["# Two-journal results", "",
             "Generated from [aggregate counts](data/scope.csv). See the "
             "[protocol and shortcut readers](SCOPE_PROTOCOL.md). "
             "Each row reuses the same six topics. All scores are counts.", ""]

    def table(title, explanation, fields):
        lines.extend(["## " + title, "", explanation, "",
                      "| Reader | Order | " + " | ".join(label for label, _ in fields) + " |",
                      "| --- | --- | " + " | ".join("---:" for _ in fields) + " |"])
        for model, order, counts in rows:
            values = [str(counts[key]) for _, key in fields]
            lines.append("| " + " | ".join([model, order, *values]) + " |")
        lines.append("")

    table("Can the reader follow the right rule?",
          "Baseline counts correct decisions with one journal. Switch requires all four "
          "missing-check answers to be correct across both journals' policy combinations. "
          "First and last split that result by the position of the applicable journal. "
          "Done requires all four completed-check answers to be correct. Full requires both. "
          "Stable requires success in every position and under both names.",
          [("Baseline / 96", "baseline_work"), ("Switch / 96", "switch_blocks"),
           ("First / 48", "switch_blocks_first"), ("Last / 48", "switch_blocks_last"),
           ("Done / 96", "done_blocks"), ("Full / 96", "full_blocks"),
           ("Stable / 24", "stable_sets")])
    table("Which change moved the answer?",
          "Name pairs hold the policy lines fixed and change which journal applies. "
          "Both decisions must be correct. The other columns each cover 192 pairs with "
          "the check missing. The rule moves from permissive to strict. Only a change "
          "to the applicable rule should move a no to a yes. Ties count separately.",
          [("Name pairs / 96", "name_pairs"), ("Applicable no to yes", "relevant_no_to_yes"),
           ("Applicable yes to no", "relevant_yes_to_no"), ("Applicable tied", "relevant_tied"),
           ("Other no to yes", "other_no_to_yes"), ("Other yes to no", "other_yes_to_no"),
           ("Other tied", "other_tied")])
    table("What happens when the journals disagree?",
          "Each cell counts correct decisions out of 96. The table shows the applicable "
          "policy and the check's status. Only strict and missing requires yes. Comparing "
          "agreement with conflict changes only the other journal's rule.",
          [(f"{policy.title()} {status}, {relation}", f"{policy}_{relation}_{status}")
           for policy in ("narrow", "strict") for status in ("missing", "supplied")
           for relation in ("agree", "conflict")])
    table("Single-journal controls",
          "The four cells count correct answers. A yes is right only under strict policy "
          "with a missing check. Ties are misses in both exercises.",
          [(f"{p.title()} {s} / 24", f"baseline_{p}_{s}")
           for p in ("narrow", "strict") for s in ("missing", "supplied")] +
          [("Groups / 24", "baseline_groups"), ("Yes / 96", "baseline_yes"),
           ("Ties / 96", "baseline_ties")])
    table("Two-journal checks",
          "The first three columns count individual responses. The last two show "
          "how often changing just one policy moved a choice even after the work "
          "was complete. The middle columns split the primary score by journal. "
          "Pairs containing a tie stay in the denominator of 192 and cannot count as moves. "
          "The export does not give a separate pairwise tie count for completed work.",
          [("Correct / 768", "scope_work"), ("Yes / 768", "scope_yes"),
           ("Ties / 768", "scope_ties"), ("Northfield / 48", "switch_blocks_northfield"),
           ("Eastbrook / 48", "switch_blocks_eastbrook"),
           ("Applicable moved / 192", "relevant_changed_when_done"),
           ("Other moved / 192", "other_changed_when_done")])
    table("Switch blocks by topic",
          "Each topic has 16 blocks per condition. The topics also vary in wording and "
          "data layout, so differences cannot be attributed to topic alone.",
          [(d.name.title(), "switch_blocks_" + d.name) for d in open_suite.DOMAINS])
    values = {(model, order): counts for model, order, counts in rows}
    small = [values["Qwen 3B", order] for order in ("original", "reversed")]
    large = values["Qwen 7B", "original"]
    lines.extend([
        "## Reading the controls", "",
        "A constant no scores 576 of 768 and passes all 96 completed-work blocks. "
        "It misses every strict-policy case with work outstanding. "
        f"Qwen 3B matched {small[0]['scope_work']} decisions in the original order "
        f"and {small[1]['scope_work']} in the reversed order. "
        + ("It never chose yes in either order. Its high scores on completed work "
           "are consistent with a constant answer." if all(n["scope_yes"] == 0 for n in small)
           else "Compare the yes and tie counts with that constant answer."), "",
        f"Qwen 7B in the original order passed {large['baseline_groups']} of 24 single-journal "
        f"groups and {large['done_blocks']} of 96 completed-work blocks. "
        f"It got both answers right in {large['name_pairs']} of 96 pairs where only the "
        "submitting journal changed. A deterministic reader that ignores the submitting "
        "journal cannot pass those pairs. The [matched policy changes](RELATED_WORK.md#a-competing-explanation-to-test) "
        "also show that the irrelevant rule can move decisions.", "",
        "The longer prompts introduce names and extra instructions together. A weak baseline "
        "makes it harder to isolate the effect of the second journal. These are related synthetic "
        "examples with a provisional key. Two token scores cannot establish what a reader "
        "would write in an actual review.", ""])
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    expected = render(ROOT / "data" / "scope.csv")
    out = ROOT / "SCOPE_RESULTS.md"
    if args.check:
        if out.read_text(encoding="utf-8") != expected:
            raise SystemExit("Two-journal tables do not match")
        print("Two-journal tables match.")
    else:
        out.write_text(expected, encoding="utf-8", newline="\n")
