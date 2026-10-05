"""Tests for the run ledger (Roadmap 02 phase A5, step 10).

The ledger exists to answer one question the project could not answer before: what has a number
done across runs. So the tests are about whether it can still answer that after the things that
usually break such a file -- a malformed line, a metric that is not a number, a record written
from a dirty tree.
"""

from __future__ import annotations

import json

from shironeko.runs import changed, enabled, history, record, summary, trend


def test_a_record_carries_the_commit_it_ran_at(tmp_path):
    """A metric whose code is not in the history is a metric with no provenance, and the ledger
    has to say so rather than implying one."""
    p = tmp_path / "runs.jsonl"
    rec = record("demo", {"auc": 0.811}, path=p)
    assert {"at", "stage", "commit", "dirty", "python", "metrics"} <= set(rec)
    assert isinstance(rec["dirty"], bool)
    assert rec["metrics"]["auc"] == 0.811


def test_it_appends_and_never_rewrites(tmp_path):
    p = tmp_path / "runs.jsonl"
    for i in range(3):
        record("demo", {"auc": 0.80 + i / 100}, path=p)
    lines = p.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 3
    assert [json.loads(x)["metrics"]["auc"] for x in lines] == [0.80, 0.81, 0.82]


def test_only_scalars_are_kept(tmp_path):
    """A ledger line that carries a whole report is a report. The reports already exist."""
    p = tmp_path / "runs.jsonl"
    rec = record(
        "demo",
        {
            "auc": 0.8,
            "folds": [1, 2, 3],
            "nested": {"a": 1},
            "note": "fine",
            "flag": True,
            "none": None,
        },
        path=p,
    )
    assert set(rec["metrics"]) == {"auc", "note", "flag", "none"}


def test_a_long_string_is_dropped_rather_than_truncated(tmp_path):
    p = tmp_path / "runs.jsonl"
    rec = record("demo", {"short": "ok", "long": "x" * 200}, path=p)
    assert "short" in rec["metrics"] and "long" not in rec["metrics"]


def test_history_survives_a_malformed_line(tmp_path):
    """Append-only files get truncated writes. One bad line must not lose the other ninety-nine."""
    p = tmp_path / "runs.jsonl"
    record("demo", {"auc": 0.81}, path=p)
    with p.open("a", encoding="utf-8") as fh:
        fh.write('{"stage": "demo", "metrics": {"auc": 0.8\n')  # truncated mid-write
    record("demo", {"auc": 0.82}, path=p)
    recs = history("demo", path=p)
    assert len(recs) == 2
    assert [r["metrics"]["auc"] for r in recs] == [0.81, 0.82]


def test_history_of_a_missing_ledger_is_empty_not_an_error(tmp_path):
    assert history(path=tmp_path / "nope.jsonl") == []
    assert summary(path=tmp_path / "nope.jsonl")["records"] == 0


def test_trend_and_changed_answer_the_question_the_ledger_exists_for(tmp_path):
    p = tmp_path / "runs.jsonl"
    record("cost", {"edge": 0.0144}, path=p)
    record("other", {"edge": 9.9}, path=p)
    record("cost", {"edge": 0.0101}, path=p)
    t = trend("cost", "edge", path=p)
    assert [v for _, v in t] == [0.0144, 0.0101], "another stage leaked into the trend"
    c = changed("cost", "edge", path=p)
    assert c["from"] == 0.0144 and c["to"] == 0.0101
    assert c["delta"] == -0.0043
    assert len(c["between"]) == 2


def test_changed_needs_two_runs_and_says_so(tmp_path):
    p = tmp_path / "runs.jsonl"
    record("cost", {"edge": 0.01}, path=p)
    assert changed("cost", "edge", path=p) is None
    assert changed("cost", "absent", path=p) is None


def test_summary_counts_dirty_runs_separately(tmp_path):
    p = tmp_path / "runs.jsonl"
    record("a", {"x": 1}, path=p)
    record("b", {"x": 2}, path=p)
    s = summary(path=p)
    assert s["records"] == 2 and s["stages"] == {"a": 1, "b": 1}
    assert isinstance(s["records_from_a_dirty_tree"], int)
    assert s["first"] and s["last"]


def test_the_ledger_is_off_inside_the_test_suite_by_default():
    """Otherwise running the tests would write to the committed ledger, which would make the
    history a record of test runs rather than of pipeline runs."""
    assert enabled() is False
