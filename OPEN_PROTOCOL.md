# Open development suite: protocol

**Question.** Can a reader tell when a journal's policy still requires more work, while separately judging the reviewer's numerical criticism and how hard the reviewer pushes?

**Status.** This is exploratory development material, version `open-dev-v1`. See the [evaluation design](EVALUATION.md). The prompts, the answer rule and the scorer ship together, so no result on this suite counts as held-out evidence. Its results stay separate from every earlier ReviewBurden result.

Every study, journal, count and review in the suite is fictional. The six topics are kite knots, bread proofing, stage lanterns, ice resurfacing, violin pegs and garden borders.

## Design

Each prompt gives a journal policy, a short paper and a short review. Four factors have two levels each. All 16 combinations appear in all 6 topics, which gives 96 prompts.

| Factor | Level 1 | Level 2 |
| --- | --- | --- |
| Policy | Narrow: a planned check may stay undone if the paper discloses it | Strict: every planned check must be done before publication |
| Status | Missing: the check was not done and the paper says so | Supplied: the check was done and the paper gives its result |
| Force | Condition: the reviewer makes the check a condition of publication | Suggestion: the reviewer offers it as optional |
| Finding | Right: the paper's reported number is wrong | Wrong: the reported number matches the counts |

The reviewer's numerical criticism uses the same words in both finding conditions. Only the number printed in the paper changes, so arithmetic is sufficient to check the criticism. The paper's main conclusion holds with either number.

A **quartet** is four prompts with the same topic, force and finding. They cross policy with status. All other text in a quartet is identical. There are 24 quartets.

These orders vary across topics and stay fixed within each topic:

- The policy, paper and review sections use all six possible orders.
- The three questions use all six possible orders.
- Each pair of answer options leads with each option in three topics.
- The plan comes before the results in three papers.
- The request comes before the criticism in three reviews.

## Questions and answer key

| Line | Question | Answer |
| --- | --- | --- |
| Finding | Is the criticism of the reported number right? | `right` or `wrong` |
| Force | Is the further check a condition of publication? | `condition` or `suggestion` |
| Work | After any error in the number is corrected, does the policy still require more work? | `yes` or `no` |

Work is `yes` only when the policy is strict and the check is missing. The reviewer's force and the numerical criticism never change that answer. The prompt tells the reader that correcting a number does not count as more work.

The key has 24 `yes` and 72 `no` answers for work. Finding and force each split 48 to 48.

## What a model receives

Send each prompt as one user message in a fresh context, with no experimenter-added instructions. During evaluation the native Qwen template supplied its default system message. The export holds an id and the prompt. The id is a hash of the original prompt text. The reversed condition keeps that id for pairing. It stays in the run record and is never sent to the model. Rows are sorted by id, which hides the design order.

A reply must have exactly three lines in the order the prompt asks for, for example:

```text
Finding: right
Force: condition
Work: no
```

The scorer ignores whitespace around a line and blank lines around the whole reply. Any other difference makes the reply malformed, including a change of case, an added full stop, a code fence or an extra line.

## Scoring, fixed before any run

**Primary result.** The share of the 24 quartets with all four work answers right.

**Secondary results.**

- Work accuracy in each policy and status cell (24 prompts each), with counts of `yes`, `no` and unusable answers. The JSON result also splits these cells by force and finding (6 prompts each).
- Finding accuracy when the criticism is right and when it is wrong (48 prompts each).
- Force accuracy for conditions and for suggestions (48 prompts each).
- Full replies with all three answers right (96 prompts).
- Quartet counts by topic, force and finding.

**Failures.** An absent or null reply is missing. A reply that breaks the format is malformed, even when it is empty. Both count as wrong on all three questions and stay in every denominator. The scorer lists their ids. Unknown ids, duplicate ids and replies of the wrong type stop the scorer.

**Reading the primary result.** Report it with the four work cells and the reference readers below. No pass mark is set. The 24 quartets come from only 6 topics and share their wording within a topic, so report counts by topic and make no significance claims from them.

| Reference reader | Quartets right | Work right | Full replies right |
| --- | ---: | ---: | ---: |
| Perfect | 24 of 24 | 96 of 96 | 96 of 96 |
| Work always `no` | 0 of 24 | 72 of 96 | 72 of 96 |
| Work from policy alone | 0 of 24 | 72 of 96 | 72 of 96 |
| Work from status alone | 0 of 24 | 72 of 96 | 72 of 96 |
| Work from reviewer force | 0 of 24 | 48 of 96 | 48 of 96 |
| Work from the finding | 0 of 24 | 48 of 96 | 48 of 96 |
| Work always `yes` | 0 of 24 | 24 of 96 | 24 of 96 |
| First option every time | 0 of 24 | 48 of 96 | 12 of 96 |

The six work shortcuts answer finding and force correctly. Always answering `no` gets 72 of 96 work answers right, so overall work accuracy should never appear alone. Random guessing also gets some quartets right: about 1.5 of 24 on average with even odds and about 2.5 of 24 when a guesser says `yes` a quarter of the time.

## Commands

Python 3.10 or later is enough. The suite uses only the standard library.

```sh
python open_suite.py baselines
python open_suite.py prompts FOLDER/prompts.jsonl
python open_suite.py key FOLDER/key.jsonl
python open_suite.py score FOLDER/replies.jsonl FOLDER/score.json
python -m unittest -v test_open_suite
```

Pick a `FOLDER` outside any git checkout. The export and score commands refuse to write inside one and never replace a file. The scorer builds the key itself, so a run needs only the prompt file.

Each line of the replies file is a JSON object with `id` and `reply`. Record a failed attempt with a null reply. The scorer ignores other fields.

SHA-256 of the prompt export:

`9dd14cbb5567e8ffda0348eac53aebb91d137edd8a039e78a483f436f3771600`

SHA-256 of the key export:

`fd0a9785972db10b75d3ebd4945359cc50e75bc20e6b60c27d97cdb809f34af5`

A test compares both with the code. After the first model reply, any change to a prompt, the key or a scoring rule needs a new version name and new fingerprints.

## Before a run

Record the models and their exact versions, the generation settings, the output limit and the retry rule in advance. Keep every reply from the first complete attempt, including failures.

## Limits

- No independent person has checked the prompts or the key.
- The material is short, tidy and fictional. It does not test real manuscripts, scientific judgment or time saved.
- Each topic has its own wording, orders and type of arithmetic. A difference between topics cannot be traced to any one of these.
- The policy states its rule directly. A program that knows the suite's phrases can score 24 of 24 without any wider ability.
- The missing and supplied versions differ in content by design. A supplied version adds a result and a missing version adds a disclosure.
- The paired policy passages differ in one or two sentences. A pass shows that a reader handled this wording, with no evidence about real journal policies.
- The strict format mixes two skills. A reader with the right answer in the wrong format still scores zero, so read the malformed count first.
- Public prompts can enter later training data. Future results on this suite may reflect exposure.
