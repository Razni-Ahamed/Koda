# Koda development roadmap

Koda’s primary outcome is independently verified software tasks completed per laptop-hour. Record failures, elapsed time, generated tokens, test results and any claims of success that the evidence does not support.

## Repository validation pilot

The first 12 development fixtures reached the scoring ceiling. A separate review of 30 reserved MLOps-Bench development cases found that each editable snapshot contains two files. Those cases remain useful for ML behavior tests. To measure whether Koda can find an unfamiliar bug, use the following three issues from the SWE-bench Lite development split. [Benchmark](https://huggingface.co/datasets/SWE-bench/SWE-bench_Lite/tree/b0dde1093fe417d83b7184254edf8199c1f0dff5) · [MLOps-Bench](https://github.com/oracle-samples/mlops-bench/tree/8f48b685df0491af048bde4b56c7917d0e42d336)

| Starting repository | Development issue | Tracked files | Starting revision |
|---|---|---:|---|
| Marshmallow | Nested DateTime fields in lists and tuples, instance 1359 | 78 | [b40a0f4](https://github.com/marshmallow-code/marshmallow/tree/b40a0f4e33823e6d0f341f7e8684e359a99060d1) |
| pvlib | Golden-section search with equal bounds, instance 1606 | 324 | [c78b50f](https://github.com/pvlib/pvlib-python/tree/c78b50f4337ecbe536a961336ca91a1176efc0e8) |
| SQLFluff | Incorrect alias warning on a query without a join, instance 1625 | 1,727 | [14e1a23](https://github.com/sqlfluff/sqlfluff/tree/14e1a23a3166b9a645a16de96f694c77a5d4abb7) |

1. Qualify Marshmallow on CPU first. Confirm the target test fails on the original checkout, a reference fix passes the target and regression checks, and a plausible wrong fix is rejected. Keep protected tests, solution patches and later Git history outside the agent workspace.
2. Extend the flat-file baseline to support directory listing, bounded search, nested reads and edits, and a scoped visible test command. Verify those operations in isolation before scoring.
3. Run the frozen Q4 with thinking off on each qualified issue. Fix token and wall-time limits before the first scored run. If a repair fails, use a separate diagnostic run with the relevant filenames supplied and record whether that changes the result.

## Decisions after validation

- If supplying filenames closes the gap, focus on repository search and context selection.
- If the model finds the right files and struggles to repair them, compare the public pi specialist adapter on the same Q4, runtime, tools and budget. The published behavioral results used BF16 and vLLM. Local Q4 effectiveness is unmeasured. [Specialist model card](https://huggingface.co/harness-hub/Qwen3.8-27B-pi-adapted-GGUF)
- Consider custom QLoRA only for a persistent, independently gradable error with suitable training data. The standard BF16 source is approximately 55.6 GB. Evaluate a trained adapter against the strongest frozen baseline before spending disk space on a standalone export. [Standard checkpoint](https://huggingface.co/Qwen/Qwen3.8-27B/tree/37561816e66b5b9153b1b64c10968c18c1e6f4a0)

The repository pilot cases have been selected. Their local test environments and model scores are pending.
