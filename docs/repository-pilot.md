# Repository repair pilot

The Marshmallow pilot gives the selected Qwen3.8-27B Q4 the original repository snapshot and the issue description with its minimal example. It removes the stack trace and follow-up diagnosis because they disclose source locations. The model sees no initial file list. [Qualified fixture](marshmallow-fixture.md)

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

The launcher and runner default to `uncensored-q4`. For the historical stock experiments below, select `standard-q4` in both terminals as described in the [launch instructions](../README.md#run-the-baseline). The runner checks the active alias, file path, SHA-256 and chat template. Each run uses one 16,384-token context, seed 42, temperature zero, at most 3,072 completion tokens, 24 turns, 32 tool calls and 180 seconds. Thinking defaults to off. Reports record the model and reasoning mode, tool transcript, candidate diff, grading outcome and agent time under the owner-side `runs` directory.

## Marshmallow results on 26 November 2026

| Run | Highest input tokens | Output tokens | Agent time | Tool calls | End state | Protected suite |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Stock Q4, issue and checkout | 15,845 | 1,249 | 48.641 s | 29 | 24-turn limit | 911 passed, 1 failed |
| Stock Q4, development diagnostic with the relevant filename supplied | 14,649 | 1,182 | 45.734 s | 26 | 24-turn limit | 911 passed, 1 failed |
| Stock Q4, visible bug reproduction | 13,812 | 1,118 | 45.265 s | 26 | 24-turn limit | 911 passed, 1 failed |
| Stock Q4, visible bug reproduction with medium thinking | 4,600 | 1,923 | 62.797 s | 8 | Final response | 911 passed, 1 failed |

The unhinted model found the relevant file on turn 3 and read the faulty code on turn 4. The diagnostic read the same region on turn 2. In both cases the model continued paging through the file, made zero edits and invoked zero visible tests. Both final snapshots therefore reproduced the original protected failure. Supplying the path shortened initial discovery by two turns without changing the outcome.

The original visible suite passed all 911 cases in WSL. The protected suite accepted the reference repair at 912/912 and rejected the original and incomplete fixes. A separate contract check passed with source changes transferred into a fresh grading snapshot and a unified diff produced.

To replay the development diagnostic, append `--file-hint src/marshmallow/fields.py` to the pilot command. The runner saves hinted attempts under a separate run name.

### Visible reproduction

Append `--visible-reproducer` to the stock command to expose a test built from the issue's minimal example. The runner first verifies that the original fails with an `AttributeError`. The model receives the test selector and failure type. Pytest can provide the traceback when the model requests the test. The original issue text, model, tools, prompts for tool use and budgets are otherwise the same.

The test checks that a schema can construct a list whose inner field is a DateTime. The original failed it. The reference repair and the incomplete repair both passed it. The independent protected suite still uses the original 912 cases and rejects the incomplete repair.

With the reproducer available, Qwen called it on turn 1, received the failing traceback from pytest, and read the faulty code on turn 2. It used the remaining turns searching and reading, with no source edit or subsequent test call. The visible reproduction elicited test execution and provided a faster route to the faulty code. The protected outcome remained a failure. This comparison covers one development issue and one run per setting.

### Reasoning mode

Append `--visible-reproducer --thinking medium` for the paired reasoning-mode comparison. The default is `--thinking off`. The runner sends the selected mode through the same Qwen chat template and records how many responses contain reasoning. Both modes share the same completion-token cap, including reasoning tokens counted by the server, and the same time, turn and tool-call limits.

On 27 November 2026, the medium-thinking run used the same visible reproduction, prompt, model, tool schemas and budgets as the thinking-off run. It returned reasoning in seven responses, edited one file on turn 4 and reran the targeted visible test on turn 5. Both that test and the full visible suite passed. The final response marked the repair verified.

The candidate stopped the crash by falling back to the default format when a container lacked schema options. The protected test failed because nested fields must inherit a format configured on their schema. A separate check confirmed that an explicit field format still worked on the original, reference repair and candidate. The visible and protected suites each contain 911 upstream tests and their own additional check. The protected failure invalidated the completion claim.

Medium thinking improved the repair workflow on this development case. Both modes still scored zero solves. Use the same controlled comparison on the next qualified cases to see whether the workflow improvement leads to more correct patches.

## Uncensored Q4 comparison

On 27 November 2026, Koda switched to JonathanColetti’s Qwen3.8-27B-Uncensored noMTP Q4_K_M from the local LM Studio cache. The file is 16,547,400,160 bytes and its SHA-256 matches the publisher’s `dfd8fee6cd48899bb8dae0c2f59c36cac5e5ee718287d6fa1b5bcfc169c419eb`. It embeds the same 8,952-byte chat template as the standard model. Both ran text-only on llama.cpp build `b1-33aeb17` with speculative decoding off. [Pinned file metadata](https://huggingface.co/JonathanColetti/Qwen3.8-27B-Uncensored-GGUF/blob/45d0fc0ad6cfcf9eeee6008ddaea925536409b18/Qwen3.8-27B-Uncensored-noMTP-Q4_K_M.gguf)

The installed pi client also completed a two-request exchange with the uncensored Q4. It called the file-read tool on a disposable fixture and returned the value the tool supplied. Both repository runs used `--visible-reproducer`. Each received the same prompt and tool schemas as the corresponding standard run, with the same limits and grader.

| Thinking | Tool calls executed | Output tokens | Agent time | End state | Protected suite |
| --- | ---: | ---: | ---: | --- | --- |
| Off | 31 | 1,308 | 49.672 s | Next tool batch exceeded the 32-call limit | 911 passed, 1 failed |
| Medium | 24 | 3,072 | 110.125 s | Completion-token limit | 911 passed, 1 failed |

With thinking off, the model ran the visible reproducer and made no edit. With medium thinking, it produced the exact same source diff as standard Q4. Its edit passed the visible reproducer and the two test files it selected. Both patches stopped the reported crash and failed to inherit the schema’s configured date format. The uncensored medium run reached its token limit before a final response. This single issue measures repository repair. It provides no estimate of refusal frequency across coding tasks.
