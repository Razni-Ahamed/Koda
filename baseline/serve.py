"""Launch the cached text-only GGUF using the CUDA backend shipped with LM Studio."""
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "runs" / "standard-q4-v1"
GGUF = Path.home() / ".lmstudio/models/lmstudio-community/Qwen3.8-27B-GGUF/Qwen3.8-27B-Q4_K_M.gguf"
BACKENDS = Path.home() / ".lmstudio/extensions/backends"
EXE = BACKENDS / "llama.cpp-win-x86_64-nvidia-cuda12-avx2-2.83.0/llama-server.exe"

if __name__ == "__main__":
    RUN.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["PATH"] = str(BACKENDS / "vendor/win-llama-cuda12-vendor-v2") + os.pathsep + env["PATH"]
    cmd = [str(EXE), "-m", str(GGUF), "--alias", "standard-q4", "--host", "127.0.0.1",
           "--port", "18384", "-c", "16384", "--parallel", "1", "--gpu-layers", "all",
           "--no-mmproj", "--jinja", "--metrics", "--no-webui", "--spec-type", "none",
           "--reasoning-format", "deepseek", "--cache-ram", "0"]
    with (RUN / "server.log").open("a", encoding="utf-8") as log:
        log.write("\nStarting local Q4 server\n")
        log.flush()
        proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, env=env)
        (RUN / "server-process.json").write_text(json.dumps({"pid": proc.pid, "cmd": cmd},
                                                            indent=2), encoding="utf-8")
        try:
            raise SystemExit(proc.wait())
        finally:
            if proc.poll() is None:
                proc.terminate()
