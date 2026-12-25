# Reproducing the open evaluation

These instructions cover the original Qwen runs. The [Phi and Mistral follow-up](FOLLOWUP.md) uses the same environment and a separate set of output files.

[Protocol](OPEN_PROTOCOL.md) · [Run design](EVALUATION.md) · [Observed results](OPEN_RESULTS.md)

## Check the repository without models

From the repository root, use Python 3.10 or newer. No packages or network access are needed for these commands.

```sh
python -m unittest -q
python report.py --check
python scope_report.py --check
python open_suite.py baselines
```

These checks cover prompt construction, the provisional key, scoring, reference answers, run pairing, consistency of saved counts and the earlier aggregate report. They cannot prove that a particular model produced those counts. The earlier study can be checked only at the aggregate level.

## Run the open prompts locally

The optional runner needs a CUDA GPU with bfloat16 support. The measured setup used Linux under WSL, Python 3.12.15, an RTX 5060 Ti with 16 GB of memory and the following package versions. These are the versions used, without a guarantee of identical generations on other stacks.

| Package | Version |
| --- | --- |
| torch | 2.11.0+cu129 |
| transformers | 5.24.0 |
| bitsandbytes | 0.50.2 |
| accelerate | 1.16.0 |
| tokenizers | 0.23.3 |
| huggingface-hub | 2.4.0 |
| safetensors | 0.8.0 |
| numpy | 2.3.5 |

For the NF4 runs, bitsandbytes reported loading its CUDA 12.8 binary with the CUDA 12.9 build of PyTorch. The runner verifies the presence of 4-bit layers. The runner uses greedy decoding and verifies the selected tokens against the output logits.

The runner reads pinned Hugging Face snapshots from the local cache. It disables downloads and remote model code. Model weights and responses are excluded from this repository. Review each model's own terms on its model card before obtaining weights.

| Alias | Checkpoint | Revision |
| --- | --- | --- |
| qwen3 | [Qwen2.5-3B-Instruct](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct) | `aa8e72537993ba99e69dfaafa59ed015b17504d1` |
| qwen7 | [Qwen2.5-7B-Instruct](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct) | `a09a35458c702b33eeacc393d103063234e8bc28` |

Here the numbers in the aliases refer to model size. Both checkpoints are from Qwen2.5. The optional preparation step below uses the network and substantial disk space. Skip it if both revisions are already cached.

```sh
python - <<'PY'
from huggingface_hub import snapshot_download
from run_open import MODELS
# To prepare only the follow-up, use ("phi35", "mistral7") here.
for alias in ("qwen3", "qwen7"):
    model, revision = MODELS[alias]
    snapshot_download(model, revision=revision, allow_patterns=[
        "model-*.safetensors", "model.safetensors.index.json", "config.json",
        "generation_config.json", "tokenizer.json", "tokenizer.model", "tokenizer_config.json",
        "special_tokens_map.json", "added_tokens.json", "vocab.json", "merges.txt", "chat_template.jinja"
    ])
PY
```

Use a new output directory outside all Git checkouts. The Bash commands below run one condition at a time. Each invocation loads one checkpoint and makes 96 independent calls. No key, case ID, prior response or scoring feedback is included in the user message. The native Qwen template supplies its default system message. The runner records both the base ID and a hash of the actual text along with tokens, input token hash and run settings.

```sh
set -eu
out=$(mktemp -d)
echo "$out"
for order in original reversed
do
  python run_open.py qwen3 "$order" "$out/3-nf4-$order.jsonl"
done
for order in original reversed
do
  python run_open.py qwen7 "$order" "$out/7-nf4-$order.jsonl"
done
for order in original reversed
do
  python run_open.py qwen3 "$order" "$out/3-bf16-$order.jsonl" --precision bf16
done
python aggregate_open.py --detail "$out/3-nf4-original.jsonl" > "$out/detail.json"
python aggregate_open.py "$out"/*.jsonl > "$out/open_scores.csv"
python compare_open.py "$out"/*.jsonl > "$out/open_order.csv"
python format_check.py "$out"/*.jsonl > "$out/open_format.csv"
diff -u data/open_scores.csv "$out/open_scores.csv"
diff -u data/open_order.csv "$out/open_order.csv"
diff -u data/open_format.csv "$out/open_format.csv"
```

The last commands compare a new run to the recorded counts. Keep any discrepancies and inspect the per-condition detail before interpreting them. The CSV exporters require a complete set of six original or four follow-up conditions and check IDs, run settings and prompt hashes. Their inputs are local records, not authenticated transcripts. For one complete or partial runner log use `python aggregate_open.py --detail LOG`. It checks the model, settings, prompt hashes and row order. Omitted rows and recorded failures count as misses. The JSON includes the condition, a completeness flag and the scores. For a damaged line, keep the original log intact. A separate copy with only the intact records can be checked with this command. Document each omission and keep retries separate.

The simpler `open_suite.py score` is for outside readers supplying just IDs and answers. It cannot verify model identity, prompt hashes or run settings. The examples here use Bash on Linux. On other systems compare parsed CSV fields or normalize line endings first.

## Additional two-choice checks

After setting up the same environment, follow the [Work comparison](WORK_CHOICE.md), [two-journal protocol](SCOPE_PROTOCOL.md) and [claim-narrowing plan](TRANSFER_PLAN.md) for their separate commands. Each uses a new output directory. The two-journal and claim-narrowing checks need all four revisions cached. Run the preparation loop above with `("qwen3", "qwen7", "phi35", "mistral7")` if you intend to reproduce all conditions. No training or example responses are required.

## Same-machine replay

The offline replay used a clean checkout, the cached checkpoints and the environment above. Commit `39c65f9f6d32` in the revised history preserves the same code and data for all 26 conditions. All 9,280 records matched their original records field by field. This included prompt and input token hashes, generated replies or two-token scores, and model settings. All ten re-exported CSVs matched after line-ending normalization.

| Exercise | Conditions | Records | Exported tables |
| --- | ---: | ---: | ---: |
| Qwen questionnaire | 6 | 576 | 3 |
| Phi and Mistral questionnaire | 4 | 384 | 3 |
| Comma diagnostic on the same replies | 0 | 0 | 1 |
| Work token choices | 4 | 384 | 1 |
| Two journals, including repeated baselines | 8 | 6,912 | 1 |
| Claim withdrawal, including both questions | 4 | 1,024 | 1 |

These are repeatability checks on the same machine. They add no independent observations, provide no external validation of the key and do not cover the private pilot. The individual records stay private.

## Interpreting the CSVs

- [open_scores.csv](data/open_scores.csv) has one row per model, precision and order. Each accuracy field is a count of matches. Work quartets are out of 24, individual fields and full replies out of 96, cells out of 24 and domain quartets out of four. The finding and force splits are out of 48 per level. An invalid cell answer is missing or malformed. An affected quartet contains at least one such answer. The capped column counts generations that hit 32 tokens without ending on a stop token.
- [open_order.csv](data/open_order.csv) pairs the two orders by original ID. Each pair of conditions has 96 comparisons. Transitions read from original to reversed order. If either reply is unusable, that case is counted only in the unusable column.
- [open_format.csv](data/open_format.csv) is a post hoc sensitivity check. It compares strict counts with counts that also accept three bare choices in field order. The primary scores are unchanged.
