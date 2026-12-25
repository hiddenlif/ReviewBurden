# Study design and interpretation

## Research question

A review can identify a valid problem and still ask for a disproportionate remedy. The study tested whether AI readers could distinguish evidence needed to settle a scientific claim from work required for publication after the authors narrow or correct the claim.

Readers evaluated supplied comments. Generating reviews, measuring author effort and assessing human agreement were outside the pilot.

## Main study

The development and held-out manuscripts were separate fictional studies. The held-out study changed the unit of analysis and included repeated measurements. The study authors knew its design. The two measured models had not previously answered its pages.

Each page supplied a policy, paper, statement, supplement, review and marked request. Seven questions covered scope, availability of the relevant result, support for the statement, accuracy of the finding, force of the request, evidence still needed and the remaining publication requirement. Advice and comments were saved without grades.

| Sample | Pages per model | Role |
| --- | ---: | --- |
| Development | 5 | Identify failure patterns |
| Primary | 5 | Test the locked criteria on a new manuscript |
| Secondary | 12 | Additional decisions and safeguards for the same held-out study |

The held-out analysis was fixed before measurement. A reader had to meet all three criteria.

1. Exceed the best constant answer per question across the five primary pages. This reference uses the provisional key.
2. Change its publication decision correctly when only the journal policy changes.
3. Correctly distinguish a true finding from a false one when the review stays fixed and the table changes.

Neither model met any of the three criteria. The factual contrast changed multiple table entries together. The later single-count comparison addressed that limitation on development material.

## Execution

The readers were Qwen2.5-3B-Instruct and Qwen2.5-7B-Instruct, using 4-bit NF4 weights, bfloat16 computation, greedy decoding, one beam, a 384-token cap and a fresh context for each page. The two readers received the same prompt set. Their main-study orders were reversed. Model size and order therefore varied together.

The full questionnaire required a numbered answer using a listed choice. Missing and malformed answers counted as misses. The single-question conditions required one listed word. Software abstained if either input to the combined decision was invalid. Each arm kept its original denominator.

Saved prompts and scores were checked against the protocol. These checks establish consistency with the provisional key. No independent human reviewer validated that key.

## Exploratory work

The four follow-ups used related variants of the development manuscript. Their individual plans were locked before those runs, after earlier results were known.

| Diagnostic | Measured replies | Comparison |
| --- | ---: | --- |
| Policy | 3,456 | Full questionnaire with original instructions or an added evidence checklist |
| Facts | 3,024 | Verify a reported number, a threshold judgment or both |
| Row swaps | 1,728 | Keep a number present in the table but change which row contains it |
| Components | 5,184 | Ask the publication question alone or combine two extracted facts in software |

Including the 44 main-study replies gives 13,436 measured replies. These are correlated observations from two manuscript families. Response volume cannot stand in for independent replication.

### Policy and components

The grid varied target field, row order, policy wording, policy requirement, reviewer tone, scope of the claim, reporting status and the result in another field. Holding all features except policy and reporting status fixed yielded 216 sets of four pages.

For the two-question conditions, software required more work only if every comparison was required and the count was missing. Every request concerned reporting an existing count. Applying the same rule to requests for new samples would exceed its scope. An improvement over the original full questionnaire required more entirely correct sets and no decrease in either pair total. No component condition met that rule for either reader.

The checklist and the single-question versions changed prompt length as well as content. The order comparison swaps which evidence question appears first. A correct final decision can still conceal an incorrect input.

### Facts and row swaps

In the facts diagnostic, one table count changed while the review stayed fixed. A successful pair required both judgments to match. Each contrast has 72 pairs. Two contrasts share the page where both parts of a claim are correct.

In a row-swap block, two possible claims are crossed with two placements of the same counts. A reader that searches for a number anywhere finds it on every page yet fails every complete block. Checking only the first row solves 24 of 72 blocks because the target appears first one third of the time. Across the measured models and conditions, the best complete-block score was 1 of 72.

## Data dictionary

- [publication.csv](data/publication.csv) pools the final publication question across all 17 held-out pages. Each column gives the requirement under the key followed by the model's answer. A correct decision is either required with a yes or optional with a no. The pooled result is descriptive and does not replace the primary tests.
- [scores.csv](data/scores.csv) records matches, the constant reference and the denominator for each sample and model.
- [policy_patterns.csv](data/policy_patterns.csv) is a histogram. Each of the four binary fields means that the publication decision matched the key (1) or missed (0). The first pair concerns missing results and the second pair concerns reported results. Within a pair, permissive policy comes first. Frequency counts how many sets shared that pattern. Zero-frequency patterns are omitted. Only a row of four ones contributes to complete-set success.
- [facts.csv](data/facts.csv) counts correct pairs for number-only and judgment-only claims, then for combined claims with either a wrong count alone or both parts wrong.
- [swaps.csv](data/swaps.csv) counts correct pages, pairs varying table placement, pairs varying the review and complete blocks. The denominators are 288, 144, 144 and 72 respectively. These columns overlap.

The model labels 3B and 7B identify the two checkpoints. Neutral and checklist use the full questionnaire. Alone asks only the publication question in the policy table or only the factual question in the other diagnostics. Policy first and count first refer to the order of the two evidence questions. The policy table combines the original and checklist results with the three component conditions. It counts the original run once.

## Interpretation

See [Related work](RELATED_WORK.md) for the distinction between factual checking, actionable suggestions and required work. The [open evaluation](OPEN_RESULTS.md) uses new cases and a separate scoring rule. Its replies are excluded from the 13,436 above.

The main comparisons are behavioral tests of which decisions should change when specified evidence changes. The design can be compared with [CheckList](https://aclanthology.org/2020.acl-main.442/) and relates to work on [checking factual premises in peer reviews](https://arxiv.org/abs/2610.21046). The specific focus here is the distinction between identifying an error and justifying an additional demand. The small synthetic pilot does not support a population error rate, a model ranking or a claim of readiness for deployment.
