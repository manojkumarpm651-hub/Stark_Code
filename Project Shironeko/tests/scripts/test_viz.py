"""Design 07's visual register holds (phase D5, step 56): every chart draws only figures the window
already holds, the palette is the one measured, and every rule over the catalogue is measured --
able to fail -- rather than typed.

viz.json is generated from the catalogue in scripts/design/b2b7_viz.py. These tests read the
catalogue and the register again, so a chart that starts to need a figure nothing holds, a colour
changed without being measured, or a rule that would pass whatever the catalogue said fails here.

Phase D6 (step 59) added the dark theme: the charts' dark palette held to its measurement on the
dark surface, and every text pair of both of the window's themes recomputed.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys

import matplotlib.text
import pytest
from shironeko.paths import PROJECT_ROOT, REPORTS

VIZ = REPORTS / "b2b7" / "design" / "viz.json"


@pytest.fixture(scope="module")
def mod():
    """Import scripts/design/b2b7_viz.py by path; it is a script, not a package module."""
    path = PROJECT_ROOT / "scripts" / "design" / "b2b7_viz.py"
    spec = importlib.util.spec_from_file_location("b2b7_viz", path)
    m = importlib.util.module_from_spec(spec)
    sys.modules["b2b7_viz"] = m
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def v():
    if not VIZ.exists():
        pytest.skip("viz.json has not been generated")
    return json.loads(VIZ.read_text(encoding="utf-8"))


def _contrast(hex_colour: str, surface: str = "#FFFFFF") -> float:
    """WCAG 2 contrast of a colour on a surface."""

    def luminance(h: str) -> float:
        rgb = [int(h[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

    hi, lo = sorted((luminance(hex_colour), luminance(surface)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_every_chart_draws_only_figures_the_window_holds(mod, v):
    """FL-35, D-26: every address a chart draws resolves to a run report's field, a column of the
    list, the store's or the project's summary, the chat's reply or a register's field -- and the
    check can fail: an address naming something nothing holds does not resolve."""
    assert v["rules"]["every_chart_draws_only_held_figures"] is True
    assert v["rules"]["unresolved_addresses"] == []
    for c in mod.CHARTS:
        for a in c["data"]:
            assert mod._resolves(a, {}), f"{c['id']} draws {a}, which the window does not hold"
    for bad in (
        "run_report: late_value_by_age",
        "past_reports: gain_curve",
        "list: invoice_total",
        "chat: chart",
        "store_summary: every_row",
    ):
        assert not mod._resolves(bad, {}), bad
    # every field the window holds and does not show today is drawn by some chart
    assert set(v["check"]["not_shown_today"]) <= set(v["check"]["drawn_by_the_design"])


def test_the_palette_is_the_one_measured(mod, v):
    """D-27: the palette is the one whose digest was recorded when it was measured, and the contrast
    recorded for each colour is the contrast it has -- recomputed here, not trusted."""
    assert mod.digest(mod.PALETTE) == mod.VALIDATED_DIGEST == v["palette_digest"]
    assert v["palette_is_the_validated_one"] is True
    recorded = v["validation"]["contrast_on_white"]
    for colour, ratio in recorded.items():
        assert _contrast(colour) == pytest.approx(ratio, abs=0.01), colour
    # every series colour is legible on the white card it is drawn on
    for colour in mod.PALETTE["series"]:
        assert _contrast(colour) >= 3.0, colour
    # a colour under 3:1 is named, with what keeps it from carrying meaning alone
    under = {c for c, r in recorded.items() if r < 3.0}
    assert under == set(v["validation"]["below_three_to_one"])
    assert mod.PALETTE["status"]["warning"]["colour"] in under
    # the window's own navy was measured as a data colour, and failed
    verdicts = {r["palette"]: r["verdict"] for r in v["validation"]["runs"]}
    assert any("PRIMARY" in p and verdict == "FAIL" for p, verdict in verdicts.items())


def test_the_dark_palette_is_the_one_measured_on_the_dark_surface(mod, v):
    """D-29, R-51: the dark charts' palette is the one whose digest was recorded when it was
    measured on the dark card, and the contrast recorded there for each colour is the contrast it
    has -- recomputed, not trusted. The light series was measured on that card too, and failed,
    which is why dark has a palette of its own; the statuses are the same in both themes."""
    dark = mod.PALETTE_DARK
    assert mod.digest(dark) == mod.VALIDATED_DARK_DIGEST == v["palette_dark_digest"]
    assert v["palette_dark_is_the_validated_one"] is True
    card = dark["surface"]
    for colour, ratio in v["validation_dark"]["contrast_on_dark"].items():
        assert _contrast(colour, card) == pytest.approx(ratio, abs=0.01), colour
    marks = (*dark["series"], dark["context"], *(s["colour"] for s in dark["status"].values()))
    for colour in marks:
        assert _contrast(colour, card) >= 3.0, colour
    assert dark["status"] == mod.PALETTE["status"]
    light_series = {c.lower() for c in mod.PALETTE["series"]}
    assert any(
        light_series <= {c.lower() for c in re.findall(r"#[0-9a-fA-F]{6}", r["palette"])}
        and r["verdict"] == "FAIL"
        for r in v["validation_dark"]["runs"]
    )
    for label, ratio in v["validation_dark"]["light_on_dark"].items():
        assert _contrast(label.split()[0], card) == pytest.approx(ratio, abs=0.01), label


def test_both_themes_pass_every_text_pair_as_designed(mod, v, monkeypatch):
    """R-51: in each theme every pair of text and background the window writes in is at least
    4.5:1, recomputed here; both themes name the same roles; and a theme that broke a pair would
    be reported as breaking it."""
    themes = v["window_themes"]
    assert themes["tokens"] == mod.THEMES
    assert set(mod.THEMES) == {"light", "dark"}
    assert set(mod.THEMES["dark"]) == set(mod.THEMES["light"])
    for name, tokens in mod.THEMES.items():
        for text, on in mod.TEXT_PAIRS:
            assert _contrast(tokens[text], tokens[on]) >= 4.5, (name, text, on)
    assert themes["every_pair_passes_in_both"] is True
    broken = {**mod.THEMES, "dark": {**mod.THEMES["dark"], "MUTED": "#3a3a38"}}
    monkeypatch.setattr(mod, "THEMES", broken)
    assert mod.themes()["every_pair_passes_in_both"] is False


def test_every_rule_the_catalogue_keeps_is_measured_and_holds(mod, v, monkeypatch):
    """Each rule is decided over the catalogue, so a catalogue that breaks one fails it: a chart
    with two y-scales, three coloured series, a colour outside the palette, no table, or motion
    named by no constant of the window's."""
    assert all(val for val in v["rules"].values() if isinstance(val, bool))
    assert v["rules"]["motion_longest_ms"] == mod.motion.LONGEST_MS
    broken = {
        **mod.CHARTS[0],
        "id": "V-x",
        "y_scales": 2,
        "series": 3,
        "colours": {"a third series": "#1baf7a"},
        "table": [],
        "motion": "a slow sweep (SWEEP_MS)",
    }
    monkeypatch.setattr(mod, "CHARTS", [*mod.CHARTS, broken])
    r = mod.rules({})
    for rule in (
        "no_chart_has_two_y_scales",
        "at_most_two_series_carry_identity_by_colour",
        "every_colour_is_a_palette_role",
        "every_chart_has_a_table_twin",
        "every_motion_is_named_by_the_windows_constants",
        "no_motion_longer_than_the_window_allows",
    ):
        assert r[rule] is False, rule


def test_the_wireframes_are_drawn_from_real_cycles_and_carry_no_ledger_row(v):
    """The wireframes are drawn from three real cycles, recorded by cycle and by count; the sample
    of rows they were drawn from is kept out of git, and no register here holds an invoice id."""
    for path in v["wireframes"].values():
        assert (REPORTS / path).exists(), path
    cycles = v["drawn_from"]["cycles"]
    assert len(cycles) >= 2 and any(c["edge_measured"] for c in cycles)
    assert not any(c["edge_measured"] for c in cycles[:1]), (
        "a first cycle trains, measuring nothing"
    )
    assert "data/interim/" in v["drawn_from"]["sample"]
    assert not (REPORTS / "b2b7" / "design" / "viz_sample.json").exists()
    text = VIZ.read_text(encoding="utf-8")
    assert "invoice_id" not in text and "customer_id" not in text


def test_no_wireframe_prints_an_invoice_or_a_payer_id(mod, monkeypatch, tmp_path):
    """The wireframes are committed figures and the sample they are drawn from is not: drawn from
    the sample with every invoice and payer id replaced by a sentinel, no text any of them draws
    carries one. Found on 3 November 2026, when the Chat wireframe printed five real invoice ids
    after the result's had been masked."""
    if not mod.SAMPLE.exists():
        pytest.skip("the sample of real cycles is kept out of git")
    sample = json.loads(mod.SAMPLE.read_text(encoding="utf-8"))
    for c in sample["cycles"]:
        for i, r in enumerate(c.get("largest_invoices") or []):
            r["invoice_id"], r["customer_id"] = f"SENTINELINV{i}", f"SENTINELPAYER{i % 7}"
    drawn = []
    monkeypatch.setattr(mod.plt, "close", lambda fig=None: drawn.append(fig))
    for draw in (mod.wireframe_result, mod.wireframe_past, mod.wireframe_home, mod.wireframe_chat):
        draw(sample, tmp_path / f"{draw.__name__}.png")
    texts = [t.get_text() for fig in drawn for t in fig.findobj(matplotlib.text.Text)]
    assert len(drawn) == 4 and texts
    assert not [t for t in texts if "SENTINEL" in t]
