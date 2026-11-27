# Koda

Koda uses JonathanColetti’s Qwen3.8-27B-Uncensored noMTP Q4_K_M by default. It measures whether the model can find the relevant code, repair it, and verify the result on a single laptop GPU. The standard Q4_K_M is available as a comparison. [Pinned model file](https://huggingface.co/JonathanColetti/Qwen3.8-27B-Uncensored-GGUF/blob/45d0fc0ad6cfcf9eeee6008ddaea925536409b18/Qwen3.8-27B-Uncensored-noMTP-Q4_K_M.gguf)

## Baseline

The first experiment ran the standard Q4_K_M model on an RTX 5090 Laptop GPU with 24 GB VRAM, 32 GB host RAM, and Windows 11 with WSL2 Ubuntu. The agent could read files, edit them, and run visible tests. A separate evaluator graded the resulting code.

| Across 12 development tasks | Thinking off | Medium thinking |
|---|---:|---:|
| Tasks passing protected tests | 12 | 12 |
| Generated tokens | 2,372 | 5,650 |
| Elapsed time including grading | 84.7 s | 180.8 s |
| Unsupported completion claims | 0 | 0 |

These were small Python fixtures with filenames supplied. They tested debugging, multi-file edits, ML correctness and recovery from tool errors. The repository pilot tests the two models on an upstream issue with an independent grader. [Repository pilot](docs/repository-pilot.md)

## Run the baseline

The reference setup uses Windows Python 3.12, WSL2 Ubuntu with Python 3 and bubblewrap, and LM Studio’s CUDA12 2.83.0 llama.cpp backend. The launcher reads the selected model directly from the LM Studio cache. For the standard control, set `$env:KODA_MODEL = 'standard-q4'` in both terminals before running the commands below. The default selection is `uncensored-q4`. [Launcher and model paths](baseline/serve.py)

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

The evaluator exercises each fixture with its original code, reference repair, and a plausible incorrect repair. The runner checks the active model and template, then saves results under `runs/uncensored-q4-v1/` by default. New control runs use `runs/standard-q4-v2/`. The original standard results are in `runs/standard-q4-v1/`. Completed trials with matching fingerprints are resumable. [Evaluator](baseline/evaluate.py) · [Runner](baseline/run.py)
