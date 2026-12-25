# ReviewBurden

**Can a reviewer be right about a problem and still demand unnecessary work?**

ReviewBurden is a small synthetic study of how AI readers judge peer-review comments. It separates three decisions. Is the observation correct? Does the reviewer insist on a remedy? Does the journal actually require that remedy after the authors correct their claim?

In the held-out study, one reader matched **16 of 17 publication decisions** by answering “no” every time. It missed the only case that required more work. Both readers missed a matched pair where the journal policy alone changed the answer.

[Results](RESULTS.md) · [Study design and limits](METHODS.md) · [Aggregate data](data/)

## Try the idea

Python 3.10 or later is sufficient. The example and report use only the standard library.

```sh
python demo.py
python report.py --check
python -m unittest -v
```

The demo introduces a fictional archive digitizing glass plates. The reviewer correctly notices missing standard scans and asks the authors to make them. Whether that demand is justified depends on the journal's rule.

| State of the paper | Journal permits a single method | Journal requires comparison |
| --- | --- | --- |
| Standard scans missing | No additional scans required | Obtain standard scans |
| Standard scans reported | No additional scans required | No additional scans required |

The archive is a new teaching example. No model was evaluated on it. The program operates on structured records and shows where two simple shortcuts fail.

## What the pilot found

Two local Qwen2.5 Instruct models assessed supplied reviews of fictional manuscripts. On five held-out primary pages, both matched **15 of 35** structured answers. A constant answer chosen for each question after seeing the key matched 24. The 16-of-17 example above covers a single question across primary and secondary pages.

A follow-up on development material gave software two inputs from each model. Did the policy require comparison? Was the count already reported? The same two questions were also asked in reverse order.

| 7B model with a fixed decision rule | Missing result, both policies correct | Reported result, both policies correct | All four correct |
| --- | ---: | ---: | ---: |
| Policy question first | 216 / 216 | 43 / 216 | 43 / 216 |
| Reporting question first | 95 / 216 | 0 / 216 | 0 / 216 |

Each row uses the same 216 sets of related pages. A perfect switch score hid repeated demands for completed work. These results give us little confidence in either setup for grading.

## What can be reproduced

Run `python report.py` to rebuild [RESULTS.md](RESULTS.md) from four aggregate CSVs. The policy table is computed from frequencies of joint outcomes, so anyone can check how often both controls passed together. The other tables summarize exported counts.

This repository contains a demonstration and a report of a completed pilot. The original evaluation pages, answer keys, raw replies and run environment remain private. The included tests verify the example and aggregate calculations. Replaying individual answers or rerunning the original model experiment requires the private materials.

## Scope

The models share a family, the manuscripts are fictional, and the answer key has no independent human validation. No human review time or labor savings were measured. The follow-ups reuse development material and cannot establish general performance on scientific peer review.
