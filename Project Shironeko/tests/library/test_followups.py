"""The follow-ups a cycle writes beside its list (step 63, FL-72): the reminders before due and the
statutory sums -- the Act's bands and its interest, the reminders' window and order, what is held
back and why, and the file a spreadsheet cannot run."""

from __future__ import annotations

import pandas as pd
import pytest
from shironeko import followups as f

AS_OF = "2026-11-07"


def _list(rows: list[dict]) -> pd.DataFrame:
    """A ranked list as the cycle hands it on: the work list's own columns the follow-ups read."""
    base = {"customer_id": "c", "amount": 500.0, "p_late": 0.5, "arm": ""}
    out = pd.DataFrame([{**base, **r} for r in rows])
    out["rank"] = range(1, len(out) + 1)
    out["due_dt"] = pd.to_datetime(out["due_dt"])
    return out


def test_the_fixed_sum_follows_the_acts_three_bands():
    """Section 5A: GBP 40 for a debt under 1,000, 70 under 10,000, 100 from 10,000 -- each band's
    edge in the band above it."""
    assert [f.fixed_sum(x) for x in (0.01, 999.99, 1_000.0, 9_999.99, 10_000.0, 2e6)] == [
        40.0,
        40.0,
        70.0,
        70.0,
        100.0,
        100.0,
    ]


def test_the_reference_rate_is_bank_rate_on_the_eve_of_each_half_year():
    """Each half-year's rate is the one in force at the close of 31 December or 30 June, worked from
    the changes as the Bank records them -- here held to the same table derived by hand from them --
    and none is given for a half-year before the first change read or not yet begun."""
    assert f.REFERENCE_RATES == {
        "2019-01-01": 0.0075,
        "2019-07-01": 0.0075,
        "2020-01-01": 0.0075,
        "2020-07-01": 0.0010,
        "2021-01-01": 0.0010,
        "2021-07-01": 0.0010,
        "2022-01-01": 0.0025,
        "2022-07-01": 0.0125,
        "2023-01-01": 0.0350,
        "2023-07-01": 0.0500,
        "2024-01-01": 0.0525,
        "2024-07-01": 0.0525,
        "2025-01-01": 0.0475,
        "2025-07-01": 0.0425,
        "2026-01-01": 0.0375,
        "2026-07-01": 0.0375,
    }
    dates = [pd.Timestamp(d) for d, _ in f.BANK_RATE_CHANGES]
    assert dates == sorted(dates) and dates[-1] <= pd.Timestamp(f.REFERENCE_RATES_READ)
    assert f.reference_rate("2018-12-31") is None and f.reference_rate("2027-01-01") is None


def test_interest_runs_from_the_day_after_due_at_the_rate_of_the_half_year_it_began_in():
    """Simple interest by the day on a 365-day year, at 8 % over the reference rate for the
    half-year of the day after the due date -- kept for the whole debt however Bank Rate moves."""
    # due 29 June: interest begins 30 June, in the first half of 2025, at 4.75 % + 8 %
    assert f.statutory_interest(1_000.0, "2025-06-29", "2025-07-09") == (3.49, 0.1275)
    # due 30 June: interest begins 1 July, in the second half, at 4.25 % + 8 %
    assert f.statutory_interest(1_000.0, "2025-06-30", "2025-07-10") == (3.36, 0.1225)
    # the first half's rate still, eight months on and two Bank Rate changes later
    assert f.statutory_interest(1_000.0, "2025-06-29", "2026-02-28")[1] == 0.1275
    # nothing accrues on the due date itself, or before it
    assert f.statutory_interest(1_000.0, AS_OF, AS_OF) == (0.0, 0.1175)
    assert f.statutory_interest(1_000.0, "2026-11-20", AS_OF) == (0.0, 0.1175)
    # no rate tabulated for the half-year: no interest worked out, and no rate claimed
    assert f.statutory_interest(1_000.0, "2018-11-30", AS_OF) == (None, None)


def test_the_reminders_are_the_invoices_falling_due_before_the_next_cycle_likeliest_first():
    """Due between the cycle's date and the window's end, ordered by the chance of being paid late,
    each reminded the day before it falls due -- or on the cycle's date, if that day has passed; the
    overdue follow in the list's own order, and an invoice with no due date is on neither."""
    wl = _list(
        [
            {"invoice_id": "late-2", "due_dt": "2026-10-01", "p_late": 0.95},
            {"invoice_id": "today", "due_dt": "2026-11-07", "p_late": 0.30},
            {"invoice_id": "week", "due_dt": "2026-11-14", "p_late": 0.80},
            {"invoice_id": "beyond", "due_dt": "2026-11-15", "p_late": 0.99},
            {"invoice_id": "late-1", "due_dt": "2026-11-06", "p_late": 0.10},
            {"invoice_id": "tomorrow", "due_dt": "2026-11-08", "p_late": 0.60},
            {"invoice_id": "undated", "due_dt": None, "p_late": 0.70},
        ]
    )
    fu = f.followups(wl, AS_OF)
    assert list(fu.invoice_id) == ["week", "tomorrow", "today", "late-2", "late-1"]
    remind = fu[fu.follow_up == f.REMIND]
    assert list(remind.remind_on) == ["2026-11-13", AS_OF, AS_OF]
    assert remind[["days_overdue", "statutory_fixed_sum", "statutory_total"]].isna().all().all()
    assert list(fu[fu.follow_up == f.CLAIM].days_overdue) == [37, 1]
    # a wider window, as when the last cycle came a fortnight before this one, reaches further
    assert "beyond" in set(f.followups(wl, AS_OF, within_days=14).invoice_id)


def test_the_window_reaches_as_far_as_the_last_cycle_came_before_this_one():
    assert f.remind_within(AS_OF, None) == f.REMIND_WITHIN_DAYS == 7
    assert f.remind_within(AS_OF, "2026-11-04") == 7, "a week at the least"
    assert f.remind_within(AS_OF, "2026-10-07") == 31


def test_an_invoice_the_trial_holds_or_in_dispute_gets_neither_a_reminder_nor_a_sum():
    """Both are contacts with the payer: a held invoice is on the file, marked held, as it is on the
    list (FL-21), and a disputed one is marked in dispute -- neither with a date or a sum."""
    wl = _list(
        [
            {"invoice_id": "held-soon", "due_dt": "2026-11-09", "arm": "hold"},
            {"invoice_id": "held-late", "due_dt": "2026-10-09", "arm": "hold"},
            {"invoice_id": "disputed-soon", "due_dt": "2026-11-09"},
            {"invoice_id": "disputed-late", "due_dt": "2026-10-09"},
            {"invoice_id": "contact", "due_dt": "2026-10-09", "arm": "contact"},
        ]
    )
    fu = f.followups(wl, AS_OF, disputed=["disputed-soon", "disputed-late"]).set_index("invoice_id")
    assert fu.loc[["held-soon", "held-late"], "follow_up"].eq(f.HELD).all()
    assert fu.loc[["disputed-soon", "disputed-late"], "follow_up"].eq(f.DISPUTED).all()
    stopped = fu.loc[["held-soon", "held-late", "disputed-soon", "disputed-late"]]
    assert stopped[["remind_on", "statutory_fixed_sum", "statutory_interest"]].isna().all().all()
    assert fu.loc["held-late", "basis"].startswith("the trial holds it")
    assert fu.loc["contact", "follow_up"] == f.CLAIM, "only the hold arm is held back"
    assert f.summary(fu.reset_index())["held_by_the_trial"] == 2


def test_the_sums_are_worked_on_what_is_still_owed_and_only_in_pounds():
    """The band and the interest follow what the invoice still owes, not its amount; a ledger in
    another currency gets no sum and says why; one naming none is worked as pounds and says so."""
    wl = _list(
        [
            {"invoice_id": "part-paid", "due_dt": "2026-10-07", "amount": 12_000.0},
            {"invoice_id": "settled", "due_dt": "2026-10-07", "amount": 900.0},
        ]
    )
    owed = {"part-paid": 8_000.0, "settled": 0.0}
    gbp = f.followups(wl, AS_OF, currency="GBP", outstanding=owed).set_index("invoice_id")
    row = gbp.loc["part-paid"]
    assert (row.outstanding, row.statutory_fixed_sum) == (8_000.0, 70.0)
    assert row.statutory_interest == round(8_000.0 * 0.1175 * 31 / 365, 2) == 79.84
    assert row.statutory_total == round(70.0 + 79.84, 2)
    assert "names no currency" not in row.basis and "UK law" in row.basis
    assert gbp.loc["settled", "follow_up"] == f.NO_CLAIM
    assert gbp.loc["settled", "basis"] == "nothing is still owed on it"

    unnamed = f.followups(wl, AS_OF, outstanding=owed).set_index("invoice_id")
    assert unnamed.loc["part-paid", "statutory_total"] == row.statutory_total
    assert unnamed.loc["part-paid", "basis"].endswith(
        "worked out as pounds: the ledger names no currency"
    )

    usd = f.followups(wl, AS_OF, currency="usd", outstanding=owed).set_index("invoice_id")
    assert usd.follow_up.eq(f.NO_CLAIM).all() and usd.statutory_total.isna().all()
    assert usd.loc["part-paid", "basis"] == "the ledger is in USD: the Act's sums are in pounds"
    assert f.assumption("usd").startswith("follow-ups: no statutory sums -- the ledger is in USD")
    assert "the ledger naming no currency" in f.assumption(None)
    assert "as the ledger says" in f.assumption(" GBP ")


def test_an_invoice_whose_half_year_has_no_rate_keeps_its_fixed_sum_and_says_why():
    fu = f.followups(_list([{"invoice_id": "old", "due_dt": "2018-11-30"}]), AS_OF)
    row = fu.iloc[0]
    assert (row.follow_up, row.statutory_fixed_sum, row.statutory_total) == (f.CLAIM, 40.0, 40.0)
    assert pd.isna(row.statutory_interest) and pd.isna(row.statutory_interest_rate)
    assert "no reference rate is tabulated" in row.basis
    assert f.summary(fu)["interest_not_worked_out"] == 1


def test_the_file_cannot_run_as_a_formula_and_reads_back_as_written(tmp_path):
    """R-19: a text cell that starts like a formula is written quoted, and read back as it was; the
    sums read back add up to what the cycle summed."""
    wl = _list(
        [
            {"invoice_id": "=HYPERLINK(1)", "customer_id": "+44", "due_dt": "2026-11-01"},
            {"invoice_id": "@SUM(A1)", "customer_id": "-7", "due_dt": "2026-11-09"},
        ]
    )
    fu = f.followups(wl, AS_OF)
    path = f.write_followups(fu, tmp_path)
    assert path.name == f.FILE
    raw = pd.read_csv(path, dtype=str)
    for col in ("invoice_id", "customer_id"):
        assert raw[col].str[0].eq("'").all(), col
    back = f.read_followups(path)
    assert list(back.columns) == list(f.FOLLOWUP_COLUMNS)
    assert list(back.invoice_id) == list(fu.invoice_id)
    assert list(back.customer_id) == list(fu.customer_id)
    assert f.summary(back) == f.summary(fu)
    assert f.read_followups(tmp_path / "none.csv") is None


def test_the_summary_adds_up_the_files_own_rows():
    wl = _list(
        [
            {"invoice_id": "a", "due_dt": "2026-11-01", "amount": 999.99},
            {"invoice_id": "b", "due_dt": "2026-10-07", "amount": 10_000.0},
            {"invoice_id": "c", "due_dt": "2026-11-10"},
            {"invoice_id": "d", "due_dt": "2026-10-07", "arm": "hold"},
        ]
    )
    fu = f.followups(wl, AS_OF)
    s = f.summary(fu)
    claims = fu[fu.follow_up == f.CLAIM]
    assert (s["to_remind"], s["overdue_with_a_sum"], s["held_by_the_trial"]) == (1, 2, 1)
    assert s["fixed_sums"] == 140.0 == claims.statutory_fixed_sum.sum()
    assert s["interest"] == pytest.approx(claims.statutory_interest.sum())
    assert set(fu.follow_up) <= set(f.FOLLOW_UPS)


def test_an_empty_list_has_no_follow_ups():
    empty = _list([{"invoice_id": "x", "due_dt": "2026-11-01"}]).iloc[0:0]
    fu = f.followups(empty, AS_OF)
    assert fu.empty and list(fu.columns) == list(f.FOLLOWUP_COLUMNS)
    assert f.summary(fu)["to_remind"] == 0


def test_each_cycle_writes_its_follow_ups_beside_its_list(cycle_run):
    """On the shared two-cycle store: the file last among each cycle's files, its assumption among
    what the cycle assumed, its sums in the sealed record, every row a row of the list at the list's
    own rank -- and the second cycle, a month after the first, reminding a month ahead."""
    from shironeko.cycles import CycleStore

    store = CycleStore(cycle_run.store)
    records = store.cycles()
    for rec in records:
        fu = f.read_followups(cycle_run.store / "outputs" / rec["cycle_id"] / f.FILE)
        assert fu is not None and len(fu) and rec["report"]["list_files"][-1] == f.FILE
        assert f.assumption(rec["load"]["currency"]) in rec["report"]["assumed"]
        kept = {
            k: v for k, v in rec["followups"].items() if k not in ("remind_within_days", "file")
        }
        assert kept == f.summary(fu)
        on_list = store.list_of(rec["cycle_id"]).astype({"invoice_id": str})
        rows = fu.merge(on_list[["invoice_id", "rank"]], on="invoice_id", suffixes=("", "_list"))
        assert len(rows) == len(fu) and rows["rank"].eq(rows["rank_list"]).all()
    assert [r["followups"]["remind_within_days"] for r in records] == [7, 31]
