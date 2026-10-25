"""The house style's printing rules: a share, a date and a figure, each defined once.

Twenty-five documents print through these. Until 25 October seven generators each had their own
copy of every one of them; the copies went only once every document read the same before and
after. These tests hold the rules themselves -- including the forms the copies used, so nothing
a reader sees differs from what was printed before.
"""

from __future__ import annotations

import random
from datetime import date

import pytest
from docx.enum.text import WD_ALIGN_PARAGRAPH
from shironeko.docstyle import MONTHS, Doc, pct, when
from shironeko.paths import REPORTS


def test_a_share_prints_at_the_precision_asked():
    assert pct(0.489) == "49%"
    assert pct(0.489, 1) == "48.9%"
    assert pct(0.0489, 1, signed=True) == "+4.9%"
    assert pct(-0.0119, 1, signed=True) == "-1.2%"
    assert pct(None) == "n/a"
    assert pct(None, 1, missing="--") == "--"


def test_a_share_prints_as_the_percent_format_the_copies_used():
    """Some copies printed x * 100 with 'f', others the '%' format: the two must agree."""
    rng = random.Random(25)
    for _ in range(2000):
        x = rng.uniform(-1.5, 1.5)
        for d in (0, 1, 2):
            assert pct(x, d) == f"{x:.{d}%}"
            assert pct(x, d, signed=True) == f"{x:+.{d}%}"


def test_a_date_prints_in_english_whatever_the_locale():
    assert when("2026-10-25") == "25 October 2026"
    assert when("2026-09-05", short=True) == "5 Sep 2026"
    for m in range(1, 13):
        iso = date(2026, m, 1).isoformat()
        assert when(iso) == f"1 {MONTHS[m - 1]} 2026"
        assert when(iso, short=True) == f"1 {MONTHS[m - 1][:3]} 2026"
    with pytest.raises(ValueError):
        when("complete")


def test_a_figure_is_centred_over_its_caption_and_one_not_drawn_can_be_left_out(tmp_path):
    drawn = next((REPORTS / "figures" / "b2b7").rglob("*.png"))
    doc = Doc(footer_label="Test")
    before = len(doc.d.paragraphs)
    doc.figure(tmp_path / "not drawn.png", "never shown", skip_missing=True)
    assert len(doc.d.paragraphs) == before, "a figure not drawn is left out when asked"
    doc.figure(drawn, "Figure 1. A caption.")
    picture, caption = doc.d.paragraphs[-2], doc.d.paragraphs[-1]
    assert len(doc.d.inline_shapes) == 1 and picture.alignment == WD_ALIGN_PARAGRAPH.CENTER
    assert caption.text == "Figure 1. A caption." and caption.runs[0].italic
    with pytest.raises(OSError):
        doc.figure(tmp_path / "not drawn.png", "a missing figure fails the build otherwise")
