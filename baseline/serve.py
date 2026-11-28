"""Launch the cached text-only GGUF using the CUDA backend shipped with LM Studio."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
MODELS = {
    "uncensored-q4": (
        "JonathanColetti/Qwen3.8-27B-Uncensored-GGUF/Qwen3.8-27B-Uncensored-noMTP-Q4_K_M.gguf",
        "dfd8fee6cd48899bb8dae0c2f59c36cac5e5ee718287d6fa1b5bcfc169c419eb",
        "uncensored-q4-v1",
    ),
    "standard-q4": (
        "lmstudio-community/Qwen3.8-27B-GGUF/Qwen3.8-27B-Q4_K_M.gguf",
        "e00082f779fa385cee8c68a3ec8833a75778cc87272240b942f74e0b8243e520",
        "standard-q4-v2",
    ),
}
MODEL = os.environ.get("KODA_MODEL", "uncensored-q4")
if MODEL not in MODELS:
    raise ValueError(f"Unknown KODA_MODEL {MODEL!r}. Choose one of {', '.join(MODELS)}.")
model_file, GGUF_SHA, run_name = MODELS[MODEL]
GGUF = Path.home() / ".lmstudio/models" / model_file
RUN = ROOT / "runs" / run_name
TEMPLATE_SHA = "c3cf9e34abf4f9e36c2d72165aa9c132d3e2a725b6c2586aaa3a8af9d7a81041"
BACKENDS = Path.home() / ".lmstudio/extensions/backends"
EXE = BACKENDS / "llama.cpp-win-x86_64-nvidia-cuda12-avx2-2.83.0/llama-server.exe"


def verify_model(props):
    if props["model_alias"] != MODEL or Path(props["model_path"]).resolve() != GGUF.resolve():
        raise RuntimeError(f"Expected {MODEL} from {GGUF}. Check KODA_MODEL in both terminals.")
    if hashlib.sha256(props["chat_template"].encode()).hexdigest() != TEMPLATE_SHA:
        raise RuntimeError(f"Unexpected chat template for {MODEL}")
    with GGUF.open("rb") as model:
        if hashlib.file_digest(model, "sha256").hexdigest() != GGUF_SHA:
            raise RuntimeError(f"Unexpected GGUF checksum for {GGUF}")


if __name__ == "__main__":
    RUN.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["PATH"] = str(BACKENDS / "vendor/win-llama-cuda12-vendor-v2") + os.pathsep + env["PATH"]
    cmd = [str(EXE), "-m", str(GGUF), "--alias", MODEL, "--host", "127.0.0.1",
           "--port", "18384", "-c", os.environ.get("KODA_CTX", "16384"), "--parallel", "1", "--gpu-layers", "all",
           "--no-mmproj", "--jinja", "--metrics", "--no-webui", "--spec-type", "none",
           "--reasoning-format", "deepseek", "--cache-ram", "0",
           # The default mmap keeps a full RAM copy of the weights after GPU offload.
           "--load-mode", "none"]
    if os.environ.get("KODA_LORA"):
        cmd += ["--lora", os.environ["KODA_LORA"]]
    with (RUN / "server.log").open("a", encoding="utf-8") as log:
        log.write(f"\nStarting local {MODEL} server\n")
        log.flush()
        proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, env=env)
        (RUN / "server-process.json").write_text(json.dumps({"pid": proc.pid, "cmd": cmd},
                                                            indent=2), encoding="utf-8")
        try:
            raise SystemExit(proc.wait())
        finally:
            if proc.poll() is None:
                proc.terminate()
