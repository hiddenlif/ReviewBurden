# Work decision with two allowed answers

We added this diagnostic after seeing the format failures in the Phi runs. The design below applies to both Phi and Mistral and was specified before measuring these forced choices. It is separate from the original questionnaire and both analyses of its response format.

## Question

When given a choice between two answers, does each model prefer the one consistent with the policy and completion status?

Use the 96 original cases for each of the two [additional checkpoints](FOLLOWUP.md), in both evidence orders. Preserve every word of the policy, paper and review. Ask only the original work question with its original choice order. Use the same local NF4 setup and a fresh native chat for each case.

At the first answer position, read the model scores (logits) for the two single tokens obtained by encoding lowercase `yes` and `no` separately without special tokens. Count the larger score as the choice. Count an exact tie as an abstention and a miss. Record both scores, token IDs and input fingerprints locally. No model generates a free-text answer in this test.

Report correct work choices out of 96 and fully correct groups out of 24 in each condition. Also report correct counts for each policy and completion cell, how often each model selected yes and any ties. Always choosing no matches 72 work decisions and zero groups. The two orders of the same case are related observations.

## Interpretation

This tests a preference between two tokens under a shorter prompt. Either token may be much less likely than some other first token. The procedure ignores other spellings and phrasings. It cannot tell us what the model would have written, measure factual or force judgments, or isolate the effect of reply formatting. It changes both the number of questions and the way answers are selected.

All earlier scores stay in the [main follow-up report](FAMILY_RESULTS.md).

## Reproduction

Use the [follow-up checkpoints and environment](FOLLOWUP.md). Write the records to a separate directory outside Git.

```sh
set -eu
choice=$(mktemp -d)
echo "$choice"
for model in phi35 mistral7
do
  for order in original reversed
  do
    python work_choice.py run "$model" "$order" "$choice/$model-$order.jsonl"
  done
done
python work_choice.py aggregate "$choice"/*.jsonl > "$choice/work_choice.csv"
diff -u data/work_choice.csv "$choice/work_choice.csv"
```

The [saved table](data/work_choice.csv) reports one row per model and order. Each work cell contains 24 decisions. Groups count only when the whole set of four choices is right. The four tie columns distinguish an exact tie from a wrong choice. For instance, on the strict policy with work already supplied, subtract both correct answers and ties from 24 to recover the number of unnecessary demands.
