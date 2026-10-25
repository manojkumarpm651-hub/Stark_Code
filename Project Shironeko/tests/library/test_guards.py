"""The guards every path to the model passes through (C-2).

Each guard catches a way a file can mislead that no schema check sees: terms no contract could
carry, a payment extract's late-paid head, an outcome window the extract cut short. They moved
here from the ledger evaluator at the design stage (D-8), and the two tests that proved the
selected-head rule moved with them.
"""

from __future__ import annotations

import ast

import numpy as np
import pandas as pd
import pytest
from shironeko.data.guards import (
    GUARD_ORDER,
    bound_terms,
    drop_payment_selected_head,
    guard,
    maturity_days,
)
from shironeko.paths import PROJECT_ROOT


def _selection_frame(head_rate: float, n_head: int, n_body: int = 2000, body_rate: float = 0.2):
    """A minimal canonical frame with a controllable head before the first settlement."""
    rng = np.random.default_rng(3)
    first_pay = pd.Timestamp("2024-07-01")
    head_inv = first_pay - pd.to_timedelta(rng.integers(40, 400, n_head), unit="D")
    body_inv = first_pay + pd.to_timedelta(rng.integers(0, 300, n_body), unit="D")
    inv = pd.DatetimeIndex(np.concatenate([head_inv.values, body_inv.values]))
    late = np.concatenate([rng.random(n_head) < head_rate, rng.random(n_body) < body_rate])
    pay = inv + pd.to_timedelta(np.where(late, 90, 20), unit="D")
    pay = pay.where(pay >= first_pay, first_pay)  # nothing settles before the window opens
    return pd.DataFrame({"inv_dt": inv, "pay_dt": pay, "late": late.astype(float)})


def _canonical(n: int = 600, seed: int = 0, start: str = "2024-01-01") -> pd.DataFrame:
    """A small canonical ledger: thirty-day terms, a fifth paid late by up to forty days."""
    rng = np.random.default_rng(seed)
    inv = pd.Timestamp(start) + pd.to_timedelta(rng.integers(0, 300, n), unit="D")
    due = inv + pd.Timedelta(30, unit="D")
    late = rng.random(n) < 0.2
    days = np.where(late, rng.integers(1, 41, n), 0).astype(float)
    pay = due + pd.to_timedelta(np.where(late, days, -rng.integers(0, 8, n)), unit="D")
    return pd.DataFrame(
        {
            "invoice_id": [f"I{i:05d}" for i in range(n)],
            "customer_id": [f"C{c:03d}" for c in rng.integers(0, 40, n)],
            "inv_dt": inv,
            "due_dt": due,
            "terms": 30.0,
            "amount": rng.lognormal(7, 1, n).round(2),
            "pay_dt": pay,
            "days_late": days,
            "late": late.astype(float),
            "written_off": 0,
            "disputed": 0,
        }
    )


# ------------------------------------------------------------------ the selected head (moved)
def test_a_payment_extract_has_its_selected_head_removed():
    """The defect that cost the 15 October finding: an old invoice is in a payment file only
    because it was paid late. A head that is material and far later-paying must be removed."""
    f = _selection_frame(head_rate=0.95, n_head=300)
    out, note = drop_payment_selected_head(f)
    assert note["dropped"] is True
    assert note["head_rows"] == 300
    assert len(out) == len(f) - 300
    assert (out.inv_dt >= pd.Timestamp(note["first_settlement"])).all()


def test_an_invoice_ledger_keeps_its_first_months():
    """An invoice-complete ledger also has invoices issued before its first settlement -- the
    first month's, paid weeks later. At an ordinary late rate they are not a selection and must
    stay, or the check would quietly delete the start of every honest export."""
    f = _selection_frame(head_rate=0.2, n_head=300)
    out, note = drop_payment_selected_head(f)
    assert note["dropped"] is False
    assert len(out) == len(f)


# ------------------------------------------------------------------ terms (R-4)
def test_terms_no_contract_could_carry_are_bounded_and_counted():
    f = _canonical()
    f.loc[0, "due_dt"] = f.loc[0, "inv_dt"] - pd.Timedelta(5, unit="D")
    f.loc[1, "due_dt"] = f.loc[1, "inv_dt"] + pd.Timedelta(4000, unit="D")
    out, note = bound_terms(f)
    assert note["rows_out_of_bounds"] == 2
    assert note["shortest"] == -5 and note["longest"] == 4000
    assert out.loc[[0, 1], "due_dt"].isna().all(), "an impossible term loses its due date"
    assert out.loc[[0, 1], "late"].isna().all(), "and with it the label"
    assert len(out) == len(f), "nothing is deleted: the invoices stay in their payers' history"
    rest = f.index.difference([0, 1])
    pd.testing.assert_frame_equal(out.loc[rest], f.loc[rest])
    # declared, the default re-derives the due date instead
    out2, note2 = bound_terms(f, net_terms_default=30)
    assert (
        out2.loc[[0, 1], "due_dt"] == out2.loc[[0, 1], "inv_dt"] + pd.Timedelta(30, unit="D")
    ).all()
    assert "re-derived" in note2["treatment"]


# ------------------------------------------------------------------ the order (R-4, R-5)
def _needs_all_three() -> pd.DataFrame:
    """A payment extract whose head only shows once impossible terms are bounded, and whose head
    would stretch the maturity horizon to the cap if it were left in."""
    rng = np.random.default_rng(5)
    first = pd.Timestamp("2024-07-01")
    body = _canonical(n=2000, seed=6, start="2024-07-10")
    body = body[body.pay_dt >= first]
    # the head: old invoices, every one paid very late, inside the window
    n = 300
    h_inv = first - pd.to_timedelta(rng.integers(260, 330, n), unit="D")
    h_due = h_inv + pd.Timedelta(30, unit="D")
    h_days = rng.integers(200, 290, n).astype(float)
    h_pay = h_due + pd.to_timedelta(h_days, unit="D")
    head = pd.DataFrame(
        {
            "invoice_id": [f"H{i:04d}" for i in range(n)],
            "customer_id": [f"C{c:03d}" for c in rng.integers(0, 40, n)],
            "inv_dt": h_inv,
            "due_dt": h_due,
            "terms": 30.0,
            "amount": 1000.0,
            "pay_dt": h_pay.where(h_pay >= first, first),
            "days_late": h_days,
            "late": 1.0,
            "written_off": 0,
            "disputed": 0,
        }
    )
    # and in the head too, invoices keyed with 4,000-day terms: "paid early" against a due date
    # no contract says, they dilute the head's late rate below the rule's floor
    m = 450
    a_inv = first - pd.to_timedelta(rng.integers(30, 200, m), unit="D")
    absurd = pd.DataFrame(
        {
            "invoice_id": [f"A{i:04d}" for i in range(m)],
            "customer_id": [f"C{c:03d}" for c in rng.integers(0, 40, m)],
            "inv_dt": a_inv,
            "due_dt": a_inv + pd.Timedelta(4000, unit="D"),
            "terms": 4000.0,
            "amount": 1000.0,
            "pay_dt": first + pd.to_timedelta(rng.integers(0, 60, m), unit="D"),
            "days_late": 0.0,
            "late": 0.0,
            "written_off": 0,
            "disputed": 0,
        }
    )
    return pd.concat([head, absurd, body], ignore_index=True)


def test_the_guard_runs_terms_then_selection_then_maturity():
    f = _needs_all_three()
    out, rep = guard(f)
    assert rep.to_dict()["order"] == list(GUARD_ORDER) == ["terms", "payment_selection", "maturity"]
    assert rep.step("terms")["rows_out_of_bounds"] == 450
    assert rep.step("payment_selection")["dropped"] is True
    assert rep.maturity_days < 60, "the horizon is the body's, not the late-paid head's"

    # selection before terms: the impossible terms hide the head, and it stays
    _, sel_first = drop_payment_selected_head(f)
    assert sel_first["dropped"] is False
    # maturity before selection: the head stretches the horizon to the cap
    bounded, _ = bound_terms(f)
    assert maturity_days(bounded)[0] == 180


def test_every_path_to_the_model_passes_the_guard(monkeypatch, exporter, tmp_path):
    """The cycle and the evaluator both call guard() before anything is split or fitted."""

    def calls(path, fn):
        tree = ast.parse((PROJECT_ROOT / path).read_text(encoding="utf-8"))
        body = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == fn)
        out = []
        for n in ast.walk(body):
            if isinstance(n, ast.Call):
                name = getattr(n.func, "id", None) or getattr(n.func, "attr", None)
                out.append((n.lineno, name))
        return sorted(out)

    def first(seq, names):
        return min(line for line, name in seq if name in names)

    ev = calls("scripts/solution/b2b7_evaluate_ledger.py", "main")
    assert first(ev, {"guard"}) < first(ev, {"split_frame", "evaluate", "build_ledger_features"})
    cy = calls("src/shironeko/cycle.py", "cycle_on_frame")
    assert first(cy, {"guard"}) < first(cy, {"_fit", "build_ledger_features", "decide"})

    # and in behaviour: the cycle's first fit happens after its guard has run
    import shironeko.cycle as cycle_mod
    from shironeko.models.late_payment import LatePaymentModel

    order: list[str] = []
    real_guard, real_fit = cycle_mod.guard, LatePaymentModel.fit

    def spy_guard(*a, **k):
        order.append("guard")
        return real_guard(*a, **k)

    def spy_fit(self, *a, **k):
        order.append("fit")
        return real_fit(self, *a, **k)

    monkeypatch.setattr(cycle_mod, "guard", spy_guard)
    monkeypatch.setattr(LatePaymentModel, "fit", spy_fit)
    f, m = exporter("2024-11-30")
    cycle_mod.run_cycle(f, m, tmp_path / "store")
    assert order and order[0] == "guard" and "fit" in order


# ------------------------------------------------------------------ maturity (FL-7)
# pandas 2.3.3 fills a concatenated all-NaT column with np.datetime64("NaT"), which NumPy 2.5
# deprecates for having no unit. The warning is pandas' own, under the lockfile's pins harmless,
# and gone with a pandas that passes a unit; this test's open invoices are exactly that column.
@pytest.mark.filterwarnings("ignore:The 'generic' unit for NumPy timedelta:DeprecationWarning")
def test_maturity_on_a_young_book_counts_the_invoices_still_open():
    """On a young book only the quick late payers have settled. Counting the slow ones that are
    still open as censored at their current age gives the longer, truer horizon."""
    f = _canonical(n=800, seed=2)
    end = f.pay_dt.max()
    rng = np.random.default_rng(9)
    k = 60
    due = end - pd.to_timedelta(rng.integers(70, 150, k), unit="D")
    slow = pd.DataFrame(
        {
            "invoice_id": [f"S{i:03d}" for i in range(k)],
            "customer_id": "C999",
            "inv_dt": due - pd.Timedelta(30, unit="D"),
            "due_dt": due,
            "terms": 30.0,
            "amount": 500.0,
            "pay_dt": pd.NaT,
            "days_late": np.nan,
            "late": np.nan,
            "written_off": 0,
            "disputed": 0,
        }
    )
    young = pd.concat([f, slow], ignore_index=True)
    settled_only, _ = maturity_days(young[young.pay_dt.notna()], as_of=end)
    counted, why = maturity_days(young, as_of=end)
    assert counted > settled_only, (counted, settled_only)
    assert "Kaplan-Meier" in why
