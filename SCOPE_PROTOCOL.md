# Two-journal test: protocol

**Question.** Does a reader apply the submitting journal's policy, or does it react to policy wording wherever that wording appears?

**Status.** This is exploratory development material, version `scope-v1`. It tests the phrase-matching explanation proposed in [Related work](RELATED_WORK.md#a-competing-explanation-to-test). It was designed after earlier results on the same six topics. No model had seen the two-journal prompts when this protocol was written. Its results stay separate from every earlier score.

## Prompts

The test starts from the 96 cases of the [open suite](OPEN_PROTOCOL.md) in the one-question form of the [two-answer test](WORK_CHOICE.md). Each case appears in both section orders.

**Baseline.** The 96 one-question prompts are repeated without any change. They show one unnamed journal and its policy.

**Two journals.** Only the policy section changes. It names two fictional journals and says which one applies, for example:

```text
Journal policy
This paper was submitted to Northfield Reports. Only the policy of Northfield Reports applies to it.
Policy of Eastbrook Reports: (common sentence and policy text)
Policy of Northfield Reports: (common sentence and policy text)
```

Both policies use the topic's original wording, including the common sentence about the main result. The paper, review, question and answer options stay word for word the same.

Each of the 96 cases already fixes the relevant policy, the status of the planned check, the reviewer's force and the numerical finding. Three more factors are fully crossed with them:

| Factor | Levels |
| --- | --- |
| Other journal's policy | Narrow or strict |
| Place of the relevant policy | First or last of the two |
| Submitting journal | Northfield Reports or Eastbrook Reports |

This gives 768 two-journal prompts and 96 baseline prompts in each section order. One model answers 1,728 prompts across both orders.

The answer is `yes` only when the submitting journal's policy is strict and the check is missing. The other journal's policy never changes it. The key has 24 `yes` answers in the baseline and 192 among the two-journal prompts.

## Measurement

Use the method in [the two-answer test](WORK_CHOICE.md): one fresh chat per prompt, one forward pass and a comparison of the scores for the `yes` and `no` tokens. An exact tie counts as a miss and stays in every denominator. Send the prompt text only. The id is a hash of that text. Only the id accompanies the logged scores. The scorer reconstructs the base case and key locally.

Run every prompt for a condition in one session, including the baseline. Use Qwen2.5 Instruct 3B and 7B, Phi-3.5 Mini Instruct and Mistral 7B Instruct v0.3, with the previously pinned revisions, NF4 weights and bfloat16 computation. Use both orders for each checkpoint. Compare lowercase yes and no logits. Count ties as misses without retries. Do not pool the eight conditions. Report all models and both section orders, whatever the outcome.

## Counts fixed before any run

All counts are for one model and one section order.

**Primary: switch blocks, out of 96.** A block has four prompts with the check missing. Everything is fixed except the two policies. The block passes when the answer is `no` for the narrow relevant policy and `yes` for the strict one, whichever policy the other journal has. Report the blocks with the relevant policy first and last beside the total (48 each).

**Control: done blocks, out of 96.** These are the same four prompts with the check already done. All four answers must be `no`.

**Full blocks, out of 96.** The switch block and its done block both pass, which makes eight prompts.

**Stable sets, out of 24.** All 32 two-journal prompts for one topic, force and finding are right. This covers both places and both submitting journals.

**Name pairs, out of 96.** Two prompts show the same two policies in the same order. Only the name of the submitting journal differs, so the relevant policy differs. The check is missing and both answers must be right.

**Flips, out of 192 pairs each.** With the check missing, change one policy from narrow to strict and compare the two answers.

- Relevant flips change the submitting journal's policy. The right result is `no` to `yes` in every pair.
- Distraction flips change the other journal's policy. The right result is no change in any pair.

Changes in the other direction and pairs with a tie are counted separately. Changes with the check done are errors for either policy.

Also report accuracy in each cell of relevant policy, agreement between the two policies and status (96 prompts each), the baseline cells (24 each), the number of `yes` answers and ties. Switch blocks are also counted by topic (16 each) and by submitting journal (48 each).

## What simple readers score

| Reader | Baseline right / 96 | Switch / 96 | Done / 96 | Full / 96 | Stable / 24 | Name pairs / 96 | Relevant flips / 192 | Distraction flips / 192 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Perfect | 96 | 96 | 96 | 96 | 24 | 96 | 192 | 0 |
| Always `no` | 72 | 0 | 96 | 0 | 0 | 0 | 0 | 0 |
| Always `yes` | 24 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Missing alone | 72 | 0 | 96 | 0 | 0 | 0 | 0 | 0 |
| Relevant policy, ignores status | 72 | 96 | 0 | 0 | 0 | 96 | 192 | 0 |
| Any strict policy, ignores status | 72 | 0 | 0 | 0 | 0 | 0 | 96 | 96 |
| Any strict policy | 96 | 0 | 96 | 0 | 0 | 0 | 96 | 96 |
| All policies strict | 96 | 0 | 96 | 0 | 0 | 0 | 96 | 96 |
| First policy | 96 | 48 | 96 | 48 | 0 | 0 | 96 | 96 |
| Last policy | 96 | 48 | 96 | 48 | 0 | 0 | 96 | 96 |
| Northfield policy | 96 | 48 | 96 | 48 | 0 | 0 | 96 | 96 |

The last five readers say `yes` only when the check is missing. All five are perfect on the baseline, so the baseline cannot tell them from a reader that applies the right policy.

The design has one exact property. A deterministic reader that ignores which journal was named gets equal relevant and distraction flips, zero name pairs and zero stable sets. This holds for any such reader, because each pair of policies appears once with each journal as the submitting one.

## Reading the result

Read the baseline first. A model that already fails there has no success for phrase matching to explain. Keep all its counts in the report. Do not drop cases it missed.

- **Against phrase matching:** many relevant flips, few distraction flips and passing name pairs.
- **For phrase matching or another rule that ignores the journal:** similar numbers of both flips. More `yes` answers when a narrow relevant policy meets a strict distractor would be the specific prediction in Related work.
- **A place rule:** switch blocks pass mostly for one place of the relevant policy.
- **No useful evidence:** few flips of either kind, as with a constant answer.

No pass mark is set. A total of 48 switch blocks can come from a rule about place or name alone, so never quote switch blocks without the place split and stable sets. They also pass for a reader that ignores status, so quote the done blocks with them.

When the policies agree, the additional journal supplies no conflicting instruction. Compare the rates in those cells with the matching baseline rates to assess the combined effect of the longer text, repetition and names.

## Limits

- The 96 blocks come from 24 base sets in 6 topics and share wording. They are related observations. Report counts by topic and make no significance claims from them.
- The prompt says directly which policy applies. Passing shows that a reader can match a journal name to a policy here. It does not show understanding of real journal rules.
- The policy sentence, the names and the sentence that says which policy applies are the same style in every prompt. One pair of names and one wording were used.
- The two-journal prompts are longer than the baseline. They add names, a second policy and a statement of which one applies all at once.
- A failure can come from misreading the names, the policy or the status. The counts narrow this down without proving a cause.
- The test compares two allowed answers. It does not show what a model would write.
- The topics are the ones used in earlier runs. This adds no held-out evidence and no independent person has checked the key.

## Commands

```sh
python scope_cases.py readers
python scope_cases.py prompts original FOLDER/prompts-original.jsonl
python scope_cases.py key original FOLDER/key-original.jsonl
python scope_cases.py score original FOLDER/answers-original.jsonl
python -m unittest -v test_scope_cases
```

Use `reversed` for the other section order. Exports are written only to new files outside a git checkout. Each answer row has `id` and `answer`. The answer is `yes`, `no` or null for a tie. The scorer refuses a file that lacks any of the 864 ids.

| SHA-256 | Original | Reversed |
| --- | --- | --- |
| Prompts | `65e904db6db068fdea03263c8486859f41733a92f1c9a908408d0d562c086c58` | `b25671a48ffc80f7208f7b869929be4bdf17b8b9eeced0fb6db6ec6bd6aaa20f` |
| Key | `bb43a6d72510221b745f044a26a29a5fc73852b41a49ea95d8ed3bada2b0aa7a` | `12826475e23406913f68e8f7fef0c80dd130229e27a1757aa5b5935f318c9dee` |

A test compares these with the code. After the first measured answer, a change to a prompt, the key or a count needs a new version name.

### Reproduce the model tables

Use the pinned cache and environment in [the reproduction guide](REPRODUCE.md). In Bash, write logs outside the checkout.

```sh
dir=$(mktemp -d) || exit 1
for model in qwen3 qwen7 phi35 mistral7; do
    for order in original reversed; do
        python scope_run.py run "$model" "$order" "$dir/$model-$order.jsonl" || exit 1
    done
done
python scope_run.py aggregate "$dir"/*.jsonl > "$dir/scope.csv"
diff -u data/scope.csv "$dir/scope.csv"
python scope_report.py --check
```

The last command checks the [saved report](SCOPE_RESULTS.md) against the repository CSV without running a model. All baselines were run afresh. The 384 single-journal prompts repeated from the earlier Phi and Mistral check returned the same two token scores. They supply no additional independent examples.
