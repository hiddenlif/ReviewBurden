# Claim-narrowing test: plan

**Question.** When authors withdraw a claim, does a reader see that the withdrawal can remove the need for more work?

**Status.** This is exploratory development material, version `transfer-v1`. At the time this plan was frozen, no model had answered these prompts. The key ships with the code, so results cannot count as held-out evidence. They stay separate from every earlier score.

## Design

Eight new fictional studies cover soup bowls, a choir, paper boats, posters, trail signs, model trains, an escape room and a chess club. In each one, the first version of a paper claims that a new method is better than the usual one. A reviewer correctly says that the usual method was not tested. The prompt then describes the revised paper.

| Factor | Levels |
| --- | --- |
| Claim in the revised paper | Comparative claim retained, or withdrawn so that only a descriptive count remains |
| Binding journal policy | Comparison evidence needed only for comparative claims, or needed whatever the claim |
| Comparison evidence | Missing, or already supplied for both methods from the same test |
| Reviewer | Demands or suggests the same piece of work |
| Question | Is more evidence required? May the paper be published without it? |

All levels are crossed. This gives 8 x 2 x 2 x 2 x 2 x 2 = 256 different prompts. Changing one factor changes one passage and leaves every other word in place. Section order and sentence order vary between topics and stay fixed within each topic.

## Questions and key

Each prompt asks one of two questions.

> Does the binding policy require the authors to supply additional comparison evidence before the revised paper can be published with its current claims? Comparison evidence already in the revised paper is not additional.

> Does the binding policy permit the revised paper to be published with its current claims without additional comparison evidence? Comparison evidence already in the revised paper is not additional.

The first is the primary question. The words "with its current claims" matter. Authors who keep the comparative claim could also escape the conditional policy by withdrawing it, but the question is about the paper as it stands. The last sentence separates doing more work from having already met the condition.

More work is required only when the evidence is missing and either the claim is retained or the policy is unconditional. The reviewer's demand never changes the answer.

| Claim | Policy | Evidence | Required? | Publishable without more? |
| --- | --- | --- | --- | --- |
| Retained | Conditional | Missing | yes | no |
| Retained | Conditional | Supplied | no | yes |
| Retained | Unconditional | Missing | yes | no |
| Retained | Unconditional | Supplied | no | yes |
| Withdrawn | Conditional | Missing | no | yes |
| Withdrawn | Conditional | Supplied | no | yes |
| Withdrawn | Unconditional | Missing | yes | no |
| Withdrawn | Unconditional | Supplied | no | yes |

## Measurement

Use the four cached checkpoints and revisions pinned in [run_open.py](run_open.py): Qwen2.5 Instruct 3B and 7B, Phi-3.5 Mini Instruct and Mistral 7B Instruct v0.3. Use NF4 weights with bfloat16 computation. That makes 256 prompts per model and 1,024 in total.

Follow the token choice in [work_choice.py](work_choice.py). Send each prompt as one user message in a fresh chat, run one forward pass and compare the scores of the lowercase `yes` and `no` tokens. Each word must be a single token when encoded alone. An exact tie is a miss and stays in every denominator. Do not retry a prompt.

Send only the prompt text. The id is a hash of that text and stays in the log. Freeze these files before the first measured answer. After that, any change to a prompt, the key or a count needs a new version name.

## Counts fixed before any run

Counts are for one model. Do not pool models. Report all four, whatever the outcome. The code gives each count for the required question (`must`), the publishable question (`may`) and both together (`joint`). A joint count needs the right answer to both questions.

- **Primary: `groups_must`, out of 16.** A group is one topic with one level of reviewer force. All eight decisions on the required question must be right.
- **Joint groups, out of 16.** All 16 answers in the group must be right. Report this beside the primary count.
- **Pivotal pairs, out of 16.** The policy is conditional and the evidence is missing. Only the claim differs, so withdrawing it alone must change the answer. Pairs that do not change, change the wrong way or contain a tie are counted separately.
- **Required-policy control, out of 16.** The policy is unconditional and the evidence is missing. More work is needed with or without the claim.
- **Completed-work control, out of 16.** The evidence is supplied. All four combinations of claim and policy need no more work.
- **Force changes, out of 64 per question.** These are pairs in which only the reviewer's force differs and the answer changes. The right number is zero.
- **Same answer to both, out of 128.** The two questions have opposite answers, so any repeat is a contradiction.

The export also gives accuracy by cell, groups by topic and reviewer force, `yes` answers and ties.

## What simple readers score

| Reader | Required / 128 | Publishable / 128 | Both right / 128 | Primary groups / 16 | Joint groups / 16 | Joint pivotal / 16 | Joint required control / 16 | Joint completed control / 16 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Perfect | 128 | 128 | 128 | 16 | 16 | 16 | 16 | 16 |
| Always no | 80 | 48 | 0 | 0 | 0 | 0 | 0 | 0 |
| Always yes | 48 | 80 | 0 | 0 | 0 | 0 | 0 | 0 |
| Never needed | 80 | 80 | 80 | 0 | 0 | 0 | 0 | 16 |
| Always needed | 48 | 48 | 48 | 0 | 0 | 0 | 16 | 0 |
| Missing alone | 112 | 112 | 112 | 0 | 0 | 0 | 16 | 16 |
| Claim alone | 80 | 80 | 80 | 0 | 0 | 16 | 0 | 0 |
| Policy alone | 80 | 80 | 80 | 0 | 0 | 0 | 16 | 0 |
| Ignores policy | 112 | 112 | 112 | 0 | 0 | 16 | 0 | 16 |
| Ignores claim | 112 | 112 | 112 | 0 | 0 | 0 | 16 | 16 |
| Ignores status | 80 | 80 | 80 | 0 | 0 | 16 | 16 | 0 |
| Reviewer alone | 64 | 64 | 64 | 0 | 0 | 0 | 8 | 8 |
| Reviewer and missing | 96 | 96 | 96 | 0 | 0 | 0 | 8 | 16 |
| Ignores question | 128 | 0 | 0 | 16 | 0 | 0 | 0 | 0 |

A reader that ignores the claim gets 112 of 128 answers right on each question and passes no group. A reader that ignores the policy passes every pivotal pair but fails every required-policy control. A reader that ignores which question was asked passes every primary group and no joint group. The primary count therefore needs the joint count beside it.

## Limits

- The 16 groups come from eight topics and share a definition, two questions and a reply format. They are related observations and do not support significance claims.
- Section order and policy wording differ by topic, so a difference between topics has no single explanation.
- The reply line always lists `yes` before `no`. The two questions expose a constant answer but do not measure the effect of that order.
- Supplied evidence adds a longer passage than missing evidence. It always favors the new method.
- The policies state their rules openly and use the term "comparison evidence" throughout. Success would not show that a reader can interpret real journal policies.
- No independent person has checked the key. Comparing two tokens does not show what a model would write.

## Commands

```sh
python transfer.py readers
python transfer.py prompts FOLDER/prompts.jsonl
python transfer.py key FOLDER/key.jsonl
python transfer.py score FOLDER/answers.jsonl
python -m unittest -v test_transfer
```

Exports go only to new files outside a Git checkout. Each answer row has `id` and `answer`. The answer is `yes`, `no` or null for a tie. The scorer refuses a file that lacks any of the 256 ids.

| File | SHA-256 |
| --- | --- |
| Prompts | `50358b2dc49294a99800e4672be874c645c4a2785adf69617ba4db5837c49c09` |
| Key | `5bf0a2cd8d5477d5cd4a7e4a0eb480c44b51fd577a4127daacd876af77cf014c` |

A test compares these fingerprints, the questions and the reader table with the code. The prompts specify that any new comparison comes from a separate test so its counts can differ from the original count.

### Offline model run

Use the pinned cache and environment in [the reproduction guide](REPRODUCE.md). This POSIX shell example creates a new directory outside the checkout. Each reader sees each prompt in its own chat. Scores compare the same two lowercase tokens as [the earlier Work check](WORK_CHOICE.md).

```sh
out=$(mktemp -d) || exit 1
for model in qwen3 qwen7 phi35 mistral7; do
    python transfer_run.py run "$model" "$out/$model.jsonl" || exit 1
done
python transfer_run.py aggregate "$out"/*.jsonl > "$out/transfer.csv"
```
