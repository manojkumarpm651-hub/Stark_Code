"""What the team receives each cycle (C-6): the list, formula-safe, and the report beside it."""

from __future__ import annotations

import pandas as pd
from openpyxl import load_workbook
from shironeko.cycle import run_cycle
from shironeko.delivery import CANNOT_ANSWER
from shironeko.models.worklist import OUTPUT_COLUMNS
from shironeko.paths import PROJECT_ROOT


def _outputs(run, i=0):
    return run.store / "outputs" / run.reports[i].cycle_id


def test_the_list_file_has_exactly_the_output_contract(cycle_run):
    for i, rep in enumerate(cycle_run.reports):
        header = (
            (_outputs(cycle_run, i) / "worklist.csv").read_text(encoding="utf-8").splitlines()[0]
        )
        assert header.split(",") == list(OUTPUT_COLUMNS), rep.cycle_id
        wb = load_workbook(_outputs(cycle_run, i) / "worklist.xlsx", read_only=True)
        first = next(wb["work list"].iter_rows(max_row=1, values_only=True))
        assert list(first) == list(OUTPUT_COLUMNS)


def test_the_run_report_says_what_the_list_cannot_answer(cycle_run):
    """R-18, S-7: the first thing a reader meets is what nothing here shows."""
    text = (_outputs(cycle_run) / "run_report.txt").read_text(encoding="utf-8")
    sections = [line for line in text.splitlines() if line[:2].rstrip(".").isdigit()]
    assert sections[0] == "1. WHAT THIS LIST CANNOT ANSWER"
    assert sections[1].endswith("WHAT IT ASSUMED") and sections[2].endswith(
        "ITS EDGE OVER SORTING BY SIZE"
    )
    body = text.split("1. WHAT THIS LIST CANNOT ANSWER", 1)[1].split("2. ", 1)[0]
    assert CANNOT_ANSWER in body and "S-7" in body


def test_a_refused_ledger_writes_a_report_and_no_list(exporter, tmp_path):
    f, m = exporter(
        "2024-12-31", name="no_due_dates.csv", transform=lambda e: e.drop(columns="Net Due Date")
    )
    store = tmp_path / "store"
    rep = run_cycle(f, m, store)
    assert rep.status == "refused" and "no due date and no terms" in rep.refused
    out = store / "outputs" / rep.cycle_id
    assert "REFUSED" in (out / "run_report.txt").read_text(encoding="utf-8")
    assert not list(store.rglob("worklist.*")), "a refused ledger produces no list"
    assert not list((store / "cycles").iterdir()), "and records no cycle"


def _snapshot(*roots):
    out = {}
    for root in roots:
        for p in root.rglob("*"):
            if p.is_file():
                s = p.stat()
                out[p] = (s.st_size, s.st_mtime_ns)
    return out


def test_nothing_is_written_outside_the_chosen_folder(exporter, tmp_path, monkeypatch):
    """R-12: the cycle writes under the store the team names, and nowhere else."""
    f, m = exporter("2024-10-31", name="quiet.csv")
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    watched = (f.parent, PROJECT_ROOT / "reports", PROJECT_ROOT / "docs", PROJECT_ROOT / "models")
    before = _snapshot(*[w for w in watched if w.exists()])
    store = tmp_path / "store"
    rep = run_cycle(f, m, store)
    assert rep.status == "list written"
    assert _snapshot(*[w for w in watched if w.exists()]) == before
    assert not any(cwd.iterdir())
    assert {p.name for p in tmp_path.iterdir()} == {"cwd", "store"}


def test_cells_that_would_run_as_formulas_are_written_as_text(exporter, tmp_path):
    """FL-1: an invoice id of '=HYPERLINK(...)' must arrive in both files as inert text."""
    hostile = ['=HYPERLINK("http://example.invalid","pay here")', "+1+1", "-2", "@SUM(A1)"]

    def poison(e):
        still_open = e["Clearing Date"].isna() & (e["Written Off"] == 0)
        open_rows = e.index[still_open][: len(hostile)]
        e.loc[open_rows, "Document No"] = hostile
        e.loc[open_rows[0], "Account No"] = "=1+2"
        return e

    f, m = exporter("2024-12-31", name="hostile.csv", transform=poison)
    rep = run_cycle(f, m, tmp_path / "store")
    assert rep.status == "list written"
    out = tmp_path / "store" / "outputs" / rep.cycle_id

    csv = pd.read_csv(out / "worklist.csv", dtype=str)
    for h in hostile:
        assert ("'" + h) in set(csv.invoice_id), h
    assert "'=1+2" in set(csv.customer_id)
    assert not csv.invoice_id.str.match(r"^[=+\-@]").any()

    wb = load_workbook(out / "worklist.xlsx")
    seen = {}
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                assert cell.data_type != "f", f"{ws.title}!{cell.coordinate} is a formula"
                if cell.value in hostile:
                    seen[cell.value] = cell
    assert set(seen) == set(hostile)
    for cell in seen.values():
        assert cell.data_type == "s" and cell.quotePrefix


def test_the_report_says_where_its_thresholds_came_from(cycle_run):
    """FL-4: every threshold in force names its source, so a team knows what it rests on."""
    rep = cycle_run.reports[1]
    text = (_outputs(cycle_run, 1) / "run_report.txt").read_text(encoding="utf-8")
    block = text.split("THRESHOLDS IN FORCE, AND WHERE EACH CAME FROM", 1)[1].split("\n\n", 1)[0]
    lines = [line.strip() for line in block.strip().splitlines()]
    assert len(lines) == len(rep.thresholds) >= 5
    for name, t in rep.thresholds.items():
        line = next(x for x in lines if x.startswith(f"{name} = "))
        source = line.split(" -- source: ", 1)[1]
        assert source.strip() and source == str(t["source"]), name
    assert any("drift.json" in line for line in lines)


def test_as_of_defaults_to_the_exports_latest_date(cycle_run):
    """FL-12: scored as of the day the export was taken, not the day the tool happened to run."""
    for f, rep in zip(cycle_run.exports, cycle_run.reports, strict=True):
        e = pd.read_csv(f, parse_dates=["Invoice Date", "Clearing Date"])
        latest = max(e["Invoice Date"].max(), e["Clearing Date"].max())
        assert rep.as_of == str(latest.date())
        assert "latest" in rep.as_of_source
        assert rep.cycle_id.startswith(rep.as_of)


def test_the_streamed_workbook_holds_exactly_what_the_csv_holds(cycle_run):
    """The workbook is streamed in write-only mode; it must carry the CSV cell for cell."""
    out = _outputs(cycle_run)
    csv = pd.read_csv(out / "worklist.csv", dtype=str, keep_default_na=False)
    wb = load_workbook(out / "worklist.xlsx", read_only=True)
    rows = list(wb["work list"].iter_rows(values_only=True))
    assert list(rows[0]) == list(csv.columns) and len(rows) - 1 == len(csv)

    def norm(v):
        if v is None:
            return ""
        if isinstance(v, bool):
            return str(v)
        if isinstance(v, float) and v.is_integer():
            return str(int(v))
        return str(v)

    for got, (_, want) in zip(rows[1:], csv.iterrows(), strict=True):
        for g, w in zip(got, want, strict=True):
            w = w[1:] if w.startswith("'") else w  # the CSV's guard against formulas
            assert norm(g) == w or float(norm(g) or 0) == float(w or 0), (g, w)
    assert wb.sheetnames[0] == "work list" and wb.sheetnames[-1] == "about this list"


def test_an_error_code_lookalike_stays_text(tmp_path):
    """An invoice id of '#N/A' is an error value to a spreadsheet; the list keeps it as text."""
    from shironeko.delivery import write_worklist

    row = {c: "x" for c in OUTPUT_COLUMNS} | {
        "invoice_id": "#N/A",
        "rank": 1,
        "giant": False,
        "due_dt": pd.Timestamp("2025-01-31"),
        "amount": 10.0,
        "p_late": 0.5,
        "expected_days_late": 3.0,
        "expected_late_value": 5.0,
    }
    write_worklist(pd.DataFrame([row]), tmp_path, "c")
    cell = load_workbook(tmp_path / "worklist.xlsx")["work list"]["B2"]
    assert cell.value == "#N/A" and cell.data_type == "s" and cell.quotePrefix
