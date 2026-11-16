# ruff: noqa: E501
"""The window (component C-11): a sidebar of five places over shironeko.gui.model, and nothing else.

    Home          what to do next, and how the last cycle went -- its headline and its trend
    Run a cycle   four guided steps the first time -- your invoices, the columns, the store, run --
                  then the result: a status, the run report as cards, its charts at a glance, and
                  the list
    Chat          questions in plain words, each answered by the part that can answer it; a
                  computed answer's table drawn as bars
    Past cycles   the trend across every sealed cycle; select one to see its cards and charts
    Project       the lifecycle as a ribbon, the steps still open, every document, and what the
                  project found on public ledgers

Charts (phase E9, C-19): every chart is drawn by shironeko.gui.charts from figures the model gave,
on a card with the question it answers and its table a click away (Enter, or 'Its table'). A chart
cut short by leaving its place is redrawn still; a chart whose room changes is redrawn to fit.

Motion (R-45): a place slides in from the side its sidebar entry is on, the sidebar's marker
slides to it, cards rise in turn and their rings fill, a running cycle shimmers, the chat shows it
is thinking, and finished work is said in a short message that slides in and away -- on the
window's own timer, through shironeko.gui.motion. No figure moves: every number is the model's from
its first frame. No animation holds a click. With the system's reduced-motion setting, or the
window's Motion switch, every animation is drawn at its end at once.

Themes (phase E10, R-51): Light, Dark or System, chosen in the sidebar beside Motion and kept.
Every colour is a role of shironeko.gui.theme, applied before a widget is made; in dark the
system's own look, which ignores colours, gives way to Tk's clam, coloured from the dark roles. A
switch makes the chrome and the places again from what the window holds -- the store, the place
shown, each place's own work -- and is not offered while work runs (D-31, FL-67).

Slow work runs on a worker thread and comes back through a queue the window reads ten times a
second, because Tk may only be touched from the thread that made it. Every size comes from the
font and the screen, never a count of pixels. Every button has an underlined key (Alt and the
letter), every table opens its selection on Enter, and Ctrl+1 to Ctrl+5 go to the five places.

    python -m shironeko.gui        (the launcher, shironeko.gui.launch, opens it)
"""

from __future__ import annotations

import contextlib
import math
import queue
import re
import sys
import threading
import tkinter as tk
from collections.abc import Callable
from datetime import date, datetime
from functools import partial
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont
from tkinter.scrolledtext import ScrolledText
from typing import Any

from shironeko.docstyle import when
from shironeko.gui import charts, model
from shironeko.gui import theme as themes
from shironeko.gui.motion import BASE_MS, FAST_MS, FILL_MS, SLOW_MS, STAGGER_MS, Motion, blend

TITLE = "Shironeko"
PAD = 8
LOCAL = "Nothing leaves this machine unless you ask Claude."
# The design's tokens, by role (gui/theme.py; design/viz.json window_themes): the theme in force,
# set by apply() below. Every widget reads them when it is made, so nothing holds a colour fixed
# when this module is imported (FL-66).
PRIMARY = ATTENTION = ACCENT = INK = MUTED = SURFACE = PANEL = LINE = SELECTED = ""
SIDEBAR = ON_SIDEBAR = SIDEBAR_HOVER = FILL = ATTENTION_FILL = ON_FILL = ""
THEME = ""
# Every pair of text colour and background the window writes in: each passes 4.5 to 1 (FL-33).
TEXT_PAIRS: tuple[tuple[str, str], ...] = ()
PLACES = (
    ("home", "Home", "⌂", "Ctrl+1"),
    ("run", "Run a cycle", "▶", "Ctrl+2"),
    ("chat", "Chat", "✉", "Ctrl+3"),
    ("past", "Past cycles", "◷", "Ctrl+4"),
    ("project", "Project", "▤", "Ctrl+5"),
)
ORDER = [p[0] for p in PLACES]
# Each status with its word and its symbol: colour never carries a meaning alone (FL-33).
STATUS: dict[str, tuple[str, str, str]] = {}


def apply(name: str) -> None:
    """Make ``name`` the theme in force: every role's colour, the pairs of text and background the
    window writes in, and the statuses' colours. A widget made after this is made in its colours."""
    global THEME, TEXT_PAIRS, STATUS
    tokens = themes.THEMES[name]
    globals().update(tokens)
    THEME = name
    TEXT_PAIRS = tuple((tokens[a], tokens[b]) for a, b in themes.TEXT_PAIRS)
    STATUS = {
        "list written": ("✓", "List written", tokens["PRIMARY"]),
        "already run": ("↺", "Already run", tokens["PRIMARY"]),
        "refused": ("✕", "Refused", tokens["ATTENTION"]),
        "cannot train yet": ("⏸", "Cannot train yet", tokens["ATTENTION"]),
    }


apply("light")
# The stages a cycle reports, ticked together when it returns: it reports once, at its end.
CYCLE_STAGES = ("read", "guard", "decide", "score", "write", "seal")
# What the window says when something cannot be done: what happened, and what to do next (R-37).
MESSAGES = {
    "no_data": (
        "There are no invoices to run on yet.",
        "Choose a file or a folder, or paste rows, on step 1.",
    ),
    "unmatched": (
        "Some required columns are not matched yet: {missing}.",
        "Match each one on step 2, then confirm it.",
    ),
    "unconfirmed": (
        "{n} columns still hold only a suggestion.",
        "Confirm each suggestion on step 2, or change it.",
    ),
    "no_store": (
        "There is no store folder.",
        "Choose one on step 3: the record of every cycle is kept there.",
    ),
    "busy": (
        "{holder} is using this store, since {since}.",
        "Wait for it to finish, then run again.",
    ),
    "bad_date": (
        "Score as of must be a date written YYYY-MM-DD.",
        "Write it that way, or leave it blank for the latest date in the data.",
    ),
    "bad_number": (
        "{name} must be a whole number above nothing.",
        "Write a number, or leave it blank for the default.",
    ),
    "unreadable": (
        "These invoices could not be read: {why}",
        "Choose another file, or export the ledger as .csv or .xlsx.",
    ),
    "failed": (
        "The cycle did not run: {why}",
        "Check the invoices and the column match, then run again.",
    ),
    "no_list": ("There is no list to open.", "Run a cycle first: its list opens from here."),
    "no_folder": ("There is no folder there yet.", "Run a cycle: the first one makes it."),
    "pick_invoice": ("No invoice is selected.", "Select one on the list first."),
    "contact": (
        "That contact could not be logged: {why}",
        "Choose an invoice on this cycle's list, and one of the four contacts.",
    ),
    "chat_load": (
        "The invoices could not be loaded for the chat: {why}",
        "Match the columns on Run a cycle, then load them again.",
    ),
    "chat_failed": (
        "That could not be answered: {why}",
        "Ask it another way, or ask about the project instead.",
    ),
    "find_nothing": ("Nothing in the window fits that.", "Try one of these: {nearest}."),
    "store_unreadable": (
        "The store could not be read: {why}",
        "Check the folder, or choose another.",
    ),
    "unmeasured": (
        "The project could not be measured: {why}",
        "Measure it again from the Project place.",
    ),
    "nothing_pasted": (
        "Nothing is on the clipboard.",
        "Copy the rows in your spreadsheet, headings included, then press Paste rows again.",
    ),
    "no_mapping": (
        "That mapping file could not be used: {why}",
        "Choose a mapping the command wrote, or match the columns here.",
    ),
    "theme_busy": (
        "The theme cannot change while work is running.",
        "Wait for it to finish, then choose the theme again.",
    ),
}


def say(key: str, **values: Any) -> str:
    """A message from MESSAGES: what happened, a blank line, and what to do next."""
    what, then = MESSAGES[key]
    return f"{what.format(**values)}\n\n{then.format(**values)}"


FOLLOWUP_HINT = "Select a follow-up to read what it rests on."


# ---------------------------------------------------------------------- small parts
def _table(
    parent: tk.Misc,
    app: App,
    columns: list[tuple[str, str]],
    chars: dict[str, int],
    height: int = 10,
) -> tuple[ttk.Frame, ttk.Treeview]:
    """A table with scroll bars; each column ``chars`` characters of the window's font wide."""
    frame = ttk.Frame(parent)
    tree = ttk.Treeview(frame, columns=[c for c, _ in columns], show="headings", height=height)
    for c, heading in columns:
        tree.heading(c, text=heading, anchor="w")
        tree.column(
            c,
            width=chars.get(c, 12) * app.char,
            minwidth=4 * app.char,
            anchor="w",
            stretch=c == columns[-1][0],
        )
    down = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    across = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=down.set, xscrollcommand=across.set)
    tree.grid(row=0, column=0, sticky="nsew")
    down.grid(row=0, column=1, sticky="ns")
    across.grid(row=1, column=0, sticky="ew")
    frame.rowconfigure(0, weight=1)
    frame.columnconfigure(0, weight=1)
    return frame, tree


def _fill(
    tree: ttk.Treeview,
    rows: list[list[str]],
    tags: list[tuple[str, ...]] | None = None,
    *,
    char: int,
) -> None:
    """Replace a table's rows. Its last column, which takes the room left, is made at least as wide
    as its longest text, in whole characters, so the scroll bar beneath reaches what it would cut."""
    tree.delete(*tree.get_children())
    for i, r in enumerate(rows):
        tree.insert("", "end", values=r, tags=(tags[i] if tags else ()))
    if not tree["columns"]:
        return
    last = tree["columns"][-1]
    measure = tkfont.nametofont("TkDefaultFont").measure
    wide = max([measure(tree.heading(last, "text"))] + [measure(str(r[-1])) for r in rows if r])
    whole = math.ceil((wide + 3 * PAD) / char) * char
    tree.column(last, minwidth=whole, width=whole)


def _wrapping(label: Any) -> Any:
    label.bind("<Configure>", lambda e: label.configure(wraplength=max(e.width - 4, 100)))
    return label


def _cards_in(widget: tk.Misc) -> list[ChartCard]:
    """Every chart card a widget holds, however deep."""
    out: list[ChartCard] = []
    for child in widget.winfo_children():
        if isinstance(child, ChartCard):
            out.append(child)
        out.extend(_cards_in(child))
    return out


def _title_bar(window: tk.Misc) -> None:
    """On Windows a window's title bar is the system's to draw, so the system is asked to draw it in
    the theme in force (DWMWA_USE_IMMERSIVE_DARK_MODE): under a dark window a white bar is the one
    light surface left. Where it cannot be asked -- another system, an older Windows, a window
    already gone -- nothing changes."""
    if sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes

    try:
        hwnd = ctypes.windll.user32.GetAncestor(wintypes.HWND(window.winfo_id()), 2)  # its frame
        on = ctypes.c_int(1 if THEME == "dark" else 0)
        for attribute in (20, 19):  # Windows 10 20H1 and later; the builds just before them
            done = ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, attribute, ctypes.byref(on), ctypes.sizeof(on)
            )
            if done == 0:
                break
        # the frame drawn again, so a window already open takes the change
        ctypes.windll.user32.SetWindowPos(
            hwnd, 0, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020
        )
    except (AttributeError, OSError, tk.TclError):
        return


def _follow_theme(window: tk.Misc) -> None:
    """Ask for the window's title bar in the theme in force each time the window is shown: asked
    before it is first shown, Windows ignores the request (found on 7 November 2026)."""
    window.bind("<Map>", lambda e: _title_bar(window) if e.widget is window else None, add="+")


class Scrolled(ScrolledText):
    """A text area whose scroll bar is the window's own: Tk's is the system's on Windows, and keeps
    the system's colours whatever the theme (FL-65). Its text and surfaces are the theme's."""

    def __init__(self, master: tk.Misc, **kw: Any) -> None:
        kw.setdefault("bg", SURFACE)
        kw.setdefault("fg", INK)
        kw.setdefault("insertbackground", INK)
        kw.setdefault("selectbackground", SELECTED)
        kw.setdefault("selectforeground", INK)
        kw.setdefault("highlightthickness", 0)
        super().__init__(master, **kw)
        self.frame.configure(bg=SURFACE)
        self.vbar.destroy()
        self.vbar = ttk.Scrollbar(self.frame, orient="vertical", command=self.yview)  # type: ignore[assignment]
        # before the text itself: ScrolledText answers str() with its frame's name, not its own
        self.vbar.pack(side="right", fill="y", before=self._w)
        self.configure(yscrollcommand=self.vbar.set)


def _set_text(box: ScrolledText, text: str) -> None:
    box.configure(state="normal")
    box.delete("1.0", "end")
    box.insert("1.0", text)
    box.configure(state="disabled")


def _rounded(
    canvas: tk.Canvas, x0: float, y0: float, x1: float, y1: float, r: float, **kw: Any
) -> int:
    pts = [
        x0 + r,
        y0,
        x1 - r,
        y0,
        x1,
        y0,
        x1,
        y0 + r,
        x1,
        y1 - r,
        x1,
        y1,
        x1 - r,
        y1,
        x0 + r,
        y1,
        x0,
        y1,
        x0,
        y1 - r,
        x0,
        y0 + r,
        x0,
        y0,
    ]
    return canvas.create_polygon(pts, smooth=True, **kw)


def _bar(share: Any, cells: int = 5) -> str:
    """A likelihood as a short bar drawn beside its percentage: a shape, never a figure."""
    try:
        s = float(share)
    except (TypeError, ValueError):
        return ""
    if math.isnan(s):
        return ""
    n = max(0, min(cells, round(s * cells)))
    return "▮" * n + "▯" * (cells - n)


class Card(tk.Canvas):
    """A card: a label, a figure that stands still from its first frame, a note, and a ring when
    it shows a share. It is as tall as its text needs; it rises into place; a card that can be
    clicked eases toward its hover colour."""

    def __init__(
        self,
        master: tk.Misc,
        app: App,
        *,
        label: str,
        value: str,
        note: str = "",
        share: float | None = None,
        command: Callable[[], None] | None = None,
        glyph: str = "",
        width_chars: int = 24,
        figure: bool = True,
    ) -> None:
        self.app = app
        lh = app.base.metrics("linespace")
        self.w = w = width_chars * app.char
        super().__init__(
            master, width=w, height=lh, bg=SURFACE, highlightthickness=0, takefocus=bool(command)
        )
        self.share, self.command = share, command
        self.label, self.value, self.note = label, value, note
        self.offset = 0.0
        x = int(1.6 * app.char)
        if glyph:
            self.create_text(
                x, int(lh * 0.6), text=glyph, anchor="nw", font=app.heading, fill=PRIMARY
            )
        said = self.create_text(
            x + (3 * app.char if glyph else 0),
            int(lh * 0.6),
            text=label,
            anchor="nw",
            font=app.small,
            fill=MUTED,
            width=w - 2 * x,
        )
        ring = int(lh * 2.2) if share is not None else 0
        # beneath the label, however many lines it wraps to: a fixed place drew a two-line label's
        # second line under the figure (found on 7 November 2026, looking at the window)
        top = max(int(lh * 1.7), self.bbox(said)[3] + lh // 8)
        self.figure = self.create_text(
            x,
            top,
            text=value,
            anchor="nw",
            font=app.figure if figure else app.strong,
            fill=INK,
            width=w - 2 * x - ring,
        )
        bottom = self.bbox(self.figure)[3]
        if note:
            n = self.create_text(
                x,
                bottom + lh // 4,
                text=note,
                anchor="nw",
                font=app.small,
                fill=MUTED,
                width=w - 2 * x,
            )
            bottom = self.bbox(n)[3]
        self.ring = None
        if share is not None:
            rr = lh * 0.9
            cx, cy = w - int(1.6 * app.char) - rr, top + rr * 0.9
            self.create_oval(
                cx - rr, cy - rr, cx + rr, cy + rr, outline=LINE, width=max(2, lh // 6)
            )
            self.ring = self.create_arc(
                cx - rr,
                cy - rr,
                cx + rr,
                cy + rr,
                start=90,
                extent=0,
                style="arc",
                outline=ACCENT,
                width=max(2, lh // 6),
            )
            bottom = max(bottom, int(cy + rr))
        self.h = 0
        self.body = self.create_polygon(
            0, 0, 0, 0, smooth=True, fill=SURFACE, outline=LINE, width=1
        )
        self.fit(bottom + int(lh * 0.7))
        if command:
            for seq in ("<Button-1>", "<Return>", "<space>"):
                self.bind(seq, lambda _e: command())
            self.bind("<Enter>", lambda _e: self.hover(True))
            self.bind("<Leave>", lambda _e: self.hover(False))
            self.bind("<FocusIn>", lambda _e: self.hover(True))
            self.bind("<FocusOut>", lambda _e: self.hover(False))
            self.configure(cursor="hand2")

    def fit(self, h: int) -> None:
        """Make the card ``h`` tall, its outline drawn to fit."""
        self.h = h
        self.configure(height=h)
        r, w = self.app.char, self.w
        x0, y0, x1, y1 = 2, 2 + self.offset, w - 2, h - 2 + self.offset
        self.coords(
            self.body,
            *(x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1),
            *(x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0),
        )
        self.tag_lower(self.body)

    @staticmethod
    def even(cards: list[Card]) -> None:
        """Cards in one row, made as tall as the tallest of them."""
        tallest = max((c.h for c in cards), default=0)
        for c in cards:
            c.fit(tallest)

    def texts(self) -> list[str]:
        """Every text the card draws -- the tests read its figure here."""
        return [self.itemcget(i, "text") for i in self.find_all() if self.type(i) == "text"]

    def ring_extent(self) -> float:
        return float(self.itemcget(self.ring, "extent")) if self.ring is not None else 0.0

    def hover(self, on: bool) -> None:
        a, b = (SURFACE, SELECTED) if on else (SELECTED, SURFACE)
        self.app.motion.run(
            f"{self.app.current}.hover.{id(self)}",
            FAST_MS,
            lambda t: self.itemconfigure(self.body, fill=blend(a, b, t)),
        )

    def _settle(self, offset: float) -> None:
        self.move("all", 0, offset - self.offset)
        self.offset = offset

    def rise(self, key: str, delay_ms: int = 0) -> None:
        """Rise into place and fill the ring: shapes move, and the figure stands still (FL-35)."""
        lift = float(self.app.base.metrics("linespace"))
        self._settle(lift)
        if self.ring is not None:
            self.itemconfigure(self.ring, extent=0)

        def step(t: float) -> None:
            self._settle(lift * (1 - t))
            self.itemconfigure(self.body, outline=blend(SURFACE, LINE, t))

        def fill(t: float) -> None:
            if self.ring is not None and self.share is not None:
                self.itemconfigure(self.ring, extent=-359.9 * max(0.0, min(self.share, 1.0)) * t)

        self.app.motion.run(key, SLOW_MS, step, delay_ms=delay_ms)
        self.app.motion.run(key + ".ring", FILL_MS, fill, delay_ms=delay_ms)


class Chip(tk.Canvas):
    """A status in a word and a symbol, never a colour alone (FL-33)."""

    def __init__(self, master: tk.Misc, app: App, status: str) -> None:
        symbol, word, colour = STATUS.get(status, ("•", status.capitalize(), PRIMARY))
        text = f"{symbol}  {word}"
        w = app.strong.measure(text) + 3 * app.char
        h = app.base.metrics("linespace") + PAD
        super().__init__(master, width=w, height=h, bg=SURFACE, highlightthickness=0)
        _rounded(self, 1, 1, w - 1, h - 1, h // 2, fill=SURFACE, outline=colour, width=2)
        self.create_text(w // 2, h // 2, text=text, font=app.strong, fill=colour)
        self.word = word


class Shimmer(tk.Canvas):
    """A running cycle: a highlight runs along a track. Still: the track, and the word 'running'."""

    def __init__(self, master: tk.Misc, app: App) -> None:
        self.app = app
        self.h = max(6, app.base.metrics("linespace") // 3)
        super().__init__(master, height=self.h, bg=SURFACE, highlightthickness=0)
        self.track = self.create_rectangle(0, 0, 0, self.h, fill=PANEL, outline="")
        self.glow = self.create_rectangle(0, 0, 0, self.h, fill=ACCENT, outline="")

    def start(self, key: str) -> None:
        def step(t: float | None) -> None:
            w = max(self.winfo_width(), 10)
            self.coords(self.track, 0, 0, w, self.h)
            if t is None:
                self.coords(self.glow, 0, 0, w, self.h)
                self.itemconfigure(self.glow, fill=SELECTED)
                return
            self.itemconfigure(self.glow, fill=ACCENT)
            span = w * 0.25
            x = -span + (w + span) * t
            self.coords(self.glow, x, 0, x + span, self.h)

        self.app.motion.loop(key, 1400, step)


class Pulse(tk.Canvas):
    """A dot that pulses beside the running stages. Still: the dot."""

    def __init__(self, master: tk.Misc, app: App) -> None:
        self.app = app
        lh = app.base.metrics("linespace")
        super().__init__(master, width=lh, height=lh, bg=SURFACE, highlightthickness=0)
        self.c, self.r = lh / 2, lh / 4
        self.dot = self.create_oval(
            self.c - self.r,
            self.c - self.r,
            self.c + self.r,
            self.c + self.r,
            fill=ACCENT,
            outline="",
        )

    def start(self, key: str) -> None:
        def step(t: float | None) -> None:
            r = self.r if t is None else self.r * (0.7 + 0.5 * math.sin(math.pi * t))
            self.coords(self.dot, self.c - r, self.c - r, self.c + r, self.c + r)

        self.app.motion.loop(key, 1000, step)


class Dots(tk.Canvas):
    """The chat thinking: three dots rise and fall. Still: the word 'thinking'."""

    def __init__(self, master: tk.Misc, app: App) -> None:
        self.app = app
        self.lh = app.base.metrics("linespace")
        super().__init__(
            master, width=10 * app.char, height=self.lh + PAD, bg=SURFACE, highlightthickness=0
        )
        self.r = max(3, self.lh // 6)
        self.dots = [self.create_oval(0, 0, 0, 0, fill=MUTED, outline="") for _ in range(3)]
        self.word = self.create_text(
            0, (self.lh + PAD) // 2, text="", anchor="w", font=app.small, fill=MUTED
        )

    def start(self, key: str) -> None:
        def step(t: float | None) -> None:
            if t is None:
                for d in self.dots:
                    self.coords(d, 0, 0, 0, 0)
                self.itemconfigure(self.word, text="thinking")
                return
            self.itemconfigure(self.word, text="")
            for i, d in enumerate(self.dots):
                x = self.app.char * (1 + 2 * i)
                y = (self.lh + PAD) / 2 - self.r * 1.4 * max(
                    0.0, math.sin(2 * math.pi * (t - i * 0.15))
                )
                self.coords(d, x - self.r, y - self.r, x + self.r, y + self.r)

        self.app.motion.loop(key, 900, step)


class Splash(tk.Toplevel):
    """While the first screen is built: the name, and a bar that grows as each place is made.
    Still: the name and 'opening'."""

    def __init__(self, app: App) -> None:
        super().__init__(app)
        self.overrideredirect(True)
        self.configure(bg=SIDEBAR)
        self.app = app
        w, h = 40 * app.char, 9 * app.base.metrics("linespace")
        sw, sh = app.winfo_screenwidth(), app.winfo_screenheight()
        self.geometry(f"{w}x{h}+{(sw - w) // 2}+{(sh - h) // 3}")
        tk.Label(self, text="Shironeko", font=app.heading, bg=SIDEBAR, fg=ON_SIDEBAR).pack(
            pady=(3 * PAD, 0)
        )
        tk.Label(
            self, text="the collections work list", font=app.small, bg=SIDEBAR, fg=ON_SIDEBAR
        ).pack()
        tk.Label(self, text="opening", font=app.small, bg=SIDEBAR, fg=ON_SIDEBAR).pack(
            pady=(PAD, 0)
        )
        self.bar = tk.Canvas(
            self,
            width=w - 8 * PAD,
            height=max(4, app.base.metrics("linespace") // 4),
            bg=SIDEBAR_HOVER,
            highlightthickness=0,
        )
        self.bar.pack(pady=PAD)
        self.fill = self.bar.create_rectangle(
            0, 0, 0, int(self.bar["height"]), fill=ACCENT, outline=""
        )
        self.update()

    def advance(self, share: float) -> None:
        if not self.app.motion.reduced:
            self.bar.coords(
                self.fill, 0, 0, int(self.bar["width"]) * share, int(self.bar["height"])
            )
        self.update()


# ---------------------------------------------------------------------- the window
class Scroller(tk.Frame):
    """A part of a place that scrolls when what it holds is taller than its room: its ``inner``
    frame is as wide as the room, and the wheel scrolls it while the pointer is over it."""

    def __init__(self, master: tk.Misc, app: App) -> None:
        super().__init__(master, bg=SURFACE)
        self.canvas = tk.Canvas(self, bg=SURFACE, highlightthickness=0, height=1, width=1)
        down = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=down.set)
        down.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=SURFACE)
        self._window = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.inner.bind(
            "<Configure>",
            lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self.canvas.bind(
            "<Configure>", lambda e: self.canvas.itemconfigure(self._window, width=e.width)
        )


class ChartCard(tk.Frame):
    """One chart of Design 07 on a white card: the question it answers, the chart -- drawn by
    shironeko.gui.charts from figures the model gave -- and its table a click away (R-48). The
    chart's canvas takes the focus, and Enter opens the table too (FL-20)."""

    def __init__(
        self, master: tk.Misc, app: App, place: str, cid: str, *, title: str | None = None
    ) -> None:
        super().__init__(master, bg=SURFACE, highlightthickness=1, highlightbackground=LINE)
        self.app, self.place, self.cid = app, place, cid
        self.chart: charts.Chart | None = None
        self.width = 0
        self.table_window: tk.Toplevel | None = None
        self._draw: tuple[Callable[..., Any], tuple[Any, ...]] | None = None
        head = tk.Frame(self, bg=SURFACE)
        head.pack(fill="x", padx=PAD, pady=(PAD, 0))
        self.link = tk.Label(
            head, text="Its table ▸", font=app.small, bg=SURFACE, fg=PRIMARY, cursor="hand2"
        )
        self.link.pack(side="right", anchor="n")
        self.link.bind("<Button-1>", lambda _e: self.open_table())
        _wrapping(
            tk.Label(
                head,
                text=title or charts.CATALOGUE[cid][0],
                font=app.strong,
                bg=SURFACE,
                fg=INK,
                anchor="w",
                justify="left",
            )
        ).pack(side="left", fill="x", expand=True)
        self.canvas = tk.Canvas(
            self, bg=SURFACE, highlightthickness=0, height=1, width=1, takefocus=1
        )
        self.canvas.pack(anchor="w", padx=PAD, pady=PAD)
        for seq in ("<Return>", "<space>", "<Double-Button-1>"):
            self.canvas.bind(seq, lambda _e: self.open_table())

    @property
    def key(self) -> str:
        """Its motion's keys start with its place's, so leaving the place stops them (FL-54)."""
        return f"{self.place}.chart.{self.cid}"

    def draw(
        self, fn: Callable[..., Any], *args: Any, width: int, animate: bool = True
    ) -> charts.Chart | None:
        self._draw = (fn, args)
        self.width = width
        self.canvas.configure(width=width)
        self.app.motion.cancel_prefix(self.key + ".")
        self.chart = fn(
            self.canvas,
            *args,
            look=self.app.look,
            motion=self.app.motion if animate else None,
            key=self.key,
        )
        return self.chart

    def redraw(self, width: int | None = None) -> None:
        """Drawn again, still: at a new width, or at its last frame when its motion was cut."""
        if self._draw is not None:
            fn, args = self._draw
            self.draw(fn, *args, width=width or self.width, animate=False)

    def open_table(self) -> tk.Toplevel | None:
        """The chart's table -- every figure it draws -- in a window of its own."""
        if self.chart is None or not self.chart.table:
            return None
        heads = [str(h) for h in self.chart.table[0]]
        cols = [(f"c{i}", h) for i, h in enumerate(heads)]
        top = tk.Toplevel(self)
        top.title(charts.CATALOGUE[self.cid][0])
        top.configure(bg=SURFACE)
        _follow_theme(top)
        rows = [[str(v) for v in r] + [""] * (len(heads) - len(r)) for r in self.chart.table[1:]]
        frame, tree = _table(
            top,
            self.app,
            cols,
            {c: max(8, min(36, len(h) + 4)) for c, h in cols},
            height=min(20, max(3, len(rows))),
        )
        frame.pack(fill="both", expand=True, padx=PAD, pady=PAD)
        _fill(tree, rows, char=self.app.char)
        tree.bind("<Return>", lambda _e: top.destroy())
        tree.focus_set()
        self.table_window = top
        return top


class ChartGrid(tk.Frame):
    """Chart cards in columns -- two where there is room, one where there is not -- each redrawn,
    still, at its new width when the room changes."""

    def __init__(self, master: tk.Misc, app: App, place: str, *, cols: int = 2) -> None:
        super().__init__(master, bg=SURFACE)
        self.app, self.place, self.cols = app, place, cols
        self.cards: list[ChartCard] = []
        self._after: str | None = None
        self._last = 0
        self.bind("<Configure>", lambda _e: self._resized())

    def _room(self) -> int:
        w = self.winfo_width()
        if w <= 1:
            w = self.app.stage.winfo_width()
        return w if w > 1 else int(self.app.winfo_screenwidth() * 0.6)

    def _columns(self) -> int:
        return self.cols if self._room() >= 110 * self.app.char else 1

    def width(self) -> int:
        """The width each card's chart is drawn at: the room, shared by the columns."""
        cols = self._columns()
        return max(int(self._room() / cols) - 6 * PAD, 40 * self.app.char)

    def show(
        self,
        entries: list[tuple[str, Callable[..., Any], tuple[Any, ...]]],
        *,
        animate: bool = True,
    ) -> list[ChartCard]:
        """A card for each (chart, function, figures) with something to show; a chart that has
        nothing at all to show -- no trial, no table -- is no card."""
        for c in self.cards:
            c.destroy()
        self.cards = []
        w = self._last = self.width()
        for cid, fn, args in entries:
            card = ChartCard(self, self.app, self.place, cid)
            if card.draw(fn, *args, width=w, animate=animate) is None:
                card.destroy()
                continue
            self.cards.append(card)
        self._layout()
        return self.cards

    def _layout(self) -> None:
        cols = self._columns()
        for i, card in enumerate(self.cards):
            card.grid(row=i // cols, column=i % cols, padx=PAD, pady=PAD, sticky="nw")

    def _resized(self) -> None:
        if self._after is not None:
            self.after_cancel(self._after)
        self._after = self.after(150, self._refit)

    def _refit(self) -> None:
        self._after = None
        w = self.width()
        if abs(w - self._last) < 2 * self.app.char:
            return
        self._last = w
        self._layout()
        for c in self.cards:
            c.redraw(w)


class App(tk.Tk):
    """The window. ``load`` fills the places as it opens; tests open it without, and may still its
    motion or choose its font's size. ``splash`` shows the launcher's splash while it builds."""

    def __init__(
        self,
        *,
        load: bool = True,
        reduced_motion: bool | None = None,
        splash: bool = False,
        font_size: int | None = None,
        theme: str | None = None,
    ) -> None:
        super().__init__()
        self.title(TITLE + " -- the collections work list")
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = int(sw * 0.86), int(sh * 0.86)
        self.geometry(f"{w}x{h}+{(sw - w) // 2}+{(sh - h) // 3}")
        self.minsize(int(sw * 0.5), int(sh * 0.5))
        # the theme: the one asked for, else the one kept, else System (R-51)
        choice = theme if theme in themes.CHOICES else model.chosen_theme()
        self.theme_choice = tk.StringVar(master=self, value=choice)
        self._chosen = choice
        apply(themes.resolve(choice))
        self.configure(bg=SURFACE)
        base = tkfont.nametofont("TkDefaultFont")
        if font_size:
            base.configure(size=font_size)
        self.base = base
        self.char = max(base.measure("0"), 6)
        size = base.cget("size")
        self.strong = base.copy()
        self.strong.configure(weight="bold")
        self.small = base.copy()
        self.small.configure(size=size - (1 if size > 0 else -1) if abs(size) > 8 else size)
        self.heading = base.copy()
        self.heading.configure(size=round(size * 1.25), weight="bold")
        self.figure = base.copy()
        self.figure.configure(size=round(size * 1.6), weight="bold")
        self.row_height = base.metrics("linespace") + PAD
        self.motion = Motion(self, reduced=reduced_motion)
        self.store = tk.StringVar(value=str(model.DEFAULT_STORE))
        self.find_text = tk.StringVar()
        self.status = tk.StringVar(value=LOCAL)
        self._jobs: queue.Queue = queue.Queue()
        self._busy = 0
        self.loaded = load
        self.current: str | None = None
        self.errors: list[str] = []  # every error the window said, newest last
        sp = Splash(self) if splash else None
        if sp is not None:
            self.withdraw()
        self._build(sp)
        _follow_theme(self)
        for i, key in enumerate(ORDER, start=1):
            self.bind_all(f"<Control-Key-{i}>", lambda _e, k=key: self.show(k))
        self.bind_all("<Control-f>", lambda _e: self.find_box.focus_set())
        self.bind_all("<Alt-KeyPress>", self._alt)
        self.bind_all("<MouseWheel>", self._wheel)
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.show("home", animate=False)
        self.after(100, self._poll)
        if sp is not None:
            sp.destroy()
            self.deiconify()
        if load:
            for place in self.places.values():
                place.refresh()

    # ---------------------------------------------------------------- built, styled, re-themed
    def _build(self, sp: Splash | None = None) -> None:
        """The window's chrome and its five places, in the theme in force (D-31)."""
        self._style()
        self.look = charts.Look(
            self.base, self.small, self.strong, self.figure, self.char, charts.PALETTES[THEME]
        )
        self.sidebar = Sidebar(self, self)
        self.sidebar.pack(side="left", fill="y")
        self.main = main = tk.Frame(self, bg=SURFACE)
        main.pack(side="left", fill="both", expand=True)
        header = tk.Frame(main, bg=SURFACE)
        header.pack(fill="x", padx=2 * PAD, pady=(PAD, 0))
        tk.Label(header, text="Find", font=self.strong, bg=SURFACE, fg=PRIMARY).pack(side="left")
        self.find_box = ttk.Entry(header, textvariable=self.find_text)
        self.find_box.pack(side="left", fill="x", expand=True, padx=PAD)
        self.find_box.bind("<Return>", lambda _e: self.find())
        tk.Label(
            header,
            text="Ctrl+F: say what you want to do, in your own words",
            font=self.small,
            bg=SURFACE,
            fg=MUTED,
        ).pack(side="left")
        self.stage = tk.Frame(main, bg=SURFACE)
        self.stage.pack(fill="both", expand=True, padx=2 * PAD, pady=PAD)
        tk.Label(
            main, textvariable=self.status, anchor="w", bg=SURFACE, fg=MUTED, font=self.small
        ).pack(fill="x", padx=2 * PAD, pady=(0, PAD))
        self.places: dict[str, Place] = {}
        for i, cls in enumerate((HomePlace, RunPlace, ChatPlace, PastPlace, ProjectPlace)):
            place = cls(self.stage, self)
            self.places[place.key] = place
            if sp is not None:
                sp.advance((i + 1) / 5)

    def _style(self) -> None:
        """The system's own look in light. In dark, Tk's clam, which takes colours, coloured from
        the dark roles: the system's look paints its buttons, fields and scroll bars from images
        and ignores the colours set on them (FL-65). And the option database, so a widget made
        without a colour of its own takes the theme's text and surfaces, never the system's."""
        style = ttk.Style(self)
        names = style.theme_names()
        style.theme_use("clam" if THEME == "dark" or "vista" not in names else "vista")
        dim = blend(MUTED, SURFACE, 0.45)  # a control that cannot be used, said by being dimmer
        for pattern, value in (
            ("*Background", SURFACE),
            ("*Foreground", INK),
            ("*selectBackground", SELECTED),
            ("*selectForeground", INK),
            ("*insertBackground", INK),
            ("*highlightBackground", SURFACE),
            ("*highlightColor", PRIMARY),
            ("*activeBackground", SELECTED),
            ("*activeForeground", INK),
            ("*disabledForeground", dim),
            ("*troughColor", PANEL),
            ("*TCombobox*Listbox.background", SURFACE),
            ("*TCombobox*Listbox.foreground", INK),
            ("*TCombobox*Listbox.selectBackground", SELECTED),
            ("*TCombobox*Listbox.selectForeground", INK),
        ):
            self.option_add(pattern, value)
        if THEME == "dark":
            style.configure(
                ".",
                background=SURFACE,
                foreground=INK,
                fieldbackground=PANEL,
                bordercolor=LINE,
                lightcolor=PANEL,
                darkcolor=SURFACE,
                troughcolor=PANEL,
                selectbackground=SELECTED,
                selectforeground=INK,
                insertcolor=INK,
                arrowcolor=MUTED,
                focuscolor=PRIMARY,
            )
            style.map(".", background=[("disabled", SURFACE)], foreground=[("disabled", dim)])
            style.configure("TButton", background=PANEL, foreground=INK, bordercolor=LINE)
            style.map(
                "TButton",
                background=[
                    ("disabled", SURFACE),
                    ("pressed", SIDEBAR_HOVER),
                    ("active", SELECTED),
                ],
                foreground=[("disabled", dim)],
            )
            style.configure("Toolbutton", background=SURFACE, foreground=INK)
            style.map(
                "Toolbutton",
                background=[("selected", SELECTED), ("active", PANEL)],
                foreground=[("selected", PRIMARY), ("disabled", dim)],
            )
            style.configure("TEntry", fieldbackground=PANEL, foreground=INK, insertcolor=INK)
            style.map("TEntry", fieldbackground=[("disabled", SURFACE), ("readonly", SURFACE)])
            style.configure(
                "TCombobox", fieldbackground=PANEL, background=PANEL, foreground=INK, arrowcolor=INK
            )
            style.map(
                "TCombobox",
                fieldbackground=[("readonly", PANEL), ("disabled", SURFACE)],
                foreground=[("readonly", INK), ("disabled", dim)],
                selectbackground=[("readonly", PANEL)],
                selectforeground=[("readonly", INK)],
                background=[("active", SELECTED)],
            )
            style.configure("Treeview", background=SURFACE, fieldbackground=SURFACE, foreground=INK)
            style.map(
                "Treeview", background=[("selected", FILL)], foreground=[("selected", ON_FILL)]
            )
            style.configure("Treeview.Heading", background=PANEL, foreground=INK, bordercolor=LINE)
            style.map("Treeview.Heading", background=[("active", SELECTED)])
            style.configure(
                "TScrollbar",
                background=PANEL,
                troughcolor=SURFACE,
                bordercolor=LINE,
                arrowcolor=MUTED,
                lightcolor=PANEL,
                darkcolor=PANEL,
            )
            style.map("TScrollbar", background=[("active", SELECTED), ("disabled", SURFACE)])
            for name in ("TCheckbutton", "TRadiobutton"):
                style.configure(
                    name,
                    background=SURFACE,
                    foreground=INK,
                    indicatorbackground=PANEL,
                    indicatorforeground=INK,
                )
                style.map(
                    name,
                    background=[("active", SURFACE)],
                    indicatorbackground=[("disabled", SURFACE), ("pressed", SELECTED)],
                    foreground=[("disabled", dim)],
                )
            style.configure("TNotebook", background=SURFACE, bordercolor=LINE)
            style.configure("TNotebook.Tab", background=PANEL, foreground=INK)
            style.map("TNotebook.Tab", background=[("selected", SURFACE)])
            style.configure("TProgressbar", background=PRIMARY, troughcolor=PANEL)
            style.configure("TSeparator", background=LINE)
        style.configure("Treeview", rowheight=self.row_height)
        style.configure("Treeview.Heading", font=self.strong)
        for name in (
            "TFrame",
            "TLabel",
            "TCheckbutton",
            "TRadiobutton",
            "TLabelframe",
            "TLabelframe.Label",
        ):
            style.configure(name, background=SURFACE)
        style.configure("TLabel", foreground=INK)
        style.configure("TLabelframe.Label", foreground=INK)
        style.configure("Proposed.TButton", foreground=PRIMARY, font=self.strong)

    def retheme(self, choice: str) -> bool:
        """The window in another theme (D-31): its chrome and places made again in the theme the
        choice means here, from what the window holds -- the store, the place shown, each place's
        own work, a cycle's result -- and the choice kept. Not while work runs: its answer would
        come back to widgets that are gone (FL-67)."""
        if choice not in themes.CHOICES:
            return False
        if self._busy:
            self.theme_choice.set(self._chosen)
            self.error("theme_busy")
            return False
        self._chosen = choice
        self.theme_choice.set(choice)
        model.keep_theme(choice)
        name = themes.resolve(choice)
        if name == THEME:
            return True
        kept = {key: place.keep() for key, place in self.places.items()}
        shown = self.current or "home"
        if self.current in self.places:
            self.places[self.current].on_leave()
        self.motion.cancel_prefix("")
        for w in self.winfo_children():  # the chrome, the places and any message in the corner
            w.destroy()
        apply(name)
        self.configure(bg=SURFACE)
        self.current = None
        self._build()
        _title_bar(self)  # shown already: asked now
        for key, place in self.places.items():
            place.restore(kept.get(key, {}))
        self.show(shown, animate=False)
        return True

    # ---------------------------------------------------------------- places
    def show(self, key: str, *, animate: bool = True) -> None:
        """Go to a place: it slides in from the side its sidebar entry is on (R-45). The place left
        has every animation it started cancelled (FL-54)."""
        if key == self.current:
            return
        old = self.places.get(self.current) if self.current else None
        direction = (
            1 if self.current is None or ORDER.index(key) > ORDER.index(self.current) else -1
        )
        if old is not None:
            cut = self.motion.running(f"{self.current}.")
            self.motion.cancel_prefix(f"{self.current}.")
            old.on_leave()
            old.place_forget()
            for card in _cards_in(old):  # a chart cut short is redrawn still, never left half-drawn
                if any(k.startswith(card.key + ".") for k in cut):
                    card.redraw()
        new = self.places[key]
        self.current = key
        new.place(x=0, y=0, relwidth=1, relheight=1)
        self.sidebar.select(key)
        new.on_show()
        if animate:
            shift = 6 * self.char * direction
            new.place_configure(x=shift)
            self.motion.run(
                f"{key}.enter", BASE_MS, lambda t: new.place_configure(x=int(shift * (1 - t)))
            )

    def _alt(self, event: tk.Event) -> None:
        """Alt and an underlined letter presses that button of the place being shown (FL-20)."""
        place = self.places.get(self.current or "")
        if place is None or not event.char:
            return
        b = place.keys.get(event.char.lower())
        if b is not None and b.winfo_ismapped() and str(b.cget("state")) != "disabled":
            b.invoke()

    def _wheel(self, event: tk.Event) -> None:
        """The wheel scrolls the scrolling part the pointer is over, if there is one."""
        try:
            w: Any = self.winfo_containing(event.x_root, event.y_root)
        except (KeyError, tk.TclError):
            return
        while w is not None and not isinstance(w, Scroller):
            w = w.master
        if w is not None:
            w.canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")

    def find(self) -> None:
        """The navigator: a request in plain words, taken to the place that does it (C-13).
        Anything that writes is filled and highlighted, never pressed (D-17)."""
        request = self.find_text.get().strip()
        if not request:
            return
        nav = model.find(request)
        if not nav["action"]:
            self.error(
                "find_nothing",
                nearest="; ".join(nav["nearest"][:3]) or "Run a cycle, Chat, Project",
            )
            return
        self.apply_route(nav)

    def apply_route(self, nav: dict[str, Any]) -> None:
        """Move to the route's place and let it fill and select what the route gives; a button the
        route needs is highlighted for the user's own click (R-25, R-26)."""
        place = nav["place"] or "home"
        self.show(place)
        self.places[place].take(nav)
        self.toast(nav["says"] + (": waiting for your click." if nav["writes"] else "."))

    # ---------------------------------------------------------------- slow work, messages
    def work(
        self,
        fn: Callable[..., Any],
        done: Callable[[Any, Exception | None], None],
        *args: Any,
        **kwargs: Any,
    ) -> None:
        """Run ``fn`` on a worker thread; call ``done(result, error)`` back on the window's."""
        self._busy += 1
        self.sidebar.busy(True)

        def run() -> None:
            try:
                self._jobs.put((done, fn(*args, **kwargs), None))
            except Exception as e:  # shown in the window, never lost on a thread
                self._jobs.put((done, None, e))

        threading.Thread(target=run, daemon=True).start()

    def _poll(self) -> None:
        while True:
            try:
                done, result, error = self._jobs.get_nowait()
            except queue.Empty:
                break
            self._busy -= 1
            done(result, error)
            if not self._busy:
                self.sidebar.busy(False)
        self.after(100, self._poll)

    def toast(self, text: str, *, seconds: float = 4.0, error: bool = False) -> tk.Frame:
        """A short message that slides in at the bottom right, stays, and slides away (R-45)."""
        bg = ATTENTION_FILL if error else FILL
        box = tk.Frame(self, bg=bg, padx=2 * PAD, pady=PAD)
        tk.Label(
            box,
            text=text,
            bg=bg,
            fg=ON_FILL,
            justify="left",
            wraplength=44 * self.char,
            font=self.base,
        ).pack()
        lift = 8 * self.base.metrics("linespace")
        box.place(relx=1.0, rely=1.0, anchor="se", x=-2 * PAD, y=lift)
        key = f"toast.{id(box)}"
        self.motion.run(
            key, BASE_MS, lambda t: box.place_configure(y=int(lift * (1 - t)) - 2 * PAD)
        )

        def away() -> None:
            if box.winfo_exists():
                self.motion.run(
                    key,
                    BASE_MS,
                    lambda t: box.place_configure(y=int(lift * t) - 2 * PAD),
                    done=box.destroy,
                )

        self.after(int(seconds * 1000), away)
        return box

    def error(self, key: str, *, where: tk.StringVar | None = None, **values: Any) -> str:
        """Say an error from MESSAGES -- in the line beside the action when there is one, else in a
        message in the corner. Every error says what to do next (R-37)."""
        text = say(key, **values)
        self.errors.append(text)
        if where is not None:
            where.set(text)
        else:
            self.toast(text, seconds=7.0, error=True)
        return text

    def _close(self) -> None:
        if self._busy and not messagebox.askyesno(
            TITLE,
            "Work is still running. A cycle stopped part-way leaves the store as it was.\n\nClose anyway?",
        ):
            return
        self.motion.cancel_prefix("")
        self.destroy()


class Sidebar(tk.Frame):
    """Five places, each a glyph, a word and its key; a marker slides to the one chosen."""

    def __init__(self, master: tk.Misc, app: App) -> None:
        super().__init__(master, bg=SIDEBAR, width=26 * app.char)
        self.app = app
        self.pack_propagate(False)
        tk.Label(
            self, text="Shironeko", font=app.heading, bg=SIDEBAR, fg=ON_SIDEBAR, anchor="w"
        ).pack(fill="x", padx=2 * PAD, pady=(2 * PAD, 0))
        tk.Label(
            self,
            text="the collections work list",
            font=app.small,
            bg=SIDEBAR,
            fg=ON_SIDEBAR,
            anchor="w",
        ).pack(fill="x", padx=2 * PAD, pady=(0, 2 * PAD))
        body = tk.Frame(self, bg=SIDEBAR)
        body.pack(fill="x")
        # no height of its own: a canvas asks for 7 cm, which would centre the rows lower down
        self.marker_canvas = tk.Canvas(
            body, width=max(4, app.char // 2), height=1, bg=SIDEBAR, highlightthickness=0
        )
        self.marker_canvas.pack(side="left", fill="y")
        self.marker = self.marker_canvas.create_rectangle(0, 0, 0, 0, fill=ACCENT, outline="")
        self.marker_canvas.bind("<Configure>", lambda _e: self._place_marker())
        rows = tk.Frame(body, bg=SIDEBAR)
        rows.pack(side="left", fill="x", expand=True)
        self.rows: dict[str, tk.Frame] = {}
        lh = app.base.metrics("linespace")
        for key, word, glyph, keys in PLACES:
            row = tk.Frame(rows, bg=SIDEBAR, height=lh * 2 + PAD, takefocus=True)
            row.pack(fill="x")
            row.pack_propagate(False)
            parts = (
                tk.Label(row, text=glyph, font=app.strong, bg=SIDEBAR, fg=ON_SIDEBAR, width=2),
                tk.Label(row, text=word, font=app.base, bg=SIDEBAR, fg=ON_SIDEBAR, anchor="w"),
                tk.Label(row, text=keys, font=app.small, bg=SIDEBAR, fg=ON_SIDEBAR),
            )
            parts[0].pack(side="left", padx=(PAD, 0))
            parts[1].pack(side="left", fill="x", expand=True)
            parts[2].pack(side="right", padx=PAD)
            for w in (row, *parts):
                w.bind("<Button-1>", lambda _e, kk=key: app.show(kk))
                w.bind("<Enter>", lambda _e, r=row: self._hover(r, True))
                w.bind("<Leave>", lambda _e, r=row: self._hover(r, False))
            row.bind("<Return>", lambda _e, kk=key: app.show(kk))
            row.bind("<Configure>", lambda _e, kk=key: kk == app.current and self._place_marker())
            row.bind("<space>", lambda _e, kk=key: app.show(kk))
            self.rows[key] = row
        tk.Frame(self, bg=SIDEBAR).pack(fill="both", expand=True)
        self.motion_on = tk.BooleanVar(value=not app.motion.reduced)
        self.switch = tk.Checkbutton(
            self,
            text="Motion",
            variable=self.motion_on,
            command=lambda: app.motion.set_reduced(not self.motion_on.get()),
            bg=SIDEBAR,
            fg=ON_SIDEBAR,
            selectcolor=SIDEBAR,
            activebackground=SIDEBAR,
            activeforeground=ON_SIDEBAR,
            font=app.small,
            anchor="w",
        )
        self.switch.pack(fill="x", padx=2 * PAD, pady=(0, PAD))
        # the theme: Light, Dark or System, kept; greyed while work runs (R-51, FL-67)
        tk.Label(self, text="Theme", font=app.small, bg=SIDEBAR, fg=ON_SIDEBAR, anchor="w").pack(
            fill="x", padx=2 * PAD
        )
        choices = tk.Frame(self, bg=SIDEBAR)
        choices.pack(fill="x", padx=2 * PAD)
        self.theme_buttons: list[tk.Radiobutton] = []
        for word in themes.CHOICES:
            b = tk.Radiobutton(
                choices,
                text=word,
                value=word,
                variable=app.theme_choice,
                command=lambda w=word: app.retheme(w),
                bg=SIDEBAR,
                fg=ON_SIDEBAR,
                selectcolor=SIDEBAR,
                activebackground=SIDEBAR,
                activeforeground=ON_SIDEBAR,
                disabledforeground=blend(ON_SIDEBAR, SIDEBAR, 0.5),
                highlightthickness=0,
                font=app.small,
                anchor="w",
            )
            b.pack(side="left")
            self.theme_buttons.append(b)
        self.theme_note = tk.StringVar()
        tk.Label(
            self,
            textvariable=self.theme_note,
            font=app.small,
            bg=SIDEBAR,
            fg=ON_SIDEBAR,
            anchor="w",
            justify="left",
            wraplength=22 * app.char,
        ).pack(fill="x", padx=2 * PAD, pady=(0, 2 * PAD))
        self._at: tuple[float, float] | None = None

    def busy(self, on: bool) -> None:
        """While work runs the theme cannot change, and the sidebar says why (FL-67)."""
        for b in self.theme_buttons:
            b.configure(state="disabled" if on else "normal")
        self.theme_note.set("The theme can change once the work running now is done." if on else "")

    def _paint(self, row: tk.Frame, colour: str, text: str | None = None) -> None:
        row.configure(bg=colour)
        for w in row.winfo_children():
            w.configure(bg=colour, fg=text or ON_SIDEBAR)

    def _hover(self, row: tk.Frame, on: bool) -> None:
        if row is self.rows.get(self.app.current or ""):
            return
        a, b = (SIDEBAR, SIDEBAR_HOVER) if on else (SIDEBAR_HOVER, SIDEBAR)
        self.app.motion.run(
            f"sidebar.hover.{id(row)}", FAST_MS, lambda t: self._paint(row, blend(a, b, t))
        )

    def select(self, key: str) -> None:
        """The chosen place in the selected colour, and the marker sliding to it."""
        for k, row in self.rows.items():
            self.app.motion.cancel(f"sidebar.hover.{id(row)}")
            if k == key:
                self._paint(row, SELECTED, PRIMARY)
            else:
                self._paint(row, SIDEBAR)
        self.update_idletasks()
        y0, h = self._row_at(key)
        if h <= 1:  # not laid out yet: placed when it is
            return
        w = int(self.marker_canvas["width"])
        start = self._at or (y0, h)
        self._at = (y0, h)
        self.app.motion.run(
            "sidebar.marker",
            FAST_MS,
            lambda t: self.marker_canvas.coords(
                self.marker,
                0,
                start[0] + (y0 - start[0]) * t,
                w,
                start[0] + (y0 - start[0]) * t + h,
            ),
        )

    def _place_marker(self) -> None:
        """The marker at the chosen place once the sidebar is laid out, or laid out again."""
        if self.app.current not in self.rows:
            return
        y0, h = self._row_at(self.app.current)
        if h <= 1:
            return
        self.app.motion.cancel("sidebar.marker")
        self._at = (y0, h)
        self.marker_canvas.coords(self.marker, 0, y0, int(self.marker_canvas["width"]), y0 + h)

    def _row_at(self, key: str) -> tuple[float, float]:
        """Where a place's row is on the marker's canvas, and how tall: read from the screen, so
        no packing can put the marker beside the wrong row."""
        row = self.rows[key]
        return float(row.winfo_rooty() - self.marker_canvas.winfo_rooty()), float(
            row.winfo_height()
        )


class Place(tk.Frame):
    """One of the five places. on_show and on_leave are called as the window moves; ``keys`` holds
    each button's underlined letter, so Alt and the letter presses it."""

    key = ""

    def __init__(self, master: tk.Misc, app: App) -> None:
        super().__init__(master, bg=SURFACE)
        self.app = app
        self.keys: dict[str, ttk.Button] = {}
        self._traces: list[tuple[tk.Variable, str]] = []

    def watch(self, var: tk.Variable, fn: Callable[[], Any]) -> None:
        """Call ``fn`` when one of the window's variables is written -- until this place is gone:
        the window outlives a place it makes again (D-31)."""
        self._traces.append((var, var.trace_add("write", lambda *_: fn())))

    def destroy(self) -> None:
        for var, name in self._traces:
            with contextlib.suppress(tk.TclError):
                var.trace_remove("write", name)
        self._traces = []
        super().destroy()

    def keep(self) -> dict[str, Any]:
        """What this place holds that is not a widget, for the window to make it again in another
        theme (D-31). A place its refresh fills holds nothing of its own."""
        return {}

    def restore(self, kept: dict[str, Any]) -> None:
        """Made again: what it held, given back; then filled as the window was."""
        if self.app.loaded:
            self.refresh()

    def button(
        self, parent: tk.Misc, text: str, command: Callable[[], Any], **kw: Any
    ) -> ttk.Button:
        """A button with an underlined key: the first letter of its text that no other button of
        this place has taken (FL-20). A button since destroyed gives its letter back."""
        for k in [k for k, b in self.keys.items() if not b.winfo_exists()]:
            del self.keys[k]
        at = next(
            (i for i, ch in enumerate(text) if ch.isalnum() and ch.lower() not in self.keys), -1
        )
        b = ttk.Button(parent, text=text, command=command, underline=at, **kw)
        if at >= 0:
            self.keys[text[at].lower()] = b
        return b

    def propose(self, b: ttk.Button) -> None:
        """A route's button, highlighted and focused for the user's own click -- never pressed."""
        b.configure(style="Proposed.TButton")
        b.focus_set()
        self.app.after(4000, lambda: b.winfo_exists() and b.configure(style="TButton"))

    def on_show(self) -> None:
        pass

    def on_leave(self) -> None:
        pass

    def refresh(self) -> None:
        pass

    def take(self, nav: dict[str, Any]) -> None:
        """A route the navigator chose: the control it reaches is highlighted if it is a button,
        and given the focus if not. Nothing is pressed (D-17)."""
        control = getattr(self, nav.get("control") or "", None)
        if isinstance(control, ttk.Button):
            self.propose(control)
        elif control is not None:
            control.focus_set()

    def heading(self, text: str, sub: str = "") -> None:
        tk.Label(self, text=text, font=self.app.heading, bg=SURFACE, fg=PRIMARY, anchor="w").pack(
            fill="x"
        )
        if sub:
            _wrapping(
                tk.Label(
                    self,
                    text=sub,
                    font=self.app.base,
                    bg=SURFACE,
                    fg=MUTED,
                    anchor="w",
                    justify="left",
                )
            ).pack(fill="x", pady=(0, PAD))


# ---------------------------------------------------------------------- home
class HomePlace(Place):
    """What to do next, and how the last cycle went (S-1)."""

    key = "home"

    def __init__(self, master: tk.Misc, app: App) -> None:
        super().__init__(master, app)
        hour = datetime.now().hour
        self.heading(
            "Good morning" if hour < 12 else ("Good afternoon" if hour < 18 else "Good evening"),
            "What would you like to do?",
        )
        self.where = tk.StringVar()
        _wrapping(
            tk.Label(
                self,
                textvariable=self.where,
                font=app.base,
                bg=SURFACE,
                fg=MUTED,
                anchor="w",
                justify="left",
            )
        ).pack(fill="x")
        self.watch(app.store, self._say_where)
        self._say_where()
        cards = tk.Frame(self, bg=SURFACE)
        cards.pack(fill="x", pady=PAD)
        self.task_cards: list[Card] = []
        for i, (label, value, note, glyph, place) in enumerate(
            (
                ("Run this cycle", "Your invoices", "Four steps the first time", "▶", "run"),
                ("Ask a question", "Chat", "In your own words", "✉", "chat"),
                ("Look back", "Past cycles", "Every sealed cycle", "◷", "past"),
                ("Where it stands", "Project", "Stages, steps, documents", "▤", "project"),
            )
        ):
            c = Card(
                cards,
                app,
                label=label,
                value=value,
                note=note,
                glyph=glyph,
                command=lambda p=place: app.show(p),
                width_chars=24,
            )
            c.grid(row=0, column=i, padx=(0, PAD), sticky="w")
            self.task_cards.append(c)
        tk.Label(self, text="The last cycle", font=app.strong, bg=SURFACE, fg=INK, anchor="w").pack(
            fill="x", pady=(2 * PAD, PAD // 2)
        )
        self.last = tk.Frame(self, bg=SURFACE)
        self.last.pack(fill="x")
        self.last_cards: list[Card] = []
        self._empty("Looking for the last cycle...")
        self.headline = ChartGrid(self, app, "home", cols=1)
        self.headline.pack(fill="x", pady=(PAD, 0))

    def _say_where(self) -> None:
        self.where.set(f"The store: {self.app.store.get()}. {LOCAL}")

    def _empty(self, text: str) -> None:
        for w in self.last.winfo_children():
            w.destroy()
        self.last_cards = []
        _wrapping(
            tk.Label(
                self.last,
                text=text,
                font=self.app.base,
                bg=SURFACE,
                fg=MUTED,
                anchor="w",
                justify="left",
            )
        ).pack(fill="x")

    def on_show(self) -> None:
        for i, c in enumerate([*self.task_cards, *self.last_cards]):
            c.rise(f"home.card.{i}", delay_ms=i * STAGGER_MS)

    def refresh(self) -> None:
        store = self.app.store.get().strip()
        self.app.work(model.last_cycle, self.shown, store)
        self.app.work(model.past_reports, self.charted, store)

    def charted(self, reports: list[dict[str, Any]] | None, error: Exception | None) -> None:
        """The last cycle's headline -- the edge it won and the one it lost -- and the trend of
        every cycle held (V-9), drawn by the charts module."""
        if error is not None or not reports:
            self.headline.show([])
            return
        self.headline.show(
            [("V-9", charts.headline, (reports[-1], reports))],
            animate=self.app.current == "home",
        )

    def shown(self, last: dict[str, Any] | None, error: Exception | None) -> None:
        if error is not None or not last:
            self._empty(
                "No cycles yet. Run your first one -- it takes four steps, and the first trains a model."
            )
            return
        for w in self.last.winfo_children():
            w.destroy()
        row = tk.Frame(self.last, bg=SURFACE)
        row.pack(fill="x")
        self.last_cards = [
            Card(
                row,
                self.app,
                label="Scored as of",
                value=str(last["as_of"]),
                note=f"sealed {last['sealed_at']}",
                width_chars=22,
            ),
            Card(
                row,
                self.app,
                label="The model",
                value=str(last["decision"]).capitalize() or "Kept",
                width_chars=22,
            ),
            Card(
                row,
                self.app,
                label="On its list",
                value=f"{int(last['rows']):,} invoices",
                note=str(last["export"]),
                width_chars=26,
            ),
        ]
        Card.even(self.last_cards)
        for i, c in enumerate(self.last_cards):
            c.grid(row=0, column=i, padx=(0, PAD), sticky="w")
            if self.app.current == "home":
                c.rise(f"home.last.{i}", delay_ms=i * STAGGER_MS)
        self.button(
            row, "Open its cycle", lambda: self.app.places["past"].open_cycle(last["cycle"])
        ).grid(row=0, column=len(self.last_cards), sticky="w")


# ---------------------------------------------------------------------- run a cycle, guided
STEPS = ("Your invoices", "Match the columns", "Where to keep it", "Check and run")


class StepBar(tk.Canvas):
    """The four steps, the current one marked; the line between them grows to it."""

    def __init__(self, master: tk.Misc, app: App) -> None:
        self.app = app
        self.lh = app.base.metrics("linespace")
        super().__init__(master, height=int(self.lh * 2.6), bg=SURFACE, highlightthickness=0)
        self.at = 0.0
        self.index = 0
        self.bind("<Configure>", lambda _e: self.draw(self.index, animate=False))

    def draw(self, index: int, *, animate: bool = True) -> None:
        start, self.index = self.at, index
        n = len(STEPS)
        r = self.lh * 0.45
        y = self.lh * 0.8

        def paint(t: float) -> None:
            w = max(self.winfo_width(), 400)
            xs = [w * (i + 0.5) / n for i in range(n)]
            self.at = start + (index - start) * t
            self.delete("all")
            self.create_line(xs[0], y, xs[-1], y, fill=LINE, width=2)
            self.create_line(
                xs[0], y, xs[0] + (xs[-1] - xs[0]) * self.at / (n - 1), y, fill=PRIMARY, width=3
            )
            for i, x in enumerate(xs):
                done = i <= index
                self.create_oval(
                    x - r,
                    y - r,
                    x + r,
                    y + r,
                    fill=PRIMARY if done else SURFACE,
                    outline=PRIMARY,
                    width=2,
                )
                self.create_text(
                    x,
                    y,
                    text="✓" if i < index else str(i + 1),
                    font=self.app.small,
                    fill=SURFACE if done else PRIMARY,
                )
                self.create_text(
                    x,
                    y + r + self.lh * 0.7,
                    text=STEPS[i],
                    font=self.app.strong if i == index else self.app.small,
                    fill=INK if i == index else MUTED,
                )

        if animate:
            self.app.motion.run("run.steps", BASE_MS, paint)
        else:
            paint(1.0)


class RunPlace(Place):
    """The team lead's journey (S-2 to S-4): choose the invoices, match the columns, keep the
    record, run -- then the result. Run stays disabled until every required column is matched and
    every suggestion confirmed (FL-31), and while another cycle holds the store (FL-19)."""

    key = "run"

    def __init__(self, master: tk.Misc, app: App) -> None:
        super().__init__(master, app)
        self.heading(
            "Run a cycle",
            "Four steps the first time; every cycle after opens at the fourth, with last time's choices.",
        )
        self.bar = StepBar(self, app)
        self.bar.pack(fill="x")
        nav = tk.Frame(self, bg=SURFACE)
        nav.pack(side="bottom", fill="x", pady=(PAD, 0))
        self.back = self.button(
            nav, "Back", lambda: self.go(3 if self.on_result else self.step - 1)
        )
        self.back.pack(side="left")
        self.next = self.button(nav, "Next", lambda: self.go(self.step + 1))
        self.next.pack(side="left", padx=PAD)
        self.note = tk.StringVar()
        _wrapping(
            tk.Label(
                nav,
                textvariable=self.note,
                bg=SURFACE,
                fg=ATTENTION,
                font=app.base,
                anchor="w",
                justify="left",
            )
        ).pack(side="left", fill="x", expand=True)
        self.body = tk.Frame(self, bg=SURFACE)
        self.body.pack(fill="both", expand=True, pady=(PAD, 0))
        # what the team chose
        self.source: Path | None = None
        self.pasted = ""
        self.preview: model.Preview | None = None
        self.choices: dict[str, str | None] = {}
        self.confirmed: set[str] = set()
        self.day_first = tk.StringVar(value="")
        self.group_lines = tk.BooleanVar(value=False)
        self.join_ids = tk.BooleanVar(value=False)
        self.sheet = tk.StringVar(value="")
        self.as_of, self.trial, self.terms = tk.StringVar(), tk.StringVar(), tk.StringVar()
        self.holder: dict[str, Any] | None = None
        self.running_now = False
        self.on_result = False
        self.result: model.CycleResult | None = None
        self.rows: list[dict[str, Any]] = []
        self.shown_rows: list[dict[str, Any]] = []
        self._watch: str | None = None
        self.pages = [
            self._page_invoices(),
            self._page_columns(),
            self._page_store(),
            self._page_run(),
        ]
        self.result_page = self._page_result()
        self.step = -1
        self.go(0, animate=False)
        self.watch(app.store, self.check_lock)

    # ---------------------------------------------------------------- moving between steps
    def go(self, index: int, *, animate: bool = True, check: bool = True) -> None:
        index = max(0, min(index, len(self.pages) - 1))
        if check and index > self.step >= 0:
            for i in range(self.step, index):
                problem = self.problem(i)
                if problem:
                    self.app.error(problem[0], where=self.note, **problem[1])
                    return
        for p in (*self.pages, self.result_page):
            p.place_forget()
        self.on_result = False
        page = self.pages[index]
        direction = 1 if index >= self.step else -1
        self.step = index
        page.place(in_=self.body, x=0, y=0, relwidth=1, relheight=1)
        self.bar.draw(index, animate=animate)
        self.back.configure(state="normal" if index > 0 else "disabled")
        self.next.configure(state="normal" if index < len(self.pages) - 1 else "disabled")
        self.note.set("")
        if index == 2:
            self.check_lock()
        if index == 3:
            self._summarise()
        if animate:
            shift = 4 * self.app.char * direction
            page.place_configure(x=shift)
            self.app.motion.run(
                "run.page", BASE_MS, lambda t: page.place_configure(x=int(shift * (1 - t)))
            )

    def problem(self, index: int) -> tuple[str, dict[str, Any]] | None:
        """What stops the team leaving a step, as a message and its values -- or None."""
        if index == 0 and self.preview is None:
            return ("no_data", {})
        if index == 1:
            missing = model.missing_required(self.choices)
            if missing:
                return ("unmatched", {"missing": ", ".join(missing)})
            waiting = model.unconfirmed(self.choices, self.confirmed)
            if waiting:
                return ("unconfirmed", {"n": len(waiting)})
        if index == 2 and not self.app.store.get().strip():
            return ("no_store", {})
        return None

    def run_state(self) -> tuple[bool, tuple[str, dict[str, Any]] | None]:
        """Whether Run can be pressed, and if not, why: every step's condition, then the store's
        lock (FL-19, FL-31)."""
        if self.running_now:
            return False, None
        for i in range(3):
            p = self.problem(i)
            if p:
                return False, p
        if self.holder:
            return False, (
                "busy",
                {
                    "holder": self.holder.get("cycle", "Another cycle"),
                    "since": model.local_time(self.holder.get("since", "")),
                },
            )
        return True, None

    def refresh_run(self) -> None:
        ok, why = self.run_state()
        self.run_button.configure(state="normal" if ok else "disabled")
        if why:
            self.ready.set(say(why[0], **why[1]).replace("\n\n", " "))
        elif ok:
            self.ready.set("✓ Ready to run.")

    # ---------------------------------------------------------------- step 1: the invoices
    def _page_invoices(self) -> tk.Frame:
        f = tk.Frame(self.body, bg=SURFACE)
        bar = tk.Frame(f, bg=SURFACE)
        bar.pack(fill="x")
        self.pick_file_button = self.button(bar, "Choose a file...", self.pick_file)
        self.pick_file_button.pack(side="left")
        self.button(bar, "Choose a folder...", self.pick_folder).pack(side="left", padx=PAD)
        self.button(bar, "Paste rows", self.paste).pack(side="left")
        self.source_line = tk.StringVar(value="No invoices chosen yet.")
        tk.Label(
            f, textvariable=self.source_line, font=self.app.strong, bg=SURFACE, fg=INK, anchor="w"
        ).pack(fill="x", pady=(PAD, 0))
        read = ", ".join(t["type"] for t in model.file_types() if t["read"])
        _wrapping(
            tk.Label(
                f,
                text=f"Reads: {read}.",
                font=self.app.small,
                bg=SURFACE,
                fg=MUTED,
                anchor="w",
                justify="left",
            )
        ).pack(fill="x")
        frame, self.preview_view = _table(f, self.app, [("c0", "")], {}, height=7)
        frame.pack(fill="both", expand=True, pady=(PAD, 0))
        self.preview_view.bind("<Return>", lambda _e: self.go(1))
        self.found = tk.StringVar()
        _wrapping(
            tk.Label(
                f,
                textvariable=self.found,
                font=self.app.base,
                bg=SURFACE,
                fg=INK,
                anchor="w",
                justify="left",
            )
        ).pack(fill="x", pady=(PAD // 2, 0))
        self.asks = tk.Frame(f, bg=SURFACE)
        self.asks.pack(fill="x")
        return f

    def pick_file(self) -> None:
        path = filedialog.askopenfilename(title="The invoices", filetypes=model.picker_types())
        if path:
            self.load_path(path)

    def pick_folder(self) -> None:
        path = filedialog.askdirectory(title="A folder of invoice files", mustexist=True)
        if path:
            self.load_path(path)

    def paste(self) -> None:
        try:
            text = self.clipboard_get()
        except tk.TclError:
            text = ""
        if not text.strip():
            self.app.error("nothing_pasted", where=self.note)
            return
        self.load_pasted(text)

    def load_pasted(self, text: str) -> None:
        self.pasted, self.source, self.preview = text, None, None
        self.choices, self.confirmed = {}, set()
        self.source_line.set(
            f"Rows pasted from a spreadsheet: {max(len(text.strip().splitlines()) - 1, 0):,}."
        )
        self.read_invoices()

    def load_path(self, path: str | Path, *, keep: bool = False) -> None:
        """Invoices from a file or a folder. ``keep`` holds last time's match and options."""
        self.source, self.pasted = Path(path), ""
        if not keep:
            self.preview, self.choices, self.confirmed = None, {}, set()
        self.source_line.set(f"{self.source.name}  --  {self.source.parent}")
        self.read_invoices()

    def options(self) -> dict[str, Any]:
        out: dict[str, Any] = {}
        if self.day_first.get():
            out["day_first"] = self.day_first.get() == "day"
        if self.group_lines.get():
            out["group_lines"] = True
        if self.join_ids.get():
            out["join_ids"] = True
        if self.sheet.get():
            out["sheet"] = self.sheet.get()
        return out

    def read_invoices(self) -> None:
        self.found.set("Reading the first rows...")
        mapping = {c: v for c, v in self.choices.items() if v} or None
        if self.pasted:
            self.app.work(
                model.paste_preview, self.previewed, self.pasted, mapping=mapping, **self.options()
            )
        else:
            self.app.work(
                model.export_preview, self.previewed, self.source, mapping=mapping, **self.options()
            )

    # what a theme switch hands on: the choices made, the invoices read, and the result
    VARIABLES = ("day_first", "group_lines", "join_ids", "sheet", "as_of", "trial", "terms")

    def keep(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "pasted": self.pasted,
            "preview": self.preview,
            "choices": dict(self.choices),
            "confirmed": set(self.confirmed),
            "holder": self.holder,
            "values": {name: getattr(self, name).get() for name in self.VARIABLES},
            "lines": {name: getattr(self, name).get() for name in ("source_line", "found", "note")},
            "step": self.step,
            "on_result": self.on_result,
            "result": self.result,
        }

    def restore(self, kept: dict[str, Any]) -> None:
        if not kept:
            return super().restore(kept)
        for name, value in kept["values"].items():
            getattr(self, name).set(value)
        self.source, self.pasted, self.holder = kept["source"], kept["pasted"], kept["holder"]
        self.choices, self.confirmed = kept["choices"], kept["confirmed"]
        if kept["preview"] is not None:
            self.previewed(kept["preview"], None, quiet=True)
        for name, value in kept["lines"].items():
            getattr(self, name).set(value)
        if kept["result"] is not None:
            self.show_result(kept["result"])
        if not kept["on_result"] and kept["step"] >= 0:
            self.go(kept["step"], animate=False, check=False)
        self.check_lock()

    def destroy(self) -> None:
        if self._watch is not None:
            with contextlib.suppress(tk.TclError):  # the window itself may be closing
                self.app.after_cancel(self._watch)
            self._watch = None
        super().destroy()

    def previewed(
        self, p: model.Preview | None, error: Exception | None, *, quiet: bool = False
    ) -> None:
        if error is not None or p is None:
            self.preview = None
            self.found.set("")
            self.app.error("unreadable", where=self.note, why=error)
            self.refresh_run()
            return
        self.preview = p
        self.note.set("")
        cols = [(f"c{i}", c) for i, c in enumerate(p.columns)]
        self.preview_view.configure(columns=[c for c, _ in cols])
        for c, h in cols:
            self.preview_view.heading(c, text=h, anchor="w")
            self.preview_view.column(
                c, width=14 * self.app.char, minwidth=4 * self.app.char, anchor="w", stretch=False
            )
        _fill(self.preview_view, p.rows, char=self.app.char)
        found = (
            f"read as {p.kind}"
            + (f", sheet '{p.sheet}'" if p.sheet else "")
            + (f", headings on row {p.header_row + 1}" if p.header_row else "")
        )
        self.found.set("\n".join(f"• {n}" for n in [found, *p.notes]))
        if p.open_only and not quiet:
            self.app.toast(
                "These invoices carry no payment dates: a store with a model can score them; they cannot train one."
            )
        self._asks(p)
        if not self.choices or not set(self.choices) <= set(p.columns):
            # new invoices: the adapter's suggestions, none confirmed
            self.match(p.columns)
        else:
            # the same invoices read again, or last time's match: kept, a column it left out
            # unmatched
            self.choices = {c: self.choices.get(c) for c in p.columns}
            self.show_columns()

    def _asks(self, p: model.Preview) -> None:
        """What the readers could not settle alone, asked: the date order, lines, ids, the sheet."""
        for w in self.asks.winfo_children():
            w.destroy()
        if "date_order" in p.needs or self.day_first.get():
            row = tk.Frame(self.asks, bg=SURFACE)
            row.pack(fill="x", pady=2)
            tk.Label(
                row,
                text="The dates could be either way round. They are:",
                bg=SURFACE,
                font=self.app.base,
            ).pack(side="left")
            ttk.Radiobutton(
                row,
                text="day first (03/04 is 3 April)",
                value="day",
                variable=self.day_first,
                command=self.read_invoices,
            ).pack(side="left", padx=PAD)
            ttk.Radiobutton(
                row,
                text="month first (03/04 is 4 March)",
                value="month",
                variable=self.day_first,
                command=self.read_invoices,
            ).pack(side="left")
        if "group_lines" in p.needs or self.group_lines.get():
            ttk.Checkbutton(
                self.asks,
                text="Group invoice lines into invoices, their amounts added up",
                variable=self.group_lines,
                command=self.read_invoices,
            ).pack(anchor="w")
        if "join_ids" in p.needs or self.join_ids.get():
            ttk.Checkbutton(
                self.asks,
                text="Join each invoice number to its payer, to make one id",
                variable=self.join_ids,
                command=self.read_invoices,
            ).pack(anchor="w")
        if len(p.sheets) > 1:
            row = tk.Frame(self.asks, bg=SURFACE)
            row.pack(fill="x", pady=2)
            tk.Label(row, text="Sheet:", bg=SURFACE, font=self.app.base).pack(side="left")
            box = ttk.Combobox(
                row, values=p.sheets, textvariable=self.sheet, state="readonly", width=24
            )
            box.pack(side="left", padx=PAD)
            if not self.sheet.get():
                self.sheet.set(p.sheet or p.sheets[0])
            box.bind("<<ComboboxSelected>>", lambda _e: self.read_invoices())

    # ---------------------------------------------------------------- step 2: the columns
    def _page_columns(self) -> tk.Frame:
        f = tk.Frame(self.body, bg=SURFACE)
        _wrapping(
            tk.Label(
                f,
                text="Each column of your invoices, with what it means. A suggestion stays marked 'suggested' until you confirm or change it; the cycle cannot run without the ones marked 'required'.",
                bg=SURFACE,
                fg=MUTED,
                font=self.app.base,
                anchor="w",
                justify="left",
            )
        ).pack(fill="x")
        frame, self.column_view = _table(
            f,
            self.app,
            [
                ("column", "Your column"),
                ("means", "Means"),
                ("state", "Status"),
                ("first", "First values"),
            ],
            {"column": 22, "means": 22, "state": 20, "first": 40},
            height=9,
        )
        frame.pack(fill="both", expand=True, pady=PAD)
        self.column_view.tag_configure("suggested", background=SELECTED)
        self.column_view.bind("<<TreeviewSelect>>", lambda _e: self._picked_column())
        self.column_view.bind("<Return>", lambda _e: self.meaning.focus_set())
        row = tk.Frame(f, bg=SURFACE)
        row.pack(fill="x")
        tk.Label(row, text="The selected column means:", bg=SURFACE, font=self.app.base).pack(
            side="left"
        )
        self.meaning = ttk.Combobox(
            row,
            state="readonly",
            width=28,
            values=["(nothing: ignore it)"] + [x["name"] for x in model.canonical_fields()],
        )
        self.meaning.pack(side="left", padx=PAD)
        self.meaning.bind("<<ComboboxSelected>>", lambda _e: self._choose())
        self.button(row, "Confirm this", self._confirm_one).pack(side="left")
        self.button(row, "Confirm every suggestion", self.confirm_all).pack(side="left", padx=PAD)
        more = tk.Frame(f, bg=SURFACE)
        more.pack(fill="x", pady=(PAD, 0))
        self.use_mapping_button = self.button(more, "Use a mapping file...", self._use_mapping)
        self.use_mapping_button.pack(side="left")
        self.save_mapping_button = self.button(
            more, "Save the match as a file...", self._save_match
        )
        self.save_mapping_button.pack(side="left", padx=PAD)
        self.missing = tk.StringVar()
        tk.Label(
            f, textvariable=self.missing, bg=SURFACE, fg=ATTENTION, font=self.app.strong, anchor="w"
        ).pack(fill="x", pady=(PAD, 0))
        return f

    def match(self, columns: list[str]) -> None:
        """The adapter's suggestions, shown as suggestions: none is confirmed until the team says."""
        self.choices = {s["column"]: s["suggested"] for s in model.suggested_mapping(columns)}
        self.confirmed = set()
        self.show_columns()

    def _selected_column(self) -> str | None:
        sel = self.column_view.selection()
        if not sel or self.preview is None:
            return None
        return self.preview.columns[self.column_view.index(sel[0])]

    def show_columns(self) -> None:
        if self.preview is None:
            return
        keep = self._selected_column()
        firsts = {
            c: ", ".join(r[i] for r in self.preview.rows[:3] if i < len(r))
            for i, c in enumerate(self.preview.columns)
        }
        required = {x["name"] for x in model.canonical_fields() if x["required"]}
        rows, tags = [], []
        for c in self.preview.columns:
            v = self.choices.get(c)
            state = "ignored" if not v else ("✓ confirmed" if c in self.confirmed else "suggested")
            if v in required:
                state += ", required"
            rows.append([c, v or "(nothing)", state, firsts.get(c, "")])
            tags.append(("suggested",) if v and c not in self.confirmed else ())
        _fill(self.column_view, rows, tags, char=self.app.char)
        if keep in self.preview.columns:
            item = self.column_view.get_children()[self.preview.columns.index(keep)]
            self.column_view.selection_set(item)
        missing = model.missing_required(self.choices)
        waiting = model.unconfirmed(self.choices, self.confirmed)
        self.missing.set(
            ("Still needed: " + ", ".join(missing))
            if missing
            else (
                f"{len(waiting)} suggestions still to confirm."
                if waiting
                else "✓ Every required field has a column, and every match is confirmed."
            )
        )
        self.refresh_run()

    def _picked_column(self) -> None:
        column = self._selected_column()
        if column is not None:
            self.meaning.set(self.choices.get(column) or "(nothing: ignore it)")

    def _choose(self) -> None:
        column = self._selected_column()
        if column is None:
            return
        v = self.meaning.get()
        self.choices[column] = None if v.startswith("(") else v
        self.confirmed.add(column)
        self.show_columns()

    def _confirm_one(self) -> None:
        column = self._selected_column()
        if column is not None:
            self.confirmed.add(column)
            self.show_columns()

    def confirm_all(self) -> None:
        self.confirmed |= {c for c, v in self.choices.items() if v}
        self.show_columns()

    def _use_mapping(self) -> None:
        path = filedialog.askopenfilename(
            title="A mapping file", filetypes=[("Mapping", "*.json"), ("All files", "*.*")]
        )
        if not path:
            return
        try:
            chosen = model.read_mapping(path)
        except (OSError, ValueError) as e:
            self.app.error("no_mapping", where=self.note, why=e)
            return
        self.use_choices(chosen)

    def use_choices(self, chosen: dict[str, str | None]) -> None:
        """A mapping the team wrote: every match in it is theirs, so each is confirmed."""
        columns = self.preview.columns if self.preview else list(chosen)
        self.choices = {c: chosen.get(c) for c in columns}
        self.confirmed = {c for c, v in self.choices.items() if v}
        self.show_columns()

    def _save_match(self) -> None:
        if self.preview is None:
            self.app.error("no_data", where=self.note)
            return
        path = filedialog.asksaveasfilename(
            title="Save the match as a mapping file",
            defaultextension=".json",
            filetypes=[("Mapping", "*.json")],
        )
        if path:
            model.save_mapping(self.choices, self.preview.columns, path)
            self.app.toast(
                f"The match is saved as {Path(path).name}: the command line reads it as it is."
            )

    # ---------------------------------------------------------------- step 3: the store
    def _page_store(self) -> tk.Frame:
        f = tk.Frame(self.body, bg=SURFACE)
        _wrapping(
            tk.Label(
                f,
                text="Every cycle is sealed in a store: a folder on this machine, outside the project, that keeps the model, each cycle's record and its list.",
                bg=SURFACE,
                fg=MUTED,
                font=self.app.base,
                anchor="w",
                justify="left",
            )
        ).pack(fill="x")
        row = tk.Frame(f, bg=SURFACE)
        row.pack(fill="x", pady=PAD)
        ttk.Entry(row, textvariable=self.app.store).pack(side="left", fill="x", expand=True)
        self.store_button = self.button(row, "Choose the store...", self._pick_store)
        self.store_button.pack(side="left", padx=PAD)
        self.lock_line = tk.StringVar()
        _wrapping(
            tk.Label(
                f,
                textvariable=self.lock_line,
                bg=SURFACE,
                fg=INK,
                font=self.app.base,
                anchor="w",
                justify="left",
            )
        ).pack(fill="x")
        return f

    def _pick_store(self) -> None:
        d = filedialog.askdirectory(title="The store folder", mustexist=False)
        if d:
            self.app.store.set(d)

    def check_lock(self) -> None:
        """Read the store's lock: while another cycle holds it, say which and keep Run disabled."""
        store = self.app.store.get().strip()
        self.holder = model.store_lock(store) if store else None
        if self.holder:
            since = model.local_time(self.holder.get("since", ""))
            self.lock_line.set(
                say("busy", holder=self.holder.get("cycle", "Another cycle"), since=since).replace(
                    "\n\n", " "
                )
            )
        else:
            summary = model.store_summary(store) if store else None
            self.lock_line.set(
                f"✓ A store is here: {summary['cycles']} cycles sealed."
                if summary
                else "✓ No store here yet: the first cycle makes one."
            )
        if hasattr(self, "run_button"):
            self.refresh_run()

    def _watch_lock(self) -> None:
        """While step 4 is shown, the lock is read again every two seconds: the command line may
        take the store while the window waits."""
        if self.app.current == "run" and self.step == 3 and not self.running_now:
            self.check_lock()
        self._watch = self.app.after(2000, self._watch_lock)

    # ---------------------------------------------------------------- step 4: check and run
    def _page_run(self) -> tk.Frame:
        f = tk.Frame(self.body, bg=SURFACE)
        self.summary = tk.StringVar()
        _wrapping(
            tk.Label(
                f,
                textvariable=self.summary,
                bg=SURFACE,
                fg=INK,
                font=self.app.base,
                anchor="w",
                justify="left",
            )
        ).pack(fill="x")
        more = ttk.LabelFrame(f, text="More options", padding=PAD)
        more.pack(fill="x", pady=PAD)
        self.option_entries: dict[str, ttk.Entry] = {}
        for name, label, var, width in (
            ("as_of", "Score as of (YYYY-MM-DD)", self.as_of, 12),
            ("trial", "Trial: top invoices", self.trial, 8),
            ("terms", "Default terms, days", self.terms, 8),
        ):
            tk.Label(more, text=label, bg=SURFACE, font=self.app.base).pack(side="left")
            e = ttk.Entry(more, textvariable=var, width=width)
            e.pack(side="left", padx=(4, 3 * PAD))
            self.option_entries[name] = e
        self.as_of_entry, self.trial_entry, self.terms_entry = (
            self.option_entries[k] for k in ("as_of", "trial", "terms")
        )
        row = tk.Frame(f, bg=SURFACE)
        row.pack(fill="x", pady=(PAD, 0))
        self.run_button = self.button(row, "Run the cycle", self.run)
        self.run_button.pack(side="left")
        self.ready = tk.StringVar()
        _wrapping(
            tk.Label(
                row,
                textvariable=self.ready,
                bg=SURFACE,
                fg=INK,
                font=self.app.base,
                anchor="w",
                justify="left",
            )
        ).pack(side="left", fill="x", expand=True, padx=PAD)
        self.running = tk.Frame(f, bg=SURFACE)
        self.shimmer = Shimmer(self.running, self.app)
        self.shimmer.pack(fill="x", pady=(PAD, PAD // 2))
        line = tk.Frame(self.running, bg=SURFACE)
        line.pack(fill="x")
        self.pulse = Pulse(line, self.app)
        self.pulse.pack(side="left")
        self.stage_words = tk.StringVar()
        tk.Label(
            line,
            textvariable=self.stage_words,
            bg=SURFACE,
            fg=MUTED,
            font=self.app.base,
            anchor="w",
            justify="left",
        ).pack(side="left", fill="x", expand=True)
        tk.Label(
            self.running,
            text="running -- the first cycle trains a model and can take a few minutes",
            bg=SURFACE,
            fg=MUTED,
            font=self.app.small,
            anchor="w",
        ).pack(fill="x")
        return f

    def _summarise(self) -> None:
        source = (
            self.source.name
            if self.source
            else ("rows pasted from a spreadsheet" if self.pasted else "nothing yet")
        )
        matched = ", ".join(f"{c} → {v}" for c, v in self.choices.items() if v)
        found = "\n".join(f"  • {n}" for n in (self.preview.notes if self.preview else []))
        self.summary.set(
            f"Invoices: {source}\nColumns: {matched or 'none matched yet'}\nStore: {self.app.store.get()}"
            + (f"\nAs they will be read:\n{found}" if found else "")
        )
        self.check_lock()

    def _numbers(self) -> tuple[dict[str, Any], list[str]]:
        problems: list[str] = []
        out: dict[str, Any] = {}
        a = self.as_of.get().strip()
        if a:
            try:
                date.fromisoformat(a)
                out["as_of"] = a
            except ValueError:
                problems.append(say("bad_date"))
        for name, var, key, kind in (
            ("The trial's top invoices", self.trial, "trial_top_k", int),
            ("Default terms", self.terms, "net_terms", float),
        ):
            t = var.get().strip()
            if t:
                try:
                    v = kind(t)
                    if v <= 0:
                        raise ValueError(t)
                    out[key] = v
                except ValueError:
                    problems.append(say("bad_number", name=name))
        return out, problems

    def run(self) -> None:
        """Run the cycle -- only from the user's own click, never from a route (D-17)."""
        self.check_lock()
        ok, why = self.run_state()
        if not ok:
            if why:
                self.app.error(why[0], where=self.note, **why[1])
            return
        numbers, problems = self._numbers()
        if problems:
            self.note.set("\n".join(problems))
            self.app.errors.extend(problems)
            return
        store = self.app.store.get().strip()
        export = self.source if self.source else model.save_pasted(self.pasted, store)
        mapping = model.save_mapping(
            self.choices,
            self.preview.columns,
            Path(store).expanduser() / "mappings" / f"{Path(export).stem}.json",
        )
        model.keep_choices(
            {
                "store": store,
                "export": str(export),
                "mapping": str(mapping),
                "options": self.options(),
                "trial": self.trial.get(),
                "terms": self.terms.get(),
            }
        )
        self.running_now = True
        self.refresh_run()
        self.running.pack(fill="x")
        self._spin()
        self.stage_words.set("   ".join(f"○ {s}" for s in CYCLE_STAGES))
        self.app.status.set("A cycle is running on this machine. Nothing leaves it.")
        self.app.work(model.run, self.ran, export, mapping, store, **numbers, **self.options())

    def _spin(self) -> None:
        self.shimmer.start("run.shimmer")
        self.pulse.start("run.pulse")

    def ran(self, result: model.CycleResult | None, error: Exception | None) -> None:
        self.app.motion.cancel("run.shimmer")
        self.app.motion.cancel("run.pulse")
        self.running_now = False
        self.running.pack_forget()
        self.app.status.set(LOCAL)
        self.refresh_run()
        if error is not None or result is None:
            self.app.error("failed", where=self.note, why=error)
            return
        self.stage_words.set("   ".join(f"✓ {s}" for s in CYCLE_STAGES))
        self.show_result(result)
        word = STATUS.get(result.status, ("", result.status.capitalize(), ""))[1]
        self.app.toast(f"{word}: cycle {result.cycle_id}.")
        for key in ("home", "past"):
            self.app.places[key].refresh()

    # ---------------------------------------------------------------- the result
    def _page_result(self) -> tk.Frame:
        f = tk.Frame(self.body, bg=SURFACE)
        top = tk.Frame(f, bg=SURFACE)
        top.pack(fill="x")
        self.chip_row = tk.Frame(top, bg=SURFACE)
        self.chip_row.pack(side="left")
        self.button(top, "Another cycle", lambda: self.go(3, check=False)).pack(side="right")
        self.card_row = tk.Frame(f, bg=SURFACE)
        self.card_row.pack(fill="x", pady=PAD)
        self.cards: list[Card] = []
        band = tk.Frame(f, bg=SELECTED, padx=PAD, pady=PAD // 2)
        band.pack(fill="x")
        self.cannot = _wrapping(
            tk.Label(
                band,
                text="",
                font=self.app.strong,
                bg=SELECTED,
                fg=PRIMARY,
                anchor="w",
                justify="left",
            )
        )
        self.cannot.pack(fill="x")
        switch = tk.Frame(f, bg=SURFACE)
        switch.pack(fill="x", pady=(PAD, 0))
        self.view = tk.StringVar(value="glance")
        for value, word in (
            ("glance", "At a glance"),
            ("list", "The list"),
            ("followups", "Follow-ups"),
        ):
            ttk.Radiobutton(
                switch,
                text=word,
                value=value,
                variable=self.view,
                style="Toolbutton",
                command=self._switch,
            ).pack(side="left", padx=(0, 2))
        # the run report's figures as charts (V-1 to V-7), drawn by the charts module
        self.glance = Scroller(f, self.app)
        self.result_grid = ChartGrid(self.glance.inner, self.app, "run")
        self.result_grid.pack(fill="x")
        self.list_part = tk.Frame(f, bg=SURFACE)
        bar = tk.Frame(self.list_part, bg=SURFACE)
        bar.pack(fill="x", pady=PAD)
        self.open_list = self.button(bar, "Open in Excel", self._open_list)
        self.open_list.pack(side="left")
        self.open_folder = self.button(bar, "Open the folder", self._open_folder)
        self.open_folder.pack(side="left", padx=PAD)
        self.report_button = self.button(bar, "Read the full report", self._report)
        self.report_button.pack(side="left")
        self.contact_button = self.button(bar, "Log a contact...", self._log_contact)
        self.contact_button.pack(side="left", padx=PAD)
        filters = tk.Frame(self.list_part, bg=SURFACE)
        filters.pack(fill="x")
        tk.Label(filters, text="Search", bg=SURFACE, font=self.app.base).pack(side="left")
        self.search = tk.StringVar()
        self.search.trace_add("write", lambda *_: self._show_rows())
        ttk.Entry(filters, textvariable=self.search, width=24).pack(side="left", padx=PAD)
        self.segment = tk.StringVar(value="")
        self.segment_chips = tk.Frame(filters, bg=SURFACE)
        self.segment_chips.pack(side="left")
        self.columns = [*model.LIST_VIEW, model.TRIAL_COLUMN]
        chars = {
            "rank": 6,
            "invoice_id": 12,
            "customer_id": 12,
            "amount": 12,
            "due_dt": 11,
            "p_late": 12,
            "expected_late_value": 12,
            "segment": 18,
            "action": 26,
            "reason": 30,
            "arm": 20,
        }
        frame, self.list_view = _table(self.list_part, self.app, self.columns, chars, height=9)
        frame.pack(fill="both", expand=True, pady=(PAD, 0))
        self.list_view.tag_configure("hold", background=SELECTED)
        for c, _ in self.columns:
            self.list_view.heading(c, command=lambda col=c: self._sort(col))
        self.sort_by: tuple[str, bool] = ("rank", False)
        self.detail = tk.StringVar(
            value="Select an invoice to read its action and its reasons in full."
        )
        _wrapping(
            tk.Label(
                self.list_part,
                textvariable=self.detail,
                bg=SURFACE,
                font=self.app.base,
                anchor="w",
                justify="left",
            )
        ).pack(fill="x", pady=(4, 0))
        self.list_view.bind("<<TreeviewSelect>>", lambda _e: self._picked())
        self.list_view.bind("<Return>", lambda _e: self._picked())
        # the follow-ups the cycle wrote beside the list (step 63), as it wrote them
        self.followups_part = tk.Frame(f, bg=SURFACE)
        fbar = tk.Frame(self.followups_part, bg=SURFACE)
        fbar.pack(fill="x", pady=PAD)
        self.open_followups = self.button(fbar, "Open the follow-ups", self._open_followups)
        self.open_followups.pack(side="left")
        self.followup_line = tk.StringVar(value="")
        _wrapping(
            tk.Label(
                self.followups_part,
                textvariable=self.followup_line,
                bg=SURFACE,
                font=self.app.base,
                anchor="w",
                justify="left",
            )
        ).pack(fill="x")
        self.followup_columns = list(model.FOLLOWUP_VIEW)
        widths = {
            "follow_up": 20,
            "invoice_id": 12,
            "customer_id": 12,
            "outstanding": 12,
            "due_dt": 11,
            "remind_on": 11,
            "days_overdue": 9,
            "statutory_fixed_sum": 10,
            "statutory_interest": 10,
            "statutory_total": 14,
            "p_late": 12,
        }
        frame, self.followup_view = _table(
            self.followups_part, self.app, self.followup_columns, widths, height=9
        )
        frame.pack(fill="both", expand=True, pady=(PAD, 0))
        self.followup_view.tag_configure("hold", background=SELECTED)
        self.followup_rows: list[dict[str, Any]] = []
        self.followup_detail = tk.StringVar(value=FOLLOWUP_HINT)
        _wrapping(
            tk.Label(
                self.followups_part,
                textvariable=self.followup_detail,
                bg=SURFACE,
                font=self.app.base,
                anchor="w",
                justify="left",
            )
        ).pack(fill="x", pady=(4, 0))
        self.followup_view.bind("<<TreeviewSelect>>", lambda _e: self._followup_picked())
        self.followup_view.bind("<Return>", lambda _e: self._followup_picked())
        self._switch()
        return f

    def _switch(self) -> None:
        """The result at a glance -- its charts -- the list, or its follow-ups, a click apart."""
        parts = {"glance": self.glance, "list": self.list_part, "followups": self.followups_part}
        for key, part in parts.items():
            if key != self.view.get():
                part.pack_forget()
        parts[self.view.get()].pack(fill="both", expand=True)

    def _charts(self, result: model.CycleResult) -> list[ChartCard]:
        """The run report's figures as charts: each the report's own, or the list's own rows."""
        rep = result.report or {}
        mon = rep.get("monitor") or {}
        return self.result_grid.show(
            [
                ("V-1", charts.edge, (rep,)),
                ("V-14", charts.depth_curve, (rep,)),
                ("V-2", partial(charts.health, scored=mon.get("n_scored")), (mon.get("checks"),)),
                ("V-3", charts.largest, (rep.get("largest_invoices"),)),
                ("V-4", charts.risk_map, (result.points, rep.get("rows"))),
                ("V-5", charts.decision, (rep,)),
                ("V-7", charts.outcomes, (rep,)),
                ("V-6", charts.trial, (rep,)),
            ]
        )

    def show_result(self, result: model.CycleResult) -> None:
        """The status, the run report as cards that rise in turn, what the list cannot answer,
        and the list -- every figure the model's own (FL-35)."""
        for p in self.pages:
            p.place_forget()
        self.result, self.on_result = result, True
        self.back.configure(state="normal")
        self.next.configure(state="disabled")
        self.result_page.place(in_=self.body, x=0, y=0, relwidth=1, relheight=1)
        for w in (
            *self.chip_row.winfo_children(),
            *self.card_row.winfo_children(),
            *self.segment_chips.winfo_children(),
        ):
            w.destroy()
        Chip(self.chip_row, self.app, result.status).pack(side="left")
        tk.Label(
            self.chip_row,
            text=f"  cycle {result.cycle_id}",
            bg=SURFACE,
            fg=MUTED,
            font=self.app.base,
        ).pack(side="left")
        self.cards = []
        for i, card in enumerate(model.summary_cards(result.report)):
            c = Card(
                self.card_row,
                self.app,
                label=card["label"],
                value=card["value"],
                note=card["note"],
                share=card["share"],
                width_chars=22,
            )
            c.grid(row=0, column=i, padx=(0, PAD), sticky="nw")
            self.cards.append(c)
        Card.even(self.cards)
        for i, c in enumerate(self.cards):
            c.rise(f"run.card.{i}", delay_ms=i * STAGGER_MS)
        self.view.set("glance")
        self._switch()
        self._charts(result)
        self.cannot.configure(text=f"What this list cannot answer: {result.cannot_answer}")
        self.rows = []
        if result.rows is not None:
            names = list(result.rows.columns)
            for r in result.rows.itertuples(index=False):
                values = dict(zip(names, r, strict=True))
                row: dict[str, Any] = {c: model.cell(c, values.get(c)) for c, _ in self.columns}
                row["_arm"] = str(values.get("arm") or "")
                row["_p"] = values.get("p_late")
                self.rows.append(row)
        segments = sorted({r["segment"] for r in self.rows if r.get("segment")})
        if segments:
            for value, word in (("", "All"), *((s, s) for s in segments)):
                ttk.Radiobutton(
                    self.segment_chips,
                    text=word,
                    value=value,
                    variable=self.segment,
                    style="Toolbutton",
                    command=self._show_rows,
                ).pack(side="left", padx=(0, 2))
        self.segment.set("")
        self.detail.set("Select an invoice to read its action and its reasons in full.")
        self._show_rows()
        self.open_list.configure(state="normal" if result.workbook else "disabled")
        self._show_followups(result)

    def _show_followups(self, result: model.CycleResult) -> None:
        """The follow-ups as the cycle wrote them, and what they add up to as its record keeps it."""
        self.followup_line.set(model.followup_line(result.followup_summary))
        self.followup_rows = []
        if result.followups is not None:
            names = list(result.followups.columns)
            for r in result.followups.itertuples(index=False):
                values = dict(zip(names, r, strict=True))
                row = {c: model.cell(c, values.get(c)) for c, _ in self.followup_columns}
                row["_basis"] = str(values.get("basis") or "")
                self.followup_rows.append(row)
        held = model.FOLLOWUP_WORDS["held by the trial"]
        _fill(
            self.followup_view,
            [[r[c] for c, _ in self.followup_columns] for r in self.followup_rows],
            [("hold",) if r["follow_up"] == held else () for r in self.followup_rows],
            char=self.app.char,
        )
        self.followup_detail.set(FOLLOWUP_HINT)
        self.open_followups.configure(state="normal" if result.followups_file else "disabled")

    def _followup_picked(self) -> None:
        """The selected follow-up and what it rests on, in full, as the cycle wrote it."""
        sel = self.followup_view.selection()
        if not sel:
            return
        row = self.followup_rows[self.followup_view.index(sel[0])]
        self.followup_detail.set(
            f"{row['invoice_id']} ({row['customer_id']}): {row['follow_up']}.\nWhy: {row['_basis']}"
        )

    def _open_followups(self) -> None:
        if self.result is None or self.result.followups_file is None:
            self.app.error("no_list")
            return
        model.open_path(self.result.followups_file)

    def _show_rows(self) -> None:
        if not hasattr(self, "list_view"):
            return
        q = self.search.get().strip().lower()
        seg = self.segment.get()
        shown = [
            r
            for r in self.rows
            if (not seg or r.get("segment") == seg)
            and (not q or any(q in str(v).lower() for k, v in r.items() if not k.startswith("_")))
        ]
        col, down = self.sort_by
        shown.sort(key=lambda r: self._sort_key(col, r), reverse=down)
        self.shown_rows = shown
        values = [
            [
                (f"{_bar(r['_p'])} {r['p_late']}" if c == "p_late" and r["p_late"] else r[c])
                for c, _ in self.columns
            ]
            for r in shown
        ]
        _fill(
            self.list_view,
            values,
            [("hold",) if r["_arm"] == "hold" else () for r in shown],
            char=self.app.char,
        )

    @staticmethod
    def _sort_key(col: str, r: dict[str, Any]) -> Any:
        if col == "p_late":
            try:
                return (0, float(r["_p"]))
            except (TypeError, ValueError):
                return (1, 0.0)
        v = str(r.get(col, ""))
        try:
            return (0, float(v.replace(",", "")))
        except ValueError:
            return (1, v)

    def _sort(self, col: str) -> None:
        prev, down = self.sort_by
        self.sort_by = (
            col,
            (not down) if prev == col else col in ("p_late", "amount", "expected_late_value"),
        )
        self._show_rows()

    def selected_row(self) -> dict[str, Any] | None:
        sel = self.list_view.selection()
        if not sel:
            return None
        return self.shown_rows[self.list_view.index(sel[0])]

    def _picked(self) -> None:
        """The selected invoice in full, from the rows as written -- the table reads '0042' as 42:
        its action, its reasons as a list, and whether the trial holds it."""
        row = self.selected_row()
        if row is None:
            return
        reasons = "\n".join(
            f"  • {x.strip()}" for x in re.split(r";\s*", row["reason"]) if x.strip()
        )
        held = (
            "\nThis invoice is held by the trial: do not contact its payer about it."
            if row["_arm"] == "hold"
            else ""
        )
        self.detail.set(
            f"{row['invoice_id']} ({row['customer_id']}), {row['p_late']} likely to be paid late.\nAction: {row['action']}\nWhy:\n{reasons}{held}"
        )

    def _open_list(self) -> None:
        if self.result is None or self.result.workbook is None:
            self.app.error("no_list")
            return
        model.open_path(self.result.workbook)

    def _open_folder(self) -> None:
        if self.result is not None:
            model.open_path(self.result.folder)

    def _report(self) -> None:
        if self.result is None:
            self.app.error("no_list")
            return
        top = tk.Toplevel(self)
        top.title("The run report")
        _follow_theme(top)
        box = Scrolled(top, wrap="word", font="TkFixedFont", width=100, height=40)
        box.pack(fill="both", expand=True)
        _set_text(box, self.result.text)

    def _log_contact(self) -> None:
        row = self.selected_row()
        if self.result is None or row is None:
            self.app.error("pick_invoice")
            return
        invoice = row["invoice_id"]
        top = tk.Toplevel(self)
        top.title(f"A contact about {invoice}")
        _follow_theme(top)
        event = tk.StringVar(value="call")
        on = tk.StringVar(value=date.today().isoformat())
        tk.Label(
            top,
            text=f"A contact about invoice {invoice}, for the trial's log",
            font=self.app.strong,
        ).pack(padx=2 * PAD, pady=(2 * PAD, PAD))
        ttk.Combobox(
            top,
            values=["reminder", "call", "escalation", "promise to pay"],
            textvariable=event,
            state="readonly",
        ).pack(padx=2 * PAD, pady=PAD)
        ttk.Entry(top, textvariable=on).pack(padx=2 * PAD)

        def save() -> None:
            try:
                path = model.log_contact(
                    self.app.store.get().strip(),
                    self.result.cycle_id,
                    invoice,
                    event.get(),
                    on=on.get(),
                )
            except ValueError as e:
                messagebox.showwarning(TITLE, say("contact", why=e), parent=top)
                return
            top.destroy()
            self.app.toast(f"Logged: {event.get()} about {invoice}, in {path.name}.")

        ttk.Button(top, text="Save the contact", underline=0, command=save).pack(pady=PAD)

    # ---------------------------------------------------------------- shown, left, routed
    def on_show(self) -> None:
        if self.running_now:
            self._spin()
        if self._watch is None:
            self._watch_lock()

    def on_leave(self) -> None:
        if self._watch is not None:
            self.app.after_cancel(self._watch)
            self._watch = None

    def refresh(self) -> None:
        """Every cycle after the first opens at step 4, with last time's choices (S-2)."""
        last = model.last_choices()
        if not last or not Path(last.get("export", "")).exists():
            return
        if last.get("store"):
            self.app.store.set(last["store"])
        opts = last.get("options", {})
        self.day_first.set(
            "" if "day_first" not in opts else ("day" if opts["day_first"] else "month")
        )
        self.group_lines.set(bool(opts.get("group_lines")))
        self.join_ids.set(bool(opts.get("join_ids")))
        self.sheet.set(opts.get("sheet") or "")
        self.trial.set(last.get("trial", ""))
        self.terms.set(last.get("terms", ""))
        try:
            chosen = model.read_mapping(last["mapping"])
        except (OSError, ValueError, KeyError):
            chosen = {}
        self.choices, self.confirmed = dict(chosen), {c for c, v in chosen.items() if v}
        self.load_path(last["export"], keep=True)
        self.go(3, animate=False, check=False)

    def take(self, nav: dict[str, Any]) -> None:
        """A route opens the result, or the step it belongs to, and fills what it was given."""
        s, a = nav["slots"], nav["action"] or ""
        if nav.get("on_result") and self.result is not None:
            self.show_result(self.result)
            if s.get("invoice"):
                self.view.set("list")
                self._switch()
                for item, r in zip(self.list_view.get_children(), self.shown_rows, strict=True):
                    if r["invoice_id"] == s["invoice"]:
                        self.list_view.selection_set(item)
                        self.list_view.see(item)
                        self._picked()
        else:
            self.go(nav.get("step") or 0, animate=False, check=False)
            if s.get("date") and a in ("cycle.as_of", "cycle.run"):
                self.as_of.set(s["date"])
            if s.get("number") and a in ("cycle.trial", "cycle.terms", "cycle.run"):
                (self.terms if a == "cycle.terms" else self.trial).set(s["number"])
            if s.get("folder") and a == "cycle.store":
                self.app.store.set(s["folder"])
        super().take(nav)


# ---------------------------------------------------------------------- the chat
class ChatPlace(Place):
    """A conversation (S-5): each message answered by the part that can answer it, which the badge
    under the answer names, with what it rests on."""

    key = "chat"
    SUGGESTIONS = (
        "How many invoices are there?",
        "Which payer has the most invoices?",
        "Which invoices should I chase first?",
        "What is gate G3?",
    )

    def __init__(self, master: tk.Misc, app: App) -> None:
        super().__init__(master, app)
        self.heading(
            "Chat",
            "Ask about the invoices loaded, the last cycle's list, or the project -- in your own words.",
        )
        top = tk.Frame(self, bg=SURFACE)
        top.pack(fill="x")
        self.loaded = tk.StringVar(
            value="No invoices loaded: questions about the project are answered; load invoices to ask about them."
        )
        _wrapping(
            tk.Label(
                top,
                textvariable=self.loaded,
                bg=SURFACE,
                fg=MUTED,
                font=app.base,
                anchor="w",
                justify="left",
            )
        ).pack(side="left", fill="x", expand=True)
        self.button(top, "New conversation", self.new).pack(side="right")
        self.button(top, "Use the invoices on Run a cycle", self.load_from_run).pack(
            side="right", padx=PAD
        )
        self.text = Scrolled(
            self,
            wrap="word",
            font=app.base,
            state="disabled",
            relief="flat",
            bg=SURFACE,
            padx=PAD,
            pady=PAD,
        )
        self.text.pack(fill="both", expand=True, pady=PAD)
        lm = 24 * app.char
        self.text.tag_configure(
            "me",
            justify="right",
            lmargin1=lm,
            lmargin2=lm,
            rmargin=PAD,
            background=SELECTED,
            foreground=INK,
            spacing1=PAD,
            spacing3=PAD,
        )
        self.text.tag_configure(
            "bot",
            lmargin1=PAD,
            lmargin2=PAD,
            rmargin=lm // 2,
            foreground=INK,
            spacing1=PAD,
            spacing3=2,
        )
        self.text.tag_configure(
            "badge", lmargin1=PAD, lmargin2=PAD, foreground=MUTED, font=app.small, spacing3=PAD
        )
        self.text.tag_configure(
            "query",
            lmargin1=2 * PAD,
            lmargin2=2 * PAD,
            foreground=PRIMARY,
            font="TkFixedFont",
            spacing3=PAD,
        )
        self.dots = Dots(self, app)
        chips = tk.Frame(self, bg=SURFACE)
        chips.pack(fill="x")
        for q in self.SUGGESTIONS:
            self.button(chips, q, lambda t=q: self.ask(t)).pack(side="left", padx=(0, PAD // 2))
        row = tk.Frame(self, bg=SURFACE)
        row.pack(fill="x", pady=(PAD, 0))
        self.entry = ttk.Entry(row)
        self.entry.pack(side="left", fill="x", expand=True)
        self.entry.bind("<Return>", lambda _e: self.ask(self.entry.get()))
        self.send = self.button(row, "Send", lambda: self.ask(self.entry.get()))
        self.send.pack(side="left", padx=PAD)
        self.use_claude = tk.BooleanVar(value=False)
        self.claude = ttk.Checkbutton(
            row,
            text="Ask Claude: sends the question and the ledger's column names, never a row",
            variable=self.use_claude,
            state="disabled",
        )
        self.claude.pack(side="left")
        self.talk: Any = None
        self._warmed = False
        self.waiting = False
        self.turn = 0
        self._loaded_with: tuple[tuple[Any, ...], dict[str, Any]] | None = None
        # the conversation as it was had -- each message and its answer -- so a theme switch can
        # write it again (D-31)
        self.turns: list[tuple[str, dict[str, Any] | None]] = []

    def keep(self) -> dict[str, Any]:
        return {
            "turns": list(self.turns),
            "talk": self.talk,
            "loaded_with": self._loaded_with,
            "loaded": self.loaded.get(),
            "entry": self.entry.get(),
            "use_claude": self.use_claude.get(),
        }

    def restore(self, kept: dict[str, Any]) -> None:
        super().restore(kept)
        if not kept:
            return
        self.talk, self._loaded_with = kept["talk"], kept["loaded_with"]
        self.loaded.set(kept["loaded"])
        self.entry.insert(0, kept["entry"])
        self.use_claude.set(kept["use_claude"])
        for message, out in kept["turns"]:
            self.turns.append((message, out))
            self._put(message + "\n", "me")
            if out is not None:
                self._render(out, animate=False)

    def on_show(self) -> None:
        self.entry.focus_set()
        if self.waiting:
            self.dots.start("chat.dots")
        if self.app.loaded and not self._warmed:
            # the first time the chat is shown: what its first answer needs, read meanwhile
            self._warmed = True
            model.warm_assistant()

    def refresh(self) -> None:
        def shown(ok: bool | None, e: Exception | None) -> None:
            if ok and e is None:
                self.claude.configure(state="normal")
            else:
                self.claude.configure(
                    text="Ask Claude: not available -- no key is set on this machine"
                )

        self.app.work(model.claude_available, shown)

    def new(self) -> None:
        """A new conversation, over the same invoices if some are loaded."""
        _set_text(self.text, "")
        self.turn = 0
        self.turns = []
        self.talk = None
        if self._loaded_with:
            args, choices = self._loaded_with
            self.app.work(
                lambda: (model.conversation(*args, **choices), (args, choices)), self.loaded_now
            )

    def load_from_run(self) -> None:
        run: RunPlace = self.app.places["run"]  # type: ignore[assignment]
        if run.preview is None:
            self.app.error("no_data")
            return
        store = self.app.store.get().strip()
        source = run.source if run.source else model.save_pasted(run.pasted, store)
        mapping = model.save_mapping(
            run.choices,
            run.preview.columns,
            Path(store).expanduser() / "mappings" / f"{Path(source).stem}.json",
        )
        self.loaded.set("Loading the invoices for the chat...")
        args, choices = (store, source, mapping), run.options()
        self.app.work(
            lambda: (model.conversation(*args, **choices), (args, choices)), self.loaded_now
        )

    def loaded_now(self, out: Any, error: Exception | None) -> None:
        if error is not None or out is None:
            self.loaded.set("")
            self.app.error("chat_load", why=error)
            return
        self.talk, self._loaded_with = out
        self.loaded.set(
            self.talk.source.note() if self.talk.source else "Answering from the project's record."
        )
        self.app.toast("The invoices are loaded for the chat.")

    def ask(self, message: str) -> None:
        message = message.strip()
        if not message or self.waiting:
            return
        self.entry.delete(0, "end")
        self._put(message + "\n", "me")
        self.turns.append((message, None))
        if self.talk is None:
            # with no invoices loaded, the store's last list is still there to be asked about
            self.talk = model.conversation(self.app.store.get().strip() or None)
        self.waiting = True
        self.dots.pack(anchor="w", padx=PAD, before=self.text)
        self.dots.start("chat.dots")
        self.send.configure(state="disabled")
        self.app.work(
            model.chat, self.answered, self.talk, message, use_claude=bool(self.use_claude.get())
        )

    def answered(self, out: dict[str, Any] | None, error: Exception | None) -> None:
        self.app.motion.cancel("chat.dots")
        self.dots.pack_forget()
        self.waiting = False
        self.send.configure(state="normal")
        if error is not None or out is None:
            self.app.error("chat_failed", why=error)
            return
        if self.turns:
            self.turns[-1] = (self.turns[-1][0], out)
        self._render(out)
        if out.get("route"):
            self.app.apply_route(out["route"])
        if out.get("offer") == "load_pasted":
            self.app.toast(
                "Those look like invoice rows: use Paste rows on Run a cycle to load them. Nothing was sent."
            )

    def _render(self, out: dict[str, Any], *, animate: bool = True) -> None:
        """An answer written into the conversation: its text, the part that answered, its sources,
        the query a computation ran, and its bars."""
        self.turn += 1
        bubble = f"bubble{self.turn}"
        self.text.tag_configure(bubble, background=SURFACE if animate else PANEL)
        self._put(out["text"].rstrip() + "\n", ("bot", bubble))
        if animate:
            self.app.motion.run(
                f"chat.bubble.{self.turn}",
                BASE_MS,
                lambda t, b=bubble: self.text.tag_configure(b, background=blend(SURFACE, PANEL, t)),
            )
        badge = f"Answered by {out['part_label']}" + (
            " -- Claude was asked" if out["sent"] else " -- nothing left this machine"
        )
        self._put(badge + "\n", "badge")
        for s in out.get("sources", [])[:6]:
            self._chip(s["name"], lambda p=s["path"]: Path(p).exists() and model.open_path(p))
        if out.get("query"):
            q = f"query{self.turn}"
            self.text.tag_configure(q, elide=True)
            self._chip(
                "Show the query",
                lambda tag=q: self.text.tag_configure(
                    tag, elide=not self.text.tag_cget(tag, "elide")
                ),
            )
            self._put("\n", "badge")
            self._put(
                out["query"] + ("\n" + out["reading"] if out.get("reading") else "") + "\n",
                ("query", q),
            )
        if out.get("table"):
            self.bars(out["table"])

    def bars(self, table: list[list[Any]]) -> ChartCard | None:
        """A computed answer that is a table of labels and values, drawn as bars under it (V-10);
        any other answer stays as it is."""
        card = ChartCard(self.text, self.app, "chat", "V-10", title="The answer, as bars")
        width = min(64 * self.app.char, max(self.text.winfo_width() - 8 * PAD, 40 * self.app.char))
        if card.draw(charts.answer_bars, table, width=width) is None:
            card.destroy()
            return None
        self.text.configure(state="normal")
        self.text.window_create("end", window=card, padx=PAD, pady=PAD // 2)
        self.text.insert("end", "\n")
        self.text.configure(state="disabled")
        self.text.see("end")
        return card

    def _chip(self, text: str, command: Callable[[], Any]) -> None:
        self.text.configure(state="normal")
        b = ttk.Button(self.text, text=text, command=command, cursor="hand2")
        self.text.window_create("end", window=b, padx=2)
        self.text.configure(state="disabled")

    def _put(self, text: str, tags: str | tuple[str, ...]) -> None:
        self.text.configure(state="normal")
        self.text.insert("end", text, tags)
        self.text.configure(state="disabled")
        self.text.see("end")

    def take(self, nav: dict[str, Any]) -> None:
        """A question routed here is put in the box, and Send highlighted: the user sends it."""
        q = nav["slots"].get("question")
        if q:
            self.entry.delete(0, "end")
            self.entry.insert(0, q)
        super().take(nav)


# ---------------------------------------------------------------------- past cycles
class PastPlace(Place):
    """Every sealed cycle (S-6); selecting one shows its cards, as the result shows them."""

    key = "past"
    COLUMNS = [
        ("cycle", "Cycle"),
        ("as_of", "As of"),
        ("export", "Invoices"),
        ("rows", "On the list"),
        ("decision", "Decision"),
        ("sealed_at", "Sealed, local time"),
    ]

    def __init__(self, master: tk.Misc, app: App) -> None:
        super().__init__(master, app)
        self.heading(
            "Past cycles",
            "Every cycle the store has sealed, newest first. A sealed cycle is never rewritten.",
        )
        top = tk.Frame(self, bg=SURFACE)
        top.pack(fill="x")
        ttk.Entry(top, textvariable=app.store).pack(side="left", fill="x", expand=True)
        self.look = self.button(top, "Look", self.refresh)
        self.look.pack(side="left", padx=PAD)
        self.folder_button = self.button(top, "Open the store folder", self._open)
        self.folder_button.pack(side="left")
        self.summary = tk.StringVar()
        _wrapping(
            tk.Label(
                self,
                textvariable=self.summary,
                bg=SURFACE,
                font=app.strong,
                anchor="w",
                justify="left",
            )
        ).pack(fill="x", pady=PAD)
        switch = tk.Frame(self, bg=SURFACE)
        switch.pack(fill="x")
        self.view = tk.StringVar(value="cycles")
        for value, word in (("trend", "The trend"), ("cycles", "The cycles")):
            ttk.Radiobutton(
                switch,
                text=word,
                value=value,
                variable=self.view,
                style="Toolbutton",
                command=self._switch,
            ).pack(side="left", padx=(0, 2))
        # every cycle's own report, on one time axis (V-8)
        self.trend = Scroller(self, app)
        self.trend_grid = ChartGrid(self.trend.inner, app, "past", cols=1)
        self.trend_grid.pack(fill="x")
        self.cycles_part = tk.Frame(self, bg=SURFACE)
        frame, self.cycles = _table(
            self.cycles_part,
            app,
            self.COLUMNS,
            {"cycle": 24, "as_of": 11, "export": 28, "rows": 10, "decision": 14, "sealed_at": 20},
            height=7,
        )
        frame.pack(fill="x", pady=(PAD, 0))
        self.cycles.bind("<<TreeviewSelect>>", lambda _e: self._picked())
        self.cycles.bind("<Return>", lambda _e: self._picked())
        self.card_row = tk.Frame(self.cycles_part, bg=SURFACE)
        self.card_row.pack(fill="x", pady=PAD)
        # the chosen cycle's charts, as its result showed them
        self.chosen = Scroller(self.cycles_part, app)
        self.chosen.pack(fill="both", expand=True)
        self.chosen_grid = ChartGrid(self.chosen.inner, app, "past")
        self.chosen_grid.pack(fill="x")
        self.sealed: list[dict[str, Any]] = []
        self.cards: list[Card] = []
        self.chosen_cycle: str | None = None
        self._again: dict[str, Any] | None = None
        self._switch()

    def keep(self) -> dict[str, Any]:
        return {"view": self.view.get(), "cycle": self.chosen_cycle}

    def restore(self, kept: dict[str, Any]) -> None:
        """The view and the cycle chosen come back once the store is read again."""
        self._again = kept or None
        super().restore(kept)

    def refresh(self) -> None:
        store = self.app.store.get().strip()
        if store:
            self.app.work(model.store_summary, self.shown, store)

    def shown(self, summary: dict[str, Any] | None, error: Exception | None) -> None:
        if error is not None:
            self.summary.set("")
            self.app.error("store_unreadable", why=error)
            _fill(self.cycles, [], char=self.app.char)
            return
        if summary is None:
            self.summary.set("No store in this folder yet. The first cycle run makes one here.")
            self.sealed = []
            _fill(self.cycles, [], char=self.app.char)
            return
        self.summary.set(
            f"{summary['location']} -- {summary['size']}; {summary['cycles']} cycles sealed, {summary['lists_held']} lists held, each kept {summary['retention_days']} days."
        )
        self.sealed = summary["sealed"]
        _fill(
            self.cycles,
            [[str(c[k]) for k, _ in self.COLUMNS] for c in self.sealed],
            char=self.app.char,
        )
        if len(self.sealed) >= 2:
            self.view.set("trend")
            self._switch()
        self.app.work(model.past_reports, self.charted, self.app.store.get().strip())
        again, self._again = self._again, None
        if again:
            if again.get("cycle") and any(c["cycle"] == again["cycle"] for c in self.sealed):
                self._select(again["cycle"])
            self.view.set(again.get("view") or self.view.get())
            self._switch()

    def charted(self, reports: list[dict[str, Any]] | None, error: Exception | None) -> None:
        """The trend: every sealed cycle's own report on one time axis (V-8)."""
        if error is not None:
            return
        self.trend_grid.show(
            [("V-8", charts.cycles, (reports or [],))], animate=self.app.current == "past"
        )

    def _switch(self) -> None:
        """The trend across every cycle, or the cycles one by one: one click apart."""
        trend = self.view.get() == "trend"
        (self.cycles_part if trend else self.trend).pack_forget()
        (self.trend if trend else self.cycles_part).pack(fill="both", expand=True)

    def _picked(self) -> None:
        sel = self.cycles.selection()
        if sel:
            self.show_cards(self.sealed[self.cycles.index(sel[0])]["cycle"])

    def _select(self, cycle_id: str) -> None:
        for item, c in zip(self.cycles.get_children(), self.sealed, strict=False):
            if c["cycle"] == cycle_id:
                self.cycles.selection_set(item)
                self.cycles.see(item)
        self.show_cards(cycle_id)

    def show_cards(self, cycle_id: str) -> None:
        self.chosen_cycle = cycle_id
        for w in self.card_row.winfo_children():
            w.destroy()
        report = model.cycle_report(self.app.store.get().strip(), cycle_id) or {}
        self.cards = []
        for i, card in enumerate(model.summary_cards(report)[:5]):
            c = Card(
                self.card_row,
                self.app,
                label=card["label"],
                value=card["value"],
                note=card["note"],
                share=card["share"],
                width_chars=22,
            )
            c.grid(row=0, column=i, padx=(0, PAD), sticky="nw")
            self.cards.append(c)
        Card.even(self.cards)
        for i, c in enumerate(self.cards):
            c.rise(f"past.card.{i}", delay_ms=i * STAGGER_MS)
        mon = report.get("monitor") or {}
        self.chosen_grid.show(
            [
                ("V-1", charts.edge, (report,)),
                ("V-14", charts.depth_curve, (report,)),
                ("V-2", partial(charts.health, scored=mon.get("n_scored")), (mon.get("checks"),)),
                ("V-5", charts.decision, (report,)),
                ("V-3", charts.largest, (report.get("largest_invoices"),)),
                ("V-7", charts.outcomes, (report,)),
            ]
        )
        self.view.set("cycles")
        self._switch()

    def open_cycle(self, cycle_id: str) -> None:
        """From the home screen's card: this place, that cycle selected and its cards shown."""
        self.app.show("past")
        for item, c in zip(self.cycles.get_children(), self.sealed, strict=False):
            if c["cycle"] == cycle_id:
                self.cycles.selection_set(item)
                self.cycles.see(item)
        self.show_cards(cycle_id)

    def _open(self) -> None:
        p = Path(self.app.store.get().strip()).expanduser()
        if p.exists():
            model.open_path(p)
        else:
            self.app.error("no_folder")

    def take(self, nav: dict[str, Any]) -> None:
        """A folder routed here is filled in; a cycle routed here, by its date, is selected."""
        s = nav["slots"]
        if s.get("folder"):
            self.app.store.set(s["folder"])
        if s.get("cycle"):
            for item, c in zip(self.cycles.get_children(), self.sealed, strict=False):
                if str(c["as_of"]) == s["cycle"]:
                    self.cycles.selection_set(item)
                    self.cycles.see(item)
                    self.show_cards(c["cycle"])
        super().take(nav)


# ---------------------------------------------------------------------- the project
class ProjectPlace(Place):
    """Where the project stands (S-7): the lifecycle as a ribbon of its stages and the steps done
    (V-11); then the steps still open and every document as a card by folder -- or what the
    project found on public ledgers (V-12, V-13)."""

    key = "project"

    def __init__(self, master: tk.Misc, app: App) -> None:
        super().__init__(master, app)
        top = tk.Frame(self, bg=SURFACE)
        top.pack(fill="x")
        self.headline = tk.StringVar(value="Measuring the project...")
        tk.Label(
            top, textvariable=self.headline, font=app.heading, bg=SURFACE, fg=PRIMARY, anchor="w"
        ).pack(side="left", fill="x", expand=True)
        self.measure_button = self.button(top, "Measure again", self.refresh)
        self.measure_button.pack(side="right")
        self.bars = tk.Canvas(
            self, height=int(app.base.metrics("linespace") * 8.8), bg=SURFACE, highlightthickness=0
        )
        self.bars.pack(fill="x", pady=PAD)
        self.bars.bind("<Configure>", lambda e: self._bars_resized(e.width))
        switch = tk.Frame(self, bg=SURFACE)
        switch.pack(fill="x")
        self.view = tk.StringVar(value="steps")
        for value, word in (("steps", "Steps and documents"), ("found", "What it found")):
            ttk.Radiobutton(
                switch,
                text=word,
                value=value,
                variable=self.view,
                style="Toolbutton",
                command=self._switch,
            ).pack(side="left", padx=(0, 2))
        # the public evidence: the ranking on every ledger held, and how a model ages
        self.found = Scroller(self, app)
        self.found_grid = ChartGrid(self.found.inner, app, "project")
        self.found_grid.pack(fill="x")
        self.steps_part = tk.Frame(self, bg=SURFACE)
        tk.Label(
            self.steps_part,
            text="The steps still open, and what each waits on",
            font=app.strong,
            bg=SURFACE,
            anchor="w",
        ).pack(fill="x")
        self.open_steps = Scrolled(
            self.steps_part,
            height=5,
            wrap="word",
            font=app.base,
            state="disabled",
            relief="flat",
            bg=PANEL,
        )
        self.open_steps.pack(fill="x")
        tk.Label(
            self.steps_part,
            text="The documents -- a click, or Enter, opens one",
            font=app.strong,
            bg=SURFACE,
            anchor="w",
        ).pack(fill="x", pady=(PAD, 0))
        holder = tk.Frame(self.steps_part, bg=SURFACE)
        holder.pack(fill="both", expand=True)
        self.grid_canvas = tk.Canvas(holder, bg=SURFACE, highlightthickness=0)
        down = ttk.Scrollbar(holder, orient="vertical", command=self.grid_canvas.yview)
        self.grid_canvas.configure(yscrollcommand=down.set)
        down.pack(side="right", fill="y")
        self.grid_canvas.pack(side="left", fill="both", expand=True)
        self.doc_grid = tk.Frame(self.grid_canvas, bg=SURFACE)
        self.grid_canvas.create_window(0, 0, window=self.doc_grid, anchor="nw")
        self.doc_grid.bind(
            "<Configure>",
            lambda _e: self.grid_canvas.configure(scrollregion=self.grid_canvas.bbox("all")),
        )
        self.docs: list[dict[str, str]] = []
        self.doc_cards: list[Card] = []
        self.stages: list[dict[str, str]] = []
        self.status: dict[str, Any] = {}
        self._bars_width = 0
        self._switch()

    def _switch(self) -> None:
        """The steps and the documents, or what the project found: one click apart."""
        found = self.view.get() == "found"
        (self.steps_part if found else self.found).pack_forget()
        (self.found if found else self.steps_part).pack(fill="both", expand=True)

    def on_show(self) -> None:
        self.draw_bars()

    def refresh(self) -> None:
        self.headline.set("Measuring the project...")
        self.app.work(
            lambda: (model.project_status(), model.documents(), model.public_evidence()),
            self.shown,
        )

    def shown(self, out: Any, error: Exception | None) -> None:
        if error is not None or out is None:
            self.headline.set("")
            self.app.error("unmeasured", why=error)
            return
        status, self.docs, *rest = out
        self.status = status
        evidence = rest[0] if rest else None
        if evidence:
            self.found_grid.show(
                [
                    ("V-12", charts.public_edge, (evidence.get("public_ledgers"),)),
                    ("V-13", charts.ageing, (evidence.get("long_series"), evidence.get("drift"))),
                ],
                animate=False,
            )
        self.headline.set(
            f"{status['steps_done']} of {status['steps']} steps done, measured on {when(status['measured'])}"
        )
        self.stages = status["stages"]
        _set_text(
            self.open_steps,
            "\n".join(f"Step {o['step']} ({o['phase']}): {o['why']}" for o in status["open"])
            or "None: every step is done.",
        )
        for w in self.doc_grid.winfo_children():
            w.destroy()
        self.doc_cards = []
        kinds: dict[str, list[dict[str, str]]] = {}
        for d in self.docs:
            kinds.setdefault(d["kind"], []).append(d)
        r = 0
        for kind, docs in kinds.items():
            tk.Label(
                self.doc_grid, text=kind, font=self.app.strong, bg=SURFACE, fg=MUTED, anchor="w"
            ).grid(row=r, column=0, columnspan=4, sticky="w", pady=(PAD, 2))
            r += 1
            for i, d in enumerate(docs):
                c = Card(
                    self.doc_grid,
                    self.app,
                    label=d["name"],
                    value=d["title"],
                    command=lambda p=d["path"]: model.open_path(p),
                    width_chars=30,
                    figure=False,
                )
                c.grid(row=r + i // 4, column=i % 4, padx=(0, PAD), pady=(0, PAD), sticky="nw")
                self.doc_cards.append(c)
            r += (len(docs) + 3) // 4
        if self.app.current == "project":
            self.draw_bars()

    def _bars_resized(self, width: int) -> None:
        if abs(width - self._bars_width) >= 2 * self.app.char:
            self.draw_bars(animate=False)

    def draw_bars(self, *, animate: bool = True) -> None:
        """The lifecycle as a ribbon of its stages, each status an icon and a word, and the steps
        done, the retired ones marked apart -- drawn by the charts module (V-11)."""
        c = self.bars
        self._bars_width = max(c.winfo_width(), 60 * self.app.char)
        c.configure(width=self._bars_width)
        charts.lifecycle(
            c,
            {**self.status, "stages": self.stages},
            look=self.app.look,
            motion=self.app.motion if animate else None,
            key="project.chart.V-11",
        )

    def take(self, nav: dict[str, Any]) -> None:
        """Measuring again is a move, not a write, so it measures; a document routed here, by its
        short name, is the card given the focus -- opening it is the user's click."""
        a, s = nav["action"], nav["slots"]
        if a == "project.measure":
            self.refresh()
        hit = next(
            (c for c in self.doc_cards if c.label.lower() == s.get("document", "").lower()), None
        )
        if hit is not None:
            hit.focus_set()
            hit.hover(True)
        else:
            super().take(nav)


__all__ = ["App", "CYCLE_STAGES", "MESSAGES", "PLACES", "STATUS", "TEXT_PAIRS", "say"]
