# Materials and attribution

The [original methods](METHODS.md), [open evaluation](OPEN_RESULTS.md) and [model follow-up](FAMILY_RESULTS.md) describe the study materials and their limitations. A programmatic check of a rule is evidence about internal consistency. The answer key has no independent human validation.

In the [two-journal](SCOPE_PROTOCOL.md) and [claim-narrowing](TRANSFER_PLAN.md) exercises, the four local checkpoints received only the prompts. The answer key follows the stated fictional rules and was fixed before the runs.

## What travels with the repository

- An independent teaching example, generators for the open exercises, scoring code, local inference runners, tests and aggregate tables.
- A summary of the earlier private pilot. Its original pages, keys and individual replies are excluded. The public-facing files do not suffice to reproduce the original inferences.
- Citations to relevant literature in [Related work](RELATED_WORK.md). Cited publications remain subject to their own terms.

No model weights, tokenizer assets, third-party package copies or individual inference records are distributed. The model identifiers and revisions in [the runner](run_open.py) tell a reader which checkpoints were used.

## Licenses and credit

Copyright © 2026 ReviewBurden contributors, to the extent rights apply.

| Material | License |
| --- | --- |
| Program logic, tests, scripts, interface documentation, build and configuration files | [MIT](LICENSE) |
| Original research reports, teaching text, fictional study material, prompts, review comments, answer text and aggregate data compilations | [Creative Commons Attribution 4.0 International](LICENSE-CC-BY-4.0) |

These licenses cover different parts of the project. A Python generator may contain both. Its program logic uses MIT. Its original exercise text uses CC BY 4.0, including when exported. The same distinction applies to documentation with code examples. The research terms apply only to rights the contributors can grant. They do not restrict facts or other material for which permission is unnecessary.

When redistributing the software or substantial portions of it, retain the MIT copyright and permission notice. When sharing the research material, credit ReviewBurden contributors, link the [source](https://github.com/hiddenlif/ReviewBurden) and the [CC BY 4.0 license](https://creativecommons.org/licenses/by/4.0/), indicate changes, and retain any other notices required by the license.

An example credit for an adaptation follows.

> Adapted from [ReviewBurden](https://github.com/hiddenlif/ReviewBurden) by ReviewBurden contributors, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The fictional journal names have been changed.

External models, publications, tokenizers, dependencies and private files are outside this grant.

## External checkpoints

Consult the terms for the exact revision you use. The following links identify the sources for this study.

| Checkpoint | Terms supplied with the model |
| --- | --- |
| Qwen2.5-3B-Instruct | [Qwen Research License](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct/blob/aa8e72537993ba99e69dfaafa59ed015b17504d1/LICENSE) |
| Qwen2.5-7B-Instruct | [Model source, Apache 2.0](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct/tree/a09a35458c702b33eeacc393d103063234e8bc28) |
| Phi-3.5 Mini Instruct | [Model source, MIT](https://huggingface.co/microsoft/Phi-3.5-mini-instruct/tree/2fe192450127e6a83f7441aef6e3ca586c338b77) |
| Mistral 7B Instruct v0.3 | [Model source, Apache 2.0](https://huggingface.co/mistralai/Mistral-7B-Instruct-v0.3/tree/c170c708c41dac9275d15a8fff4eca08d52bab71) |

The 3B Qwen checkpoint has research and evaluation restrictions. Check its terms separately even if you also use the 7B checkpoint. You can run the demonstration, check the supplied counts and exercise the scoring logic without downloading any model.

## Citing results

Use [CITATION.cff](CITATION.cff) and include the commit, exercise, model revision, prompt order and scoring rule for the result being cited. If you change a prompt or parser, report the resulting numbers separately. Include the original denominator and any format failures.
