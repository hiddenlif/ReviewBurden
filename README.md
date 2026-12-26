<h1>
<picture>
  <source media="(max-width: 560px) and (prefers-color-scheme: dark)" srcset="docs/repository/cover-phone-dark.svg">
  <source media="(max-width: 560px)" srcset="docs/repository/cover-phone.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/repository/cover-dark.svg">
  <img src="docs/repository/cover.svg" width="100%" alt="ReviewBurden. The criticism is right. Is the work necessary? A fictional journal permits a single method.">
</picture>
</h1>

## Which requests require more work?

Six models read 512 fictional cases in two orders. The highest count of correct decisions in both orders was **260 of 512**. Asking for every missing comparison scored **400**. That shortcut still imposed 112 unnecessary requests.

**[Read the paper](PAPER.pdf)** · [Text version](PAPER.md) · [Reader files](atlas/index.html) · [Changes](CHANGELOG.md)

**Try it offline.** Extract the full ZIP and open `atlas/index.html` in a browser. Switch the journal rule on a case. Then mark the comparison as complete and check which requests disappear.

**Verify the result.** From the extracted folder, run `python -m extension.replay`.

[Frozen protocol](extension/PROTOCOL.md) · [Decision scores](extension/scores.csv) · [Counts by answer](extension/by_answer.csv)

## Earlier experiments in fictional peer review

<p align="center"><a href="#try-the-experiment"><b>Try it</b></a> · <a href="METHODS.md"><b>Methods</b></a> · <a href="REPRODUCE.md"><b>Replay</b></a> · <a href="CITATION.cff"><b>Cite</b></a></p>

A reviewer spots a missing test. The journal allows the authors to use just one method. **Do the authors have to run the extra test?**

ReviewBurden asks AI models to make that decision in fictional peer reviews. To try a case before seeing the results, [open the experiment](#try-the-experiment).

## Mistral changed 22 answers and kept the same score

<picture>
  <source media="(max-width: 560px) and (prefers-color-scheme: dark)" srcset="docs/repository/order-phone-dark.svg">
  <source media="(max-width: 560px)" srcset="docs/repository/order-phone.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/repository/order-dark.svg">
  <img src="docs/repository/order.svg" width="100%" alt="Mistral 7B got 68 of 96 work decisions right in both orders. Eleven answers improved. Eleven regressed.">
</picture>

Mistral 7B read 96 fictional cases twice and decided whether the journal required more work. Each prompt contained a journal policy, a paper and a review. The second prompt swapped the first and last of those three sections. Mistral got [68 of 96 work decisions right](FAMILY_RESULTS.md) both times and changed 22 of its answers.

Of the 22 [changed answers](data/family_order.csv), nine went from yes to no. The other 13 went from no to yes. Correctness is a separate question. Every change turns a right answer wrong or a wrong answer right, so equal [scores](data/family_scores.csv) mean 11 gains and 11 losses.

ReviewBurden separates three questions. Is the observation correct? Does the reviewer insist on a remedy? Does the journal require it? The [related research](RELATED_WORK.md) explains why each needs a separate test.

## Qwen 3B missed the only case that required work

> **Private records.** The pilot's pages, answer key and individual replies are not in this repository. You can check the addition below. Checking the decisions behind it would require those private records. The [study design](METHODS.md) describes the pilot's methods.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/strip-dark.svg">
  <img src="assets/strip-light.svg" width="100%" alt="Qwen 3B answered no every time. All 16 optional cases were correct. The only required case was missed.">
</picture>

On one fictional held-out paper, Qwen 3B matched [16 of 17 publication decisions](RESULTS.md#publication-decisions-on-the-held-out-paper) by answering “no” every time. The 7B reader caught the required case. It also demanded extra work in nine optional cases. Neither reader changed its decision correctly when only the journal policy changed.

## Try the experiment

Download or clone the repository and open [index.html](index.html) in a browser for the illustrated article. Open [explore.html](explore.html) to change the journal rule and the evidence, then see why 22 changed decisions left one model’s score unchanged. Both pages run offline. GitHub’s file view shows their source.

Python 3.10 or later is sufficient. The example and report use only the standard library.

```sh
python demo.py
python open_suite.py baselines
python report.py --check
python -m unittest -v
```

The demo introduces a fictional archive digitizing glass plates. The reviewer correctly notices missing standard scans and asks the authors to make them. Whether that demand is justified depends on the journal's rule.

| State of the paper | Journal permits a single method | Journal requires comparison |
| --- | --- | --- |
| Standard scans missing | No additional scans required | Obtain standard scans |
| Standard scans reported | No additional scans required | No additional scans required |

The archive is a new teaching example. No model was evaluated on it. The program operates on structured records and shows where two simple shortcuts fail.

## What the original pilot found

Two local Qwen2.5 Instruct models assessed supplied reviews of fictional manuscripts. On five held-out primary pages, both matched **15 of 35** structured answers. A constant answer chosen for each question after seeing the key matched 24. The 16-of-17 example above covers a single question across primary and secondary pages.

A follow-up on development material gave software two inputs from each model. Did the policy require comparison? Was the count already reported? The same two questions were also asked in reverse order.

| 7B model with a fixed decision rule | Missing result, both policies correct | Reported result, both policies correct | All four correct |
| --- | ---: | ---: | ---: |
| Policy question first | 216 / 216 | 43 / 216 | 43 / 216 |
| Reporting question first | 95 / 216 | 0 / 216 | 0 / 216 |

Each row uses the same 216 sets of related pages. A perfect switch score hid repeated demands for completed work. Neither question order consistently distinguished completed work from missing work.

## Run the new evaluation

The [open exercise](OPEN_PROTOCOL.md) introduces six fictional studies. For each one, the journal rule, the status of a planned check, the accuracy of a numerical criticism and the force of a request vary independently. The test groups four versions of a paper together and asks whether the reader got **all four** work decisions right.

Always answering “no” succeeds on 72 of 96 work decisions and fails all 24 groups. Run `python open_suite.py baselines` to see how this happens. Across six conditions, the [two Qwen models](OPEN_RESULTS.md) passed between zero and two of the 24 groups under the original format rule. A post hoc check that accepted unlabeled answers raised the 7B result to four groups in each order. The [reproduction guide](REPRODUCE.md) explains how to generate the prompts, run local inference and compare your results.

### Two additional model families

The [same exercise with Phi-3.5 Mini and Mistral 7B](FAMILY_RESULTS.md) exposed different failure modes. Mistral passed four of 24 complete groups in one order and five in the other. Phi never followed the full response format. A [two-choice test](WORK_CHOICE.md) examined both models without the full format requirement.

### Does the right journal matter?

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/bars-dark.svg">
  <img src="assets/bars-light.svg" width="100%" alt="In the original order, Qwen 7B changed from no to yes on 97 of 192 applicable policy changes and 29 of 192 unrelated policy changes.">
</picture>

Qwen 7B in the original order passed **0 of 24** single-journal groups and **0 of 96** two-journal blocks with the work already done. Yet it sometimes distinguished the rules. With the check missing, it changed from no to yes in **97 of 192** pairs when the applicable rule tightened and **29 of 192** when the other journal's rule tightened. Each comparison included 13 tied pairs. None of the four readers got a full set right across both journal names and positions in either order. The [two-journal results](SCOPE_RESULTS.md) include the single-journal baseline and completed-work controls. See the [interpretation](RELATED_WORK.md#a-competing-explanation-to-test).

### Can the authors fix the claim instead?

Eight new fictional studies posed the decision two ways. Do the authors still need a comparison after withdrawing a claim of superiority? Can the journal publish the paper without more evidence? Phi passed one of 16 groups on the first question. The other three models passed none. **No model passed a group on both questions.** Mistral gave the same answer to the two opposite questions in 93 of 128 cases. See the [claim-withdrawal results](TRANSFER_RESULTS.md) and [plan fixed before the run](TRANSFER_PLAN.md).

## What can be reproduced

A [clean offline replay](REPRODUCE.md#same-machine-replay) on the same machine matched all 9,280 records and ten exported tables across 26 conditions. These repeated measurements are separate from the private pilot.

Run `python report.py` to rebuild [RESULTS.md](RESULTS.md) from five aggregate CSVs. The policy table is computed from frequencies of joint outcomes, so anyone can check how often both controls passed together. The other tables summarize exported counts.

The original evaluation pages, answer keys, raw replies and run environment remain private. Replaying the earlier study requires those materials. The new exercise ships with its own prompt generator, key, scorer and optional offline runner. Its prompts were designed after the original results were known. Its scores are exploratory and stay separate from the held-out study.

## Scope

The original readers share a model family. The open exercise now covers three families. The manuscripts are fictional and the answer key has no independent human validation. No human review time or labor savings were measured. The follow-ups use synthetic development material and cannot establish general performance on scientific peer review.

## License and citation

The software uses the [MIT License](LICENSE). Original research materials, including fictional case text embedded in code, use [CC BY 4.0](LICENSE-CC-BY-4.0) where rights apply. See [scope, attribution and model terms](PROVENANCE.md). To cite this project, use [CITATION.cff](CITATION.cff) and identify the commit and exercise.
