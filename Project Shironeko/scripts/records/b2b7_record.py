# ruff: noqa: E501
"""Every material in the repository, in the order it appeared, with the whole thing audited.

Timeline 01 records what happened. This records what *exists*: each tracked file across every
folder, dated from git, classified, linked to whatever produced it and whatever consumes it, and
grouped into the sequence of days on which the project actually grew. Every folder and every
tracked file compacts into a few dozen lines a reader can follow.

The audit is the point rather than the inventory. A project this size accumulates materials that
nothing produces any more, reports nothing reads, and documents whose source has been renamed
underneath them -- none of which a test suite notices, because each file is individually valid.
Audit 03 asks whether the registers tell the truth about the work; this asks whether the
materials still form a connected whole.

Producers and consumers are derived, not listed. A script is taken to produce a report when the
report's filename appears within a few lines of a write call, and to consume one when it appears
anywhere else. Anything that cannot be resolved is reported as a finding rather than guessed at,
because a wrong edge here would describe a dependency that does not exist.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/records/b2b7_record.py"
"""

from __future__ import annotations

import json
import re
import subprocess
import time
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any

from shironeko.paths import PROJECT_ROOT, REPORTS
from shironeko.runs import record as log_run

ROOT = PROJECT_ROOT.parent
OUT = REPORTS / "b2b7"
# Not a hardcoded string. The first version of this file pinned the date, ran the next day,
# and stamped a report with a date it was not generated on -- which is the exact defect A-6
# exists to catch, committed inside the check that catches it.
TODAY = str(date.today())

WRITE_CALL = re.compile(r"write_text|to_parquet|to_csv|json\.dump|savefig")
GENERATED_EXEMPT = {"runs.jsonl", "ok_fy2019_sample.json", "solution"}
# Kept as written, and written by nothing now -- each with why, so A-1 can name it rather than
# call it orphaned.
FROZEN = {
    "round_one.json": "assistant.json as step 31's run wrote it on 23 October 2026, kept when round two replaced it on 25 October",
}

# What each folder is for, so the inventory reads as a layout rather than a list.
FOLDERS = {
    ".": "the repository root: the README that is the project's front page, the language pin and the tool configuration",
    ".github/workflows": "continuous integration: lint and both test suites on Ubuntu and Windows",
    "Dependencies": "the shared virtual environment's requirements, layered, with a lockfile",
    "Dependencies/tests": "environment guardrails -- the right Python, every layer importable, pruned packages still absent",
    "Project Shironeko": "the project's packaging; the README at the repository root is its front page",
    "Project Shironeko/src/shironeko": "the library: paths, measured progress, validated loaders and schemas, the guards, known-at-time features, the calibrated model, the work list, monitoring, the scheduler, the cycle store, the cycle command and what it delivers, the trial's measurement, tuning, the cost model, the run ledger, the document style",
    "Project Shironeko/src/shironeko/assistant": "the knowledge assistant: the corpus of published documents and registers, BM25 retrieval and its settings, the training that tunes them on questions the assistant writes itself, the sealed test that gates it, the guardrails on what is sent and what comes back, and answers Claude writes and cites",
    # One set of folder names across scripts/, reports/ and docs/: the script that computed a
    # number, the JSON that holds it and the document that prints it are found the same way.
    "Project Shironeko/scripts": "the pipeline, which runs every stage below in dependency order",
    "Project Shironeko/scripts/data": "fetch, record, verify and keep the raw data: acquisition, manifests, provenance, retention, the evidence folder, the CI fixture",
    "Project Shironeko/scripts/studies": "one script per study of what the data shows",
    "Project Shironeko/scripts/solution": "the model and the work list: build them, run them on somebody's ledger, monitor them",
    "Project Shironeko/scripts/audits": "the hardening behind Audit 01 and the two audits that re-test the project's claims",
    "Project Shironeko/scripts/plans": "the roadmap and plan registers, the trial protocol and the no-partner branch",
    "Project Shironeko/scripts/records": "the chronology and this register, both checked against git, and the check that every committable file opens as its kind",
    "Project Shironeko/scripts/design": "the design stage's registers: requirements, components and decisions, each resolved from the evidence",
    "Project Shironeko/scripts/assistant": "the assistant's register: its corpus indexed, its retrieval trained and gated, its guardrails probed",
    "Project Shironeko/scripts/documents": "one generator per document, so a correction is a re-run rather than an edit",
    "Project Shironeko/docs/topic-choice": "how the problem was chosen",
    "Project Shironeko/docs/studies": "what the data shows",
    "Project Shironeko/docs/solution": "running the model",
    "Project Shironeko/docs/audits": "the audits of the work",
    "Project Shironeko/docs/plans": "what comes next, and what happens without a partner",
    "Project Shironeko/docs/records": "what happened when, and what exists",
    "Project Shironeko/docs/summaries": "the whole project in one place",
    "Project Shironeko/docs/design": "the solution the closed analysis stages hand over to",
    "Project Shironeko/docs/assistant": "asking the record a question",
    "Project Shironeko/reports/b2b7/data": "the JSON from scripts/data: can the raw data be fetched again",
    "Project Shironeko/reports/b2b7/studies": "the JSON from scripts/studies, one per study",
    "Project Shironeko/reports/b2b7/solution": "the JSON from scripts/solution; the work lists beside it are regenerated and ignored",
    "Project Shironeko/reports/b2b7/audits": "the JSON from scripts/audits",
    "Project Shironeko/reports/b2b7/plans": "the registers and gates from scripts/plans",
    "Project Shironeko/reports/b2b7/records": "the chronology, this register, the file check and the run ledger",
    "Project Shironeko/reports/b2b7/design": "the JSON from scripts/design",
    "Project Shironeko/reports/b2b7/assistant": "the JSON from scripts/assistant",
    "Project Shironeko/reports/figures/b2b7/studies": "figures from scripts/studies",
    "Project Shironeko/reports/figures/b2b7/solution": "figures from scripts/solution",
    "Project Shironeko/reports/figures/b2b7/audits": "figures from scripts/audits",
    "Project Shironeko/reports/figures/b2b7/design": "figures from scripts/design",
    "Project Shironeko/tests": "the suite's package marker: library/ tests the package, scripts/ the scripts",
    "Project Shironeko/tests/library": "leakage property tests, data contracts, the real-data fixture, the model, monitoring, tuning, the registers' own contracts",
    "Project Shironeko/tests/scripts": "the decision rules each study fixed before its data, and every document building",
    "Project Shironeko/tests/fixtures": "the committed real-data fixture and its metadata, so CI tests against real rows",
    "Project Shironeko/evidence": "checksums, profiles and licensed extracts: what verifies the raw data without redistributing it",
    "Project Shironeko/evidence/profiles": "a column-level profile per dataset",
    "Project Shironeko/evidence/samples": "small licensed extracts, so a reader can see the shape without the file",
    "Project Shironeko/data/raw/b2b7": "manifests only. The raw data never enters git",
    "Project Shironeko/data/raw/b2b7/us_ap_series": "the discovery record and manifest for the five-year Oklahoma series",
    "Project Shironeko/data/external": "empty by design",
    "Project Shironeko/data/interim": "empty by design: caches are rebuilt, never tracked",
    "Project Shironeko/data/processed": "empty by design",
    "Project Shironeko/models": "the trained model, ignored; reproducible from the pipeline",
}

KINDS = (
    ("Project Shironeko/docs", ".docx", "document"),
    ("Project Shironeko/scripts/documents", ".py", "document generator"),
    ("Project Shironeko/reports", "", "report"),
    # A figure is not a report and has no generated date of its own to state; classifying the
    # two together put every .png on A-6's offender list.
    ("Project Shironeko/reports/figures", "", "figure"),
    ("Project Shironeko/scripts", ".py", "script"),
    ("Project Shironeko/src", ".py", "module"),
    ("Project Shironeko/tests", ".py", "test"),
    ("Project Shironeko/tests/fixtures", "", "fixture"),
    ("Project Shironeko/evidence", "", "evidence"),
    ("Project Shironeko/data", "", "manifest"),
    ("Dependencies", "", "environment"),
    ("Dependencies/tests", ".py", "test"),
    (".github", "", "ci"),
)


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace"
    ).stdout


def tracked() -> list[str]:
    return [p for p in git("ls-files").splitlines() if p.strip()]


def file_dates() -> dict[str, dict[str, Any]]:
    """First and last commit date per path, from one pass over the history, following renames.

    One `git log` rather than two per file: at a hundred and thirty files the per-file form is
    two hundred and sixty subprocesses, and the whole history fits in a single read.

    Renames are followed because on 20 October 2026 every material moved into a folder by kind
    of work. Keyed on the path alone, each of the 130 moved files would have been dated to the
    day it moved -- the sequence would have shown the repository growing by 130 files that day
    and A-10 would have asked for an event to explain them. A rename carries the file's history
    to its new path, which is what `git log --follow` does one file at a time.
    """
    raw = git("log", "--reverse", "--date=short", "--format=@%ad", "--name-status", "-M")
    out: dict[str, dict[str, Any]] = {}
    date = ""
    for line in raw.splitlines():
        if line.startswith("@"):
            date = line[1:].strip()
            continue
        parts = line.rstrip("\n").split("\t")
        if len(parts) < 2:
            continue
        if parts[0].startswith("R") and len(parts) == 3:
            moved = out.pop(parts[1], None)
            if moved is not None:
                out[parts[2]] = moved
            path = parts[2]
        else:
            path = parts[-1]
        d = out.setdefault(path, {"first_seen": date, "last_changed": date, "commits": 0})
        d["last_changed"] = date
        d["commits"] += 1
    return out


def untracked() -> list[str]:
    """Files that exist, are not tracked, and are not ignored either.

    This record inventories the tracked repository, which is the thing anybody else can see --
    so a file created five minutes ago is invisible to it, and that is correct rather than a
    gap. What is worth surfacing is the gap's one dangerous case: something written, left out of
    a commit, and not covered by .gitignore, which looks present to whoever wrote it and absent
    to everyone else.
    """
    return [
        p.strip()
        for p in git("ls-files", "--others", "--exclude-standard").splitlines()
        if p.strip()
    ]


def kind_of(path: str) -> str:
    best = ""
    label = "other"
    for prefix, suffix, name in KINDS:
        if (
            path.startswith(prefix)
            and (not suffix or path.endswith(suffix))
            and len(prefix) >= len(best)
        ):
            best, label = prefix, name
    if path.endswith((".md", ".toml", ".cfg", ".txt")) and label in ("other", "environment"):
        label = "environment" if path.startswith("Dependencies") else "prose"
    return label


def _lines(p: Path) -> list[str]:
    try:
        return p.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []


def links(reports: list[str]) -> dict[str, dict[str, list[str]]]:
    """For each report, which files write it and which read it.

    A filename within three lines of a write call counts as production; anywhere else counts as
    consumption. Crude, and it has to be checked rather than trusted, which is what A-1 does.
    """
    edges = {r: {"produced_by": [], "consumed_by": []} for r in reports}
    # Every stage and every document generator, which since 20 October live in folders by kind
    # of work under scripts/.
    sources = [
        p
        for p in (PROJECT_ROOT / "scripts").rglob("*.py")
        if p.name != "b2b7_pipeline.py"  # the orchestrator names every report; it produces none
    ]
    sources += list((PROJECT_ROOT / "src" / "shironeko").rglob("*.py"))
    # Tests are consumers only. test_monitoring writes a drift.json into a tmp_path, which the
    # window heuristic read as production -- a test can never produce a tracked report.
    consumer_only = list((PROJECT_ROOT / "tests").rglob("*.py"))

    # A stage taking its output path as an argument names no filename in its own source, so that
    # edge lives in the pipeline's STAGE_ARGS. Read it rather than call the report unproduced.
    pipeline = _lines(PROJECT_ROOT / "scripts" / "b2b7_pipeline.py")
    for i, ln in enumerate(pipeline):
        for rep in reports:
            if Path(rep).name not in ln:
                continue
            for j in range(i, max(0, i - 4), -1):
                m = re.search(r'"(b2b7_[a-z_]+)":', pipeline[j])
                if m:
                    stage = next((PROJECT_ROOT / "scripts").rglob(f"{m.group(1)}.py"), None)
                    rel = (
                        str(stage.relative_to(ROOT)).replace("\\", "/")
                        if stage
                        else f"{m.group(1)}.py"
                    )
                    edges[rep]["produced_by"].append(f"{rel} --out")
                    break

    for src in sources + consumer_only:
        lines = _lines(src)
        is_consumer_only = src in consumer_only
        rel = str(src.relative_to(ROOT)).replace("\\", "/")
        for rep in reports:
            name = Path(rep).name
            hits = [i for i, ln in enumerate(lines) if f'"{name}"' in ln or f"/{name}" in ln]
            if not hits:
                continue
            window = not is_consumer_only and any(
                WRITE_CALL.search(chr(10).join(lines[max(0, i - 3) : i + 4])) for i in hits
            )
            # A path named once, as a constant -- OUT = REPORTS / ... / "simulation.json" -- and
            # written far below through it: the window above misses that, and on 25 October
            # called the simulation's, the file check's and the assistant's registers unwritten.
            if not window and not is_consumer_only:
                held = {
                    m.group(1)
                    for i in hits
                    if (m := re.match(r"\s*([A-Z][A-Z0-9_]*)\s*=", lines[i]))
                }
                window = any(
                    re.search(rf"\b{v}\.(write_text|open\()", ln)
                    or re.search(rf"json\.dump\([^)]*\b{v}\b", ln)
                    for v in held
                    for ln in lines
                )
            (edges[rep]["produced_by"] if window else edges[rep]["consumed_by"]).append(rel)
    return edges


def audit(
    materials: list[dict[str, Any]], edges: dict[str, dict[str, list[str]]]
) -> list[dict[str, Any]]:
    """Whether the materials still form a connected whole."""
    by_kind = defaultdict(list)
    for m in materials:
        by_kind[m["kind"]].append(m)
    reports = [m for m in materials if m["kind"] == "report"]
    docs = {Path(m["path"]).stem for m in by_kind["document"]}
    gens = {Path(m["path"]).stem.replace("build_", "") for m in by_kind["document generator"]}

    checks: list[dict[str, Any]] = []

    def add(ref: str, what: str, bad: list[str], note: str = "") -> None:
        checks.append(
            {
                "ref": ref,
                "what": what,
                "verdict": "PASS" if not bad else "FINDING",
                "offenders": bad[:12],
                "n_offenders": len(bad),
                "note": note,
            }
        )

    add(
        "A-1",
        "every report has exactly one file that writes it",
        [
            m["path"]
            for m in reports
            if len(edges[m["path"]]["produced_by"]) != 1
            and Path(m["path"]).name != "runs.jsonl"
            and Path(m["path"]).name not in FROZEN
        ],
        "runs.jsonl is exempt: the run ledger is appended to by every stage through shironeko.runs. "
        + "Kept as written, by nothing now: "
        + "; ".join(f"{k}, {v}" for k, v in FROZEN.items()),
    )
    add(
        "A-2",
        "every report is read by a document, a script or a test",
        [m["path"] for m in reports if not edges[m["path"]]["consumed_by"]],
        "a report nothing reads is a measurement nobody acts on",
    )
    add(
        "A-3",
        "every document has a generator and every generator has a document",
        sorted(
            {f"generator with no document: {g}" for g in gens - {d.lower() for d in _norm(docs)}}
            | {f"document with no generator: {d}" for d in _norm(docs) if d.lower() not in gens}
        ),
        "a document whose generator is gone cannot be corrected by re-running anything",
    )
    add(
        "A-4",
        "every report a generator reads exists on disk",
        [
            f"{Path(g['path']).name} -> {name}"
            for g in by_kind["document generator"]
            for name in _reads(ROOT / g["path"])
            if not any(
                any(base.rglob(name))
                for base in (OUT, PROJECT_ROOT / "evidence", PROJECT_ROOT / "tests" / "fixtures")
            )
        ],
    )
    add(
        "A-5",
        "every tracked material is dated from git history",
        [m["path"] for m in materials if not m["first_seen"]],
    )
    add(
        "A-6",
        "every report states the date it was generated",
        [
            m["path"]
            for m in reports
            if Path(m["path"]).name not in GENERATED_EXEMPT and not m.get("generated")
        ],
        "a report with no generated date cannot be told apart from a stale copy of itself",
    )
    add(
        "A-7",
        "no tracked material holds raw data or exceeds 2 MB",
        [f"{m['path']} ({m['bytes'] / 1e6:.1f} MB)" for m in materials if m["bytes"] > 2_000_000],
    )
    narrative = sorted(
        g["path"]
        for g in by_kind["document generator"]
        if not _reads(ROOT / g["path"])
        and "brainstorm" not in g["path"]
        and "analysis" not in g["path"]
    )
    add(
        "A-8",
        "every document is generated from a report, bar the two written before the registers existed",
        narrative,
        "Brainstorm 01 and Analysis 01 predate the generate-from-JSON rule and carry no figures; "
        "any third one would be prose asserting numbers nothing checks",
    )
    add(
        "A-9",
        "nothing exists that is neither tracked nor ignored",
        untracked(),
        "a file left out of a commit and not covered by .gitignore looks present to whoever "
        "wrote it and absent to everyone else. Expect findings here mid-session; the check is "
        "for what survives to a commit",
    )

    # A-10 cross-checks the two registers against each other, which neither can do alone.
    # Timeline 01 already refuses a date git cannot evidence, but that only asks whether the
    # date exists in history -- not whether the event belongs to it. Phase A4's event sat on
    # 3 October while its commit and all seven of its materials landed on the 4th, and the
    # guard passed because the 3rd has commits of its own, from phase A2. The hole was visible
    # only as a dash in a table, which is not a place defects get found.
    event_days = {e["date"] for e in _json(OUT / "records" / "timeline.json").get("events", [])}
    grew = {m["first_seen"] for m in materials if m["first_seen"]}
    add(
        "A-10",
        "every day the repository grew has at least one event in the chronology",
        sorted(
            f"{d}: {sum(1 for m in materials if m['first_seen'] == d)} materials, no event"
            for d in grew - event_days
        ),
        "a day that produced materials and no event means the chronology has a hole, or an "
        "event is dated to a day it did not happen on",
    )
    return checks


def _norm(stems: set[str]) -> list[str]:
    """Document file stems are long titles; reduce to the slug a generator would carry."""
    out = []
    for s in stems:
        head = s.split("-")[0:2]
        out.append("_".join(x.lower() for x in head))
    return out


def _json(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _raw_bytes() -> int:
    """The raw data's size as the evidence stage last verified it."""
    return int(_json(PROJECT_ROOT / "evidence" / "verification.json").get("raw_bytes_total") or 0)


def _model_bytes() -> int:
    return sum(p.stat().st_size for p in (PROJECT_ROOT / "models").glob("*.joblib"))


def _reads(p: Path) -> list[str]:
    # A report is named bare inside a path expression -- OUT / "<kind>" / "<name>.json" -- or
    # with its folder when it is handed to a loader, as in rd("<kind>/<name>.json"). Both read.
    return sorted(set(re.findall(r'"(?:[a-z-]+/)?([a-z_0-9]+\.json)"', "\n".join(_lines(p)))))


def main() -> None:
    t0 = time.time()
    dates = file_dates()
    paths = tracked()

    materials = []
    for rel in paths:
        p = ROOT / rel
        d = dates.get(rel, {})
        m = {
            "path": rel,
            "folder": str(Path(rel).parent).replace("\\", "/"),
            "kind": kind_of(rel),
            "bytes": p.stat().st_size if p.exists() else 0,
            "first_seen": d.get("first_seen", ""),
            "last_changed": d.get("last_changed", ""),
            "commits": d.get("commits", 0),
        }
        if m["kind"] == "report" and p.suffix == ".json":
            try:
                m["generated"] = json.loads(p.read_text(encoding="utf-8")).get("generated")
            except (OSError, ValueError, AttributeError):
                m["generated"] = None
        materials.append(m)

    materials.sort(key=lambda m: (m["first_seen"], m["kind"], m["path"]))
    reports = [m["path"] for m in materials if m["kind"] == "report"]
    edges = links(reports)
    for m in materials:
        if m["kind"] == "report":
            m |= edges[m["path"]]

    # Compacted: one row per day the repository grew, which is the project's real build sequence.
    seq = []
    for day in sorted({m["first_seen"] for m in materials if m["first_seen"]}):
        same = [m for m in materials if m["first_seen"] == day]
        kinds = defaultdict(int)
        for m in same:
            kinds[m["kind"]] += 1
        seq.append(
            {
                "date": day,
                "materials_added": len(same),
                "by_kind": dict(sorted(kinds.items(), key=lambda kv: -kv[1])),
                "notable": [
                    Path(m["path"]).name
                    for m in same
                    if m["kind"] in ("document", "report", "module")
                ][:8],
            }
        )

    folders = []
    for folder in sorted({m["folder"] for m in materials}):
        same = [m for m in materials if m["folder"] == folder]
        folders.append(
            {
                "folder": folder,
                "tracked_files": len(same),
                "bytes": sum(m["bytes"] for m in same),
                "first_seen": min(m["first_seen"] for m in same if m["first_seen"]),
                "what_it_holds": FOLDERS.get(folder, ""),
            }
        )

    checks = audit(materials, edges)
    doc = {
        "what": "every tracked material in the repository, in the order it appeared, audited for whether it still forms a connected whole",
        "why": (
            "Timeline 01 records what happened; this records what exists. The audit is the point: "
            "a report nothing reads, a generator whose source has been renamed, a document that "
            "can no longer be regenerated -- none of it fails a test, because each file is "
            "individually valid."
        ),
        "generated": TODAY,
        "counts": {
            "tracked_materials": len(materials),
            "folders": len(folders),
            "bytes_tracked": sum(m["bytes"] for m in materials),
            "raw_bytes": _raw_bytes(),
            "days_the_repository_grew": len(seq),
            "first_day": seq[0]["date"] if seq else None,
            "last_day": seq[-1]["date"] if seq else None,
            "by_kind": dict(
                sorted(
                    (
                        (k, sum(1 for m in materials if m["kind"] == k))
                        for k in {m["kind"] for m in materials}
                    ),
                    key=lambda kv: -kv[1],
                )
            ),
            "findings": sum(1 for c in checks if c["verdict"] == "FINDING"),
            "checks": len(checks),
        },
        # Measured, not typed: both figures were once written here by hand, and were found on
        # 23 October 2026 to have gone stale -- 990 MB of raw data that had become 2.70 GB, and a
        # 1.7 MB model that was 2.3 MB on disk.
        "untracked_by_design": {
            "data": f"{_raw_bytes() / 1e9:.2f} GB of raw data, never in git. Verified by checksum through evidence/, not redistributed",
            "models": f"{_model_bytes() / 1e6:.1f} MB of trained model, reproducible from the pipeline",
            "interim": "caches, rebuilt on demand",
        },
        "sequence": seq,
        "folders": folders,
        "audit": checks,
        "materials": materials,
        "runtime_s": round(time.time() - t0, 1),
    }
    path = OUT / "records" / "record.json"
    path.write_text(json.dumps(doc, indent=2), encoding="utf-8")

    c = doc["counts"]
    print(
        f"{c['tracked_materials']} materials in {c['folders']} folders, {c['bytes_tracked'] / 1e6:.1f} MB tracked"
    )
    print(f"grew on {c['days_the_repository_grew']} days, {c['first_day']} to {c['last_day']}")
    print("  " + "  ".join(f"{k}:{v}" for k, v in c["by_kind"].items()))
    for ch in checks:
        flag = "PASS " if ch["verdict"] == "PASS" else "FIND "
        print(f"{ch['ref']}  {flag} {ch['what']}")
        if ch["verdict"] == "FINDING":
            for o in ch["offenders"]:
                print(f"         - {o}")
    print(f"audit: {c['checks'] - c['findings']}/{c['checks']} pass")
    print(f"wrote {path} in {doc['runtime_s']}s")
    log_run("record", {"materials": c["tracked_materials"], "findings": c["findings"]})


if __name__ == "__main__":
    main()
