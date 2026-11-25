# Koda

Koda is a local coding-agent project built around Qwen3.8-27B. It measures whether a model can find the relevant code, repair it, and verify the result on a single laptop GPU.

## Baseline

The first experiment ran the standard Q4_K_M model on an RTX 5090 Laptop GPU with 24 GB VRAM, 32 GB host RAM, and Windows 11 with WSL2 Ubuntu. The agent could read files, edit them, and run visible tests. A separate evaluator graded the resulting code.

| Across 12 development tasks | Thinking off | Medium thinking |
|---|---:|---:|
| Tasks passing protected tests | 12 | 12 |
| Generated tokens | 2,372 | 5,650 |
| Elapsed time including grading | 84.7 s | 180.8 s |
| Unsupported completion claims | 0 | 0 |

These were small Python fixtures with filenames supplied. They tested debugging, multi-file edits, ML correctness and recovery from tool errors. The next experiment gives Koda a real repository and requires it to locate the relevant code. [Repository validation plan](docs/roadmap.md)

## Run the baseline

The reference setup uses Windows Python 3.12, WSL2 with an Ubuntu distribution, Python 3 and bubblewrap in Ubuntu, and the local CUDA12 2.83.0 llama.cpp backend shipped with LM Studio. The launcher expects a cached standard Qwen3.8-27B Q4_K_M and resolves both paths under the current user's home. Check these paths against your installation. [Launcher](baseline/serve.py)

Start the model in one terminal:

```powershell
python baseline/serve.py
```

Once the local server is listening on port 18384, use a second terminal at the repository root:

```powershell
python baseline/evaluate.py
python baseline/run.py --contracts
python baseline/run.py
```

The evaluator first exercises each fixture with its original code, reference repair, and a plausible incorrect repair. The runner then executes the paired comparison and saves results under `runs/standard-q4-v1/`. Finished arms with matching fingerprints are resumable. The baseline requires an existing model cache. [Evaluator](baseline/evaluate.py) · [Runner](baseline/run.py)
