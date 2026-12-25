# Related work

A review comment can be true, clear and easy to act on while the work it demands is still unnecessary. A test of factual checking or useful advice cannot stand in for a test of whether more work is warranted. The last judgment also depends on what the paper claims, what it already reports and what the journal requires.

## Three different judgments

Factuality asks whether a comment describes the paper correctly. Actionability asks whether authors could carry out the request. Warranted work asks whether they must do so before publication. ReviewBurden also records the force of a request. A reviewer may insist on a check that the journal leaves optional. That measures insistence separately from necessity. Feasibility falls outside the scoring rule.

The [Committee on Publication Ethics guidelines (2017)](https://doi.org/10.24318/cope.2019.1.9) address the last question. They ask reviewers to separate investigations a paper needs to support its claims from those that would extend it. They give no estimate of how often reviewers do so. A journal could also have its own requirement, one that still applies after authors narrow a claim. Each prompt states the applicable rule.

## What the closest research measures

On factuality, [Song et al. (2026, preprint)](https://arxiv.org/abs/2610.21046) study factual errors in human and AI reviews. Their method breaks a comment into premises and checks each against the paper. [Teo et al. (2026, preprint)](https://arxiv.org/abs/2610.11087) insert contradictions into conference papers and test whether they are detected. ReviewBurden readers receive a finished review and an explicit rule, with no search of their own.

On action, [D'Arcy et al. (2024)](https://aclanthology.org/2024.acl-long.377/) link comments on computer science papers to the edits authors made. [Wu et al. (2026)](https://aclanthology.org/2026.findings-acl.1696/) use author rebuttals, including signs of concrete revision, to guide the generation of actionable feedback. Both draw on what authors did or said they would do. Authors may comply with an optional request or decline a necessary one, so a revision alone cannot settle whether the work was required.

## What the observations add to the argument

The test design follows two established ideas. [Ribeiro et al. (2020)](https://aclanthology.org/2020.acl-main.442/) test language systems one capability at a time. [Gardner et al. (2020)](https://aclanthology.org/2020.findings-emnlp.117/) make small, meaningful edits that usually change the correct answer. The design crosses two journal policies with two states of the paper. The answer must change with the policy when a result is missing and stay the same when the result is reported. A group counts only when all four answers are right.

In the development material, software applied the journal's rule to two facts the larger 7B model had read from each page. With the policy question first, both decisions were right in 216 of 216 groups when the result was missing. When it was already reported, both were right in only 43 of 216. The first score alone hides repeated demands for completed work.

The held-out study gives a similar warning. One model matched 16 of 17 publication decisions by always answering "no" and missed the only case that required work. Factual checking was weak too. After a swap of the same counts between table rows, the best development score was 1 of 72 complete groups.

## Which inferences fail

High agreement on one side of a contrast does not show understanding. A failure may come from misreading the page or breaking the reply format. Changing the question order also changed the scores. [Sclar et al. (2024)](https://proceedings.iclr.cc/paper_files/paper/2024/hash/6c0e99d736da621403018ca7b32b1a4d-Abstract-Conference.html) show that formatting choices can affect evaluations that include worked examples. Their result is a reason to vary presentation. It does not explain the question-order effect.

The study cannot estimate lost time. [Wallach et al. (2018)](https://link.springer.com/article/10.1186/s41073-017-0045-8) surveyed corresponding authors of clinical studies. Only 21% completed the survey. Among the 212 who could give approximate dates, the median interval from first submission to acceptance was five months. Elapsed time does not isolate unwarranted requests.

The [new open prompts](OPEN_PROTOCOL.md) are separate from the held-out decisions. The answer rule ships with them and their role is exploratory. Success on them could not reverse the held-out result, where neither model met the criteria fixed in advance.

## A competing explanation to test

The strongest rival explanation for success on the open prompts is phrase matching. A reader could learn that certain wording signals "yes" without working out which rule applies. To test this, take pages with a permissive policy and add a strict rule that the text assigns to a different journal. Phrase matching predicts more false demands for work. Stable, correct answers would count against it. Unusable replies need a separate count.

In the [two-journal test](SCOPE_RESULTS.md), changing the irrelevant policy sometimes changed the choice. Qwen 7B in the original order moved from no to yes on 29 of 192 such changes, compared with 97 of 192 changes to the applicable rule. Each comparison had 13 pairs with a tie. When policy lines stayed fixed and only the submitting journal changed, the model got both choices right on 30 of 96 pairs. A reader that always ignores the name could never do that. Sensitivity to the name and distraction by the other rule can coexist.

Even with a single journal, this reader passed zero of 24 groups in that order. Its difficulties therefore predate the distractor. The [protocol](SCOPE_PROTOCOL.md) describes the matched comparisons and their limits. This test compares two token scores and cannot identify which words caused a response or what a reader would write.
