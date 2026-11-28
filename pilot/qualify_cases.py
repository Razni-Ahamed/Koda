"""Check fresh repository fixtures with the same sandbox used for model grading."""

import hashlib
import difflib
import json
from pathlib import Path
import tempfile

from qualify_marshmallow import apply_patch, base_archive, extract_archive, load_case
from repository_cases import MARSHMALLOW, PVLIB, SQLFLUFF


def wrong_repair(case, snapshot, reference):
    if case == PVLIB:
        name = "pvlib/tools.py"
        source = (snapshot / name).read_text(encoding="utf-8")
        anchor = "    phim1 = (np.sqrt(5) - 1) / 2"
        shortcut = ("    if np.any(np.asarray(upper) == np.asarray(lower)):\n"
                    "        bounds = dict(params, bound=lower)\n"
                    "        return func(bounds, 'bound'), lower\n\n")
        candidate = source.replace(anchor, shortcut + anchor, 1)
        patch = "".join(difflib.unified_diff(source.splitlines(True), candidate.splitlines(True),
                                            fromfile="a/" + name, tofile="b/" + name)).encode()
    elif case == SQLFLUFF:
        patch = reference.replace(b'f"Could not parse: {current_str}"', b'"Could not parse statement"')
    else:
        raise ValueError(f"No wrong repair for {case.instance}")
    if hashlib.sha256(patch).hexdigest() != case.canary_sha256:
        raise ValueError("Unexpected wrong-repair checksum")
    return patch


def qualify(owner, dataset, case, runner):
    if case == MARSHMALLOW:
        raise ValueError("Run qualify_marshmallow.py for the original Marshmallow controls.")
    row = load_case(owner, dataset=dataset, instance=case.instance, base=case.base, repo=case.repo)
    archive = base_archive(owner, case.base, case.tree)
    protected = row["test_patch"].encode()
    reference = row["patch"].encode()
    runs = owner / "runs"
    runs.mkdir(exist_ok=True)
    report = Path(tempfile.mkdtemp(dir=runs, prefix="qualification-"))
    print("Reports:", report, flush=True)
    records = {}

    def replay(snapshot, label, selectors, total, should_pass):
        result = runner.run(snapshot, selectors, seconds=35, grade=True)
        (report / (label + ".json")).write_text(json.dumps(result, indent=2), encoding="utf-8")
        counts = result.get("counts") or {}
        if (result["exit_code"] != (0 if should_pass else 1)
                or sum(counts.values()) != total or counts["errors"] or counts["skipped"]
                or (counts["failed"] == 0) != should_pass):
            raise RuntimeError(f"{label}: {result}")
        print(label, counts, flush=True)
        records[label] = counts
        return result

    with tempfile.TemporaryDirectory(prefix="koda-qualification-") as temp:
        for label in ("base", "reference", "wrong"):
            snapshot = Path(temp) / label
            extract_archive(archive, snapshot)
            if label == "reference":
                apply_patch(snapshot, reference)
            if label == "wrong":
                apply_patch(snapshot, wrong_repair(case, snapshot, reference))
            replay(snapshot, label + "-visible", [case.suite], case.visible_count, True)
            (snapshot / case.repro_path).write_text(case.reproducer, encoding="utf-8", newline="\n")
            result = replay(snapshot, label + "-reproduction", [case.repro_path], 1, label != "base")
            if label == "base" and case.error not in result["output"]:
                raise RuntimeError("Visible check failed for an unexpected reason")
            apply_patch(snapshot, protected)
            replay(snapshot, label + "-protected", [case.suite], case.protected_count, label == "reference")
    summary = {"instance": case.instance, "base": case.base, "tree": case.tree, "suite": case.suite,
               "canary_sha256": case.canary_sha256, "reference_sha256": hashlib.sha256(reference).hexdigest(),
               "protected_sha256": hashlib.sha256(protected).hexdigest(), "checks": records}
    (report / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
