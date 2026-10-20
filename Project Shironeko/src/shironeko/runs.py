# ruff: noqa: E501
"""An append-only ledger of what each pipeline run produced.

Roadmap 02 phase A5, step 10, the "runs tracked" half. The project already traces every number
in every document back to a JSON report, which is more provenance than most projects have. What
it could not do is look backwards: each run overwrites the previous report, so there was no way
to ask what the headline AUC has done over the last ten runs, or when a number first moved.

This is that, in the smallest form that answers the question. One JSON object per line, appended,
never rewritten. It is diffable, it commits, it needs no server and no dependency, and a document
builder can read it with json.loads.

What it deliberately does not do, and what MLflow would: store artefacts, register and stage
models, serve a comparison UI, or track nested runs. The decision to keep the ledger instead is
recorded in reports/b2b7/studies/reproducibility.json with what each of those would have bought here --
the short version being that this project has one model, deterministic stages and committed
reports, so the parts of MLflow that matter are the parts it already has.

A record is only as good as its context, so each one carries the commit it ran at and whether the
tree was dirty. A metric from a dirty tree is a metric whose code is not in the history, and the
ledger says so rather than implying a provenance it cannot support.

    from shironeko.runs import record, history
    record("b2b7_cost", {"edge_cross_year": 0.0144}, params={"depth": 0.2})
"""

from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from shironeko.paths import PROJECT_ROOT, REPORTS

LEDGER = REPORTS / "b2b7" / "records" / "runs.jsonl"
REPO_ROOT = PROJECT_ROOT.parent
MAX_METRICS = 40


def _git(*args: str) -> str:
    try:
        return subprocess.run(
            ["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, timeout=15
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _commit() -> dict:
    sha = _git("rev-parse", "--short", "HEAD")
    dirty = bool(_git("status", "--porcelain"))
    return {"commit": sha or None, "dirty": dirty}


def _flat(metrics: dict[str, Any]) -> dict[str, Any]:
    """Only scalars. A ledger line that carries a whole report is a report, not a ledger."""
    out: dict[str, Any] = {}
    for k, v in metrics.items():
        if isinstance(v, bool) or v is None:
            out[k] = v
        elif isinstance(v, (int, float)):
            out[k] = round(float(v), 6) if isinstance(v, float) else v
        elif isinstance(v, str) and len(v) <= 120:
            out[k] = v
    return dict(list(out.items())[:MAX_METRICS])


def record(
    stage: str,
    metrics: dict[str, Any],
    *,
    params: dict[str, Any] | None = None,
    seconds: float | None = None,
    path: Path | None = None,
) -> dict:
    """Append one line for this run of ``stage``. Returns what was written."""
    rec = {
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
        "stage": stage,
        **_commit(),
        "python": platform.python_version(),
        "metrics": _flat(metrics),
    }
    if params:
        rec["params"] = _flat(params)
    if seconds is not None:
        rec["seconds"] = round(float(seconds), 1)
    target = path or LEDGER
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")
    return rec


def history(
    stage: str | None = None, *, path: Path | None = None, limit: int | None = None
) -> list[dict]:
    """Every record, oldest first, optionally for one stage. A malformed line is skipped, not fatal."""
    target = path or LEDGER
    if not target.exists():
        return []
    out = []
    for line in target.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if stage is None or rec.get("stage") == stage:
            out.append(rec)
    return out[-limit:] if limit else out


def trend(stage: str, metric: str, *, path: Path | None = None) -> list[tuple[str, float]]:
    """One metric over time, for the question the ledger exists to answer."""
    return [
        (r["at"], r["metrics"][metric])
        for r in history(stage, path=path)
        if metric in r.get("metrics", {}) and isinstance(r["metrics"][metric], (int, float))
    ]


def changed(stage: str, metric: str, *, path: Path | None = None) -> dict | None:
    """What a metric did between the last two runs of a stage, and at which commits."""
    recs = [r for r in history(stage, path=path) if metric in r.get("metrics", {})]
    if len(recs) < 2:
        return None
    prev, last = recs[-2], recs[-1]
    a, b = prev["metrics"][metric], last["metrics"][metric]
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return None
    return {
        "metric": metric,
        "from": a,
        "to": b,
        "delta": round(b - a, 6),
        "between": [prev.get("commit"), last.get("commit")],
        "either_run_was_dirty": bool(prev.get("dirty") or last.get("dirty")),
    }


def summary(*, path: Path | None = None) -> dict:
    recs = history(path=path)
    stages: dict[str, int] = {}
    for r in recs:
        stages[r["stage"]] = stages.get(r["stage"], 0) + 1
    return {
        "records": len(recs),
        "stages": dict(sorted(stages.items())),
        "first": recs[0]["at"] if recs else None,
        "last": recs[-1]["at"] if recs else None,
        "commits_seen": sorted({r["commit"] for r in recs if r.get("commit")}),
        "records_from_a_dirty_tree": sum(1 for r in recs if r.get("dirty")),
    }


def enabled() -> bool:
    """Off inside the test suite unless asked for, so tests do not write to the real ledger."""
    if os.environ.get("SHIRONEKO_RUNS") == "0":
        return False
    return "pytest" not in sys.modules or os.environ.get("SHIRONEKO_RUNS") == "1"


__all__ = ["LEDGER", "changed", "enabled", "history", "record", "summary", "trend"]
