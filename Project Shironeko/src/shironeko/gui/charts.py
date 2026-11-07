# ruff: noqa: E501
"""The window's charts (component C-19, phase D5): Design 07's catalogue, drawn on Tk canvases.

Each function draws one chart onto a canvas the window gives it, from figures the window's model
already holds -- a run report's fields, the list's rows one mark each, a register's figures, a chat
reply's table -- and returns a Chart: what it answers, its scale in words, the rows of its table,
and the sentence it drew instead when it had nothing to draw. Four rules hold every one, each
tested:

    nothing computed    every number printed is one the inputs hold, and the list's rows are
                        marks, never summed or counted (FL-35, D-26, FL-56)
    true size           one value axis at most, bars from zero, a log scale said on its axis, a
                        trend with the value that means nothing in view (R-49, FL-57, FL-59)
    colour by its job   the palette Design 07 measured: two series at most, every status an icon
                        and a word, the window's chrome colours never on data (R-48, FL-58, FL-60)
    motion is shapes    with the window's Motion, shapes grow and fade and figures stand still from
                        the first frame; reduced motion draws the last frame at once (R-45)

Every item is tagged with its chart and its role -- mark, bar, track, axis, grid, figure, label,
status, note, empty -- so the window and the tests can read back what was drawn.

Read-outs (step 61, FL-71): hovering over a mark shows its own row of the chart's table in a box
beside the pointer; a chart read along its time or its depth snaps a hairline to the nearest point
and reads every series there. A read-out holds nothing its table does not, and the table is a
click away for anyone who cannot hover. Nothing here
knows what a ledger is beyond the figures it is handed: this module is part of the views, and
imports only Tk, the window's motion and the house style.
"""

from __future__ import annotations

import hashlib
import json
import math
import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass, field
from tkinter import font as tkfont
from typing import Any

from shironeko.docstyle import pct
from shironeko.gui.motion import BASE_MS, FILL_MS, STAGGER_MS, Motion, blend

# ---------------------------------------------------------------------------------- the palette
#
# Design 07's, as measured on 3 November 2026 (design/viz.json validation): the data colours are
# not the window's -- its navy failed as a data colour -- and every chart is drawn on white.
PALETTE: dict[str, Any] = {
    "series": ["#2a78d6", "#eb6834"],
    "context": "#898781",
    "track": "#cde2fb",
    "gridline": "#e1e0d9",
    "baseline": "#c3c2b7",
    "surface": "#FFFFFF",
    "ink": "#1A1A1A",
    "muted": "#595959",
    "status": {
        "good": {"colour": "#0ca30c", "icon": "✓", "word": "OK"},
        "warning": {"colour": "#fab219", "icon": "!", "word": "Watch"},
        "critical": {"colour": "#d03b3b", "icon": "✕", "word": "Alarm"},
    },
    "status_of": {"ok": "good", "warn": "warning", "alarm": "critical"},
}
# Design 08's, measured on the dark card on 6 November 2026 (design/viz.json validation_dark): the
# same two hues at the steps a dark chart holds -- the light orange is too light there -- the track,
# gridline and baseline stepped down so they recede, and the statuses as they are in light.
PALETTE_DARK: dict[str, Any] = {
    "series": ["#3987e5", "#d95926"],
    "context": "#898781",
    "track": "#0d366b",
    "gridline": "#2c2c2a",
    "baseline": "#383835",
    "surface": "#1a1a19",
    "ink": "#f0efec",
    "muted": "#c3c2b7",
    "status": PALETTE["status"],
    "status_of": PALETTE["status_of"],
}
PALETTES = {"light": PALETTE, "dark": PALETTE_DARK}
# The light palette's roles by name, for whoever reads a light chart back; a chart itself takes its
# colours from the palette its Look carries.
BLUE, ORANGE = PALETTE["series"]
GREY, TRACK, GRID, BASE = (PALETTE[k] for k in ("context", "track", "gridline", "baseline"))
WHITE, INK, MUTED = (PALETTE[k] for k in ("surface", "ink", "muted"))
MINUS = "−"


def palette_digest(palette: dict[str, Any] | None = None) -> str:
    """A palette's fingerprint -- the light one's unless another is given: a changed colour fails a
    test until it is measured again."""
    text = json.dumps(PALETTE if palette is None else palette, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# What each chart answers, and its scale in words: Design 07's, word for word (a test holds them).
CATALOGUE = {
    "V-1": ("Did this list beat sorting by size?", "0-100 %, both rows on it"),
    "V-2": (
        "Is the model still healthy, and how close is each check to its limit?",
        "each check's own, from zero to half again its threshold; the threshold a tick",
    ),
    "V-3": (
        "Which large invoices need watching, and how likely is each to be late?",
        "amount from zero; chance from 0 to 100 %",
    ),
    "V-4": (
        "Where does the work on this list lie?",
        "amount on a log scale, said on the axis; chance from 0 to 100 %",
    ),
    "V-5": ("What did this cycle decide, and on which thresholds?", "none: words and values"),
    "V-6": ("How is the trial split?", "the whole trial, from zero"),
    "V-7": (
        "What became of the invoices on earlier lists?",
        "the rows on earlier lists, from zero",
    ),
    "V-8": (
        "How has the book moved from cycle to cycle?",
        "invoices from zero; the edge in points with zero in view, so a small change looks small",
    ),
    "V-9": (
        "How did the last cycle go?",
        "the sparkline with zero in view, so a small change looks small",
    ),
    "V-10": ("What does a computed answer look like?", "the values from zero"),
    "V-11": ("Where does the project stand?", "the stages in their order; the steps from zero"),
    "V-12": ("Does the ranking hold on other ledgers?", "points, with zero drawn"),
    "V-13": (
        "How fast does a model age?",
        "AUC from 0.5, a random list's, so a fall looks as large as it is",
    ),
    # phase D6 (Design 08)
    "V-14": (
        "How far down the list does its edge hold?",
        "the edge in points with zero in view; the depth from 5 to 100 % of the list",
    ),
}
# what a cycle did, in a word, where a trend names it (FL-62)
DID = {
    "train": "trained",
    "retrain": "retrained",
    "recalibrate": "recalibrated",
    "score": "scored",
    "keep": "kept",
}
# the health checks' short names, where a tile is small; the table has the full name
SHORT = {
    "base_rate_vs_calibration": "base rate",
    "prediction_psi": "score drift",
    "top_decile_calibration": "top tenth",
    "model_age_days": "model age",
}
CAP, TOP = 2000, 50  # the most rows the risk map draws, and the first ranks it always draws


@dataclass
class Look:
    """The window's fonts and its character width -- every size in a chart comes from them -- and
    the palette of the theme in force, which every colour in a chart comes from."""

    base: Any
    small: Any
    strong: Any
    figure: Any
    char: int
    palette: dict[str, Any] = field(default_factory=lambda: PALETTE)

    @property
    def line(self) -> int:
        return int(self.base.metrics("linespace"))

    @classmethod
    def of(cls, widget: tk.Misc) -> Look:
        """The look of a window that brings none: the default font, and copies of it."""
        root = widget._root()
        look = getattr(root, "_chart_look", None)
        if look is None:
            base = tkfont.nametofont("TkDefaultFont", root=root)
            size = int(base.cget("size"))
            small, strong, figure = base.copy(), base.copy(), base.copy()
            small.configure(size=size - (1 if size > 0 else -1) if abs(size) > 8 else size)
            strong.configure(weight="bold")
            figure.configure(size=round(size * 1.6), weight="bold")
            look = cls(base, small, strong, figure, max(base.measure("0"), 6))
            root._chart_look = look  # type: ignore[attr-defined]
        return look


@dataclass(frozen=True)
class Readout:
    """Where one mark's read-out is found on the canvas, the row of the chart's table it reads,
    and the point it is centred on; ``line`` where a hairline marks that point."""

    x0: float
    y0: float
    x1: float
    y1: float
    row: int
    cx: float
    cy: float
    line: bool = False


@dataclass
class Chart:
    """What one chart drew: its table -- headings first -- the sentence it drew instead when it had
    nothing to draw, how many value axes it drew, and every bar with the place its zero sits."""

    id: str
    table: list[list[str]] = field(default_factory=list)
    empty: str = ""
    value_axes: int = 0
    bars: list[tuple[int, float, str]] = field(default_factory=list)  # (item, zero, 'x' or 'y')
    panels: list[tuple[float, float]] = field(default_factory=list)  # each value panel, top to foot
    height: int = 0
    readouts: list[Readout] = field(default_factory=list)  # each mark's read-out (FL-71)

    @property
    def question(self) -> str:
        return CATALOGUE[self.id][0]

    @property
    def scale(self) -> str:
        return CATALOGUE[self.id][1]


# --------------------------------------------------------------------------------- formatting
def _points(v: float) -> str:
    """An edge, a difference of two shares, in percentage points: signed, and nothing unsigned."""
    p = round(v * 100, 1)
    return ("0.0" if p == 0 else f"{p:+.1f}".replace("-", MINUS)) + " points"


def _count(v: Any) -> str:
    return f"{int(v):,}"


def _amount(v: Any) -> str:
    return f"{float(v):,.2f}"


def _value(v: Any) -> str:
    """A table's value as the reply holds it: a count whole, anything else to the cent."""
    return f"{v:,}" if isinstance(v, int) else f"{float(v):,.2f}"


def _tick(v: float) -> str:
    """A scale's mark in points: signed, and only as precise as the step it marks."""
    return f"{v:+g}".replace("-", MINUS) if v else "0"


def _name(key: str) -> str:
    return str(key).replace("_", " ")


def _number(v: Any) -> bool:
    return isinstance(v, int | float) and not isinstance(v, bool) and math.isfinite(v)


def _nice(top: float) -> float:
    """A round number at least ``top``: an axis that ends on a figure a reader can count to."""
    if top <= 0:
        return 1.0
    mag = 10 ** math.floor(math.log10(top))
    return next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= top)


def _status(word: Any, pal: dict[str, Any] = PALETTE) -> dict[str, str]:
    """A check's status on the palette's scale -- its colour, icon and word -- or, for a word the
    scale does not know, the word itself, never a colour alone."""
    key = pal["status_of"].get(str(word or "").lower())
    if key is None:
        return {"colour": pal["context"], "icon": "•", "word": str(word or "unknown").capitalize()}
    return pal["status"][key]


def _cut(text: str, font: Any, width: float) -> str:
    """Text cut at a whole word, with an ellipsis, to fit ``width``."""
    if font.measure(text) <= width:
        return text
    words = text.split()
    while words and font.measure(" ".join(words) + " ...") > width:
        words.pop()
    if words:
        return " ".join(words) + " ..."
    cut = text
    while cut and font.measure(cut + "...") > width:  # not one word fits: cut the first by letters
        cut = cut[:-1]
    return cut + "..."


# ----------------------------------------------------------------------------------- the pen
class _Pen:
    """Draws one chart's items, each tagged with the chart and its role, and runs its motion on the
    window's timer when it is given one -- else draws the last frame at once."""

    def __init__(
        self, canvas: tk.Canvas, cid: str, look: Look | None, motion: Motion | None, key: str
    ) -> None:
        self.c = canvas
        self.id = cid
        self.look = look or Look.of(canvas)
        self.motion = motion
        self.key = key
        self.ch = self.look.char
        self.lh = self.look.line
        self.w = max(int(float(canvas.cget("width"))), 24 * self.ch)
        # every colour this chart draws in: the palette its look carries (FL-66)
        self.pal = pal = self.look.palette
        self.BLUE, self.ORANGE = pal["series"]
        self.GREY, self.TRACK, self.GRID, self.BASE = (
            pal[k] for k in ("context", "track", "gridline", "baseline")
        )
        self.WHITE, self.INK, self.MUTED = (pal[k] for k in ("surface", "ink", "muted"))
        canvas.delete("all")
        canvas._readout_chart = None  # type: ignore[attr-defined]  # none while it is drawn

    def _tags(self, role: str, *more: str) -> tuple[str, ...]:
        return ("chart", f"chart.{self.id}", role, *more)

    def text(
        self,
        x: float,
        y: float,
        s: str,
        *,
        role: str = "label",
        font: Any = None,
        fill: str | None = None,
        anchor: str = "w",
        width: float | None = None,
        justify: str = "left",
    ) -> int:
        kw = {"width": max(int(width), 4 * self.ch)} if width else {}
        return self.c.create_text(
            x,
            y,
            text=s,
            font=font or self.look.small,
            fill=fill or self.INK,
            anchor=anchor,
            justify=justify,
            tags=self._tags(role),
            **kw,
        )

    def line(self, *xy: float, fill: str, width: float = 1, role: str = "mark", **kw: Any) -> int:
        return self.c.create_line(*xy, fill=fill, width=width, tags=self._tags(role), **kw)

    def rect(
        self,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        *,
        fill: str,
        outline: str = "",
        width: float = 1,
        role: str = "mark",
    ) -> int:
        return self.c.create_rectangle(
            x0, y0, x1, y1, fill=fill, outline=outline, width=width, tags=self._tags(role)
        )

    def dot(
        self, x: float, y: float, r: float, fill: str, *, ring: float = 2, role: str = "mark"
    ) -> int:
        return self.c.create_oval(
            x - r,
            y - r,
            x + r,
            y + r,
            fill=fill,
            outline=self.WHITE,
            width=ring,
            tags=self._tags(role),
        )

    def bar(
        self,
        chart: Chart,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        *,
        fill: str,
        axis: str = "x",
    ) -> int:
        """A bar from zero: x0 (across) or y1 (up) is where its value's zero sits."""
        item = self.c.create_rectangle(
            x0, y0, x1, y1, fill=fill, outline="", tags=self._tags("mark", "bar")
        )
        chart.bars.append((item, x0 if axis == "x" else y1, axis))
        return item

    def bottom(self, item: int) -> float:
        box = self.c.bbox(item)
        return float(box[3]) if box else 0.0

    def right(self, item: int) -> float:
        box = self.c.bbox(item)
        return float(box[2]) if box else 0.0

    def animate(
        self, name: str, duration: int, step: Callable[[float], None], delay: int = 0
    ) -> None:
        if self.motion is not None and self.key:
            self.motion.run(f"{self.key}.{name}", duration, step, delay_ms=delay)
        else:
            step(1.0)

    def readout(
        self,
        chart: Chart,
        row: int,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        *,
        at: tuple[float, float] | None = None,
        line: bool = False,
    ) -> None:
        """A mark's read-out, found anywhere in its box: the row ``row`` of the chart's table."""
        cx, cy = at if at is not None else ((x0 + x1) / 2, (y0 + y1) / 2)
        chart.readouts.append(
            Readout(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1), row, cx, cy, line)
        )

    def readout_dot(self, chart: Chart, row: int, x: float, y: float, reach: float = 24) -> None:
        """A dot's read-out, found within ``reach`` pixels of it; where dots crowd, the nearest's."""
        self.readout(chart, row, x - reach, y - reach, x + reach, y + reach, at=(x, y))

    def readout_columns(
        self, chart: Chart, points: list[tuple[float, int]], y0: float, y1: float
    ) -> None:
        """A chart read along its axis: each point owns the band halfway to its neighbours, from
        ``y0`` to ``y1``, and a hairline marks the one the pointer is nearest."""
        pts = sorted(points)
        for i, (x, row) in enumerate(pts):
            if len(pts) == 1:
                left = right = 3 * self.ch
            else:
                left = (x - pts[i - 1][0]) / 2 if i else (pts[1][0] - x) / 2
                right = (pts[i + 1][0] - x) / 2 if i < len(pts) - 1 else left
            self.readout(chart, row, x - left, y0, x + right, y1, at=(x, (y0 + y1) / 2), line=True)

    def finish(self, chart: Chart, height: float) -> Chart:
        h = int(math.ceil(height))
        self.c.configure(height=h)
        chart.height = h
        # the canvas reads out the chart drawn last on it: one binding, whatever is redrawn
        self.c._readout_chart = chart  # type: ignore[attr-defined]
        self.c._readout_look = self.look  # type: ignore[attr-defined]
        if not getattr(self.c, "_readout_bound", False):
            c = self.c
            c.bind("<Motion>", lambda e: readout_at(c, c.canvasx(e.x), c.canvasy(e.y)), add="+")
            c.bind("<Leave>", lambda _e: readout_clear(c), add="+")
            c._readout_bound = True  # type: ignore[attr-defined]
        return chart

    def empty(self, chart: Chart, sentence: str) -> Chart:
        """Nothing to draw: the sentence that says why, and no axis (FL-61)."""
        item = self.text(
            0,
            self.lh * 0.3,
            sentence,
            role="empty",
            font=self.look.base,
            fill=self.MUTED,
            anchor="nw",
            width=self.w - self.ch,
        )
        chart.empty = sentence
        return self.finish(chart, self.bottom(item) + self.lh * 0.5)

    def legend(self, entries: list[tuple[str, str]], y: float, *, right: bool = True) -> None:
        """Each series named beside its colour, so colour never carries identity alone."""
        x = self.w - self.ch * 0.5 if right else 0.0
        r = max(3, self.lh // 5)
        for colour, word in reversed(entries) if right else entries:
            tw = self.look.small.measure(word)
            if right:
                x -= tw
                self.text(x, y, word, role="legend", fill=self.MUTED)
                self.dot(x - r - self.ch * 0.4, y, r, colour, ring=0, role="legend")
                x -= 2 * r + self.ch * 2
            else:
                self.dot(x + r, y, r, colour, ring=0, role="legend")
                self.text(x + 2 * r + self.ch * 0.4, y, word, role="legend", fill=self.MUTED)
                x += 2 * r + self.ch * 2.4 + tw


def readout_text(chart: Chart, row: int) -> str:
    """A mark's read-out: its row of the chart's table, each value under its heading."""
    heads, values = chart.table[0], chart.table[1 + row]
    return "\n".join(f"{h}: {v}" for h, v in zip(heads, values, strict=False) if str(v).strip())


def readout_clear(canvas: tk.Canvas) -> None:
    """The read-out taken away: the pointer has left the chart."""
    canvas.delete("readout")


def readout_at(canvas: tk.Canvas, x: float, y: float) -> str | None:
    """Show the read-out at (x, y) of the chart drawn last on ``canvas``: the nearest mark whose
    read-out is found there -- a hairline on a chart read along its axis -- its row in a box beside
    the pointer, in the chart's own palette. Anywhere else, nothing: and None."""
    canvas.delete("readout")
    chart: Chart | None = getattr(canvas, "_readout_chart", None)
    look: Look | None = getattr(canvas, "_readout_look", None)
    if chart is None or look is None:
        return None
    hits = [r for r in chart.readouts if r.x0 <= x <= r.x1 and r.y0 <= y <= r.y1]
    if not hits:
        return None
    hit = min(hits, key=lambda r: (r.cx - x) ** 2 + (r.cy - y) ** 2)
    words = readout_text(chart, hit.row)
    pal, tags = look.palette, ("readout", f"readout.{chart.id}")
    if hit.line:
        canvas.create_line(
            hit.cx,
            hit.y0,
            hit.cx,
            hit.y1,
            fill=pal["muted"],
            dash=(2, 2),
            tags=(*tags, "readout.line"),
        )
    pad = look.char * 0.6
    text = canvas.create_text(
        0,
        0,
        text=words,
        anchor="nw",
        font=look.small,
        fill=pal["ink"],
        tags=(*tags, "readout.text"),
    )
    bx0, by0, bx1, by1 = canvas.bbox(text)
    w, h = bx1 - bx0 + 2 * pad, by1 - by0 + 2 * pad
    room_w = max(float(canvas.winfo_width()), float(canvas.cget("width")))
    room_h = max(float(canvas.winfo_height()), float(canvas.cget("height")))
    left = x + 2 * pad if x + 2 * pad + w <= room_w else max(0.0, x - 2 * pad - w)
    top = min(max(0.0, y + 2 * pad), max(0.0, room_h - h))
    canvas.coords(text, left + pad, top + pad)
    box = canvas.create_rectangle(
        left,
        top,
        left + w,
        top + h,
        fill=pal["surface"],
        outline=pal["baseline"],
        tags=(*tags, "readout.box"),
    )
    canvas.tag_raise(text, box)
    return words


# ======================================================================== the result of a cycle
def edge(
    canvas: tk.Canvas,
    report: dict[str, Any] | None,
    *,
    look: Look | None = None,
    motion: Motion | None = None,
    key: str = "",
) -> Chart:
    """V-1: the list and sorting by size, two dots on one 0-100 % scale, for the late invoices
    each finds and the late value each reaches -- the difference printed, signed, in points."""
    pen = _Pen(canvas, "V-1", look, motion, key)
    chart = Chart("V-1", [["measure", "sorting by size", "this list", "difference, points"]])
    e = (report or {}).get("edge_over_size") or {}
    if not e.get("measured"):
        return pen.empty(chart, "Not measured yet" + (f": {e['why']}" if e.get("why") else "."))
    rows = [
        (name, e[size], e[model], e.get(diff))
        for name, size, model, diff in (
            ("Late invoices found", "late_found_size", "late_found_model", "edge_late_found"),
            ("Late value reached", "late_value_size", "late_value_model", "edge_late_value"),
        )
        if _number(e.get(size)) and _number(e.get(model))
    ]
    if not rows:
        return pen.empty(chart, "Not measured yet.")
    lh, ch, look = pen.lh, pen.ch, pen.look
    x0 = max(look.base.measure(r[0]) for r in rows) + 2 * ch
    x1 = pen.w - 4 * ch
    at = lambda v: x0 + (x1 - x0) * max(0.0, min(float(v), 1.0))  # noqa: E731
    pen.legend([(pen.GREY, "sorting by size"), (pen.BLUE, "this list")], lh * 0.6)
    r = max(5, round(lh * 0.32))
    y = lh * 2.9
    for i, (name, size, model, diff) in enumerate(rows):
        chart.table.append(
            [name, pct(size, 1), pct(model, 1), _points(diff) if _number(diff) else "--"]
        )
        pen.readout(chart, i, 0, y - lh * 1.2, pen.w, y + lh * 1.2)
        pen.text(0, y, name, font=look.base)
        xs, xm = at(size), at(model)
        join = pen.line(xs, y, xs, y, fill=pen.GREY, width=2)
        pen.dot(xs, y, r, pen.GREY)
        pen.dot(xm, y, r, pen.BLUE)
        if _number(diff):
            pen.text(
                xm, y - r - lh * 0.15, _points(diff), role="figure", font=look.strong, anchor="s"
            )
        apart = (look.small.measure(pct(size, 1)) + look.small.measure(pct(model, 1))) / 2 + ch
        if abs(xm - xs) > apart:  # each dot labelled only where the two labels cannot touch
            for v, x in ((size, xs), (model, xm)):
                pen.text(x, y + r + lh * 0.15, pct(v, 1), role="figure", fill=pen.MUTED, anchor="n")
        pen.animate(
            f"join.{name}",
            FILL_MS,
            lambda t, j=join, a=xs, b=xm, yy=y: canvas.coords(j, a, yy, a + (b - a) * t, yy),
        )
        y += lh * 3.0
    ya = y - lh * 0.6
    pen.line(x0, ya, x1, ya, fill=pen.BASE, role="axis")
    for v in (0, 0.25, 0.5, 0.75, 1.0):
        x = at(v)
        pen.line(x, ya, x, ya + lh * 0.25, fill=pen.BASE, role="axis")
        pen.text(x, ya + lh * 0.3, pct(v), role="axis", fill=pen.MUTED, anchor="n")
    chart.value_axes = 1
    if e.get("n"):
        pen.text(
            0,
            ya + lh * 1.6,
            f"at a fifth of the list, on {_count(e['n'])} matured invoices",
            role="note",
            fill=pen.MUTED,
            anchor="nw",
        )
    return pen.finish(chart, ya + lh * (2.9 if e.get("n") else 1.5))


def health(
    canvas: tk.Canvas,
    checks: list[dict[str, Any]] | None,
    *,
    scored: Any = None,
    look: Look | None = None,
    motion: Motion | None = None,
    key: str = "",
) -> Chart:
    """V-2: a tile per health check -- its status as an icon and a word, its name, the report's own
    reading -- and a bullet bar: its value against its own threshold, the threshold a tick."""
    pen = _Pen(canvas, "V-2", look, motion, key)
    chart = Chart("V-2", [["check", "status", "reading", "threshold", "sampling error"]])
    checks = [c for c in checks or [] if isinstance(c, dict)]
    if not checks:
        return pen.empty(
            chart,
            "No health checks yet -- the first cycle has nothing matured to check against.",
        )
    lh, ch, look = pen.lh, pen.ch, pen.look
    y = 0.0
    if _number(scored):
        pen.text(
            0, lh * 0.5, f"{_count(scored)} matured invoices checked", role="note", fill=pen.MUTED
        )
        y = lh * 1.3
    words = [f"{s['icon']}  {s['word']}" for s in pen.pal["status"].values()]
    tx = 1.4 * ch + max(look.strong.measure(w) for w in words) + ch
    track = max(10 * ch, pen.w * 0.2)
    limit_said = False
    t1 = pen.w - ch * 0.5
    t0 = t1 - track
    bh = max(6, lh // 2)
    for i, c in enumerate(checks):
        st = _status(c.get("status"))
        name = str(c.get("name", ""))
        thr, val = c.get("threshold"), c.get("value")
        chart.table.append(
            [
                name,
                st["word"],
                str(c.get("reading", "")),
                str(thr) if thr is not None else "--",
                str(c.get("sampling_error")) if c.get("sampling_error") is not None else "--",
            ]
        )
        top = y
        pen.text(
            1.4 * ch,
            top + lh * 0.55,
            f"{st['icon']}  {st['word']}",
            role="status",
            font=look.strong,
        )
        pen.text(tx, top + lh * 0.55, _name(name), font=look.base)
        reading = pen.text(
            tx,
            top + lh * 1.1,
            str(c.get("reading", "")),
            role="figure",
            fill=pen.MUTED,
            anchor="nw",
            width=t0 - tx - 2 * ch,
        )
        bottom = max(pen.bottom(reading), top + lh * 1.9)
        pen.readout(chart, i, 0, top, pen.w, bottom)
        if _number(thr) and _number(val) and float(thr) > 0:
            span = 1.5 * float(thr)
            yb = top + lh * 0.35
            pen.rect(t0, yb, t1, yb + bh, fill=pen.TRACK, role="track")
            end = t0 + track * min(abs(float(val)) / span, 1.0)
            b = pen.bar(chart, t0, yb, end, yb + bh, fill=pen.BLUE)
            tick = t0 + track / 1.5
            pen.line(tick, yb - lh * 0.15, tick, yb + bh + lh * 0.15, fill=pen.INK, width=2)
            if not limit_said:
                pen.text(tick, yb + bh + lh * 0.2, "its limit", anchor="n", fill=pen.MUTED)
                limit_said = True
            pen.animate(
                f"bar.{i}",
                FILL_MS,
                lambda t, item=b, a=t0, z=end, yy=yb: canvas.coords(
                    item, a, yy, a + (z - a) * t, yy + bh
                ),
                delay=min(i, 8) * STAGGER_MS,
            )
        stripe = pen.rect(0, top, max(3, ch // 2), bottom, fill=st["colour"], role="status-mark")
        canvas.tag_lower(stripe)
        y = bottom + lh * 0.8
    return pen.finish(chart, y)


def largest(
    canvas: tk.Canvas,
    rows: list[dict[str, Any]] | None,
    *,
    look: Look | None = None,
    motion: Motion | None = None,
    key: str = "",
) -> Chart:
    """V-3: the eight largest invoices the report lists, by amount, in aligned rows -- a bar for
    the amount and a meter for the chance of being late, two columns each on its own scale."""
    pen = _Pen(canvas, "V-3", look, motion, key)
    chart = Chart("V-3", [["rank", "invoice", "payer", "amount", "chance of being late"]])
    rows = [r for r in rows or [] if isinstance(r, dict) and _number(r.get("amount"))]
    for r in rows:
        chart.table.append(
            [
                _count(r["rank"]) if _number(r.get("rank")) else "",
                str(r.get("invoice_id", "")),
                str(r.get("customer_id", "")),
                _amount(r["amount"]),
                pct(r["p_late"]) if _number(r.get("p_late")) else "--",
            ]
        )
    if not rows:
        return pen.empty(chart, "No invoices listed.")
    lh, ch, look = pen.lh, pen.ch, pen.look
    shown = sorted(rows, key=lambda r: -float(r["amount"]))[:8]
    top = max(float(r["amount"]) for r in shown)
    room = look.small.measure(_amount(top)) + ch
    xr = look.small.measure("000,000") + ch
    m1 = pen.w - look.small.measure("100%") - ch
    m0 = m1 - max(6 * ch, pen.w * 0.14)
    a1 = m0 - 2 * ch - room
    # the names first -- an invoice with no name to it is no use -- and the bars what is left
    names = (xr + ch, xr + ch + max(18 * ch, (a1 - xr) * 0.45))
    a0 = min(names[1] + ch, a1 - 6 * ch)
    names = (names[0], a0 - ch)
    for text, x, anchor in (
        ("Rank", xr, "e"),
        ("Invoice  ·  payer", names[0], "w"),
        ("Amount", a0, "w"),
        ("Chance of being late", pen.w - ch * 0.5, "e"),
    ):
        pen.text(x, lh * 0.6, text, fill=pen.MUTED, anchor=anchor)
    bh = max(6, min(14, lh // 2))
    y = lh * 1.9
    row_of = {id(r): k for k, r in enumerate(rows)}  # the table holds every row, in its order
    for i, r in enumerate(shown):
        pen.readout(chart, row_of[id(r)], 0, y - lh * 0.7, pen.w, y + lh * 0.7)
        if _number(r.get("rank")):
            pen.text(xr, y, _count(r["rank"]), role="figure", anchor="e")
        who = f"{r.get('invoice_id', '')}  ·  {r.get('customer_id', '')}"
        pen.text(names[0], y, _cut(who, look.small, names[1] - names[0]))
        end = a0 + (a1 - a0) * float(r["amount"]) / top
        b = pen.bar(chart, a0, y - bh / 2, end, y + bh / 2, fill=pen.BLUE)
        pen.text(end + ch * 0.5, y, _amount(r["amount"]), role="figure")
        pen.animate(
            f"amount.{i}",
            FILL_MS,
            lambda t, item=b, z=end, yy=y: canvas.coords(
                item, a0, yy - bh / 2, a0 + (z - a0) * t, yy + bh / 2
            ),
            delay=min(i, 8) * STAGGER_MS,
        )
        if _number(r.get("p_late")):
            p = max(0.0, min(float(r["p_late"]), 1.0))
            pen.rect(m0, y - bh / 2, m1, y + bh / 2, fill=pen.TRACK, role="track")
            pen.bar(chart, m0, y - bh / 2, m0 + (m1 - m0) * p, y + bh / 2, fill=pen.BLUE)
            pen.text(m1 + ch * 0.5, y, pct(r["p_late"]), role="figure")
        y += lh * 1.45
    note = pen.text(
        0,
        y - lh * 0.3,
        "The eight largest by amount; every invoice the report lists is in the table.",
        role="note",
        fill=pen.MUTED,
        anchor="nw",
        width=pen.w - ch,
    )
    return pen.finish(chart, pen.bottom(note) + lh * 0.4)


def thin(rows: list[dict[str, Any]], *, top: int = TOP, cap: int = CAP) -> list[dict[str, Any]]:
    """At most ``cap`` of the list's rows, one mark each: every one of the first ``top`` by rank
    and an even spread of the rest -- chosen, never summed (FL-63)."""
    ordered = sorted(rows, key=lambda r: float(r.get("rank") or 0))
    if len(ordered) <= cap:
        return ordered
    head, rest = ordered[:top], ordered[top:]
    return head + rest[:: math.ceil(len(rest) / (cap - top))]


def risk_map(
    canvas: tk.Canvas,
    rows: list[dict[str, Any]] | None,
    on_list: Any,
    *,
    look: Look | None = None,
    motion: Motion | None = None,
    key: str = "",
) -> Chart:
    """V-4: where the work on the list lies -- one dot per invoice, its amount across on a log
    scale and its chance of being late up; the first fifth by rank in blue, the rest in grey."""
    pen = _Pen(canvas, "V-4", look, motion, key)
    chart = Chart("V-4", [["rank", "amount", "chance of being late", "late value expected"]])
    given = [r for r in rows or [] if isinstance(r, dict)]
    drawn = thin(given)
    pts = [
        r
        for r in drawn
        if _number(r.get("amount")) and float(r["amount"]) > 0 and _number(r.get("p_late"))
    ]
    for r in drawn:
        chart.table.append(
            [
                _count(r["rank"]) if _number(r.get("rank")) else "",
                _amount(r["amount"]) if _number(r.get("amount")) else "",
                pct(r["p_late"]) if _number(r.get("p_late")) else "",
                _amount(r["expected_late_value"]) if _number(r.get("expected_late_value")) else "",
            ]
        )
    if not pts:
        return pen.empty(chart, "Nothing is open on this list.")
    lh, ch, look = pen.lh, pen.ch, pen.look
    lo = 10 ** math.floor(math.log10(min(float(r["amount"]) for r in pts)))
    hi = 10 ** math.ceil(math.log10(max(float(r["amount"]) for r in pts)))
    hi = hi * 10 if hi <= lo else hi
    x0 = look.small.measure("100%") + 1.5 * ch
    x1 = pen.w - ch
    y0, y1 = lh * 2.4, lh * 2.4 + max(9 * lh, pen.w * 0.42)

    def ax(a: float) -> float:
        """An amount's place across: on a log scale, said on the axis."""
        return x0 + (x1 - x0) * (math.log10(a) - math.log10(lo)) / (math.log10(hi) - math.log10(lo))

    ay = lambda p: y1 - (y1 - y0) * max(0.0, min(float(p), 1.0))  # noqa: E731
    chart.panels.append((y0, y1))
    pen.text(0, lh * 0.6, "chance of being late, up", fill=pen.MUTED)
    pen.legend([(pen.BLUE, "the first fifth by rank"), (pen.GREY, "the rest")], lh * 0.6)
    for p in (0, 0.25, 0.5, 0.75, 1.0):
        pen.line(x0, ay(p), x1, ay(p), fill=pen.GRID, role="grid")
        pen.text(x0 - ch * 0.5, ay(p), pct(p), role="axis", fill=pen.MUTED, anchor="e")
    chart.value_axes = 1
    k = 0
    while lo * 10**k <= hi:
        v = lo * 10**k
        x = ax(v)
        pen.line(x, y1, x, y1 + lh * 0.25, fill=pen.BASE, role="axis")
        label = f"{v:,.0f}" if v < 1e3 else (f"{v / 1e3:,.0f}K" if v < 1e6 else f"{v / 1e6:,.0f}M")
        pen.text(
            x, y1 + lh * 0.3, label if v >= 1 else f"{v:g}", role="axis", fill=pen.MUTED, anchor="n"
        )
        k += 1
    pen.line(x0, y1, x1, y1, fill=pen.BASE, role="axis")
    pen.text(
        (x0 + x1) / 2,
        y1 + lh * 1.4,
        "amount, on a log scale",
        role="axis",
        fill=pen.MUTED,
        anchor="n",
    )
    fifth = float(on_list) / 5 if _number(on_list) and float(on_list) > 0 else float(len(given)) / 5
    r = max(3, lh // 5)
    rank = lambda row: float(row.get("rank") or 0)  # noqa: E731
    order = (
        [row for row in pts if rank(row) > fifth]
        + [row for row in pts if TOP < rank(row) <= fifth]
        + [row for row in pts if rank(row) <= min(TOP, fifth)]
    )
    row_of = {id(r): k for k, r in enumerate(drawn)}  # the table holds every row drawn
    for row in order:
        pen.readout_dot(chart, row_of[id(row)], ax(float(row["amount"])), ay(row["p_late"]))
        colour = pen.BLUE if rank(row) <= fifth else pen.GREY
        pen.c.create_oval(
            ax(float(row["amount"])) - r,
            ay(row["p_late"]) - r,
            ax(float(row["amount"])) + r,
            ay(row["p_late"]) + r,
            fill=colour,
            outline=pen.WHITE,
            width=1,
            tags=pen._tags("mark", "dot", "dot.first" if colour == pen.BLUE else "dot.rest"),
        )
    for name, colour, delay in (("rest", pen.GREY, 0), ("first", pen.BLUE, BASE_MS)):
        pen.animate(
            f"dots.{name}",
            BASE_MS,
            lambda t, n=name, cl=colour: canvas.itemconfigure(
                f"dot.{n}", fill=blend(pen.WHITE, cl, t)
            ),
            delay=delay,
        )
    words = (
        "Each dot is one invoice on the list: every one of the first fifty by rank, then an even spread of the rest, at most two thousand."
        if len(given) > CAP
        else "Each dot is one invoice on the list."
    )
    if _number(on_list):
        words += f" The list holds {_count(on_list)}."
    if len(pts) < len(drawn):
        words += (
            " An invoice with no amount above zero has no place on a log scale and is not drawn."
        )
    note = pen.text(
        0, y1 + lh * 2.6, words, role="note", fill=pen.MUTED, anchor="nw", width=pen.w - ch
    )
    return pen.finish(chart, pen.bottom(note) + lh * 0.4)


ACTIONS = {
    "train": "●",
    "retrain": "⟳",
    "recalibrate": "↻",
    "score": "✓",
    "keep": "✓",
}


def decision(
    canvas: tk.Canvas,
    report: dict[str, Any] | None,
    *,
    look: Look | None = None,
    motion: Motion | None = None,
    key: str = "",
) -> Chart:
    """V-5: what the cycle decided -- an icon and a word for the action, its reasons beneath -- and
    the thresholds in force, each a chip with its value; their sources are in the table."""
    pen = _Pen(canvas, "V-5", look, motion, key)
    chart = Chart("V-5", [["threshold", "value", "source"]])
    report = report or {}
    refused = report.get("refused")
    if str(report.get("status", "")) == "refused" or refused:
        why = "; ".join(refused) if isinstance(refused, list) else str(refused or "")
        return pen.empty(chart, f"Refused: {why}" if why else "This cycle was refused.")
    d = report.get("decision") or {}
    thresholds = report.get("thresholds") or {}
    for name, t in thresholds.items():
        t = t if isinstance(t, dict) else {"value": t}
        chart.table.append([_name(name), str(t.get("value", "")), str(t.get("source", ""))])
    if not d.get("action"):
        return pen.empty(chart, "No decision is recorded for this cycle.")
    lh, ch, look = pen.lh, pen.ch, pen.look
    action = str(d["action"])
    pen.text(
        0,
        lh * 0.7,
        f"{ACTIONS.get(action, '•')}  {DID.get(action, action).capitalize()}",
        role="status",
        font=look.figure,
    )
    y = lh * 1.7
    for reason in d.get("reasons") or []:
        item = pen.text(ch, y, f"•  {reason}", role="note", anchor="nw", width=pen.w - 2 * ch)
        y = pen.bottom(item) + lh * 0.3
    if thresholds:
        y += lh * 0.4
        pen.text(0, y, "The thresholds in force", fill=pen.MUTED, anchor="nw")
        y += lh * 1.2
        x = 0.0
        for k, (name, t) in enumerate(thresholds.items()):
            t = t if isinstance(t, dict) else {"value": t}
            words = f"{_name(name)}  {t.get('value', '')}"
            w = look.small.measure(words) + 2 * ch
            if x and x + w > pen.w:
                x, y = 0.0, y + lh * 1.5
            pen.readout(chart, k, x, y, x + w, y + lh * 1.2)
            pen.c.create_rectangle(
                x, y, x + w, y + lh * 1.2, fill=pen.WHITE, outline=pen.GRID, tags=pen._tags("chip")
            )
            pen.text(x + ch, y + lh * 0.6, words, role="figure")
            x += w + ch
        y += lh * 1.2
    return pen.finish(chart, y + lh * 0.5)


def trial(
    canvas: tk.Canvas,
    report: dict[str, Any] | None,
    *,
    look: Look | None = None,
    motion: Motion | None = None,
    key: str = "",
) -> Chart | None:
    """V-6: the trial, one whole bar -- the invoices held and the invoices to contact, each a
    segment with its count. No trial, no chart: None."""
    t = (report or {}).get("trial")
    if not isinstance(t, dict) or not (_number(t.get("hold")) and _number(t.get("contact"))):
        return None
    pen = _Pen(canvas, "V-6", look, motion, key)
    hold, contact = int(t["hold"]), int(t["contact"])
    chart = Chart(
        "V-6",
        [
            ["arm", "invoices"],
            ["held: do not contact", _count(hold)],
            ["to contact", _count(contact)],
        ],
    )
    lh = pen.lh
    pen.legend(
        [(pen.ORANGE, "held: do not contact"), (pen.BLUE, "to contact")], lh * 0.6, right=False
    )
    y0, y1 = lh * 1.6, lh * 1.6 + max(16, lh)
    total = max(hold + contact, 1)
    split = pen.w * hold / total
    parts = [
        (0.0, max(split - 1, 0.0), pen.ORANGE, hold),
        (min(split + 1, pen.w), pen.w, pen.BLUE, contact),
    ]
    below = y1 + lh * 0.3
    for i, (a, b, colour, n) in enumerate(parts):
        if b <= a:
            continue
        pen.readout(chart, i, a, y0, b, below + lh)
        item = (
            pen.bar(chart, a, y0, b, y1, fill=colour)
            if i == 0
            else pen.rect(a, y0, b, y1, fill=colour)
        )
        # beneath its segment, in ink on white: white on the blue is 4.42:1, under FL-33's 4.5
        pen.text(a, below, _count(n), role="figure", anchor="nw")
        if i == 0:
            pen.animate(
                "held", FILL_MS, lambda t, it=item, z=b: canvas.coords(it, 0, y0, z * t, y1)
            )
    return pen.finish(chart, below + lh * 1.2)


def outcomes(
    canvas: tk.Canvas,
    report: dict[str, Any] | None,
    *,
    look: Look | None = None,
    motion: Motion | None = None,
    key: str = "",
) -> Chart:
    """V-7: what became of earlier lists -- one bar, the rows on them, the part with an outcome
    yet in blue; how many of those were late, said beside it. Every count is the report's."""
    pen = _Pen(canvas, "V-7", look, motion, key)
    chart = Chart("V-7", [["earlier lists' rows", "with an outcome", "late among them"]])
    o = (report or {}).get("outcomes") or {}
    rows, done, late = (
        o.get(k) for k in ("rows_on_earlier_lists", "with_an_outcome", "late_among_them")
    )
    if not (_number(rows) and rows > 0 and _number(done)):
        return pen.empty(chart, "No earlier lists yet.")
    chart.table.append([_count(rows), _count(done), _count(late) if _number(late) else "--"])
    lh = pen.lh
    pen.text(0, lh * 0.6, f"of {_count(rows)} rows on earlier lists", role="figure", fill=pen.MUTED)
    y0, y1 = lh * 1.4, lh * 1.4 + max(16, lh)
    pen.rect(0, y0, pen.w, y1, fill=pen.TRACK, role="track")
    end = pen.w * min(float(done) / float(rows), 1.0)
    b = pen.bar(chart, 0, y0, max(end - 1, 0), y1, fill=pen.BLUE)
    pen.readout(chart, 0, 0, y0, pen.w, y1)
    pen.animate("outcome", FILL_MS, lambda t: canvas.coords(b, 0, y0, max(end - 1, 0) * t, y1))
    y = y1 + lh * 0.8
    pen.text(0, y, f"with an outcome: {_count(done)}", role="figure")
    if _number(late):
        pen.text(pen.w * 0.5, y, f"late among them: {_count(late)}", role="figure")
    pen.text(
        0,
        y + lh * 1.1,
        "An outcome is a payment, or a write-off; the rest have neither yet.",
        role="note",
        fill=pen.MUTED,
    )
    return pen.finish(chart, y + lh * 1.8)


# ======================================================================== over time
def _measured(r: dict[str, Any]) -> bool:
    return bool((r.get("edge_over_size") or {}).get("measured"))


def _history_table(reports: list[dict[str, Any]]) -> list[list[str]]:
    rows = [
        [
            "cycle",
            "scored as of",
            "invoices on the list",
            "edge in invoices found",
            "edge in late value",
            "health",
            "what the cycle did",
        ]
    ]
    for r in reports:
        e = r.get("edge_over_size") or {}
        mon = r.get("monitor") or {}
        action = (r.get("decision") or {}).get("action", "")
        rows.append(
            [
                str(r.get("cycle_id", "")),
                str(r.get("as_of", "")),
                _count(r["rows"]) if _number(r.get("rows")) else "",
                _points(e["edge_late_found"])
                if _measured(r) and _number(e.get("edge_late_found"))
                else "not measured",
                _points(e["edge_late_value"])
                if _measured(r) and _number(e.get("edge_late_value"))
                else "not measured",
                _status(mon["status"])["word"] if mon.get("status") else "no checks yet",
                DID.get(action, action),
            ]
        )
    return rows


def _ordered(reports: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    return sorted(
        (r for r in reports or [] if isinstance(r, dict)), key=lambda r: str(r.get("as_of") or "")
    )


def cycles(
    canvas: tk.Canvas,
    reports: list[dict[str, Any]] | None,
    *,
    look: Look | None = None,
    motion: Motion | None = None,
    key: str = "",
) -> Chart:
    """V-8: small multiples on one time axis -- the invoices on each list, the list's edge over
    sorting by size in points with zero in view, and each cycle's health -- every point that
    cycle's own report, and every cycle named by what it did (FL-62)."""
    pen = _Pen(canvas, "V-8", look, motion, key)
    reports = _ordered(reports)
    chart = Chart("V-8", _history_table(reports))
    if not reports:
        return pen.empty(chart, "No sealed cycles yet.")
    if len(reports) == 1:
        return pen.empty(chart, "One cycle so far: the trend starts with the second.")
    lh, ch, look = pen.lh, pen.ch, pen.look
    # every check any cycle ran, in the order they were first reported: the health grid's rows
    names: list[str] = []
    for r in reports:
        for c in (r.get("monitor") or {}).get("checks") or []:
            if isinstance(c, dict) and str(c.get("name")) not in names:
                names.append(str(c.get("name")))
    labels = {n: SHORT.get(n, _name(n)) for n in names}
    x0 = max([6 * ch, *(look.small.measure(v) + 2 * ch for v in labels.values())])
    x1 = pen.w - 12 * ch
    slot = (x1 - x0) / len(reports)
    xs = [x0 + slot * (i + 0.5) for i in range(len(reports))]
    # the invoices on each list: columns from zero
    pen.text(0, lh * 0.6, "Invoices on the list", font=look.strong)
    c0, c1 = lh * 1.8, lh * 1.8 + 5 * lh
    most = max((float(r["rows"]) for r in reports if _number(r.get("rows"))), default=0.0)
    cw = min(24.0, slot * 0.5)
    pen.line(x0 - ch, c1, x1 + ch, c1, fill=pen.BASE, role="axis")
    for i, (r, x) in enumerate(zip(reports, xs, strict=True)):
        if not _number(r.get("rows")) or most <= 0:
            continue
        top = c1 - (c1 - c0) * float(r["rows"]) / most
        b = pen.bar(chart, x - cw / 2, top, x + cw / 2, c1, fill=pen.BLUE, axis="y")
        pen.text(x, top - lh * 0.15, _count(r["rows"]), role="figure", anchor="s")
        pen.animate(
            f"rows.{i}",
            FILL_MS,
            lambda t, item=b, xx=x, z=top: canvas.coords(
                item, xx - cw / 2, c1 - (c1 - z) * t, xx + cw / 2, c1
            ),
            delay=min(i, 8) * STAGGER_MS,
        )
    # the edge, two lines, zero in view
    e0 = c1 + lh * 1.6
    pen.text(0, e0, "Edge over sorting by size, points", font=look.strong)
    pen.legend(
        [(pen.BLUE, "late invoices found"), (pen.ORANGE, "late value reached")],
        e0 + lh * 1.1,
        right=False,
    )
    p0, p1 = e0 + lh * 2.4, e0 + lh * 2.4 + 7 * lh
    measured = [(x, r["edge_over_size"]) for r, x in zip(reports, xs, strict=True) if _measured(r)]
    series = [
        (
            pen.BLUE,
            [
                (x, e["edge_late_found"] * 100)
                for x, e in measured
                if _number(e.get("edge_late_found"))
            ],
        ),
        (
            pen.ORANGE,
            [
                (x, e["edge_late_value"] * 100)
                for x, e in measured
                if _number(e.get("edge_late_value"))
            ],
        ),
    ]
    values = [v for _, pts in series for _, v in pts]
    lo, hi = min([0.0, *values]), max([0.0, *values])
    span = _nice(max(hi - lo, 1.0) / 4)
    lo, hi = math.floor(lo / span) * span, math.ceil(hi / span) * span
    hi = hi if hi > lo else lo + span
    py = lambda v: p1 - (p1 - p0) * (v - lo) / (hi - lo)  # noqa: E731
    chart.panels.append((p0, p1))
    v = lo
    while v <= hi + 1e-9:
        pen.line(
            x0,
            py(v),
            x1,
            py(v),
            fill=pen.BASE if abs(v) < 1e-9 else pen.GRID,
            role="axis" if abs(v) < 1e-9 else "grid",
        )
        pen.text(x0 - ch * 0.5, py(v), _tick(v), role="axis", fill=pen.MUTED, anchor="e")
        v += span
    chart.value_axes = 1
    for colour, pts in series:
        coords = [c for x, val in pts for c in (x, py(val))]
        if len(pts) >= 2:
            ln = pen.line(*coords, fill=colour, width=2)
            pen.animate(
                f"line.{colour}",
                FILL_MS,
                lambda t, item=ln, cs=coords: canvas.coords(item, *_reveal(cs, t)),
            )
        for x, val in pts:
            pen.dot(x, py(val), max(4, lh // 4), colour)
        if pts:
            x, val = pts[-1]
            pen.text(x + ch, py(val), _points(val / 100), role="figure", anchor="w")
    for r, x in zip(reports, xs, strict=True):
        if not _measured(r):
            pen.text(
                x,
                p1 - lh * 0.2,
                "not measured: a first cycle trains",
                fill=pen.MUTED,
                anchor="s",
                justify="center",
                width=slot - ch,
            )
    # each cycle's health: a grid, each check a row named once, each cycle's status in its column
    h0 = p1 + lh * 1.6
    pen.text(0, h0, "Health checks", font=look.strong)
    bottom = h0 + lh
    top = h0 + lh * 1.1
    for k, n in enumerate(names):
        pen.text(0, top + lh * 1.4 * k + lh * 0.58, labels[n])
    for r, x in zip(reports, xs, strict=True):
        checks = {
            str(c.get("name")): c
            for c in (r.get("monitor") or {}).get("checks") or []
            if isinstance(c, dict)
        }
        if not checks:
            said = pen.text(
                x,
                top,
                "no checks yet",
                fill=pen.MUTED,
                anchor="n",
                justify="center",
                width=slot - ch,
            )
            bottom = max(bottom, pen.bottom(said))
            continue
        for k, n in enumerate(names):
            if n not in checks:
                continue
            st = _status(checks[n].get("status"))
            words = f"{st['icon']}  {st['word']}"
            w = min(look.small.measure(words) + ch * 1.4, slot - ch)
            y = top + lh * 1.4 * k
            pen.rect(
                x - w / 2,
                y,
                x + w / 2,
                y + lh * 1.15,
                fill=pen.WHITE,
                outline=st["colour"],
                width=2,
                role="status-mark",
            )
            pen.text(x, y + lh * 0.58, words, role="status", anchor="center")
            bottom = max(bottom, y + lh * 1.4)
    # one time axis under all three: each cycle's date, and what it did
    ya = bottom + lh * 0.5
    for r, x in zip(reports, xs, strict=True):
        pen.text(x, ya, str(r.get("as_of", "")), role="figure", anchor="n")
        action = (r.get("decision") or {}).get("action", "")
        pen.text(
            x, ya + lh * 1.05, DID.get(action, action), role="label", fill=pen.MUTED, anchor="n"
        )
    pen.readout_columns(chart, [(x, i) for i, x in enumerate(xs)], c0 - lh * 0.5, ya + lh * 2.0)
    return pen.finish(chart, ya + lh * 2.3)


def _reveal(coords: list[float], t: float) -> list[float]:
    """A line's points drawn as far as ``t`` of the way along: drawn left to right."""
    pts = list(zip(coords[0::2], coords[1::2], strict=True))
    pos = t * (len(pts) - 1)
    k = min(int(pos), len(pts) - 2)
    frac = pos - k
    (xa, ya), (xb, yb) = pts[k], pts[k + 1]
    shown = [*pts[: k + 1], (xa + (xb - xa) * frac, ya + (yb - ya) * frac)]
    return [c for p in shown for c in p]


def headline(
    canvas: tk.Canvas,
    report: dict[str, Any] | None,
    reports: list[dict[str, Any]] | None = None,
    *,
    look: Look | None = None,
    motion: Motion | None = None,
    key: str = "",
) -> Chart:
    """V-9: how the last cycle went -- the share of late invoices the list finds, and as plainly the
    late value it reaches, each beside sorting by size's (FL-64); its health; and a sparkline of
    the edge across the cycles held, zero in view (FL-59)."""
    pen = _Pen(canvas, "V-9", look, motion, key)
    history = _ordered(reports) or ([report] if report else [])
    chart = Chart("V-9", [["measure", "value"]])
    if not report:
        return pen.empty(
            chart,
            "No cycle yet: run your first one -- it takes four steps, and the first trains a model.",
        )
    e = report.get("edge_over_size") or {}
    if not _measured(report) or not _number(e.get("late_found_model")):
        return pen.empty(chart, "Not measured yet" + (f": {e['why']}" if e.get("why") else "."))
    lh, ch, look = pen.lh, pen.ch, pen.look
    for name, k in (
        ("late invoices found, this list", "late_found_model"),
        ("late invoices found, sorting by size", "late_found_size"),
        ("late value reached, this list", "late_value_model"),
        ("late value reached, sorting by size", "late_value_size"),
    ):
        if _number(e.get(k)):
            chart.table.append([name, pct(e[k], 1)])
    wide = pen.w >= 70 * ch
    left = pen.w * (0.58 if wide else 1.0)
    hero = pen.text(
        0, 0, pct(e["late_found_model"], 1), role="figure", font=look.figure, anchor="nw"
    )
    y = pen.bottom(hero) + lh * 0.2
    first = pen.text(
        0,
        y,
        "of late invoices found in the list's top fifth",
        font=look.base,
        anchor="nw",
        width=left - ch,
    )
    y = pen.bottom(first) + lh * 0.15
    if _number(e.get("late_found_size")):
        size = pen.text(
            0,
            y,
            f"sorting by size finds {pct(e['late_found_size'], 1)}",
            role="figure",
            fill=pen.MUTED,
            anchor="nw",
        )
        y = pen.bottom(size) + lh * 0.5
    if _number(e.get("late_value_model")) and _number(e.get("late_value_size")):
        value = pen.text(
            0,
            y,
            f"and {pct(e['late_value_model'], 1)} of the late value, where sorting by size reaches {pct(e['late_value_size'], 1)}",
            role="figure",
            font=look.base,
            anchor="nw",
            width=left - ch,
        )
        y = pen.bottom(value) + lh * 0.5
    mon = report.get("monitor") or {}
    st = _status(mon["status"], pen.pal) if mon.get("status") else None
    chart.table.append(["health", st["word"] if st else "no checks yet"])
    pen.text(0, y, "Health:", fill=pen.MUTED, anchor="nw")
    pen.text(
        look.small.measure("Health:") + ch,
        y,
        f"{st['icon']}  {st['word']}" if st else "no checks yet",
        role="status" if st else "label",
        font=look.strong,
        anchor="nw",
    )
    y += lh * 1.4
    # the sparkline: every measured cycle's edge in late invoices found, zero in view
    trend = [
        r for r in history if _measured(r) and _number(r["edge_over_size"].get("edge_late_found"))
    ]
    pts = [r["edge_over_size"]["edge_late_found"] * 100 for r in trend]
    trend_row0 = len(chart.table) - 1  # the trend's rows follow the figures and the health
    for r in trend:
        chart.table.append(
            [
                f"edge in late invoices found, {r.get('as_of', '')}",
                _points(r["edge_over_size"]["edge_late_found"]),
            ]
        )
    if pts:
        sx0, sy0 = (left + 2 * ch, lh * 1.6) if wide else (0.0, y + lh * 1.6)
        sx1, sy1 = pen.w - 2 * ch, sy0 + 4 * lh
        pen.text(
            sx0,
            sy0 - lh * 1.1,
            "edge in late invoices found, cycle by cycle, from zero",
            fill=pen.MUTED,
            anchor="w",
        )
        lo, hi = min(0.0, *pts) - 2, max(0.0, *pts) + 2
        sy = lambda v: sy1 - (sy1 - sy0) * (v - lo) / (hi - lo)  # noqa: E731
        chart.panels.append((sy0, sy1))
        pen.line(sx0, sy(0), sx1, sy(0), fill=pen.GRID, role="grid")
        xs = [sx0 + (sx1 - sx0) * (i / max(len(pts) - 1, 1)) for i in range(len(pts))]
        pen.readout_columns(
            chart, [(x, trend_row0 + j) for j, x in enumerate(xs)], sy0 - lh * 0.5, sy1 + lh * 0.5
        )
        if len(pts) >= 2:
            coords = [c for x, v in zip(xs, pts, strict=True) for c in (x, sy(v))]
            ln = pen.line(*coords, fill=pen.GREY, width=2)
            pen.animate("spark", FILL_MS, lambda t: canvas.coords(ln, *_reveal(coords, t)))
        pen.dot(xs[-1], sy(pts[-1]), max(4, lh // 4), pen.BLUE)
        pen.text(sx0, sy1 + lh * 0.6, f"{_points(pts[-1] / 100)} now", role="figure", anchor="w")
        y = max(y, sy1 + lh * 1.4)
    return pen.finish(chart, y)


# ======================================================================== the chat
def answer_bars(
    canvas: tk.Canvas,
    table: list[list[Any]] | None,
    *,
    look: Look | None = None,
    motion: Motion | None = None,
    key: str = "",
) -> Chart | None:
    """V-10: a computed answer that is a table of labels and values, two to fifteen rows, as bars
    from zero, longest first, every value printed. Any other answer is no chart: None."""
    rows = [list(r) for r in table or [] if isinstance(r, list | tuple)]
    if not (2 <= len(rows) <= 15) or any(
        len(r) != 2 or not _number(r[1]) or r[1] < 0 for r in rows
    ):
        return None
    pen = _Pen(canvas, "V-10", look, motion, key)
    rows.sort(key=lambda r: -float(r[1]))
    chart = Chart("V-10", [["label", "value"], *([str(a), _value(b)] for a, b in rows)])
    lh, ch, look = pen.lh, pen.ch, pen.look
    top = max(float(r[1]) for r in rows)
    x0 = min(max(look.small.measure(str(r[0])) for r in rows), pen.w * 0.35) + ch
    room = max(look.small.measure(_value(r[1])) for r in rows) + ch
    x1 = pen.w - room
    bh = max(6, min(14, lh // 2))
    y = lh * 0.7
    for i, (label, v) in enumerate(rows):
        pen.text(x0 - ch * 0.5, y, _cut(str(label), look.small, x0 - ch), anchor="e")
        end = max(x0 + (x1 - x0) * (float(v) / top if top > 0 else 0.0), x0 + 1)
        b = pen.bar(chart, x0, y - bh / 2, end, y + bh / 2, fill=pen.BLUE)
        pen.text(end + ch * 0.5, y, _value(v), role="figure")
        pen.animate(
            f"bar.{i}",
            FILL_MS,
            lambda t, item=b, z=end, yy=y: canvas.coords(
                item, x0, yy - bh / 2, x0 + (z - x0) * t, yy + bh / 2
            ),
            delay=min(i, 8) * STAGGER_MS,
        )
        y += lh * 1.3
    return pen.finish(chart, y)


# ======================================================================== the project
ICONS = {"closed": "✓", "done": "✓", "open": "◐", "not started": "○"}


def lifecycle(
    canvas: tk.Canvas,
    status: dict[str, Any] | None,
    *,
    look: Look | None = None,
    motion: Motion | None = None,
    key: str = "",
) -> Chart:
    """V-11: the lifecycle as a ribbon of its stages, in order, each with its status as an icon and
    a word; and a meter of the steps done, the retired ones marked apart."""
    pen = _Pen(canvas, "V-11", look, motion, key)
    status = status or {}
    stages = [s for s in status.get("stages") or [] if isinstance(s, dict)]
    chart = Chart(
        "V-11",
        [
            ["stage", "status"],
            *([str(s.get("stage", "")), str(s.get("status", ""))] for s in stages),
        ],
    )
    steps, done, retired = (status.get(k) for k in ("steps", "steps_done", "steps_retired"))
    if not stages and not _number(steps):
        return pen.empty(chart, "The project could not be measured.")
    lh, ch, look = pen.lh, pen.ch, pen.look
    y = 0.0
    if stages and pen.w / len(stages) < 13 * ch:  # too narrow to name a stage under it: a list
        for i, s in enumerate(stages):
            pen.readout(chart, i, 0, y, pen.w, y + lh * 1.4)
            word = str(s.get("status", ""))
            filled = word in ("closed", "done") or word.startswith("retired")
            colour = pen.GREY if word.startswith("retired") else pen.BLUE
            box = lh * 0.9
            pen.rect(
                0,
                y + lh * 0.15,
                box,
                y + lh * 0.15 + box,
                fill=colour if filled else pen.WHITE,
                outline=colour,
                width=2,
                role="mark",
            )
            icon = "⊘" if word.startswith("retired") else ICONS.get(word.split(":")[0], "•")
            pen.text(
                box / 2,
                y + lh * 0.15 + box / 2,
                icon,
                role="status",
                anchor="center",
                fill=pen.WHITE if filled else colour,
            )
            pen.text(box + ch, y + lh * 0.6, str(s.get("stage", "")), font=look.base)
            pen.text(
                pen.w - ch * 0.5, y + lh * 0.6, word, role="status-word", fill=pen.MUTED, anchor="e"
            )
            y += lh * 1.4
        y += lh * 0.4
        stages_drawn = True
    else:
        stages_drawn = False
    if stages and not stages_drawn:
        n = len(stages)
        tip = max(ch, lh * 0.6)
        w = pen.w / n
        h = max(28.0, lh * 1.8)
        bottom = h
        for i, s in enumerate(stages):
            word = str(s.get("status", ""))
            x = i * w
            done_or_closed = word in ("closed", "done")
            retired_stage = word.startswith("retired")
            fill = pen.BLUE if done_or_closed else (pen.GREY if retired_stage else pen.WHITE)
            outline = (
                ""
                if (done_or_closed or retired_stage)
                else (pen.BLUE if word.startswith("open") else pen.GREY)
            )
            notch = tip if i else 0.0
            shape = [
                x,
                0,
                x + w - tip - 2,
                0,
                x + w - 2,
                h / 2,
                x + w - tip - 2,
                h,
                x,
                h,
                x + notch,
                h / 2,
            ]
            pen.c.create_polygon(
                *shape, fill=fill, outline=outline, width=2, tags=pen._tags("mark", "stage")
            )
            icon = "⊘" if retired_stage else ICONS.get(word.split(":")[0], "•")
            pen.text(
                x + notch + (w - notch - tip) / 2,
                h / 2,
                icon,
                role="status",
                font=look.strong,
                anchor="center",
                fill=pen.WHITE if fill != pen.WHITE else outline or pen.INK,
            )
            name = pen.text(
                x + notch / 2 + (w - tip) / 2,
                h + lh * 0.3,
                str(s.get("stage", "")),
                anchor="n",
                width=w - ch,
                justify="center",
            )
            said = pen.text(
                x + notch / 2 + (w - tip) / 2,
                pen.bottom(name) + lh * 0.05,
                word,
                role="status-word",
                fill=pen.MUTED,
                anchor="n",
                width=w - ch,
                justify="center",
            )
            bottom = max(bottom, pen.bottom(said))
            pen.readout(chart, i, x, 0, x + w, pen.bottom(said))
        y = bottom + lh * 0.9
    if _number(steps) and steps > 0 and _number(done):
        meter = y
        pen.rect(0, y, pen.w, y + max(10, lh // 2), fill=pen.TRACK, role="track")
        end = pen.w * min(float(done) / float(steps), 1.0)
        b = pen.bar(chart, 0, y, end, y + max(10, lh // 2), fill=pen.BLUE)
        # the bar's place bound now: y moves on below, and the motion runs after
        pen.animate(
            "steps",
            FILL_MS,
            lambda t, yy=y: canvas.coords(b, 0, yy, end * t, yy + max(10, lh // 2)),
        )
        if _number(retired) and retired > 0:
            r_end = min(end + pen.w * float(retired) / float(steps), pen.w)
            pen.rect(end + 1, y, r_end, y + max(10, lh // 2), fill=pen.GREY, role="mark")
        words = f"{_count(done)} of {_count(steps)} steps done" + (
            f"; {_count(retired)} retired by the owner" if _number(retired) and retired > 0 else ""
        )
        pen.text(0, y + max(10, lh // 2) + lh * 0.7, words, role="figure")
        y += max(10, lh // 2) + lh * 1.4
        chart.table.append(["steps", words])
        pen.readout(
            chart, len(chart.table) - 2, 0, meter, pen.w, meter + max(10, lh // 2) + lh * 1.2
        )
    return pen.finish(chart, y)


def _ledger_name(v: dict[str, Any]) -> str:
    name = str(v.get("ledger", "")).split(",")[0]
    return f"{name} (its own due dates)" if v.get("same_ledger_as") else name


def public_edge(
    canvas: tk.Canvas,
    register: dict[str, Any] | None,
    *,
    look: Look | None = None,
    motion: Motion | None = None,
    key: str = "",
) -> Chart:
    """V-12: the ranking on every public ledger held -- each evaluation's lead over sorting by size,
    in points, with its 95 % interval, zero drawn; a panel for invoices found, one for value."""
    pen = _Pen(canvas, "V-12", look, motion, key)
    chart = Chart(
        "V-12",
        [
            [
                "evaluation",
                "lead in invoices found",
                "interval, invoices found",
                "lead in late value",
                "interval, late value",
            ]
        ],
    )
    ledgers = [
        (k, v) for k, v in ((register or {}).get("ledgers") or {}).items() if isinstance(v, dict)
    ]
    if not ledgers:
        return pen.empty(chart, "The public ledgers' study is not here.")
    parts = ("late_invoices_found", "late_value_reached")

    def iv(x: dict[str, Any]) -> str:
        lo, hi = x["interval_95"]
        return f"{_points(lo)} to {_points(hi)}"

    for _k, v in ledgers:
        lead = v.get("lead_over_size") or {}
        if v.get("evaluated") and all(isinstance(lead.get(p), dict) for p in parts):
            chart.table.append(
                [
                    _ledger_name(v),
                    _points(lead[parts[0]]["lead"]),
                    iv(lead[parts[0]]),
                    _points(lead[parts[1]]["lead"]),
                    iv(lead[parts[1]]),
                ]
            )
        else:
            chart.table.append(
                [_ledger_name(v), "not evaluated", str(v.get("refused", "")), "", ""]
            )
    lh, ch, look = pen.lh, pen.ch, pen.look
    x_names = min(max(look.small.measure(_ledger_name(v)) for _, v in ledgers) + ch, pen.w * 0.32)
    gap = 5 * ch
    end = pen.w - 3 * ch
    width = (end - x_names - ch - gap) / 2
    panels = [(x_names + ch, x_names + ch + width), (x_names + ch + width + gap, end)]
    y0 = lh * 2.2
    row = lh * 1.5
    y1 = y0 + row * len(ledgers)
    for (a, b), part, title in zip(
        panels, parts, ("late invoices found", "late value reached"), strict=True
    ):
        vals = [
            x
            for _, v in ledgers
            if v.get("evaluated")
            for x in [(v.get("lead_over_size") or {}).get(part)]
            if isinstance(x, dict)
        ]
        lo = min([0.0, *(x["interval_95"][0] * 100 for x in vals)])
        hi = max([0.0, *(x["interval_95"][1] * 100 for x in vals)])
        step = _nice(max(hi - lo, 1.0) / 3)
        lo, hi = math.floor(lo / step) * step, math.ceil(hi / step) * step
        hi = hi if hi > lo else lo + step
        px = lambda v, a=a, b=b, lo=lo, hi=hi: a + (b - a) * (v - lo) / (hi - lo)  # noqa: E731
        pen.text((a + b) / 2, lh * 0.6, title, fill=pen.MUTED, anchor="center")
        pen.line(px(0), y0 - lh * 0.4, px(0), y1, fill=pen.BASE, role="axis")
        t = lo
        while t <= hi + 1e-9:
            pen.text(px(t), y1 + lh * 0.3, _tick(t), role="axis", fill=pen.MUTED, anchor="n")
            t += step
        for i, (_k, v) in enumerate(ledgers):
            x = (v.get("lead_over_size") or {}).get(part)
            y = y0 + row * (i + 0.5)
            if not (v.get("evaluated") and isinstance(x, dict)):
                continue
            colour = pen.BLUE if x.get("excludes_zero") else pen.GREY
            lo_i, hi_i = x["interval_95"]
            pen.line(px(lo_i * 100), y, px(hi_i * 100), y, fill=colour, width=2, capstyle="round")
            pen.dot(px(x["lead"] * 100), y, max(4, lh // 4), colour)
            words = f"{x['lead'] * 100:+.1f}".replace("-", MINUS)
            if px(hi_i * 100) + ch * 0.5 + look.small.measure(words) <= b + 2 * ch:
                pen.text(px(hi_i * 100) + ch * 0.5, y, words, role="figure")
            else:  # no room right of its interval: left of it
                pen.text(px(lo_i * 100) - ch * 0.5, y, words, role="figure", anchor="e")
    chart.value_axes = 1
    for i, (_k, v) in enumerate(ledgers):
        y = y0 + row * (i + 0.5)
        pen.readout(chart, i, 0, y - row / 2, pen.w, y + row / 2)
        pen.text(x_names, y, _cut(_ledger_name(v), look.small, x_names - ch), anchor="e")
        if not v.get("evaluated"):
            pen.text(
                panels[0][0],
                y,
                _cut(
                    f"not evaluated: {v.get('refused', '')}",
                    look.small,
                    panels[1][0] - panels[0][0] - ch,
                ),
                fill=pen.MUTED,
            )
    pen.legend([(pen.BLUE, "clear of zero"), (pen.GREY, "not clear")], y1 + lh * 1.9, right=False)
    return pen.finish(chart, y1 + lh * 2.6)


def ageing(
    canvas: tk.Canvas,
    long_series: dict[str, Any] | None,
    five_years: dict[str, Any] | None,
    *,
    look: Look | None = None,
    motion: Motion | None = None,
    key: str = "",
) -> Chart:
    """V-13: a model's mean AUC by its age in years -- the long series and the five-year series --
    from 0.5, a random list's, so a fall looks as large as it is."""
    pen = _Pen(canvas, "V-13", look, motion, key)

    def auc(reg: dict[str, Any] | None) -> list[tuple[int, float]]:
        a = ((reg or {}).get("decay_by_model_age_years") or {}).get("auc") or {}
        return sorted(
            (int(k), float(v["mean_auc"]))
            for k, v in a.items()
            if isinstance(v, dict) and _number(v.get("mean_auc"))
        )

    long_, five = auc(long_series), auc(five_years)
    ages = sorted({a for a, _ in long_ + five})
    chart = Chart(
        "V-13",
        [["model age, years", "long series", "five-year series"]]
        + [
            [
                str(a),
                next((f"{v:.3f}" for x, v in long_ if x == a), ""),
                next((f"{v:.3f}" for x, v in five if x == a), ""),
            ]
            for a in ages
        ],
    )
    if not ages:
        return pen.empty(chart, "The ageing studies are not here.")
    lh, ch, look = pen.lh, pen.ch, pen.look
    top = math.ceil((max(v for _, v in long_ + five) + 0.02) * 20) / 20
    x0, x1 = look.small.measure("0.00") + 1.5 * ch, pen.w - 6 * ch
    y0, y1 = lh * 2.2, lh * 2.2 + max(8 * lh, pen.w * 0.4)
    px = lambda a: x0 + (x1 - x0) * (a - ages[0]) / max(ages[-1] - ages[0], 1)  # noqa: E731
    py = lambda v: y1 - (y1 - y0) * (v - 0.5) / (top - 0.5)  # noqa: E731
    chart.panels.append((y0, y1))
    pen.legend([(pen.BLUE, "long series, eight years"), (pen.ORANGE, "five-year series")], lh * 0.6)
    v = 0.5
    while v <= top + 1e-9:
        pen.line(
            x0,
            py(v),
            x1,
            py(v),
            fill=pen.BASE if v == 0.5 else pen.GRID,
            role="axis" if v == 0.5 else "grid",
        )
        pen.text(x0 - ch * 0.5, py(v), f"{v:.2f}", role="axis", fill=pen.MUTED, anchor="e")
        v = round(v + 0.05, 2)
    chart.value_axes = 1
    pen.text(x1, py(0.5) - lh * 0.2, "a random list", role="label", fill=pen.MUTED, anchor="se")
    for a in ages:
        pen.text(px(a), y1 + lh * 0.3, str(a), role="axis", fill=pen.MUTED, anchor="n")
    pen.text(
        (x0 + x1) / 2,
        y1 + lh * 1.4,
        "a model's age, in years",
        role="axis",
        fill=pen.MUTED,
        anchor="n",
    )
    for colour, pts in ((pen.ORANGE, five), (pen.BLUE, long_)):
        coords = [c for a, val in pts for c in (px(a), py(val))]
        if len(pts) >= 2:
            ln = pen.line(*coords, fill=colour, width=2)
            pen.animate(
                f"line.{colour}",
                FILL_MS,
                lambda t, item=ln, cs=coords: canvas.coords(item, *_reveal(cs, t)),
            )
        for a, val in pts:
            pen.dot(px(a), py(val), max(4, lh // 4), colour)
    if long_:
        for a, val in (long_[0], long_[-1]):
            pen.text(px(a) + ch * 0.6, py(val) - lh * 0.5, f"{val:.3f}", role="figure", anchor="w")
    pen.readout_columns(chart, [(px(a), k) for k, a in enumerate(ages)], y0, y1)
    return pen.finish(chart, y1 + lh * 2.4)


# ======================================================================== the edge at every depth
def depth_curve(
    canvas: tk.Canvas,
    report: dict[str, Any] | None,
    *,
    look: Look | None = None,
    motion: Motion | None = None,
    key: str = "",
) -> Chart:
    """V-14 (phase D6): the list's edge over sorting by size at every depth the cycle measured it,
    in late invoices found and in late value -- two lines on one scale in points, zero drawn, and
    the fifth the list is worked to marked. What the curve was measured on is said under its title
    (FL-68); a report from before the curve says it was measured at a fifth only (FL-69)."""
    pen = _Pen(canvas, "V-14", look, motion, key)
    chart = Chart(
        "V-14",
        [
            [
                "share of the list worked",
                "late invoices found by this list",
                "late invoices found by sorting by size",
                "edge in late invoices found",
                "late value reached by this list",
                "late value reached by sorting by size",
                "edge in late value",
            ]
        ],
    )
    e = (report or {}).get("edge_over_size") or {}
    if not e.get("measured"):
        return pen.empty(chart, "Not measured yet" + (f": {e['why']}" if e.get("why") else "."))
    fields = (
        "late_found_model",
        "late_found_size",
        "edge_late_found",
        "late_value_model",
        "late_value_size",
        "edge_late_value",
    )
    depths = sorted(
        (
            d
            for d in e.get("by_depth") or []
            if isinstance(d, dict) and all(_number(d.get(k)) for k in ("depth", *fields))
        ),
        key=lambda d: d["depth"],
    )
    if not depths:
        return pen.empty(
            chart,
            "Measured at a fifth only: this cycle ran before the edge was measured at every depth.",
        )
    for d in depths:
        chart.table.append(
            [
                pct(d["depth"]),
                pct(d["late_found_model"], 1),
                pct(d["late_found_size"], 1),
                _points(d["edge_late_found"]),
                pct(d["late_value_model"], 1),
                pct(d["late_value_size"], 1),
                _points(d["edge_late_value"]),
            ]
        )
    lh, ch, look = pen.lh, pen.ch, pen.look
    said = "Measured on " + (
        f"{_count(e['n'])} matured invoices" if _number(e.get("n")) else "the matured invoices"
    )
    if e.get("basis"):
        said += f" -- {e['basis']}"
    note = pen.text(
        0, lh * 0.2, said + ".", role="note", fill=pen.MUTED, anchor="nw", width=pen.w - ch
    )
    top_y = pen.bottom(note) + lh * 0.4
    pen.legend(
        [(pen.BLUE, "late invoices found"), (pen.ORANGE, "late value reached")],
        top_y + lh * 0.4,
        right=False,
    )
    edges = [100 * d[k] for d in depths for k in ("edge_late_found", "edge_late_value")]
    lo, hi = min(0.0, *edges), max(0.0, *edges)
    step = _nice(max(hi - lo, 1.0) / 4)
    lo, hi = math.floor(lo / step) * step, math.ceil(hi / step) * step
    if hi <= lo:
        hi = lo + step
    x0 = max(look.small.measure(_tick(v)) for v in (lo, hi)) + 1.5 * ch
    x1 = pen.w - 9 * ch
    y0 = top_y + lh * 1.6
    y1 = y0 + max(7 * lh, pen.w * 0.32)
    px = lambda depth: x0 + (x1 - x0) * float(depth)  # noqa: E731
    py = lambda points: y1 - (y1 - y0) * (points - lo) / (hi - lo)  # noqa: E731
    chart.panels.append((y0, y1))
    chart.value_axes = 1
    v = lo
    while v <= hi + 1e-9:
        pen.line(
            x0,
            py(v),
            x1,
            py(v),
            fill=pen.BASE if v == 0 else pen.GRID,
            role="axis" if v == 0 else "grid",
        )
        pen.text(x0 - ch * 0.5, py(v), _tick(v), role="axis", fill=pen.MUTED, anchor="e")
        v = round(v + step, 6)
    for share in (0.2, 0.4, 0.6, 0.8, 1.0):
        pen.text(px(share), y1 + lh * 0.3, pct(share), role="axis", fill=pen.MUTED, anchor="n")
    pen.text(
        (x0 + x1) / 2,
        y1 + lh * 1.4,
        "share of the list worked, from its top",
        role="axis",
        fill=pen.MUTED,
        anchor="n",
    )
    fifth = float(e["depth"]) if _number(e.get("depth")) else 0.2
    pen.line(px(fifth), y0, px(fifth), y1, fill=pen.MUTED, role="marker", dash=(3, 3))
    pen.text(
        px(fifth) + ch * 0.4,
        y0,
        f"{pct(fifth)}: the depth the list is worked to",
        role="label",
        fill=pen.MUTED,
        anchor="nw",
    )
    r = max(3, lh // 5)
    at_fifth = next((d for d in depths if abs(d["depth"] - fifth) < 1e-9), None)
    after = next((d for d in depths if d["depth"] > fifth + 1e-9), None)
    keys = ((pen.BLUE, "edge_late_found"), (pen.ORANGE, "edge_late_value"))
    for i, (colour, k) in enumerate(keys):
        coords = [c for d in depths for c in (px(d["depth"]), py(100 * d[k]))]
        if len(depths) >= 2:
            ln = pen.line(*coords, fill=colour, width=2)
            pen.animate(
                f"line.{k}",
                FILL_MS,
                lambda t, item=ln, cs=coords: canvas.coords(item, *_reveal(cs, t)),
                delay=i * STAGGER_MS,
            )
        for d in depths:
            pen.dot(px(d["depth"]), py(100 * d[k]), r, colour, ring=1)
        if at_fifth is not None:
            # beside the marker, on the side of its point the line does not go on to: below a line
            # that rises after the fifth, above one that falls -- never written over the line
            rises = after is not None and after[k] >= at_fifth[k]
            y = py(100 * at_fifth[k]) + (lh * 0.8 if rises else -lh * 0.8)
            pen.text(
                px(fifth) + ch * 0.6,
                min(max(y, y0 + lh * 1.2), y1 - lh * 0.3),
                _points(at_fifth[k]),
                role="figure",
                anchor="w",
            )
    # all of the list: both orderings find every late invoice, so the two edges end together --
    # at zero -- and are said once where they meet
    last = depths[-1]
    ends = [(_points(last[k]), py(100 * last[k])) for _colour, k in keys]
    for j, (words, y) in enumerate(ends if ends[0][0] != ends[1][0] else ends[:1]):
        pen.text(
            px(last["depth"]) + ch * 0.8,
            y + (j * lh * 0.9 if j else 0),
            words,
            role="figure",
            anchor="w",
        )
    pen.readout_columns(chart, [(px(d["depth"]), k) for k, d in enumerate(depths)], y0, y1)
    return pen.finish(chart, y1 + lh * 2.4)


__all__ = [
    "CAP",
    "CATALOGUE",
    "DID",
    "PALETTE",
    "PALETTES",
    "PALETTE_DARK",
    "TOP",
    "Chart",
    "Look",
    "Readout",
    "ageing",
    "answer_bars",
    "cycles",
    "decision",
    "depth_curve",
    "edge",
    "headline",
    "health",
    "largest",
    "lifecycle",
    "outcomes",
    "palette_digest",
    "public_edge",
    "readout_at",
    "readout_clear",
    "readout_text",
    "risk_map",
    "thin",
    "trial",
]
