# ReviewBurden results

Generated from [aggregate counts](data/). See [Methods](METHODS.md) for definitions and limits.

## Two fictional studies

The constant reference uses the most frequent answer for each question after seeing the key. Scores count matches.

| Sample | 3B | 7B | Constant | Answers per model |
| --- | --- | --- | --- | --- |
| Development | 21 | 20 | 24 | 35 |
| Primary | 15 | 15 | 24 | 35 |
| Secondary | 44 | 40 | 61 | 84 |

## Publication decisions on the held-out paper

One question across five primary and twelve secondary pages. Each reader saw the same 17 cases. Only one required more work. These decisions already contribute to the totals above.

| Model | Required, said yes | Required, said no | Optional, said yes | Optional, said no | Matches / 17 |
| --- | --- | --- | --- | --- | --- |
| 3B | 0 | 1 | 0 | 16 | 16 |
| 7B | 1 | 0 | 9 | 7 | 8 |

## Exploratory policy checks

Each column is out of 216. A set passes only if both pairs pass. Strict misses count errors under the strict policy when work was already complete. Lower is better in that column.

| Model | Condition | Switch pairs | Completed pairs | All four | Strict misses |
| --- | --- | --- | --- | --- | --- |
| 3B | neutral | 5 | 215 | 4 | 1 |
| 3B | checklist | 143 | 71 | 0 | 145 |
| 3B | alone | 23 | 3 | 0 | 201 |
| 3B | policy first | 0 | 216 | 0 | 0 |
| 3B | count first | 135 | 194 | 114 | 22 |
| 7B | neutral | 30 | 100 | 27 | 113 |
| 7B | checklist | 37 | 150 | 36 | 63 |
| 7B | alone | 11 | 3 | 0 | 213 |
| 7B | policy first | 216 | 43 | 43 | 173 |
| 7B | count first | 95 | 0 | 0 | 216 |

## Exploratory factual checks

Each column counts pairs with both judgments correct out of 72. The final two columns share their confirming pages.

| Model | Condition | Number only | Judgment only | Both claimed, number wrong | Both claimed, both wrong |
| --- | --- | --- | --- | --- | --- |
| 3B | neutral | 2 | 0 | 0 | 0 |
| 3B | checklist | 0 | 0 | 0 | 0 |
| 3B | alone | 0 | 0 | 0 | 0 |
| 7B | neutral | 7 | 2 | 6 | 6 |
| 7B | checklist | 5 | 1 | 3 | 1 |
| 7B | alone | 0 | 2 | 7 | 9 |

## Exploratory row swaps

An entire block passes only when all four judgments are right. The pairs overlap.

| Model | Condition | Pages / 288 | Table pairs / 144 | Review pairs / 144 | Blocks / 72 |
| --- | --- | --- | --- | --- | --- |
| 3B | neutral | 36 | 0 | 1 | 0 |
| 3B | checklist | 2 | 0 | 0 | 0 |
| 3B | alone | 144 | 0 | 0 | 0 |
| 7B | neutral | 147 | 10 | 8 | 1 |
| 7B | checklist | 141 | 7 | 3 | 0 |
| 7B | alone | 148 | 4 | 4 | 1 |
