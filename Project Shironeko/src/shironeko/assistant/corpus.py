# ruff: noqa: E501
"""The assistant's corpus: the project's own published documents and registers, as passages.

Two kinds of source, and nothing else:

  documents   every Word document under docs/, split by its headings into passages
  registers   every JSON register under reports/b2b7/, flattened into "address: value" facts --
              the same addresses the design register resolves -- and grouped into passages

Raw data never enters it: nothing under data/, no export, no work list, no run ledger. A source
counts as published only if it lives under docs/ or reports/b2b7/ and git would commit it, so a
file the repository ignores -- a generated work list, say -- is left out even when it sits beside
the registers.

How the sources are cut into passages -- words per document passage, facts per register passage
-- is a setting, not a constant, because the assistant tunes it on its own questions
(shironeko.assistant.train). ``read_material`` reads every source once, so the corpus can be cut
more than one way without parsing a document twice.

    from shironeko.assistant.corpus import build_corpus
    passages = build_corpus()                    # the default cut
    passages = build_corpus(facts=4, words=150)  # another
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from shironeko.paths import INTERIM_DATA, PROJECT_ROOT, REPORTS

DOCS = PROJECT_ROOT / "docs"
REGISTERS = REPORTS / "b2b7"
# what the assistant does not index: its own registers -- this round's and round one's, kept --
# which describe it, the run ledger, one line per pipeline run, a log rather than a finding, and
# (step 66) the one assistant's intent model: weights, which state nothing a question could ask for
EXCLUDED = (
    "assistant/assistant.json",
    "assistant/round_one.json",
    "records/runs.jsonl",
    "assistant/intent.json",
)
# Nor its own document. Assistant 01 prints the questions the assistant is measured on, word for
# word: indexed, it put itself among the first three passages for 18 of the 25, so retrieval
# found the list of questions rather than the answers -- the measurement contaminated by the
# thing measured, and an assistant able to cite its own description as evidence.
EXCLUDED_DOCUMENTS = ("assistant/",)
WORDS_PER_PASSAGE = 220
# small, so a passage is about one thing: a long one dilutes every term in it
FACTS_PER_PASSAGE = 8
MAX_VALUE_CHARS = 900


@dataclass(frozen=True)
class Passage:
    """One retrievable piece of the record, and where it came from."""

    pid: str
    source: str  # path relative to the project folder
    kind: str  # "document" or "register"
    title: str
    text: str
    addresses: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {"pid": self.pid, "source": self.source, "kind": self.kind, "title": self.title}


# The README sits beside the project folder, and says how to use the tool: indexed section by
# section as published material beside the documents (FL-25), so 'how do I open the window' finds
# the README's own answer.
README = PROJECT_ROOT.parent / "README.md"
README_SOURCE = "../README.md"


def _rel(p: Path) -> str:
    if p.resolve() == README.resolve():
        return README_SOURCE
    return str(p.relative_to(PROJECT_ROOT)).replace("\\", "/")


def readme_sections(path: Path = README) -> tuple[str, str, list[Section]]:
    """The README read heading by heading: its name, its path relative to the project folder, and
    its sections, each a list of its paragraphs -- a table or a block of code is one paragraph."""
    sections: list[tuple[str, list[str]]] = [("opening", [])]
    block: list[str] = []

    def close() -> None:
        if block:
            sections[-1][1].append(" ".join(block))
            block.clear()

    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^#{1,6}\s+(.+?)\s*#*\s*$", line)
        if m:
            close()
            sections.append((m.group(1).strip(), []))
        elif not line.strip():
            close()
        elif not line.strip().startswith("```"):
            block.append(line.strip())
    close()
    return "README", README_SOURCE, [x for x in sections if x[1]]


def readme_passages(
    name: str,
    src: str,
    sections: list[Section],
    *,
    words: int = WORDS_PER_PASSAGE,
    full_titles: bool = False,
) -> list[Passage]:
    """The README as passages, one a paragraph, each titled by its section's heading (FL-25); a
    paragraph longer than ``words`` is cut as a document's section is."""
    out: list[Passage] = []
    for head, paragraphs in sections:
        for para in paragraphs:
            for chunk in _windows(para.split(), words):
                out.append(
                    Passage(
                        pid=f"{src}#{len(out)}",
                        source=src,
                        kind="document",
                        title=f"{name}: {head}"[: 200 if full_titles else 160],
                        text=f"{name} -- {head}\n{chunk}",
                    )
                )
    return out


def _windows(words: list[str], size: int = WORDS_PER_PASSAGE, overlap: int = 40) -> list[str]:
    if len(words) <= size:
        return [" ".join(words)] if words else []
    out, step = [], size - overlap
    for start in range(0, len(words), step):
        out.append(" ".join(words[start : start + size]))
        if start + size >= len(words):
            break
    return out


# ---------------------------------------------------------------- documents
Section = tuple[str, list[str]]  # a heading, and the paragraphs and table rows under it


def document_sections(path: Path) -> tuple[str, str, list[Section]]:
    """A Word document read heading by heading, tables row by row: its short name, its path
    relative to the project folder, and its sections."""
    import docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    d = docx.Document(str(path))
    name = (
        path.stem.split("-")[0] + "-" + path.stem.split("-")[1]
        if path.stem.count("-")
        else path.stem
    )
    heading = "opening"
    sections: list[tuple[str, list[str]]] = [(heading, [])]
    for el in d.element.body.iterchildren():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag == "p":
            para = Paragraph(el, d)
            text = para.text.strip()
            if not text:
                continue
            style = (para.style.name or "") if para.style is not None else ""
            if style.startswith("Heading"):
                heading = text
                sections.append((heading, []))
            else:
                sections[-1][1].append(text)
        elif tag == "tbl":
            for row in Table(el, d).rows:
                cells = []
                for c in row.cells:
                    t = c.text.strip()
                    if t and (not cells or cells[-1] != t):
                        cells.append(t)
                if cells:
                    sections[-1][1].append(" | ".join(cells))
    return name, _rel(path), sections


def full_name(src: str) -> str:
    """A document's whole title from its file name: 'Behaviour 01 Payer Psychology Matrix'."""
    return Path(src).stem.replace("-", " ")


def section_passages(
    name: str,
    src: str,
    sections: list[Section],
    *,
    words: int = WORDS_PER_PASSAGE,
    full_titles: bool = False,
) -> list[Passage]:
    """A document's sections as passages of about ``words`` words, overlapping by forty. With
    ``full_titles`` a passage's title carries the document's whole name rather than its short one,
    so a question that names the document -- 'the behaviour matrix' -- can find it."""
    out: list[Passage] = []
    title_name, limit = (full_name(src), 200) if full_titles else (name, 160)
    for head, paras in sections:
        for chunk in _windows(" ".join(paras).split(), words):
            out.append(
                Passage(
                    pid=f"{src}#{len(out)}",
                    source=src,
                    kind="document",
                    title=f"{title_name}: {head}"[:limit],
                    text=f"{name} -- {head}\n{chunk}",
                )
            )
    return out


def document_passages(path: Path, *, words: int = WORDS_PER_PASSAGE) -> list[Passage]:
    """A Word document as passages, one heading section at a time, tables read row by row."""
    name, src, sections = document_sections(path)
    return section_passages(name, src, sections, words=words)


# ---------------------------------------------------------------- registers
def _brief(v: Any) -> str:
    s = v if isinstance(v, str) else json.dumps(v, default=str)
    return s if len(s) <= MAX_VALUE_CHARS else s[: MAX_VALUE_CHARS - 3] + "..."


def register_facts(path: Path) -> list[tuple[str, str]]:
    """Every scalar in a register, as (address, value). Lists of scalars become one value."""
    doc = json.loads(path.read_text(encoding="utf-8"))
    name = str(path.relative_to(REGISTERS)).replace("\\", "/")
    facts: list[tuple[str, str]] = []

    def walk(node: Any, key: str) -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, f"{key}.{k}" if key else str(k))
        elif isinstance(node, list) and node and all(isinstance(x, (dict, list)) for x in node):
            for i, v in enumerate(node):
                walk(v, f"{key}.{i}")
        else:
            facts.append((f"{name}: {key}", _brief(node)))

    walk(doc, "")
    return facts


def _group(address: str) -> str:
    """The section a fact belongs to: its register and the key it sits under -- one requirement,
    one flaw, one recommendation -- so the facts that describe one thing stay together."""
    name, _, key = address.partition(": ")
    parts = key.split(".")
    return f"{name}: {'.'.join(parts[:-1]) if len(parts) > 1 else parts[0]}"


def fact_passages(
    src: str, facts: list[tuple[str, str]], *, per: int = FACTS_PER_PASSAGE
) -> list[Passage]:
    """A register's facts as passages: grouped by the section they sit under, ``per`` at a time."""
    groups: dict[str, list[tuple[str, str]]] = {}
    for a, v in facts:
        groups.setdefault(_group(a), []).append((a, v))
    out: list[Passage] = []
    for g, items in groups.items():
        for start in range(0, len(items), per):
            chunk = items[start : start + per]
            lines = [f"{a.partition(': ')[2]}: {v}" for a, v in chunk]
            readable = " ".join(
                a.partition(": ")[2].replace("_", " ").replace(".", " ") for a, _ in chunk
            )
            out.append(
                Passage(
                    pid=f"{src}#{len(out)}",
                    source=src,
                    kind="register",
                    title=g[:160],
                    text=f"{g}\n" + "\n".join(lines) + f"\n({readable})",
                    addresses=tuple(a for a, _ in chunk),
                )
            )
    return out


def register_passages(path: Path, *, facts: int = FACTS_PER_PASSAGE) -> list[Passage]:
    return fact_passages(_rel(path), register_facts(path), per=facts)


# ---------------------------------------------------------------- the corpus
def _ignored(paths: list[Path]) -> set[str]:
    """Which of these git would not commit. Without git, nothing is known to be ignored."""
    if not paths:
        return set()
    try:
        res = subprocess.run(
            ["git", "check-ignore", "--stdin"],
            input="\n".join(str(p) for p in paths),
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return set()
    return {str(Path(line.strip()).resolve()) for line in res.stdout.splitlines() if line.strip()}


def sources() -> dict[str, list[Path]]:
    """The documents and registers the assistant indexes: published, and nothing else."""
    docs = [
        p
        for p in sorted(DOCS.rglob("*.docx"))
        if not str(p.relative_to(DOCS)).replace("\\", "/").startswith(EXCLUDED_DOCUMENTS)
    ]
    regs = [
        p
        for p in sorted(REGISTERS.rglob("*.json"))
        if str(p.relative_to(REGISTERS)).replace("\\", "/") not in EXCLUDED
    ]
    readme = [README] if README.exists() else []
    ignored = _ignored(docs + regs + readme)

    def keep(ps: list[Path]) -> list[Path]:
        # a "~$" file is Word's lock file for a document open on this machine, not a document
        return [p for p in ps if str(p.resolve()) not in ignored and not p.name.startswith("~$")]

    return {"documents": keep(docs), "registers": keep(regs), "readme": keep(readme)}


def is_published(path: Path) -> bool:
    """Under docs/ or reports/b2b7/, outside data/, and not ignored by git."""
    p = path.resolve()
    if p == README.resolve():
        return str(p) not in _ignored([path])
    inside = any(root.resolve() in p.parents for root in (DOCS, REGISTERS))
    raw = (PROJECT_ROOT / "data").resolve() in p.parents
    return inside and not raw and str(p) not in _ignored([path])


@dataclass
class Material:
    """Every source read once -- each document's sections, each register's facts -- so the corpus
    can be cut into passages more than one way without parsing anything twice."""

    documents: list[tuple[str, str, list[Section]]]
    registers: list[tuple[str, list[tuple[str, str]]]]

    def passages(
        self,
        *,
        facts: int = FACTS_PER_PASSAGE,
        words: int = WORDS_PER_PASSAGE,
        full_titles: bool = False,
    ) -> list[Passage]:
        out: list[Passage] = []
        for name, src, sections in self.documents:
            cut = readme_passages if src == README_SOURCE else section_passages
            out.extend(cut(name, src, sections, words=words, full_titles=full_titles))
        for src, fs in self.registers:
            out.extend(fact_passages(src, fs, per=facts))
        return out


def read_material(found: dict[str, list[Path]] | None = None) -> Material:
    found = sources() if found is None else found
    return Material(
        [document_sections(p) for p in found["documents"]]
        + [readme_sections(p) for p in found.get("readme", [])],
        [(_rel(p), register_facts(p)) for p in found["registers"]],
    )


def _build(
    found: dict[str, list[Path]],
    *,
    facts: int = FACTS_PER_PASSAGE,
    words: int = WORDS_PER_PASSAGE,
    full_titles: bool = False,
) -> list[Passage]:
    return read_material(found).passages(facts=facts, words=words, full_titles=full_titles)


def build_corpus(
    *, facts: int = FACTS_PER_PASSAGE, words: int = WORDS_PER_PASSAGE, full_titles: bool = False
) -> list[Passage]:
    """The corpus, built from the sources as they stand. The measurement always uses this."""
    return _build(sources(), facts=facts, words=words, full_titles=full_titles)


# A local copy of the corpus, so a question does not wait for every document to be parsed again.
# Under data/interim, which git ignores, and JSON rather than pickle: a cache is read back as data,
# so a damaged or altered one can only be rejected, never run.
CACHE = INTERIM_DATA / "assistant_corpus.json"
CACHE_FORMAT = 1


def fingerprint(
    found: dict[str, list[Path]],
    *,
    facts: int = FACTS_PER_PASSAGE,
    words: int = WORDS_PER_PASSAGE,
    full_titles: bool = False,
) -> str:
    """Every source's path, size and modification time, and the settings that cut it into
    passages. Any change to any of them and the cache no longer matches."""
    h = hashlib.sha256()
    settings = {
        "format": CACHE_FORMAT,
        "words": words,
        "facts": facts,
        "full_titles": full_titles,
        "excluded": EXCLUDED,
        "excluded_documents": EXCLUDED_DOCUMENTS,
    }
    h.update(json.dumps(settings, sort_keys=True).encode("utf-8"))
    for p in found["documents"] + found["registers"] + found.get("readme", []):
        st = p.stat()
        h.update(f"{_rel(p)}|{st.st_size}|{st.st_mtime_ns}\n".encode())
    return h.hexdigest()


def load_corpus(
    *,
    cache: Path | None = CACHE,
    facts: int = FACTS_PER_PASSAGE,
    words: int = WORDS_PER_PASSAGE,
    full_titles: bool = False,
) -> list[Passage]:
    """The corpus from the local cache when nothing it was built from has changed, else built."""
    found = sources()
    fp = fingerprint(found, facts=facts, words=words, full_titles=full_titles)
    if cache is not None and cache.exists():
        try:
            doc = json.loads(cache.read_text(encoding="utf-8"))
            if doc.get("fingerprint") == fp:
                return [
                    Passage(**{**p, "addresses": tuple(p["addresses"])}) for p in doc["passages"]
                ]
        except (OSError, ValueError, TypeError, KeyError):
            pass  # a cache that cannot be read is rebuilt, never trusted
    passages = _build(found, facts=facts, words=words, full_titles=full_titles)
    if cache is not None:
        try:
            cache.parent.mkdir(parents=True, exist_ok=True)
            tmp = cache.with_suffix(".tmp")
            tmp.write_text(
                json.dumps({"fingerprint": fp, "passages": [asdict(p) for p in passages]}),
                encoding="utf-8",
            )
            os.replace(tmp, cache)
        except OSError:
            pass  # without somewhere to write, the corpus is simply built each time
    return passages


_TOKEN = re.compile(r"\d+(?:[.,]\d+)+|[a-z0-9]+(?:-\d+)+|[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    """Words, numbers with their decimals, and ids such as fl-8, r-15 or b2b-7, lower-cased."""
    return _TOKEN.findall(text.lower())


__all__ = [
    "EXCLUDED",
    "EXCLUDED_DOCUMENTS",
    "FACTS_PER_PASSAGE",
    "WORDS_PER_PASSAGE",
    "Material",
    "Passage",
    "build_corpus",
    "document_passages",
    "document_sections",
    "fact_passages",
    "is_published",
    "load_corpus",
    "read_material",
    "register_facts",
    "register_passages",
    "section_passages",
    "sources",
    "tokenize",
]
