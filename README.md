# ReviewBurden

**Can a reviewer be right about a problem and still demand unnecessary work?**

ReviewBurden is a small synthetic study of how AI readers judge peer-review comments. It separates three decisions. Is the observation correct? Does the reviewer insist on a remedy? Does the journal actually require that remedy after the authors correct their claim?

In the held-out study, the 3B reader matched [**16 of 17 publication decisions**](RESULTS.md#publication-decisions-on-the-held-out-paper) by answering “no” every time. It missed the only case that required more work. Both readers missed a matched policy change. That pair is described in the [original methods](METHODS.md) and requires the private records to verify.

[Original results](RESULTS.md) · [Study design](METHODS.md) · [Related work](RELATED_WORK.md) · [Qwen evaluation](OPEN_RESULTS.md) · [Phi and Mistral](FAMILY_RESULTS.md) · [Reproduction guide](REPRODUCE.md)

## Try the idea

Open [explore.html](explore.html) locally in a browser to change the journal rule and the evidence, then see why 22 changed decisions left one model’s score unchanged. It runs offline and collects no responses.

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

Each row uses the same 216 sets of related pages. A perfect switch score hid repeated demands for completed work. These results give us little confidence in either setup for grading.

## Run the new evaluation

The [open exercise](OPEN_PROTOCOL.md) introduces six fictional studies. For each one, the journal rule, the status of a planned check, the accuracy of a numerical criticism and the force of a request vary independently. The test groups four versions of a paper together and asks whether the reader got **all four** work decisions right.

Always answering “no” succeeds on 72 of 96 work decisions and fails all 24 groups. Run `python open_suite.py baselines` to see how this happens. Across six conditions, the [two Qwen models](OPEN_RESULTS.md) passed between zero and two of the 24 groups under the original format rule. A post hoc check that accepted unlabeled answers raised the 7B result to four groups in each order. The [reproduction guide](REPRODUCE.md) explains how to generate the prompts, run local inference and compare your results.

### Two additional model families

We repeated the exercise with [Phi-3.5 Mini and Mistral 7B](FAMILY_RESULTS.md). Mistral matched 68 of 96 individual work decisions in each order, yet changed 22 answers when we rearranged the evidence. It passed four of 24 complete groups in one order and five in the other. Phi never followed the full response format. We examined that failure separately and ran a [two-choice test](WORK_CHOICE.md) on both models.

### Does the right journal matter?

Qwen 7B in the original order passed **0 of 24** single-journal groups and **0 of 96** two-journal blocks with the work already done. Yet it sometimes distinguished the rules. With the check missing, it changed from no to yes in **97 of 192** pairs when the applicable rule tightened and **29 of 192** when the other journal's rule tightened. Each comparison included 13 tied pairs. None of the four readers got a full set right across both journal names and positions in either order. The [two-journal results](SCOPE_RESULTS.md) include the single-journal baseline and completed-work controls. See the [interpretation](RELATED_WORK.md#a-competing-explanation-to-test).

### Can the authors fix the claim instead?

In eight new studies we asked whether authors still needed a comparison after withdrawing a claim of superiority. We also asked whether publication was permitted without further evidence. Phi passed one of 16 groups on the first question. The other three models passed none. **No model passed a group on both questions.** Mistral gave the same answer to the two opposite questions in 93 of 128 cases. See the [claim-withdrawal results](TRANSFER_RESULTS.md) and [plan fixed before the run](TRANSFER_PLAN.md).

## What can be reproduced

Run `python report.py` to rebuild [RESULTS.md](RESULTS.md) from five aggregate CSVs. The policy table is computed from frequencies of joint outcomes, so anyone can check how often both controls passed together. The other tables summarize exported counts.

The original evaluation pages, answer keys, raw replies and run environment remain private. Replaying the earlier study requires those materials. The new exercise ships with its own prompt generator, key, scorer and optional offline runner. Its prompts were designed after the original results were known. Its scores are exploratory and stay separate from the held-out study.

## Scope

The original readers share a model family. The open exercise now covers three families. The manuscripts are fictional and the answer key has no independent human validation. No human review time or labor savings were measured. The follow-ups use synthetic development material and cannot establish general performance on scientific peer review.

## License and citation

The software uses the [MIT License](LICENSE). Original research materials, including fictional case text embedded in code, use [CC BY 4.0](LICENSE-CC-BY-4.0) where rights apply. See [scope, attribution and model terms](PROVENANCE.md). To cite this project, use [CITATION.cff](CITATION.cff) and identify the commit and exercise.
