# ruff: noqa: E501
"""Load an arbitrary invoice export into the canonical ledger shape, and say what it cost.

``shironeko.data.loaders`` has one function per known source, each hard-coded to that source's
headers. This takes a file it has never seen, a mapping from the reader's column names to the
canonical ones, and returns a frame ``features.ledger.build_ledger_features`` can consume.

The part worth more than the mapping is the report. Every absence has a consequence that is
invisible once the numbers come out: a book with no ``disputed`` column produces a model whose
dispute features are constants, and its AUC looks like any other AUC. So the loader records what
was supplied, what it derived, what it filled in and what each fill costs, and the evaluation
entry point prints that alongside the result rather than under it.

Two things make it refuse rather than proceed:

* **No way to date the due date.** Lateness measured from an invented thirty-day term is not
  lateness; it is a fact about the assumption. The reader must supply a due date, terms, or an
  explicit ``net_terms_default``, and declaring the default is a decision they can be held to.
* **More than one currency.** Mixed currencies make every value-ranked result compare unlike
  amounts, and the work list is value-ranked by default.

    from shironeko.data.ledger_adapter import load_ledger, suggest_mapping
    frame, report = load_ledger("ar_export.csv", mapping={"Doc No": "invoice_id", ...})
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .ledger_schema import (
    BY_NAME,
    CANONICAL,
    LEDGER_SCHEMA,
    WRITE_OFF_HORIZON_DAYS,
    alias_index,
    required_names,
)


class LedgerLoadError(ValueError):
    """Raised when an export cannot become an honest ledger, as opposed to a tidy one."""


@dataclass
class LoadReport:
    """What the loader was given, what it made up, and what that costs."""

    rows_in: int = 0
    rows_out: int = 0
    supplied: list[str] = field(default_factory=list)
    derived: list[dict[str, str]] = field(default_factory=list)
    filled: list[dict[str, str]] = field(default_factory=list)
    dropped: list[dict[str, Any]] = field(default_factory=list)
    unmapped_columns: list[str] = field(default_factory=list)
    label_rows: int = 0
    open_rows: int = 0
    currency: str | None = None
    net_terms_default: float | None = None
    # which convention each invoice's due date came from, counted (R-4)
    due_date_source: dict[str, int] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    @property
    def degraded(self) -> list[dict[str, str]]:
        """The fills that cost signal, as opposed to the ones that are merely tidy."""
        return [f for f in self.filled if f.get("cost")]

    def by_severity(self, level: str) -> list[dict[str, str]]:
        return [f for f in self.filled if f.get("severity") == level]

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["degraded"] = self.degraded
        d["usable_for"] = self.usable_for()
        return d

    def usable_for(self) -> str:
        if self.label_rows == 0:
            return "scoring only -- no settled invoices, so nothing to train or evaluate on"
        if self.label_rows < 500:
            return (
                f"scoring, and evaluation with wide intervals -- only {self.label_rows:,} settled "
                "invoices. Treat every metric as indicative"
            )
        return "training, evaluation and scoring"

    def summary_lines(self) -> list[str]:
        out = [
            f"{self.rows_out:,} of {self.rows_in:,} rows kept; "
            f"{self.label_rows:,} settled, {self.open_rows:,} open",
            f"usable for: {self.usable_for()}",
        ]
        if self.due_date_source:
            out.append(
                "due dates: "
                + ", ".join(f"{n:,} from the {k}" for k, n in self.due_date_source.items())
            )
        if self.derived:
            out.append("derived: " + ", ".join(f"{d['field']} ({d['how']})" for d in self.derived))
        # Loudest first. A missing dispute flag and an unverifiable currency are not the same
        # size of problem, and printing them at one volume teaches a reader to skim both.
        for level, tag in (
            ("label", "LABEL"),
            ("signal", "SIGNAL LOST"),
            ("action", "NO ACTION"),
            ("unverified", "assumed"),
        ):
            for f in self.by_severity(level):
                out.append(f"  {tag:11} {f['field']}: {f['cost']}")
        for d in self.dropped:
            out.append(f"  dropped {d['rows']:,} rows: {d['why']}")
        for w in self.warnings:
            out.append(f"  WARNING {w}")
        return out


def suggest_mapping(columns: list[str]) -> dict[str, str]:
    """Best guess at a mapping, for a human to confirm.

    Returned as a suggestion and never applied by ``load_ledger`` on its own. A wrong guess here
    would relabel a column rather than fail, and the cost of that is a plausible number computed
    from the wrong field -- the single most expensive kind of mistake this project has made.
    """
    idx = alias_index()
    out: dict[str, str] = {}
    taken: set[str] = set()
    for col in columns:
        key = str(col).strip().lower().replace(" ", "_").replace("-", "_")
        canon = idx.get(key)
        if canon and canon not in taken:
            out[col] = canon
            taken.add(canon)
    return out


def _read(source: str | Path | pd.DataFrame) -> pd.DataFrame:
    if isinstance(source, pd.DataFrame):
        return source.copy()
    p = Path(source)
    if not p.exists():
        raise LedgerLoadError(f"no such file: {p}")
    if p.suffix.lower() in (".parquet", ".pq"):
        return pd.read_parquet(p)
    if p.suffix.lower() in (".xlsx", ".xls"):
        return pd.read_excel(p)
    sep = "\t" if p.suffix.lower() in (".tsv", ".tab") else ","
    return pd.read_csv(p, sep=sep, low_memory=False)


def load_ledger(
    source: str | Path | pd.DataFrame,
    mapping: dict[str, str] | None = None,
    *,
    net_terms_default: float | None = None,
    assume_no_writeoffs: bool = True,
    assume_no_disputes: bool = True,
    write_off_horizon_days: int = WRITE_OFF_HORIZON_DAYS,
    validate: bool = True,
) -> tuple[pd.DataFrame, LoadReport]:
    """Map an export onto the canonical ledger, deriving what it can and reporting the rest.

    ``mapping`` is {reader's column name: canonical name}. Columns already carrying canonical
    names need no entry. ``net_terms_default`` is only consulted when neither a due date nor
    terms is supplied, and declaring it is recorded in the report.
    """
    raw = _read(source)
    rep = LoadReport(rows_in=len(raw), net_terms_default=net_terms_default)

    # ---------------------------------------------------------------- map
    ren = dict(mapping or {})
    unknown = [v for v in ren.values() if v not in BY_NAME]
    if unknown:
        raise LedgerLoadError(
            f"mapping targets names that are not canonical: {sorted(set(unknown))}. "
            f"Canonical names are {[f.name for f in CANONICAL]}"
        )
    df = raw.rename(columns=ren)
    df = df.loc[:, ~df.columns.duplicated()]
    present = [c for c in df.columns if c in BY_NAME]
    df = df[present].copy()
    rep.supplied = sorted(present)
    rep.unmapped_columns = sorted(c for c in raw.columns if ren.get(c, c) not in BY_NAME)

    missing_required = [c for c in required_names() if c not in df.columns]
    if missing_required:
        sugg = suggest_mapping(list(raw.columns))
        hint = (
            f" A guess from the headers: {sugg}. Pass it as `mapping` once you have checked it."
            if sugg
            else ""
        )
        raise LedgerLoadError(f"required columns missing: {missing_required}.{hint}")

    # ---------------------------------------------------------------- types
    for name in ("inv_dt", "due_dt", "pay_dt"):
        if name in df.columns:
            df[name] = pd.to_datetime(df[name], errors="coerce")
    for name in ("amount", "terms", "days_late"):
        if name in df.columns:
            df[name] = pd.to_numeric(df[name], errors="coerce")
    df["invoice_id"] = df.invoice_id.astype(str)
    df["customer_id"] = df.customer_id.astype(str).str.strip()

    # ---------------------------------------------------------------- currency
    if "currency" in df.columns:
        codes = sorted(df.currency.dropna().astype(str).str.upper().str.strip().unique())
        if len(codes) > 1:
            raise LedgerLoadError(
                f"the export carries {len(codes)} currencies ({codes[:6]}). Every value-ranked "
                "result would compare unlike amounts. Convert to one currency first, or drop the "
                "rows you do not want scored."
            )
        rep.currency = codes[0] if codes else None
    else:
        rep.filled.append(
            {
                "field": "currency",
                "with": "a single implied currency",
                "cost": BY_NAME["currency"].absent_cost,
                "severity": BY_NAME["currency"].severity,
            }
        )

    # ---------------------------------------------------------------- due date and terms
    # Precedence, invoice by invoice: the due date the customer agreed, then the invoice's own
    # terms, then a default the team declares (R-4). Where Los Angeles publishes agreed dates,
    # the thirty-day convention overstates lateness several times over (Feasibility 02), so a
    # convention fills only the rows nothing better covers, and the report counts each source.
    has_due, has_terms = "due_dt" in df.columns, "terms" in df.columns
    due = df.due_dt if has_due else pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns]")
    terms = df.terms if has_terms else pd.Series(np.nan, index=df.index, dtype=float)
    agreed = due.notna()
    by_terms = ~agreed & terms.notna()
    neither = ~agreed & ~by_terms
    if neither.all() and net_terms_default is None:
        raise LedgerLoadError(
            "no due date and no terms. Lateness has to be measured against something, and "
            "assuming a term invents the label -- the resulting figures would be "
            "indistinguishable from real ones. Supply `due_dt`, or `terms`, or declare "
            "`net_terms_default=<days>` to state the assumption on the record."
        )
    df["due_dt"] = due.where(agreed, df.inv_dt + pd.to_timedelta(terms, unit="D"))
    df["terms"] = terms.where(terms.notna(), (due - df.inv_dt).dt.days.astype(float))
    if net_terms_default is not None and neither.any():
        df.loc[neither, "terms"] = float(net_terms_default)
        df.loc[neither, "due_dt"] = df.inv_dt[neither] + pd.to_timedelta(
            float(net_terms_default), unit="D"
        )
    df["due_source"] = np.select(
        [agreed, by_terms, neither & (net_terms_default is not None)],
        ["agreed due date", "terms", "declared default"],
        default="none",
    )
    rep.due_date_source = {
        k: int((df.due_source == k).sum())
        for k in ("agreed due date", "terms", "declared default")
        if (df.due_source == k).any()
    }
    if not has_due and not has_terms:
        rep.derived.append(
            {
                "field": "due_dt",
                "how": f"inv_dt + declared net_terms_default of {net_terms_default:g} days",
            }
        )
        rep.filled.append(
            {
                "field": "terms",
                "with": f"the declared default of {net_terms_default:g} days on every row",
                "cost": BY_NAME["terms"].absent_cost,
                "severity": BY_NAME["terms"].severity,
            }
        )
    else:
        if not has_due:
            rep.derived.append({"field": "due_dt", "how": "inv_dt + terms"})
        elif by_terms.any():
            rep.derived.append(
                {
                    "field": "due_dt",
                    "how": f"inv_dt + terms, for the {int(by_terms.sum()):,} invoices with no "
                    "agreed due date",
                }
            )
        if not has_terms:
            rep.derived.append({"field": "terms", "how": "(due_dt - inv_dt) in days"})
        if net_terms_default is not None and neither.any():
            rep.derived.append(
                {
                    "field": "due_dt",
                    "how": f"inv_dt + declared net_terms_default of {net_terms_default:g} days, "
                    f"for the {int(neither.sum()):,} invoices with neither a due date nor terms",
                }
            )

    # ---------------------------------------------------------------- settlement and label
    if "pay_dt" not in df.columns:
        df["pay_dt"] = pd.NaT
        rep.filled.append(
            {"field": "pay_dt", "with": "null on every row", "cost": BY_NAME["pay_dt"].absent_cost}
        )

    if "written_off" not in df.columns:
        if assume_no_writeoffs:
            df["written_off"] = 0
            rep.filled.append(
                {
                    "field": "written_off",
                    "with": "0 on every row",
                    "cost": BY_NAME["written_off"].absent_cost,
                    "severity": BY_NAME["written_off"].severity,
                }
            )
        else:
            stale = df.pay_dt.isna() & (
                df.due_dt + pd.to_timedelta(write_off_horizon_days, unit="D") < df.inv_dt.max()
            )
            df["written_off"] = stale.astype(int)
            rep.derived.append(
                {
                    "field": "written_off",
                    "how": f"unpaid more than {write_off_horizon_days} days past due, as of the "
                    "latest invoice date in the file",
                }
            )
    df["written_off"] = pd.to_numeric(df.written_off, errors="coerce").fillna(0).astype(int)

    if "disputed" not in df.columns:
        if assume_no_disputes:
            df["disputed"] = 0
            rep.filled.append(
                {
                    "field": "disputed",
                    "with": "0 on every row",
                    "cost": BY_NAME["disputed"].absent_cost,
                    "severity": BY_NAME["disputed"].severity,
                }
            )
        else:
            raise LedgerLoadError(
                "no `disputed` column and assume_no_disputes=False. Either map one or accept the "
                "fill, which the report will record as a degradation."
            )
    df["disputed"] = _to_flag(df.disputed)

    # ---------------------------------------------------------------- outstanding balance (FL-9)
    if "open_amount" in df.columns:
        df["open_amount"] = pd.to_numeric(df.open_amount, errors="coerce")
        df["open_amount"] = df.open_amount.fillna(df.amount).clip(lower=0).astype(float)
    else:
        df["open_amount"] = df.amount.astype(float)
        rep.filled.append(
            {
                "field": "open_amount",
                "with": "the invoice amount on every row",
                "cost": BY_NAME["open_amount"].absent_cost,
                "severity": BY_NAME["open_amount"].severity,
            }
        )

    # ---------------------------------------------------------------- credit control (R-17)
    # Carried as exported, today's value: they may drive an action on today's list and never a
    # feature, which is why the feature build refuses them (D-13).
    if "credit_limit" in df.columns:
        df["credit_limit"] = pd.to_numeric(df.credit_limit, errors="coerce").astype(float)
    for name in ("credit_hold", "order_block"):
        if name in df.columns:
            df[name] = _to_flag(df[name]).astype(bool)
    for name in ("credit_limit", "credit_hold", "order_block"):
        if name not in df.columns:
            rep.filled.append(
                {
                    "field": name,
                    "with": BY_NAME[name].fallback,
                    "cost": BY_NAME[name].absent_cost,
                    "severity": BY_NAME[name].severity,
                }
            )

    if "days_late" not in df.columns:
        df["days_late"] = (df.pay_dt - df.due_dt).dt.days.clip(lower=0).astype(float)
        rep.derived.append({"field": "days_late", "how": "(pay_dt - due_dt) in days, clipped at 0"})
    df.loc[df.written_off == 1, "days_late"] = float(write_off_horizon_days)

    if "late" not in df.columns:
        lab = (df.days_late > 0) | (df.written_off == 1)
        df["late"] = lab.astype(int).where(df.pay_dt.notna() | (df.written_off == 1))
        rep.derived.append({"field": "late", "how": "days_late > 0, or written_off == 1"})
    else:
        df["late"] = pd.to_numeric(df.late, errors="coerce")

    # ---------------------------------------------------------------- drop what cannot be used
    # Each rule is evaluated on the frame as it stands after the rules before it, not on the frame
    # as it arrived. The first version built every mask up front, so a row failing two rules was
    # counted in both and the report overstated what was dropped -- invisible until Feasibility
    # 02's municipal ledgers made pandas warn that a stale mask was being realigned.
    for why, rule in (
        (
            "missing payer, invoice date or amount",
            lambda d: d[["customer_id", "inv_dt", "amount"]].isna().any(axis=1),
        ),
        ("amount not positive", lambda d: d.amount.le(0).fillna(False)),
        ("no due date, no terms and no declared default", lambda d: d.due_dt.isna()),
        ("due date before invoice date", lambda d: (d.due_dt < d.inv_dt).fillna(False)),
        (
            "settled before invoiced",
            lambda d: (d.pay_dt.notna() & (d.pay_dt < d.inv_dt)).fillna(False),
        ),
        ("blank payer key", lambda d: d.customer_id.isin(["", "nan", "None", "NULL"])),
    ):
        bad = rule(df)
        n = int(bad.sum())
        if n:
            rep.dropped.append({"rows": n, "why": why})
            df = df[~bad].copy()

    dup = int(df.invoice_id.duplicated().sum())
    if dup:
        rep.dropped.append({"rows": dup, "why": "duplicate invoice_id, first kept"})
        df = df[~df.invoice_id.duplicated()].copy()

    df = df.sort_values(["inv_dt", "customer_id"]).reset_index(drop=True)

    # ---------------------------------------------------------------- report and validate
    rep.rows_out = len(df)
    rep.label_rows = int(df.late.notna().sum())
    rep.open_rows = int(df.late.isna().sum())
    if rep.rows_out == 0:
        raise LedgerLoadError(
            "every row was dropped. "
            + "; ".join(f"{d['rows']} for {d['why']}" for d in rep.dropped)
        )
    share = df.customer_id.value_counts(normalize=True).iloc[0] if rep.rows_out else 0
    if share > 0.2:
        rep.warnings.append(
            f"one payer key holds {share:.0%} of rows. On Oklahoma a withheld-name placeholder "
            "fused thousands of distinct payers into one key and inflated history features; "
            "check this key is not a placeholder such as 'WITHHELD' or 'MISC'."
        )
    if rep.label_rows and float(df.late.mean(skipna=True)) in (0.0, 1.0):
        rep.warnings.append(
            "every settled invoice has the same label, so nothing can be learned or measured "
            "from this file. Check the due-date convention."
        )

    if validate:
        LEDGER_SCHEMA.validate(df, lazy=True)
    return df, rep


def _to_flag(s: pd.Series) -> pd.Series:
    """Accept the many spellings of a boolean an export might use."""
    if s.dtype == bool:
        return s.astype(int)
    num = pd.to_numeric(s, errors="coerce")
    if num.notna().all():
        return num.gt(0).astype(int)
    truthy = {"y", "yes", "true", "t", "1", "disputed", "x", "hold", "on hold", "blocked", "block"}
    return s.astype(str).str.strip().str.lower().isin(truthy).astype(int)


def write_mapping_template(columns: list[str], path: str | Path) -> Path:
    """Write a mapping file pre-filled with suggestions, for a reader to correct.

    The template carries every column, including the ones with no guess, so a reader sees what
    was ignored as well as what was matched.
    """
    sugg = suggest_mapping(columns)
    doc = {
        "_comment": "map your column names to canonical ones; null means ignore this column",
        "_canonical": {f.name: f.what for f in CANONICAL},
        "_required": required_names(),
        "mapping": {c: sugg.get(c) for c in columns},
    }
    p = Path(path)
    p.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    return p


__all__ = [
    "load_ledger",
    "suggest_mapping",
    "write_mapping_template",
    "LoadReport",
    "LedgerLoadError",
]
