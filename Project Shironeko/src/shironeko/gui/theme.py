"""The window's colours (component C-11, phase D6): every colour a role, with a value in each theme.

A role is what a colour is for -- text, a heading, a card, the sidebar, a fill and the text on it --
and each theme gives every role its value. The light theme's values are the window's as it was
built; the dark theme's were chosen for a dark surface and measured there, not inverted (Design
08). Every pair of text and background the window writes in is listed, and passes 4.5 to 1 in both
themes (R-51); design/viz.json records the same values, measured, and a test holds the two equal.

The light window's navy was both its headings' colour and its sidebar's fill. No dark value can be
both -- a fill dark enough to be a sidebar is too dark to read as text -- so the sidebar and the
fills have roles of their own, each with the text that sits on it.

A choice of Light, Dark or System: System follows the machine's own setting -- on Windows, whether
apps use the light theme -- and is light where that cannot be read. SHIRONEKO_THEME, set to light
or dark, stands in for the machine's setting, so a test never depends on the machine it runs on.

A view: it imports nothing of the logic, and nothing of Tk.
"""

from __future__ import annotations

import os
import sys

THEMES: dict[str, dict[str, str]] = {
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
# Every pair of text and background the window writes in, by role (FL-33).
TEXT_PAIRS: tuple[tuple[str, str], ...] = (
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
)
CHOICES = ("Light", "Dark", "System")
DEFAULT = "System"
ENV = "SHIRONEKO_THEME"
# Where Windows keeps whether apps use the light theme: 1 light, 0 dark.
PERSONALIZE = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"


def contrast(a: str, b: str) -> float:
    """WCAG 2 contrast of two colours, from 1 to 21."""

    def luminance(h: str) -> float:
        def channel(v: int) -> float:
            c = v / 255
            return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

        r, g, b = (channel(int(h[i : i + 2], 16)) for i in (1, 3, 5))
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _windows_setting() -> str | None:
    """'light' or 'dark' as Windows says apps should be, or None where it cannot be read."""
    if sys.platform != "win32":
        return None
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, PERSONALIZE) as k:
            value, _kind = winreg.QueryValueEx(k, "AppsUseLightTheme")
    except (ImportError, OSError):
        return None
    return "light" if value else "dark"


def system() -> str:
    """The machine's own theme: SHIRONEKO_THEME when it names one, else the machine's setting,
    else light."""
    forced = os.environ.get(ENV, "").strip().lower()
    if forced in THEMES:
        return forced
    return _windows_setting() or "light"


def resolve(choice: str | None) -> str:
    """The theme a choice means on this machine: Light and Dark mean themselves; System, or a choice
    this window does not know, means the machine's own."""
    word = (choice or "").strip().lower()
    return word if word in THEMES else system()


__all__ = ["CHOICES", "DEFAULT", "ENV", "THEMES", "TEXT_PAIRS", "contrast", "resolve", "system"]
