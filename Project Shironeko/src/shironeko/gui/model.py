"""What the window shows, worked out without a window -- so all of it is tested without a display.

Every action goes through the function the command line calls: a cycle through
shironeko.cycle.run_cycle, a mapping template through export_columns and write_mapping_template,
a store through CycleStore, a question through the assistant, the project's standing through
shironeko.progress. The window decides nothing the tool does not already decide.

Nothing here opens a network connection. The assistant reaches Claude only when it is asked to
and a key is set, and its library is imported only when a question is asked.

Phases D3 and D4 added what the friendlier window shows: the readers' preview of any supported
file, the adapter's suggestions as suggestions, the mapping the team confirmed, the run report as
cards, the store's lock, the trial's held invoices and its contact log, the navigator's routes and
the chat's turns. Each calls the logic and shapes its answer; none decides anything the logic does
not.

Phase E9 (step 57) hands the charts what they draw: the list's own rows for the map of where its
work lies, every sealed cycle's report for the trend, the registers that hold the public evidence,
and a computed answer's table. Each is read as it was written; none is summed or counted here.

Step 63 hands on the follow-ups the cycle writes beside its list -- the invoices to remind before
they fall due and the statutory sums the overdue ones carry -- read from the file as it was
written, with what they add up to as the sealed record keeps it.
"""

from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from shironeko.docstyle import pct
from shironeko.gui import actions, theme
from shironeko.paths import PROJECT_ROOT

DOCS = PROJECT_ROOT / "docs"
# The list's columns the window's table shows, in order, with their headings. The full list --
# every column, formula-safe -- is the workbook the cycle writes, a click away.
LIST_VIEW = (
    ("rank", "Rank"),
    ("invoice_id", "Invoice"),
    ("customer_id", "Payer"),
    ("amount", "Amount"),
    ("due_dt", "Due"),
    ("p_late", "Late"),
    ("expected_late_value", "Late value"),
    ("segment", "Segment"),
    ("action", "Action"),
    ("reason", "Why"),
)
# The trial's arm, shown beside the list when a trial is on: a held invoice is marked held (FL-21).
TRIAL_COLUMN = ("arm", "Trial")
ARM_WORDS = {
    "hold": "Held: do not contact",
    "contact": "Contact",
    "held-out payer": "Payer held out",
}
# The follow-ups' columns the window's table shows (step 63), in order, with their headings; the
# file the cycle wrote -- every column, the basis of each row in full -- is a click away.
FOLLOWUP_VIEW = (
    ("follow_up", "Follow-up"),
    ("invoice_id", "Invoice"),
    ("customer_id", "Payer"),
    ("outstanding", "Owed"),
    ("due_dt", "Due"),
    ("remind_on", "Remind on"),
    ("days_overdue", "Days late"),
    ("statutory_fixed_sum", "Fixed sum"),
    ("statutory_interest", "Interest"),
    ("statutory_total", "Statutory total"),
    ("p_late", "Late"),
)
# Each follow-up the cycle writes, in a word or two for the table; a held one says so (FL-21).
FOLLOWUP_WORDS = {
    "remind before due": "Remind",
    "overdue: statutory sum": "Statutory sum",
    "overdue: no sum worked out": "No sum",
    "held by the trial": "Held: do not contact",
    "in dispute": "In dispute",
}
ROWS_SHOWN = 500
# where a store goes unless the team chooses: outside the repository, which refuses to hold one
DEFAULT_STORE = Path.home() / "Shironeko store"


# ---------------------------------------------------------------------- the project
def project_status() -> dict[str, Any]:
    """Where the project stands, measured from the repository as shironeko.progress measures it."""
    from shironeko import progress

    steps = progress.step_status()
    return {
        "measured": progress.summary().get("measured"),
        "steps": len(steps),
        "steps_done": sum(v["status"] == "done" for v in steps.values()),
        "steps_retired": sum(bool(v.get("retired")) for v in steps.values()),
        "stages": [{"stage": s["stage"], "status": s["status"]} for s in progress.stage_status()],
        "open": [
            {
                "step": k,
                "phase": v["phase"],
                "why": v.get("blocked") or v.get("deferred") or "; ".join(v.get("unmet", [])),
            }
            for k, v in sorted(steps.items())
            if v["status"] != "done"
        ],
    }


def documents() -> list[dict[str, str]]:
    """Every published document: its folder, its short name, its title and where it is."""
    out = []
    for p in sorted(DOCS.rglob("*.docx")):
        parts = p.stem.split("-")
        out.append(
            {
                "kind": p.parent.name,
                "name": " ".join(parts[:2]),
                "title": " ".join(parts[2:]),
                "path": str(p),
            }
        )
    return out


def open_path(path: Path | str) -> None:
    """Open a file or a folder with this machine's own program for it. Nothing is uploaded."""
    p = str(path)
    if sys.platform.startswith("win"):
        os.startfile(p)  # noqa: S606 -- a local file, opened by its own application
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", p])


# ---------------------------------------------------------------------- a cycle
def write_template(export: Path | str, out: Path | str) -> Path:
    """A mapping template from the export's headers: exactly what `cycle template` writes."""
    from shironeko.cycle import export_columns
    from shironeko.data.ledger_adapter import write_mapping_template

    return write_mapping_template(export_columns(export), out)


@dataclass
class CycleResult:
    """One cycle as the window shows it: the report as the command writes it, and the list."""

    status: str  # 'list written', 'refused', 'cannot train yet', 'already run'
    cycle_id: str
    text: str
    cannot_answer: str
    rows: pd.DataFrame | None
    list_rows: int
    folder: Path
    files: list[Path] = field(default_factory=list)
    report: dict[str, Any] = field(default_factory=dict)  # the run report as written: the cards'
    # every row on the list, as the map of where its work lies draws them: one mark each (V-4)
    points: list[dict[str, Any]] = field(default_factory=list)
    # the follow-ups written beside the list (step 63), as written, and the sums the record keeps
    followups: pd.DataFrame | None = None
    followup_summary: dict[str, Any] | None = None

    @property
    def followups_file(self) -> Path | None:
        """The follow-ups to open, if the cycle wrote them."""
        return next((f for f in self.files if f.name == "followups.csv"), None)

    @property
    def workbook(self) -> Path | None:
        """The list to open: the workbook if one was written, else the CSV."""
        for suffix in (".xlsx", ".csv"):
            hit = next((f for f in self.files if f.suffix == suffix), None)
            if hit is not None:
                return hit
        return None


def run(
    export: Path | str,
    mapping: Path | str | None,
    store_dir: Path | str,
    *,
    as_of: str | None = None,
    trial_top_k: int | None = None,
    net_terms: float | None = None,
    **choices: Any,
) -> CycleResult:
    """One cycle, through the same run_cycle the command line calls. ``choices`` are the readers':
    the date order, grouped lines, joined ids, the sheet, the archive's member, the table."""
    from shironeko.cycle import run_cycle
    from shironeko.cycles import CycleStore

    report = run_cycle(
        export,
        mapping or None,
        store_dir,
        as_of=as_of or None,
        trial_top_k=trial_top_k,
        net_terms_default=net_terms,
        **choices,
    )
    store = CycleStore(store_dir)
    folder = store.outputs_dir(report.cycle_id)
    held = (
        store.list_of(report.cycle_id) if report.status in ("list written", "already run") else None
    )
    followups, summary = _followups(store, folder, report)
    return CycleResult(
        report.status,
        report.cycle_id,
        report.text(),
        report.cannot_answer,
        _view(held),
        report.rows,
        folder,
        [folder / name for name in report.list_files],
        report.to_dict(),
        _points(held),
        followups,
        summary,
    )


def _followups(store: Any, folder: Path, report: Any) -> tuple[pd.DataFrame | None, dict | None]:
    """The follow-ups beside a cycle's list as they were written, the first ROWS_SHOWN of them,
    and what the cycle's sealed record says they add up to -- None for a cycle that wrote none."""
    from shironeko.followups import FILE, read_followups

    if FILE not in report.list_files:
        return None, None
    rows = read_followups(folder / FILE)
    try:
        summary = store.record_of(report.cycle_id).get("followups")
    except (OSError, ValueError):
        summary = None
    return (rows.head(ROWS_SHOWN) if rows is not None else None), summary


def followup_line(summary: dict[str, Any] | None) -> str:
    """What a cycle's follow-ups add up to, in a line: each figure the sealed record's own."""
    if not summary:
        return (
            "No follow-ups were written with this list: the cycle wrote no files, or it ran "
            "before they were added."
        )
    parts = [
        f"{summary['to_remind']:,} to remind before they fall due, "
        f"{summary['remind_within_days']} days ahead",
        f"{summary['overdue_with_a_sum']:,} overdue with a statutory sum: "
        f"£{summary['fixed_sums']:,.2f} in fixed sums and £{summary['interest']:,.2f} in interest, "
        "if the contract is under UK law and sets no other remedy",
    ]
    for key, words in (
        ("overdue_without_a_sum", "overdue with none worked out"),
        ("held_by_the_trial", "held by the trial"),
        ("in_dispute", "in dispute"),
    ):
        if summary.get(key):
            parts.append(f"{summary[key]:,} {words}")
    return " · ".join(parts)


# the list's columns the map of its work draws (V-4): a row's place, its amount and its chances
POINT_COLUMNS = ("rank", "amount", "p_late", "expected_late_value")


def _points(worklist: pd.DataFrame | None) -> list[dict[str, Any]]:
    """Every row of the list as the map draws it -- its own figures, one mark each, none summed."""
    if worklist is None:
        return []
    cols = [c for c in POINT_COLUMNS if c in worklist.columns]
    return [
        {c: (None if pd.isna(v) else float(v) if c != "rank" else int(v)) for c, v in r.items()}
        for r in worklist[cols].to_dict("records")
    ]


def _view(worklist: pd.DataFrame | None) -> pd.DataFrame | None:
    if worklist is None:
        return None
    cols = [c for c, _ in (*LIST_VIEW, TRIAL_COLUMN) if c in worklist.columns]
    return worklist[cols].head(ROWS_SHOWN).copy()


def cell(column: str, value: Any) -> str:
    """A list value as the table prints it: the likelihood as a share, money with separators."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    if column == "p_late":
        return pct(float(value))
    if column in (
        "amount",
        "expected_late_value",
        "outstanding",
        "statutory_fixed_sum",
        "statutory_interest",
        "statutory_total",
    ):
        return f"{float(value):,.2f}"
    if column == "days_overdue":
        return f"{int(float(value)):,}"
    if column == "follow_up":
        return FOLLOWUP_WORDS.get(str(value), str(value))
    if column == "due_dt":
        return str(pd.Timestamp(value).date())
    if column == "arm":
        return ARM_WORDS.get(str(value), str(value))
    return str(value)


# ---------------------------------------------------------------------- the store
def local_time(stamp: str) -> str:
    """A stamp the store keeps in UTC, as this machine's clock reads it, to the minute: the team
    lead reads local time. Anything that is not a timestamp comes back as it was."""
    try:
        return datetime.fromisoformat(stamp).astimezone().strftime("%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return stamp or ""


def store_summary(store_dir: Path | str) -> dict[str, Any] | None:
    """Where a store is, how large, and every cycle it has sealed, newest first -- or None for
    a folder that holds no store. Looking does not make one: opening a CycleStore would."""
    from shironeko.cycles import STORE_FILE, CycleStore

    if not (Path(store_dir).expanduser() / STORE_FILE).exists():
        return None
    store = CycleStore(store_dir)
    sealed = [
        {
            "cycle": r["cycle_id"],
            "as_of": r.get("as_of", ""),
            "export": r.get("ledger_name", ""),
            "rows": r.get("list_rows", 0),
            "decision": (r.get("decision") or {}).get("action", ""),
            "sealed_at": local_time(r.get("sealed_at", "")),
        }
        for r in reversed(store.cycles())
    ]
    return {**store.describe(), "sealed": sealed}


# ---------------------------------------------------------------------- the record
_ASSISTANT: Any = None


def claude_available() -> bool:
    """Whether Claude can be asked: a key in the environment and the package to use it."""
    from shironeko.assistant.rag import claude_configured

    return claude_configured()


def ask(question: str, *, use_claude: bool = False) -> dict[str, Any]:
    """A question to the record, through the assistant and its guardrails, as the command asks it:
    its own answer from the passages, or Claude's when asked and a key is set."""
    global _ASSISTANT
    from shironeko.assistant import Assistant

    if _ASSISTANT is None:
        _ASSISTANT = Assistant()
    answer = _ASSISTANT.answer(question, use_claude=use_claude)
    return {
        "text": answer.render(),
        "mode": answer.mode,
        "declined": bool(answer.extracted and answer.extracted.get("declined")),
        "sources": [
            {"title": s.title, "source": s.source, "path": str(PROJECT_ROOT / s.source)}
            for s in answer.sources
        ],
    }


# ---------------------------------------------------------------------- phases D3 and D4
#
# Each function below calls the logic and shapes its result for a screen; none decides anything the
# logic does not (R-38). The readers read, the adapter maps, the cycle runs, the store keeps, the
# navigator routes and the chat answers -- the window only shows what they return.


def file_types() -> list[dict[str, Any]]:
    """Every type the window reads, and for each one it cannot, what to export instead (C-16)."""
    from shironeko.data import readers

    out = []
    for t in readers.FILE_TYPES:
        ok, why = readers.supported("ledger" + t["extensions"][0])
        out.append(
            {
                "type": t["type"],
                "extensions": " ".join(t["extensions"]),
                "read": ok,
                "why": "" if ok else why,
            }
        )
    return out


def picker_types() -> list[tuple[str, str]]:
    """What the file picker offers: every type the readers read, then everything."""
    exts = sorted({e for t in file_types() if t["read"] for e in t["extensions"].split()})
    return [("Invoice data", " ".join(f"*{e}" for e in exts)), ("All files", "*.*")]


@dataclass
class Preview:
    """The first rows of invoice data as the cycle would read them, and what was found."""

    source: str
    kind: str
    columns: list[str]
    rows: list[list[str]]
    notes: list[str]
    needs: dict[str, Any]
    sheets: list[str]
    sheet: str | None
    header_row: int
    open_only: bool


def _preview(reading: Any) -> Preview:
    f = reading.frame.head(20)
    rows = [["" if pd.isna(v) else str(v) for v in r] for r in f.itertuples(index=False)]
    return Preview(
        reading.source,
        reading.kind,
        [str(c) for c in f.columns],
        rows,
        reading.notes(),
        dict(reading.needs),
        list(reading.sheets),
        reading.sheet,
        reading.header_row,
        reading.open_only,
    )


def export_preview(path: Path | str, **choices: Any) -> Preview:
    """The export's first rows, read by export_head: the reading the template and the cycle use."""
    from shironeko.cycle import export_head

    return _preview(export_head(path, rows=20, **choices))


def paste_preview(text: str, **choices: Any) -> Preview:
    """Rows pasted from a spreadsheet, read as the readers read a tab-separated file."""
    from shironeko.data.readers import read_pasted

    return _preview(read_pasted(text, **choices))


def save_pasted(text: str, store_dir: Path | str) -> Path:
    """Pasted rows kept as a CSV in the store's inputs folder, so a cycle can run on them and the
    store can refuse them a second time like any export."""
    import hashlib

    from shironeko.data.readers import read_pasted

    frame = read_pasted(text).frame
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]
    folder = Path(store_dir).expanduser() / "inputs"
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f"pasted-{digest}.csv"
    frame.to_csv(out, index=False)
    return out


def canonical_fields() -> list[dict[str, Any]]:
    """What each column can mean, as the schema says it."""
    from shironeko.data.ledger_schema import CANONICAL, derivable_names, required_names

    req, der = set(required_names()), set(derivable_names())
    return [
        {"name": f.name, "what": f.what, "required": f.name in req, "derivable": f.name in der}
        for f in CANONICAL
    ]


def suggested_mapping(columns: list[str]) -> list[dict[str, Any]]:
    """Each column with the adapter's own suggestion, if it has one -- shown as a suggestion,
    never applied unseen (FL-31)."""
    from shironeko.data.ledger_adapter import suggest_mapping

    sugg = suggest_mapping(list(columns))
    fields = {f["name"]: f for f in canonical_fields()}
    return [
        {
            "column": c,
            "suggested": sugg.get(c),
            "meaning": fields[sugg[c]]["what"] if c in sugg else "",
            "required": bool(c in sugg and fields[sugg[c]]["required"]),
        }
        for c in columns
    ]


def missing_required(choices: dict[str, str | None]) -> list[str]:
    """The required fields no column has been matched to yet."""
    from shironeko.data.ledger_schema import required_names

    chosen = {v for v in choices.values() if v}
    return [r for r in required_names() if r not in chosen]


def unconfirmed(choices: dict[str, str | None], confirmed: set[str]) -> list[str]:
    """The columns that still hold only a suggestion: a cycle waits for each to be confirmed or
    changed (FL-31)."""
    return [c for c, v in choices.items() if v and c not in confirmed]


def save_mapping(choices: dict[str, str | None], columns: list[str], path: Path | str) -> Path:
    """The mapping the team chose, written by write_mapping_template with their choices in place of
    its suggestions -- the file the command reads, and load_ledger loads with."""
    import json

    from shironeko.data.ledger_adapter import write_mapping_template

    Path(path).parent.mkdir(parents=True, exist_ok=True)
    out = write_mapping_template(list(columns), path)
    doc = json.loads(out.read_text(encoding="utf-8"))
    doc["mapping"] = {c: (choices.get(c) or None) for c in columns}
    out.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    return out


def read_mapping(path: Path | str) -> dict[str, str]:
    """A mapping file, read by the function the cycle reads it with."""
    from shironeko.cycle import _read_mapping

    return _read_mapping(Path(path))[0]


def store_lock(store_dir: Path | str) -> dict[str, Any] | None:
    """Who holds the store, and since when, without making a store where there is none (FL-19)."""
    from shironeko.cycles import STORE_FILE, CycleStore

    if not store_dir or not (Path(store_dir).expanduser() / STORE_FILE).exists():
        return None
    return CycleStore(store_dir).lock_holder()


def cycle_report(store_dir: Path | str, cycle_id: str) -> dict[str, Any] | None:
    """A sealed cycle's run report as it was written beside its list -- or, once the store's
    retention has removed the outputs, the fields its sealed record keeps. Never makes a store."""
    import json

    from shironeko.cycles import STORE_FILE, CycleStore

    root = Path(store_dir).expanduser()
    if not (root / STORE_FILE).exists():
        return None
    written = root / "outputs" / cycle_id / "run_report.json"
    if written.exists():
        return json.loads(written.read_text(encoding="utf-8"))
    try:
        rec = CycleStore(store_dir).record_of(cycle_id)
    except OSError:
        return None
    return {
        "cycle_id": cycle_id,
        "status": "list written",
        "rows": rec.get("list_rows", 0),
        "as_of": rec.get("as_of"),
        "decision": rec.get("decision"),
    }


def past_reports(store_dir: Path | str) -> list[dict[str, Any]]:
    """Every sealed cycle's run report, oldest first, each as it was written -- the trend the
    Past cycles place and the home screen draw. Never makes a store."""
    summary = store_summary(store_dir) if store_dir else None
    if not summary:
        return []
    out = [cycle_report(store_dir, c["cycle"]) for c in reversed(summary["sealed"])]
    return [r for r in out if r]


def public_evidence() -> dict[str, Any]:
    """The registers that measured the public evidence, as they were written: the ranking on every
    public ledger held (Feasibility 04), and how a model ages over the long and five-year Oklahoma
    series (OKSeries 02, the drift study). A register that is not here is None."""
    import json

    from shironeko.paths import REPORTS

    folder = REPORTS / "b2b7" / "studies"
    out: dict[str, Any] = {}
    for name in ("public_ledgers", "long_series", "drift"):
        try:
            out[name] = json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            out[name] = None
    return out


def last_cycle(store_dir: Path | str) -> dict[str, Any] | None:
    """The newest sealed cycle, for the home screen's card: store_summary's own row of it."""
    summary = store_summary(store_dir) if store_dir else None
    return summary["sealed"][0] if summary and summary["sealed"] else None


# The run report's fields the cards show, in order, with their labels.
CARD_FIELDS = (
    ("status", "This cycle"),
    ("rows", "On the list"),
    ("as_of", "Scored as of"),
    ("decision", "The model"),
    ("edge_over_size", "Late invoices in the top fifth"),
    ("trial", "The trial"),
    ("largest_invoices", "The largest invoices"),
)


def summary_cards(report: dict[str, Any]) -> list[dict[str, Any]]:
    """The run report as cards: each the value of one of its fields, formatted and never computed
    from the list (R-36, FL-35). A share's card carries the share for its ring."""
    cards = []
    for name, label in CARD_FIELDS:
        v = report.get(name)
        if v in (None, "", {}, []):
            continue
        card: dict[str, Any] = {"field": name, "label": label, "share": None, "note": ""}
        if name == "status":
            card["value"] = str(v).capitalize()
        elif name == "rows":
            card["value"] = f"{int(v):,} invoices"
        elif name == "as_of":
            card["value"] = str(v)
        elif name == "decision":
            card["value"] = str(v.get("action", "")).capitalize()
            card["note"] = "; ".join(v.get("reasons", [])[:1])
        elif name == "edge_over_size":
            if not v.get("measured"):
                card |= {"value": "Not measured yet", "note": str(v.get("why", ""))}
            else:
                card |= {
                    "value": pct(float(v["late_found_model"]), 1),
                    "share": float(v["late_found_model"]),
                    "note": f"sorting by size finds {pct(float(v['late_found_size']), 1)}",
                }
        elif name == "trial":
            card["value"] = f"{int(v.get('hold', 0)):,} held"
            card["note"] = f"{int(v.get('contact', 0)):,} to contact"
        elif name == "largest_invoices":
            top = v[0]
            card["value"] = f"{float(top.get('amount', 0)):,.2f}"
            card["note"] = f"the largest, {top.get('invoice_id', '')}; {len(v)} listed"
        cards.append(card)
    return cards


def log_contact(
    store_dir: Path | str,
    cycle_id: str,
    invoice_id: str,
    event: str,
    *,
    on: str | None = None,
    collector: str = "",
) -> Path:
    """One contact with a payer, appended to the cycle's contact log in the form the trial's
    analysis reads (read_contact_log). Only an invoice on that cycle's list can be logged."""
    import csv
    from datetime import date

    from shironeko.cycles import CycleStore
    from shironeko.measure import CONTACT_EVENTS, CONTACT_LOG_COLUMNS

    event = event.strip().lower().replace(" ", "_")
    if event not in CONTACT_EVENTS:
        raise ValueError(
            f"'{event}' is not one of the contacts the trial counts: {', '.join(CONTACT_EVENTS)}"
        )
    store = CycleStore(store_dir)
    lst = store.list_of(cycle_id)
    if lst is None or str(invoice_id) not in set(lst.invoice_id.astype(str)):
        raise ValueError(
            f"invoice {invoice_id} is not on cycle {cycle_id}'s list, so a contact about it "
            "cannot be counted"
        )
    row = lst[lst.invoice_id.astype(str) == str(invoice_id)].iloc[0]
    out = store.root / "contacts" / f"{cycle_id}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    new = not out.exists()
    with out.open("a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow([*CONTACT_LOG_COLUMNS, "collector"])
        w.writerow(
            [
                str(invoice_id),
                str(row["customer_id"]),
                on or date.today().isoformat(),
                event,
                str(row["arm"]) if "arm" in lst.columns and pd.notna(row["arm"]) else "",
                cycle_id,
                collector,
            ]
        )
    return out


# Where each of the navigator's actions lives in the window: every one has a place (FL-48).
ACTION_PLACE = actions.PLACE


def route(action: str | None, slots: dict[str, str] | None = None, **extra: Any) -> dict[str, Any]:
    """A route as the window takes it: the place, the step and the control it reaches there (the
    window's own table, shironeko.gui.actions), the slots, and whether its action writes."""
    from shironeko.assistant.navigation import BY_ID, WRITES

    a = BY_ID.get(action) if action else None
    return {
        "action": action,
        "slots": dict(slots or {}),
        "place": actions.place_of(action),
        "step": actions.STEP.get(action or ""),
        "on_result": action in actions.ON_RESULT,
        "control": actions.CONTROL.get(action or ""),
        "writes": bool(a and a.kind in WRITES),
        "says": a.describes if a else "",
        "why": extra.get("why", ""),
        "nearest": [BY_ID[x].describes for x in extra.get("nearest", []) if x in BY_ID],
    }


def find(request: str) -> dict[str, Any]:
    """The Find box: the navigator's route for a request in plain words -- never run (D-17). It
    asks the navigator directly: a request typed there is only ever taken somewhere in the window,
    the gate left that skill to the navigator's own rules, and the box answers on the window's own
    thread, so it must not wait for the record to load (FL-80)."""
    from shironeko.assistant.navigate import route as navigate

    nav = navigate(request)
    return route(nav.route.action, nav.route.slots, why=nav.why, nearest=list(nav.nearest))


# What the chat's badge says answered: one part of the chat for each (C-14).
PART_LABELS = {
    "screened": "kept on this machine",
    "navigator": "the navigator",
    "row": "the invoice's own row",
    "query": "a query on the ledger, run here",
    "worklist": "the last cycle's list",
    "explain": "the last cycle's list, as the predictor wrote it",
    "followups": "the follow-ups beside the last list",
    "record": "the project's record",
    "decline": "nothing here could answer",
}


def conversation(
    store_dir: Path | str | None = None,
    export: Path | str | None = None,
    mapping: Path | str | None = None,
    **choices: Any,
) -> Any:
    """A new conversation with the one assistant (C-20), answering from the invoices loaded -- a
    file as the cycle reads it -- with the store's last list and its follow-ups beside it; or from
    the project's record, and the store's last list if a store is named. Made at once: what the
    assistant reads, it reads on its first turn."""
    from shironeko.assistant.chat import load_file
    from shironeko.assistant.one import Assistant

    if export is None:
        return Assistant(None, store=store_dir)
    terms = choices.pop("net_terms_default", None)
    cols = read_mapping(mapping) if mapping else {}
    return Assistant(
        load_file(export, cols, net_terms_default=terms, store_dir=store_dir, **choices),
        store=store_dir,
    )


def warm_assistant() -> None:
    """Start reading what the one assistant's first turn needs -- the record's index -- on a thread
    of its own, so the first answer does not wait for it. Asked for when the chat is first shown;
    a first turn that comes sooner waits for the same reading rather than starting another."""
    import threading

    from shironeko.assistant.one import OneIndex

    threading.Thread(target=OneIndex.shared, name="assistant-warm", daemon=True).start()


def chat(talk: Any, message: str, *, use_claude: bool = False) -> dict[str, Any]:
    """One turn as the chat screen shows it: the reply, the part that answered, what it rests on."""
    r = talk.say(message, use_claude=use_claude)
    # An answer from the record is shown as the record assistant renders it -- its answer, then the
    # passages it was read from -- as the chat has always shown it. The reply's own text is the
    # answer alone: that is what is judged, so the passages cannot be mistaken for the answer.
    shown = r.reading if r.part == "record" and getattr(r, "reading", None) else r.text
    sources = []
    for s in r.sources:
        rel = str(s).split(":")[0].strip()
        sources.append(
            {"name": Path(rel).name or rel, "source": str(s), "path": str(PROJECT_ROOT / rel)}
        )
    return {
        "text": shown,
        "part": r.part,
        "part_label": PART_LABELS.get(r.part, r.part),
        "query": r.query,
        "reading": r.reading,
        "table": r.table,  # a computed answer's own rows, for its chart (V-10)
        "declined": r.declined,
        "sent": r.sent_to_claude,
        "offer": r.offer,
        "sources": sources,
        "route": route(r.route.action, r.route.slots) if r.route else None,
        "loaded": talk.source.note() if talk.source else "",
    }


# ---------------------------------------------------------------------- last time's choices
def _choices_file() -> Path:
    from shironeko.gui.launch import log_dir

    return log_dir() / "window.json"


def keep_choices(choices: dict[str, Any]) -> Path:
    """What the team chose for this cycle -- the export, the mapping, the store, the options -- kept
    beside the launcher's log, so the next cycle opens at step 4 with them filled in (S-2). It names
    files; it holds no invoice."""
    import json

    out = _choices_file()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(choices, indent=2, default=str), encoding="utf-8")
    return out


def last_choices() -> dict[str, Any] | None:
    import json

    f = _choices_file()
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


# ---------------------------------------------------------------------- the theme chosen
def _theme_file() -> Path:
    from shironeko.gui.launch import log_dir

    return log_dir() / "theme.json"


def keep_theme(choice: str) -> Path:
    """The theme chosen in the window -- Light, Dark or System -- kept beside the launcher's log, in
    a file of its own, so keeping a cycle's choices never touches it (R-51)."""
    import json

    if choice not in theme.CHOICES:
        raise ValueError(f"a theme is one of {', '.join(theme.CHOICES)}, not {choice!r}")
    out = _theme_file()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"theme": choice}), encoding="utf-8")
    return out


def chosen_theme() -> str:
    """The theme last chosen; System where none was kept, or what was kept cannot be read."""
    import json

    try:
        choice = json.loads(_theme_file().read_text(encoding="utf-8")).get("theme")
    except (OSError, ValueError, AttributeError):
        return theme.DEFAULT
    return choice if choice in theme.CHOICES else theme.DEFAULT


__all__ = [
    "ACTION_PLACE",
    "ARM_WORDS",
    "CARD_FIELDS",
    "DEFAULT_STORE",
    "FOLLOWUP_VIEW",
    "FOLLOWUP_WORDS",
    "LIST_VIEW",
    "PART_LABELS",
    "ROWS_SHOWN",
    "TRIAL_COLUMN",
    "CycleResult",
    "Preview",
    "ask",
    "canonical_fields",
    "cell",
    "chat",
    "claude_available",
    "conversation",
    "cycle_report",
    "documents",
    "export_preview",
    "file_types",
    "find",
    "followup_line",
    "chosen_theme",
    "keep_choices",
    "keep_theme",
    "last_choices",
    "last_cycle",
    "local_time",
    "log_contact",
    "missing_required",
    "open_path",
    "past_reports",
    "paste_preview",
    "picker_types",
    "project_status",
    "public_evidence",
    "read_mapping",
    "route",
    "run",
    "save_mapping",
    "save_pasted",
    "store_lock",
    "store_summary",
    "suggested_mapping",
    "summary_cards",
    "unconfirmed",
    "warm_assistant",
    "write_template",
]
