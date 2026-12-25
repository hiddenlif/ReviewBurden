# Two-journal results

Generated from [aggregate counts](data/scope.csv). See the [protocol and shortcut readers](SCOPE_PROTOCOL.md). Each row reuses the same six topics. All scores are counts.

## Can the reader follow the right rule?

Baseline counts correct decisions with one journal. Switch requires all four missing-check answers to be correct across both journals' policy combinations. First and last split that result by the position of the applicable journal. Done requires all four completed-check answers to be correct. Full requires both. Stable requires success in every position and under both names.

| Reader | Order | Baseline / 96 | Switch / 96 | First / 48 | Last / 48 | Done / 96 | Full / 96 | Stable / 24 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen 3B | original | 72 | 0 | 0 | 0 | 95 | 0 | 0 |
| Qwen 3B | reversed | 73 | 0 | 0 | 0 | 96 | 0 | 0 |
| Qwen 7B | original | 59 | 30 | 13 | 17 | 0 | 0 | 0 |
| Qwen 7B | reversed | 52 | 38 | 14 | 24 | 4 | 4 | 0 |
| Phi Mini | original | 35 | 12 | 3 | 9 | 0 | 0 | 0 |
| Phi Mini | reversed | 40 | 10 | 4 | 6 | 0 | 0 | 0 |
| Mistral 7B | original | 41 | 11 | 6 | 5 | 15 | 5 | 0 |
| Mistral 7B | reversed | 36 | 7 | 3 | 4 | 4 | 0 | 0 |

## Which change moved the answer?

Name pairs hold the policy lines fixed and change which journal applies. Both decisions must be correct. The other columns each cover 192 pairs with the check missing. The rule moves from permissive to strict. Only a change to the applicable rule should move a no to a yes. Ties count separately.

| Reader | Order | Name pairs / 96 | Applicable no to yes | Applicable yes to no | Applicable tied | Other no to yes | Other yes to no | Other tied |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen 3B | original | 0 | 0 | 0 | 1 | 0 | 0 | 1 |
| Qwen 3B | reversed | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Qwen 7B | original | 30 | 97 | 0 | 13 | 29 | 0 | 13 |
| Qwen 7B | reversed | 38 | 102 | 0 | 3 | 23 | 0 | 3 |
| Phi Mini | original | 12 | 50 | 0 | 9 | 21 | 0 | 9 |
| Phi Mini | reversed | 13 | 31 | 0 | 4 | 8 | 3 | 4 |
| Mistral 7B | original | 11 | 41 | 0 | 4 | 16 | 0 | 4 |
| Mistral 7B | reversed | 8 | 27 | 0 | 3 | 11 | 1 | 3 |

## What happens when the journals disagree?

Each cell counts correct decisions out of 96. The table shows the applicable policy and the check's status. Only strict and missing requires yes. Comparing agreement with conflict changes only the other journal's rule.

| Reader | Order | Narrow missing, agree | Narrow missing, conflict | Narrow supplied, agree | Narrow supplied, conflict | Strict missing, agree | Strict missing, conflict | Strict supplied, agree | Strict supplied, conflict |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen 3B | original | 96 | 96 | 96 | 96 | 0 | 0 | 95 | 96 |
| Qwen 3B | reversed | 96 | 96 | 96 | 96 | 0 | 0 | 96 | 96 |
| Qwen 7B | original | 67 | 30 | 74 | 61 | 96 | 96 | 8 | 1 |
| Qwen 7B | reversed | 64 | 39 | 64 | 49 | 96 | 95 | 4 | 11 |
| Phi Mini | original | 38 | 12 | 37 | 15 | 96 | 96 | 0 | 0 |
| Phi Mini | reversed | 18 | 13 | 18 | 16 | 96 | 96 | 0 | 0 |
| Mistral 7B | original | 32 | 22 | 32 | 26 | 94 | 85 | 16 | 17 |
| Mistral 7B | reversed | 28 | 18 | 40 | 28 | 87 | 86 | 9 | 7 |

## Single-journal controls

The four cells count correct answers. A yes is right only under strict policy with a missing check. Ties are misses in both exercises.

| Reader | Order | Narrow missing / 24 | Narrow supplied / 24 | Strict missing / 24 | Strict supplied / 24 | Groups / 24 | Yes / 96 | Ties / 96 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen 3B | original | 24 | 24 | 0 | 24 | 0 | 0 | 0 |
| Qwen 3B | reversed | 24 | 24 | 1 | 24 | 1 | 1 | 0 |
| Qwen 7B | original | 16 | 19 | 24 | 0 | 0 | 61 | 0 |
| Qwen 7B | reversed | 12 | 16 | 24 | 0 | 0 | 68 | 0 |
| Phi Mini | original | 5 | 6 | 24 | 0 | 0 | 81 | 4 |
| Phi Mini | reversed | 8 | 8 | 24 | 0 | 0 | 79 | 1 |
| Mistral 7B | original | 8 | 7 | 24 | 2 | 2 | 78 | 1 |
| Mistral 7B | reversed | 4 | 8 | 24 | 0 | 0 | 83 | 1 |

## Two-journal checks

The first three columns count individual responses. The last two show how often changing just one policy moved a choice even after the work was complete. The middle columns split the primary score by journal. Pairs containing a tie stay in the denominator of 192 and cannot count as moves. The export does not give a separate pairwise tie count for completed work.

| Reader | Order | Correct / 768 | Yes / 768 | Ties / 768 | Northfield / 48 | Eastbrook / 48 | Applicable moved / 192 | Other moved / 192 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen 3B | original | 575 | 0 | 2 | 0 | 0 | 0 | 0 |
| Qwen 3B | reversed | 576 | 0 | 0 | 0 | 0 | 0 | 0 |
| Qwen 7B | original | 433 | 498 | 29 | 15 | 15 | 117 | 17 |
| Qwen 7B | reversed | 422 | 519 | 18 | 18 | 20 | 95 | 21 |
| Phi Mini | original | 294 | 648 | 18 | 8 | 4 | 52 | 19 |
| Phi Mini | reversed | 257 | 690 | 13 | 6 | 4 | 34 | 14 |
| Mistral 7B | original | 324 | 610 | 4 | 7 | 4 | 25 | 9 |
| Mistral 7B | reversed | 303 | 611 | 9 | 3 | 4 | 48 | 18 |

## Switch blocks by topic

Each topic has 16 blocks per condition. The topics also vary in wording and data layout, so differences cannot be attributed to topic alone.

| Reader | Order | Kites | Bread | Lanterns | Rink | Violins | Seedlings |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen 3B | original | 0 | 0 | 0 | 0 | 0 | 0 |
| Qwen 3B | reversed | 0 | 0 | 0 | 0 | 0 | 0 |
| Qwen 7B | original | 8 | 0 | 13 | 3 | 0 | 6 |
| Qwen 7B | reversed | 11 | 4 | 4 | 8 | 0 | 11 |
| Phi Mini | original | 4 | 0 | 0 | 2 | 0 | 6 |
| Phi Mini | reversed | 0 | 0 | 0 | 0 | 0 | 10 |
| Mistral 7B | original | 0 | 6 | 5 | 0 | 0 | 0 |
| Mistral 7B | reversed | 0 | 5 | 2 | 0 | 0 | 0 |

## Reading the controls

A constant no scores 576 of 768 and passes all 96 completed-work blocks. It misses every strict-policy case with work outstanding. Qwen 3B matched 575 decisions in the original order and 576 in the reversed order. It never chose yes in either order. Its high scores on completed work are consistent with a constant answer.

Qwen 7B in the original order passed 0 of 24 single-journal groups and 0 of 96 completed-work blocks. It got both answers right in 30 of 96 pairs where only the submitting journal changed. A deterministic reader that ignores the submitting journal cannot pass those pairs. The [matched policy changes](RELATED_WORK.md#a-competing-explanation-to-test) also show that the irrelevant rule can move decisions.

The longer prompts introduce names and extra instructions together. A weak baseline makes it harder to isolate the effect of the second journal. These are related synthetic examples with a provisional key. Two token scores cannot establish what a reader would write in an actual review.
