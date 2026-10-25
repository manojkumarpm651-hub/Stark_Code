"""Ask the record a question.

    python -m shironeko.assistant "How many cycles does the trial need before it can report?"
    python -m shironeko.assistant --retrieval-only "What is FL-8?"

With ANTHROPIC_API_KEY set, Claude answers from the passages retrieved and cites them, and the
assistant's own reading of them is recorded beside its answer; without it, the assistant's own
answer leads -- or 'The record does not say' -- followed by the passages.
"""

from __future__ import annotations

import argparse
import json
import sys

from shironeko.assistant.rag import MAX_K, TOP_K, Assistant


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m shironeko.assistant",
        description="Answer a question from Project Shironeko's own documents and registers.",
    )
    ap.add_argument("question", nargs="+", help="the question, in plain words")
    ap.add_argument(
        "--k", type=int, default=TOP_K, help=f"how many passages to retrieve (at most {MAX_K})"
    )
    ap.add_argument(
        "--retrieval-only",
        action="store_true",
        help="answer from this machine alone -- its own answer and the passages; never call Claude",
    )
    ap.add_argument("--json", action="store_true", help="print the answer as JSON")
    a = ap.parse_args(argv)
    answer = Assistant(k=a.k).answer(" ".join(a.question), use_claude=not a.retrieval_only)
    if a.json:
        print(json.dumps(answer.to_dict(), indent=2))
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(answer.render())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
