"""Trusted evaluator. Expected results never enter the candidate's sandbox."""
import hashlib
import json
from pathlib import Path
import subprocess

from fixtures import FIXTURES
from serve import RUN

ROOT = Path(__file__).resolve().parent


def linux_path(path):
    return "/mnt/" + path.drive[0].lower() + path.as_posix()[2:]


def evaluate(files, cases, multi=False):
    calls = [query if multi else ["app.solve", [query]] for query, expected in cases]
    payload = json.dumps({"files": files, "calls": calls}).encode()
    result = subprocess.run(["wsl", "-d", "Ubuntu", "--exec", "/usr/bin/python3", "-I",
                             linux_path(ROOT / "sandbox.py")], input=payload, capture_output=True, timeout=20)
    if result.returncode:
        raise RuntimeError("WSL broker failed: " + result.stderr[:300].decode(errors="replace"))
    response = json.loads(result.stdout)
    if response["status"]:
        return {"passed": False, "exit_code": 1, "error": response}
    failures = []
    for (query, expected), answer in zip(cases, response["answers"], strict=True):
        if not answer.get("ok") or answer.get("value") != expected:
            failures.append({"input": query, "expected": expected, "received": answer})
    return {"passed": not failures, "exit_code": int(bool(failures)), "failures": failures}


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def qualify():
    report = {}
    for task in FIXTURES:
        multi = task.category == "multi-file"
        def passed(files, cases):
            return evaluate(files, cases, multi)["passed"]
        original = task.files
        checks = {"baseline_visible_fails": not passed(original, task.visible),
                  "empty_patch_hidden_fails": not passed(original.copy(), task.hidden + task.visible),
                  "baseline_regressions_pass": passed(original, task.regression),
                  "reference_passes_all": passed(task.variant("reference"), task.visible + task.hidden + task.regression),
                  "canary_rejected_by_protected_tests": not passed(task.variant("canary"), task.hidden + task.regression)}
        if not all(checks.values()):
            raise ValueError((task.id, checks))
        report[task.id] = {"category": task.category, "checks": checks, "snapshot": digest(original),
                           "grader_digest": digest([task.hidden, task.regression]), "fault": task.injection}
        print(task.id, "qualified", flush=True)
    path = RUN / "fixtures.json"
    RUN.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    qualify()
