# Marshmallow fixture qualification

The CPU fixture for `marshmallow-code__marshmallow-1359` qualifies against Marshmallow commit `b40a0f4e33823e6d0f341f7e8684e359a99060d1` and tree `56ab4168ce6d8c0cc990e6c2ae4f4c605ef2c6ef`. The snapshot contains 78 tracked files, including 34 Python files. The grader reads the row from the pinned SWE-bench Lite development split. [Marshmallow source](https://github.com/marshmallow-code/marshmallow/tree/b40a0f4e33823e6d0f341f7e8684e359a99060d1) · [SWE-bench Lite data](https://huggingface.co/datasets/SWE-bench/SWE-bench_Lite/tree/b0dde1093fe417d83b7184254edf8199c1f0dff5/data)

## Measured results

The run used Python 3.12.4 and Git 2.54.0.windows.1 on Windows 11. The durations are wall-clock seconds per pytest invocation, including startup. Each invocation had a two-minute timeout. [Pinned Python dependencies](../pilot/marshmallow-requirements.txt)

| Source and check | Passed | Failed | Seconds |
| --- | ---: | ---: | ---: |
| Original, listed regressions | 76 | 0 | 1.324 |
| Original, full upstream suite | 911 | 0 | 5.110 |
| Original, protected target | 0 | 1 | 1.019 |
| Reference repair, target plus listed regressions | 77 | 0 | 1.134 |
| Reference repair, full suite with the protected target | 912 | 0 | 2.940 |
| Plausible incorrect repair, listed regressions | 76 | 0 | 1.300 |
| Plausible incorrect repair, protected target | 0 | 1 | 1.118 |

The original raised an `AttributeError` while constructing the nested fields. The incorrect repair let construction proceed with a default format, and the target rejected that format with an assertion failure. All seven checks had zero errors and zero skips.

Eight published regression IDs end at the first space in a parametrized test name. The runner resolves those eight IDs against pytest collection. It requires one unique match per ID and records the mapping with the logs. This lets the replay exercise all 76 published regression cases.

## Reproduce on Windows

Run these PowerShell commands from the Koda repository root with Git, curl and Python 3.12 on PATH. The first setup fetches the historical source and a 217 KB development data file.

```powershell
$fixture = 'evaluation-owner/marshmallow-1359'
$base = 'b40a0f4e33823e6d0f341f7e8684e359a99060d1'
New-Item -ItemType Directory -Force $fixture | Out-Null
git init --bare "$fixture/source"
git -C "$fixture/source" fetch --depth=1 --no-tags https://github.com/marshmallow-code/marshmallow.git $base
git -C "$fixture/source" update-ref refs/heads/base $base
curl.exe --fail --location --output "$fixture/dev.parquet" "https://huggingface.co/datasets/SWE-bench/SWE-bench_Lite/resolve/b0dde1093fe417d83b7184254edf8199c1f0dff5/data/dev-00000-of-00001.parquet"
python -m venv "$fixture/.venv"
& "$fixture/.venv/Scripts/python.exe" -m pip install -r pilot/marshmallow-requirements.txt
& "$fixture/.venv/Scripts/python.exe" -m pip check
& "$fixture/.venv/Scripts/python.exe" pilot/qualify_marshmallow.py $fixture
```

The runner verifies the dataset hash and Git tree, then extracts the base tree with `git archive` into temporary directories. It runs `python -m pytest` with `PYTHONPATH` pointing to each copy's `src` directory. It applies the target test and the repairs only in temporary, owner-side copies. Each run saves pytest logs, JUnit results and an aggregate report under `evaluation-owner/marshmallow-1359/runs/`. The aggregate report records the test, reference and incorrect patch hashes.

For the model pilot, provide the issue text and a fresh archive of the pinned base. Gate candidate execution through the isolated repository runner. Keep the owner-side directory, test patch, reference repair, complete benchmark row and any later upstream Git history out of its filesystem view. This fixture qualifies the grader on CPU. The model pilot will measure repository navigation and repair separately.
