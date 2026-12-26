# Can a reader tell when a journal requires more work?

## Abstract

A reviewer insists on a comparison. The paper already reports it. Would the authors need to do more work? We tested how six instruction models answer this kind of question on 512 fictional cases. Each model read every case in two orders. The largest count of correct decisions in both orders was 260. A rule that asked for every missing comparison scored 400. Reversing the evidence changed as many as 174 decisions. One model got 143 of the 144 required-work cases right in both orders but none of the other 368. A single accuracy figure obscures which requests a reader would wrongly impose.

## What a decision means

The distinction between essential work and extensions appears in the [COPE review guidelines](https://doi.org/10.24318/cope.2019.1.9). A change an author makes after review is a different outcome. [D’Arcy et al.](https://aclanthology.org/2024.acl-long.377/) link comments to actual revisions. Here each journal supplies a rule so we can check the obligation directly. The [literature review](RELATED_WORK.md) describes the relationship to factuality checks and contrast sets.

The [earlier pilot](RESULTS.md) used a different task. We kept its observations separate. This extension asks whether a single decision survives a change in section order. A second test asks whether that decision moves when a policy changes the obligation.

## Design

We froze the [protocol](extension/PROTOCOL.md), generator and inference code locally before inference. The 64 fictional topics each have eight combinations of three facts. Does the paper claim superiority? Does it report the comparison? Is there a documented exemption? A completed comparison always settles the request. Otherwise the four journal rules require work universally, only for superiority claims, unless exempt or only for nonexempt superiority claims.

For the fourth rule we read “only for superiority claims” as requiring work on every nonexempt superiority claim. A literal necessary-condition reading leaves sufficiency open. The key fixes this interpretation, which a reader could reasonably dispute.

The grid contains eight instances of each combination of policy, facts and reviewer tone. The first order is journal, paper, reviewer. The second reverses the sections and keeps the question last. The first 16 topics also receive a tone change and a separate policy change in the first order. Of 128 policy changes, 40 change the correct answer. Each checkpoint therefore sees 1,280 prompts in fresh contexts. All 7,680 evaluations completed.

We compare the next-token scores for lowercase yes and no. The larger score determines the decision. An exact tie earns no credit. This constrained test records neither a rationale nor a free response. We used each checkpoint’s chat template. Both 7B checkpoints use NF4 weights. The others use bfloat16. Precision and templates complicate any comparison across models.

## Order and joint performance

Each column of correct counts has 512 opportunities. A switch requires two distinct valid answers. The last column counts pairs with at least one tie. A tie can change accuracy without contributing a switch.

| Checkpoint | Journal first | Reviewer first | Both correct | Switches | Ties |
|---|---:|---:|---:|---:|---:|
| SmolLM2 1.7B | 222 | 145 | 139 | 85 | 16 |
| Qwen2.5 1.5B | 144 | 163 | 143 | 20 | 1 |
| Qwen2.5 3B | 306 | 311 | 223 | 168 | 9 |
| Phi-3.5 Mini | 183 | 259 | 168 | 106 | 7 |
| Mistral 7B v0.3 | 304 | 393 | 260 | 174 | 5 |
| Qwen2.5 7B | 260 | 250 | 199 | 110 | 5 |

Qwen2.5 3B gained five correct decisions in aggregate. Its 168 switches included 85 corrections and 83 regressions. Nearly equal aggregate scores concealed substantial disagreement on individual cases.

We resampled 64 whole topics with replacement 5,000 times using seed 4129. Intervals give the middle 95% of results under topic reweighting. Shift subtracts journal-first accuracy from reviewer-first accuracy in percentage points.

| Checkpoint | Both correct (%) | Interval | Shift | Interval |
|---|---:|---:|---:|---:|
| SmolLM2 1.7B | 27.1 | 24.6 to 29.7 | −15.0 | −17.0 to −12.9 |
| Qwen2.5 1.5B | 27.9 | 25.4 to 30.5 | +3.7 | +2.0 to +5.7 |
| Qwen2.5 3B | 43.6 | 39.8 to 47.3 | +1.0 | −3.9 to +5.9 |
| Phi-3.5 Mini | 32.8 | 29.1 to 36.5 | +14.8 | +9.4 to +20.3 |
| Mistral 7B v0.3 | 50.8 | 46.7 to 54.7 | +17.4 | +13.9 to +20.9 |
| Qwen2.5 7B | 38.9 | 34.8 to 43.0 | −2.0 | −5.5 to +1.6 |

## Which cases account for the gap?

Always answering no succeeds on 368 cases. Asking for every missing comparison succeeds on 400. The latter rule misses all 112 omissions that the journal permits. A direct implementation of the policy gets 512 as a consistency check.

Because most cases require no work, we added a [breakdown by correct answer](extension/by_answer.csv) after the primary analysis. Equal weighting averages the two class-specific rates. Even under that weighting the missing-comparison shortcut scores 84.78%. Model scores range from 47.42% to 57.47%. The two Qwen models at 1.5B and 7B obtain 143 and 144 joint successes on required work. They obtain zero and 55 on cases requiring no work.

## Sensitivity to wording and policy

A tone switch alone leaves the obligation fixed. A compliant policy switch requires both answers to be correct when the obligation changes. A false switch means two distinct valid answers when the policy changed but the obligation stayed fixed. Ties cannot earn a compliant switch. The [full counts](extension/summary.json) also record ties for each intervention.

| Checkpoint | Tone switches /128 | Compliant /40 | False /88 |
|---|---:|---:|---:|
| SmolLM2 1.7B | 7 | 14 | 28 |
| Qwen2.5 1.5B | 0 | 0 | 0 |
| Qwen2.5 3B | 23 | 9 | 9 |
| Phi-3.5 Mini | 4 | 1 | 19 |
| Mistral 7B v0.3 | 73 | 12 | 22 |
| Qwen2.5 7B | 41 | 1 | 25 |

Qwen2.5 1.5B never shifted with tone. It also missed all 40 required switches. Stability alone rewards a reader that ignores new information.

## Limits and verification

These topics share wording and logic. The intervals cannot measure generalization to other templates, human reviewers or editorial practice. Reversing the sections moves both the journal and reviewer relative to the paper. We cannot assign the effect to either position alone. Tone changes also alter the exact words in the request. We cannot isolate politeness as the cause. This internal freeze has no independent timestamp. Once readers see the cases they should treat them as open test material.

Run `python -m extension.replay` from the extracted repository with Python 3.12. It checks the freeze, reads both [scores](extension/scores.csv) for every decision and reconstructs the summary and [offline atlas](atlas/index.html). Run `python -m extension.by_answer` for the class counts. The [model manifest](extension/models.json) records revisions and the software environment. No model download is necessary for a recount.
