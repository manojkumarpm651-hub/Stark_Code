"""Measuring whether chasing works (C-9): Trial 01's assignment and analysis, tested.

Trial 01's assumptions are in reports/b2b7/plans/trial.json: a control late share of 0.489, 158
invoices per arm per cycle, at least three cycles, and -- the effect the cost case assumes -- the
central scenario's 0.1222. The tests plant that effect in generated outcomes and ask the analysis
to find it, at the power the protocol states.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from shironeko.cycles import CycleStore
from shironeko.measure import (
    ARMS,
    CONTACT_EVENTS,
    HELD_OUT,
    NOT_EVIDENCE,
    POWER,
    ContactLogError,
    analyse,
    assign,
    estimate,
    mde_rate,
    read_contact_log,
)

CONTROL, PER_ARM, CYCLES, EFFECT = 0.489, 158, 3, 0.1222


def _list(n_payers: int = 60, seed: int = 0, giants=(), prefix: str = "") -> pd.DataFrame:
    """A work list: payers with one to eight open invoices each, ranked by probability."""
    rng = np.random.default_rng(seed)
    sizes = rng.integers(1, 9, n_payers)
    cust = np.repeat([f"P{i:03d}" for i in range(n_payers)], sizes)[rng.permutation(sizes.sum())]
    n = len(cust)
    w = pd.DataFrame(
        {
            "rank": np.arange(1, n + 1),
            "invoice_id": [f"{prefix}INV{i:05d}" for i in range(n)],
            "customer_id": cust,
            "p_late": np.sort(rng.random(n))[::-1],
            "giant": False,
        }
    )
    w.loc[list(giants), "giant"] = True
    return w


def _trial_store(
    tmp_path, *, cycles: int, effect: float, seed: int = 0, hold_contacted: float = 0.0
):
    """A store holding ``cycles`` trial cycles, and a ledger whose outcomes carry ``effect``.

    Every payer has its own late share around Trial 01's control rate; chasing lowers it by
    ``effect``. A share ``hold_contacted`` of held invoices is contacted anyway, in the log.
    """
    rng = np.random.default_rng(seed)
    store = CycleStore(tmp_path / "store")
    top_k = int(2 * PER_ARM / (1 - 0.1)) + 2  # the held-out tenth of payers takes its share
    ledger, contacts = [], []
    for k in range(cycles):
        as_of = pd.Timestamp("2025-01-31") + pd.DateOffset(months=k)
        lst = _list(n_payers=110, seed=seed * 100 + k, prefix=f"K{k}-")
        cid = f"{as_of:%Y-%m-%d}-trial{k}"
        export = tmp_path / f"export_{k}.csv"
        export.write_text(f"cycle {k}\n", encoding="utf-8")
        cycle = store.begin(as_of, export)
        w = assign(lst, top_k=top_k, seed=seed + 1, cycle_id=cycle.cycle_id)
        cycle.record({"action": "score"}, None, "model", None, maturity_days=10)
        cycle.save_list(w)
        cycle.close()
        base = {p: rng.uniform(CONTROL - 0.2, CONTROL + 0.2) for p in w.customer_id.unique()}
        p = w.customer_id.map(base) - effect * (w.arm == "contact")
        late = rng.random(len(w)) < p.clip(0, 1)
        due = as_of + pd.Timedelta(10, unit="D")
        ledger.append(
            pd.DataFrame(
                {
                    "invoice_id": w.invoice_id,
                    "customer_id": w.customer_id,
                    "inv_dt": due - pd.Timedelta(30, unit="D"),
                    "due_dt": due,
                    "pay_dt": np.where(
                        late, due + pd.Timedelta(20, unit="D"), due - pd.Timedelta(2, unit="D")
                    ),
                    "written_off": 0,
                    "disputed": 0,
                    "amount": 1000.0,
                }
            )
        )
        chased = (w.arm == "contact") | ((w.arm == "hold") & (rng.random(len(w)) < hold_contacted))
        contacts.append(
            pd.DataFrame(
                {
                    "invoice_id": w.invoice_id[chased],
                    "customer_id": w.customer_id[chased],
                    "event_dt": as_of + pd.Timedelta(3, unit="D"),
                    "event": "reminder",
                    "arm": w.arm[chased],
                    "cycle_id": cycle.cycle_id,
                }
            )
        )
        del cid
    if hold_contacted:
        for k, c in enumerate(contacts):
            c.to_csv(store.root / "contacts" / f"contacts_{k}.csv", index=False)
    ledger = pd.concat(ledger, ignore_index=True)
    ledger["pay_dt"] = pd.to_datetime(ledger.pay_dt)
    return store, ledger


def _simulated_rows(effect: float, rng: np.random.Generator) -> pd.DataFrame:
    """One trial's analysable rows, generated directly: three cycles of 158 per arm."""
    n = CYCLES * 2 * PER_ARM
    payer = rng.integers(0, 240, n)
    base = rng.uniform(CONTROL - 0.2, CONTROL + 0.2, 240)[payer]
    order = pd.Series(rng.random(n)).groupby(payer).rank(method="first").to_numpy()
    flip = rng.integers(0, 2, 240)[payer]
    arm = np.where((order + flip) % 2 == 0, "contact", "hold")
    late = rng.random(n) < (base - effect * (arm == "contact")).clip(0, 1)
    return pd.DataFrame(
        {"customer_id": payer.astype(str), "arm": arm, "days_late": np.where(late, 20.0, 0.0)}
    )


# ------------------------------------------------------------------ assignment
def test_assignment_is_balanced_within_each_payer():
    w = assign(_list(), top_k=200, seed=7, cycle_id="2025-01-31-abc")
    assert (w.loc[w["rank"] > 200, "arm"] == "").all(), "only the top of the list is in the trial"
    trial = w[w.arm.isin(ARMS)]
    for payer, g in trial.groupby("customer_id"):
        if len(g) >= 2:
            assert abs((g.arm == "contact").sum() - (g.arm == "hold").sum()) <= 1, payer
    out = w[w.arm == HELD_OUT]
    assert len(out), "the protocol's spillover check holds a tenth of payers out entirely"
    top = w[w["rank"] <= 200]
    for payer in out.customer_id.unique():
        assert (top.loc[top.customer_id == payer, "arm"] == HELD_OUT).all()


def test_assignment_is_reproducible_from_its_recorded_seed():
    lst = _list(seed=4)
    a = assign(lst, top_k=150, seed=11, cycle_id="2025-02-28-def")
    b = assign(lst, top_k=150, seed=11, cycle_id="2025-02-28-def")
    pd.testing.assert_series_equal(a.arm, b.arm)
    assert (a.trial_seed == 11).all() and (a.trial_cycle == "2025-02-28-def").all()
    assert not a.arm.equals(assign(lst, top_k=150, seed=12, cycle_id="2025-02-28-def").arm)


def test_giants_are_never_assigned_to_hold():
    """FL-5: holding a large invoice to measure an effect can cost more than the trial is worth."""
    for seed in range(5):
        lst = _list(seed=seed, giants=(0, 3, 10, 50, 120))
        w = assign(lst, top_k=150, seed=seed, cycle_id=f"c{seed}")
        g = w[w.giant]
        assert not g.arm.isin(["hold", HELD_OUT]).any()
        assert (g.arm == "").all(), "giants stay outside the trial and are chased as usual"
        giant_payers = set(g.loc[g["rank"] <= 150, "customer_id"])
        assert not giant_payers & set(w.loc[w.arm == HELD_OUT, "customer_id"])


def test_only_invoices_that_can_still_be_paid_on_time_are_assigned():
    """FL-14: an invoice already past terms plus grace is late whatever a collector does."""
    lst = _list(seed=6)
    lst["days_to_due"] = np.where(lst.index % 3 == 0, -10, np.where(lst.index % 3 == 1, -3, 12))
    strict = assign(lst, top_k=60, seed=5, cycle_id="c", grace_days=0)  # of ~94 that can respond
    assert (strict.loc[strict.days_to_due < 0, "arm"] == "").all()
    assert (strict.arm != "").sum() == 60, "top_k counts the invoices that can still respond"
    lenient = assign(lst, top_k=60, seed=5, cycle_id="c", grace_days=5)
    assert (lenient.loc[lenient.days_to_due == -3, "arm"] != "").any(), "inside the grace period"
    assert (lenient.loc[lenient.days_to_due == -10, "arm"] == "").all()


def test_invoices_the_analysis_excludes_are_never_assigned():
    """FL-15: disputed invoices crowd the top of a list and the analysis drops them by its rule."""
    lst = _list(seed=8)
    disputed = set(lst.invoice_id.iloc[::3])
    w = assign(lst, top_k=90, seed=2, cycle_id="c", exclude=disputed)
    assert (w.loc[w.invoice_id.isin(disputed), "arm"] == "").all()
    assert (w.arm != "").sum() == 90, "top_k counts the invoices the analysis will keep"


# ------------------------------------------------------------------ the contact log
def test_a_contact_log_with_an_unknown_event_is_refused(tmp_path):
    rows = {
        "invoice_id": ["INV1", "INV2"],
        "customer_id": ["P1", "P1"],
        "event_dt": ["2025-01-02", "2025-01-03"],
        "event": ["reminder", "email blast"],
        "arm": ["contact", "contact"],
        "cycle_id": ["c1", "c1"],
    }
    bad = tmp_path / "bad.csv"
    pd.DataFrame(rows).to_csv(bad, index=False)
    with pytest.raises(ContactLogError) as e:
        read_contact_log(bad)
    assert "email_blast" in str(e.value)
    assert all(ev in str(e.value) for ev in CONTACT_EVENTS), "the refusal names the four allowed"

    good = tmp_path / "good.csv"
    pd.DataFrame({**rows, "event": ["reminder", "Promise To Pay"]}).to_csv(good, index=False)
    assert list(read_contact_log(good).event) == ["reminder", "promise_to_pay"]
    with pytest.raises(ContactLogError, match="no list ever held"):
        read_contact_log(good, held={"INV1"})


# ------------------------------------------------------------------ the analysis
def test_the_analysis_refuses_to_report_before_the_minimum_cycles(tmp_path):
    store, ledger = _trial_store(tmp_path, cycles=2, effect=EFFECT)
    res = analyse(store, ledger, grace_days=0, maturity_days=10)
    assert res["reported"] is False and res["matured_cycles"] == 2
    assert "needs 3" in res["refused"]
    assert "p_value" not in str(res), "a refusal, not a p-value"


def test_the_analysis_recovers_a_known_effect_on_a_synthetic_ledger(tmp_path):
    """Planted at the size the cost case assumes, the effect is found -- end to end through a store
    once, and across two hundred generated trials at no less than the protocol's stated power."""
    store, ledger = _trial_store(tmp_path, cycles=CYCLES, effect=EFFECT, seed=1)
    res = analyse(store, ledger, grace_days=0, maturity_days=10)
    assert res["reported"] is True and res["matured_cycles"] == CYCLES
    prim = res["primary"]
    assert prim["significant"] and prim["ci95"][0] <= EFFECT <= prim["ci95"][1], prim
    assert min(prim["n_contact"], prim["n_hold"]) >= CYCLES * PER_ARM * 0.9

    rng = np.random.default_rng(2026)
    found = [estimate(_simulated_rows(EFFECT, rng))["significant"] for _ in range(200)]
    assert np.mean(found) >= POWER, np.mean(found)
    # and at the smallest effect three cycles were sized to detect, the power is the stated one
    mde = mde_rate(CONTROL, CYCLES * PER_ARM)
    at_mde = [estimate(_simulated_rows(mde, rng))["significant"] for _ in range(200)]
    assert 0.70 <= np.mean(at_mde) <= 0.95, (mde, np.mean(at_mde))


def test_the_analysis_reports_compliance_beside_the_estimate(tmp_path):
    store, ledger = _trial_store(
        tmp_path, cycles=CYCLES, effect=EFFECT, seed=3, hold_contacted=0.25
    )
    res = analyse(store, ledger, grace_days=0, maturity_days=10)
    comp = res["compliance"]
    assert comp["measured"] is True
    assert comp["held_invoices_contacted_anyway"] == pytest.approx(0.25, abs=0.05)
    assert comp["contact_invoices_contacted"] == 1.0
    # intention-to-treat: a held invoice contacted anyway is still analysed in the hold arm
    lists = pd.concat(store.list_of(r["cycle_id"]) for r in store.cycles())
    assert res["primary"]["n_hold"] == int((lists.arm == "hold").sum())
    assert res["spillover"]["measured"] is True


def test_a_null_result_reports_what_it_could_have_detected():
    """FL-11: three cycles cannot rule out the pessimistic effect, so a null must say so."""
    payers = [f"P{i:03d}" for i in range(100)]
    rows = pd.DataFrame(
        {
            "customer_id": np.repeat(payers, 4),
            "arm": ["contact", "contact", "hold", "hold"] * 100,
            "days_late": [20.0, 0.0, 20.0, 0.0] * 100,
        }
    )
    res = estimate(rows)
    assert res["effect_pts"] == 0 and not res["significant"]
    assert res["mde_pts"] > 0
    assert NOT_EVIDENCE in res["reading"] and f"{res['mde_pts']:.1%}" in res["reading"]
