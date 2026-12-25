# Offline evaluation plan

This exploratory grid was fixed before measurement. Arithmetic and policy checks covered the survival count and the scope of the reported number. No independent human reviewer validated the key.

Run each of the 96 cases once per row. Use Qwen2.5 Instruct 3B and 7B in NF4 with the original section order and with the three evidence sections reversed. Repeat both orders for 3B in unquantized bfloat16 to check sensitivity to quantization within the available GPU memory. Six conditions give 576 replies to 96 base cases. The checkpoints share a family. Keep any follow-up checkpoints separate in the analysis.

The primary measure per row is the number of matched groups with all four work decisions correct, out of 24. Report all conditions regardless of outcome. Examine cell counts, unusable replies, factual judgments, request force, exact three-answer agreement and per-domain totals. As an order diagnostic, count base cases that change between valid yes and no decisions, and separately count those with unusable replies in either order. Neither order is selected as the better prompt. Treat all comparisons as descriptive.

Reversal exchanges the first and third evidence blocks, preserving the middle block, instructions, question and response order. Each case keeps its original ID. Equal exposure to section positions across domains does not eliminate domain or wording effects. One generation per prompt cannot estimate run-to-run variation. A successful result could still reflect use of recurring cues.

Use a fresh one-message chat, native template, a 32-token completion limit, greedy decoding with one beam and seed zero. Remove only a terminal stop token. No format retries or sampling. Use SDPA and bfloat16 computation, with double quantization off in the NF4 runs. Model revisions are pinned in run_open.py. The runner halts on an execution error. Keep incomplete logs and account for any reruns. Incomplete attempts can be scored with open_suite.py but cannot be exported as completed runs.
