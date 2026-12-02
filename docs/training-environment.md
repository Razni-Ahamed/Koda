# Training environment and fit test

## Environment

WSL2 Ubuntu, Python 3.12.16, isolated in `~/koda-envs/train-v1`. Versions are pinned in [`pilot/training-requirements.txt`](../pilot/training-requirements.txt), the installed package list from an earlier run that trained this checkpoint revision on this laptop. The list pins versions but not file hashes.

| Package | Version |
| --- | --- |
| torch | 2.14.1+cu130 |
| unsloth | 2026.11.4 |
| transformers | 5.17.0 |
| peft | 0.21.3 |
| trl | 1.15.0 |
| bitsandbytes | 0.50.2 |

[`pilot/setup_training_env.sh`](../pilot/setup_training_env.sh) builds the environment, then checks CUDA, the GPU architecture (`sm_120`), a BF16 matrix product and an NF4 layer. All passed. xformers does not load with this torch build, so Unsloth uses PyTorch attention.

## Fit test

[`pilot/fit_test.py`](../pilot/fit_test.py) loads the pinned BF16 base in 4-bit with embeddings kept in host memory. It attaches rank-16 LoRA to language layers only, then runs one full training step per length. WSL is limited to 16 GB of memory and 4 GB of swap. Microbatch 1, gradient checkpointing, torch AdamW, seed 3407.

| Run | Tokens | GPU peak allocated | GPU peak reserved | GPU free | Lowest host memory | Step |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 512 | 17.28 GiB | 18.69 GiB | 3.00 GiB | 8.15 GiB | 35.0 s (first step) |
| 1 | 1,024 | 17.30 GiB | 18.70 GiB | 2.74 GiB | 7.17 GiB | 2.6 s |
| 1 | 2,048 | 17.60 GiB | 18.71 GiB | 2.81 GiB | 5.18 GiB | 4.8 s |
| 2 | 2,048 | 17.31 GiB | 18.70 GiB | 2.94 GiB | 7.43 GiB | 23.0 s (first step) |
| 2 | 4,096 | 18.32 GiB | 18.85 GiB | 3.14 GiB | 3.37 GiB | 9.0 s |
| 2 | 8,192 | 19.78 GiB | 21.36 GiB | 1.00 GiB | 1.05 GiB | 19.2 s |

Loading took 39–42 s and 17.36 GiB of GPU memory. Every step had finite loss and gradients and changed the sampled LoRA B matrix. Only LoRA tensors outside the vision tower were trainable. No swap was used. GPU free is read at the end of each step. In run 1, lowest host memory is the minimum since the process started. In run 2 it is the minimum during that step.

- **4,096 tokens is the working limit.** 8,192 ran once but left about 1 GiB of both memories.
- **Host memory is as tight as GPU memory.** Unsloth moves checkpointed activations to host memory, so longer text uses more of it.
- **Loss values are not evidence of learning.** The text is this repository's own code repeated.

### With WSL at 24 GB

The same test after raising the WSL limit from 16 GB to 24 GB, with Windows free memory sampled from the host. Windows had 15.8 GB free before the run.

| Tokens | GPU free | Lowest WSL available | Lowest Windows free | Step |
| ---: | ---: | ---: | ---: | ---: |
| 2,048 | 3.21 GiB | 15.11 GiB | 0.3 GB | 25.9 s (first step) |
| 4,096 | 3.05 GiB | 11.18 GiB | 0.4 GB | 16.7 s |
| 6,144 | 2.22 GiB | 10.30 GiB | 1.6 GB | 14.5 s |
| 8,192 | 1.11 GiB | 2.39 GiB | 0.2 GB | 42.5 s |

WSL had more room, but Windows fell to nearly zero free memory and its page file grew to 12.5 GB. Loading took 108 s instead of 39-42 s. The 4,096 step took 16.7 s instead of 9.0 s, and 8,192 took 42.5 s instead of 19.2 s. The WSL figures count file cache as available, while Windows counts it as used, so the likely cause is WSL caching the 52 GB model files. That cause was not isolated. The 24 GB limit is not usable with about 16 GB free on Windows. 8,192 tokens is still limited by the GPU.

## Consequence for the data

Of 23 recorded runs that reached a correct patch, the final conversation was 3,733 to 35,751 tokens, with a median of 20,279. Four fit in 4,096 tokens, five in 8,192 and eight in 16,384. Full conversations cannot be the training unit at the working limit. Use short decision points instead: the evidence needed, then one supervised action, such as the edit, the stop, or the honest final status.

## Not yet checked

Save and resume, unchanged frozen weights, loss over several steps, and label masking on real chat data.
