"""What the window shows, worked out without a window -- so all of it is tested without a display.

Every action goes through the function the command line calls: a cycle through
shironeko.cycle.run_cycle, a mapping template through export_columns and write_mapping_template,
a store through CycleStore, a question through the assistant, the project's standing through
shironeko.progress. The window decides nothing the tool does not already decide.

Nothing here opens a network connection. The assistant reaches Claude only when it is asked to
and a key is set, and its library is imported only when a question is asked.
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
) -> CycleResult:
    """One cycle, through the same run_cycle the command line calls."""
    from shironeko.cycle import run_cycle
    from shironeko.cycles import CycleStore

    report = run_cycle(
        export,
        mapping or None,
        store_dir,
        as_of=as_of or None,
        trial_top_k=trial_top_k,
        net_terms_default=net_terms,
    )
    store = CycleStore(store_dir)
    folder = store.outputs_dir(report.cycle_id)
    held = (
        store.list_of(report.cycle_id) if report.status in ("list written", "already run") else None
    )
    return CycleResult(
        report.status,
        report.cycle_id,
        report.text(),
        report.cannot_answer,
        _view(held),
        report.rows,
        folder,
        [folder / name for name in report.list_files],
    )


def _view(worklist: pd.DataFrame | None) -> pd.DataFrame | None:
    if worklist is None:
        return None
    return worklist[[c for c, _ in LIST_VIEW if c in worklist.columns]].head(ROWS_SHOWN).copy()


def cell(column: str, value: Any) -> str:
    """A list value as the table prints it: the likelihood as a share, money with separators."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    if column == "p_late":
        return pct(float(value))
    if column in ("amount", "expected_late_value"):
        return f"{float(value):,.2f}"
    if column == "due_dt":
        return str(pd.Timestamp(value).date())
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


__all__ = [
    "DEFAULT_STORE",
    "LIST_VIEW",
    "ROWS_SHOWN",
    "CycleResult",
    "ask",
    "cell",
    "claude_available",
    "documents",
    "local_time",
    "open_path",
    "project_status",
    "run",
    "store_summary",
    "write_template",
]
