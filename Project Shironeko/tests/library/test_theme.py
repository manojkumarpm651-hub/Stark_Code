"""The window's colours (phase E10, step 60; Design 08): every colour a role with a value in each
theme, every pair of text and background measured in both, and the theme a choice of Light, Dark or
System means on this machine. Needs no display: the theme is a view of plain values.
"""

from __future__ import annotations

import json
import sys

import pytest
from shironeko.gui import theme
from shironeko.paths import REPORTS

VIZ = REPORTS / "b2b7" / "design" / "viz.json"


def test_every_text_pair_passes_in_both_themes():
    """R-51, C-11: in each theme every pair of text colour and background the window writes in is
    at least 4.5:1; both themes give every role a value; and the themes and their pairs are the
    ones design/viz.json records as measured."""
    assert theme.contrast("#000000", "#FFFFFF") == pytest.approx(21.0, abs=0.01)
    assert theme.contrast("#777777", "#777777") == pytest.approx(1.0)
    assert set(theme.THEMES) == {"light", "dark"}
    assert set(theme.THEMES["dark"]) == set(theme.THEMES["light"])
    roles = set(theme.THEMES["light"])
    for name, tokens in theme.THEMES.items():
        for text, on in theme.TEXT_PAIRS:
            assert {text, on} <= roles
            assert theme.contrast(tokens[text], tokens[on]) >= 4.5, (name, text, on)
    if not VIZ.exists():
        pytest.skip("viz.json has not been generated")
    v = json.loads(VIZ.read_text(encoding="utf-8"))["window_themes"]
    assert v["tokens"] == theme.THEMES
    assert [(p["text"], p["on"]) for p in v["pairs"]] == list(theme.TEXT_PAIRS)
    assert v["every_pair_passes_in_both"] is True


def test_the_system_theme_is_followed_when_asked(monkeypatch):
    """R-51, C-11: resolve('System') is dark when the machine's setting says dark, and light when
    it says light or cannot be read; SHIRONEKO_THEME, when it names a theme, wins over both, and is
    ignored when it names none; Light and Dark mean themselves whatever the machine says."""
    monkeypatch.delenv(theme.ENV, raising=False)
    for said, expected in (("dark", "dark"), ("light", "light"), (None, "light")):
        monkeypatch.setattr(theme, "_windows_setting", lambda said=said: said)
        assert theme.system() == expected
        assert theme.resolve("System") == expected
        assert theme.resolve(None) == expected
        assert theme.resolve("Light") == "light"
        assert theme.resolve("Dark") == "dark"
    monkeypatch.setattr(theme, "_windows_setting", lambda: "dark")
    monkeypatch.setenv(theme.ENV, "light")
    assert theme.resolve("System") == "light"
    assert theme.resolve("Dark") == "dark", "a choice made in the window is the window's"
    monkeypatch.setenv(theme.ENV, "purple")
    assert theme.resolve("System") == "dark"
    assert theme.CHOICES == ("Light", "Dark", "System") and theme.DEFAULT == "System"


@pytest.mark.skipif(sys.platform != "win32", reason="the setting read is Windows's own")
def test_the_machines_setting_is_read_where_windows_keeps_it(monkeypatch):
    """On Windows the setting is AppsUseLightTheme under the user's Personalize key: 1 is light, 0
    dark, and a key that cannot be read leaves the theme light."""
    import winreg

    class Key:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    for value, expected in ((1, "light"), (0, "dark")):
        monkeypatch.setattr(winreg, "OpenKey", lambda *_a, **_k: Key())
        monkeypatch.setattr(winreg, "QueryValueEx", lambda _k, name, v=value: (v, 4))
        assert theme._windows_setting() == expected

    def missing(*_a, **_k):
        raise OSError("no such key")

    monkeypatch.setattr(winreg, "OpenKey", missing)
    assert theme._windows_setting() is None
    monkeypatch.delenv(theme.ENV, raising=False)
    assert theme.system() == "light"
