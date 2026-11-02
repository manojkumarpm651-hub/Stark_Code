# ruff: noqa: E501
"""Audit 03: the record of work, the errors in it, and what is left.

Audit 01 audited the data. Audit 02 audited the feasibility verdict and the roadmap. This one
audits the project's own account of itself -- the registers, the documents and the README that
say what was done -- against the repository that did it.

That is a different kind of audit, and worth doing separately, because the failure mode is
different. A wrong measurement announces itself: a test fails, a figure looks absurd. A stale
register announces nothing. It keeps answering, and the answer stays plausible long after it
stopped being true. Audit 02 found exactly this shape twice -- a correction that sat in
hardening.json for twelve days because the document builder never read it (S-6), and a CI badge
that proved nothing about the real-data path (S-3). Both were green the whole time.

So every claim is written so the repository can refute it, and every check reads the repository
rather than this file's prose. Three registers:

  V  the record of work      does the project's account of itself match what it did?
  X  defects                 things that are wrong in a shipped artefact
  H  health                  things that should hold, verified rather than assumed

A V or X claim is a suspicion, so CONFIRMED is the bad outcome, as in Audit 02. An H check
states something that ought to be true and PASSes or FAILs.

This file carries two things. ``FOUND`` is the register as first measured, on 3 October 2026,
held as versioned data so the finding survives its own repair -- an audit that silently becomes
all-clear once it has been acted on leaves no record that anything was ever wrong. The checks
below then run live, and the gap between the two is the evidence that a fix worked.

Writes reports/b2b7/audits/audit3.json.
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/audits/b2b7_audit3.py"
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

from shironeko.paths import FIGURES, PROJECT_ROOT, REPORTS
from shironeko.progress import clauses, phase_status, step_status, summary

REPO_ROOT = PROJECT_ROOT.parent
B = REPORTS / "b2b7"
SCRIPTS = PROJECT_ROOT / "scripts"
DOCS = PROJECT_ROOT / "docs"
BUILDERS = SCRIPTS / "documents"
SRC = PROJECT_ROOT / "src" / "shironeko"
TESTS = PROJECT_ROOT / "tests"
EVIDENCE = PROJECT_ROOT / "evidence"
README = REPO_ROOT / "README.md"
VENV_PY = REPO_ROOT / "Dependencies" / ".venv" / "Scripts" / "python.exe"
SERIES_MANIFEST = PROJECT_ROOT / "data" / "raw" / "b2b7" / "us_ap_series" / "MANIFEST.json"

# scripts that only talk about the project; a static search must not find its own description.
# The same trap Audit 02 fell into twice: it searched for "cost model", found the words in its
# own source, and reported that the thing existed.
META = {
    "b2b7_audit2.py",
    "b2b7_audit3.py",
    "b2b7_roadmap.py",
    "b2b7_plan.py",
    "b2b7_timeline.py",
}

# ------------------------------------------------------------------------------------- FOUND
# The register as first measured, 3 October 2026. Held as data so a finding outlives its repair.
FOUND = [
    {
        "id": "V-1",
        "claim": "the machine-readable timeline stops short of the work the project has since done",
        "verdict": "CONFIRMED",
        "as_found": "timeline.json ended on 2 October with 21 events. Phases A2 and A3 and a loader fix -- three commits and the largest piece of real-data work in the project -- were not in it.",
        "fix": "b2b7_timeline.py gained five events covering A1, A2, the cross-year key collision, A3 and this audit. 26 events.",
    },
    {
        "id": "V-2",
        "claim": "steps the project has finished are still recorded as open, because the status field is typed rather than measured",
        "verdict": "CONFIRMED",
        "as_found": "Five of the ten roadmap steps were complete against their own done_when, and all five were still marked open or ready: 2 (the series), 3 (unseen-payer reporting), 5 (the monitor), 8 (the CI fixture) and 9 (the M10 correction).",
        "fix": "src/shironeko/progress.py measures each done_when clause from the repository. b2b7_roadmap.py reads it; the typed field is now a disposition -- active, deferred -- which is a decision rather than an observation. Six tests hold the shape, including one asserting the register and the measurement cannot disagree.",
    },
    {
        "id": "V-3",
        "claim": "the execution plan cannot say which phases are complete, so the only record of progress is prose in the README",
        "verdict": "CONFIRMED",
        "as_found": "No phase in plan.json carried a status field of any kind. Worse, because it could not tell, the scheduler kept re-booking finished phases into the future: Track A was shown finishing 19 October counting A1, A2 and A3, all of which were done.",
        "fix": "Each phase carries a measured status derived from its steps, a phase measured done is not scheduled again, and the totals report remaining work separately. Track A now finishes 9 October with 5 of 11 working days left.",
    },
    {
        "id": "V-4",
        "claim": "the evidence folder proves the data phase A1 used and not the data every finding since rests on",
        "verdict": "CONFIRMED",
        "as_found": "verification.json was dated 2 October and covered 7 files and 529.7 MB. The 2.18 GB fiscal-year series arrived on the 3rd and appeared nowhere in it -- 19.6 % of held data covered, and none of the data behind the base-rate movement, the agency-against-payee decay split, every actionable monitor threshold or the committed CI fixture.",
        "fix": "b2b7_evidence.py re-hashes all 28 series files against their manifest, loads the series through load_ok_series and profiles it per fiscal year, publishes a 25-row extract of the second layout under the same CC-BY licence, and traces every figure A2 and A3 published back to its key. 35/35 files, 2.70 GB.",
    },
    {
        "id": "V-5",
        "claim": "the largest piece of real-data work in the project reaches a reader only as threshold provenance, and its figure reaches no reader at all",
        "verdict": "CONFIRMED",
        "as_found": "Eleven documents and not one reported the five-year study. Only the runbook read drift.json, and only for threshold provenance. Three of the fourteen figures the pipeline produces were shown in no document at all: the A2 decay figure, the Australian register figure, and the v0.1 work-list figure.",
        "fix": "This document reports A2 and shows the decay figure. The other two orphans were added to their home documents -- the register figure to Feasibility 01, the work-list figure to Audit 02, where F-3 is about exactly what it measures.",
    },
    {
        "id": "V-6",
        "claim": "a report in the repository cannot be rebuilt by any stage of the pipeline",
        "verdict": "NOT CONFIRMED",
        "as_found": "Every JSON in reports/b2b7 traces to a pipeline stage. The two scripts outside the pipeline are the acquisition pair, which reach the network and run once, and that is deliberate.",
        "fix": "",
    },
    {
        "id": "X-1",
        "claim": "monitor.json's design statement names a different training year from the one it records using",
        "verdict": "CONFIRMED",
        "as_found": "The design field said 'One model trained on FY2017' beside trained_on_fiscal_year: 2018. The first version of the script did train on FY2017; the fix moved the code and left the prose, inside the same shipped file.",
        "fix": "The sentence is written from the variable.",
    },
    {
        "id": "X-2",
        "claim": "monitoring.py claims every threshold loads from drift.json, and half of them are pinned constants that a changed measurement would not move",
        "verdict": "CONFIRMED",
        "as_found": "The module opened by saying every threshold was loaded from the drift analysis 'so it cannot silently diverge'. Perturbing drift.json moved two of four. The other two were constants that happened to equal the evidence -- which is why nothing noticed.",
        "fix": "top_decile_gap now loads from decay_by_model_age_years, where drift.json already carried it. Prediction PSI is declared as what it is: the field's conventional 0.25, trustworthy here because the quiet case was measured first at 0.003. MEASURED names the three that load, and a test perturbs drift.json and asserts each one moves.",
    },
    {
        "id": "X-3",
        "claim": "the monitor script still states the expectation it was written with, after the run refuted it",
        "verdict": "CONFIRMED",
        "as_found": "The docstring predicted the base-rate check would be 'loud at FY2019-FY2020'. The run raised it in FY2020 and FY2021. The prediction was reasonable -- FY2019 is where the within-year quarter drop was measured -- and wrong, because year-on-year the rate had moved only 9 % by then, under the 11.9 % threshold.",
        "fix": "The docstring states what the run found and why the expectation missed, and names the useful consequence: calibration alarms in FY2019 regardless, a full year before the base-rate check.",
    },
    {
        "id": "X-4",
        "claim": "the headline row lists every robustness dimension the number survived and not the one it fails",
        "verdict": "CONFIRMED",
        "as_found": "The README's answer table gave AUC 0.811 'stable across five cutoffs, three label definitions and five seeds' -- three within-year robustness checks -- with no mention of scope. The row saying it does not transfer across years was nine lines below. A reader stops at the answer.",
        "fix": "The row carries its scope where the number is, and the cross-year figure beside it. Roadmap 01 carried the same unqualified pairing and now carries both.",
    },
    {
        "id": "X-5",
        "claim": "the README's base-rate movement pairs the first year's rate with a different year's peak, so it reads as a span that never happened",
        "verdict": "CONFIRMED",
        "as_found": "'The base rate moves 11.95 % to 14.61 %' reads as first year to last. 11.95 % is FY2017 and 14.61 % is FY2020's peak; FY2021 fell back to 14.39 %.",
        "fix": "Quoted as a range with its peak named, and the span given separately.",
    },
    {
        "id": "X-6",
        "claim": "the state block the roadmap documents quote still describes the holdings of one fiscal year",
        "verdict": "CONFIRMED",
        "as_found": "ok_invoices read 852,604 against 4,190,792 held, and raw_bytes_total 529.7 MB against 2.70 GB.",
        "fix": "The state block reads the series manifest and drift.json. ok_invoices deliberately stays the year the AUC was measured on, with its scope stated and the series count beside it: re-scoping the count while leaving the AUC alone would have made the pair say something false, which is a worse defect than the stale one.",
    },
    {
        "id": "X-7",
        "claim": "the README quotes counts the registers can answer, and several of them stopped being true",
        "verdict": "CONFIRMED",
        "as_found": "Found by reading it rather than by any check. The status line was dated 2 October. The evidence base read '505 MB' against 2.70 GB held -- and 505 was MiB where the row below it used MB, so the two figures in one table were not even in the same unit. The change record said 6 releases against 13, the chronology 21 events over 16 days against 26 over 17, and the evidence row 7 files against 35. The tree listed seven scripts of nineteen and 'the six documents' against twelve.",
        "fix": "Every count corrected from the registers, and this check added so the next one is found by running something. It compares the README against timeline.json, roadmap.json, verification.json and the documents on disk, which is the whole of what the README asserts numerically about itself.",
    },
]


def jload(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=REPO_ROOT, capture_output=True, text=True
    ).stdout.strip()


def code_files(*dirs: Path) -> list[Path]:
    out = []
    for d in dirs:
        for f in d.rglob("*.py"):
            if "__pycache__" not in str(f) and f.name not in META:
                out.append(f)
    return out


def finding(cid: str, claim: str, confirmed: bool, evidence: dict) -> dict:
    return {
        "id": cid,
        "claim": claim,
        "verdict": "CONFIRMED" if confirmed else "NOT CONFIRMED",
        "evidence": evidence,
    }


def check(cid: str, states: str, passed: bool, evidence: dict) -> dict:
    return {"id": cid, "states": states, "verdict": "PASS" if passed else "FAIL", **evidence}


# --------------------------------------------------------------------------------------- V


def v1_timeline_coverage() -> dict:
    t = jload(B / "records" / "timeline.json")
    last = t["last_day"]
    lines = [ln for ln in git("log", "--pretty=format:%ad|%s", "--date=short").splitlines() if ln]
    after = sorted({ln.split("|")[0] for ln in lines if ln.split("|")[0] > last})
    return finding(
        "V-1",
        "the machine-readable timeline stops short of the work the project has since done",
        bool(after),
        {
            "timeline_last_day": last,
            "timeline_events": len(t["events"]),
            "commit_dates_after_it": after,
            "commits_not_in_the_timeline": [
                ln.split("|", 1)[1] for ln in lines if ln.split("|")[0] > last
            ],
            "unanchored_event_dates": t["unanchored_event_dates"],
        },
    )


def v2_roadmap_status() -> dict:
    """The register against the measurement. One question must not have two answers."""
    steps = {s["id"]: s for s in jload(B / "plans" / "roadmap.json")["steps"]}
    measured = step_status()
    rows, wrong = [], []
    for sid, s in steps.items():
        m = measured[sid]
        agrees = s.get("status") == m["status"]
        rows.append(
            {
                "id": sid,
                "title": s["title"],
                "recorded_status": s.get("status"),
                "recorded_disposition": s.get("disposition"),
                "measured_status": m["status"],
                "clauses": m["clauses"],
                "agrees": agrees,
            }
        )
        if not agrees:
            wrong.append(sid)
    typed = sum(1 for s in steps.values() if "disposition" not in s)
    return finding(
        "V-2",
        "steps the project has finished are still recorded as open, because the status field is typed rather than measured",
        bool(wrong) or bool(typed),
        {
            "steps": rows,
            "disagreeing_step_ids": wrong,
            "steps_still_carrying_a_typed_status": typed,
            "status_source": "shironeko.progress, measured from the repository",
            "n_steps": len(rows),
        },
    )


def v3_plan_completion() -> dict:
    p = jload(B / "plans" / "plan.json")
    fields = sorted({k for ph in p["phases"] for k in ph})
    rebooked = [
        ph["phase"]
        for ph in p["phases"]
        if ph.get("status") == "done" and ph.get("start") not in (None, "complete")
    ]
    return finding(
        "V-3",
        "the execution plan cannot say which phases are complete, so the only record of progress is prose in the README",
        "status" not in fields or bool(rebooked),
        {
            "phase_fields": fields,
            "phases_with_a_status": sum(1 for ph in p["phases"] if ph.get("status")),
            "phases_measured_done": [
                ph["phase"] for ph in p["phases"] if ph.get("status") == "done"
            ],
            "completed_phases_still_scheduled": rebooked,
            "track_a_work_days": p.get("track_a_work_days"),
            "track_a_work_days_remaining": p.get("track_a_work_days_remaining"),
            "track_a_finishes": p.get("track_a_finishes"),
            "readme_states_done_for": re.findall(
                r"\*\*Phase (A\d)\*\* \| Done", README.read_text(encoding="utf-8")
            ),
        },
    )


def v4_evidence_coverage() -> dict:
    v = jload(EVIDENCE / "verification.json")
    series_man = jload(SERIES_MANIFEST)
    covered = {f["file"] for f in v["files"]} | {
        f["file"] for f in v.get("series", {}).get("files", [])
    }
    expected = {f["file"] for f in series_man["files"]}
    missing = sorted(expected - covered)
    held = int(v["raw_bytes_total"])
    on_disk = sum(f["bytes"] for f in series_man["files"]) + v.get("raw_bytes_by_part", {}).get(
        "four_datasets", 0
    )
    return finding(
        "V-4",
        "the evidence folder proves the data phase A1 used and not the data every finding since rests on",
        bool(missing),
        {
            "evidence_generated": v["generated"],
            "series_acquired": series_man["generated"],
            "files_verified": len(v["files"]) + len(v.get("series", {}).get("files", [])),
            "series_files_not_in_evidence": len(missing),
            "bytes_covered": held,
            "share_of_held_data_covered": round(held / on_disk, 3) if on_disk else None,
            "series_rows_loaded": v.get("series_profile", {}).get("rows"),
            "phases_traced": sorted(set(v.get("a1_inputs", {})) | set(v.get("phase_inputs", {}))),
        },
    )


def v5_a2_has_no_document() -> dict:
    doc_text = " ".join(f.read_text(encoding="utf-8") for f in BUILDERS.glob("build_*.py"))
    figs = sorted(p.name for p in FIGURES.glob("b2b7/*/*.png"))
    orphans = [f for f in figs if f not in doc_text]
    readers = sorted(
        f.name for f in BUILDERS.glob("build_*.py") if "drift.json" in f.read_text(encoding="utf-8")
    )
    embedders = sorted(
        f.name for f in BUILDERS.glob("build_*.py") if "drift1_" in f.read_text(encoding="utf-8")
    )
    return finding(
        "V-5",
        "the largest piece of real-data work in the project reaches a reader only as threshold provenance, and its figure reaches no reader at all",
        not embedders,
        {
            "builders_reading_drift_json": readers,
            "builders_embedding_the_drift_figure": embedders,
            "figures_total": len(figs),
            "figures_no_document_shows": orphans,
        },
    )


def v6_report_regenerability() -> dict:
    pipeline = (SCRIPTS / "b2b7_pipeline.py").read_text(encoding="utf-8")
    # each stage is named with its folder: HERE / "studies" / "b2b7_drift.py"
    located = re.findall(r'HERE / "([a-z]+)" / "([a-z0-9_]+\.py)"', pipeline)
    stages = [name for _folder, name in located]
    produced: dict[str, list[str]] = {}
    for folder, name in located:
        f = SCRIPTS / folder / name
        if f.exists():
            for j in re.findall(r"\"([a-z0-9_]+\.json)\"", f.read_text(encoding="utf-8")):
                produced.setdefault(j, []).append(name)
    # A stage that takes its output path as an argument names no filename in its own source, so
    # the edge lives in the pipeline's STAGE_ARGS. Without this the check reported ledger_demo.json
    # as unproducible from the day the ledger evaluator landed on 16 October -- a false positive,
    # and one that sat in `confirmed_on_recheck` for two commits because the summary line printed
    # only the claims still open from the original register. b2b7_record.py had the same blind
    # spot and was fixed the same way.
    for stem, args in re.findall(r'"(b2b7_[a-z_]+)":\s*\[([^\]]*)\]', pipeline):
        for j in re.findall(r"\"([a-z0-9_]+\.json)\"", args):
            produced.setdefault(j, []).append(f"{stem}.py --out")
    reports = sorted(p.name for p in B.glob("*/*.json"))
    unproduced = [r for r in reports if r not in produced]
    not_a_stage = sorted(
        f.name
        for f in SCRIPTS.rglob("*.py")
        if f.name not in stages and BUILDERS not in f.parents  # generators are the doc stages
    )
    return finding(
        "V-6",
        "a report in the repository cannot be rebuilt by any stage of the pipeline",
        bool(unproduced),
        {
            "stages": len(stages),
            "reports": reports,
            "reports_no_stage_produces": unproduced,
            "scripts_outside_the_pipeline": not_a_stage,
            "note": "the acquisition scripts are deliberately outside it: they reach the network and run once",
        },
    )


# --------------------------------------------------------------------------------------- X


def x1_monitor_design_year() -> dict:
    m = jload(B / "solution" / "monitor.json")
    stated = re.findall(r"FY(\d{4})", m["design"])
    actual = int(m["trained_on_fiscal_year"])
    return finding(
        "X-1",
        "monitor.json's design statement names a different training year from the one it records using",
        bool(stated) and int(stated[0]) != actual,
        {"design_says": m["design"], "trained_on_fiscal_year": actual, "years_named": stated},
    )


def x2_thresholds_that_cannot_load(tmp: Path) -> dict:
    from shironeko.monitoring import DEFAULTS, MEASURED, thresholds

    doc = jload(B / "studies" / "drift.json")
    doc["recommendations"]["base_rate_alert_relative"] = 0.5
    doc["recommendations"]["retrain_interval_years"] = 2
    doc["decay_by_model_age_years"]["top_decile_gap"]["1"]["mean_gap"] = 0.2
    probe = tmp / "drift_probe.json"
    probe.write_text(json.dumps(doc), encoding="utf-8")
    moved = thresholds(probe)
    responds = {k: moved[k] != DEFAULTS[k] for k in DEFAULTS}
    source = (SRC / "monitoring.py").read_text(encoding="utf-8")
    claims_all = "Every threshold here comes from a measurement, loaded from" in source
    unloadable = [k for k in MEASURED if not responds[k]]
    return finding(
        "X-2",
        "monitoring.py claims every threshold loads from drift.json, and half of them are pinned constants that a changed measurement would not move",
        claims_all or bool(unloadable),
        {
            "docstring_claims_all_four": claims_all,
            "declared_measured": list(MEASURED),
            "responds_to_drift_json": responds,
            "declared_but_unloadable": unloadable,
            "declared_convention": [k for k in DEFAULTS if k not in MEASURED],
            "note": "prediction PSI is a convention, not a measurement, and is now declared as one",
        },
    )


def x3_monitor_expectation_refuted() -> dict:
    head = (SCRIPTS / "solution" / "b2b7_monitor.py").read_text(encoding="utf-8").split('"""')[1]
    m = jload(B / "solution" / "monitor.json")
    measured = sorted(m["self_check"]["base_rate_alarm_years"])
    # an unlabelled range in the docstring is a prediction; one next to what the run found is a record
    ranges = re.findall(r"FY(\d{4})-FY(\d{4})", head)
    predicted = sorted({int(y) for pair in ranges for y in pair})
    labelled = "Audit 03, X-3" in head or "What the run found" in head
    return finding(
        "X-3",
        "the monitor script still states the expectation it was written with, after the run refuted it",
        bool(predicted) and predicted != measured and not labelled,
        {
            "ranges_named_in_the_docstring": ranges,
            "run_found_base_rate_alarms_in": measured,
            "run_found_calibration_alarms_in": m["self_check"]["calibration_alarm_years"],
            "docstring_states_what_the_run_found": labelled,
        },
    )


def x4_headline_scope() -> dict:
    text = README.read_text(encoding="utf-8")
    row = next((ln for ln in text.splitlines() if "ranked before they fall due" in ln), "")
    qualifiers = [
        q
        for q in ("within one", "single year", "one fiscal year", "FY2019", "in-year", "same year")
        if q.lower() in row.lower()
    ]
    drift = jload(B / "studies" / "drift.json")["decay_by_model_age_years"]["auc"]
    return finding(
        "X-4",
        "the headline row lists every robustness dimension the number survived and not the one it fails",
        not qualifiers,
        {
            "row": row.strip(),
            "scope_qualifiers_present": qualifiers,
            "measured_in_year": drift["0"]["mean_auc"],
            "measured_one_year_later": drift["1"]["mean_auc"],
        },
    )


def x5_readme_drift_span() -> dict:
    row = next(
        (
            ln
            for ln in README.read_text(encoding="utf-8").splitlines()
            if "late rate" in ln and "%" in ln
        ),
        "",
    )
    quoted = [float(x) / 100 for x in re.findall(r"(\d\d\.\d\d) %", row)]
    per = {
        y["fiscal_year"]: y["late45_rate"] for y in jload(B / "studies" / "drift.json")["per_year"]
    }
    first, last = per[min(per)], per[max(per)]
    lo, hi = min(per.values()), max(per.values())
    # every rate the row quotes must be a rate that exists, and the pairing must not imply a
    # journey from one year to another year's peak
    unreal = [q for q in quoted if round(q, 4) not in {round(v, 4) for v in per.values()}]
    pairs_wrongly = (
        len(quoted) == 2 and quoted[0] == round(first, 4) and quoted[1] != round(last, 4)
    )
    return finding(
        "X-5",
        "the README's base-rate movement pairs the first year's rate with a different year's peak, so it reads as a span that never happened",
        bool(unreal) or pairs_wrongly,
        {
            "row_quotes": quoted,
            "per_year": per,
            "min": lo,
            "max": hi,
            "peak_year": max(per, key=per.get),
            "first_year": first,
            "last_year": last,
            "quotes_that_match_no_year": unreal,
        },
    )


def x6_stale_state_figures() -> dict:
    state = jload(B / "plans" / "roadmap.json")["state"]
    d = jload(B / "studies" / "drift.json")
    series_man = jload(SERIES_MANIFEST)
    series_rows = sum(y["invoices"] for y in d["per_year"])
    stale = {}
    if int(state.get("ok_invoices_series") or 0) != series_rows:
        stale["ok_invoices_series"] = {
            "recorded": state.get("ok_invoices_series"),
            "now": series_rows,
        }
    held = sum(v["bytes"] for v in state["datasets"].values()) + int(series_man["bytes"])
    if int(state["raw_bytes_total"]) != held:
        stale["raw_bytes_total"] = {"recorded": state["raw_bytes_total"], "now": held}
    scoped = bool(state.get("ok_auc_scope")) and bool(state.get("ok_invoices_scope"))
    return finding(
        "X-6",
        "the state block the roadmap documents quote still describes the holdings of one fiscal year",
        bool(stale) or not scoped,
        {
            "stale_fields": stale,
            "raw_bytes_total": state["raw_bytes_total"],
            "ok_invoices": state["ok_invoices"],
            "ok_invoices_scope": state.get("ok_invoices_scope"),
            "ok_invoices_series": state.get("ok_invoices_series"),
            "ok_auc": state.get("ok_auc"),
            "ok_auc_scope": state.get("ok_auc_scope"),
            "ok_auc_one_year_later": state.get("ok_auc_one_year_later"),
        },
    )


def x7_readme_counts() -> dict:
    """The README is the most-read artefact and the least checked. Count what it claims.

    X-1 to X-6 were each found by a check written for them. This one was found by reading, which
    is the expensive way, and the point of the check is that the next one is not.
    """
    text = README.read_text(encoding="utf-8")
    tl, road = jload(B / "records" / "timeline.json"), jload(B / "plans" / "roadmap.json")
    v = jload(EVIDENCE / "verification.json")
    docs = sorted(p.name for p in DOCS.rglob("*.docx"))
    series_files = len(v.get("series", {}).get("files", []))
    expect = {
        "timeline events": (rf"{len(tl['events'])} dated events", len(tl["events"])),
        "timeline span": (rf"over {tl['span_days']} days", tl["span_days"]),
        "releases": (rf"\({len(road['history'])} releases", len(road["history"])),
        "raw files verified": (
            rf"all {len(v['files']) + series_files} raw files",
            len(v["files"]) + series_files,
        ),
        "raw bytes": (
            rf"{v['raw_bytes_total'] / 1e9:.2f} GB",
            round(v["raw_bytes_total"] / 1e9, 2),
        ),
        "documents": (rf"the {_words(len(docs))} documents", len(docs)),
    }
    missing = {k: val for k, (pat, val) in expect.items() if not re.search(pat, text)}
    # the status date should not predate the newest thing the README describes
    stated = re.search(r"## Status — (\d{1,2} \w+ \d{4})", text)
    newest = max(
        jload(B / f)["generated"]
        for f in ("audits/audit3.json", "plans/roadmap.json", "records/timeline.json")
    )
    return finding(
        "X-7",
        "the README quotes counts the registers can answer, and several of them stopped being true",
        bool(missing),
        {
            "checked": {k: val for k, (_pat, val) in expect.items()},
            "counts_the_readme_does_not_state": missing,
            "status_line": stated.group(1) if stated else None,
            "newest_report_generated": newest,
        },
    )


def _words(n: int) -> str:
    names = {
        6: "six",
        7: "seven",
        8: "eight",
        9: "nine",
        10: "ten",
        11: "eleven",
        12: "twelve",
        13: "thirteen",
        14: "fourteen",
        15: "fifteen",
        16: "sixteen",
        17: "seventeen",
        18: "eighteen",
        19: "nineteen",
        20: "twenty",
        21: "twenty-one",
        22: "twenty-two",
        23: "twenty-three",
        24: "twenty-four",
        25: "twenty-five",
        26: "twenty-six",
        27: "twenty-seven",
        28: "twenty-eight",
        29: "twenty-nine",
        30: "thirty",
        31: "thirty-one",
        32: "thirty-two",
        33: "thirty-three",
        34: "thirty-four",
        35: "thirty-five",
        36: "thirty-six",
        37: "thirty-seven",
        38: "thirty-eight",
        39: "thirty-nine",
        40: "forty",
    }
    # Falling back to the numeral makes this check look for a phrase the README's prose style
    # never writes, so it fires on correct text. It did exactly that at sixteen documents.
    return names.get(n, str(n))


# --------------------------------------------------------------------------------------- H


def h_health() -> list[dict]:
    py = str(VENV_PY) if VENV_PY.exists() else sys.executable
    out = []
    t0 = time.time()
    # No -q here: the workspace pyproject already adds one, and a second suppresses the summary
    # line this check reads its counts from. With two, H-1 passed for weeks while recording no
    # counts at all -- a check whose evidence was empty and that nothing flagged.
    proc = subprocess.run(
        [py, "-m", "pytest", str(TESTS), str(REPO_ROOT / "Dependencies" / "tests")],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    tail = proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else ""
    out.append(
        check(
            "H-1",
            "the whole test suite passes",
            proc.returncode == 0,
            {
                "summary": tail,
                "counts": dict(re.findall(r"(\d+) (passed|failed|skipped|error)", tail)),
                "seconds": round(time.time() - t0, 1),
            },
        )
    )
    lint = subprocess.run(
        [py, "-m", "ruff", "check", "."], cwd=REPO_ROOT, capture_output=True, text=True
    )
    fmt = subprocess.run(
        [py, "-m", "ruff", "format", "--check", "."], cwd=REPO_ROOT, capture_output=True, text=True
    )
    out.append(
        check(
            "H-2",
            "lint and format are clean",
            lint.returncode == 0 and fmt.returncode == 0,
            {
                "check": lint.stdout.strip().splitlines()[-1:],
                "format": fmt.stdout.strip().splitlines()[-1:],
            },
        )
    )
    fx = TESTS / "fixtures" / "ok_fy2019_sample.parquet"
    meta = jload(TESTS / "fixtures" / "ok_fy2019_sample.json")
    digest = hashlib.sha256(fx.read_bytes()).hexdigest()
    out.append(
        check(
            "H-3",
            "the committed fixture is the one its metadata describes",
            digest == meta["sha256"] and fx.stat().st_size == meta["bytes"],
            {
                "rows": meta["rows"],
                "bytes": meta["bytes"],
                "sha256_matches": digest == meta["sha256"],
            },
        )
    )
    figs = {p.name for p in FIGURES.glob("b2b7/*/*.png")}
    referenced: set[str] = set()
    for f in SCRIPTS.rglob("*.py"):  # every stage and every document generator
        referenced |= set(re.findall(r"([a-z0-9_]+\.png)", f.read_text(encoding="utf-8")))
    out.append(
        check(
            "H-4",
            "every figure a document or script names exists on disk",
            not (referenced - figs),
            {
                "figures_on_disk": len(figs),
                "referenced": len(referenced),
                "named_but_missing": sorted(referenced - figs),
            },
        )
    )
    modules = [
        p for p in SRC.rglob("*.py") if p.name != "__init__.py" and "__pycache__" not in str(p)
    ]
    body = " ".join(
        f.read_text(encoding="utf-8") for f in code_files(SCRIPTS, TESTS) + list(SRC.rglob("*.py"))
    )

    def reached(m: Path) -> bool:
        # a module inside a subpackage is reached by its dotted path, or imported by name from its
        # package -- 'from shironeko.assistant import evaluation' -- which the first two forms
        # miss: on 25 October that reported the assistant's evaluation module as unreachable
        package = ".".join(("shironeko", *m.relative_to(SRC).parent.parts))
        named = rf"\b{re.escape(m.stem)}\b"
        return (
            f"shironeko.{m.stem}" in body
            or f"{package}.{m.stem}" in body
            or f".{m.stem} import" in body
            or re.search(rf"from {re.escape(package)} import [^\n(]*{named}", body) is not None
            or re.search(rf"from {re.escape(package)} import \(([^)]*){named}", body) is not None
        )

    orphans = [m.stem for m in modules if not reached(m)]
    out.append(
        check(
            "H-5",
            "no source module is unreachable from a script, test or document",
            not orphans,
            {"modules": len(modules), "orphans": orphans},
        )
    )

    from shironeko.monitoring import DEFAULTS, PROVENANCE

    cited = {k: any(w in PROVENANCE[k] for w in ("drift.json", "audit2.json")) for k in DEFAULTS}
    out.append(
        check(
            "H-6",
            "every actionable threshold cites a measurement",
            all(cited.values()),
            {"citations": cited},
        )
    )

    tracked = git("ls-files").splitlines()
    big = [
        p
        for p in tracked
        if (REPO_ROOT / p).exists() and (REPO_ROOT / p).stat().st_size > 2_000_000
    ]
    raw = [p for p in tracked if re.search(r"data/raw/.*\.(csv|xlsx|zip)$", p)]
    out.append(
        check(
            "H-7",
            "no raw data and nothing above 2 MB is tracked in git",
            not big and not raw,
            {"tracked_files": len(tracked), "over_2mb": big, "raw_data_tracked": raw},
        )
    )

    # the registers and the measurement must agree, which is what V-2 and V-3 now rest on
    road = {s["id"]: s for s in jload(B / "plans" / "roadmap.json")["steps"]}
    plan = {ph["phase"]: ph for ph in jload(B / "plans" / "plan.json")["phases"]}
    m_steps, m_phases = step_status(), phase_status()
    mismatch = [sid for sid, s in road.items() if s.get("status") != m_steps[sid]["status"]]
    mismatch += [p for p, ph in plan.items() if ph.get("status") != m_phases[p]["status"]]
    out.append(
        check(
            "H-8",
            "the registers and the repository give one answer, not two",
            not mismatch,
            {
                "disagreements": mismatch,
                "steps_measured": len(m_steps),
                "phases_measured": len(m_phases),
            },
        )
    )
    return out


# --------------------------------------------------------------------------------------- steps


def forward_steps() -> dict:
    road = {s["id"]: s for s in jload(B / "plans" / "roadmap.json")["steps"]}
    plan = jload(B / "plans" / "plan.json")
    gates = {g["gate"]: g for g in plan["gates"]}
    s, ph = step_status(), phase_status()
    # by the order the phases run, not by step id: step 1 has the lowest number and is the one
    # thing here that cannot be started, which made a list sorted by id read as a priority order
    # it was not
    order = {p["phase"]: i for i, p in enumerate(plan["phases"])}
    remaining = []
    for sid in sorted(s, key=lambda i: (order.get(s[i]["phase"], 99), i)):
        if s[sid]["status"] == "done":
            continue
        step = road[sid]
        remaining.append(
            {
                "step": sid,
                "phase": s[sid]["phase"],
                "title": step["title"],
                "why": step["why"],
                "done_when": step["done_when"],
                "unmet": s[sid]["unmet"],
                "needs_data": step["needs_data"],
                "effort": step["effort"],
                "risk_if_skipped": step["risk_if_skipped"],
                "disposition": step.get("disposition"),
                "blocked_because": s[sid]["blocked"],
                "retired_because": s[sid].get("retired", ""),
            }
        )
    nxt = summary()["next_phase"]
    return {
        "progress": summary(),
        "phases": {
            p: {
                "status": v["status"],
                "steps": v["steps"],
                "blocked": v["blocked"],
                "retired": v.get("retired", False),
            }
            for p, v in ph.items()
        },
        "done": sorted(sid for sid in s if s[sid]["status"] == "done"),
        "remaining": remaining,
        "next_phase": nxt,
        "next_phase_steps": ph.get(nxt, {}).get("steps", []),
        "next_gate": gates.get("G2"),
        "gates": list(gates.values()),
        "track_a_finishes": plan.get("track_a_finishes"),
        "track_a_work_days_remaining": plan.get("track_a_work_days_remaining"),
    }


def main() -> None:
    t0 = time.time()
    tmp = PROJECT_ROOT / "data" / "interim"
    tmp.mkdir(parents=True, exist_ok=True)

    v = [
        v1_timeline_coverage(),
        v2_roadmap_status(),
        v3_plan_completion(),
        v4_evidence_coverage(),
        v5_a2_has_no_document(),
        v6_report_regenerability(),
    ]
    x = [
        x1_monitor_design_year(),
        x2_thresholds_that_cannot_load(tmp),
        x3_monitor_expectation_refuted(),
        x4_headline_scope(),
        x5_readme_drift_span(),
        x6_stale_state_figures(),
        x7_readme_counts(),
    ]
    h = h_health()
    (tmp / "drift_probe.json").unlink(missing_ok=True)

    recheck = {f["id"]: f for f in v + x}
    unrepaired = [
        f["id"]
        for f in FOUND
        if f["verdict"] == "CONFIRMED" and recheck[f["id"]]["verdict"] == "CONFIRMED"
    ]
    doc = {
        "generated": str(date.today()),
        "what": "An audit of the project's account of itself: the registers, the documents and the README, against the repository that did the work.",
        "registers": {
            "V": "the record of work -- does the account match what was done?",
            "X": "defects in a shipped artefact",
            "H": "things that should hold, verified rather than assumed",
        },
        "reading": "V and X claims are suspicions, so CONFIRMED is the bad outcome. H checks state what should be true and PASS or FAIL. 'found' is the register as first measured; 'recheck' is the same test run now, so a repair is evidenced rather than asserted.",
        "found": FOUND,
        "recheck": v + x,
        "health": h,
        "counts": {
            "claims_tested": len(FOUND),
            "confirmed_as_found": sum(1 for f in FOUND if f["verdict"] == "CONFIRMED"),
            "not_confirmed_as_found": sum(1 for f in FOUND if f["verdict"] == "NOT CONFIRMED"),
            "confirmed_on_recheck": sum(1 for f in v + x if f["verdict"] == "CONFIRMED"),
            "repaired": sum(1 for f in FOUND if f["verdict"] == "CONFIRMED") - len(unrepaired),
            "still_open": unrepaired,
            "health_checks": len(h),
            "health_failed": sum(1 for c in h if c["verdict"] == "FAIL"),
        },
        "steps": forward_steps(),
        "done_when_clauses_measured": sum(len(c) for c in clauses().values()),
        "runtime_s": round(time.time() - t0, 1),
    }
    (B / "audits" / "audit3.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")

    for f in FOUND:
        now = recheck[f["id"]]["verdict"]
        was = f["verdict"]
        mark = (
            "repaired"
            if (was == "CONFIRMED" and now == "NOT CONFIRMED")
            else ("STILL OPEN" if now == "CONFIRMED" else "clear")
        )
        print(f"{f['id']:5s} found {was:13s} now {now:13s} {mark:11s} {f['claim'][:60]}")
    print()
    for c in h:
        print(f"{c['id']:5s} {c['verdict']:5s} {c['states']}")
    print()
    k = doc["counts"]
    print(
        f"{k['confirmed_as_found']} of {k['claims_tested']} claims confirmed as found; {k['repaired']} repaired, {len(k['still_open'])} still open"
    )
    # Printed separately because "still open" cannot see it. A claim found NOT CONFIRMED that
    # turns CONFIRMED on recheck is a regression -- something that was fine and no longer is --
    # and it is counted in confirmed_on_recheck, which this line used to leave out. V-6 sat there
    # for two commits while every summary said nothing was open.
    regressed = [
        c["id"]
        for c in doc["recheck"]
        if c["verdict"] == "CONFIRMED"
        and next(f for f in doc["found"] if f["id"] == c["id"])["verdict"] != "CONFIRMED"
    ]
    print(
        f"regressions since first measured: {len(regressed)}"
        + (f" {regressed}" if regressed else "")
    )
    print(f"health: {k['health_checks'] - k['health_failed']}/{k['health_checks']} pass")
    st = doc["steps"]
    print(
        f"steps done {st['done']}, remaining {[r['step'] for r in st['remaining']]}, next phase {st['next_phase']}"
    )
    print(f"wrote {B / 'audits' / 'audit3.json'} in {doc['runtime_s']}s")


if __name__ == "__main__":
    main()
