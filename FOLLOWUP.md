# Testing the same cases on two more model families

This follow-up asks whether the earlier pattern of poor performance on matched groups also appears with two other instruction-tuned checkpoints. We chose the models and fixed the following analysis after seeing the Qwen results and before running either new reader.

| Runner alias | Checkpoint | Revision |
| --- | --- | --- |
| phi35 | [Phi-3.5 Mini Instruct](https://huggingface.co/microsoft/Phi-3.5-mini-instruct) | `2fe192450127e6a83f7441aef6e3ca586c338b77` |
| mistral7 | [Mistral 7B Instruct v0.3](https://huggingface.co/mistralai/Mistral-7B-Instruct-v0.3) | `c170c708c41dac9275d15a8fff4eca08d52bab71` |

## Design fixed for this follow-up

Each checkpoint receives all 96 [open prompts](OPEN_PROTOCOL.md) once in original order and once with the first and third evidence sections exchanged. That gives four conditions and 384 generations. The question order, response instructions and base IDs stay fixed. These are the same six fictional topics used for the Qwen evaluation.

Each call uses one fresh user message, the checkpoint's own template and generation stop tokens. We use the [earlier NF4 settings](EVALUATION.md), including bfloat16 computation, greedy decoding, seed zero and a 32-token cap. If a model has no padding token, the runner uses its first stop token. No example answers or scoring feedback enter the chat. Keep malformed and capped answers without retries. Retain failed attempts separately if a runtime failure interrupts a run.

The primary measure for each condition remains the count of groups with all four work decisions correct, out of 24. Report both orders separately. Include each work cell, finding and force accuracy, full replies, counts by topic and unusable answers. Count work decisions that change between orders only among pairs with two valid replies, alongside the number excluded.

The secondary [format check](format_check.py) was introduced after seeing the Qwen outputs. For both new readers it is specified in advance. It accepts three bare choices on separate lines in the requested order, preserving the original case and whitespace rules. It cannot replace the primary measure. No further repairs were planned at that point. After seeing the first Phi responses we added the separate [comma diagnostic](FAMILY_RESULTS.md#what-could-be-read-from-phis-replies). It does not change the original scores.

Compare to the [original NF4 results](OPEN_RESULTS.md) descriptively. Changing checkpoints also changes tokenization and native chat formatting. One checkpoint per additional family and one generation per prompt cannot isolate family or size effects. Reusing the same open cases adds no new held-out evidence.

## How to reproduce

Use the environment in the [reproduction guide](REPRODUCE.md). With both pinned checkpoints cached locally, run these commands in Bash from the repository root.

```sh
set -eu
out=$(mktemp -d)
echo "$out"
for model in phi35 mistral7
do
  for order in original reversed
  do
    python run_open.py "$model" "$order" "$out/$model-$order.jsonl"
  done
done
python aggregate_open.py "$out"/*.jsonl > "$out/family_scores.csv"
python compare_open.py "$out"/*.jsonl > "$out/family_order.csv"
python format_check.py "$out"/*.jsonl > "$out/family_format.csv"
diff -u data/family_scores.csv "$out/family_scores.csv"
diff -u data/family_order.csv "$out/family_order.csv"
diff -u data/family_format.csv "$out/family_format.csv"
```

The three files follow the [original CSV definitions](REPRODUCE.md). Keep the four follow-up files separate from the six original files when exporting. For the post hoc check, set `original` to the directory containing the six original logs and `out` to the directory above.

```sh
python comma_check.py "$original"/*.jsonl > "$out/comma-original.csv"
python comma_check.py "$out"/*.jsonl > "$out/comma-followup.csv"
cat "$out/comma-original.csv" > "$out/comma_check.csv"
tail -n +2 "$out/comma-followup.csv" >> "$out/comma_check.csv"
diff -u data/comma_check.csv "$out/comma_check.csv"
```
