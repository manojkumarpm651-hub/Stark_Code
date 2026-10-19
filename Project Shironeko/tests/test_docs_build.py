"""Smoke test: every document builder runs against the current reports.

Skipped when the report JSONs are absent (they come from the analysis scripts, which need
the git-ignored raw data). Each builder's OUT is redirected to a temp directory so the test
never overwrites the deliverables in docs/.
"""

from __future__ import annotations

import importlib
import sys

import pytest
from shironeko.paths import PROJECT_ROOT, REPORTS

DOCS = PROJECT_ROOT / "docs"
HAVE_REPORTS = all(
    (REPORTS / "b2b7" / f).exists()
    for f in (
        "results.json",
        "behaviour.json",
        "hardening.json",
        "solution.json",
        "audit2.json",
        "roadmap.json",
        "drift.json",
        "monitor.json",
        "plan.json",
        "timeline.json",
        "audit3.json",
        "cost.json",
        "validation.json",
        "provenance.json",
        "reproducibility.json",
        "ranking.json",
        "trial.json",
        "closure.json",
        "record.json",
        "transfer.json",
        "feasibility2.json",
    )
)

BUILDERS = [
    "build_brainstorm_01",
    "build_analysis_01",
    "build_feasibility_01",
    "build_behaviour_01",
    "build_summary_01",
    "build_audit_01",
    "build_audit_02",
    "build_roadmap_01",
    "build_timeline_01",
    "build_roadmap_02",
    "build_runbook_01",
    "build_audit_03",
    "build_costcase_01",
    "build_reproducibility_01",
    "build_trial_01",
    "build_closure_01",
    "build_record_01",
    "build_okseries_01",
    "build_feasibility_02",
    "build_summary_02",
]


@pytest.mark.skipif(not HAVE_REPORTS, reason="report JSONs not present")
@pytest.mark.parametrize("name", BUILDERS)
def test_document_builds(name, tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(DOCS))
    sys.modules.pop(name, None)
    mod = importlib.import_module(name)
    monkeypatch.setattr(mod, "OUT", tmp_path / f"{name}.docx")
    mod.build()
    out = tmp_path / f"{name}.docx"
    assert out.exists() and out.stat().st_size > 10_000
