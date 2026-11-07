"""The cycle's edge over sorting by size at every depth (phase D6, step 60; Design 08, V-14).

The edge at a fifth is what every report, document and chart has read since step 26. Measuring the
curve beside it must change none of its figures, so the function as it stood before step 60 is kept
here, word for word, and the two are compared on generated outcomes, scores and amounts.
"""

from __future__ import annotations

import numpy as np
import pytest
from shironeko.cycle import DEPTH, DEPTHS, MIN_TOP, edge_over_size

FIGURES = (
    "late_found_model",
    "late_found_size",
    "edge_late_found",
    "late_value_model",
    "late_value_size",
    "edge_late_value",
)


def _before(y, p, amount, *, depth: float = DEPTH) -> dict:
    """edge_over_size as it stood before step 60 (src/shironeko/cycle.py at 16304a4)."""
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    amt = np.asarray(amount, dtype=float)
    if len(y) < 30 or y.sum() in (0, len(y)):
        return {
            "measured": False,
            "why": f"{len(y)} matured invoices with one outcome or too few to compare orderings",
        }
    k = max(1, int(depth * len(y)))

    def found(score):
        top = np.argsort(-score, kind="stable")[:k]
        return float(y[top].sum() / y.sum()), float((y[top] * amt[top]).sum() / (y * amt).sum())

    fm, vm = found(p)
    fs, vs = found(amt)
    return {
        "measured": True,
        "depth": depth,
        "n": int(len(y)),
        "late_rate": round(float(y.mean()), 4),
        "late_found_model": round(fm, 4),
        "late_found_size": round(fs, 4),
        "edge_late_found": round(fm - fs, 4),
        "late_value_model": round(vm, 4),
        "late_value_size": round(vs, 4),
        "edge_late_value": round(vm - vs, 4),
    }


def _book(n: int, seed: int):
    """Outcomes, scores and amounts with some signal in the scores, ties among them, and a long tail
    of amounts -- the shape the cycle's matured invoices have."""
    rng = np.random.default_rng(seed)
    amount = np.round(rng.lognormal(6.0, 1.4, n), 2)
    risk = rng.random(n)
    y = (rng.random(n) < 0.08 + 0.3 * risk).astype(float)
    p = np.round(0.6 * risk + 0.4 * rng.random(n), 2)  # rounded, so many scores tie
    return y, p, amount


@pytest.mark.parametrize(("n", "seed"), [(30, 1), (57, 2), (200, 3), (1_234, 4), (40_000, 5)])
def test_the_edge_at_a_fifth_is_unchanged_by_measuring_every_depth(n, seed):
    """R-52, C-6: every figure edge_over_size returned before step 60 is returned unchanged -- in
    the same order, beside by_depth -- and by_depth's entry at a fifth equals them."""
    y, p, amount = _book(n, seed)
    before, now = _before(y, p, amount), edge_over_size(y, p, amount)
    assert {k: v for k, v in now.items() if k != "by_depth"} == before
    assert [k for k in now if k != "by_depth"] == list(before)
    fifth = [d for d in now["by_depth"] if d["depth"] == DEPTH]
    if max(1, int(DEPTH * n)) >= MIN_TOP:
        assert fifth == [{"depth": DEPTH, **{k: before[k] for k in FIGURES}}]
    else:
        assert fifth == []
    # and where there is nothing to measure, nothing changed either
    for y0 in (np.zeros(n), np.ones(n), np.ones(29)):
        m = len(y0)
        assert edge_over_size(y0, p[:m], amount[:m]) == _before(y0, p[:m], amount[:m])


def test_a_depth_whose_top_holds_too_few_invoices_is_not_measured():
    """FL-68, C-6: by_depth runs from 5 % to all of the list in steps of 5 %; each depth's figures
    equal edge_over_size at that depth alone; a depth whose top holds fewer than ten invoices is
    left out; and at all of the list both orderings find every late invoice, so both edges are
    zero."""
    assert tuple(round(0.05 * i, 2) for i in range(1, 21)) == DEPTHS
    assert DEPTHS[0] == 0.05 and DEPTHS[-1] == 1.0 and MIN_TOP == 10
    y, p, amount = _book(5_000, 7)
    curve = edge_over_size(y, p, amount)["by_depth"]
    assert [d["depth"] for d in curve] == list(DEPTHS)
    for d in curve:
        alone = edge_over_size(y, p, amount, depth=d["depth"])
        assert {k: d[k] for k in FIGURES} == {k: alone[k] for k in FIGURES}, d["depth"]
    every = curve[-1]
    assert every["depth"] == 1.0
    assert every["late_found_model"] == every["late_found_size"] == 1.0
    assert every["late_value_model"] == every["late_value_size"] == 1.0
    assert every["edge_late_found"] == every["edge_late_value"] == 0.0
    # a small book: 5 % of 120 invoices is 6, under ten, so its curve starts at 10 %
    y, p, amount = _book(120, 8)
    small = edge_over_size(y, p, amount)
    assert small["measured"] is True
    depths = [d["depth"] for d in small["by_depth"]]
    assert depths[0] == 0.1 and 0.05 not in depths
    assert all(max(1, int(d * 120)) >= MIN_TOP for d in depths)
    # a book of 30: only the depths whose top holds ten or more -- from a third of it
    y, p, amount = _book(30, 9)
    if y.sum() not in (0, 30):
        assert [d["depth"] for d in edge_over_size(y, p, amount)["by_depth"]] == [
            d for d in DEPTHS if int(d * 30) >= MIN_TOP
        ]
