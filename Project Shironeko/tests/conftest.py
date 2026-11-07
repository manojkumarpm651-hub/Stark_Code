"""Shared by every test: the window's theme, pinned (phase E10).

A window opened with its theme left to System follows the machine, and a machine set to dark would
open every window test's window dark. So under test System means light, unless a test says
otherwise: a test of the dark theme asks for Dark by name, and a test of System itself removes
SHIRONEKO_THEME (gui/theme.py). Whatever theme a test leaves the window module in, the next test
starts from light.
"""

from __future__ import annotations

import sys

import pytest


@pytest.fixture(autouse=True)
def _light_unless_asked(monkeypatch):
    monkeypatch.setenv("SHIRONEKO_THEME", "light")
    yield
    app = sys.modules.get("shironeko.gui.app")
    if app is not None and getattr(app, "THEME", "light") != "light":
        app.apply("light")
