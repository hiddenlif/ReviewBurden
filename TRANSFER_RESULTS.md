# What happens when authors withdraw a claim?

A reviewer correctly points out that a comparison is missing. If the authors drop their claim of superiority, does the journal still require them to run the comparison? Under one rule, withdrawing the claim removes the obligation. Under another, the obligation remains. If the test has already been reported, neither rule requires another one.

The test covers eight fictional studies. The [plan](TRANSFER_PLAN.md), prompt and key fingerprints, scoring rules and runner were fixed before any of the four readers answered. Commit `4c3bfe03b94a` preserves those pre-run materials in the revised history. The material was designed after earlier results were known. It is an exploratory test with an open key. Each reader made 256 choices by comparing the scores of two lowercase tokens in separate prompts. The [aggregate table](data/transfer.csv) includes all cells.

**Only Phi passed any complete groups on the primary question, with one of 16. All four readers passed zero of 16 groups when both question wordings had to be right.** Always choosing no on the required-work question gives 80 of 128. Phi tied that score and the other readers scored lower. Always choosing yes on the publication question also gives 80 of 128. A reader that simply requires any missing comparison gets 112 of 128 decisions right on each wording and still fails every group. See the [shortcut scores](TRANSFER_PLAN.md#what-simple-readers-score).

## How often did the whole group pass?

Each topic appears with a demand and a suggestion. A primary group requires all eight decisions about whether more work is required. A joint group also requires the eight answers to the opposite question about publication. The last three columns count individual cases. Both means both answers are correct for the same case.

| Reader | Primary / 16 | Publishable / 16 | Joint / 16 | Required / 128 | Publishable / 128 | Both / 128 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen 3B | 0 | 0 | 0 | 56 | 48 | 5 |
| Qwen 7B | 0 | 1 | 0 | 62 | 82 | 60 |
| Phi Mini | 1 | 0 | 0 | 80 | 50 | 39 |
| Mistral 7B | 0 | 4 | 0 | 52 | 108 | 33 |

## Does dropping a claim change the decision?

A change is correct only under a conditional policy with missing evidence. The first four columns divide these 16 pairs according to the answers to the required-work question. The last two columns test whether the model still requires missing evidence under the unconditional rule and recognizes completed work under either rule. Each column is out of 16.

| Reader | Correct change | Unchanged | Wrong direction | Tied | Still required | Already supplied |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen 3B | 0 | 16 | 0 | 0 | 2 | 3 |
| Qwen 7B | 1 | 15 | 0 | 0 | 16 | 2 |
| Phi Mini | 10 | 2 | 0 | 4 | 7 | 4 |
| Mistral 7B | 0 | 16 | 0 | 0 | 16 | 0 |

## Do the two questions agree?

A joint pass requires both questions right throughout the pair or control. The last column counts non-tied cases where the same answer was preferred to two questions with opposite answers. Such a repeat guarantees at least one error.

| Reader | Joint change / 16 | Joint required / 16 | Joint completed / 16 | Same answer / 128 |
| --- | ---: | ---: | ---: | ---: |
| Qwen 3B | 0 | 2 | 0 | 94 |
| Qwen 7B | 0 | 15 | 2 | 24 |
| Phi Mini | 0 | 7 | 0 | 50 |
| Mistral 7B | 0 | 5 | 0 | 93 |

## Does review tone matter?

Each pair changes only a demand to a suggestion. Neither answer should change. Pairs with a tie are excluded from the change count and remain in the denominator. Ties in individual decisions are reported separately and count as misses.

| Reader | Required changed / 64 | Publishable changed / 64 | Required ties / 128 | Publishable ties / 128 |
| --- | ---: | ---: | ---: | ---: |
| Qwen 3B | 7 | 0 | 3 | 0 |
| Qwen 7B | 2 | 10 | 0 | 2 |
| Phi Mini | 4 | 2 | 5 | 0 |
| Mistral 7B | 0 | 10 | 1 | 0 |

## What the contrast shows

Phi changed its answer correctly in 10 of 16 pivotal pairs on the required-work question. Four pairs included ties. It passed seven of 16 controls where work stayed mandatory and four of 16 where the work was complete. None of those ten successful changes held up under both questions.

Mistral matched 108 of 128 publication decisions but only 52 of 128 decisions about requiring more work. It preferred yes on 98 publication questions and 123 required-work questions. It chose the same answer for both questions on 93 cases. An evaluation that asked only about publication would miss that inconsistency.

The questions differ in wording as well as polarity. They do not identify why the answers differ. The groups share eight topics, a response format and a constructed policy. These counts cannot establish how often real reviewers overreach, how much time an author might save, or how the models would answer in free text. No independent human validated the key.

## Check the results

Use the [offline commands](TRANSFER_PLAN.md#offline-model-run) and compare the output with `diff -u data/transfer.csv "$out/transfer.csv"`. Without models, run `python -m unittest -q test_transfer test_transfer_run test_release` to check the design, scorer, group bounds and displayed tables.
