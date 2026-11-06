# ruff: noqa: E501
"""The window's charts (component C-19, phase D5, built in step 57): Design 07's catalogue drawn
on Tk canvases, held to the rules the design set before any of it was drawn.

Every chart is drawn here from figures shaped as a run report, a register and a reply hold them --
the run reports' aggregates are those of three real cycles on the public Oklahoma example; every
invoice and payer is invented -- and read back from the canvas: what it printed, where its bars
start, how many value axes it drew, what colour each mark is. Skipped where there is no display to
draw on, as the window's own tests are.
"""

from __future__ import annotations

import json
import random
import re

import pytest

tk = pytest.importorskip("tkinter")

from shironeko.gui import charts  # noqa: E402
from shironeko.paths import PROJECT_ROOT, REPORTS  # noqa: E402

from .tkstart import start  # noqa: E402

CHECKS = [
    {
        "name": "base_rate_vs_calibration",
        "value": 0.2062,
        "threshold": 0.119,
        "status": "alarm",
        "reading": "observed 0.252 against 0.209 calibrated (+20.6% relative)",
        "provenance": "drift.json D1",
        "informational": False,
        "sampling_error": 0.0047,
    },
    {
        "name": "prediction_psi",
        "value": 0.2041,
        "threshold": 0.25,
        "status": "warn",
        "reading": "the score distribution has moved",
        "provenance": "audit2.json S-2",
        "informational": True,
        "sampling_error": None,
    },
    {
        "name": "top_decile_calibration",
        "value": 0.003,
        "threshold": 0.047,
        "status": "ok",
        "reading": "top decile predicts 0.603, observes 0.606",
        "provenance": "drift.json",
        "informational": False,
        "sampling_error": 0.006,
    },
    {
        "name": "model_age_days",
        "value": 120,
        "threshold": 365,
        "status": "ok",
        "reading": "trained 2019-01-31, 120 days old",
        "provenance": "drift.json D3",
        "informational": False,
        "sampling_error": None,
    },
]
THRESHOLDS = {
    "base_rate_relative": {"value": 0.119, "source": "drift.json D1"},
    "top_decile_gap": {"value": 0.047, "source": "drift.json, decay by model age"},
    "retrain_every_days": {"value": 365, "source": "drift.json D3"},
}
FIRST = {
    "cycle_id": "2019-01-31-a",
    "status": "list written",
    "as_of": "2019-01-31",
    "rows": 50617,
    "edge_over_size": {"measured": False, "why": "too little matured history to hold any back"},
    "decision": {"action": "train", "reasons": ["the first cycle trains a model"]},
    "monitor": None,
    "outcomes": None,
    "trial": None,
}
SECOND = {
    "cycle_id": "2019-03-31-b",
    "status": "list written",
    "as_of": "2019-03-31",
    "rows": 49249,
    "edge_over_size": {
        "measured": True,
        "n": 172853,
        "late_found_model": 0.4105,
        "late_found_size": 0.2128,
        "edge_late_found": 0.1977,
        "late_value_model": 0.4533,
        "late_value_size": 0.9485,
        "edge_late_value": -0.4952,
    },
    "decision": {
        "action": "recalibrate",
        "reasons": ["confirmed alarm on base_rate_vs_calibration: refit the calibrator (C1, C3)"],
    },
    "thresholds": THRESHOLDS,
    "monitor": {"status": "alarm", "n_scored": 172853, "checks": CHECKS},
    "outcomes": {"rows_on_earlier_lists": 50617, "with_an_outcome": 5566, "late_among_them": 5566},
    "trial": None,
}
LARGEST = [
    {"rank": r, "invoice_id": f"INV-{i}", "customer_id": f"P-{i % 4}", "amount": a, "p_late": p}
    for i, (r, a, p) in enumerate(
        [
            (6008, 8492895.58, 0.41),
            (6332, 6585464.0, 0.33),
            (21985, 4539284.62, 0.21),
            (22321, 3960069.0, 0.21),
            (7690, 3897081.96, 0.31),
            (6381, 3121071.0, 0.33),
            (31666, 3107086.69, 0.10),
            (8376, 2917921.43, 0.29),
            (40001, 1500000.0, 0.06),
            (40002, 1200000.5, 0.07),
            (40003, 900000.0, 0.08),
            (40004, 650000.25, 0.09),
            (40005, 400000.0, 0.04),
        ]
    )
]
REPORT = {
    "cycle_id": "2019-05-31-c",
    "status": "list written",
    "as_of": "2019-05-31",
    "rows": 35686,
    "edge_over_size": {
        "measured": True,
        "n": 319526,
        "late_found_model": 0.4049,
        "late_found_size": 0.2158,
        "edge_late_found": 0.1891,
        "late_value_model": 0.4899,
        "late_value_size": 0.9505,
        "edge_late_value": -0.4606,
    },
    "decision": {
        "action": "score",
        "reasons": ["nothing confirmed alarming and nothing due: score with the model as it is"],
    },
    "thresholds": THRESHOLDS,
    "monitor": {
        "status": "ok",
        "n_scored": 319526,
        "checks": [{**c, "status": "ok"} for c in CHECKS],
    },
    "outcomes": {
        "rows_on_earlier_lists": 99866,
        "with_an_outcome": 31141,
        "late_among_them": 28874,
    },
    "trial": {"hold": 19, "contact": 23},
    "largest_invoices": LARGEST,
}
REPORTS_HELD = [FIRST, SECOND, REPORT]
STATUS = {
    "stages": [
        {"stage": "problem statement", "status": "closed"},
        {"stage": "build", "status": "open"},
        {"stage": "validation with a partner", "status": "retired: no partner"},
        {"stage": "operation", "status": "not started"},
    ],
    "steps": 57,
    "steps_done": 54,
    "steps_retired": 2,
}
PUBLIC = {
    "ledgers": {
        "a": {
            "ledger": "City of Somewhere, payments",
            "evaluated": True,
            "lead_over_size": {
                "late_invoices_found": {
                    "lead": 0.0503,
                    "interval_95": [0.0475, 0.0531],
                    "excludes_zero": True,
                },
                "late_value_reached": {
                    "lead": 0.0106,
                    "interval_95": [0.0091, 0.0123],
                    "excludes_zero": True,
                },
            },
        },
        "b": {
            "ledger": "County of Elsewhere, checks",
            "evaluated": True,
            "lead_over_size": {
                "late_invoices_found": {
                    "lead": 0.012,
                    "interval_95": [-0.004, 0.028],
                    "excludes_zero": False,
                },
                "late_value_reached": {
                    "lead": -0.002,
                    "interval_95": [-0.01, 0.006],
                    "excludes_zero": False,
                },
            },
        },
        "c": {
            "ledger": "State of Nowhere",
            "evaluated": False,
            "refused": "its invoice date is its payment date",
        },
    }
}
LONG = {
    "decay_by_model_age_years": {
        "auc": {
            "0": {"n": 8, "mean_auc": 0.827},
            "1": {"n": 6, "mean_auc": 0.698},
            "2": {"n": 5, "mean_auc": 0.692},
            "8": {"n": 1, "mean_auc": 0.651},
        }
    }
}
FIVE = {
    "decay_by_model_age_years": {
        "auc": {
            "0": {"n": 5, "mean_auc": 0.833},
            "1": {"n": 4, "mean_auc": 0.698},
            "4": {"n": 1, "mean_auc": 0.685},
        }
    }
}
TABLE = [["P-1", 41], ["P-2", 33], ["P-3", 30], ["P-4", 18], ["P-5", 11]]
AMBER = charts.PALETTE["status"]["warning"]["colour"]
NUM = re.compile(r"[+\-]?\d[\d,]*(?:\.\d+)?")


def _points(n: int, seed: int = 7) -> list[dict]:
    """A list of ``n`` rows as the window's model hands them on: rank, amount, chance, value."""
    rng = random.Random(seed)
    out = []
    for rank in range(1, n + 1):
        amount = round(10 ** rng.uniform(0.5, 6.5), 2)
        p = round(rng.random(), 4)
        out.append(
            {
                "rank": rank,
                "amount": amount,
                "p_late": p,
                "expected_late_value": round(amount * p, 2),
            }
        )
    return out


POINTS = _points(3000)


@pytest.fixture(scope="module")
def root():
    r = start(tk.Tk)
    r.withdraw()
    yield r
    r.destroy()


def _canvas(root, width: int = 760) -> tk.Canvas:
    return tk.Canvas(root, width=width, height=10, highlightthickness=0)


def _all(root) -> list[tuple[charts.Chart, tk.Canvas, tuple]]:
    """Every chart in the catalogue, each drawn from what it is given, still: (chart, canvas, given)."""
    drawn = []
    for fn, given, kw in (
        (charts.edge, (REPORT,), {}),
        (charts.health, (REPORT["monitor"]["checks"],), {"scored": REPORT["monitor"]["n_scored"]}),
        (charts.largest, (LARGEST,), {}),
        (charts.risk_map, (POINTS, REPORT["rows"]), {}),
        (charts.decision, (SECOND,), {}),
        (charts.trial, (REPORT,), {}),
        (charts.outcomes, (REPORT,), {}),
        (charts.cycles, (REPORTS_HELD,), {}),
        (charts.headline, (REPORT, REPORTS_HELD), {}),
        (charts.answer_bars, (TABLE,), {}),
        (charts.lifecycle, (STATUS,), {}),
        (charts.public_edge, (PUBLIC,), {}),
        (charts.ageing, (LONG, FIVE), {}),
    ):
        c = _canvas(root)
        chart = fn(c, *given, **kw)
        assert chart is not None, fn.__name__
        drawn.append((chart, c, given + tuple(kw.values())))
    assert sorted(ch.id for ch, _, _ in drawn) == sorted(charts.CATALOGUE)
    return drawn


def _texts(
    c: tk.Canvas, *roles: str, skip: tuple[str, ...] = ("axis", "legend")
) -> list[tuple[int, str]]:
    """The text items a chart drew -- of the roles named, or every role but its scale and legend."""
    out = []
    for i in c.find_withtag("chart"):
        if c.type(i) != "text":
            continue
        tags = c.gettags(i)
        if roles and not any(r in tags for r in roles):
            continue
        if not roles and any(r in tags for r in skip):
            continue
        out.append((i, c.itemcget(i, "text")))
    return out


def _numbers(text: str) -> list[tuple[float, int]]:
    """Every number in a text, with the decimals it is printed to."""
    out = []
    for m in NUM.findall(text.replace(charts.MINUS, "-")):
        t = m.replace(",", "")
        out.append((float(t), len(t.split(".")[1]) if "." in t else 0))
    return out


def _held(*given) -> set[float]:
    """Every figure the inputs hold: each number, and each number written inside their words."""
    raw: set[float] = set()

    def walk(v) -> None:
        if isinstance(v, bool) or v is None:
            return
        if isinstance(v, int | float):
            raw.add(float(v))
        elif isinstance(v, str):
            raw.update(n for n, _ in _numbers(v))
        elif isinstance(v, dict):
            for k, x in v.items():
                walk(k)
                walk(x)
        elif isinstance(v, list | tuple):
            for x in v:
                walk(x)

    walk(given)
    return raw


def _is_held(n: float, dec: int, raw: set[float]) -> bool:
    """Printed at its precision from a figure held -- as it is, or as a share in percent or points."""
    tol = 0.5 * 10**-dec + 1e-9
    return any(abs(a - n) <= tol or abs(a * 100 - n) <= tol for a in raw)


# ------------------------------------------------------------------ the catalogue's own rules
def test_every_chart_draws_only_the_figures_it_is_given(root):
    """R-46, FL-35: drawn from realistic reports, registers and a reply, every number a chart prints
    -- its scale aside -- is one its inputs hold, at the precision it is printed to."""
    for chart, c, given in _all(root):
        raw = _held(*given)
        for _, text in _texts(c):
            for n, dec in _numbers(text):
                assert _is_held(n, dec, raw), (chart.id, text, n)


def test_the_edge_is_two_rows_on_one_scale_with_the_gap_in_points(root):
    """R-46: the list and sorting by size as two dots per row on one 0-100 % axis, for late invoices
    found and late value reached, each gap the report's own figure in points."""
    c = _canvas(root)
    chart = charts.edge(c, REPORT)
    e = REPORT["edge_over_size"]
    assert chart.value_axes == 1 and not chart.empty
    ticks = {t: c.coords(i)[0] for i, t in _texts(c, "axis")}
    x0, x1 = ticks["0%"], ticks["100%"]
    dots = [c.coords(i) for i in c.find_withtag("mark") if c.type(i) == "oval"]
    shares = sorted(round(((a + b) / 2 - x0) / (x1 - x0), 2) for a, _, b, _ in dots)
    held = sorted(
        round(e[k], 2)
        for k in ("late_found_model", "late_found_size", "late_value_model", "late_value_size")
    )
    assert shares == held, "all four dots on the one scale"
    words = [t for _, t in _texts(c, "figure")]
    assert "+18.9 points" in words and f"{charts.MINUS}46.1 points" in words
    assert [r[0] for r in chart.table[1:]] == ["Late invoices found", "Late value reached"]


def test_past_cycles_draw_each_cycles_own_report_on_one_time_axis(root):
    """R-47: a column per cycle from its own rows, the edge from the measured cycles only, each
    cycle's health, and every panel on the one time axis its dates are written under."""
    c = _canvas(root, 900)
    chart = charts.cycles(c, REPORTS_HELD)
    columns = sorted(
        ((c.coords(i)[0] + c.coords(i)[2]) / 2, zero) for i, zero, axis in chart.bars if axis == "y"
    )
    dates = sorted(
        (c.coords(i)[0], t) for i, t in _texts(c, "figure") if re.fullmatch(r"\d{4}-\d\d-\d\d", t)
    )
    assert [t for _, t in dates] == [r["as_of"] for r in REPORTS_HELD]
    assert [round(x) for x, _ in columns] == [round(x) for x, _ in dates], "one time axis"
    counts = {t for _, t in _texts(c, "figure")}
    assert {f"{r['rows']:,}" for r in REPORTS_HELD} <= counts
    blue = [
        i
        for i in c.find_withtag("mark")
        if c.type(i) == "line" and c.itemcget(i, "fill") == charts.BLUE
    ]
    assert len(blue) == 1 and len(c.coords(blue[0])) == 4, "two measured cycles, one line"
    assert [r[3] for r in chart.table[1:]] == [
        "not measured",
        "+19.8 points".replace("-", charts.MINUS),
        "+18.9 points",
    ]
    assert len(_texts(c, "status")) == 8, "four checks for each of the two cycles that ran them"


def test_the_palette_is_the_one_design_07_measured():
    """R-48, D-27: the palette's fingerprint is the one the visual register recorded when the palette
    was measured -- a changed colour fails here until it is measured again."""
    viz = REPORTS / "b2b7" / "design" / "viz.json"
    if not viz.exists():
        pytest.skip("viz.json has not been generated")
    v = json.loads(viz.read_text(encoding="utf-8"))
    recorded = re.search(
        r'VALIDATED_DIGEST = "([0-9a-f]{64})"',
        (PROJECT_ROOT / "scripts" / "design" / "b2b7_viz.py").read_text(encoding="utf-8"),
    ).group(1)
    assert charts.palette_digest() == v["palette_digest"] == recorded
    assert v["palette_is_the_validated_one"] is True
    for c in v["charts"]:
        assert charts.CATALOGUE[c["id"]] == (c["question"], c["scale"]), c["id"]


def test_every_chart_has_a_table_with_the_figures_it_draws(root):
    """R-48: every figure a chart labels is in its table -- the twin a reader without the chart, or
    a screen reader, reads instead."""
    for chart, c, _ in _all(root):
        assert chart.table and chart.table[0], chart.id
        cells = {n for row in chart.table[1:] for cell in row for n, _ in _numbers(str(cell))}
        for _, text in _texts(c, "figure"):
            for n, dec in _numbers(text):
                assert any(abs(n - m) <= 0.5 * 10**-dec + 1e-9 for m in cells), (chart.id, text)


def test_no_chart_draws_two_y_scales_and_every_bar_starts_at_zero(root):
    """R-49: one value axis at most on any chart, and every bar's base where its value's zero is."""
    for chart, c, _ in _all(root):
        assert chart.value_axes <= 1, chart.id
        for item, zero, axis in chart.bars:
            xy = c.coords(item)
            base = min(xy[0::2]) if axis == "x" else max(xy[1::2])
            assert base == pytest.approx(zero, abs=0.6), (chart.id, xy, zero)


def test_the_public_evidence_is_read_from_the_registers_that_measured_it(root):
    """R-50: the ranking on every public ledger, and a model's ageing, drawn from the registers that
    measured them: each lead as the register holds it, each refusal in words, the long series'
    first and last AUC."""
    folder = REPORTS / "b2b7" / "studies"
    need = [folder / f for f in ("public_ledgers.json", "long_series.json", "drift.json")]
    if not all(p.exists() for p in need):
        pytest.skip("the public evidence's registers are not here")
    pub, lng, drift = (json.loads(p.read_text(encoding="utf-8")) for p in need)
    c = _canvas(root, 900)
    charts.public_edge(c, pub)
    printed = {t for _, t in _texts(c, "figure")}
    for v in pub["ledgers"].values():
        if v.get("evaluated"):
            for part in ("late_invoices_found", "late_value_reached"):
                assert (
                    f"{v['lead_over_size'][part]['lead'] * 100:+.1f}".replace("-", charts.MINUS)
                    in printed
                )
    words = " ".join(t for _, t in _texts(c))
    assert all("not evaluated" in words for v in pub["ledgers"].values() if not v.get("evaluated"))
    c = _canvas(root, 700)
    charts.ageing(c, lng, drift)
    auc = lng["decay_by_model_age_years"]["auc"]
    ages = sorted(auc, key=int)
    printed = {t for _, t in _texts(c, "figure")}
    assert {f"{auc[ages[0]]['mean_auc']:.3f}", f"{auc[ages[-1]]['mean_auc']:.3f}"} <= printed


def test_the_lifecycle_ribbon_is_the_project_status(root):
    """R-50: one stage for each the project's status gives, in its order, each with its status in
    an icon and a word; and the steps meter from the same status."""
    c = _canvas(root, 900)
    chart = charts.lifecycle(c, STATUS)
    names = [t for _, t in sorted(((c.coords(i)[0], t) for i, t in _texts(c, "label")))]
    assert names == [s["stage"] for s in STATUS["stages"]]
    said = [t for _, t in sorted(((c.coords(i)[0], t) for i, t in _texts(c, "status-word")))]
    assert said == [s["status"] for s in STATUS["stages"]]
    assert len(_texts(c, "status")) == len(STATUS["stages"])
    assert "54 of 57 steps done; 2 retired by the owner" in [t for _, t in _texts(c, "figure")]
    assert chart.table[1:-1] == [[s["stage"], s["status"]] for s in STATUS["stages"]]


def test_a_computed_answer_with_a_table_is_drawn_as_bars(root):
    """R-50: a two-column table of two to fifteen rows is bars from zero, longest first, every value
    printed; one number, more columns, or a negative value is no chart."""
    c = _canvas(root)
    chart = charts.answer_bars(c, [["A", 30], ["B", 50], ["C", 20]])
    order = [t for _, t in sorted(((c.coords(i)[1], t) for i, t in _texts(c, "label")))]
    assert order == ["B", "A", "C"], "longest first"
    assert {t for _, t in _texts(c, "figure")} == {"50", "30", "20"}
    assert len(chart.bars) == 3 and chart.table[1:] == [["B", "50"], ["A", "30"], ["C", "20"]]
    for not_a_chart in (
        [["A", 1]],
        [["A", 1, 2], ["B", 3, 4]],
        [["A", 5], ["B", -1]],
        [["A", "x"], ["B", "y"]],
    ):
        assert charts.answer_bars(_canvas(root), not_a_chart) is None, not_a_chart


# ------------------------------------------------------------------ the flaws the design check found
def test_a_chart_never_sums_or_counts_the_list(root):
    """FL-56: given the list's rows, no chart prints a total, a count or a share computed from them --
    every number is one the rows or the report hold."""
    c = _canvas(root)
    charts.risk_map(c, POINTS, len(POINTS) + 17)  # the list's size as the report holds it
    fifth = (len(POINTS) + 17) / 5
    computed = {
        round(sum(r["amount"] for r in POINTS), 2),
        round(sum(r["expected_late_value"] for r in POINTS), 2),
        float(len(POINTS)),
        float(len(charts.thin(POINTS))),
        float(sum(r["rank"] <= fifth for r in POINTS)),
    }
    printed = [n for _, t in _texts(c) for n, _ in _numbers(t)]
    assert not [n for n in printed if n in computed], printed
    c = _canvas(root)
    charts.largest(c, LARGEST)
    printed = [n for _, t in _texts(c) for n, _ in _numbers(t)]
    assert round(sum(r["amount"] for r in LARGEST), 2) not in printed
    assert float(len(LARGEST)) not in printed and float(len(LARGEST) - 8) not in printed
    c = _canvas(root)
    charts.outcomes(c, REPORT)
    o = REPORT["outcomes"]
    assert float(o["rows_on_earlier_lists"] - o["with_an_outcome"]) not in [
        n for _, t in _texts(c) for n, _ in _numbers(t)
    ]


def test_amount_and_chance_are_two_columns_never_two_axes(root):
    """FL-57: the largest invoices drawn as two columns, the amounts' and the chances', apart and each
    on its own scale -- and no chart in the catalogue draws a second value axis."""
    c = _canvas(root)
    chart = charts.largest(c, LARGEST)
    assert chart.value_axes == 0
    xs = [(min(c.coords(i)[0::2]), max(c.coords(i)[0::2])) for i, _, _ in chart.bars]
    amounts, chances = xs[0::2], xs[1::2]
    assert max(b for _, b in amounts) < min(a for a, _ in chances), "two columns, not one plot"
    assert all(ch.value_axes <= 1 for ch, _, _ in _all(root))


def test_no_data_mark_is_drawn_in_the_windows_chrome_colours(root):
    """FL-58: no mark any chart draws is filled or outlined in the window's own colours -- its navy
    and orange are the chrome's, measured as unfit for data."""
    from shironeko.gui.app import ACCENT, ATTENTION, PRIMARY, SIDEBAR_HOVER

    chrome = {x.upper() for x in (PRIMARY, SIDEBAR_HOVER, ACCENT, ATTENTION)}
    for chart, c, _ in _all(root):
        for i in c.find_withtag("chart"):
            if c.type(i) == "text":
                continue
            for option in ("fill", "outline"):
                try:
                    colour = str(c.itemcget(i, option)).upper()
                except tk.TclError:
                    continue
                assert colour not in chrome, (chart.id, c.gettags(i), option, colour)


def test_a_trend_keeps_zero_in_view_when_its_values_barely_move(root):
    """FL-59: edges of 19.8 and 18.9 points are drawn within a tenth of their panel's height of each
    other, with zero inside the panel -- on Past cycles' trend and on the home screen's sparkline."""
    c = _canvas(root, 900)
    chart = charts.cycles(c, REPORTS_HELD)
    top, foot = chart.panels[0]
    blue = next(
        i
        for i in c.find_withtag("mark")
        if c.type(i) == "line" and c.itemcget(i, "fill") == charts.BLUE
    )
    ys = c.coords(blue)[1::2]
    assert abs(ys[0] - ys[1]) < 0.1 * (foot - top)
    zero = next(c.coords(i)[1] for i, t in _texts(c, "axis") if t == "0")
    assert top <= zero <= foot
    c = _canvas(root, 900)
    chart = charts.headline(c, REPORT, REPORTS_HELD)
    top, foot = chart.panels[0]
    spark = next(i for i in c.find_withtag("mark") if c.type(i) == "line")
    ys = c.coords(spark)[1::2]
    assert abs(ys[0] - ys[-1]) < 0.1 * (foot - top)
    zero = [c.coords(i)[1] for i in c.find_withtag("grid")]
    assert zero and all(top <= y <= foot for y in zero)


def test_a_status_is_never_colour_alone_and_amber_is_never_text(root):
    """FL-60: every status a chart draws carries its icon and its word, and the warning amber -- 1.83
    to 1 on white -- is never the colour of a text."""
    words = {f"{s['icon']}  {s['word']}" for s in charts.PALETTE["status"].values()}
    c = _canvas(root)
    charts.health(c, CHECKS)
    shown = [t for _, t in _texts(c, "status")]
    assert len(shown) == len(CHECKS) and set(shown) <= words
    assert {"!  Watch", "✕  Alarm", "✓  OK"} <= set(shown)
    for chart, c, _ in _all(root):
        for i in c.find_withtag("chart"):
            if c.type(i) == "text":
                assert c.itemcget(i, "fill").lower() != AMBER.lower(), (
                    chart.id,
                    c.itemcget(i, "text"),
                )
        # a status in words always has its icon; an icon alone has its word drawn beside it
        lone = [t for _, t in _texts(c, "status") if not re.search(r"[A-Za-z]", t)]
        assert len(_texts(c, "status-word")) >= len(lone), (chart.id, lone)
        for _, t in _texts(c, "status"):
            if re.search(r"[A-Za-z]", t):
                assert not t[0].isalnum(), (chart.id, t)


def test_a_chart_with_nothing_to_draw_says_why_and_draws_no_axis(root):
    """FL-61: a first cycle's report, a refused one, a first cycle's health and earlier lists, and a
    one-number answer each say why there is nothing to draw -- no axis, and no zero printed."""
    refused = {"status": "refused", "refused": ["the export has no invoice date"]}
    for fn, given, starts in (
        (charts.edge, (FIRST,), "Not measured yet: too little matured history"),
        (charts.health, (None,), "No health checks yet"),
        (charts.outcomes, (FIRST,), "No earlier lists yet"),
        (charts.decision, (refused,), "Refused: the export has no invoice date"),
        (charts.headline, (FIRST, [FIRST]), "Not measured yet"),
        (charts.cycles, ([FIRST],), "One cycle so far"),
    ):
        c = _canvas(root)
        chart = fn(c, *given)
        assert chart.empty.startswith(starts), (chart.id, chart.empty)
        assert not c.find_withtag("axis") and not c.find_withtag("mark"), chart.id
        assert not [n for _, t in _texts(c) for n, _ in _numbers(t) if n == 0], chart.id
    assert charts.answer_bars(_canvas(root), [["invoices", 7531]]) is None
    assert charts.trial(_canvas(root), FIRST) is None


def test_a_retrain_is_named_where_it_falls_on_past_cycles(root):
    """FL-62: drawn from three cycles, the one that trained and the one that recalibrated are named
    under their own columns, and the table's last column says the same."""
    c = _canvas(root, 900)
    chart = charts.cycles(c, REPORTS_HELD)
    columns = sorted(
        (c.coords(i)[0] + c.coords(i)[2]) / 2 for i, _, axis in chart.bars if axis == "y"
    )
    named = sorted((c.coords(i)[0], t) for i, t in _texts(c, "label") if t in charts.DID.values())
    assert [t for _, t in named] == ["trained", "recalibrated", "scored"]
    assert [round(x) for x, _ in named] == [round(x) for x in columns]
    assert [r[-1] for r in chart.table[1:]] == ["trained", "recalibrated", "scored"]


def test_the_risk_map_draws_at_most_two_thousand_rows_and_says_which(root):
    """FL-63: a 35,686-row list draws no more than 2,000 dots, each a row's own, the first fifty ranks
    among them, and its caption names which -- and the list's size, as the report holds it."""
    rows = _points(35686, seed=11)
    c = _canvas(root)
    chart = charts.risk_map(c, rows, 35686)
    assert 0 < len(c.find_withtag("dot")) <= charts.CAP
    ranks = {int(r[0].replace(",", "")) for r in chart.table[1:]}
    assert set(range(1, charts.TOP + 1)) <= ranks and len(ranks) <= charts.CAP
    note = " ".join(t for _, t in _texts(c, "note"))
    assert "first fifty by rank" in note and "35,686" in note


def test_the_headline_shows_the_edge_the_list_loses_as_plainly_as_the_one_it_wins(root):
    """FL-64: the home screen's headline prints the late value the list reaches and sorting by size
    reaches, in the type the late invoices found are said in."""
    from shironeko.docstyle import pct

    c = _canvas(root, 900)
    charts.headline(c, REPORT, REPORTS_HELD)
    e = REPORT["edge_over_size"]
    texts = dict((t, i) for i, t in _texts(c))
    value = next(t for t in texts if "of the late value" in t)
    assert pct(e["late_value_model"], 1) in value and pct(e["late_value_size"], 1) in value
    found = next(t for t in texts if t.startswith("of late invoices found"))
    assert c.itemcget(texts[value], "font") == c.itemcget(texts[found], "font")
