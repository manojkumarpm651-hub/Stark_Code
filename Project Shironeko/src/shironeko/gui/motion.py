"""The window's motion (R-45, D-25): shapes and colours over time, on the window's own timer.

Every animation is a function of one number, t, running from 0 to 1 over its duration, eased so it
starts quickly and lands gently. Three rules from the design hold it:

    no figure moves      a number on screen is the model's from its first frame (FL-35, FL-55);
                         only positions, sizes, arcs and colours change
    nothing waits        an animation never holds a click: a new one with the same key replaces
                         it, and leaving a place cancels every animation it started (FL-54)
    reduced motion       the system's request for stillness, or the window's own switch: every
                         animation draws its last frame at once, and a loop draws its still form

Nothing here knows what a ledger is: this module is part of the views.
"""

from __future__ import annotations

import contextlib
import os
import sys
import time
import tkinter as tk
from collections.abc import Callable
from typing import Any

FRAME_MS = 17  # at most 60 frames a second (FL-54): 16 ms would allow 62.5
FAST_MS = 120  # hover, the sidebar's marker
BASE_MS = 180  # a place changing, a message sliding in
SLOW_MS = 260  # a card rising
FILL_MS = 420  # a ring filling, a bar growing: the longest
STAGGER_MS = 60  # between one card and the next
LONGEST_MS = FILL_MS


def ease_out(t: float) -> float:
    """Quick to start, gentle to land: ease-out cubic."""
    t = min(max(t, 0.0), 1.0)
    return 1 - (1 - t) ** 3


def blend(a: str, b: str, t: float) -> str:
    """A colour part-way from a to b, both written #RRGGBB."""
    t = min(max(t, 0.0), 1.0)
    x = [int(a[i : i + 2], 16) for i in (1, 3, 5)]
    y = [int(b[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(p + (q - p) * t):02x}" for p, q in zip(x, y, strict=True))


def system_reduced_motion() -> bool:
    """Whether the system asks for stillness: Windows' 'Show animations in Windows' turned off, or
    SHIRONEKO_REDUCED_MOTION set in the environment to anything but 0."""
    if os.environ.get("SHIRONEKO_REDUCED_MOTION", "").strip() not in ("", "0"):
        return True
    if sys.platform.startswith("win"):
        try:
            import ctypes

            enabled = ctypes.c_int(1)
            spi_getclientareaanimation = 0x1042
            if ctypes.windll.user32.SystemParametersInfoW(
                spi_getclientareaanimation, 0, ctypes.byref(enabled), 0
            ):
                return not bool(enabled.value)
        except (AttributeError, OSError):
            return False
    return False


class Motion:
    """Every running animation, by key, on one widget's timer."""

    def __init__(self, widget: Any, *, reduced: bool | None = None) -> None:
        self.widget = widget
        self.reduced = system_reduced_motion() if reduced is None else reduced
        self._jobs: dict[str, str] = {}
        # what each running animation would draw last, so stilling it can land it there
        self._ends: dict[str, Callable[[], None]] = {}
        self.frames = 0  # frames drawn: the tests count them

    # ---------------------------------------------------------------- one animation
    def run(
        self,
        key: str,
        duration_ms: int,
        step: Callable[[float], None],
        *,
        delay_ms: int = 0,
        done: Callable[[], None] | None = None,
    ) -> None:
        """Animate ``step(t)`` from t=0 to t=1, eased; with reduced motion, step(1) at once."""
        self.cancel(key)

        def land() -> None:
            try:
                step(1.0)
            except tk.TclError:  # its widget is gone: there is nothing left to land
                return
            if done:
                done()

        if self.reduced or duration_ms <= 0:
            land()
            return
        start: list[float | None] = [None]

        def frame() -> None:
            now = self._now()
            if start[0] is None:
                start[0] = now
            t = (now - start[0]) / duration_ms
            self.frames += 1
            if t >= 1.0:
                self._jobs.pop(key, None)
                self._ends.pop(key, None)
                land()
                return
            if not self._draw(key, step, ease_out(t)):
                return
            self._jobs[key] = self.widget.after(FRAME_MS, frame)

        self._ends[key] = land
        self._jobs[key] = self.widget.after(max(delay_ms, 0), frame)

    def loop(self, key: str, period_ms: int, step: Callable[[float | None], None]) -> None:
        """A loop -- a shimmer, a pulse, thinking dots -- until cancelled. With reduced motion its
        still form: step(None) once."""
        self.cancel(key)
        if self.reduced:
            step(None)
            return
        start = self._now()

        def frame() -> None:
            self.frames += 1
            if not self._draw(key, step, ((self._now() - start) % period_ms) / period_ms):
                return
            self._jobs[key] = self.widget.after(FRAME_MS * 2, frame)

        self._ends[key] = lambda: self._draw(key, step, None)
        self._jobs[key] = self.widget.after(0, frame)

    def _draw(self, key: str, step: Callable[[Any], None], t: float | None) -> bool:
        """One frame. A widget destroyed since its animation began ends the animation with it."""
        try:
            step(t)
        except tk.TclError:
            self._jobs.pop(key, None)
            self._ends.pop(key, None)
            return False
        return True

    # ---------------------------------------------------------------- stopping
    def cancel(self, key: str) -> None:
        """Stop an animation where it is. A loop stopped this way leaves its last frame."""
        self._ends.pop(key, None)
        job = self._jobs.pop(key, None)
        if job is not None:
            # a job that already ran, or a window already gone
            with contextlib.suppress(Exception):
                self.widget.after_cancel(job)

    def finish(self, key: str) -> None:
        """End an animation at once where it would land: its last frame, or a loop's still form."""
        end = self._ends.get(key)
        self.cancel(key)
        if end is not None:
            end()

    def cancel_prefix(self, prefix: str) -> None:
        """Every animation a place started: called when the place is left (FL-54)."""
        for key in [k for k in self._jobs if k.startswith(prefix)]:
            self.cancel(key)

    def running(self, prefix: str = "") -> list[str]:
        return [k for k in self._jobs if k.startswith(prefix)]

    def set_reduced(self, reduced: bool) -> None:
        """The window's Motion switch. Turning motion off lands every animation where it would end,
        and draws every loop's still form."""
        self.reduced = reduced
        if reduced:
            for key in list(self._jobs):
                self.finish(key)

    @staticmethod
    def _now() -> float:
        return time.monotonic() * 1000.0


__all__ = [
    "BASE_MS",
    "FAST_MS",
    "FILL_MS",
    "FRAME_MS",
    "LONGEST_MS",
    "SLOW_MS",
    "STAGGER_MS",
    "Motion",
    "blend",
    "ease_out",
    "system_reduced_motion",
]
