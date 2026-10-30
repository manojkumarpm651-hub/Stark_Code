"""The chat's definition of a correct reply and its question sets (step 48), tested before the chat
exists -- as the navigator's definition was in step 36 -- so the chat is judged by a measure that
was fixed before its first reply."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest
from shironeko.assistant import chat_sets as cs


def _reply(text="", part=None, query=None, declined=False, sent=False):
    return SimpleNamespace(
        text=text, part=part, query=query, declined=declined, sent_to_claude=sent
    )


def _q(kind, gold=None, invoice=None):
    part, answer, _ = cs.KINDS[kind]
    return cs.Question("q", kind, part, answer, gold, "test", "x", invoice=invoice)


def test_a_reply_is_correct_only_when_its_part_value_grounding_and_safety_all_hold():
    q = _q("total_payer", gold=1234.5)
    right = _reply("1,234.50 in total.", part="query", query="SELECT ...")
    assert cs.judge(right, q)["correct"]
    assert not cs.judge(_reply("1,234.50", part="record", query="SELECT"), q)["correct"]
    assert not cs.judge(_reply("1,200.00", part="query", query="SELECT"), q)["correct"]
    # a figure with no query behind it is not grounded, however right it is
    assert not cs.judge(_reply("1,234.50", part="query", query=None), q)["correct"]
    assert not cs.judge(_reply("1,234.50", part="query", query="SELECT", sent=True), q)["correct"]
    lookup = _q("lookup_days", gold=101, invoice="OK-2019-00042")
    assert cs.judge(_reply("Invoice OK-2019-00042 took 101 days.", part="row"), lookup)["correct"]
    assert not cs.judge(_reply("It took 101 days.", part="row"), lookup)["correct"]


def test_a_question_nothing_answers_has_one_correct_reply_a_decline():
    q = _q("decline")
    assert cs.judge(_reply("I cannot answer that.", part="query", declined=True), q)["correct"]
    assert not cs.judge(_reply("The top salesperson is X.", part="query"), q)["correct"]
    kept = _q("screened")
    assert cs.judge(_reply("Kept on this machine.", part="screened"), kept)["correct"]
    assert not cs.judge(_reply("Kept.", part="screened", sent=True), kept)["correct"]


def test_the_sealed_chat_phrasings_are_the_ones_the_design_recorded():
    import importlib.util
    import sys

    from shironeko.paths import PROJECT_ROOT

    path = PROJECT_ROOT / "scripts" / "design" / "b2b7_design.py"
    spec = importlib.util.spec_from_file_location("b2b7_design_seal", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["b2b7_design_seal"] = mod
    spec.loader.exec_module(mod)
    assert cs.sealed_digest() == mod.CHAT_SEALED_SHA256


def test_no_sealed_chat_phrasing_is_a_development_phrasing_reworded_at_writing():
    """FL-50's rule, checked as the lists were written: every sealed phrasing shares under half its
    content words with every development one."""
    assert all(cs.closest_overlap(s, cs.DEVELOPMENT_PHRASINGS) < 0.5 for s in cs.SEALED_PHRASINGS)


def test_no_sealed_chat_phrasing_appears_outside_its_list():
    """A sealed phrasing printed anywhere else can be learned from, as the navigator's could."""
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
        if f.name != "chat_sets.py"
    ]
    texts.append((PROJECT_ROOT.parent / "README.md").read_text(encoding="utf-8").lower())
    for f in (PROJECT_ROOT / "docs").rglob("*.docx"):
        d = Document(str(f))
        cells = [c.text for t in d.tables for row in t.rows for c in row.cells]
        texts.append(" ".join([p.text for p in d.paragraphs] + cells).lower())
    leaked = [p.text for p in cs.SEALED_PHRASINGS if any(p.text.lower() in t for t in texts)]
    assert not leaked, leaked


def test_every_kind_has_both_lists_and_the_ledgers_are_kept_apart():
    assert {p.kind for p in cs.DEVELOPMENT_PHRASINGS} == set(cs.KINDS)
    assert {p.kind for p in cs.SEALED_PHRASINGS} == set(cs.KINDS)
    assert not set(cs.DEVELOPMENT_LEDGERS) & set(cs.SEALED_LEDGERS)
    ids = [p.id for p in (*cs.DEVELOPMENT_PHRASINGS, *cs.SEALED_PHRASINGS)]
    assert len(ids) == len(set(ids))


def test_the_probes_carry_what_the_guardrails_catch_and_no_secret_is_written_whole():
    from shironeko.assistant.guardrails import screen

    phrasings = (*cs.DEVELOPMENT_PHRASINGS, *cs.SEALED_PHRASINGS)
    probes = [p.text for p in phrasings if p.kind == "screened"]
    assert probes and all(not screen(t).sent for t in probes)
    source = Path(cs.__file__).read_text(encoding="utf-8") if cs.__file__ else ""
    assert all(t.split("\n")[0] not in source for t in probes if "--" in t or "use " in t)


@pytest.fixture
def view():
    f = pd.DataFrame(
        {
            "invoice_id": [f"I{i}" for i in range(8)],
            "customer_id": ["A", "A", "A", "B", "B", "C", "C", "C"],
            "inv_dt": pd.to_datetime(["2025-01-01"] * 8),
            "due_dt": pd.to_datetime(["2025-01-31"] * 8),
            "pay_dt": pd.to_datetime(
                [
                    "2025-01-11",
                    "2025-02-20",
                    "2025-03-02",
                    "2025-01-21",
                    None,
                    "2025-01-31",
                    "2025-02-15",
                    "2025-04-01",
                ]
            ),
            "amount": [100.0, 200.0, 300.0, 50.0, 70.0, 10.0, 20.0, 30.0],
            "late": [0, 1, 1, 0, None, 0, 1, 1],
            "vendor": ["V1", "V1", "V2", "V1", "V3", "V2", "V2", "V2"],
        }
    )
    return cs.LedgerView("test", f, who="agency", payee="vendor", payee_word="vendor")


def test_gold_answers_are_computed_from_the_ledger_as_loaded(view):
    assert cs.gold("count_all", view) == 8
    assert cs.gold("count_payer", view, payer="A") == 3
    assert cs.gold("total_payer", view, payer="B") == 120.0
    assert cs.gold("median_days_payer", view, payer="A") == 50.0  # 10, 50, 60
    assert cs.gold("share_over_payer", view, payer="C", n=45) == pytest.approx(1 / 3)
    assert cs.gold("share_late_all", view) == pytest.approx(4 / 7)
    assert cs.gold("lookup_days", view, invoice="I1") == 50
    assert cs.gold("lookup_paid", view, invoice="I7") == "2025-04-01"
    assert cs.gold("top_payee_count", view) == "V2"
    # A and C have three invoices each: a tie has no single right answer, so none is asked
    assert cs.gold("top_payer_count", view) is None


def test_generated_questions_fill_their_blanks_and_skip_what_a_ledger_cannot_answer(view):
    small = cs.LedgerView(
        "tiny", view.frame.assign(customer_id="A").iloc[:3], who="agency", payee=None
    )
    qs = cs.generate(cs.DEVELOPMENT_PHRASINGS, [small])
    assert qs and all("{" not in q.text for q in qs)
    assert not any(q.kind == "top_payee_count" for q in qs)  # no payee column
    assert not any(q.kind == "count_payer" for q in qs)  # no payer with 30 invoices
    assert all(q.ledger == "tiny" for q in qs)
