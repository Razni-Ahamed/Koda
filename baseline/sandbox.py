"""WSL-side broker. Executes only candidate workspace files in a fresh, networkless namespace."""
import importlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

DRIVER = """
import importlib, json, sys
sys.path.insert(0, '/work')
answers = []
for target, args in json.load(sys.stdin):
    try:
        module, function = target.split('.')
        value = getattr(importlib.import_module(module), function)(*args)
        answers.append({'ok': True, 'value': value})
    except Exception as exc:
        answers.append({'ok': False, 'error': type(exc).__name__ + ': ' + str(exc)[:300]})
print(json.dumps(answers, allow_nan=False))
"""


def main():
    job = json.load(sys.stdin)
    with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        for name, content in job["files"].items():
            if not name.endswith(".py") or not name[:-3].isidentifier() or len(content) > 16000:
                raise ValueError("Invalid workspace entry")
            (Path(folder) / name).write_text(content, encoding="utf-8")
        cmd = ["bwrap", "--die-with-parent", "--new-session", "--unshare-all", "--clearenv",
               "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
               "--symlink", "usr/bin", "/bin", "--dev", "/dev", "--ro-bind", folder, "/work", "--chdir", "/work",
               "--", "/usr/bin/prlimit", "--as=268435456", "--cpu=3", "--fsize=65536", "--nofile=32",
               "--nproc=8", "--", "/usr/bin/python3", "-I", "-B", "-c", DRIVER]
        try:
            result = subprocess.run(cmd, input=json.dumps(job["calls"]).encode(), stdout=out, stderr=err, timeout=7)
        except subprocess.TimeoutExpired:
            print(json.dumps({"status": 124, "error": "sandbox timeout"}))
            return
        out.seek(0)
        err.seek(0)
        try:
            if result.returncode:
                raise ValueError("candidate exited with status " + str(result.returncode))
            answers = json.loads(out.read(65537))
            if not isinstance(answers, list) or len(answers) != len(job["calls"]):
                raise ValueError("invalid answer count")
            print(json.dumps({"status": 0, "answers": answers}))
        except (ValueError, UnicodeError) as exc:
            print(json.dumps({"status": 1, "error": str(exc)[:250], "stderr": err.read(700).decode(errors="replace")}))


if __name__ == "__main__":
    main()
