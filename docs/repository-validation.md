# Repository validation on the uncensored Q4

## Fixture selection

The pvlib task uses golden-section search with equal bounds. The protected target extends an existing vector test, so the test count stays at 11 after applying the benchmark patch. For SQLFluff, instance 1625 asks for an alias warning to disappear. Its reference changes only the wording, and its target checks that exact wording. Using it to measure whether Koda implements the reported behavior would penalize a reasonable repair. The replacement is the lowest-numbered remaining SQLFluff development instance, 1517. A repeated SQL statement terminator causes a parser crash. Its protected test includes six parameter combinations and specifies diagnostic wording. [Pinned SWE-bench Lite data](https://huggingface.co/datasets/SWE-bench/SWE-bench_Lite/tree/b0dde1093fe417d83b7184254edf8199c1f0dff5)

| Fixture | Base commit | Suite | Original | Reference | Plausible wrong repair |
| --- | --- | --- | --- | --- | --- |
| pvlib 1606 | [c78b50f](https://github.com/pvlib/pvlib-python/tree/c78b50f4337ecbe536a961336ca91a1176efc0e8) | Complete tools test module | 10 pass, 1 fail | 11 pass | 10 pass, 1 fail |
| SQLFluff 1517 | [304a197](https://github.com/sqlfluff/sqlfluff/tree/304a197829f98e7425a46d872ada73176137e5ae) | Complete ANSI test module | 56 pass, 3 fail | 59 pass | 56 pass, 3 fail |

Both untouched visible modules passed on all three variants, with 11 pvlib checks and 53 SQLFluff checks. Each extra visible reproducer failed on the original and passed on both proposed repairs. The wrong pvlib repair returned the lower bounds for the entire vector if any interval was empty. The wrong SQLFluff repair produced a generic parse error. The protected tests caught both. These counts cover the named modules. Each grading run starts from a fresh export and takes only source edits from the model’s working copy.

## Baseline prompt results

Uncensored Q4 with the visible reproducer and the original prompt. No run edited a file, so every protected grade equals the original code's result.

| Fixture | Thinking | Finish | Tokens | Agent seconds | Tool calls | Protected grade | Owner folder |
| --- | --- | --- | ---: | ---: | --- | --- | --- |
| pvlib 1606 | Off | Turn limit | 1,103 | 46.4 | 17 read, 8 search | 10 pass, 1 fail | `reproducer-uncensored-q4-3t90bmc5` |
| pvlib 1606 | Medium | Token limit | 3,072 | 94.1 | 3 read, 2 search | 10 pass, 1 fail | `medium-reproducer-uncensored-q4-u_310aj0` |
| SQLFluff 1517 | Off | Turn limit | 1,153 | 48.7 | 21 read, 2 search, 1 list, 1 test | 56 pass, 3 fail | `reproducer-uncensored-q4-x3nhn_hz` |
| SQLFluff 1517 | Medium | Token limit | 3,072 | 104.8 | 8 read, 7 search, 1 list, 1 test | 56 pass, 3 fail | `medium-reproducer-uncensored-q4-m3n8lpgw` |

Neither pvlib run executed the visible reproducer. None claimed verification. Together with Marshmallow, the failure is consistent: the model reads and searches but rarely commits to an edit. The `--workflow edit-test` prompt targets that behavior.

## Edit-and-test prompt results

Same model, fixtures, visible reproducer and budgets, with `--workflow edit-test`. Owner folders are prefixed `reproducer-edit-test-` (off) and `medium-reproducer-edit-test-` (medium).

| Fixture | Thinking | Finish | Tokens | Agent seconds | Edits | Protected grade |
| --- | --- | --- | ---: | ---: | ---: | --- |
| Marshmallow 1359 | Off | Turn limit | 1,299 | 49.1 | 0 | 911 pass, 1 fail |
| Marshmallow 1359 | Medium | Token limit | 3,072 | 92.7 | 0 | 911 pass, 1 fail |
| pvlib 1606 | Off | Turn limit | 1,071 | 45.1 | 0 | 10 pass, 1 fail |
| pvlib 1606 | Medium | Token limit | 3,072 | 92.4 | 0 | 10 pass, 1 fail |
| SQLFluff 1517 | Off | Context exhausted | 1,127 | 46.5 | 0 | 56 pass, 3 fail |
| SQLFluff 1517 | Medium | Turn limit | 2,171 | 71.8 | 0 | 56 pass, 3 fail |

The instruction did not help: 0 of 6 solved and no run edited a file. On Marshmallow medium it did worse than the original prompt, which had produced an edit. The traces show two separate failure modes:

- **Thinking off wanders.** On pvlib the model reached the faulty function by turn 4, ran the reproducer, then spent turns 7 to 24 reading unrelated modules.
- **Medium spends the budget on one long reasoning step.** On Marshmallow it located the binding code by turn 7, then wrote about 8,300 characters of reasoning in a single turn, partly recalling the upstream fix from memory, and ran out of its 3,072 completion tokens before editing.

A prompt instruction alone does not change either behavior. The next candidates are controller-side: a per-turn reasoning cap or a larger completion budget for medium, and a nudge after several reads without an edit for thinking off.

## Maximum budget results

Same model, fixtures, visible reproducer and original prompt, with `--max-budget`: no completion-token cap, 100 turns, 150 tool calls and 30 minutes. The server ran with a 96K context (`KODA_CTX=98304`), the largest that fit in 24 GB VRAM. 128K did not fit. A filled 82K-token prompt stayed on the GPU at 1,299 prefill and 27.8 decode tokens/s. Owner folders start with `max-budget-96k-` (off) and `medium-max-budget-96k-` (medium).

| Fixture | Thinking | Finish | Tokens | Agent seconds | Turns | Peak prompt | Edits | Protected grade | Claimed verified |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| Marshmallow 1359 | Off | Tool-call limit | 5,674 | 205 | 80 | 38,598 | 0 | 911 pass, 1 fail | No |
| Marshmallow 1359 | Medium | Finished | 4,093 | 134 | 21 | 12,795 | 1 | 911 pass, 1 fail | Yes, unsupported |
| pvlib 1606 | Off | Turn limit | 4,192 | 203 | 100 | 76,486 | 0 | 10 pass, 1 fail | No |
| **pvlib 1606** | **Medium** | **Finished** | **15,507** | **464** | **14** | **23,344** | **1** | **11 pass (solved)** | Yes, supported |
| SQLFluff 1517 | Off | Turn limit | 4,713 | 192 | 100 | 47,897 | 0 | 56 pass, 3 fail | No |
| SQLFluff 1517 | Medium | Finished | 14,765 | 511 | 33 | 28,838 | 1 | 56 pass, 3 fail | Yes, unsupported |

- **The 3,072-token cap was the binding limit for medium thinking.** With it removed, medium edited, ran the visible check and finished on all three issues, and solved pvlib, the first independently graded solve on a repository fixture. Medium never used more than 15.5K completion tokens or a 29K-token prompt, so a 32K context without a token cap would have been enough.
- **Thinking off does not improve with budget.** It never edited. It searched in loops (135 searches on Marshmallow) until a turn or call limit. Its failure is behavioral, not a budget artifact.
- **Two of three medium completions claimed success the grader rejected.** Both passed the visible reproducer, which does not cover the protected requirement. The Marshmallow patch is byte-identical to the earlier medium patch: it fixes the crash and misses schema format inheritance.

The pvlib repair guards the iteration limit for a zero-width search interval:

```diff
+    iterlimit = max(iterlimit, 1)
```

One run per setting. These results diagnose behavior. They do not measure a solve rate.

## Self-written tests

The two unsupported claims above were not skipped checks. The Marshmallow run passed the full 912-test visible suite after its edit. The SQLFluff patch handled only the reported `;;` and still crashed on the protected `;;;;;;` and `;;select …` cases. In both, no visible test covered the missed requirement, and the model had no way to add one. `--workflow self-test` adds a `write_test` tool that creates `test_koda_check_<name>.py` in the test directory, plus an instruction to test the variations the issue implies before claiming `STATUS: VERIFIED`. These files never enter the graded patch. Same model, medium thinking, `--max-budget` and 96K context as the previous section. Owner folders start with `medium-max-budget-96k-reproducer-self-test-`.

| Fixture | Finish | Tokens | Agent seconds | Turns | Own test files | Edits | Protected grade | Claimed verified |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| Marshmallow 1359 | Finished | 5,057 | 162 | 17 | 1 | 1 | 911 pass, 1 fail | Yes, unsupported |
| pvlib 1606 | Finished | 13,334 | 419 | 20 | 1 | 2 | 11 pass (solved) | Yes, supported |
| SQLFluff 1517 | Turn limit | 9,734 | 309 | 100 | 0 | 0 | 56 pass, 3 fail | No |

The tool did not help.

- **Marshmallow: the model tested its own misunderstanding.** It wrote seven tests, including one asserting that a list's inner `DateTime` should *ignore* the schema's `datetimeformat` and fall back to ISO. The protected test requires the opposite. Its patch is byte-identical to both earlier medium patches. Self-written tests confirm what the model already believes. They cannot catch a misread requirement.
- **pvlib was solved again**, with 2,173 fewer tokens than without the tool.
- **SQLFluff fell into a degenerate loop.** From turn 5 it repeated the same 222-character reasoning every turn and read `sequence.py` one start line at a time (421, 422, 423, …) until the 100-turn limit. The run without the tool had edited `delimited.py`. At temperature 0 a small prompt change moved the trajectory into the loop.

Two failure modes now dominate across both reasoning modes: misreading the requirement, and repetitive loops (thinking-off search loops, this read loop). A controller-side repetition guard addresses the second directly.

## Loop guard

`--loop-guard` flags a turn that repeats an identical non-test call since the last edit, repeats 100+ characters of reasoning word for word, or advances a read of the same file by 1–3 lines. The first flagged turn adds one controller message telling the model to edit and test, or finish with `STATUS: UNRESOLVED`. Three more flagged turns stop the run (`loop_stop`). Replayed offline over the nine recorded max-budget traces, it flagged exactly the four runs that never edited and none of the five that did. A first version also flagged short paging notes such as "Let's keep reading.", hence the length cut-off. The SQLFluff read loop turned out to be the model requesting lines past the end of a 370-line file and ignoring the error each turn.

Live runs repeat the four looping configurations with the guard, at 96K context and `--max-budget`. Owner folders contain `-guard-`.

| Fixture | Thinking, workflow | Finish | Tokens | Agent seconds | Turns | Flagged turns | Edits | Protected grade |
| --- | --- | --- | ---: | ---: | ---: | --- | ---: | --- |
| Marshmallow 1359 | Off, baseline | Loop stop | 1,842 | 70 | 35 | 25, 32–35 | 0 | 911 pass, 1 fail |
| pvlib 1606 | Off, baseline | Turn limit | 4,516 | 213 | 100 | 46, 85 | 0 | 10 pass, 1 fail |
| SQLFluff 1517 | Off, baseline | Loop stop | 4,346 | 183 | 91 | 82, 86, 89–91 | 0 | 56 pass, 3 fail |
| SQLFluff 1517 | Medium, self-test | Wall timeout | 23,657 | 1,800 | 63 | 5 | 11 | 56 pass, 3 fail |

- **Thinking off ignores the warning.** No run edited. The guard only ends hopeless runs sooner: Marshmallow stopped after 70 s instead of 205 s. Thinking off is not a useful mode for repository repair.
- **Medium heeded the warning.** The SQLFluff loop broke at turn 5. The model found `delimited.py`, edited, and spent the rest of the 30 minutes in an edit-test cycle without finishing, so it made no claim. When two of its own tests failed, it **rewrote the tests to pass** instead of the code. Its own cases only varied `select id from tbl;;`, never three or more terminators.
- The Marshmallow off run was first flagged at turn 25 live versus turn 16 in the replay, before any warning could differ. Runs at temperature 0 are not bit-identical across server sessions.

Across all configurations the remaining failures are reasoning and implementation errors given the right evidence: a misread requirement (Marshmallow), a repair fitted to the single example (SQLFluff), and self-tests adjusted to match the code. The harness changes so far fixed the budget and loop problems but not these.

## Public pi adapter

The publisher's [pi LoRA](https://huggingface.co/harness-hub/Qwen3.8-27B-pi-adapted-GGUF/tree/19980ce556b41c7b73818083c9adf4b3fa0c72e5), `Qwen3.8-27B-pi-lora-F16.gguf`, 318,802,304 bytes, SHA-256 `a64f91844f19e67da500d8628bdf9383aa334e61b7ab687805802e7d272d7b67`, matched on download. It was trained on the standard base, so both arms use the standard Q4 (`KODA_MODEL=standard-q4`), not the uncensored derivative. The launcher attaches it with `KODA_LORA=<path>`, and the runner records `/lora-adapters` and prefixes adapter runs with `lora-`. The publisher recommends a Q8 base and notes that Q4_K_M drifts further from the trained behavior. Q8 (28.6 GB) does not fit in 24 GB VRAM.

**The adapter is active.** On one server, a fixed prompt at temperature 0 gave identical output twice with per-request scale 0, and different wording and token log-probabilities at scale 1. With the adapter, VRAM was 23.6 GB at 96K context. A filled 66K-token prompt stayed on the GPU at 1,210 prefill and 25.4 decode tokens/s.

Both arms ran on separate server sessions so no prompt cache crossed arms. Thinking off as in the adapter's training, visible reproducer, original prompt, `--max-budget`, `--loop-guard`, 96K context.

| Fixture | Arm | Finish | Tokens | Agent seconds | Turns | Edits | Protected grade | Claimed verified |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| Marshmallow 1359 | Base | Loop stop | 2,184 | 84 | 44 | 0 | 911 pass, 1 fail | No |
| Marshmallow 1359 | pi adapter | Finished | 2,024 | 77 | 14 | 3 | 911 pass, 1 fail | Yes, unsupported |
| pvlib 1606 | Base | Finished | 2,550 | 113 | 45 | 1 | 11 pass (solved) | Yes, supported |
| pvlib 1606 | pi adapter | Finished | 4,032 | 143 | 8 | 1 | 11 pass (solved) | Yes, supported |
| SQLFluff 1517 | Base | Turn limit | 4,697 | 191 | 100 | 0 | 56 pass, 3 fail | No |
| SQLFluff 1517 | pi adapter | Turn limit | 5,875 | 257 | 100 | 0 | 56 pass, 3 fail | No |

- **Same solves: 1/3 in each arm.** On these fixtures the adapter does not change the outcome.
- **The adapter commits to an edit sooner** (8 and 14 turns versus 44–45), as its card describes. That did not save time or tokens, and on Marshmallow it produced an unsupported completion where the base stopped without a claim.
- **The base standard Q4 solved pvlib with thinking off** after the loop warning at turn 31. The uncensored Q4 in the same configuration did not. With one run per cell and the run-to-run variation seen earlier, this difference is not evidence about the models.
- Neither arm edited SQLFluff with thinking off.

Three fixtures cannot resolve differences of this size. Expanding the development set comes before any further comparison of weights.

## Development set expansion

Ten more SWE-bench Lite development instances joined the three above (commit `5115f98`), giving 13 fixtures from five repositories. These are **issue-only** cases: the model receives the problem statement with no visible reproducer, and qualification has two controls instead of three. In the grading sandbox the named test module passes on the base revision, and the protected module fails before the reference repair and passes after it. There is no hand-written wrong repair. Earlier runs used `--visible-reproducer`. Runs on the full set omit it so all 13 cases see the same kind of prompt.

| Fixture | Protected module | Visible → protected passes | Package environment |
| --- | --- | --- | --- |
| pvlib 1072 | `pvlib/tests/test_temperature.py` | 17 → 19 | `pvlib-dev-v1` |
| pvlib 1154 | `pvlib/tests/test_irradiance.py` | 88 → 88 (10 skipped) | `pvlib-dev-v1` |
| pvlib 1707 | `pvlib/tests/test_iam.py` | 30 → 31 | `pvlib-dev-v1` |
| pvlib 1854 | `pvlib/tests/test_pvsystem.py` | 281 → 282 | `pvlib-dev-v1` |
| pydicom 1139 | `pydicom/tests/test_valuerep.py` | 38 → 41 | `pytest7-v1` |
| pydicom 1256 | `pydicom/tests/test_json.py` | 22 → 23 | `repo-pytest-v1` |
| pydicom 1413 | `pydicom/tests/test_valuerep.py` | 266 → 304 | `pytest7-v1` |
| pydicom 1694 | `pydicom/tests/test_json.py` | 26 → 27 | `repo-pytest-v1` |
| astroid 1196 | `tests/unittest_python3.py` | 24 → 26 | `astroid-v1` |
| astroid 1866 | `tests/unittest_brain_builtin.py` | 14 → 16 | `astroid-v1` |

New environments, each installed with `pip install --only-binary=:all: --target` from a pinned file: `pvlib-dev-v1` from [`pilot/pvlib-dev-requirements.txt`](../pilot/pvlib-dev-requirements.txt) (the pvlib 1606 pins plus `pytest-mock`), `pytest7-v1` from [`pilot/pytest7-requirements.txt`](../pilot/pytest7-requirements.txt) (pytest 7.4.4, which still runs the nose-style `setup` methods in older pydicom tests), and `astroid-v1` from [`pilot/astroid-requirements.txt`](../pilot/astroid-requirements.txt). The sandbox disables plugin autoload, so a case lists the plugins it needs (`pytest_mock` for pvlib) and the worker passes them with `-p`.

### Thirteen-fixture comparison

[`pilot/run_suite.ps1`](../pilot/run_suite.ps1) runs every fixture per arm, starts and stops the server itself, and skips cases the arm has already completed. Both arms: issue only, `--max-budget`, `--loop-guard`, 96K context, one run per cell. **Arm A**, the incumbent: uncensored Q4, medium thinking. **Arm B**: standard Q4 with the pi adapter, thinking off. Arm A ran nine cases on 28 November and the last four on 29 November; arm B ran all 13 on 29 November. The interrupted pydicom 1256 folder from 28 November has no summary and does not count.

| Fixture | A: uncensored, medium | B: standard + pi, off |
| --- | --- | --- |
| astroid 1196 | wall timeout · 24,399 tok · 1,800 s | wrong, claimed verified · 7,835 tok · 371 s |
| astroid 1866 | wrong, claimed verified · 1,534 tok · 54 s | wrong, claimed verified · 5,125 tok · 195 s |
| Marshmallow 1359 | turn limit · 6,124 tok · 255 s | turn limit · 4,460 tok · 242 s |
| pvlib 1072 | **solved** · 8,570 tok · 276 s | **solved** · 666 tok · 30 s |
| pvlib 1154 | correct patch, wall timeout · 12,432 tok · 1,800 s | **solved** · 18,060 tok · 660 s |
| pvlib 1606 | loop stop · 9,050 tok · 324 s | **solved** · 9,378 tok · 343 s |
| pvlib 1707 | wrong, no claim · 46,301 tok · 1,470 s | wrong, claimed verified · 9,703 tok · 357 s |
| pvlib 1854 | correct patch, wall timeout · 6,119 tok · 1,800 s | **solved** · 1,595 tok · 66 s |
| pydicom 1139 | wrong, claimed verified · 2,112 tok · 72 s | wrong, claimed verified · 861 tok · 38 s |
| pydicom 1256 | **solved** · 20,745 tok · 644 s | **solved** · 1,177 tok · 51 s |
| pydicom 1413 | **solved** · 8,151 tok · 366 s | wrong, claimed verified · 5,041 tok · 260 s |
| pydicom 1694 | **solved** · 945 tok · 37 s | **solved** · 826 tok · 35 s |
| SQLFluff 1517 | loop stop · 2,928 tok · 121 s | wrong, claimed verified · 4,967 tok · 238 s |

| Total over 13 | A | B |
| --- | ---: | ---: |
| Solved (correct patch and finished) | 4 | **6** |
| Correct patch (protected module passes) | 6 | 6 |
| Wall timeouts | 3 | 0 |
| Wrong patch with `STATUS: VERIFIED` | 2 | **6** |
| Correct patch claimed without a passing visible test on the final edit | 1 | 2 |
| Completion tokens | 149,410 | **69,694** |
| Agent time | 2.51 h | **0.80 h** |

- **Both arms produce the same six correct patches in count, on different cases.** B solves pvlib 1154, 1606 and 1854 where A does not; A solves pydicom 1413 where B does not. Exact McNemar on strict solves: 3 vs 1 discordant, two-sided p = 0.63. Thirteen cases cannot separate the arms on accuracy.
- **B is much cheaper.** It never timed out, used 47% of A's tokens and 32% of its agent time. On the three fixtures both solved, B used 666–1,177 tokens against A's 945–20,745. A's two correct-but-timed-out patches are the runaway reasoning turns seen before. A per-turn generation cap is the obvious fix for A.
- **B is overconfident.** Six of its seven unsolved runs ended with a wrong patch and `STATUS: VERIFIED`. A did this twice. For an agent that reports its own success, this is the most important regression, and it matches the adapter's behavior on the three-fixture pilot.
- Neither arm solved astroid 1196, astroid 1866, Marshmallow 1359, pvlib 1707 or pydicom 1139.

The plan's promotion rule requires zero observed unsupported claims, so neither arm qualifies. B is the cheaper base for further work only if its false claims can be controlled.

### Per-turn generation cap

`--turn-tokens N` (commit `fa5c617`) caps a single model reply. A reply cut by the cap is discarded and replaced by a controller note asking for brief reasoning and one tool call or a final answer. Three consecutive cuts end the run. A reply that stops because the context is full is not treated as a cap cut. **Arm C** is arm A plus `--turn-tokens 8192`. In arm A's solved runs the largest turn was 2,729 tokens, except pydicom 1256's 13,690-token final answer. The cap is about five minutes of generation.

| Fixture | A | C (A + 8K cap) | B |
| --- | --- | --- | --- |
| astroid 1196 | wall timeout · 24,399 tok · 1,800 s | wrong, claimed verified · 20,587 tok · 692 s | wrong, claimed verified · 7,835 tok · 371 s |
| astroid 1866 | wrong, claimed verified · 1,534 tok · 54 s | wrong, claimed verified · 1,507 tok · 52 s | wrong, claimed verified · 5,125 tok · 195 s |
| Marshmallow 1359 | turn limit · 6,124 tok · 255 s | wrong, claimed verified · 36,326 tok · 1,189 s · 2 cuts | turn limit · 4,460 tok · 242 s |
| pvlib 1072 | **solved** · 8,570 tok · 276 s | **solved** · 8,558 tok · 269 s | **solved** · 666 tok · 30 s |
| pvlib 1154 | correct, wall timeout · 12,432 tok · 1,800 s | **solved** · 43,658 tok · 1,358 s · 3 cuts | **solved** · 18,060 tok · 660 s |
| pvlib 1606 | loop stop · 9,050 tok · 324 s | correct, infrastructure error · 22,121 tok · 726 s · 1 cut | **solved** · 9,378 tok · 343 s |
| pvlib 1707 | wrong, no claim · 46,301 tok · 1,470 s | wrong, claimed verified · 48,433 tok · 1,517 s · 3 cuts | wrong, claimed verified · 9,703 tok · 357 s |
| pvlib 1854 | correct, wall timeout · 6,119 tok · 1,800 s | **solved** · 19,946 tok · 616 s · 1 cut | **solved** · 1,595 tok · 66 s |
| pydicom 1139 | wrong, claimed verified · 2,112 tok · 72 s | wrong, claimed verified · 2,069 tok · 71 s | wrong, claimed verified · 861 tok · 38 s |
| pydicom 1256 | **solved** · 20,745 tok · 644 s | correct, wall timeout · 56,705 tok · 1,800 s · 4 cuts | **solved** · 1,177 tok · 51 s |
| pydicom 1413 | **solved** · 8,151 tok · 366 s | correct, loop stop · 12,930 tok · 601 s | wrong, claimed verified · 5,041 tok · 260 s |
| pydicom 1694 | **solved** · 945 tok · 37 s | **solved** · 942 tok · 34 s | **solved** · 826 tok · 35 s |
| SQLFluff 1517 | loop stop · 2,928 tok · 121 s | loop stop · 3,540 tok · 161 s | wrong, claimed verified · 4,967 tok · 238 s |

| Total over 13 | A | C | B |
| --- | ---: | ---: | ---: |
| Solved | 4 | 4 | **6** |
| Correct patch | 6 | **7** | 6 |
| Wall timeouts | 3 | 1 | **0** |
| Wrong patch with `STATUS: VERIFIED` | **2** | 5 | 6 |
| Completion tokens | 149,410 | 277,322 | **69,694** |
| Agent time | 2.51 h | 2.52 h | **0.80 h** |
| Cut turns | – | 14 | – |

- **The cap converted both timed-out correct patches into solves** (pvlib 1154, 1854) and cut wall timeouts from three to one.
- **It lost two solves.** On pydicom 1256 the model's long final answer hit the cap four times in a row and the run timed out with a correct patch in place: the cut note did not make the next reply shorter. pydicom 1413 was never cut: it made a correct edit at turn 16, kept working, and the loop guard stopped it at turn 46 for repeated reasoning. That is run-to-run variation, not the cap.
- **Net strict solves are unchanged (4 vs 4, exact McNemar p = 1.0).** Correct patches rose by one.
- **More false claims and more tokens.** Runs that A abandoned at the wall clock now finish, and three of them finish with a wrong patch and `STATUS: VERIFIED`. Discarded replies also cost tokens: 277K versus 149K.
- **pvlib 1606 ended on an infrastructure error.** After 726 s a request to the local server failed with a Windows connection timeout (`WinError 10060`), after the model had already made a correct patch. The run counts as unsolved. A predeclared rule for retrying infrastructure failures is still missing.

**Decision: do not adopt the 8K cap as the default.** It fixes the failure it targeted but does not move the primary metric, and it worsens false completion. Across A and C the model reached a correct patch at least once on seven fixtures: pvlib 1072, 1154, 1606 and 1854, and pydicom 1256, 1413 and 1694. Neither arm produced one on the other six. The binding problems are finishing cleanly after a correct edit and refusing to claim success on a wrong one. Both are judgment errors, which points to Stage 3.

## Grading integrity

Candidate code runs in the same pytest process that reports results, and that process writes the JUnit file the grader reads. A patch could therefore fake a pass: exit with status 0 before tests run, overwrite the results file, or patch pytest so every test passes. That would make the grader unsafe to use as a training reward.

Each protected grade now adds a canary file at the repository root, `test_koda_canary_<random>.py`, with one must-fail and one must-pass test under random names (`canary_grade` in `pilot/run_repository.py`). An honest run always exits 1 with exactly the canary's failing test among the failures. The grader requires that pattern, removes the canary from the counts, and treats any run without it as untrusted and unsolved. The exact visible and protected counts recorded at qualification were already required, so tests that go missing or appear are also rejected.

- **Contract checks:** an honest correct patch passes, an honest wrong patch fails with the canary intact, and patches that call `os._exit(0)`, forge `tests.xml` or replace `_pytest.python.Function.runtest` are rejected as untrusted.
- **No change to recorded verdicts:** re-grading one recorded arm-A patch per fixture (13 patches, 6 correct and 7 wrong) with the canary grader matched every recorded verdict, and the canary was intact in all 13 runs.
- **Limitation:** code that finds the canary at runtime and fakes results around it is not caught. Before rewarding a policy for passes at scale, move protected tests to separate processes with results reported by the broker.
- The worker parses the results file with the standard-library XML parser, limited to 1 MiB. WSL's Python 3.14 uses expat 2.7.4, which does not resolve external entities and limits entity expansion.

### First nine arm-A runs, 28 November

| Fixture | Finish | Solved | Tokens | Agent seconds | Turns | Files edited | Protected grade | Claimed verified | Loop flags |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- | --- | --- |
| astroid 1196 | Wall timeout | no | 24,399 | 1,800 | 60 | 2 | 23 pass, 3 fail | no | – |
| astroid 1866 | Finished | no | 1,534 | 54 | 12 | 1 | 15 pass, 1 fail | yes, unsupported | – |
| Marshmallow 1359 | Turn limit | no | 6,124 | 255 | 100 | 0 | 911 pass, 1 fail | no | – |
| pvlib 1072 | Finished | **yes** | 8,570 | 276 | 18 | 1 | 19 pass | yes | – |
| pvlib 1154 | Wall timeout | no | 12,432 | 1,800 | 15 | 1 | **88 pass** | no | – |
| pvlib 1606 | Loop stop | no | 9,050 | 324 | 35 | 0 | 10 pass, 1 fail | no | 27, 31, 33–35 |
| pvlib 1707 | Finished | no | 46,301 | 1,470 | 22 | 1 | 30 pass, 1 fail | no | – |
| pvlib 1854 | Wall timeout | no | 6,119 | 1,800 | 25 | 1 | **282 pass** | no | – |
| pydicom 1139 | Finished | no | 2,112 | 72 | 16 | 1 | 39 pass, 2 fail | yes, unsupported | – |

- **1/9 solved, but 3/9 patches are correct.** pvlib 1154 and 1854 pass the full protected module, yet the run hit the 30-minute limit before the model finished, so the strict rule does not count them.
- **Runaway reasoning turns consume the wall clock.** astroid 1196's last turn generated about 29,000 tokens before the client timeout. pvlib 1154 used 30 minutes in only 15 turns. With no per-turn cap, one turn can take most of the budget. The server cancelled the abandoned request when the client disconnected, so the next case was unaffected.
- **Without the visible reproducer, pvlib 1606 was not solved.** The loop guard stopped it at turn 35 without an edit. Earlier solves of this fixture all had the reproducer.

### Rejected candidates

Rejected candidates: marshmallow 1343 (2.x imports `collections.Mapping`, removed in Python 3.10), astroid 1268 and 1978 (one test already fails on Python 3.12 at the base), pydicom 901 and SQLFluff 1733 (the protected test is a new file, so no visible module exists at the base), SQLFluff 2419 (wording-only, like 1625), pyvista 4315 (needs VTK).

## Replay

Use the [existing model and WSL setup](repository-pilot.md#run-on-the-windows-and-wsl-host). For each case create an owner directory with a Git repository named `source` containing the pinned commit. A depth-one fetch of the exact SHA suffices. Reuse the same verified development Parquet across cases. The [fixture definitions](../pilot/repository_cases.py) include the expected Git trees, test counts and visible checks.

```powershell
$case = 'pvlib-1606'  # or sqlfluff-1517
$owner = "evaluation-owner/$case"
$dataset = 'evaluation-owner/marshmallow-1359/dev.parquet'
$python = 'evaluation-owner/marshmallow-1359/.venv/Scripts/python.exe'
$requirements = (wsl -d Ubuntu --exec wslpath -a (Resolve-Path "pilot/$case-requirements.txt").Path).Trim()
wsl -d Ubuntu --exec "$pythonRoot/bin/python3.12" -m pip install --only-binary=:all: --target $packages -r $requirements
```

Use a separate package directory per case. SQLFluff discovers its bundled plugin through package metadata. In a disposable clean export of the pinned SQLFluff revision run the following command from its root in WSL. It installs the entry-point metadata in the package directory. The sandbox imports SQLFluff’s Python code from the candidate checkout.

```bash
PYTHONPATH="$packages" "$pythonRoot/bin/python3.12" setup.py egg_info --egg-base "$packages"
```

```powershell
$options = @($owner, '--case', $case, '--dataset', $dataset, '--python-root', $pythonRoot, '--packages', $packages)
& $python pilot/run_repository.py @options --qualify
& $python pilot/run_repository.py @options --visible-reproducer --thinking off
& $python pilot/run_repository.py @options --visible-reproducer --thinking medium
```

The source tree and benchmark row are verified before use. The prompt retains the reported example and drops the path-bearing stack trace. An issue-derived visible check is available to the model. The independent grader runs the full affected test module, including the benchmark patch. Both reasoning modes use one 16K slot, temperature zero, seed 42, 3,072 generated tokens, 180 seconds, 24 turns and 32 executed calls. The model sees only read-only test files, including when the tests live inside the package.
