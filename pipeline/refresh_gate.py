#!/usr/bin/env python3
"""Merge gate for the weekly data-refresh PR.

Decides whether a refresh PR may be merged, from the anomaly report that pipeline/data_diff.py committed under
data/refresh-reports/. The verdict is published as the commit status `refresh-anomaly-gate` on the PR head commit (a
red status is what blocks the merge; mark the context as required in the branch rules to make it hard).

A refresh PR passes when its report lists no anomalies, or when a maintainer has reviewed them and either
  * added the `anomaly-reviewed` label to the PR, or
  * committed `data/refresh-reports/<report>.ack` (a human commit; the refresh workflow never writes one).

Why a status and not only a workflow: PRs opened with the Actions token do not trigger other workflows, so
refresh-osm.yml calls this script itself right after opening the PR, and .github/workflows/refresh-gate.yml calls it
again whenever a person pushes to the branch or changes its labels.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path, PurePosixPath

CONTEXT = "refresh-anomaly-gate"
REPORT_DIR = "data/refresh-reports"
OVERRIDE_LABEL = "anomaly-reviewed"


def evaluate(pr_files, labels, read_report):
    """Return (ok, message, report_name). pr_files: paths changed by the PR; read_report(path) -> dict."""
    reports = sorted(p for p in pr_files
                     if PurePosixPath(p).parent.as_posix() == REPORT_DIR and p.endswith(".json"))
    if not reports:
        return False, "no refresh report in this PR (data/refresh-reports/*.json missing)", None
    path = reports[-1]
    name = PurePosixPath(path).stem
    n = len(read_report(path).get("anomalies", []))
    if n == 0:
        return True, "no anomalies in the data diff", name
    if OVERRIDE_LABEL in labels:
        return True, f"{n} anomalies, reviewed by a maintainer (label {OVERRIDE_LABEL})", name
    if f"{REPORT_DIR}/{name}.ack" in pr_files:
        return True, f"{n} anomalies, acknowledged by {name}.ack", name
    return False, f"{n} data anomalies: review the report, then add the {OVERRIDE_LABEL} label or an .ack file", name


def _gh(*args):
    cmd = ["gh", "api", *args]
    return json.loads(subprocess.run(cmd, check=True, capture_output=True, text=True).stdout or "null")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", "Torehan06/neighborhood-atlas"))
    ap.add_argument("--pr", type=int, required=True)
    ap.add_argument("--sha", required=True, help="PR head commit to attach the status to")
    ap.add_argument("--no-status", action="store_true", help="print the verdict only")
    ap.add_argument("--root", default=".", help="checkout containing the report files")
    a = ap.parse_args(argv)
    files = [f["filename"] for f in _gh(f"repos/{a.repo}/pulls/{a.pr}/files?per_page=100")]
    labels = [l["name"] for l in _gh(f"repos/{a.repo}/issues/{a.pr}/labels")]
    root = Path(a.root)
    ok, msg, name = evaluate(files, labels, lambda p: json.loads((root / p).read_text(encoding="utf-8")))
    print(("PASS: " if ok else "FAIL: ") + msg)
    if not a.no_status:
        subprocess.run(["gh", "api", f"repos/{a.repo}/statuses/{a.sha}", "-f", f"state={'success' if ok else 'failure'}",
                        "-f", f"context={CONTEXT}", "-f", f"description={msg[:130]}",
                        "-f", f"target_url=https://github.com/{a.repo}/blob/{a.sha}/{REPORT_DIR}/{name}.md" if name
                        else f"target_url=https://github.com/{a.repo}/pull/{a.pr}"], check=True, capture_output=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
