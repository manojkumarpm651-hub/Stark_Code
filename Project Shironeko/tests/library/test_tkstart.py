"""Starting Tk for the window's tests (tests/library/tkstart.py): a test skips only when there is
no display, and a Tk that fails to start with one is tried again -- and never passes as a skip.
Needs no display: every start here is a stand-in that raises what Tk raises."""

from __future__ import annotations

import pytest

from . import tkstart

tk = pytest.importorskip("tkinter")


def _raising(message: str):
    def make():
        raise tk.TclError(message)

    return make


def test_a_flaky_tk_start_is_tried_again_and_never_passes_as_no_display(monkeypatch):
    monkeypatch.setattr(tkstart, "PAUSES", (0, 0, 0))
    tries: list[int] = []

    def flaky():
        tries.append(1)
        if len(tries) < 3:
            raise tk.TclError(
                "Can't find a usable init.tcl in the following directories: {C:/Python/tcl/tcl8.6}"
            )
        return "the window"

    with pytest.warns(
        UserWarning, match="Tk did not start, trying again: Can't find a usable init.tcl"
    ):
        started = tkstart.start(flaky)
    assert started == "the window" and len(tries) == 3, "started on its third try, and said so"
    with pytest.raises(pytest.skip.Exception, match="no display to open a window on"):
        tkstart.start(_raising("no display name and no $DISPLAY environment variable"))
    with pytest.raises(pytest.skip.Exception, match="no display to open a window on"):
        tkstart.start(_raising('couldn\'t connect to display ":0"'))
    with (
        pytest.warns(UserWarning),
        pytest.raises(pytest.fail.Exception, match="did not start in 4 tries, with a display"),
    ):
        tkstart.start(_raising("Can't find a usable tk.tcl in the following directories: {}"))
