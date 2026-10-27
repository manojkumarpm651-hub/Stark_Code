"""Feasibility 03 (step 42): the project's RAG pipeline pointed at a real open database.

chatbot.json holds the experiment's results and the verdicts read from them. These tests decide
the verdicts again from the stored results, check the experiment is the seeded one, and check the
register quotes none of the questions it asked -- the record assistant indexes every register,
and questions with their answers in its corpus would answer its own.
"""

from __future__ import annotations

import importlib.util
import json
import sys

import pandas as pd
import pytest
from shironeko.paths import PROJECT_ROOT, REPORTS

STUDY = REPORTS / "b2b7" / "studies" / "chatbot.json"


@pytest.fixture(scope="module")
def mod():
    path = PROJECT_ROOT / "scripts" / "studies" / "b2b7_chatbot.py"
    spec = importlib.util.spec_from_file_location("b2b7_chatbot", path)
    m = importlib.util.module_from_spec(spec)
    sys.modules["b2b7_chatbot"] = m
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def c():
    if not STUDY.exists():
        pytest.skip("chatbot.json has not been generated")
    return json.loads(STUDY.read_text(encoding="utf-8"))


def test_every_verdict_follows_from_the_experiment(mod, c):
    again = {
        d["id"]: d["verdict"]
        for d in mod.dimensions(c["experiment"], c["assistant_on_its_own_record"])
    }
    assert again == {d["id"]: d["verdict"] for d in c["dimensions"]}
    assert c["counts"] == {v: sum(d["verdict"] == v for d in c["dimensions"]) for v in mod.VERDICTS}


def test_the_experiment_is_the_seeded_fifty(c):
    bk = c["experiment"]["by_kind"]
    assert {k: bk[k]["questions"] for k in bk} == {"lookup": 20, "aggregate": 20, "global": 10}
    for k in bk.values():
        assert 0 <= k["correct"] <= k["answered"] <= k["questions"]


def test_the_register_quotes_none_of_the_questions_it_asked(mod, c):
    d = pd.read_parquet(PROJECT_ROOT / mod.FIXTURE)
    text = STUDY.read_text(encoding="utf-8")
    asked = [q["q"] for q in mod.questions(d)]
    assert len(asked) == 50
    assert not [q for q in asked if q in text]
    shapes = [s for v in mod.SHAPES.values() for s, _ in v] + [t for t, _, _ in mod.GLOBAL]
    assert not [s for s in shapes if s in text], "a question's shape is a question too"


def test_sending_rows_is_the_cap_divided_by_a_passage(c):
    r = c["experiment"]["sending_rows_instead"]
    assert (
        r["invoices_that_fit_under_the_cap"]
        == r["context_cap_characters"] // r["mean_characters_per_invoice_passage"]
        or abs(
            r["invoices_that_fit_under_the_cap"]
            - r["context_cap_characters"] / r["mean_characters_per_invoice_passage"]
        )
        < 1
    )
    assert r["agency_questions_whose_rows_fit"] <= r["agency_questions"]
