# ruff: noqa: E501
"""Design 07's register: the window's visualisations, designed before they are built (phase D5).

The owner, 3 November 2026: "Can you design with even more attractive visualizations for the
application". The window already moves (phase D4); what it shows is still mostly words and one
ring. This register is the design of what it should draw instead, in the order the work was done:

  step 55, the check   -- for each place, what a reader comes to it asking, what the window shows,
                          and what it already holds that it does not show
  step 56, the design  -- a chart for each of those questions: its form, chosen by what the figures
                          must show; the exact figure every mark draws; its colours, from a palette
                          validated for colour-blind separation and contrast on the surface it is
                          drawn on; its labels, hover, motion and still form; its empty state; and
                          its table twin. Then the rules every chart must keep, measured over the
                          catalogue, and wireframes drawn from three real cycles.

Phase D6 (6 November 2026) added to it: the owner asked for a dark theme -- "A dark theme is needed"
-- and left the other two open decisions to be made for them. So it holds, too, the window's colours
by role in each theme with every text pair measured in both, a chart palette of its own for the dark
surface, measured there, and V-14, the edge at every depth of the list, the one of the three
charts needing a figure no report held that was worth measuring (steps 58 and 59, Design 08).

The rules come from the window's own: a chart prints only figures the window already holds
(FL-35), shapes move and figures never do (R-45), colour never carries meaning alone (FL-33). The
method for forms and colours is the data-visualisation method's: one y-scale per chart, bars from
zero, at most two series where colour carries identity, emphasis before a third hue, and every
palette measured rather than judged.

Writes reports/b2b7/design/viz.json and reports/figures/b2b7/design/viz_*.png. Reads the sample
of real cycles scripts/design/b2b7_viz_sample.py wrote to data/interim/b2b7/viz_sample.json, which
git ignores because it holds ledger rows; viz.json records what was drawn from it by cycle and by
count, and the wireframes mask every invoice and payer id.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/design/b2b7_viz.py"
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import re
import subprocess
import sys
from datetime import date
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Polygon, Rectangle  # noqa: E402
from shironeko import delivery  # noqa: E402
from shironeko.assistant.chat import Reply  # noqa: E402
from shironeko.gui import app, model, motion, theme  # noqa: E402
from shironeko.paths import FIGURES, INTERIM_DATA, PROJECT_ROOT, REPORTS  # noqa: E402

B = REPORTS / "b2b7"
OUT = B / "design" / "viz.json"
SAMPLE = INTERIM_DATA / "b2b7" / "viz_sample.json"  # ignored by git: it holds ledger rows
FIG = FIGURES / "b2b7" / "design"
OPENED = "2026-11-03"
IN_THEIR_WORDS = "Can you design with even more attractive visualizations for the application"
# the window's light theme: the wireframes and the light palette's text, whatever theme a window
# in the same process was last drawn in
LIGHT = theme.THEMES["light"]

# ----------------------------------------------------------------------------------- the palette
#
# The data colours are the reference palette's, not the window's: the window's navy is too dark
# for the lightness band a data colour has to sit in, so it stays the chrome's. Measured on
# 3 November 2026 with the data-visualisation method's validator (OKLab, protan and deutan
# simulated after Machado, Oliveira and Fernandes 2009), on the two surfaces the window has.
PALETTE = {
    "series": ["#2a78d6", "#eb6834"],  # this list / the long series; the second series
    "context": "#898781",  # what a chart compares against, or the rest: sorting by size, earlier
    "track": "#cde2fb",  # a meter's unfilled track: a lighter step of the series hue
    "gridline": "#e1e0d9",
    "baseline": "#c3c2b7",
    "surface": "#FFFFFF",  # every chart is drawn on a white card, never on the panel
    "ink": LIGHT["INK"],
    "muted": LIGHT["MUTED"],
    "status": {
        "good": {"colour": "#0ca30c", "icon": "✓", "word": "OK"},
        "warning": {"colour": "#fab219", "icon": "!", "word": "Watch"},
        "critical": {"colour": "#d03b3b", "icon": "✕", "word": "Alarm"},
    },
    # the health checks' own words, mapped to the status scale
    "status_of": {"ok": "good", "warn": "warning", "alarm": "critical"},
}
VALIDATION = {
    "measured": "2026-11-03",
    "tool": "the data-visualisation method's validate_palette.py -- OKLab ΔE ×100; protan and deutan simulated (Machado-Oliveira-Fernandes 2009, severity 1.0); WCAG contrast",
    "runs": [
        {
            "palette": "series",
            "surface": "#FFFFFF",
            "pairs": "adjacent",
            "verdict": "PASS",
            "readings": {
                "lightness_band": "PASS",
                "chroma_floor": "PASS",
                "cvd_worst": 24.7,
                "normal_vision_worst": 33.6,
                "contrast": "PASS: both >= 3:1",
            },
        },
        {
            "palette": "series",
            "surface": "#F4F6FA",
            "pairs": "adjacent",
            "verdict": "WARN",
            "readings": {
                "lightness_band": "PASS",
                "chroma_floor": "PASS",
                "cvd_worst": 24.7,
                "normal_vision_worst": 33.6,
                "contrast": "WARN: #eb6834 at 2.96:1 on the panel",
            },
            "consequence": "charts are drawn on white cards, never on the panel",
        },
        {
            "palette": "series + a third slot (#1baf7a)",
            "surface": "#FFFFFF",
            "pairs": "all",
            "verdict": "WARN",
            "readings": {
                "cvd_worst": 9.2,
                "normal_vision_worst": 24.0,
                "contrast": "WARN: #1baf7a at 2.82:1",
            },
            "consequence": "at most two series carry identity by colour; a third story is told by emphasis -- one hue against the context grey",
        },
        {
            "palette": "the window's own tones: PRIMARY and ACCENT (#1F3864, #B26A00)",
            "surface": "#FFFFFF",
            "pairs": "adjacent",
            "verdict": "FAIL",
            "readings": {
                "lightness_band": "FAIL: #1F3864 at L 0.345, under the 0.43 floor",
                "chroma_floor": "FAIL: #1F3864 at C 0.083 -- it reads as grey",
                "cvd_worst": 26.6,
                "normal_vision_worst": 32.6,
                "contrast": "PASS: both >= 3:1",
            },
            "consequence": "the window's navy stays the chrome's -- the sidebar, headings and buttons -- and is never a data colour",
        },
        {
            "palette": "two of the window's navy steps (#1F3864, #2B4A80)",
            "surface": "#FFFFFF",
            "pairs": "adjacent",
            "verdict": "FAIL",
            "readings": {
                "lightness_band": "FAIL: both under the 0.43 floor",
                "chroma_floor": "FAIL: both under 0.10",
                "cvd_worst": 6.9,
                "normal_vision_worst": 7.0,
                "contrast": "PASS: both >= 3:1",
            },
            "consequence": "two shades of the window's navy cannot tell two series apart, even with full colour vision",
        },
    ],
    # WCAG contrast of each mark colour on the white card
    "contrast_on_white": {
        "#2a78d6": 4.42,
        "#eb6834": 3.20,
        "#898781": 3.59,
        "#0ca30c": 3.35,
        "#fab219": 1.83,
        "#d03b3b": 4.80,
    },
    "below_three_to_one": {
        "#fab219": "the warning colour: always drawn with its icon and its word, never alone",
    },
}


def digest(obj: Any) -> str:
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()


# The palette as validated: a test compares the palette with this, so changing a colour means
# validating again and recording it here.
VALIDATED_DIGEST = "def7438e4a64d23ff1be5a975ad258b483a41de2fdc8e42d69dbdd7f93b40d81"

# Phase D6 (6 November 2026): the dark theme. The chart palette in dark is not the light one
# flipped: it is the method's own dark steps of the same two hues, measured on the dark surface the
# charts are drawn on there. Track, gridline and baseline step down; the statuses are fixed, never
# themed -- each clears 3:1 on the dark surface, and still carries its icon and its word.
PALETTE_DARK = {
    "series": ["#3987e5", "#d95926"],
    "context": "#898781",
    "track": "#0d366b",  # the blue ramp's darkest step: recessive on the dark surface
    "gridline": "#2c2c2a",
    "baseline": "#383835",
    "surface": "#1a1a19",
    "ink": "#f0efec",
    "muted": "#c3c2b7",
    "status": PALETTE["status"],
    "status_of": PALETTE["status_of"],
}
VALIDATION_DARK = {
    "measured": "2026-11-06",
    "tool": VALIDATION["tool"],
    "runs": [
        {
            "palette": "the light series, on the dark surface (#2a78d6, #eb6834)",
            "surface": "#1a1a19",
            "pairs": "adjacent",
            "verdict": "FAIL",
            "readings": {
                "lightness_band": "FAIL: #eb6834 at L 0.671, over the dark band's ceiling of 0.67",
                "chroma_floor": "PASS",
                "cvd_worst": 24.7,
                "normal_vision_worst": 33.6,
                "contrast": "PASS: both >= 3:1",
            },
            "consequence": "the light palette is not reused in dark: the dark one takes the same two hues at the steps the dark band holds",
        },
        {
            "palette": "series, dark (#3987e5, #d95926)",
            "surface": "#1a1a19",
            "pairs": "adjacent",
            "verdict": "PASS",
            "readings": {
                "lightness_band": "PASS: both inside L 0.48-0.67",
                "chroma_floor": "PASS",
                "cvd_worst": 26.8,
                "normal_vision_worst": 31.8,
                "contrast": "PASS: both >= 3:1",
            },
        },
        {
            "palette": "series, dark, with the context grey (#898781)",
            "surface": "#1a1a19",
            "pairs": "all",
            "verdict": "FAIL on the chroma floor only",
            "readings": {
                "lightness_band": "PASS: all three inside L 0.48-0.67",
                "chroma_floor": "FAIL: #898781 at C 0.009 -- it reads as grey, which is what context is for: it carries no identity",
                "cvd_worst": 11.3,
                "normal_vision_worst": 16.7,
                "contrast": "PASS: all three >= 3:1",
            },
            "consequence": "the grey stays context in dark as in light: what a chart compares against, never a series",
        },
    ],
    # WCAG contrast of each mark colour on the dark card; the statuses are the light palette's,
    # fixed, and each clears 3:1 here too
    "contrast_on_dark": {
        "#3987e5": 4.79,
        "#d95926": 4.48,
        "#898781": 4.85,
        "#0ca30c": 5.19,
        "#fab219": 9.49,
        "#d03b3b": 3.62,
    },
    # the light window's colours on the dark surface: why the window's chrome needs roles of its own
    "light_on_dark": {
        "#1F3864 (the light window's headings)": 1.5,
        "#595959 (its muted text)": 2.49,
    },
}
VALIDATED_DARK_DIGEST = "bc1f373ee6c6e87133e5905a365f9072ca03859b73aef65b0a0904c3ab3cb99a"

# The window's chrome, by role, in each theme (designed in step 59, built in step 60 as
# src/shironeko/gui/theme.py, which a test holds equal to this). PRIMARY is headings and links;
# SIDEBAR, FILL and ATTENTION_FILL are fills with their own text colour, ON_SIDEBAR and ON_FILL --
# in light PRIMARY was both a text colour and the sidebar's fill, which no single dark value can be.
THEMES = {
    "light": {
        "PRIMARY": "#1F3864",
        "ATTENTION": "#7A3B00",
        "ACCENT": "#B26A00",
        "INK": "#1A1A1A",
        "MUTED": "#595959",
        "SURFACE": "#FFFFFF",
        "PANEL": "#F4F6FA",
        "LINE": "#D9D9D9",
        "SELECTED": "#E3EAF6",
        "SIDEBAR": "#1F3864",
        "ON_SIDEBAR": "#FFFFFF",
        "SIDEBAR_HOVER": "#2B4A80",
        "FILL": "#1F3864",
        "ATTENTION_FILL": "#7A3B00",
        "ON_FILL": "#FFFFFF",
    },
    "dark": {
        "PRIMARY": "#86b6ef",
        "ATTENTION": "#f2a65a",
        "ACCENT": "#e0a040",
        "INK": "#f0efec",
        "MUTED": "#c3c2b7",
        "SURFACE": "#1a1a19",
        "PANEL": "#242422",
        "LINE": "#383835",
        "SELECTED": "#22334a",
        "SIDEBAR": "#111c2e",
        "ON_SIDEBAR": "#f0efec",
        "SIDEBAR_HOVER": "#1d3150",
        "FILL": "#2b4a80",
        "ATTENTION_FILL": "#7a3b00",
        "ON_FILL": "#f0efec",
    },
}
# Every pair of text colour and background the window writes in, by role.
TEXT_PAIRS = [
    ("INK", "SURFACE"),
    ("INK", "PANEL"),
    ("INK", "SELECTED"),
    ("MUTED", "SURFACE"),
    ("MUTED", "PANEL"),
    ("PRIMARY", "SURFACE"),
    ("PRIMARY", "SELECTED"),
    ("PRIMARY", "PANEL"),
    ("ATTENTION", "SURFACE"),
    ("ATTENTION", "PANEL"),
    ("SURFACE", "PRIMARY"),  # a step done, its tick on the heading's colour
    ("ON_SIDEBAR", "SIDEBAR"),
    ("ON_SIDEBAR", "SIDEBAR_HOVER"),
    ("ON_FILL", "FILL"),
    ("ON_FILL", "ATTENTION_FILL"),
]


def contrast(a: str, b: str) -> float:
    """WCAG 2 contrast of two colours."""

    def lum(h: str) -> float:
        def ch(v: int) -> float:
            c = v / 255
            return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

        r, g, bb = (ch(int(h[i : i + 2], 16)) for i in (1, 3, 5))
        return 0.2126 * r + 0.7152 * g + 0.0722 * bb

    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def themes() -> dict:
    """Both themes' tokens, and every text pair measured in each."""
    pairs = [
        {
            "text": f,
            "on": b,
            **{name: round(contrast(t[f], t[b]), 2) for name, t in THEMES.items()},
        }
        for f, b in TEXT_PAIRS
    ]
    lowest = {name: min(p[name] for p in pairs) for name in THEMES}
    return {
        "tokens": THEMES,
        "pairs": pairs,
        "lowest": lowest,
        "every_pair_passes_in_both": all(v >= 4.5 for v in lowest.values()),
    }


# ---------------------------------------------------------------------------------- the catalogue
#
# Every address names a figure the window already holds: a field of a run report (run_report:),
# of every sealed cycle's run report (past_reports:), a column of the list's own rows (list:),
# what the store summary or the project's status returns (store_summary:, project_status:), the
# chat's reply (chat:), or a register's field (register: file: path).
CHARTS = [
    {
        "id": "V-1",
        "scale": "0-100 %, both rows on it",
        "place": "Run a cycle (its result) and Past cycles (the cycle chosen)",
        "question": "Did this list beat sorting by size?",
        "form": "dumbbell: two rows -- late invoices found, late value reached -- each a grey dot for sorting by size and a blue dot for this list, joined, on one 0-100 % scale",
        "why_this_form": "a before-and-after per item is a dumbbell; both rows are shares, so one scale serves both and no second axis is needed. An edge that goes the other way -- the list behind on value, as it is on a real cycle -- reads as plainly as one that goes ahead, because the colours are roles, not verdicts.",
        "data": [
            "run_report: edge_over_size.measured",
            "run_report: edge_over_size.late_found_model",
            "run_report: edge_over_size.late_found_size",
            "run_report: edge_over_size.late_value_model",
            "run_report: edge_over_size.late_value_size",
            "run_report: edge_over_size.edge_late_found",
            "run_report: edge_over_size.edge_late_value",
            "run_report: edge_over_size.n",
            "run_report: edge_over_size.basis",
            "run_report: edge_over_size.why",
        ],
        "marks": "dots of 10 px with a 2 px white ring; a 2 px join in the context grey; the difference printed at the blue dot, signed, in points",
        "colours": {"this list": "series.0", "sorting by size": "context"},
        "series": 2,
        "y_scales": 0,
        "labels": "the two rows named on the left; each dot's share at its dot only when the two are more than 8 points apart, else in the hover and the table",
        "hover": "a dot: 'This list: 42.5 % of late invoices found, on 167,752 matured invoices'",
        "motion": "the dots appear at their places (FAST_MS); the join draws from the grey dot to the blue (FILL_MS)",
        "still": "the finished drawing at once",
        "empty": "not measured: 'Not measured yet' and the report's own reason, with no axis drawn",
        "table": ["measure", "sorting by size", "this list", "difference, points"],
    },
    {
        "id": "V-2",
        "scale": "each check's own, from zero to half again its threshold; the threshold a tick",
        "place": "Run a cycle (its result), Past cycles (the cycle chosen) and Home",
        "question": "Is the model still healthy, and how close is each check to its limit?",
        "form": "a tile per health check: its status as an icon and a word, its name, the report's reading, and a bullet bar -- the check's value against its own threshold, the threshold a tick",
        "why_this_form": "a status is not a chart: a tile with an icon and a word says it; the bullet bar adds how near the limit the value sits, on the check's own scale, with no figure the report does not print",
        "data": [
            "run_report: monitor.checks",
            "run_report: monitor.n_scored",
            "run_report: monitor.status",
        ],
        "marks": "a 4 px stripe in the status colour; the bar 8 px tall on a track, the threshold a 2 px tick",
        "colours": {"status": "status (by status_of)", "bar": "series.0", "track": "track"},
        "series": 1,
        "y_scales": 0,
        "labels": "the reading exactly as the report words it; the sampling error after it when the report has one",
        "hover": "the check's provenance -- where its threshold came from",
        "motion": "tiles rise in turn (SLOW_MS, STAGGER_MS); each bar grows from zero (FILL_MS)",
        "still": "tiles in place, bars at their length",
        "empty": "no checks yet: 'No health checks yet -- the first cycle has nothing matured to check against'",
        "table": ["check", "status", "reading", "threshold", "sampling error"],
    },
    {
        "id": "V-3",
        "scale": "amount from zero; chance from 0 to 100 %",
        "place": "Run a cycle (its result) and Past cycles (the cycle chosen)",
        "question": "Which large invoices need watching, and how likely is each to be late?",
        "form": "aligned rows for the eight largest invoices the report lists, by amount: rank, invoice and payer, a bar for the amount and a meter for the chance of being late -- two columns, each on its own scale -- and how many more are in the table",
        "why_this_form": "amount and chance are two measures on two scales: drawn on one chart they would need a second axis, so they sit side by side in columns that share a row and nothing else",
        "data": [
            "run_report: largest_invoices",
            "run_report: rows",
        ],
        "marks": "bars at most 14 px thick, from zero, rounded at the end; the meter a filled bar on its track",
        "colours": {"amount": "series.0", "chance": "series.0", "track": "track"},
        "series": 1,
        "y_scales": 0,
        "labels": "the amount at the bar's end; the chance as a share at the meter's end",
        "hover": "'Rank 507 of 46,452: the late chance puts it here; it is listed for its size'",
        "motion": "bars grow from zero in turn (FILL_MS, STAGGER_MS)",
        "still": "every bar at its length",
        "empty": "no invoices listed: nothing drawn but the sentence",
        "table": ["rank", "invoice", "payer", "amount", "chance of being late"],
    },
    {
        "id": "V-4",
        "scale": "amount on a log scale, said on the axis; chance from 0 to 100 %",
        "place": "Run a cycle (its result)",
        "question": "Where does the work on this list lie?",
        "form": "a scatter of the list's own rows, at most 2,000 of them -- the first 50 by rank and an even spread of the rest: amount across (log scale), chance of being late up (0 to 100 %); the top fifth by rank in blue, the rest in grey",
        "why_this_form": "one mark per invoice shows where the list's weight sits -- large and likely, small and likely -- without summing anything; emphasis (one hue against grey) carries the one distinction that matters, the fifth a collector works",
        "data": [
            "list: rank",
            "list: amount",
            "list: p_late",
            "list: expected_late_value",
            "run_report: rows",
        ],
        "marks": "dots of 6 px with a 1 px white ring, the blue drawn last; hairline gridlines",
        "colours": {"the first fifth": "series.0", "the rest": "context"},
        "series": 1,
        "y_scales": 1,
        "labels": "the axes only; the caption says how many rows are drawn and which",
        "hover": "the nearest dot within 24 px: rank, amount, chance, late value expected",
        "motion": "dots fade in, the grey first, then the blue (BASE_MS each)",
        "still": "all dots at once",
        "empty": "an empty list: 'Nothing is open on this list' -- which is what an export taken after every invoice was paid looks like",
        "table": ["the list itself -- the window's list view is this chart's table"],
    },
    {
        "id": "V-5",
        "scale": "none: words and values",
        "place": "Run a cycle (its result) and Past cycles (the cycle chosen)",
        "question": "What did this cycle decide, and on which thresholds?",
        "form": "a decision banner -- an icon and a word for the action, its reasons beneath -- and the thresholds in force as chips, each its value and where it came from",
        "why_this_form": "a decision is a word with reasons, not a quantity: drawing it as a chart would invent a scale",
        "data": [
            "run_report: decision.action",
            "run_report: decision.reasons",
            "run_report: thresholds",
        ],
        "marks": "none: text in the window's ink, the chips on the panel",
        "colours": {},
        "series": 0,
        "y_scales": 0,
        "labels": "every value as the report prints it",
        "hover": "a chip: its source in full",
        "motion": "none beyond the card rising (SLOW_MS)",
        "still": "as drawn",
        "empty": "a refused cycle: the refusal, which the report writes first",
        "table": ["threshold", "value", "source"],
    },
    {
        "id": "V-6",
        "scale": "the whole trial, from zero",
        "place": "Run a cycle (its result), when a trial is on",
        "question": "How is the trial split?",
        "form": "one bar, whole: the invoices held and the invoices to contact, each a segment with its count",
        "why_this_form": "two parts of a whole: a stacked bar with a 2 px gap between them; never a two-slice pie",
        "data": [
            "run_report: trial.hold",
            "run_report: trial.contact",
        ],
        "marks": "a 16 px bar; a 2 px white gap between the segments",
        "colours": {"held": "series.1", "to contact": "series.0"},
        "series": 2,
        "y_scales": 0,
        "labels": "each segment's count inside it when it fits, outside it when it does not; a legend",
        "hover": "a segment: its count and what it means for a collector",
        "motion": "the bar grows from its left (FILL_MS)",
        "still": "the whole bar",
        "empty": "no trial: the chart is not shown",
        "table": ["arm", "invoices"],
    },
    {
        "id": "V-7",
        "scale": "the rows on earlier lists, from zero",
        "place": "Run a cycle (its result) and Past cycles (the cycle chosen)",
        "question": "What became of the invoices on earlier lists?",
        "form": "one bar, whole: the rows on earlier lists with an outcome yet, and those without; of those with one, how many were late, said beside it",
        "why_this_form": "part of a whole, from three counts the report prints; no share is computed for display -- the counts are printed, the bar's lengths are their scale",
        "data": [
            "run_report: outcomes.rows_on_earlier_lists",
            "run_report: outcomes.with_an_outcome",
            "run_report: outcomes.late_among_them",
        ],
        "marks": "a 16 px bar; a 2 px white gap",
        "colours": {"with an outcome": "series.0", "not yet": "track"},
        "series": 1,
        "y_scales": 0,
        "labels": "the counts as the report prints them",
        "hover": "what 'an outcome' means: the invoice was paid or written off",
        "motion": "the bar grows from its left (FILL_MS)",
        "still": "the whole bar",
        "empty": "a first cycle: 'No earlier lists yet'",
        "table": ["earlier lists' rows", "with an outcome", "late among them"],
    },
    {
        "id": "V-8",
        "scale": "invoices from zero; the edge in points with zero in view, so a small change looks small",
        "place": "Past cycles",
        "question": "How has the book moved from cycle to cycle?",
        "form": "small multiples on one shared time axis: the invoices on each list (columns), each list's edge over sorting by size in points (two lines, invoices and value), and each cycle's health checks as a strip of status tiles",
        "why_this_form": "three measures on three scales are three charts aligned on one axis, never one chart with three y-scales; every point is that cycle's own report",
        "data": [
            "past_reports: as_of",
            "past_reports: rows",
            "past_reports: edge_over_size.edge_late_found",
            "past_reports: edge_over_size.edge_late_value",
            "past_reports: monitor.checks",
            "past_reports: decision.action",
            "store_summary: sealed",
        ],
        "marks": "columns at most 24 px, rounded at the top, from zero; lines 2 px with 8 px end dots; a zero line in the baseline colour",
        "colours": {
            "invoices on the list": "series.0",
            "edge, invoices found": "series.0",
            "edge, late value": "series.1",
        },
        "series": 2,
        "y_scales": 1,
        "labels": "the newest value at each line's end; a legend for the two lines; a cycle that trained or recalibrated marked under the axis with its word",
        "hover": "a vertical hairline snaps to the nearest cycle and reads every series at it",
        "motion": "columns grow in turn (FILL_MS, STAGGER_MS); lines draw left to right (FILL_MS)",
        "still": "all panels drawn",
        "empty": "one cycle: 'One cycle so far: the trend starts with the second'",
        "table": [
            "cycle",
            "scored as of",
            "invoices on the list",
            "edge in invoices found",
            "edge in late value",
            "health",
            "what the cycle did: trained, recalibrated or scored",
        ],
    },
    {
        "id": "V-9",
        "scale": "the sparkline with zero in view, so a small change looks small",
        "place": "Home",
        "question": "How did the last cycle go?",
        "form": "a hero figure -- the share of late invoices the list finds in its top fifth -- with sorting by size's share beneath it, and as plainly the share of the late value each reaches, so the edge the list loses is as visible as the one it wins; a row of stat tiles (on the list, scored as of, the decision, health); and a sparkline of the edge in late invoices found across the cycles held",
        "why_this_form": "the number the home screen leads with is one number: a hero figure, not a chart -- with the late value beside it, because a home screen showing only the edge the list wins tells half the result (FL-64); the trend is a sparkline in the context grey with the newest point in blue",
        "data": [
            "run_report: edge_over_size.late_found_model",
            "run_report: edge_over_size.late_found_size",
            "run_report: edge_over_size.late_value_model",
            "run_report: edge_over_size.late_value_size",
            "run_report: rows",
            "run_report: as_of",
            "run_report: decision.action",
            "run_report: monitor.status",
            "past_reports: edge_over_size.edge_late_found",
        ],
        "marks": "the hero figure 48 px in the window's sans, proportional figures; a 2 px sparkline with an 8 px end dot",
        "colours": {"sparkline": "context", "the newest point": "series.0"},
        "series": 1,
        "y_scales": 0,
        "labels": "the hero figure itself; the late value each reaches, in the same size as the line beneath the hero; each tile's value",
        "hover": "the sparkline: the cycle, its edge, and whether it trained or recalibrated",
        "motion": "tiles rise in turn (SLOW_MS, STAGGER_MS); the sparkline draws left to right (FILL_MS); the hero figure stands still from its first frame",
        "still": "everything at once",
        "empty": "no cycle yet: the home screen's own 'Run your first cycle'",
        "table": ["measure", "value"],  # its own figures: the shares, its health, each cycle's edge
    },
    {
        "id": "V-10",
        "scale": "the values from zero",
        "place": "Chat",
        "question": "What does a computed answer look like?",
        "form": "beside an answer the query tool computed as a table of labels and values, two to fifteen rows: horizontal bars in one hue, longest first, each value at its bar's end",
        "why_this_form": "a ranking is bars; a single number stays a sentence; a table of more than one measure stays a table -- a chart that would need a legend to read is not drawn",
        "data": ["chat: table", "chat: query", "chat: reading"],
        "marks": "bars at most 14 px, from zero, rounded at the end",
        "colours": {"value": "series.0"},
        "series": 1,
        "y_scales": 0,
        "labels": "every value at its bar's end -- the table has at most fifteen rows, so every bar is labelled",
        "hover": "none needed: everything is printed",
        "motion": "bars grow in turn (FILL_MS, STAGGER_MS)",
        "still": "every bar at its length",
        "empty": "an answer that is not a two-column table: no chart, the answer as it is",
        "table": ["the reply's own table, shown under the chart"],
    },
    {
        "id": "V-11",
        "scale": "the stages in their order; the steps from zero",
        "place": "Project",
        "question": "Where does the project stand?",
        "form": "the lifecycle as a ribbon of stages, each with its status as an icon and a word, and a meter of the steps done, the retired ones marked apart",
        "why_this_form": "stages are an ordered sequence with states, not quantities: a ribbon in order; the steps are a single ratio against a total: a meter",
        "data": [
            "project_status: stages",
            "project_status: steps",
            "project_status: steps_done",
            "project_status: open",
        ],
        "marks": "chevrons 28 px tall; the meter 10 px on its track",
        "colours": {"done": "series.0", "retired": "context", "track": "track"},
        "series": 1,
        "y_scales": 0,
        "labels": "every stage's name and its status in words",
        "hover": "a stage: what it answers, and the documents that answered it",
        "motion": "the chevrons fill in order (STAGGER_MS); the meter grows (FILL_MS)",
        "still": "as drawn",
        "empty": "never empty: the project always has stages",
        "table": ["stage", "status"],
    },
    {
        "id": "V-12",
        "scale": "points, with zero drawn",
        "place": "Project",
        "question": "Does the ranking hold on other ledgers?",
        "form": "an interval dot plot: one row per evaluation, the lead over sorting by size in points with its 95 % interval, zero drawn as the baseline; a panel for invoices found and one for late value",
        "why_this_form": "a point with its uncertainty is a dot and a whisker; blue where the interval clears zero, grey where it does not -- the distinction the study draws",
        "data": [
            "register: studies/public_ledgers.json: ledgers",
            "register: studies/public_ledgers.json: counts",
        ],
        "marks": "dots of 8 px with a 2 px white ring; whiskers 2 px; zero a 1 px baseline",
        "colours": {"clear of zero": "series.0", "not clear": "context"},
        "series": 1,
        "y_scales": 0,
        "labels": "each evaluation's name on the left; the lead at its dot",
        "hover": "a dot: the evaluation, the lead and its interval, the invoices it was measured on",
        "motion": "whiskers draw outward from their dots (BASE_MS)",
        "still": "as drawn",
        "empty": "never empty: the register is the project's",
        "table": [
            "evaluation",
            "lead in invoices found",
            "interval, invoices found",
            "lead in late value",
            "interval, late value",
        ],
    },
    {
        "id": "V-13",
        "scale": "AUC from 0.5, a random list's, so a fall looks as large as it is",
        "place": "Project",
        "question": "How fast does a model age?",
        "form": "a line chart: a model's mean AUC by its age in years, the long series (eight years) and the five-year series beside it",
        "why_this_form": "a measure over an ordered axis is a line; two series, so a legend and a label at each line's end",
        "data": [
            "register: studies/long_series.json: decay_by_model_age_years.auc",
            "register: studies/drift.json: decay_by_model_age_years.auc",
        ],
        "marks": "lines 2 px with 8 px dots ringed in white; hairline gridlines",
        "colours": {"long series": "series.0", "five-year series": "series.1"},
        "series": 2,
        "y_scales": 1,
        "labels": "each line named at its end; the first and the last value of the long series printed",
        "hover": "a vertical hairline snaps to an age and reads both series",
        "motion": "lines draw left to right (FILL_MS)",
        "still": "as drawn",
        "empty": "never empty: the registers are the project's",
        "table": ["model age, years", "long series", "five-year series"],
    },
    # Phase D6: the one of the three charts the owner left to be decided that was worth it.
    {
        "id": "V-14",
        "phase": "D6",
        "scale": "the edge in points with zero in view; the depth from 5 to 100 % of the list",
        "place": "Run a cycle (its result) and Past cycles (the cycle chosen)",
        "question": "How far down the list does its edge hold?",
        "form": "two lines across the depth of the list a team works, from 5 % to all of it: the list's edge over sorting by size in late invoices found and in late value, in points, with zero drawn; the depth every other edge is read at, a fifth, marked",
        "why_this_form": "an edge that changes with depth is a line over depth; the two edges are both points, so one scale and one chart with a legend; the fifth is marked so a reader finds the figures V-1 shows",
        "data": [
            "run_report: edge_over_size.by_depth",
            "run_report: edge_over_size.depth",
            "run_report: edge_over_size.n",
        ],
        "marks": "lines 2 px with 6 px dots at each depth measured; zero a 1 px baseline; the fifth a dashed hairline",
        "colours": {"edge in late invoices found": "series.0", "edge in late value": "series.1"},
        "series": 2,
        "y_scales": 1,
        "labels": "each line's edge at the marked fifth and at all of the list; a legend",
        "hover": "a vertical hairline snaps to a depth and reads both edges",
        "motion": "lines draw left to right (FILL_MS)",
        "still": "as drawn",
        "empty": "a report from before the curve: 'Measured at a fifth only: this cycle ran before the edge was measured at every depth'",
        "table": [
            "share of the list worked",
            "late invoices found by this list",
            "late invoices found by sorting by size",
            "edge in late invoices found",
            "late value reached by this list",
            "late value reached by sorting by size",
            "edge in late value",
        ],
    },
]

# Charts considered and not designed, because a figure they need is not in anything the window
# holds: the cycle would have to compute it and write it into the run report, which is frozen
# logic (scripts/design/b2b7_ui.py FROZEN). The owner's to decide.
NEEDS_A_LOGIC_CHANGE = [
    {
        "chart": "the edge at every depth of the list -- a gain curve, not only at a fifth",
        "needs": "the late invoices found and the late value reached at each depth, which the cycle measures at a fifth only",
        "decided": "worth it: designed as V-14. It needs no frozen module -- the cycle measures its edge in cycle.py, which is not frozen, and the report carries the edge as it is given, so the curve rides inside the edge it already reports. It is the one figure that changes what a team does, how far down the list to work, and only the cycle can measure it: it needs matured outcomes",
    },
    {
        "chart": "late value by how overdue it is -- not yet due, 1-30, 31-60, more than 60 days",
        "needs": "a sum over the list the run report does not hold; drawn by the window it would be a second answer to a question the report could answer itself (FL-35)",
        "decided": "not worth it: it is the ageing report every accounting system already produces, and it would make the run report a reporting tool rather than the record of what the cycle measured",
    },
    {
        "chart": "the list's make-up by segment and action",
        "needs": "counts over the list, for the same reason",
        "decided": "not worth it: the list already filters by segment, and counts would add little beside it while growing the report's contract",
    },
]

# ---------------------------------------------------------------------------------- what is held


def _report_fields() -> set[str]:
    return {f.name for f in dataclasses.fields(delivery.RunReport)}


def _resolves(address: str, sample_report: dict) -> bool:
    """Whether an address names a figure the window already holds."""
    kind, _, rest = address.partition(":")
    rest = rest.strip()
    if kind in ("run_report", "past_reports"):
        top = rest.split(".")[0]
        return top in _report_fields()
    if kind == "list":
        return rest in {c for c, _ in model.LIST_VIEW}
    if kind == "store_summary":
        return rest == "sealed"
    if kind == "project_status":
        return rest in model.project_status()
    if kind == "chat":
        return rest in {f.name for f in dataclasses.fields(Reply)}
    if kind == "register":
        path, _, key = rest.partition(":")
        node: Any = json.loads((B / path.strip()).read_text(encoding="utf-8"))
        for part in key.strip().split("."):
            if part:
                node = node[part]
        return node is not None
    return False


def check(sample: dict) -> dict:
    """Step 55: what each place is asked, what it shows, and what it holds and does not show."""
    fields = sorted(_report_fields())
    on_cards = [f for f, _ in model.CARD_FIELDS]
    in_charts = sorted(
        {
            a.split(":", 1)[1].strip().split(".")[0]
            for c in CHARTS
            for a in c["data"]
            if a.startswith(("run_report:", "past_reports:"))
        }
    )
    housekeeping = [
        "cycle_id",
        "export",
        "export_sha256",
        "generated",
        "list_files",
        "store",
        "cannot_answer",
        "assumed",
        "as_of_source",
        "refused",
    ]
    return {
        "run_report_fields": fields,
        "shown_on_cards_today": on_cards,
        "not_shown_today": [f for f in fields if f not in on_cards and f not in housekeeping],
        "said_in_words_not_drawn": housekeeping,
        "drawn_by_the_design": in_charts,
        "places": [
            {
                "place": "Home",
                "asked": "how did the last cycle go, and what do I do next?",
                "shows_today": "a card for the last cycle -- its status, its size, its decision -- and the next step",
                "holds_and_does_not_show": "the last cycle's edge and its health checks; the trend across cycles",
            },
            {
                "place": "Run a cycle",
                "asked": "is the list ready, is it any good, and is the model healthy?",
                "shows_today": f"seven cards from the run report ({', '.join(on_cards)}), one of them with a ring, and the list",
                "holds_and_does_not_show": "the edge in late value; every health check with its threshold and sampling error; the thresholds and their sources; the largest invoices past the first; what became of earlier lists; where the list's weight lies",
            },
            {
                "place": "Past cycles",
                "asked": "how has it gone over time?",
                "shows_today": "a table of sealed cycles, and a chosen cycle's cards",
                "holds_and_does_not_show": "every cycle's own report: the trend of its size, its edge and its health",
            },
            {
                "place": "Chat",
                "asked": "what does the ledger say?",
                "shows_today": "the answer in words, the query a computation ran",
                "holds_and_does_not_show": "the table a computed answer comes from (the reply carries it; the window's model does not pass it on)",
            },
            {
                "place": "Project",
                "asked": "where does the project stand, and what did it find?",
                "shows_today": "each stage a bar that grows to its status, the open steps, the documents",
                "holds_and_does_not_show": "the public evidence: the ranking on every public ledger (Feasibility 04), how a model ages (OKSeries 02)",
            },
        ],
        "measured_on": f"{len(sample.get('cycles', []))} real cycles (data/interim/b2b7/viz_sample.json, kept out of git)",
    }


def rules(sample_report: dict) -> dict:
    """The rules every chart keeps, each decided over the catalogue rather than asserted."""
    allowed = set(PALETTE["series"]) | {
        "series.0",
        "series.1",
        "context",
        "track",
        "status (by status_of)",
    }
    out = {
        "every_chart_answers_one_question": all(c["question"].endswith("?") for c in CHARTS),
        "every_chart_draws_only_held_figures": all(
            _resolves(a, sample_report) for c in CHARTS for a in c["data"]
        ),
        "unresolved_addresses": [
            f"{c['id']}: {a}" for c in CHARTS for a in c["data"] if not _resolves(a, sample_report)
        ],
        "no_chart_has_two_y_scales": all(c["y_scales"] <= 1 for c in CHARTS),
        "at_most_two_series_carry_identity_by_colour": all(c["series"] <= 2 for c in CHARTS),
        "every_colour_is_a_palette_role": all(
            v in allowed for c in CHARTS for v in c["colours"].values()
        ),
        "every_chart_has_a_still_form": all(c["still"] for c in CHARTS),
        "every_chart_states_its_scale": all(c.get("scale") for c in CHARTS),
        "every_trend_keeps_zero_in_view": all(
            "zero in view" in c["scale"] for c in CHARTS if c["id"] in ("V-8", "V-9", "V-14")
        ),
        "every_chart_has_an_empty_state": all(c["empty"] for c in CHARTS),
        "every_chart_has_a_table_twin": all(c["table"] for c in CHARTS),
        "tooltips_never_gate": all(c["hover"] for c in CHARTS),
        "status_always_has_an_icon_and_a_word": all(
            s["icon"] and s["word"] for s in PALETTE["status"].values()
        ),
        "every_check_status_has_a_place_on_the_scale": set(PALETTE["status_of"])
        == {"ok", "warn", "alarm"},
        "motion_longest_ms": motion.LONGEST_MS,
        "every_motion_is_named_by_the_windows_constants": all(
            named and all(hasattr(motion, k) for k in named)
            for named in (re.findall(r"\b[A-Z]+_MS\b", c["motion"]) for c in CHARTS)
        ),
        "no_motion_longer_than_the_window_allows": all(
            getattr(motion, k, 10**9) <= motion.LONGEST_MS
            for c in CHARTS
            for k in re.findall(r"\b[A-Z]+_MS\b", c["motion"])
        ),
    }
    return out


# ---------------------------------------------------------------------------------- wireframes
NAVY = LIGHT["PRIMARY"]
PANEL = LIGHT["PANEL"]
BLUE, ORANGE = PALETTE["series"]
GREY = PALETTE["context"]
TRACK = PALETTE["track"]
GRID = PALETTE["gridline"]
BASE = PALETTE["baseline"]
INK, MUTED = LIGHT["INK"], LIGHT["MUTED"]
FONT = ["Segoe UI", "DejaVu Sans"]
plt.rcParams["font.family"] = FONT
# Short names for the health checks where a tile is small; the full name is in the hover and the
# table twin, exactly as the report words it.
SHORT = {
    "base_rate_vs_calibration": "base rate",
    "prediction_psi": "score drift",
    "top_decile_calibration": "top tenth",
    "model_age_days": "model age",
}
LARGEST_SHOWN = 8


def _screen(title: str, active: str):
    """A window: the sidebar with its five places, the content on the panel."""
    fig = plt.figure(figsize=(13.0, 8.2), dpi=110)
    fig.patch.set_facecolor(PANEL)
    side = fig.add_axes([0, 0, 0.16, 1])
    side.set_xlim(0, 1)
    side.set_ylim(0, 1)
    side.axis("off")
    side.add_patch(Rectangle((0, 0), 1, 1, color=NAVY))
    side.text(0.12, 0.94, "Shironeko", color="white", fontsize=15, fontweight="bold", va="center")
    for i, (key, word, glyph, _k) in enumerate(app.PLACES):
        y = 0.84 - i * 0.075
        if key == active:
            side.add_patch(Rectangle((0, y - 0.03), 1, 0.06, color=LIGHT["SIDEBAR_HOVER"]))
            side.add_patch(Rectangle((0, y - 0.03), 0.025, 0.06, color=LIGHT["ACCENT"]))
        side.text(0.12, y, f"{glyph}   {word}", color="white", fontsize=11, va="center")
    side.text(
        0.12,
        0.04,
        "Nothing leaves this machine\nunless you ask Claude.",
        color="#C9D3E6",
        fontsize=7.5,
        va="bottom",
    )
    fig.text(0.185, 0.955, title, fontsize=17, fontweight="bold", color=NAVY, va="center")
    return fig


def _card(fig, x, y, w, h, title: str | None = None, sub: str | None = None):
    """A white card on the panel, with its title and its line beneath."""
    ax = fig.add_axes([0, 0, 1, 1], zorder=0)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.add_patch(
        FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0,rounding_size=0.008", fc="white", ec="#E3E6EC", lw=1
        )
    )
    if title:
        fig.text(
            x + 0.012, y + h - 0.03, title, fontsize=11, fontweight="bold", color=INK, va="center"
        )
    if sub:
        fig.text(x + 0.012, y + h - 0.058, sub, fontsize=8.5, color=MUTED, va="center")
    return ax


def _plain(ax):
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(BASE)
    ax.tick_params(colors=MUTED, labelsize=8, length=0)
    ax.set_facecolor("white")


def _pct(x: float, n: int = 1) -> str:
    return f"{x * 100:.{n}f} %"


def _words(text: str, width: int) -> str:
    """Cut at a word, never through one, with an ellipsis when anything was cut."""
    if len(text) <= width:
        return text
    cut = text[:width].rsplit(" ", 1)[0]
    return cut.rstrip(",;:") + " …"


def _compact(v: float) -> str:
    for unit, n in (("M", 1e6), ("K", 1e3)):
        if v >= n:
            return f"{v / n:,.0f}{unit}"
    return f"{v:,.0f}"


def _dumbbell(fig, rect, edge: dict) -> None:
    ax = fig.add_axes(rect)
    _plain(ax)
    rows = [
        (
            "Late value reached",
            edge["late_value_size"],
            edge["late_value_model"],
            edge["edge_late_value"],
        ),
        (
            "Late invoices found",
            edge["late_found_size"],
            edge["late_found_model"],
            edge["edge_late_found"],
        ),
    ]
    for i, (name, s, m, d) in enumerate(rows):
        ax.plot([s, m], [i, i], color=GREY, lw=2, solid_capstyle="round", zorder=1)
        ax.scatter([s], [i], s=110, color=GREY, edgecolor="white", linewidth=2, zorder=2)
        ax.scatter([m], [i], s=110, color=BLUE, edgecolor="white", linewidth=2, zorder=3)
        ax.text(
            (s + m) / 2,
            i + 0.24,
            f"{'+' if d >= 0 else '−'}{abs(d) * 100:.1f} points",
            ha="center",
            fontsize=9,
            color=INK,
            fontweight="bold",
        )
        ax.text(-0.02, i, name, ha="right", va="center", fontsize=9, color=INK)
        ax.text(s, i - 0.3, _pct(s), ha="center", fontsize=7.5, color=MUTED)
        ax.text(m, i - 0.3, _pct(m), ha="center", fontsize=7.5, color=INK)
    ax.set_xlim(0, 1)
    ax.set_ylim(-0.7, 1.75)
    ax.set_yticks([])
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1])
    ax.set_xticklabels(["0 %", "25 %", "50 %", "75 %", "100 %"])
    # the legend: two keys, far enough apart that neither label runs into the other
    for x, colour, word in ((0.40, GREY, "sorting by size"), (0.72, BLUE, "this list")):
        ax.scatter([x], [1.62], s=50, color=colour, edgecolor="white")
        ax.text(x + 0.025, 1.62, word, va="center", fontsize=8, color=MUTED)


def _status_tiles(fig, x, y, w, h, checks: list[dict]) -> None:
    ax = fig.add_axes([x, y, w, h])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    n = max(len(checks), 1)
    th = 1 / n
    for i, c in enumerate(checks):
        st = PALETTE["status"][PALETTE["status_of"].get(c.get("status"), "good")]
        y0 = 1 - (i + 1) * th + 0.015
        ax.add_patch(Rectangle((0.0, y0), 0.01, th - 0.03, color=st["colour"]))
        ax.text(
            0.035,
            y0 + th * 0.62,
            f"{st['icon']}  {st['word']}",
            fontsize=8.5,
            fontweight="bold",
            color=INK,
            va="center",
        )
        ax.text(
            0.17, y0 + th * 0.62, c["name"].replace("_", " "), fontsize=8.5, color=INK, va="center"
        )
        ax.text(
            0.17,
            y0 + th * 0.25,
            _words(str(c.get("reading", "")), 64),
            fontsize=7.5,
            color=MUTED,
            va="center",
        )
        val, thr = c.get("value"), c.get("threshold")
        if isinstance(val, (int, float)) and isinstance(thr, (int, float)) and thr:
            frac = min(abs(val) / abs(thr), 1.5) / 1.5
            ax.add_patch(Rectangle((0.74, y0 + th * 0.48), 0.24, th * 0.22, color=TRACK))
            ax.add_patch(Rectangle((0.74, y0 + th * 0.48), 0.24 * frac, th * 0.22, color=BLUE))
            ax.plot([0.74 + 0.24 / 1.5] * 2, [y0 + th * 0.40, y0 + th * 0.78], color=INK, lw=1.6)
            ax.text(
                0.74 + 0.24 / 1.5,
                y0 + th * 0.22,
                "its limit",
                fontsize=6.5,
                color=MUTED,
                ha="center",
            )


def _largest(fig, x, y, w, h, rows: list[dict]) -> None:
    ax = fig.add_axes([x, y, w, h])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    shown = sorted(rows, key=lambda r: -r["amount"])[:LARGEST_SHOWN]
    top = max(r["amount"] for r in shown)
    # a committed figure carries no ledger's ids: each invoice by its place here, each payer by a
    # letter -- the same letter where two rows share a payer, as the window would show it
    letters: dict[str, str] = {}
    for r in shown:
        letters.setdefault(str(r["customer_id"]), "ABCDEFGH"[len(letters)])
    rh = 1 / (len(shown) + 1.6)
    for lab, xx in (
        ("Rank", 0.0),
        ("Invoice  ·  payer", 0.09),
        ("Amount", 0.47),
        ("Chance of being late", 0.77),
    ):
        ax.text(xx, 1 - rh * 0.5, lab, fontsize=7.5, color=MUTED, va="center")
    for i, r in enumerate(shown):
        yy = 1 - (i + 1.5) * rh
        ax.text(0.0, yy, f"{r['rank']:,}", fontsize=8.5, color=INK, va="center")
        ax.text(
            0.09,
            yy,
            f"invoice {i + 1}  ·  payer {letters[str(r['customer_id'])]}",
            fontsize=7.5,
            color=INK,
            va="center",
        )
        bw = 0.2 * r["amount"] / top
        ax.add_patch(
            FancyBboxPatch(
                (0.47, yy - rh * 0.2),
                bw,
                rh * 0.4,
                boxstyle="round,pad=0,rounding_size=0.004",
                color=BLUE,
            )
        )
        ax.text(0.47 + bw + 0.008, yy, _compact(r["amount"]), fontsize=7.5, color=INK, va="center")
        ax.add_patch(Rectangle((0.77, yy - rh * 0.18), 0.16, rh * 0.36, color=TRACK))
        ax.add_patch(Rectangle((0.77, yy - rh * 0.18), 0.16 * r["p_late"], rh * 0.36, color=BLUE))
        ax.text(0.94, yy, _pct(r["p_late"], 0), fontsize=7.5, color=INK, va="center")
    more = len(rows) - len(shown)
    if more > 0:
        ax.text(
            0.0,
            rh * 0.35,
            f"the eight largest by amount; {more:,} more in the table -- ids masked here, the window shows the team's own",
            fontsize=7.5,
            color=MUTED,
            va="center",
        )


def _risk_map(fig, rect, rows: list[dict], on_list: int) -> None:
    from matplotlib.ticker import FuncFormatter

    ax = fig.add_axes(rect)
    _plain(ax)
    ax.spines["left"].set_visible(True)
    ax.spines["left"].set_color(BASE)
    fifth = on_list / 5
    rest = [r for r in rows if r["rank"] > fifth]
    first = [r for r in rows if r["rank"] <= fifth]
    ax.scatter(
        [max(r["amount"], 1) for r in rest],
        [r["p_late"] for r in rest],
        s=14,
        color=GREY,
        edgecolor="white",
        linewidth=0.6,
        alpha=0.9,
    )
    ax.scatter(
        [max(r["amount"], 1) for r in first],
        [r["p_late"] for r in first],
        s=16,
        color=BLUE,
        edgecolor="white",
        linewidth=0.6,
    )
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _p: _compact(v)))
    ax.set_ylim(0, 1)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1])
    ax.set_yticklabels(["0 %", "25 %", "50 %", "75 %", "100 %"])
    ax.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_xlabel("amount (log scale)", fontsize=8, color=MUTED)
    ax.set_ylabel("chance of being late", fontsize=8, color=MUTED)


def _risk_legend(fig, x, y) -> None:
    for i, (colour, word) in enumerate(((BLUE, "the first fifth by rank"), (GREY, "the rest"))):
        fig.text(x + i * 0.13, y, "●", color=colour, fontsize=10, va="center")
        fig.text(x + i * 0.13 + 0.012, y, word, color=MUTED, fontsize=8, va="center")


def _parts_bar(fig, rect, parts: list[tuple[str, float, str]], note: str) -> None:
    ax = fig.add_axes(rect)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    total = sum(p[1] for p in parts) or 1
    x0 = 0.0
    for name, v, colour in parts:
        w = v / total
        ax.add_patch(Rectangle((x0, 0.45), max(w - 0.004, 0), 0.3, color=colour))
        ax.text(x0 + 0.004, 0.2, f"{name}: {v:,.0f}", fontsize=8, color=INK, va="center")
        x0 += w
    ax.text(0, 0.92, note, fontsize=8, color=MUTED, va="center")


def wireframe_result(sample: dict, path) -> None:
    cyc = sample["cycles"][-1]
    rows = sample["list"]["rows"]
    fig = _screen("Run a cycle — the result", "run")
    cards = model.summary_cards(cyc)[:4]
    for i, c in enumerate(cards):
        x = 0.185 + i * 0.198
        _card(fig, x, 0.80, 0.188, 0.11)
        fig.text(x + 0.012, 0.885, c["label"], fontsize=8.5, color=MUTED)
        fig.text(x + 0.012, 0.845, c["value"], fontsize=13, fontweight="bold", color=INK)
        if c.get("note"):
            fig.text(x + 0.012, 0.815, _words(str(c["note"]), 38), fontsize=7, color=MUTED)
    e = cyc["edge_over_size"]
    _card(
        fig,
        0.185,
        0.47,
        0.39,
        0.31,
        "V-1  Did this list beat sorting by size?",
        f"at a fifth of the list, on {e['n']:,} matured invoices",
    )
    _dumbbell(fig, [0.30, 0.50, 0.25, 0.20], e)
    _card(
        fig,
        0.59,
        0.47,
        0.385,
        0.31,
        "V-2  Is the model still healthy?",
        f"{cyc['monitor']['n_scored']:,} matured invoices checked",
    )
    _status_tiles(fig, 0.60, 0.48, 0.365, 0.215, cyc["monitor"]["checks"])
    _card(
        fig,
        0.185,
        0.03,
        0.39,
        0.42,
        "V-3  Which large invoices need watching?",
        "listed for their size; their rank is where their chance puts them",
    )
    _largest(fig, 0.197, 0.045, 0.37, 0.34, cyc["largest_invoices"])
    _card(
        fig,
        0.59,
        0.17,
        0.385,
        0.28,
        "V-4  Where does the work on this list lie?",
        f"{len(rows):,} of the list's {cyc['rows']:,} rows: the first {min(50, len(rows))} by rank, then an even spread",
    )
    _risk_legend(fig, 0.605, 0.375)
    _risk_map(fig, [0.645, 0.205, 0.31, 0.155], rows, cyc["rows"])
    o = cyc.get("outcomes") or {}
    _card(fig, 0.59, 0.03, 0.385, 0.125, "V-7  What became of earlier lists?")
    if o:
        _parts_bar(
            fig,
            [0.60, 0.04, 0.36, 0.07],
            [
                ("with an outcome", o["with_an_outcome"], BLUE),
                ("not yet", o["rows_on_earlier_lists"] - o["with_an_outcome"], TRACK),
            ],
            f"of {o['rows_on_earlier_lists']:,} rows on earlier lists; late among those with an outcome: {o['late_among_them']:,}",
        )
    fig.savefig(path, dpi=110, facecolor=PANEL)
    plt.close(fig)


def wireframe_past(sample: dict, path) -> None:
    cycles = sample["cycles"]
    fig = _screen("Past cycles — how the book has moved", "past")
    xs = list(range(len(cycles)))
    _card(
        fig,
        0.185,
        0.03,
        0.79,
        0.88,
        "V-8  How has the book moved from cycle to cycle?",
        "every point is that cycle's own run report; one time axis, three scales, three charts",
    )
    lim = (-0.5, len(xs) - 0.5 + 0.55)
    # panel 1: the invoices on each list
    fig.text(0.205, 0.80, "Invoices on the list", fontsize=9, fontweight="bold", color=INK)
    ax1 = fig.add_axes([0.25, 0.63, 0.66, 0.15])
    _plain(ax1)
    ax1.bar(xs, [c["rows"] for c in cycles], width=0.16, color=BLUE)
    for x, c in zip(xs, cycles, strict=True):
        ax1.text(x, c["rows"], f"{c['rows']:,}", ha="center", va="bottom", fontsize=8, color=INK)
    ax1.set_xticks([])
    ax1.set_yticks([])
    ax1.set_xlim(lim)
    # panel 2: the edge, two series on one scale in points, zero in view
    fig.text(
        0.205, 0.585, "Edge over sorting by size, points", fontsize=9, fontweight="bold", color=INK
    )
    ax2 = fig.add_axes([0.25, 0.33, 0.66, 0.235])
    _plain(ax2)
    measured = [
        x
        for x, c in zip(xs, cycles, strict=True)
        if (c.get("edge_over_size") or {}).get("measured")
    ]
    found = [cycles[x]["edge_over_size"]["edge_late_found"] * 100 for x in measured]
    value = [cycles[x]["edge_over_size"]["edge_late_value"] * 100 for x in measured]
    ax2.axhline(0, color=BASE, lw=1)
    ax2.plot(measured, found, color=BLUE, lw=2, marker="o", ms=7, mec="white", mew=2)
    ax2.plot(measured, value, color=ORANGE, lw=2, marker="o", ms=7, mec="white", mew=2)
    ax2.text(
        measured[-1] + 0.08,
        found[-1],
        f"invoices found {found[-1]:+.1f}",
        fontsize=8,
        color=INK,
        va="center",
    )
    ax2.text(
        measured[-1] + 0.08,
        value[-1],
        f"late value {value[-1]:+.1f}",
        fontsize=8,
        color=INK,
        va="center",
    )
    lo, hi = min([0, *found, *value]), max([0, *found, *value])
    for x in xs:
        if x not in measured:
            ax2.text(
                x,
                (lo + hi) / 2,
                "not measured:\na first cycle\ntrains",
                ha="center",
                va="center",
                fontsize=7.5,
                color=MUTED,
            )
    ax2.set_xticks([])
    ax2.set_xlim(lim)
    ax2.set_ylim(lo - 8, hi + 8)
    ax2.grid(True, axis="y", color=GRID, lw=0.8)
    for x, colour, word in (
        (0.55, BLUE, "late invoices found"),
        (0.72, ORANGE, "late value reached"),
    ):
        fig.text(x, 0.585, "—", color=colour, fontsize=12, va="center", fontweight="bold")
        fig.text(x + 0.016, 0.585, word, color=MUTED, fontsize=8, va="center")
    # panel 3: each cycle's health, a tile per check, short names; then the shared axis
    fig.text(0.205, 0.285, "Health checks", fontsize=9, fontweight="bold", color=INK)
    ax3 = fig.add_axes([0.25, 0.115, 0.66, 0.16])
    ax3.set_xlim(lim)
    ax3.set_ylim(0, 1)
    ax3.axis("off")
    for x, c in zip(xs, cycles, strict=True):
        checks = (c.get("monitor") or {}).get("checks", [])
        for j, ch in enumerate(checks[:4]):
            st = PALETTE["status"][PALETTE["status_of"].get(ch["status"], "good")]
            yy = 0.86 - j * 0.24
            ax3.add_patch(
                FancyBboxPatch(
                    (x - 0.2, yy - 0.09),
                    0.4,
                    0.18,
                    boxstyle="round,pad=0,rounding_size=0.02",
                    fc="white",
                    ec=st["colour"],
                    lw=1.6,
                )
            )
            ax3.text(
                x,
                yy,
                f"{st['icon']} {SHORT.get(ch['name'], ch['name'])}",
                ha="center",
                va="center",
                fontsize=7.5,
                color=INK,
            )
        if not checks:
            ax3.text(
                x,
                0.5,
                "no checks yet:\nnothing has matured",
                ha="center",
                va="center",
                fontsize=7.5,
                color=MUTED,
            )
    for x, c in zip(xs, cycles, strict=True):
        fig.text(
            0.25 + 0.66 * (x - lim[0]) / (lim[1] - lim[0]),
            0.06,
            f"{c['as_of']}\n{str((c.get('decision') or {}).get('action', '')).capitalize()}",
            ha="center",
            va="center",
            fontsize=8.5,
            color=INK,
        )
    fig.savefig(path, dpi=110, facecolor=PANEL)
    plt.close(fig)


def wireframe_home(sample: dict, path) -> None:
    cycles = sample["cycles"]
    cyc = cycles[-1]
    e = cyc["edge_over_size"]
    fig = _screen("Home", "home")
    _card(
        fig,
        0.185,
        0.50,
        0.40,
        0.41,
        "V-9  How did the last cycle go?",
        f"the cycle scored as of {cyc['as_of']}",
    )
    fig.text(
        0.205,
        0.715,
        _pct(e["late_found_model"]),
        fontsize=40,
        fontweight="bold",
        color=INK,
        va="center",
    )
    fig.text(0.205, 0.635, "of late invoices found in the list's top fifth", fontsize=10, color=INK)
    fig.text(
        0.205, 0.603, f"sorting by size finds {_pct(e['late_found_size'])}", fontsize=9, color=MUTED
    )
    # the edge the list loses, as plainly as the one it wins (FL-64)
    fig.text(
        0.205,
        0.545,
        f"and {_pct(e['late_value_model'])} of the late value, where sorting by size reaches "
        f"{_pct(e['late_value_size'])}",
        fontsize=10,
        color=INK,
    )
    # the sparkline keeps zero in view, so a small change looks small
    sp = fig.add_axes([0.43, 0.64, 0.13, 0.10])
    sp.axis("off")
    ys = [
        c["edge_over_size"]["edge_late_found"] * 100
        for c in cycles
        if (c.get("edge_over_size") or {}).get("measured")
    ]
    sp.axhline(0, color=GRID, lw=1)
    sp.plot(range(len(ys)), ys, color=GREY, lw=2)
    sp.scatter(
        [len(ys) - 1], [ys[-1]], s=40, color=BLUE, edgecolor="white", linewidth=1.5, zorder=3
    )
    sp.set_ylim(min(0, *ys) - 2, max(0, *ys) + 4)
    sp.set_xlim(-0.3, len(ys) - 0.7)
    fig.text(
        0.43,
        0.75,
        "edge in late invoices found,\ncycle by cycle, from zero",
        fontsize=7.5,
        color=MUTED,
        linespacing=1.15,
    )
    fig.text(0.43, 0.625, f"{ys[-1]:+.1f} points now", fontsize=7.5, color=INK)
    tiles = [
        ("On the list", f"{cyc['rows']:,} invoices"),
        ("Scored as of", cyc["as_of"]),
        ("The model", str((cyc.get("decision") or {}).get("action", "")).capitalize()),
    ]
    st = PALETTE["status"][
        PALETTE["status_of"].get((cyc.get("monitor") or {}).get("status", "ok"), "good")
    ]
    tiles.append(("Health", f"{st['icon']}  {st['word']}"))
    for i, (lab, val) in enumerate(tiles):
        x = 0.185 + i * 0.199
        _card(fig, x, 0.33, 0.189, 0.14)
        fig.text(x + 0.012, 0.43, lab, fontsize=8.5, color=MUTED)
        fig.text(x + 0.012, 0.375, val, fontsize=13, fontweight="bold", color=INK)
    _card(fig, 0.60, 0.50, 0.375, 0.41, "What to do next")
    fig.text(0.615, 0.80, "▶  Run this cycle's export", fontsize=12, color=NAVY, fontweight="bold")
    fig.text(
        0.615,
        0.75,
        "The next export runs the same way: choose it,\ncheck the columns, run.",
        fontsize=9,
        color=MUTED,
        va="top",
    )
    fig.savefig(path, dpi=110, facecolor=PANEL)
    plt.close(fig)


STAGE_WORDS = {
    "problem statement": "problem\nstatement",
    "data planning": "data\nplanning",
    "requirement analysis": "requirement\nanalysis",
    "validation with a partner": "validation with\na partner",
    "validation on public evidence": "validation on\npublic evidence",
}


def wireframe_project(path) -> None:
    pub = json.loads((B / "studies" / "public_ledgers.json").read_text(encoding="utf-8"))
    lng = json.loads((B / "studies" / "long_series.json").read_text(encoding="utf-8"))
    drift = json.loads((B / "studies" / "drift.json").read_text(encoding="utf-8"))
    status = model.project_status()
    fig = _screen("Project — where it stands and what it found", "project")
    _card(
        fig,
        0.185,
        0.70,
        0.79,
        0.21,
        "V-11  Where does the project stand?",
        f"{status['steps_done']} of {status['steps']} steps done",
    )
    stages = status["stages"]
    ax = fig.add_axes([0.195, 0.712, 0.77, 0.11])
    ax.set_xlim(0, len(stages))
    ax.set_ylim(0, 1)
    ax.axis("off")
    icons = {"closed": "✓", "done": "✓", "open": "◐", "not started": "○"}
    for i, s in enumerate(stages):
        word = s["status"]
        filled = word in ("closed", "done")
        retired = word.startswith("retired")
        colour = BLUE if filled else (GREY if retired else "white")
        poly = Polygon(
            [
                (i + 0.02, 0.12),
                (i + 0.86, 0.12),
                (i + 0.98, 0.52),
                (i + 0.86, 0.92),
                (i + 0.02, 0.92),
                (i + 0.14, 0.52),
            ],
            closed=True,
            fc=colour,
            ec=BLUE if not retired else GREY,
            lw=1.2,
        )
        ax.add_patch(poly)
        ink = "white" if (filled or retired) else INK
        ax.text(
            i + 0.52,
            0.64,
            STAGE_WORDS.get(s["stage"], s["stage"]),
            ha="center",
            va="center",
            fontsize=6.8,
            color=ink,
            linespacing=1.0,
        )
        ax.text(
            i + 0.52,
            0.28,
            f"{icons.get(word, '⊘')} {word.split(':')[0]}",
            ha="center",
            va="center",
            fontsize=6.5,
            color=ink,
        )

    # V-12: the public ledgers, each evaluation a row, its own name
    def name_of(k: str, v: dict) -> str:
        n = v["ledger"].split(",")[0]
        return f"{n} (its own due dates)" if v.get("same_ledger_as") else n

    led = [
        (name_of(k, v), v["lead_over_size"])
        for k, v in pub["ledgers"].items()
        if v.get("evaluated")
    ]
    _card(
        fig,
        0.185,
        0.03,
        0.43,
        0.65,
        "V-12  Does the ranking hold on other ledgers?",
        "lead over sorting by size at a fifth, points, with its 95 % interval",
    )
    for k, (part, title) in enumerate(
        (
            ("late_invoices_found", "late invoices found"),
            ("late_value_reached", "late value reached"),
        )
    ):
        a = fig.add_axes([0.375 + k * 0.12, 0.08, 0.10, 0.50])
        _plain(a)
        a.axvline(0, color=BASE, lw=1)
        for i, (name, lead) in enumerate(led):
            x = lead[part]
            lo, hi = x["interval_95"]
            c = BLUE if x["excludes_zero"] else GREY
            a.plot([lo * 100, hi * 100], [i, i], color=c, lw=2, solid_capstyle="round")
            a.scatter(
                [x["lead"] * 100], [i], s=40, color=c, edgecolor="white", linewidth=1.5, zorder=3
            )
            if k == 0:
                fig.text(
                    0.37,
                    0.08 + 0.50 * (i + 0.5) / len(led),
                    name,
                    ha="right",
                    va="center",
                    fontsize=7,
                    color=INK,
                )
        a.set_yticks([])
        a.set_ylim(-0.5, len(led) - 0.5)
        a.set_title(title, fontsize=8, color=MUTED)
    fig.text(0.205, 0.05, "● clear of zero", color=BLUE, fontsize=7.5)
    fig.text(0.27, 0.05, "● not clear", color=GREY, fontsize=7.5)
    # V-13: how a model ages; AUC from 0.5, a random list's, so the axis means something
    auc = lng["decay_by_model_age_years"]["auc"]
    five = drift["decay_by_model_age_years"]["auc"]
    _card(
        fig,
        0.63,
        0.03,
        0.345,
        0.65,
        "V-13  How fast does a model age?",
        "mean AUC by a model's age in years; 0.5 is a random list",
    )
    a = fig.add_axes([0.665, 0.10, 0.27, 0.43])
    _plain(a)
    a.spines["left"].set_visible(True)
    a.spines["left"].set_color(BASE)
    xs = sorted(int(k) for k in auc)
    x5 = sorted(int(k) for k in five)
    a.axhline(0.5, color=BASE, lw=1)
    a.text(8, 0.505, "random", fontsize=7, color=MUTED, ha="right", va="bottom")
    a.plot(
        x5,
        [five[str(x)]["mean_auc"] for x in x5],
        color=ORANGE,
        lw=2,
        marker="o",
        ms=6,
        mec="white",
        mew=1.5,
        label="five-year series",
    )
    a.plot(
        xs,
        [auc[str(x)]["mean_auc"] for x in xs],
        color=BLUE,
        lw=2,
        marker="o",
        ms=6,
        mec="white",
        mew=1.5,
        label="long series, eight years",
    )
    a.text(
        xs[-1] + 0.15,
        auc[str(xs[-1])]["mean_auc"],
        f"{auc[str(xs[-1])]['mean_auc']:.3f}",
        fontsize=7.5,
        color=INK,
        va="center",
    )
    a.text(
        0.15, auc["0"]["mean_auc"] + 0.01, f"{auc['0']['mean_auc']:.3f}", fontsize=7.5, color=INK
    )
    a.set_ylim(0.45, 0.9)
    a.set_xlim(-0.3, 9.2)
    a.grid(True, axis="y", color=GRID, lw=0.8)
    a.set_axisbelow(True)
    a.set_xlabel("model age, years", fontsize=8, color=MUTED)
    a.legend(fontsize=7.5, frameon=False, loc="upper right")
    fig.savefig(path, dpi=110, facecolor=PANEL)
    plt.close(fig)


def wireframe_chat(sample: dict, path) -> None:
    cyc = sample["cycles"][-1]
    top = sorted(cyc["largest_invoices"], key=lambda r: -r["amount"])[:5]
    fig = _screen("Chat", "chat")
    _card(fig, 0.185, 0.72, 0.79, 0.16)
    fig.text(0.205, 0.83, "You", fontsize=9, color=MUTED)
    fig.text(
        0.205,
        0.785,
        "(a question asking for the five largest invoices on the list)",
        fontsize=11,
        color=MUTED,
        style="italic",
    )
    _card(
        fig,
        0.185,
        0.10,
        0.79,
        0.58,
        "V-10  A computed answer, drawn",
        "answered by the query tool, on this machine; the table under the chart is the reply's own",
    )
    fig.text(
        0.205, 0.58, "The five largest invoices on the list, by amount:", fontsize=10, color=INK
    )
    a = fig.add_axes([0.33, 0.32, 0.45, 0.23])
    a.axis("off")
    m = max(r["amount"] for r in top)
    for i, r in enumerate(reversed(top)):
        w = r["amount"] / m
        a.add_patch(
            FancyBboxPatch(
                (0, i + 0.25), w, 0.5, boxstyle="round,pad=0,rounding_size=0.06", color=BLUE
            )
        )
        a.text(w + 0.01, i + 0.5, f"{r['amount']:,.2f}", va="center", fontsize=8, color=INK)
        # a committed figure carries no ledger's ids: each invoice by its place, the largest first
        fig.text(
            0.325,
            0.32 + 0.23 * (i + 0.5) / len(top),
            f"invoice {len(top) - i}",
            ha="right",
            va="center",
            fontsize=8,
            color=INK,
        )
    a.set_xlim(0, 1.25)
    a.set_ylim(0, len(top))
    # the reply's own table, under the chart: the chart's twin, every figure it draws
    fig.text(0.33, 0.285, "invoice", fontsize=7.5, color=MUTED)
    fig.text(0.52, 0.285, "amount", fontsize=7.5, color=MUTED, ha="right")
    for k, r in enumerate(top):
        y = 0.262 - k * 0.021
        fig.text(0.33, y, f"invoice {k + 1}", fontsize=7.5, color=INK)
        fig.text(0.52, y, f"{r['amount']:,.2f}", fontsize=7.5, color=INK, ha="right")
    fig.text(
        0.205,
        0.135,
        "How: the list's rows, sorted by amount, the first five.   Answered by: the query tool.   "
        "Nothing was sent.   Ids masked here; the window shows the team's own.",
        fontsize=8.5,
        color=MUTED,
    )
    fig.savefig(path, dpi=110, facecolor=PANEL)
    plt.close(fig)


def wireframe_themes(path) -> None:
    """Phase D6: both themes side by side, every role drawn in its own colours and labelled with the
    contrast it was measured at. A swatch of the design, drawn from THEMES and the two palettes
    alone -- no cycle, no ledger, no figure of either."""
    fig = plt.figure(figsize=(13.0, 6.0), dpi=110)
    fig.patch.set_facecolor("white")
    fig.text(
        0.02,
        0.965,
        "Both themes: each colour where the window uses it, with its contrast (text needs 4.5:1, a mark 3:1)",
        fontsize=10,
        color="#595959",
        va="center",
    )
    for i, (name, pal) in enumerate((("light", PALETTE), ("dark", PALETTE_DARK))):
        t = THEMES[name]

        def ratio(a: str, b: str, t=t) -> str:
            return f"{contrast(t[a], t[b]):.1f}:1"

        ax = fig.add_axes((0.015 + i * 0.495, 0.03, 0.475, 0.9))
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis("off")
        ax.add_patch(Rectangle((0, 0), 1, 1, color=t["PANEL"]))
        ax.add_patch(Rectangle((0, 0), 0.25, 1, color=t["SIDEBAR"]))
        ax.text(0.03, 0.93, "Shironeko", color=t["ON_SIDEBAR"], fontsize=12, fontweight="bold")
        for k, (_key, word, glyph, _keys) in enumerate(app.PLACES):
            y = 0.82 - k * 0.075
            if k == 1:
                ax.add_patch(Rectangle((0, y - 0.03), 0.25, 0.06, color=t["SIDEBAR_HOVER"]))
                ax.add_patch(Rectangle((0, y - 0.03), 0.012, 0.06, color=t["ACCENT"]))
            ax.text(0.03, y, f"{glyph}  {word}", color=t["ON_SIDEBAR"], fontsize=9, va="center")
        ax.text(
            0.03,
            0.06,
            f"its text {ratio('ON_SIDEBAR', 'SIDEBAR')}",
            color=t["ON_SIDEBAR"],
            fontsize=8,
        )
        ax.text(0.29, 0.93, name.capitalize(), color=t["PRIMARY"], fontsize=15, fontweight="bold")
        ax.text(
            0.29,
            0.87,
            f"a heading {ratio('PRIMARY', 'PANEL')} -- muted text on the panel {ratio('MUTED', 'PANEL')}",
            color=t["MUTED"],
            fontsize=8.5,
        )
        ax.add_patch(
            FancyBboxPatch(
                (0.29, 0.26),
                0.67,
                0.56,
                boxstyle="round,pad=0,rounding_size=0.012",
                fc=t["SURFACE"],
                ec=t["LINE"],
                lw=1,
            )
        )
        ax.text(
            0.32,
            0.76,
            f"Ink on the card {ratio('INK', 'SURFACE')}",
            color=t["INK"],
            fontsize=10.5,
            fontweight="bold",
        )
        ax.text(0.32, 0.71, f"Muted text {ratio('MUTED', 'SURFACE')}", color=t["MUTED"], fontsize=9)
        ax.text(
            0.32,
            0.665,
            f"A link or a heading {ratio('PRIMARY', 'SURFACE')}",
            color=t["PRIMARY"],
            fontsize=9,
        )
        marks = [
            ("this list", pal["series"][0]),
            ("a second series", pal["series"][1]),
            ("context", pal["context"]),
        ]
        for k, (label, colour) in enumerate(marks):
            y = 0.58 - k * 0.055
            ax.plot([0.32, 0.4], [y, y], color=colour, lw=2.5, solid_capstyle="round")
            ax.text(
                0.42,
                y,
                f"{label}  {contrast(colour, pal['surface']):.1f}:1",
                color=t["MUTED"],
                fontsize=8.5,
                va="center",
            )
        for k, s in enumerate(pal["status"].values()):
            x = 0.32 + k * 0.2
            ax.text(x, 0.33, s["icon"], color=s["colour"], fontsize=13, va="center")
            ax.text(x + 0.035, 0.33, s["word"], color=t["INK"], fontsize=9, va="center")
        for x, fill, words in (
            (0.29, "FILL", "Run the cycle"),
            (0.62, "ATTENTION_FILL", "Needs a look"),
        ):
            ax.add_patch(
                FancyBboxPatch(
                    (x, 0.1),
                    0.3,
                    0.09,
                    boxstyle="round,pad=0,rounding_size=0.01",
                    fc=t[fill],
                    ec=t[fill],
                )
            )
            ax.text(
                x + 0.15,
                0.145,
                f"{words}  {ratio('ON_FILL', fill)}",
                color=t["ON_FILL"],
                fontsize=9,
                ha="center",
                va="center",
            )
    fig.savefig(path, dpi=110, facecolor="white")
    plt.close(fig)


def _sample() -> dict:
    """The three real cycles the wireframes are drawn from. Kept out of git, so a machine that has
    none makes it first: b2b7_viz_sample.py, a few minutes on the Oklahoma raw data."""
    if not SAMPLE.exists():
        maker = PROJECT_ROOT / "scripts" / "design" / "b2b7_viz_sample.py"
        subprocess.run([sys.executable, str(maker)], check=True)
    return json.loads(SAMPLE.read_text(encoding="utf-8"))


def main() -> None:
    sample = _sample()
    report = sample["cycles"][-1]
    FIG.mkdir(parents=True, exist_ok=True)
    paths = {
        "result": FIG / "viz_result.png",
        "past": FIG / "viz_past.png",
        "home": FIG / "viz_home.png",
        "project": FIG / "viz_project.png",
        "chat": FIG / "viz_chat.png",
        "themes": FIG / "viz_themes.png",  # phase D6: drawn from the themes alone
    }
    wireframe_result(sample, paths["result"])
    wireframe_past(sample, paths["past"])
    wireframe_home(sample, paths["home"])
    wireframe_project(paths["project"])
    wireframe_chat(sample, paths["chat"])
    wireframe_themes(paths["themes"])
    palette_digest = digest(PALETTE)
    doc = {
        "what": "The window's visualisations, designed: what each place is asked and does not yet show, a chart for each question, the palette and its validation, the rules every chart keeps, and wireframes drawn from three real cycles",
        "why": "The owner, 3 November 2026: '" + IN_THEIR_WORDS + "'",
        "generated": str(date.today()),
        "opened": OPENED,
        "check": check(sample),
        "palette": PALETTE,
        "validation": VALIDATION,
        "palette_digest": palette_digest,
        "palette_is_the_validated_one": palette_digest == VALIDATED_DIGEST,
        # phase D6: the dark theme -- its chart palette measured on the dark surface, and the
        # window's two themes with every text pair measured in each
        "palette_dark": PALETTE_DARK,
        "validation_dark": VALIDATION_DARK,
        "palette_dark_digest": digest(PALETTE_DARK),
        "palette_dark_is_the_validated_one": digest(PALETTE_DARK) == VALIDATED_DARK_DIGEST,
        "window_themes": themes(),
        "charts": CHARTS,
        "rules": rules(report),
        "needs_a_logic_change": NEEDS_A_LOGIC_CHANGE,
        # what the owner has decided, in their words, and what is still theirs to decide
        "answered_by_the_owner": [
            {
                "question": "whether to build the design (step 57, phase E9)",
                "answer": "build it",
                "on": "2026-11-03",
                "in_their_words": "go ahead and build it",
            },
            {
                "question": "whether the window should have a dark theme designed too",
                "answer": "yes: a dark theme is needed",
                "on": "2026-11-06",
                "in_their_words": "A dark theme is needed",
            },
        ],
        # what the owner left to be decided, and how it was decided -- by Claude, on their word
        "delegated_by_the_owner": [
            {
                "question": "whether any of the three charts that need a figure no report holds is worth unfreezing the cycle's run report for",
                "decided": "the edge at every depth, yes, as V-14 -- measured by the cycle inside the edge it already reports, no frozen module changed; the other two, no (needs_a_logic_change says why)",
                "by": "Claude",
                "on": "2026-11-06",
                "in_their_words": "i'll let you decide on the other two",
            },
            {
                "question": "whether to close the design stage, re-opened for phase D5",
                "decided": "yes, once phase D6 -- the dark theme -- was designed and its review clean",
                "by": "Claude",
                "on": "2026-11-06",
                "in_their_words": "i'll let you decide on the other two",
            },
        ],
        "for_the_owner": [],
        "wireframes": {
            k: str(p.relative_to(FIGURES.parent)).replace("\\", "/") for k, p in paths.items()
        },
        # what the wireframes were drawn from, by cycle and by count -- never a ledger's row
        "drawn_from": {
            "sample": "data/interim/b2b7/viz_sample.json, kept out of git and out of the record: it holds ledger rows",
            "how": sample["how"],
            "cycles": [
                {
                    "cycle_id": c["cycle_id"],
                    "as_of": c["as_of"],
                    "decision": (c.get("decision") or {}).get("action"),
                    "rows": c.get("rows"),
                    "edge_measured": bool((c.get("edge_over_size") or {}).get("measured")),
                    "edge_late_found": (c.get("edge_over_size") or {}).get("edge_late_found"),
                    "edge_late_value": (c.get("edge_over_size") or {}).get("edge_late_value"),
                    # step 60: the edge at every depth, as the cycle measured it when the three
                    # cycles were run again with it -- shares and edges, never a row
                    "edge_by_depth": [
                        {k: d[k] for k in ("depth", "edge_late_found", "edge_late_value")}
                        for d in (c.get("edge_over_size") or {}).get("by_depth") or []
                    ],
                }
                for c in sample["cycles"]
            ],
            "list_rows_drawn": len(sample["list"]["rows"]),
            "which": sample["list"]["which"],
        },
    }
    OUT.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    r = doc["rules"]
    print(
        f"{len(CHARTS)} charts; rules broken: "
        + (", ".join(k for k, v in r.items() if v is False) or "none")
    )
    print(
        f"palette digest {palette_digest[:12]} -- validated: {doc['palette_is_the_validated_one']}"
    )
    print(
        f"dark palette digest {doc['palette_dark_digest'][:12]} -- validated: "
        f"{doc['palette_dark_is_the_validated_one']}; text pairs lowest "
        f"{doc['window_themes']['lowest']}"
    )
    print(f"wrote {OUT} and {len(paths)} wireframes")


if __name__ == "__main__":
    main()
