"""Design 05's register holds: the logic the window calls is the logic that was fingerprinted,
every module of the package is accounted for, every screen calls only what the window's model has
or plans, every text pair passes contrast, and the chat's routes name parts the design has.

The first test is the owner's condition for the friendlier window -- 'without changing the logic'
-- made a check that runs on every push. It compares each logic module with the fingerprint typed
in scripts/design/b2b7_ui.py, never with one the register computed, so regenerating the register
cannot make it pass.
"""

from __future__ import annotations

import ast
import importlib
import importlib.util
import json
import sys

import pytest
from shironeko.paths import PROJECT_ROOT, REPORTS

UI = REPORTS / "b2b7" / "design" / "ui.json"
DESIGN = REPORTS / "b2b7" / "design" / "design.json"


@pytest.fixture(scope="module")
def mod():
    """Import scripts/design/b2b7_ui.py by path; it is a script, not a package module."""
    path = PROJECT_ROOT / "scripts" / "design" / "b2b7_ui.py"
    spec = importlib.util.spec_from_file_location("b2b7_ui", path)
    m = importlib.util.module_from_spec(spec)
    sys.modules["b2b7_ui"] = m
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def u():
    if not UI.exists():
        pytest.skip("ui.json has not been generated")
    return json.loads(UI.read_text(encoding="utf-8"))


def test_no_logic_module_has_changed_since_it_was_fingerprinted(mod):
    """R-38."""
    changed = [p for p, h in mod.FROZEN.items() if mod.fingerprint(p) != h]
    assert not changed, (
        f"{changed} changed since {mod.FINGERPRINTED}. The window's design promised to change no "
        "logic: if the change is meant, update the fingerprint in scripts/design/b2b7_ui.py and "
        "record why beside it."
    )


def test_the_fingerprint_catches_an_edit_and_not_a_line_ending(mod, tmp_path, monkeypatch):
    """The check is only worth something if it fails on an edit -- and only on an edit: a
    checkout on Windows writes the same file with other line endings."""
    monkeypatch.setattr(mod, "PROJECT_ROOT", tmp_path)
    (tmp_path / "a.py").write_bytes(b"late = days_late > 0\nflag = 1\n")
    (tmp_path / "b.py").write_bytes(b"late = days_late > 0\r\nflag = 1\r\n")
    (tmp_path / "c.py").write_bytes(b"late = days_late >= 0\nflag = 1\n")
    assert mod.fingerprint("a.py") == mod.fingerprint("b.py")
    assert mod.fingerprint("a.py") != mod.fingerprint("c.py")


def test_every_module_is_frozen_planned_new_or_holds_no_logic(mod, u):
    """A module in none of the four groups is one the contract forgot; one in two is one it
    contradicts."""
    package = {
        str(f.relative_to(PROJECT_ROOT)).replace("\\", "/")
        for f in (PROJECT_ROOT / "src" / "shironeko").rglob("*.py")
    }
    groups = [set(mod.FROZEN), set(mod.PLANNED_TO_CHANGE), set(mod.NEW_FILES), set(mod.NOT_LOGIC)]
    every = set().union(*groups)
    assert sum(len(g) for g in groups) == len(every), "a module is in two groups"
    assert package <= every, sorted(package - every)
    assert all((PROJECT_ROOT / p).exists() for g in groups[:2] + groups[3:] for p in g)
    assert u["contract"]["every_module_is_classified"] is True


def test_every_screen_calls_only_what_the_model_has_or_plans(mod, u):
    """R-38: a screen reaches the logic only through the window's model -- a function it has
    today, or one the build adds as a wrapper over logic that exists."""
    tree = ast.parse((PROJECT_ROOT / "src/shironeko/gui/model.py").read_text(encoding="utf-8"))
    defined = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
    calls = {c.split(" ")[0] for s in mod.SCREENS for c in s["calls"]}
    unknown = calls - defined - set(mod.NEW_MODEL_FUNCTIONS)
    assert not unknown, unknown
    # Before the build none of the planned functions existed; the build (step 50) adds them
    # together, so the model holds none of them or all of them -- never a screen calling a function
    # half the build has written.
    built = set(mod.NEW_MODEL_FUNCTIONS) & defined
    assert built in (set(), set(mod.NEW_MODEL_FUNCTIONS)), sorted(
        set(mod.NEW_MODEL_FUNCTIONS) - built
    )
    assert u["model_functions"]["every_call_resolves"] is True


def test_every_function_a_new_model_function_wraps_exists(mod):
    """Each new model function names the logic it calls. A name in a file the build adds is
    checked once that file exists; every other name must import today."""
    assert set(mod.WRAPS) == set(mod.NEW_MODEL_FUNCTIONS)
    new_modules = {
        p.removeprefix("src/").removesuffix(".py").replace("/", ".") for p in mod.NEW_FILES
    }
    for fn, names in mod.WRAPS.items():
        for name in names:
            module, _, attr = name.rpartition(".")
            if module in new_modules and not importlib.util.find_spec(module):
                continue
            assert hasattr(importlib.import_module(module), attr), f"{fn} wraps {name}"


def test_every_text_pair_passes_contrast(mod, u):
    """R-37. The contrast function first, on pairs whose ratio is known."""
    assert mod.contrast("#000000", "#FFFFFF") == pytest.approx(21.0, abs=0.01)
    assert mod.contrast("#FFFFFF", "#FFFFFF") == pytest.approx(1.0, abs=0.01)
    colours = mod.TOKENS["colours"]
    for f, b in mod.TOKENS["text_on"]:
        assert mod.contrast(colours[f], colours[b]) >= 4.5, (f, b)
    assert u["tokens"]["every_text_pair_passes"] is True


def test_every_place_in_the_sidebar_has_its_own_key_and_screen(mod):
    screens = {s["id"] for s in mod.SCREENS}
    keys = [k for _n, _i, k, _s in mod.NAVIGATION]
    assert len(set(keys)) == len(keys)
    assert all(s in screens for *_rest, s in mod.NAVIGATION)


def test_every_route_names_a_part_the_design_has(mod):
    """The router's rules, in order: the guardrails first, the record assistant last, and every
    part between them one the design specifies."""
    if not DESIGN.exists():
        pytest.skip("design.json has not been generated")
    components = {c["id"] for c in json.loads(DESIGN.read_text(encoding="utf-8"))["components"]}
    assert [r["order"] for r in mod.ROUTES] == list(range(1, len(mod.ROUTES) + 1))
    assert mod.ROUTES[0]["tool"] == "guardrails"
    assert mod.ROUTES[-1]["tool"].startswith("C-12")
    for r in mod.ROUTES[1:-1]:
        part = r["tool"].split(" ")[0]
        assert part in components or r["tool"] == "work list", r["tool"]


def test_the_share_late_is_the_ledgers_own_flag(mod):
    """FL-36: the first draft of this template counted invoices paid later than terms plus a grace
    period -- the trial's endpoint, not the cycle's label."""
    share = dict(mod.QUERY_TEMPLATES)["share late"]
    assert "late flag" in share and "grace" not in share


def test_the_wireframes_exist(u):
    for name, path in u["wireframes"].items():
        assert (PROJECT_ROOT / path).exists(), name
