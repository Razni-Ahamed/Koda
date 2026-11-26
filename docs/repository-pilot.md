# Repository repair pilot

The Marshmallow pilot gives stock Qwen3.8-27B Q4 the original repository snapshot, the issue description and its minimal reproducer. It removes the stack trace and follow-up diagnosis because they disclose source locations. The model sees no initial file list. [Qualified fixture](marshmallow-fixture.md)

## Tool contract

- List directories, search for literal text, and read files in bounded pages. Paths are relative to the checkout.
- Replace a unique span in a Python file under `src/` after reading that file. Re-read before another edit. The checkout's test files are available to read.
- Run the upstream suite, a test file, or a pytest node under `tests/`. The command uses a fixed entry point and receives a bounded output tail and an exit code.

The Windows controller writes edits into a disposable source snapshot. The WSL worker runs pytest with Bubblewrap, a read-only checkout and runtime mounts, isolated networking, a limited temporary filesystem and bounded output. The original visible suite runs before inference. For grading, the controller applies the model's source changes and the protected test patch to a second export of the same revision. The grader receives no model transcript, and its output never enters the conversation. It requires all 912 cases to pass. Within the grade process, candidate code and pytest share an interpreter.

## Run on the Windows and WSL host

Prepare the owner fixture and Windows Python environment using the [fixture setup](marshmallow-fixture.md#reproduce-on-windows). Supply a dedicated Linux Python 3.12 distribution and an isolated package directory for WSL Ubuntu. This run used a cached Python 3.12.16 installation, Bubblewrap 0.11.1 and the [pinned test packages](../pilot/pytest-requirements.txt). In the commands below, `$pythonRoot` and `$packages` are absolute Linux paths for those two directories.

```powershell
$requirements = (wsl -d Ubuntu --exec wslpath -a (Resolve-Path pilot/pytest-requirements.txt).Path).Trim()
wsl -d Ubuntu --exec "$pythonRoot/bin/python3.12" -m pip install --target $packages -r $requirements
python pilot/run_repository.py --contracts --python-root $pythonRoot --packages $packages
```

The contract check verifies path confinement, nested reads and edits, recovery after a failing test, isolation from an owner-side file and the network, timeouts, and the output limit. Start the [existing local Q4 server](../README.md#run-the-baseline) in another terminal, then run the pilot.

```powershell
$fixture = 'evaluation-owner/marshmallow-1359'
& "$fixture/.venv/Scripts/python.exe" pilot/run_repository.py $fixture --python-root $pythonRoot --packages $packages
```

The runner checks the model file hash and chat template before starting. The first run uses one 16,384-token context, thinking off, seed 42, temperature zero, at most 3,072 completion tokens, 24 turns, 32 tool calls and 180 seconds. Time and tokens spent on the candidate repair are recorded separately from grading. Reports, the candidate diff and the tool transcript go under the ignored owner-side `runs` directory.

## Marshmallow results on 26 November 2026

| Run | Highest input tokens | Output tokens | Agent time | Tool calls | End state | Protected suite |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Stock Q4, issue and checkout | 15,845 | 1,249 | 48.641 s | 29 | 24-turn limit | 911 passed, 1 failed |
| Stock Q4, development diagnostic with the relevant filename supplied | 14,649 | 1,182 | 45.734 s | 26 | 24-turn limit | 911 passed, 1 failed |

The unhinted model found the relevant file on turn 3 and read the faulty code on turn 4. The diagnostic read the same region on turn 2. In both cases the model continued paging through the file, made zero edits and invoked zero visible tests. Both final snapshots therefore reproduced the original protected failure. Supplying the path shortened initial discovery by two turns without changing the outcome.

The original visible suite passed all 911 cases in WSL. The protected suite accepted the reference repair at 912/912 and rejected the original and incomplete fixes. A separate contract check passed with source changes transferred into a fresh grading snapshot and a unified diff produced.

For a follow-up, give Qwen a visible check that exercises the issue's minimal reproduction, or test a prompt that asks for a concrete hypothesis and a verification step before further paging. Change one variable at a time. These two runs examine one development issue and make the lack of progress after locating the code a concrete behavior to measure on the next cases.

To replay the development diagnostic, append `--file-hint src/marshmallow/fields.py` to the pilot command. The runner saves hinted attempts under a separate run name.
