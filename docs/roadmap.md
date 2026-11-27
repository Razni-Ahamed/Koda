# Koda development roadmap

Koda’s primary outcome is independently verified software tasks completed per laptop-hour. Record failures, elapsed time, generated tokens, test results and any claims of success that the evidence does not support.

## Repository validation pilot

The first 12 development fixtures reached the scoring ceiling. A separate review of 30 reserved MLOps-Bench development cases found that each editable snapshot contains two files. Those cases remain useful for ML behavior tests. To measure whether Koda can find an unfamiliar bug, use the following three issues from the SWE-bench Lite development split. [Benchmark](https://huggingface.co/datasets/SWE-bench/SWE-bench_Lite/tree/b0dde1093fe417d83b7184254edf8199c1f0dff5) · [MLOps-Bench](https://github.com/oracle-samples/mlops-bench/tree/8f48b685df0491af048bde4b56c7917d0e42d336)

| Starting repository | Development issue | Tracked files | Starting revision |
|---|---|---:|---|
| Marshmallow | Nested DateTime fields in lists and tuples, instance 1359 | 78 | [b40a0f4](https://github.com/marshmallow-code/marshmallow/tree/b40a0f4e33823e6d0f341f7e8684e359a99060d1) |
| pvlib | Golden-section search with equal bounds, instance 1606 | 324 | [c78b50f](https://github.com/pvlib/pvlib-python/tree/c78b50f4337ecbe536a961336ca91a1176efc0e8) |
| SQLFluff | Parser crash with repeated terminators, instance 1517 | See pinned tree | [304a197](https://github.com/sqlfluff/sqlfluff/tree/304a197829f98e7425a46d872ada73176137e5ae) |

1. The Marshmallow fixture qualified on CPU. The target rejected the original and a plausible wrong fix. The reference repair passed all 912 checks in the full suite with the target applied. [Results and reproduction](marshmallow-fixture.md)
2. The repository runner now supports directory listing, bounded search, nested reads and edits, and isolated visible pytest. Its contract checks passed for path confinement, recovery, timeouts and output limits. [Runner and reproduction](repository-pilot.md)
3. On Marshmallow, both Q4 models made no edit with thinking off. With medium thinking they produced identical patches and failed the protected schema-format check. The pvlib and SQLFluff graders now accept the references and reject two plausible wrong fixes. [Marshmallow comparison](repository-pilot.md#uncensored-q4-comparison) · [New repository fixtures](repository-validation.md)

## Decisions after validation

- If supplying filenames closes the gap, focus on repository search and context selection.
- If a model repeatedly finds the right files and struggles to repair them, use the public pi specialist as a separate comparison on its documented standard base. Its published behavioral results used BF16 and vLLM. Local Q4 effectiveness is unmeasured. [Specialist model card](https://huggingface.co/harness-hub/Qwen3.8-27B-pi-adapted-GGUF)
- Consider custom QLoRA only for a persistent, independently gradable error with suitable training data. For Koda’s current target, verify the derivative’s trainable checkpoint, tokenizer and its relationship to the evaluated GGUF before acquiring weights. Compare any adapter to its own frozen base on the same tasks and budget. [Derivative checkpoint](https://huggingface.co/JonathanColetti/Qwen3.8-27B-Uncensored)

Use independently graded outcomes from the three cases to select the next execution-loop experiment.
