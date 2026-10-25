# ruff: noqa: E501
"""What the team receives each cycle: the list, and the report beside it (component C-6).

The owner chose a local batch tool (decision D-1): a team exports its ledger, runs one command, and
opens a spreadsheet. This module writes what they open. Two things about it are design decisions
rather than formatting:

* **Nothing it writes can run.** The list carries text from the team's own export -- payer names,
  invoice ids -- into a spreadsheet, and a cell that begins with = is a formula to Excel and
  LibreOffice. An export containing one, by accident or by a payer's design, would run when the
  list was opened (flaw FL-1). Every text cell that could start a formula is written inert: with
  a leading apostrophe in the CSV, and as a quote-prefixed text cell in the workbook.
* **The report leads with what the list cannot answer.** Then what was assumed, then the list's
  edge over sorting by size. A ranking handed over without the first of those would be the
  project's own claim overstated to a stranger (R-18).

Writes only under the folder it is given, and opens no network connection.

    from shironeko.delivery import write_worklist, write_run_report
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

from shironeko.models.worklist import OUTPUT_COLUMNS

# A cell starting with any of these is, or may become, a formula in a spreadsheet (FL-1).
FORMULA_START = ("=", "+", "-", "@", "\t", "\r")

# The caveat every list carries first (R-18; Audit 02, S-7).
CANNOT_ANSWER = (
    "Whether contacting an invoice changes when it is paid. Nothing in this list measures that, no "
    "public dataset records it, and the case for working the list rests on it (Audit 02, S-7). "
    "The list says which invoices are likely to be paid late; it does not say that chasing them "
    "will make them early. The trial this tool can run (Trial 01) is the experiment that would."
)

# How a delivered list's numbers are rounded for reading; the store keeps them unrounded.
ROUNDING = {"p_late": 4, "expected_days_late": 1, "expected_late_value": 2, "amount": 2}


def safe_text(value: Any) -> Any:
    """A string that cannot run as a formula: one starting with a formula character gains an apostrophe."""
    if isinstance(value, str) and value.startswith(FORMULA_START):
        return "'" + value
    return value


def delivered_columns(worklist: pd.DataFrame) -> list[str]:
    """The output contract, plus ``arm`` last when a trial is on, so collectors know which to hold."""
    cols = list(OUTPUT_COLUMNS)
    if "arm" in worklist.columns and worklist.arm.fillna("").astype(str).str.len().gt(0).any():
        cols.append("arm")
    return cols


def _readable(worklist: pd.DataFrame) -> pd.DataFrame:
    out = worklist[delivered_columns(worklist)].copy()
    for col, n in ROUNDING.items():
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce").round(n)
    if "due_dt" in out.columns:
        out["due_dt"] = pd.to_datetime(out.due_dt).dt.strftime("%Y-%m-%d").fillna("")
    return out


def _risky(v: Any) -> bool:
    """A string a spreadsheet could read as something other than text: a formula (FL-1), or an
    error code such as #N/A, which openpyxl would otherwise store as an error. Every other string
    is written as it is -- in write-only mode a plain string is already an inline text cell."""
    return isinstance(v, str) and (v.startswith(FORMULA_START) or v.startswith("#"))


def _cell(v: Any) -> Any:
    if isinstance(v, str):
        return v
    if v is None or pd.isna(v):
        return None
    return v.item() if hasattr(v, "item") else v


def write_worklist(worklist: pd.DataFrame, out_dir: Path | str, cycle_id: str) -> list[Path]:
    """The list as CSV and XLSX, with exactly the output contract's columns, formula-safe."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    table = _readable(worklist)
    text_cols = [c for c in table.columns if table[c].dtype == object]

    csv = table.copy()
    for c in text_cols:
        csv[c] = csv[c].map(safe_text)
    csv_path = out_dir / "worklist.csv"
    csv.to_csv(csv_path, index=False, encoding="utf-8")

    from openpyxl import Workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Font

    # Write-only: rows stream to the file instead of every cell being built in memory and then
    # restyled, which made the workbook the slowest part of a cycle. In this mode a plain string
    # that starts with '=' is written as a formula, so every text cell goes through text() (FL-1).
    wb = Workbook(write_only=True)
    bold = Font(bold=True)

    def text(ws, value: str) -> WriteOnlyCell:
        cell = WriteOnlyCell(ws, value=value)
        cell.data_type = "s"  # a text cell, quote-prefixed: shown as typed, never evaluated
        cell.quotePrefix = True
        return cell

    def heading(ws, value: str) -> WriteOnlyCell:
        cell = WriteOnlyCell(ws, value=value)
        cell.font = bold
        return cell

    sheets = [("work list", table)]
    if "giant" in table.columns and table.giant.astype(bool).any():
        # FL-8: under the product's ordering the giants are not at the top; they are here, to watch
        sheets.append(("largest invoices", table[table.giant.astype(bool)]))
    for title, frame in sheets:
        ws = wb.create_sheet(title)
        ws.append([heading(ws, c) for c in frame.columns])
        for row in frame.itertuples(index=False):
            ws.append([text(ws, v) if _risky(v) else _cell(v) for v in row])
    about = wb.create_sheet("about this list")
    for line in ("What this list cannot answer", CANNOT_ANSWER, f"cycle {cycle_id}"):
        about.append([text(about, line)])
    xlsx_path = out_dir / "worklist.xlsx"
    wb.save(xlsx_path)
    return [csv_path, xlsx_path]


@dataclass
class RunReport:
    """Everything a team needs to read beside one cycle's list."""

    cycle_id: str
    status: str  # 'list written', 'refused', 'cannot train yet', 'already run'
    export: str
    export_sha256: str
    as_of: str | None = None
    as_of_source: str = ""
    cannot_answer: str = CANNOT_ANSWER
    refused: str | None = None
    assumed: list[str] = field(default_factory=list)
    edge_over_size: dict[str, Any] | None = None
    decision: dict[str, Any] | None = None
    thresholds: dict[str, dict[str, Any]] = field(default_factory=dict)
    monitor: dict[str, Any] | None = None
    largest_invoices: list[dict[str, Any]] = field(default_factory=list)
    trial: dict[str, Any] | None = None
    outcomes: dict[str, Any] | None = None
    store: dict[str, Any] = field(default_factory=dict)
    rows: int = 0
    list_files: list[str] = field(default_factory=list)
    generated: str = field(
        default_factory=lambda: pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds")
    )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def text(self) -> str:
        """The plain-text report: what it cannot answer first, then what it assumed, then its edge."""
        lines: list[str] = [f"SHIRONEKO WORK LIST -- cycle {self.cycle_id}", ""]
        lines += ["1. WHAT THIS LIST CANNOT ANSWER", f"   {self.cannot_answer}", ""]
        n = 2
        if self.refused:
            lines += [f"{n}. REFUSED", f"   {self.refused}", "   No list was written.", ""]
            n += 1
        lines += [f"{n}. WHAT IT ASSUMED"]
        if self.as_of:
            lines.append(f"   scored as of {self.as_of} -- {self.as_of_source}")
        lines += [f"   {a}" for a in self.assumed] or ["   nothing"]
        lines.append("")
        n += 1
        lines.append(f"{n}. ITS EDGE OVER SORTING BY SIZE")
        e = self.edge_over_size
        if e and e.get("measured"):
            lines += [
                f"   at a fifth of the list, ranked by this model: {e['late_found_model']:.1%} of the late "
                f"invoices found, against {e['late_found_size']:.1%} sorting by size -- an edge of "
                f"{e['edge_late_found']:+.1%} points ({e['n']:,} invoices, late rate {e['late_rate']:.1%})",
                f"   late value reached: {e['late_value_model']:.1%} against {e['late_value_size']:.1%}",
                f"   measured on: {e['basis']}",
            ]
        else:
            lines.append(f"   not measured: {(e or {}).get('why', 'nothing to measure it on yet')}")
        lines.append("")
        n += 1
        if self.decision:
            lines.append(f"{n}. WHAT THIS CYCLE DID: {self.decision['action'].upper()}")
            lines += [f"   {r}" for r in self.decision.get("reasons", [])]
            lines.append("")
            n += 1
        if self.thresholds:
            lines.append(f"{n}. THRESHOLDS IN FORCE, AND WHERE EACH CAME FROM")
            for name, t in self.thresholds.items():
                lines.append(f"   {name} = {t['value']} -- source: {t['source']}")
            lines.append("")
            n += 1
        if self.monitor:
            lines.append(
                f"{n}. HEALTH CHECKS ({self.monitor.get('n_scored', 0):,} matured invoices)"
            )
            for c in self.monitor.get("checks", []):
                se = c.get("sampling_error")
                tail = f", sampling error {se}" if se is not None else ""
                lines.append(f"   [{c['status']}] {c['name']}: {c['reading']}{tail}")
            lines.append("")
            n += 1
        if self.largest_invoices:
            lines.append(f"{n}. THE LARGEST INVOICES, TO WATCH REGARDLESS")
            lines.append(
                "   ranked where their probability puts them; listed here because of their size"
            )
            for g in self.largest_invoices:
                lines.append(
                    f"   rank {g['rank']:>5}  {safe_text(str(g['invoice_id']))}  {safe_text(str(g['customer_id']))}  "
                    f"{g['amount']:,.2f}  p_late {g['p_late']:.3f}"
                )
            lines.append("")
            n += 1
        if self.trial:
            lines.append(f"{n}. THE TRIAL")
            lines += [f"   {k}: {v}" for k, v in self.trial.items()]
            lines.append("")
            n += 1
        if self.outcomes:
            lines.append(f"{n}. EARLIER LISTS AND THEIR OUTCOMES")
            lines += [f"   {k}: {v}" for k, v in self.outcomes.items()]
            lines.append("")
            n += 1
        if self.store:
            lines.append(f"{n}. THE STORE")
            lines.append(
                f"   {self.store.get('location')} -- {self.store.get('size')}, {self.store.get('cycles', 0)} cycles, "
                f"{self.store.get('lists_held', 0)} lists held; lists are kept {self.store.get('retention_days')} days"
            )
            lines.append("")
        if self.list_files:
            lines.append("files: " + ", ".join(self.list_files))
        return "\n".join(lines) + "\n"


def write_run_report(report: RunReport, out_dir: Path | str) -> Path:
    """The run report as JSON and as plain text; returns the text file's path."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "run_report.json").write_text(
        json.dumps(report.to_dict(), indent=2, default=str), encoding="utf-8"
    )
    p = out_dir / "run_report.txt"
    p.write_text(report.text(), encoding="utf-8")
    return p


__all__ = [
    "CANNOT_ANSWER",
    "FORMULA_START",
    "RunReport",
    "delivered_columns",
    "safe_text",
    "write_run_report",
    "write_worklist",
]
