#!/usr/bin/env bash
# Build the isolated training environment in WSL from the pinned package list, then check the GPU.
# Usage: setup_training_env.sh <requirements file> <environment directory>
set -euo pipefail
requirements=$1 env=$2
uv=$HOME/.local/share/koda/tools/bin/uv
python=$HOME/.local/share/uv/python/cpython-3.12.16-linux-x86_64-gnu/bin/python3.12
[ -d "$env" ] || "$uv" venv -q --python "$python" "$env"
"$uv" pip install -q --python "$env/bin/python" --only-binary=:all: -r "$requirements"
"$uv" pip check --python "$env/bin/python"
"$env/bin/python" - <<'PY'
import importlib.metadata as m
import torch
import bitsandbytes as bnb

print("torch", torch.__version__, "cuda", torch.version.cuda)
assert torch.cuda.is_available(), "CUDA is not available"
print("gpu", torch.cuda.get_device_name(0), "capability", torch.cuda.get_device_capability(0))
print("architectures", torch.cuda.get_arch_list())
assert torch.cuda.is_bf16_supported(), "BF16 is not supported"
x = torch.randn(512, 512, device="cuda", dtype=torch.bfloat16)
assert torch.isfinite(x @ x).all()
layer = bnb.nn.Linear4bit(64, 64, bias=False, compute_dtype=torch.bfloat16, quant_type="nf4").cuda()
assert torch.isfinite(layer(torch.randn(2, 64, device="cuda", dtype=torch.bfloat16))).all()
print("bf16 matmul and nf4 layer ok")
for name in ("unsloth", "transformers", "peft", "trl", "bitsandbytes", "datasets", "accelerate", "triton"):
    print(name, m.version(name))
print("ENV READY")
PY
