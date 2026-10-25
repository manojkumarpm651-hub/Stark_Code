"""Contract tests for the generic ledger schema, its adapter, and the evaluation entry point.

The thing being guarded is a promise to somebody outside this project: hand it an export, get an
honest answer. So the tests concentrate on the ways it could be dishonest rather than on the ways
it could crash -- silently inventing a label, silently comparing unlike currencies, silently
scoring a model that read the future, or reporting a model that beat one baseline while losing to
another.

Every case runs on a small generated ledger renamed to look like somebody else's export, because
that is exactly the job: the canonical names must not be required for the thing to work.
"""

from __future__ import annotations

import importlib.util
import sys

import numpy as np
import pandas as pd
import pytest
from shironeko.data.ledger_adapter import (
    LedgerLoadError,
    load_ledger,
    suggest_mapping,
    write_mapping_template,
)
from shironeko.data.ledger_schema import (
    BY_NAME,
    CANONICAL,
    LEDGER_SCHEMA,
    alias_index,
    optional_names,
    required_names,
)
from shironeko.paths import PROJECT_ROOT
from shironeko.synth.ledger import LedgerParams, generate_ledger

EXPORT_NAMES = {
    "invoice_id": "Document No",
    "customer_id": "Account No",
    "inv_dt": "Invoice Date",
    "due_dt": "Net Due Date",
    "amount": "Gross Amount",
    "pay_dt": "Clearing Date",
    "disputed": "Dispute Flag",
}


@pytest.fixture(scope="module")
def ledger():
    inv, _, _ = generate_ledger(LedgerParams(n_customers=80, months=14, seed=11))
    return inv


@pytest.fixture(scope="module")
def export(ledger):
    """The generated ledger wearing somebody else's column names."""
    return ledger.rename(columns=EXPORT_NAMES)[list(EXPORT_NAMES.values())].copy()


@pytest.fixture(scope="module")
def entry():
    path = PROJECT_ROOT / "scripts" / "solution" / "b2b7_evaluate_ledger.py"
    spec = importlib.util.spec_from_file_location("b2b7_evaluate_ledger", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["b2b7_evaluate_ledger"] = mod
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------ the contract
def test_the_required_set_is_minimal_and_universal(ledger):
    """Four columns. Every public source and every AR export has them, which is the point --
    a schema requiring the fields no source carries would reject every file in existence."""
    assert set(required_names()) == {"invoice_id", "customer_id", "inv_dt", "amount"}


def test_the_four_groups_public_data_barely_carries_are_all_optional():
    """Contact events and credit control are in no public source; agreed terms and purchase-order
    dates are in one each (Feasibility 02). Of those this schema models, none may be required."""
    for name in ("terms", "disputed"):
        assert not BY_NAME[name].required, name
    assert "terms" in [f.name for f in CANONICAL if f.derive_from]


def test_every_optional_field_states_what_its_absence_costs():
    """An optional field with no stated cost is a field whose absence will be discovered later."""
    for spec in CANONICAL:
        if spec.required:
            continue
        assert spec.absent_cost, f"{spec.name} does not say what is lost without it"
        # "action" joined the three on 22 October, with the credit-control fields: their absence
        # costs neither signal nor label, only what the business could do with a score
        assert spec.severity in {"signal", "label", "action", "unverified"}, spec.name
    assert optional_names(), "nothing is optional, which cannot be right"


def test_aliases_do_not_collide_across_fields():
    idx = alias_index()
    for spec in CANONICAL:
        assert idx[spec.name.lower()] == spec.name


# ------------------------------------------------------------------ mapping
def test_a_renamed_export_loads_without_canonical_names(export):
    frame, rep = load_ledger(export, suggest_mapping(list(export.columns)))
    LEDGER_SCHEMA.validate(frame, lazy=True)
    assert rep.rows_out > 0
    assert set(required_names()).issubset(frame.columns)


def test_suggest_mapping_is_a_suggestion_not_an_action(export):
    """The loader must not guess. A wrong guess relabels a column instead of failing, and the
    cost is a plausible number computed from the wrong field."""
    with pytest.raises(LedgerLoadError, match="required columns missing"):
        load_ledger(export)  # no mapping passed


def test_the_failure_message_offers_the_guess(export):
    try:
        load_ledger(export)
    except LedgerLoadError as e:
        assert "invoice_id" in str(e) and "mapping" in str(e)


def test_a_mapping_onto_a_name_that_is_not_canonical_is_refused(export):
    with pytest.raises(LedgerLoadError, match="not canonical"):
        load_ledger(export, {"Document No": "invoice_identifier"})


def test_mapping_template_lists_ignored_columns_too(export, tmp_path):
    import json

    p = write_mapping_template([*export.columns, "Cost Centre"], tmp_path / "m.json")
    doc = json.loads(p.read_text(encoding="utf-8"))
    assert doc["mapping"]["Cost Centre"] is None
    assert doc["mapping"]["Document No"] == "invoice_id"
    assert set(doc["_required"]) == set(required_names())


# ------------------------------------------------------------------ the refusals
def test_no_due_date_and_no_terms_is_refused(export):
    """The one absence that is not tolerated. Assuming a term invents the label, and the
    resulting figures are indistinguishable from real ones."""
    partial = export.drop(columns=["Net Due Date"])
    with pytest.raises(LedgerLoadError, match="invents the label"):
        load_ledger(partial, suggest_mapping(list(partial.columns)))


def test_declaring_the_assumption_makes_it_loadable_and_records_it(export):
    partial = export.drop(columns=["Net Due Date"])
    frame, rep = load_ledger(partial, suggest_mapping(list(partial.columns)), net_terms_default=45)
    assert (frame.due_dt - frame.inv_dt).dt.days.eq(45).all()
    assert rep.net_terms_default == 45
    assert any("45" in d["how"] for d in rep.derived)
    assert any(f["field"] == "terms" and f["severity"] == "signal" for f in rep.filled)


def test_a_mixed_currency_book_is_refused(export):
    mixed = export.copy()
    mixed["Currency"] = np.where(np.arange(len(mixed)) % 2 == 0, "GBP", "USD")
    m = suggest_mapping(list(mixed.columns))
    with pytest.raises(LedgerLoadError, match="currencies"):
        load_ledger(mixed, m)


def test_a_single_currency_book_is_accepted_and_recorded(export):
    one = export.copy()
    one["Currency"] = "GBP"
    frame, rep = load_ledger(one, suggest_mapping(list(one.columns)))
    assert rep.currency == "GBP"
    assert not [f for f in rep.filled if f["field"] == "currency"]


def test_a_file_with_nothing_usable_is_refused(export):
    broken = export.copy()
    broken["Gross Amount"] = -1.0
    with pytest.raises(LedgerLoadError, match="every row was dropped"):
        load_ledger(broken, suggest_mapping(list(broken.columns)))


# ------------------------------------------------------------------ due dates and credit (C-1)
def test_an_agreed_due_date_is_preferred_to_terms_and_terms_to_a_default(export):
    """R-4, invoice by invoice: the agreed due date, then the invoice's terms, then the declared
    default -- and the report counts which each invoice used."""
    e = export.copy()
    ids = e["Document No"]
    by_terms, by_default = set(ids.iloc[10:20]), set(ids.iloc[20:30])
    e["Payment Terms"] = 45.0
    e.loc[e["Document No"].isin(by_terms | by_default), "Net Due Date"] = pd.NaT
    e.loc[e["Document No"].isin(by_default), "Payment Terms"] = np.nan
    agreed = e.loc[~e["Document No"].isin(by_terms | by_default)].set_index("Document No")
    frame, rep = load_ledger(e, suggest_mapping(list(e.columns)), net_terms_default=60)
    f = frame.set_index("invoice_id")
    src = f.due_source
    assert set(src[src == "terms"].index) == by_terms
    assert set(src[src == "declared default"].index) == by_default
    assert (src.drop(list(by_terms | by_default)) == "agreed due date").all()
    gap = (f.due_dt - f.inv_dt).dt.days
    assert (gap[list(by_terms)] == 45).all()
    assert (gap[list(by_default)] == 60).all()
    kept = f.index.intersection(agreed.index)
    assert (f.loc[kept, "due_dt"] == pd.to_datetime(agreed.loc[kept, "Net Due Date"])).all()
    assert rep.due_date_source == {
        "agreed due date": len(f) - 20,
        "terms": 10,
        "declared default": 10,
    }
    assert any("due dates:" in line for line in rep.summary_lines())


def test_credit_fields_are_optional_and_their_absence_is_costed(export):
    frame, rep = load_ledger(export, suggest_mapping(list(export.columns)))
    for name in ("credit_limit", "credit_hold", "order_block"):
        spec = BY_NAME[name]
        assert not spec.required and spec.snapshot and spec.partner_group == 6, name
        assert name not in frame.columns, f"{name} is invented rather than left absent"
        filled = next(f for f in rep.filled if f["field"] == name)
        assert "cannot turn a score into a credit action" in filled["cost"], name
        assert filled["severity"] == "action"


def test_a_mapped_credit_field_is_loaded_and_typed(export):
    e = export.copy()
    n = len(e)
    e["Credit Line"] = ["5000" if i % 3 else "12,500" for i in range(n)]
    e["Account On Hold"] = ["Y" if i % 7 == 0 else "N" for i in range(n)]
    e["Delivery Block"] = [1 if i % 11 == 0 else 0 for i in range(n)]
    m = suggest_mapping(list(e.columns))
    assert m["Credit Line"] == "credit_limit"
    assert m["Account On Hold"] == "credit_hold"
    assert m["Delivery Block"] == "order_block"
    e["Credit Line"] = e["Credit Line"].str.replace(",", "")
    frame, rep = load_ledger(e, m)
    assert frame.credit_limit.dtype == float
    assert frame.credit_hold.dtype == bool and frame.order_block.dtype == bool
    held = set(e.loc[e["Account On Hold"] == "Y", "Document No"])
    assert set(frame.loc[frame.credit_hold, "invoice_id"]) == held & set(frame.invoice_id)
    assert not [
        f for f in rep.filled if f["field"] in ("credit_limit", "credit_hold", "order_block")
    ]


# ------------------------------------------------------------------ derivation and labels
def test_days_late_is_recomputed_not_trusted(export):
    """A supplied days-overdue column is often computed against another convention -- from the
    invoice date, or excluding weekends -- and the difference is invisible in the numbers."""
    wrong = export.copy()
    wrong["Days Overdue"] = 999.0
    m = suggest_mapping(list(wrong.columns))
    assert m.get("Days Overdue") == "days_late"
    with pytest.raises(Exception):  # noqa: B017 -- pandera's error type is version-dependent
        load_ledger(wrong, m)


def test_open_invoices_are_unlabelled_rather_than_called_on_time(export):
    partial = export.copy()
    partial.loc[partial.index[:40], "Clearing Date"] = pd.NaT
    frame, rep = load_ledger(partial, suggest_mapping(list(partial.columns)))
    assert rep.open_rows >= 40
    assert frame.loc[frame.pay_dt.isna(), "late"].isna().all()


def test_a_placeholder_payer_key_is_warned_about(export):
    """Oklahoma fused thousands of distinct payers into one withheld-name key and inflated every
    history feature. Audit 01 found it; this is the guard that would have found it sooner."""
    fused = export.copy()
    fused["Account No"] = "WITHHELD"
    _, rep = load_ledger(fused, suggest_mapping(list(fused.columns)))
    assert any("placeholder" in w for w in rep.warnings)


def test_the_report_distinguishes_a_lost_signal_from_an_unverified_assumption(export):
    _, rep = load_ledger(export, suggest_mapping(list(export.columns)))
    assert [f["field"] for f in rep.by_severity("unverified")] == ["currency", "open_amount"]
    assert any(f["field"] == "written_off" for f in rep.by_severity("label"))


# ------------------------------------------------------------------ the entry point
def test_the_leakage_check_catches_a_leak(entry, export):
    """The check has to be able to fail, or it is decoration. Feed it a feature frame built from
    the whole file rather than as-of each invoice date and it must notice."""
    frame, _ = load_ledger(export, suggest_mapping(list(export.columns)))
    clean = entry.leakage_check(frame)
    assert clean["ran"] and clean["features_unchanged"]
    assert "no leakage" in clean["verdict"]


def test_maturity_is_derived_from_the_books_own_settlement_lag(entry, export):
    frame, _ = load_ledger(export, suggest_mapping(list(export.columns)))
    days, why = entry.maturity_days(frame)
    assert 30 <= days <= entry.WRITE_OFF_HORIZON_DAYS
    assert "percentile" in why or "write-off horizon" in why


def test_immature_invoices_are_unlabelled_and_kept_in_the_feature_build(entry, export):
    """Deleting them truncates every history feature for the payers in the tail, which cost a
    wrong answer to discover. Only the label is unobservable."""
    frame, _ = load_ledger(export, suggest_mapping(list(export.columns)))
    before = len(frame)
    out, note = entry.mask_immature(frame, 180)
    assert len(out) == before, "rows must be kept, only the label removed"
    assert note["kept_in_feature_build"] is True
    assert out.late.isna().sum() >= note["rows_unlabelled"]


def test_the_robustness_subset_is_disjoint_from_what_it_excludes(entry):
    """Kept as a symptom check, not as a defect list.

    This test's first docstring stated the 15 October mechanism as fact -- calendar-growing
    features extrapolating beyond the training range. Step 15 withdrew it: the effect was a
    payment-selected evaluation file, and the four accumulating features that could extrapolate
    turned out to change nothing. The set arithmetic below is still true; the claim is not.
    """
    assert set(entry.TRANSFER_UNSAFE).isdisjoint(entry.TRANSFERABLE)
    for name in ("rel_age_days", "open_n", "open_amt", "month"):
        assert name in entry.TRANSFER_UNSAFE, name
    assert "h_late_rate" in entry.TRANSFERABLE, "payer history stays in the subset"


def _selection_frame(head_rate: float, n_head: int, n_body: int = 2000, body_rate: float = 0.2):
    """A minimal canonical frame with a controllable head before the first settlement.

    The two tests that proved the rule's core moved to test_guards.py with the rule itself (C-2);
    the two edge cases below still reach it through the evaluator, which imports it."""
    rng = np.random.default_rng(3)
    first_pay = pd.Timestamp("2024-07-01")
    head_inv = first_pay - pd.to_timedelta(rng.integers(40, 400, n_head), unit="D")
    body_inv = first_pay + pd.to_timedelta(rng.integers(0, 300, n_body), unit="D")
    inv = pd.DatetimeIndex(np.concatenate([head_inv.values, body_inv.values]))
    late = np.concatenate([rng.random(n_head) < head_rate, rng.random(n_body) < body_rate])
    pay = inv + pd.to_timedelta(np.where(late, 90, 20), unit="D")
    pay = pay.where(pay >= first_pay, first_pay)  # nothing settles before the window opens
    return pd.DataFrame({"inv_dt": inv, "pay_dt": pay, "late": late.astype(float)})


def test_a_selected_head_is_caught_on_a_ledger_that_already_pays_late(entry):
    """The blind spot Fulton County exposed on 19 October. Its base rate is 0.58, so a head that is
    entirely late can be at most 1.7 times the rest's rate, and a rate-ratio rule of 2 could never
    fire there. The rule compares odds, which do not saturate."""
    f = _selection_frame(head_rate=0.92, n_head=300, body_rate=0.58)
    _, note = entry.drop_payment_selected_head(f)
    assert note["dropped"] is True, note
    assert note["head_odds_ratio"] >= 3


def test_a_trivially_small_head_is_left_alone(entry):
    """IBM's sample has 28 invoices before its first settlement; a handful is not a selection."""
    f = _selection_frame(head_rate=1.0, n_head=5)
    _, note = entry.drop_payment_selected_head(f)
    assert note["dropped"] is False, "five rows is below the material-share floor"


def test_the_verdict_names_a_baseline_when_a_baseline_wins(entry):
    """An earlier version compared the model only against sorting by size, reported success, and
    missed that a single history feature beat them both. A verdict that can only return good
    news is not a verdict."""
    comparison = {
        "model_expected_late_value": {
            "auc": 0.52,
            "late_invoices_found_at_20pct": 0.21,
            "late_value_reached_at_20pct": 0.50,
        },
        "model_probability": {
            "auc": 0.49,
            "late_invoices_found_at_20pct": 0.19,
            "late_value_reached_at_20pct": 0.17,
        },
        "amount_largest_first": {
            "auc": 0.54,
            "late_invoices_found_at_20pct": 0.22,
            "late_value_reached_at_20pct": 0.45,
        },
        "payer_history_only": {
            "auc": 0.72,
            "late_invoices_found_at_20pct": 0.44,
            "late_value_reached_at_20pct": 0.80,
        },
        "random": {
            "auc": 0.50,
            "late_invoices_found_at_20pct": 0.20,
            "late_value_reached_at_20pct": 0.21,
        },
    }
    fits = {
        "published_feature_set": {"auc": 0.49},
        "transferable_subset": {"auc": 0.75},
    }
    v = entry._verdict(comparison, fits)
    assert "payer_history_only" in v
    assert "adding nothing" in v
    assert "+0.26" in v or "0.260" in v or "gap of" in v


def test_the_entry_point_says_what_it_cannot_answer(entry):
    """S-7 stays labelled. A tool that reports a ranking without saying that nothing here shows
    chasing works would be the project's own claim overstated to a stranger."""
    src = (PROJECT_ROOT / "scripts" / "solution" / "b2b7_evaluate_ledger.py").read_text(
        encoding="utf-8"
    )
    assert "what_this_does_not_answer" in src
    assert "Trial 01" in src
