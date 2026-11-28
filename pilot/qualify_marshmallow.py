"""Run the owner-side CPU checks for Marshmallow SWE-bench Lite dev instance 1359."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import xml.etree.ElementTree as ET

import pyarrow.parquet as parquet


INSTANCE = "marshmallow-code__marshmallow-1359"
BASE = "b40a0f4e33823e6d0f341f7e8684e359a99060d1"
TREE = "56ab4168ce6d8c0cc990e6c2ae4f4c605ef2c6ef"
DATA_SHA256 = "b90bcbfaca1b5f65155500124a977876c264a4003ab384aca4dfc39a54bef89f"
CANARY_SHA256 = "500e42e224845209ecad8e5b8aec26b10faeac4a88017cee4f5390a5be5d7ae4"


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def apply_patch(snapshot, patch):
    cmd = ["git", "apply", "--no-index", "--whitespace=nowarn"]
    subprocess.run([*cmd, "--check"], cwd=snapshot, input=patch, check=True)
    subprocess.run(cmd, cwd=snapshot, input=patch, check=True)


def pytest_env(snapshot):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTEST_")}
    env.update(
        PYTHONPATH=str(snapshot / "src"),
        PYTHONNOUSERSITE="1",
        PYTHONDONTWRITEBYTECODE="1",
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        PYTHONUTF8="1",
    )
    return env


def resolve_regressions(snapshot, report_dir, selectors):
    paths = sorted({selector.split("::", 1)[0] for selector in selectors})
    collection = subprocess.run(
        [sys.executable, "-m", "pytest", "-o", "addopts=", "-p", "no:cacheprovider",
         "--collect-only", "-q", *paths],
        cwd=snapshot, env=pytest_env(snapshot), stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, encoding="utf-8", timeout=120,
    )
    (report_dir / "collection.log").write_text(collection.stdout, encoding="utf-8")
    collection.check_returncode()
    collected = set(collection.stdout.splitlines())
    resolved = []
    for selector in selectors:
        if selector in collected:
            resolved.append(selector)
            continue
        # Some published parametrized IDs end at the first space in their parameter.
        matches = [node for node in collected if node.startswith(selector + " ")]
        if len(matches) != 1:
            raise ValueError(f"Expected one collected match for {selector!r}, got {len(matches)}")
        resolved.append(matches[0])
    if len(set(resolved)) != len(selectors):
        raise ValueError("Two benchmark selectors resolved to the same test.")
    repairs = dict(zip(selectors, resolved, strict=True))
    (report_dir / "regression-selectors.json").write_text(
        json.dumps(repairs, indent=2) + "\n", encoding="utf-8",
    )
    return resolved


def canary_patch(reference):
    # Guard the immediate parent's options lookup, which ignores the root schema in containers.
    added, = [line for line in reference.splitlines() if line.startswith("+ ")]
    guarded = '+            or getattr(getattr(schema, "opts", None), self.SCHEMA_OPTS_VAR_NAME, None)'
    canary = reference.replace(added, guarded, 1).encode("utf-8")
    if sha256(canary) != CANARY_SHA256:
        raise ValueError("The generated canary differs from the qualified input.")
    return canary


def run_pytest(snapshot, report_dir, label, selectors, *, passes=None, failure=None):
    xml_path = report_dir / f"{label}.xml"
    log_path = report_dir / f"{label}.log"
    cmd = [
        sys.executable, "-m", "pytest", "-o", "addopts=", "-p", "no:cacheprovider",
        "--junitxml", str(xml_path), *selectors,
    ]
    start = time.perf_counter()
    with log_path.open("wb") as log:
        result = subprocess.run(
            cmd, cwd=snapshot, env=pytest_env(snapshot), stdout=log,
            stderr=subprocess.STDOUT, timeout=120,
        )
    elapsed = round(time.perf_counter() - start, 3)
    if not xml_path.is_file():
        raise RuntimeError(f"{label}: pytest exited {result.returncode}. See {log_path}")
    cases = ET.parse(xml_path).findall(".//testcase")
    failures = [item for case in cases for item in case.findall("failure")]
    errors = sum(case.find("error") is not None for case in cases)
    skipped = sum(case.find("skipped") is not None for case in cases)
    passed = len(cases) - len(failures) - errors - skipped
    if failure:
        ok = (
            result.returncode == 1 and len(cases) == len(failures) == 1
            and failure in failures[0].get("message", "")
        )
    else:
        ok = result.returncode == 0 and passed > 0 and not failures and not errors
        if passes is not None:
            ok = ok and passed == passes and skipped == 0
    stats = {
        "exit_code": result.returncode, "passed": passed, "failed": len(failures),
        "errors": errors, "skipped": skipped, "seconds": elapsed,
    }
    print(label, json.dumps(stats), flush=True)
    if not ok:
        raise RuntimeError(f"{label}: unexpected test result. See {log_path}")
    return stats


def load_case(owner, *, dataset=None, instance=INSTANCE, base=BASE, repo="marshmallow-code/marshmallow"):
    dataset = dataset or owner / "dev.parquet"
    if sha256(dataset.read_bytes()) != DATA_SHA256:
        raise ValueError("The dataset differs from the qualified input.")
    rows = parquet.read_table(dataset, filters=[("instance_id", "=", instance)]).to_pylist()
    row, = rows
    if row["base_commit"] != base or row["repo"] != repo:
        raise ValueError("The benchmark row points to a different base.")
    return row


def base_archive(owner, base=BASE, tree=TREE):
    source = ["git", "-C", str(owner / "source")]
    if subprocess.check_output([*source, "rev-parse", f"{base}^{{tree}}"]).decode().strip() != tree:
        raise ValueError("The Git tree does not match the qualified base.")
    return subprocess.check_output([*source, "archive", "--format=tar", base])


def extract_archive(archive, snapshot):
    snapshot.mkdir()
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as tar:
        tar.extractall(snapshot, filter="data")


def qualify(owner):
    row = load_case(owner)
    target = row["FAIL_TO_PASS"]
    published_regressions = row["PASS_TO_PASS"]
    protected = row["test_patch"].encode("utf-8")
    reference = row["patch"].encode("utf-8")
    canary = canary_patch(row["patch"])

    archive = base_archive(owner)
    reports = owner / "runs"
    reports.mkdir(exist_ok=True)
    report_dir = Path(tempfile.mkdtemp(prefix="qualification-", dir=reports))
    print(f"Reports: {report_dir}", flush=True)
    results = {}
    with tempfile.TemporaryDirectory(prefix="koda-marshmallow-") as work:
        snapshot = Path(work) / "base"
        extract_archive(archive, snapshot)
        fixed = Path(work) / "reference"
        wrong = Path(work) / "canary"
        shutil.copytree(snapshot, fixed)
        shutil.copytree(snapshot, wrong)
        regressions = resolve_regressions(snapshot, report_dir, published_regressions)
        results["base-listed"] = run_pytest(
            snapshot, report_dir, "base-listed", regressions, passes=len(regressions),
        )
        results["base-suite"] = run_pytest(snapshot, report_dir, "base-suite", ["tests"])
        for variant in (snapshot, fixed, wrong):
            apply_patch(variant, protected)
        results["base-target"] = run_pytest(
            snapshot, report_dir, "base-target", target, failure="AttributeError",
        )
        apply_patch(fixed, reference)
        results["reference-listed"] = run_pytest(
            fixed, report_dir, "reference-listed", target + regressions,
            passes=len(target) + len(regressions),
        )
        results["reference-suite"] = run_pytest(fixed, report_dir, "reference-suite", ["tests"])
        apply_patch(wrong, canary)
        results["canary-listed"] = run_pytest(
            wrong, report_dir, "canary-listed", regressions, passes=len(regressions),
        )
        results["canary-target"] = run_pytest(
            wrong, report_dir, "canary-target", target, failure="AssertionError",
        )
    report = {
        "instance": INSTANCE,
        "base_commit": BASE,
        "base_tree": TREE,
        "dataset_sha256": DATA_SHA256,
        "protected_patch_sha256": sha256(protected),
        "reference_patch_sha256": sha256(reference),
        "canary_patch_sha256": CANARY_SHA256,
        "expanded_regression_selectors": sum(
            original != resolved
            for original, resolved in zip(published_regressions, regressions, strict=True)
        ),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "checks": results,
    }
    (report_dir / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("owner_dir", type=Path, help="Private directory with source and dev.parquet")
    qualify(parser.parse_args().owner_dir.resolve(strict=True))
