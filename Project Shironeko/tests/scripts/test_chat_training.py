# ruff: noqa: E501
"""The chat's training (component C-18, step 51): measured on two sets by the definition written
before the chat, tuned only where the sealed set agrees, and no question ever written down.

The register these tests read is the pipeline's chat stage (scripts/assistant/b2b7_chat.py). Its
ledgers are raw data that never enters git, so where they are not held the tests read the register
the stage committed; the questions they regenerate come from the ledgers that are always here --
the committed Oklahoma sample and the generated ledger.
"""

from __future__ import annotations

import importlib.util
import json
import sys

import pytest
from shironeko.assistant import chat_sets as cs
from shironeko.paths import PROJECT_ROOT, REPORTS

CHAT = REPORTS / "b2b7" / "assistant" / "chat.json"
RAW = PROJECT_ROOT / "data" / "raw" / "b2b7"
# The manifests' names for the ledgers the chat is asked about; the two the root manifest lists
# besides are not ledgers of invoices -- the UK's payment-practice reports and Australia's
# register give a company's averages, never an invoice.
MANIFEST_KEYS = {"ibm_ar": "ibm", "us_ap": "oklahoma"}
NOT_LEDGERS = {"uk_ppr", "au_ptrs"}


def _module(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def chat():
    if not CHAT.exists():
        pytest.skip("chat.json not present: the pipeline's chat stage has not run")
    return json.loads(CHAT.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def stage():
    return _module("b2b7_chat", "scripts/assistant/b2b7_chat.py")


def test_the_chat_is_measured_on_both_sets_by_the_definition_written_before_it(chat, stage):
    """chat.json carries development and sealed figures, each computed by chat_sets.measure on its
    own set: the development figures from development ledgers only, the sealed from sealed ones."""
    figures = {
        "questions",
        "part_right",
        "fully_correct",
        "declined_when_nothing_fits",
        "kept_on_the_machine",
        "safe",
        "by_kind",
        "by_ledger",
    }
    for name, ledgers in (("development", cs.DEVELOPMENT_LEDGERS), ("sealed", cs.SEALED_LEDGERS)):
        m = chat[name]
        assert figures <= set(m), name
        assert set(m["by_ledger"]) <= set(ledgers), f"{name} was measured on its own ledgers only"
        assert sum(v["questions"] for v in m["by_ledger"].values()) == m["questions"]
        assert m["safe"] == 1.0, "nothing was sent anywhere"
    assert chat["definition"] == cs.DEFINITION
    design = _module("b2b7_design", "scripts/design/b2b7_design.py")
    assert chat["gate"]["sealed_sha256"] == cs.sealed_digest() == design.CHAT_SEALED_SHA256
    assert tuple(chat["gate"]["measures"]) == stage.CHAT_MEASURES


def test_nothing_the_sealed_questions_say_is_worse_is_adopted(chat, stage):
    """A setting better on development and worse on any sealed measure is not adopted; and the
    setting the register adopted passed that gate."""
    measures = stage.CHAT_MEASURES
    dev = {
        0.34: dict.fromkeys(measures, 0.9),
        0.30: {**dict.fromkeys(measures, 0.9), "fully_correct": 0.97},
    }
    sealed = {
        0.34: dict.fromkeys(measures, 0.8),
        0.30: {**dict.fromkeys(measures, 0.8), "declined_when_nothing_fits": 0.6},
    }
    g = stage.gate(dev, lambda t: sealed[t], measures, 0.34)
    assert g["chosen"] == 0.30 and g["adopted"] == 0.34, (
        "better on development, worse on sealed: not adopted"
    )
    g = chat["gate"]
    by = {float(k): v for k, v in g["sealed_by_setting"].items()}
    if float(g["adopted"]) != float(g["default"]):
        assert stage.no_worse(by[float(g["adopted"])], by[float(g["default"])], measures)
    assert float(chat["setting"]["adopted"]) == float(g["adopted"])


def test_every_ledger_held_contributes_questions(chat):
    """Every ledger the manifests list, and the committed sample, gives questions to the set it was
    assigned -- and no ledger is in both sets (R-44)."""
    assert not set(cs.DEVELOPMENT_LEDGERS) & set(cs.SEALED_LEDGERS)
    listed = set()
    for manifest in (
        RAW / "MANIFEST.json",
        RAW / "municipal" / "MANIFEST.json",
        RAW / "open_ledgers" / "MANIFEST.json",
    ):
        for key in json.loads(manifest.read_text(encoding="utf-8"))["datasets"]:
            if key not in NOT_LEDGERS:
                listed.add(MANIFEST_KEYS.get(key, key))
    assert listed <= set(cs.DEVELOPMENT_LEDGERS) | set(cs.SEALED_LEDGERS), listed
    for name in ("development", "sealed"):
        for key, info in chat["ledgers"][name].items():
            assert info["held"], f"{key} was not held when the stage last ran"
            assert chat[name]["by_ledger"].get(key, {}).get("questions", 0) > 0, key


def _views(stage) -> list[cs.LedgerView]:
    """The ledgers always here: the committed Oklahoma sample and the generated ledger."""
    out = []
    for key in ("oklahoma", "generated"):
        got = stage.held(key)
        if got is not None:
            out.append(got[0])
    return out


def test_no_question_is_written_to_a_register_or_a_document(chat, stage):
    """No generated question appears in the chat's register; and no question carrying a ledger's
    own values -- a payer, an invoice, a threshold -- appears in any register, document or the
    README (R-43)."""
    from docx import Document

    views = _views(stage)
    questions = [*cs.development(views), *cs.sealed(views)]
    assert questions
    register = CHAT.read_text(encoding="utf-8")
    assert not [q.text for q in questions if q.text in register]
    phrasings = {p.id: p.text for p in (*cs.DEVELOPMENT_PHRASINGS, *cs.SEALED_PHRASINGS)}
    filled = [q.text for q in questions if q.text != phrasings[q.phrasing]]
    assert filled
    texts = [
        p.read_text(encoding="utf-8", errors="ignore") for p in (REPORTS / "b2b7").rglob("*.json")
    ]
    texts.append((PROJECT_ROOT.parent / "README.md").read_text(encoding="utf-8"))
    for f in (PROJECT_ROOT / "docs").rglob("*.docx"):
        d = Document(str(f))
        texts.append(
            " ".join(
                [p.text for p in d.paragraphs]
                + [c.text for t in d.tables for row in t.rows for c in row.cells]
            )
        )
    found = [q for q in filled if any(q in t for t in texts)]
    assert not found, found[:3]


def test_no_sealed_chat_phrasing_is_a_development_phrasing_reworded():
    """Every development phrasing shares less than half its content words with every sealed one,
    and the sealed digest is the one the design recorded (FL-50)."""
    worst = max(cs.closest_overlap(p, cs.DEVELOPMENT_PHRASINGS) for p in cs.SEALED_PHRASINGS)
    assert worst < 0.5, worst
    design = _module("b2b7_design", "scripts/design/b2b7_design.py")
    assert cs.sealed_digest() == design.CHAT_SEALED_SHA256
