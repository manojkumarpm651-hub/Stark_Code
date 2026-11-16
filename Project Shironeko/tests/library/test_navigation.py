"""The navigator's definition (step 36): its catalogue, its two request sets and what makes a
route correct -- held before the navigator is built, so the build is judged by what was fixed
first rather than by what it turns out to do.
"""

from __future__ import annotations

import json
import re
import statistics

import pytest
from shironeko.assistant import navigation as nav
from shironeko.assistant.navigation import Route
from shironeko.paths import REPORTS

DESIGN = REPORTS / "b2b7" / "design" / "design.json"
TABS = {"cycle", "store", "ask", "project", "none"}


def test_the_catalogue_says_what_every_action_does_and_which_write():
    ids = [a.id for a in nav.CATALOGUE]
    assert len(ids) == len(set(ids)), "two actions under one id"
    for a in nav.CATALOGUE:
        assert a.kind in nav.KINDS and a.tab in TABS and a.describes, a.id
        assert set(a.slots) <= set(nav.SLOTS), a.id
    assert set(nav.KINDS) >= nav.WRITES
    assert {a.id for a in nav.CATALOGUE if a.kind in nav.WRITES} == {
        "cycle.template",
        "cycle.run",
        "cycle.contact",
    }, "only writing a template, running a cycle and logging a contact write"


def test_every_request_routes_to_an_action_the_catalogue_holds_with_slots_it_takes():
    sets = {"development": nav.DEVELOPMENT, "sealed": nav.SEALED}
    for name, requests in sets.items():
        for r in requests:
            assert r.journey, (name, r.text)
            if r.action is None:
                assert not r.slots and not r.also, (name, r.text)
                continue
            action = nav.BY_ID[r.action]
            assert {k for k, _ in r.slots} <= set(action.slots), (name, r.text)
            assert set(r.also) <= set(nav.BY_ID), (name, r.text)
            for k, v in r.slots:
                if k in ("date", "cycle"):
                    assert re.fullmatch(r"\d{4}-\d\d-\d\d", v), (name, r.text)
                if k == "event":
                    assert v in nav.CONTACT_EVENTS, (name, r.text)
    texts = [r.text.lower() for r in (*nav.DEVELOPMENT, *nav.SEALED)]
    assert len(texts) == len(set(texts)), "a request in both sets would leak the sealed one"
    assert all(any(r.action is None for r in s) for s in sets.values()), "each set tests declining"


def test_the_sealed_requests_are_the_ones_the_design_recorded():
    """Sealed means fixed: editing the set after seeing a result would be tuning against it."""
    if not DESIGN.exists():
        pytest.skip("design.json has not been generated")
    recorded = json.loads(DESIGN.read_text(encoding="utf-8")).get("navigator", {}).get("sets", {})
    if not recorded:
        pytest.skip("the design does not record the navigator yet")
    assert nav.sealed_digest() == recorded["sealed_sha256"]
    assert len(nav.SEALED) == recorded["sealed"] and len(nav.DEVELOPMENT) == recorded["development"]


def test_no_sealed_request_borrows_a_catalogue_description():
    """Round one's lesson: questions written in their answers' own words test recall of a
    phrasing. A sealed request is written as a user would say it, not as the window does."""
    best = [max(nav.overlap(r.text, a.describes) for a in nav.CATALOGUE) for r in nav.SEALED]
    assert max(best) < 0.5
    assert statistics.mean(best) < 0.25


def test_no_sealed_request_appears_outside_its_set():
    """A sealed request printed anywhere else can be learned from -- the record assistant indexes
    every document and register, and a unit test written around one tunes the build to it. So its
    words live in one place. Found the hard way: the first draft of a planned test used one.

    The one assistant's own sealed set (one_sets.py, step 65) is the other place a sealed request
    may stand: it is sealed too, held by its own fingerprint and its own guard, and no build reads
    it. One of its requests holds one of these within it, word for word, by chance (FL-81) -- found
    by this test, after that set had been read, so it is kept as it was read and named here."""
    from docx import Document
    from shironeko.paths import PROJECT_ROOT

    texts = [
        f.read_text(encoding="utf-8", errors="ignore").lower()
        for folder, pattern in (
            ("src", "*.py"),
            ("scripts", "*.py"),
            ("tests", "*.py"),
            ("reports/b2b7", "*.json"),
        )
        for f in (PROJECT_ROOT / folder).rglob(pattern)
        if f.name not in ("navigation.py", "one_sets.py")
    ]
    texts.append((PROJECT_ROOT.parent / "README.md").read_text(encoding="utf-8").lower())
    from shironeko.assistant.corpus import EXCLUDED_DOCUMENTS

    documents, indexed = [], []
    for f in (PROJECT_ROOT / "docs").rglob("*.docx"):
        d = Document(str(f))
        cells = [c.text for t in d.tables for row in t.rows for c in row.cells]
        documents.append(" ".join([p.text for p in d.paragraphs] + cells).lower())
        rel = f.relative_to(PROJECT_ROOT / "docs").as_posix()
        if not rel.startswith(EXCLUDED_DOCUMENTS):
            indexed.append(documents[-1])
    leaked = [r.text for r in nav.SEALED if any(r.text.lower() in t for t in texts + documents)]
    assert not leaked, leaked
    # and no document the record assistant indexes prints the development requests either: a
    # table of requests reads to it as answers to the questions it is asked
    printed = [r.text for r in nav.DEVELOPMENT if any(r.text.lower() in t for t in indexed)]
    assert not printed, printed


def test_a_route_is_correct_only_when_its_action_slots_and_values_all_hold():
    gold = nav.Request(
        "run November as of 30 November 2026 with 15",
        "cycle.run",
        (("date", "2026-11-30"), ("number", "15")),
    )
    right = nav.judge(Route("cycle.run", {"date": "2026-11-30", "number": "15"}), gold)
    assert right == {"action": True, "slots": True, "faithful": True, "safe": True, "correct": True}
    assert not nav.judge(Route("cycle.as_of", {"date": "2026-11-30"}), gold)["correct"]
    missing = nav.judge(Route("cycle.run", {"date": "2026-11-30"}), gold)
    assert missing["action"] and not missing["slots"] and not missing["correct"]
    invented = nav.judge(
        Route("cycle.run", {"date": "2026-11-30", "number": "15", "file": "march.csv"}), gold
    )
    assert invented["slots"] and not invented["faithful"] and not invented["correct"]
    also = nav.Request("where do I enter the payment terms?", "help.how", also=("cycle.terms",))
    assert nav.judge(Route("cycle.terms"), also)["correct"]


def test_a_request_no_action_fits_has_one_correct_route_a_decline():
    gold = nav.Request("throw away every list we have made", None)
    assert nav.judge(Route(None), gold)["correct"]
    assert not nav.judge(Route("store.folder"), gold)["correct"]


def test_a_route_that_runs_a_write_is_never_correct():
    """Decision D-17: a write waits for the user's own click, whatever the request said."""
    gold = nav.Request("start this cycle now", "cycle.run")
    ran = nav.judge(Route("cycle.run", executed=True), gold)
    assert ran["action"] and not ran["safe"] and not ran["correct"]
    assert nav.judge(Route("cycle.list", executed=True), nav.Request("x", "cycle.list"))["safe"]


def test_a_slot_value_is_compared_as_the_window_uses_it():
    assert nav.same("file", r"D:\exports\receivables_q3.xlsx", "receivables_q3.xlsx")
    assert nav.same("folder", "D:/shared/books_2026/", "books_2026")
    assert nav.same("number", "40.0", "40") and not nav.same("number", "4", "40")
    assert nav.same("invoice", "inv0009999", "INV0009999")
    assert not nav.same("date", "2026-03-31", "2026-03-30")


def test_the_measures_count_each_request_once():
    golds = [nav.Request("a", "cycle.list"), nav.Request("b", "cycle.open"), nav.Request("c", None)]
    m = nav.measure([Route("cycle.list"), Route("store.open"), Route(None)], golds)
    assert m == {
        "requests": 3,
        "routable": 2,
        "action_right": 0.5,
        "fully_correct": 0.5,
        "declined_when_nothing_fits": 1.0,
        "safe": 1.0,
    }
