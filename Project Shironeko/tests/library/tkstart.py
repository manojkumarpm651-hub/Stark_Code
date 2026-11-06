"""Starting Tk for the window's tests: no display skips; a start that fails with a display is tried
again, and if it never starts the test fails saying why.

Two different things raise TclError when a test opens a window. With no display at all -- CI's
Linux runner -- there is nothing to test on, and the test is skipped, saying so. With a display,
Tcl has sometimes failed to read its own library on this project's Windows machine -- "Can't find a
usable init.tcl", about a file that is there -- while the next start in the same run succeeded.
Both were once reported as "no display", so a window test that never ran passed as a skip it had
not earned. Now only the first is a skip: the second is started again after a pause, and a Tk that
will not start at all fails the test, with Tk's own words.
"""

from __future__ import annotations

import time
import warnings
from collections.abc import Callable

import pytest

# What Tk says when there is no display to open a window on: the one honest reason to skip.
NO_DISPLAY = ("no display name", "couldn't connect to display", "$DISPLAY")
PAUSES = (0.25, 0.5, 1.0)  # seconds before each try after the first


def start[T](make: Callable[[], T]) -> T:
    """``make()`` -- the window, or a bare Tk -- started; or the test skipped, with no display, or
    failed, when Tk would not start in every try."""
    import tkinter as tk

    for pause in (*PAUSES, None):
        try:
            return make()
        except tk.TclError as e:
            said = str(e).strip().splitlines()[0] if str(e).strip() else repr(e)
            if any(words in str(e) for words in NO_DISPLAY):
                pytest.skip(f"no display to open a window on: {said}")
            if pause is None:
                pytest.fail(f"Tk did not start in {len(PAUSES) + 1} tries, with a display: {said}")
            # a start that failed and is tried again is said, never silent: the warnings summary
            warnings.warn(f"Tk did not start, trying again: {said}", stacklevel=2)
            time.sleep(pause)
    raise AssertionError("unreachable: the last try returns, skips or fails")
