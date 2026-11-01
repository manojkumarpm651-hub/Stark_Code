"""The window's motion (R-45, step 50), on a clock the test turns by hand -- no display needed.

Every animation runs on its widget's timer; these tests stand in a fake widget with its own clock,
so what is checked is the motion itself: it eases out and lands exactly on its end, a new one with
the same key replaces the old, stillness draws the end at once, turning motion off lands what is
running, and a widget that is gone ends its animation quietly.
"""

from __future__ import annotations

import tkinter as tk

import pytest
from shironeko.gui import motion
from shironeko.gui.motion import FRAME_MS, LONGEST_MS, Motion, blend, ease_out


class Clock:
    """A widget's timer, turned by hand."""

    def __init__(self) -> None:
        self.now = 0.0
        self.jobs: dict[str, tuple[float, object]] = {}
        self.n = 0

    def after(self, ms: int, fn) -> str:
        self.n += 1
        job = f"after#{self.n}"
        self.jobs[job] = (self.now + ms, fn)
        return job

    def after_cancel(self, job: str) -> None:
        self.jobs.pop(job, None)

    def advance(self, ms: float) -> None:
        end = self.now + ms
        while True:
            due = sorted((t, j) for j, (t, _) in self.jobs.items() if t <= end)
            if not due:
                break
            t, job = due[0]
            self.now = max(self.now, t)
            _, fn = self.jobs.pop(job)
            fn()
        self.now = end


@pytest.fixture
def clock(monkeypatch):
    c = Clock()
    monkeypatch.setattr(Motion, "_now", staticmethod(lambda: c.now))
    monkeypatch.delenv("SHIRONEKO_REDUCED_MOTION", raising=False)
    return c


def test_an_animation_eases_out_and_lands_exactly_on_its_end(clock):
    m, seen = Motion(clock, reduced=False), []
    m.run("a", 200, seen.append)
    clock.advance(400)
    assert seen[-1] == 1.0 and seen == sorted(seen), "it only moves forward, and lands on 1"
    assert 0.0 <= seen[0] < 0.2 and not m.running()
    assert ease_out(0.5) > 0.5, "quick to start, gentle to land"
    assert len(seen) <= 200 / FRAME_MS + 2, "no more frames than the timer allows"
    assert 1000 / FRAME_MS <= 60 and LONGEST_MS <= 420


def test_a_new_animation_with_the_same_key_replaces_the_old(clock):
    m, first, second = Motion(clock, reduced=False), [], []
    m.run("a", 200, first.append)
    clock.advance(50)
    m.run("a", 200, second.append)
    clock.advance(400)
    assert first and first[-1] < 1.0, "the first stopped where it was"
    assert second[-1] == 1.0 and m.running() == []


def test_reduced_motion_draws_the_end_at_once_and_a_loop_its_still_form(clock, monkeypatch):
    m, seen, loop, done = Motion(clock, reduced=True), [], [], []
    m.run("a", 200, seen.append, done=lambda: done.append(True))
    m.loop("b", 900, loop.append)
    assert seen == [1.0] and done == [True] and loop == [None]
    assert not clock.jobs and m.frames == 0
    monkeypatch.setenv("SHIRONEKO_REDUCED_MOTION", "1")
    assert motion.system_reduced_motion() and Motion(clock).reduced


def test_turning_motion_off_lands_every_running_animation(clock):
    m, seen, loop = Motion(clock, reduced=False), [], []
    m.run("a", 400, seen.append)
    m.loop("b", 900, loop.append)
    clock.advance(100)
    assert m.running() and seen[-1] < 1.0 and loop[-1] is not None
    m.set_reduced(True)
    assert seen[-1] == 1.0 and loop[-1] is None, "landed, and the loop drawn still"
    assert not m.running() and not clock.jobs


def test_leaving_a_place_cancels_what_it_started_and_nothing_else(clock):
    m = Motion(clock, reduced=False)
    for key in ("home.card.0", "home.card.0.ring", "sidebar.marker", "run.enter"):
        m.run(key, 300, lambda t: None)
    m.cancel_prefix("home.")
    assert sorted(m.running()) == ["run.enter", "sidebar.marker"]
    assert len(clock.jobs) == 2


def test_an_animation_whose_widget_is_gone_ends_quietly(clock):
    m = Motion(clock, reduced=False)

    def gone(_t):
        raise tk.TclError('invalid command name ".!card"')

    m.run("a", 200, gone)
    m.loop("b", 900, gone)
    clock.advance(100)
    assert not m.running() and not clock.jobs


def test_a_colour_blends_from_one_end_to_the_other():
    assert blend("#1F3864", "#E3EAF6", 0.0) == "#1f3864"
    assert blend("#1F3864", "#E3EAF6", 1.0) == "#e3eaf6"
    assert blend("#000000", "#FFFFFF", 0.5) == "#808080"
