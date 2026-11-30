"""Positive and negative control for the SWE-bench evaluation path, no model involved.

For one instance: install it exactly as the runner does, then score it with the
runner's own resolution check (``run_with_test_patch``) twice:

- base commit, no fix: FAIL_TO_PASS must fail (negative control);
- SWE-bench Verified's gold patch applied: FAIL_TO_PASS must pass (positive control).

If both hold for every instance, a 0/10 from A and D reflects the subagents, not
an evaluation that cannot say "resolved". The gold patches come from
pilot/swebench_gold_patches.json and are used only here.

    python scripts/ada/positive_control.py INSTANCE_ID WORKDIR OUT_DIR
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from harnessspec.swebench import (  # noqa: E402
    FINAL_TEST_TIMEOUT,
    SetupError,
    prepare_workspace,
    run_with_test_patch,
)


def main() -> int:
    instance_id, workdir, out_dir = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    out_dir.mkdir(parents=True, exist_ok=True)
    instances = json.loads((ROOT / "pilot" / "swebench_instances.json").read_text(encoding="utf-8"))["instances"]
    instance = next(row for row in instances if row["instance_id"] == instance_id)
    gold = json.loads((ROOT / "pilot" / "swebench_gold_patches.json").read_text(encoding="utf-8"))["patches"][instance_id]
    report = {"instance_id": instance_id}
    started = time.monotonic()
    try:
        workspace, python = prepare_workspace(instance, workdir)
    except (SetupError, subprocess.CalledProcessError, OSError) as error:
        report.update(setup="failed", error=str(getattr(error, "stderr", None) or error)[-2000:])
        (out_dir / f"{instance_id}.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report), flush=True)
        return 1
    report["setup_s"] = round(time.monotonic() - started, 1)

    base = run_with_test_patch(instance, python, workspace, FINAL_TEST_TIMEOUT)
    patch_file = workspace.parent / f".{workspace.name}.gold.patch"
    patch_file.write_text(gold, encoding="utf-8")
    applied = subprocess.run(["git", "apply", "--whitespace=nowarn", str(patch_file)], cwd=workspace,
                             capture_output=True, text=True, check=False)
    patch_file.unlink(missing_ok=True)
    if applied.returncode != 0:
        report.update(base_resolved=base.passed, gold_applied=False, error=applied.stderr[-1000:])
    else:
        fixed = run_with_test_patch(instance, python, workspace, FINAL_TEST_TIMEOUT)
        report.update(
            base_resolved=base.passed,
            gold_applied=True,
            gold_resolved=fixed.passed,
            gold_tail=fixed.output.strip().splitlines()[-4:],
        )
    # Leave the checkout at the base commit for anything that reuses this workdir.
    subprocess.run(["git", "checkout", "--force", instance["base_commit"]], cwd=workspace,
                   capture_output=True, check=False)
    subprocess.run(["git", "clean", "-fd"], cwd=workspace, capture_output=True, check=False)
    report["control_ok"] = report.get("base_resolved") is False and report.get("gold_resolved") is True
    (out_dir / f"{instance_id}.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "gold_tail"}), flush=True)
    return 0 if report["control_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
