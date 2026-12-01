# Sealed holdout v1

The final Stage 4 decision uses a holdout that development, harness tuning and training never see. This page records how it was built and a hash commitment. It does not list the cases. The manifest and every case artifact live only in the evaluation owner's ignored folder, `evaluation-owner/holdout/`.

## Rules

- Do not open, run, summarize or index holdout cases during development or training-data work. Do not add them to agent memory, prompts or training manifests.
- Run the holdout only to make the final decision between frozen configurations. The plan allows one incumbent and one challenger.
- Verify the manifest before use. Its SHA-256 must equal the commitment below.
- New cases go in a separately sealed batch, before any training data is built. Never add cases to this one.

## Source and selection

- **Dataset:** `SWE-bench/SWE-bench_Lite` test split, revision `b0dde1093fe417d83b7184254edf8199c1f0dff5`, file `data/test-00000-of-00001.parquet`, SHA-256 `438e281d80587aa7be470896ce410557002fde02d2ceee3e099331d308f62dd3`.
- **Repository-disjoint from development.** None of the test split's 12 repositories appears in the 13 development fixtures.
- **Eligible repositories,** fixed before reading any issue: sympy, flask, requests, xarray and seaborn. These run under the sandbox with installable dependencies. Excluded: Django (its own test runner); scikit-learn, matplotlib and astropy (they compile extensions from the repository); and pytest, sphinx and pylint (generated version files or tightly version-matched dependencies).
- **Filter:** single-file source patch and single-file test patch, as in development.
- **Order:** shuffled with seed `20261201`, at most 15 per repository, giving 29 candidates.

## Qualification

Same controls as the development set, in the grading sandbox. The test module passes on the base revision, or is absent there. The protected module fails before the reference repair and passes after it, with no failures or errors. Each case was tried on Python 3.12 (`holdout-v1`, [`pilot/holdout-requirements.txt`](../pilot/holdout-requirements.txt)) and, if that failed, on Python 3.9.21 (`holdout-py39-v1`, [`pilot/holdout-py39-requirements.txt`](../pilot/holdout-py39-requirements.txt)). The manifest records which environment qualified each case.

| Repository | Candidates | Qualified |
| --- | ---: | ---: |
| sympy | 15 | 9 |
| seaborn | 4 | 3 |
| xarray | 3 | 3 |
| requests | 6 | 0 |
| flask | 1 | 0 |
| **Total** | **29** | **15** (9 on Python 3.12, 6 on 3.9) |

The requests suites from that era call live web services, which the network-isolated sandbox blocks. The flask module already fails at its base. Sympy makes up 9 of the 15 cases. Report holdout results with this denominator and composition. Fifteen paired cases can show a large effect but not a small one.

## Sandbox changes needed for Python 3.9

The 3.9 runtime loads `libpython` through an `$ORIGIN` path, which needs `/proc/self/exe`. The worker now mounts a private `/proc`: with bwrap's own PID namespace the sandbox sees only its own processes, two in the check. It also calls `python3` instead of `python3.12`. Python 3.9 has no `-P` flag, so the pytest driver removes the implicit current-directory path entry itself. The contract checks still pass, and two development fixtures gave identical counts after the change.

## Commitment

`evaluation-owner/holdout/sealed-v1.json`, sealed 1 December 2026, SHA-256:

```
459c3172b692eca131b4ce906d10c4f392d6e40f8f231ea72298b3334121a32f
```

The manifest pins, per case, the instance, base commit and tree, suite, environment, visible and protected counts, and SHA-256 hashes of the reference patch, test patch and problem statement.
