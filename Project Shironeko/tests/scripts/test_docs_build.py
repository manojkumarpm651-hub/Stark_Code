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

GENERATORS = PROJECT_ROOT / "scripts" / "documents"
HAVE_REPORTS = all(
    (REPORTS / "b2b7" / f).exists()
    for f in (
        "studies/results.json",
        "studies/behaviour.json",
        "audits/hardening.json",
        "solution/solution.json",
        "audits/audit2.json",
        "plans/roadmap.json",
        "studies/drift.json",
        "solution/monitor.json",
        "plans/plan.json",
        "records/timeline.json",
        "audits/audit3.json",
        "studies/cost.json",
        "studies/validation.json",
        "data/provenance.json",
        "studies/reproducibility.json",
        "studies/ranking.json",
        "plans/trial.json",
        "plans/closure.json",
        "records/record.json",
        "studies/transfer.json",
        "studies/feasibility2.json",
        "design/design.json",
        "design/ui.json",
        "design/viz.json",
        "audits/audit4.json",
        "plans/mitigation.json",
        "plans/methods.json",
        "studies/chatbot.json",
        "studies/public_ledgers.json",
        "studies/long_series.json",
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
    "build_audit_04",
    "build_costcase_01",
    "build_reproducibility_01",
    "build_trial_01",
    "build_closure_01",
    "build_mitigation_01",
    "build_methods_01",
    "build_record_01",
    "build_okseries_01",
    "build_feasibility_02",
    "build_feasibility_03",
    "build_feasibility_04",
    "build_okseries_02",
    "build_design_01",
    "build_design_02",
    "build_design_03",
    "build_design_04",
    "build_design_05",
    "build_design_06",
    "build_design_07",
    "build_design_08",
    "build_design_09",
    "build_simulation_01",
    "build_assistant_01",
    "build_summary_02",
    "build_summary_03",
]


@pytest.mark.skipif(not HAVE_REPORTS, reason="report JSONs not present")
@pytest.mark.parametrize("name", BUILDERS)
def test_document_builds(name, tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(GENERATORS))
    sys.modules.pop(name, None)
    mod = importlib.import_module(name)
    monkeypatch.setattr(mod, "OUT", tmp_path / f"{name}.docx")
    mod.build()
    out = tmp_path / f"{name}.docx"
    assert out.exists() and out.stat().st_size > 10_000
