"""WSL-side broker for bounded pytest runs in a disposable Bubblewrap namespace."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET


OUTPUT_LIMIT = 2800
FILE_LIMIT = 1024 * 1024
# Drops the implicit '' (current directory) entry like python -P, which Python 3.9 lacks.
PYTEST_DRIVER = """import sys
if sys.path and sys.path[0] == '':
    del sys.path[0]
import site
site.addsitedir('/opt/koda-packages')
import pytest
sys.exit(pytest.main(sys.argv[1:]))
"""


def suite_counts(xml):
    if xml.is_symlink() or not xml.is_file() or xml.stat().st_size > FILE_LIMIT:
        return None, []
    tree = ET.parse(xml)
    cases = tree.findall(".//testcase")
    counts = {key: sum(case.find(tag) is not None for case in cases)
              for key, tag in (("failed", "failure"), ("errors", "error"), ("skipped", "skipped"))}
    counts["passed"] = len(cases) - sum(counts.values())
    failed = [case.get("name", "") for case in cases if case.find("failure") is not None][:64]
    return counts, failed


def run(job):
    with tempfile.TemporaryDirectory(prefix="koda-pytest-") as folder, tempfile.TemporaryFile() as output:
        cmd = [
            "/usr/bin/bwrap", "--die-with-parent", "--new-session", "--unshare-all", "--clearenv",
            "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib",
            "--symlink", "usr/lib64", "/lib64", "--dev", "/dev", "--size", "67108864", "--tmpfs", "/tmp",
            # A private /proc (own PID namespace) lets runtimes that load libpython via $ORIGIN start.
            "--proc", "/proc",
            "--ro-bind", job["python_root"], "/opt/koda-python",
            "--ro-bind", job["packages"], "/opt/koda-packages",
            "--ro-bind", job["snapshot"], "/work", "--chdir", "/work",
            "--setenv", "PATH", "/usr/bin", "--setenv", "HOME", "/tmp",
            "--setenv", "PYTHONPATH", job.get("pythonpath", "/work/src"), "--setenv", "PYTHONUTF8", "1",
            "--setenv", "OPENBLAS_NUM_THREADS", "1", "--setenv", "OMP_NUM_THREADS", "1",
            "--setenv", "PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1",
        ]
        if job["grade"]:
            cmd.extend(["--bind", folder, "/results"])
        cmd.extend([
            "--", "/usr/bin/prlimit", "--as=805306368", "--cpu=20", f"--fsize={FILE_LIMIT}",
            # python3 resolves to the mounted runtime's own version, so older repositories can use an older Python.
            "--nofile=64", "--", "/opt/koda-python/bin/python3", "-B",
            "-c", PYTEST_DRIVER, "-q", "-o", "addopts=", "-p", "no:cacheprovider", "--tb=short",
            # Autoload is off, so plugins a fixture needs (e.g. pytest_mock) are named per case.
            *[arg for plugin in job.get("plugins", ()) for arg in ("-p", plugin)],
        ])
        if job["grade"]:
            cmd.append("--junitxml=/results/tests.xml")
        cmd.extend(["--", *job["selectors"]])
        started = time.monotonic()
        try:
            proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
                                  timeout=job["seconds"])
            code = proc.returncode
        except subprocess.TimeoutExpired:
            code = 124
        size = output.seek(0, os.SEEK_END)
        output.seek(max(0, size - OUTPUT_LIMIT))
        result = {
            "exit_code": code, "timed_out": code == 124,
            "output": output.read().decode("utf-8", errors="replace"),
            "output_truncated": size > OUTPUT_LIMIT, "seconds": round(time.monotonic() - started, 3),
        }
        if job["grade"]:
            try:
                result["counts"], result["failed_tests"] = suite_counts(Path(folder) / "tests.xml")
            except ET.ParseError:
                result["counts"], result["failed_tests"] = None, []
        return result


if __name__ == "__main__":
    print(json.dumps(run(json.load(sys.stdin))))
