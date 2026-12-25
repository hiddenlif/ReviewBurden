# Phi and Mistral on the open exercise

**Mistral got the same total score after the evidence was rearranged, even though it changed 22 of 96 decisions.** Phi answered in a different format from the one requested, so the primary score cannot tell us how often it chose correctly.

[Design and reproduction](FOLLOWUP.md) · [Original Qwen results](OPEN_RESULTS.md) · [Work-only diagnostic](WORK_CHOICE.md)

## Three questions per case

The two checkpoints each read 96 cases twice. The second presentation reversed the three evidence sections. The models judged the reviewer's numerical criticism, the force of the request and the work still required by the journal. A group passes if all four work decisions are correct as the policy and completion status change.

| Model | Evidence order | Usable / 96 | Groups / 24 | Work / 96 | Finding / 96 | Force / 96 | All three / 96 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Mistral 7B | Original | 96 | 4 | 68 | 47 | 61 | 21 |
| Mistral 7B | Reversed | 96 | 5 | 68 | 48 | 55 | 21 |
| Phi-3.5 Mini | Original | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Phi-3.5 Mini | Reversed | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

All 384 calls returned a reply. The primary scorer treats a format failure as a miss on every field. Phi reached the 32-token cap without a stop token on 25 replies in the original order and 18 in reverse. Mistral never reached the cap. See the [scores by condition, answer level and topic](data/family_scores.csv).

### What went wrong for Mistral?

The figures below are correct work decisions per cell. The only cell requiring a “yes” is a missing check under a strict rule.

| Order | Optional, missing | Optional, done | Required, missing | Required, done |
| --- | ---: | ---: | ---: | ---: |
| Original | 20 / 24 | 21 / 24 | 19 / 24 | 8 / 24 |
| Reversed | 18 / 24 | 21 / 24 | 21 / 24 | 8 / 24 |

In each order Mistral demanded more work on 16 of the 24 strict-policy cases where the check was already complete. Across [paired decisions](data/family_order.csv), it switched from “yes” to “no” nine times and in the other direction 13 times. The stable score hides 11 gains and 11 losses.

A reader that always answers “no” gets 72 decisions right and passes zero groups. Mistral got fewer single decisions right but passed some whole groups. All four in its original order came from one topic, ice resurfacing. In reverse, the five came from bread, lanterns and violin pegs. The [Qwen NF4 readers](OPEN_RESULTS.md) passed zero to two groups under the same strict scoring. Format compliance differs sharply, so these counts give little basis for ranking the models.

### What could be read from Phi's replies?

The [planned secondary rule](data/family_format.csv) accepted three bare answers on three separate lines. It recovered no additional replies. After seeing the first Phi outputs, we added one further exploratory check for three exact comma-separated choices on one line. The parser rejects additional explanations and keeps the requested field order. This check recovered 64 responses per order and changed no Mistral or Qwen counts.

| Phi order | Newly readable | Still unusable | Work / 96 | All three / 96 | Groups / 24 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 64 | 32 | 33 | 9 | 0 |
| Reversed | 64 | 32 | 30 | 13 | 0 |

In each order, ten groups contained at least one unusable reply. None of the other 14 passed. The [comma check](data/comma_check.csv) is a post hoc analysis with the original denominators. To reproduce it, run `python comma_check.py` on the six original files, then separately on the four follow-up files. The saved CSV combines the two outputs under one header.

## Choosing only between yes and no

In a [separate diagnostic](WORK_CHOICE.md), we kept the evidence and asked only the work question. We compared the scores of two allowed next tokens. A tie counted as a miss. These 384 forward passes generated no additional written replies.

| Model | Order | Groups / 24 | Work / 96 | Optional missing / 24 | Optional done / 24 | Required missing / 24 | Required done / 24 | Ties |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mistral 7B | Original | 2 | 41 | 8 | 7 | 24 | 2 | 1 |
| Mistral 7B | Reversed | 0 | 36 | 4 | 8 | 24 | 0 | 1 |
| Phi-3.5 Mini | Original | 0 | 35 | 5 | 6 | 24 | 0 | 4 |
| Phi-3.5 Mini | Reversed | 0 | 40 | 8 | 8 | 24 | 0 | 1 |

Phi preferred “yes” for every strict-policy case, whether the check was missing or already complete. The [choice counts](data/work_choice.csv) make this failure visible even when we remove the three-line output requirement. The test also changes the questions and limits the answer space, so subtracting these scores from the full questionnaire scores would not measure the effect of formatting alone.

## Scope and provenance

The readers are Microsoft Phi-3.5 Mini Instruct and Mistral 7B Instruct v0.3. Both ran locally with NF4 weights, bfloat16 computation, native chat templates and pinned revisions. We used the same software and device as in the [Qwen evaluation](REPRODUCE.md). Transformers warned about the representation of Phi's rotary position scaling settings. We kept the pinned configuration unchanged. As in the earlier NF4 runs, bitsandbytes loaded its CUDA 12.8 binary with the CUDA 12.9 PyTorch build. All calls completed without retries. The model weights, raw outputs and per-case token scores are excluded from this repository.

Checks covered the model snapshots, saved prompts, token IDs, decoded replies, individual decisions and aggregate scores.

These are exploratory tests of two additional checkpoints on a known synthetic exercise. The 96 cases reuse six topics. They add no independent human judgments or held-out manuscripts. These results cannot establish a general model ranking or measure how much work real reviewers impose.
