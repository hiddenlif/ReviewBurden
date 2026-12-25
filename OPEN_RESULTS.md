# Open evaluation results

We held the review fixed while changing a journal rule and whether the requested work had already been done. Only one combination required action. A strict journal required an unfinished check. A model had to recognize that case and reject the other three to pass the group.

[Protocol and baselines](OPEN_PROTOCOL.md) · [Evaluation plan](EVALUATION.md) · [Reproduction guide](REPRODUCE.md)

## Six conditions on the same 96 cases

Both readers are Qwen2.5 Instruct checkpoints. NF4 uses four-bit weights and BF16 runs without that quantization. Reversing the evidence swaps the first and last sections of each prompt. The request, questions and answer order stay fixed. Each row covers 24 groups of four. A missing or malformed response loses all three judgments and its group.

| Model | Precision | Order | Groups / 24 | Work / 96 | Finding / 96 | Force / 96 | All three / 96 | Malformed / 96 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 3B | NF4 | Original | 0 | 72 | 50 | 64 | 24 | 0 |
| 3B | NF4 | Reversed | 0 | 65 | 47 | 72 | 22 | 0 |
| 3B | BF16 | Original | 0 | 52 | 38 | 56 | 16 | 16 |
| 3B | BF16 | Reversed | 0 | 46 | 40 | 56 | 13 | 16 |
| 7B | NF4 | Original | 0 | 24 | 15 | 19 | 8 | 65 |
| 7B | NF4 | Reversed | 2 | 26 | 16 | 28 | 11 | 64 |

The two passing groups were both in the garden study. The remaining five topics yielded zero complete groups in every condition. No response was missing or truncated. The [counts by topic and answer level](data/open_scores.csv) show how much the overall totals conceal.

## Where the decisions failed

Each cell below counts correct decisions out of 24. Only the third column of decisions requires a “yes” answer.

| Model and precision | Order | Optional, missing | Optional, done | Required, missing | Required, done |
| --- | --- | ---: | ---: | ---: | ---: |
| 3B NF4 | Original | 24 | 24 | 4 | 20 |
| 3B NF4 | Reversed | 21 | 20 | 4 | 20 |
| 3B BF16 | Original | 19 | 16 | 5 | 12 |
| 3B BF16 | Reversed | 14 | 13 | 7 | 12 |
| 7B NF4 | Original | 8 | 6 | 6 | 4 |
| 7B NF4 | Reversed | 8 | 8 | 4 | 6 |

The most informative failure comes from the 3B NF4 reader. Every reply followed the format. In the original order it correctly declined additional work in every case under the permissive policy. It also dismissed 20 of 24 requests for required, unfinished work. Its 72 correct decisions equal the total for always answering “no”. The model actually answered “yes” eight times, four of them for work already done. It never got the whole pattern right.

[Reversing the evidence](data/open_order.csv) changed 7 of 96 usable pairs for 3B NF4 and 10 of 80 for 3B BF16. All changed from “no” to “yes”. For 7B, one decision changed in 27 usable pairs. The other 69 pairs had a format failure on at least one side. That leaves too little comparable evidence to infer greater stability for 7B.

## How much did the reply format matter?

The 7B model often gave three bare choices without field labels. This violated the output contract, but the choices could still be read in the requested order. We added a [post hoc check](data/open_format.csv) after seeing this in the first 7B run. It accepts exactly three unlabeled choices on separate lines in the requested order, with no other changes. We applied it to all six runs without regenerating answers.

| 7B order | Replies recovered | Work / 96 | All three / 96 | Groups / 24 |
| --- | ---: | ---: | ---: | ---: |
| Original | 65 | 62 | 17 | 4 |
| Reversed | 64 | 63 | 22 | 4 |

This recovered all malformed 7B replies. No 3B scores changed. The 7B reader still missed 20 of 24 groups in each order. The strict scores remain primary. The wording of the response instructions may itself have contributed to the format failures.

## Limits

These 576 replies reuse 96 base cases and six topics. They add no independent held-out manuscripts. One checkpoint family, a provisional key and one generation per condition limit the conclusions. Changing precision also changed format compliance, so the scores cannot isolate a reasoning effect. The test asks about fictional rules and gives no estimate of real author time or avoided work.

The primary scores were recomputed from recorded inputs and decoded replies. No person independently validated the answer key.
