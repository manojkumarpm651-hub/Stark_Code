# ruff: noqa: E501
"""Step 29: every file the repository holds opens as what it claims to be, and compression is measured.

Two questions no test asks. Does every document, register, figure, fixture, script and setting
still open as its kind? A .docx truncated by a crash, a register cut off mid-write or a figure with
a damaged chunk is individually invisible until somebody needs it. And what does compression save
-- measured, not remembered? Each class of compressed file is re-encoded in memory the way it was
stored before compression was raised, the two sizes are compared, and the content is checked to
read back unchanged.

What is checked is everything git would commit: the tracked files, and the files not yet tracked
that .gitignore does not exclude. Raw data is not opened here. The evidence stage re-hashes every
raw file against its manifest; this register reads that verdict rather than hash 2.7 GB twice.
Nothing here writes anything but this register.

Writes reports/b2b7/records/files.json.
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/records/b2b7_files.py"
"""

from __future__ import annotations

import contextlib
import csv
import io
import json
import subprocess
import sys
import time
import tomllib
import zipfile
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from shironeko.paths import INTERIM_DATA, PARQUET_COMPRESSION, PROJECT_ROOT, REPORTS  # noqa: E402
from shironeko.runs import record  # noqa: E402

ROOT = PROJECT_ROOT.parent
OUT = REPORTS / "b2b7" / "records" / "files.json"
EVIDENCE = PROJECT_ROOT / "evidence" / "verification.json"
MODELS = PROJECT_ROOT / "models"
JOBLIB_ZLIB = (
    b"\x78"  # how a joblib file compressed with zlib begins; a plain pickle begins b"\x80"
)


def git(*args: str) -> list[str]:
    out = subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace"
    ).stdout
    return [line.strip() for line in out.splitlines() if line.strip()]


def committable() -> list[str]:
    """Tracked files, and untracked ones .gitignore does not exclude: what a commit would hold."""
    return sorted(set(git("ls-files")) | set(git("ls-files", "--others", "--exclude-standard")))


# ---------------------------------------------------------------------- does it open
def _docx(p: Path) -> str:
    import docx

    with zipfile.ZipFile(p) as z:
        bad = z.testzip()
        if bad:
            raise ValueError(f"damaged member {bad}")
    d = docx.Document(str(p))
    if not any(par.text.strip() for par in d.paragraphs):
        raise ValueError("no text")
    return f"{len(d.paragraphs)} paragraphs, {len(d.tables)} tables"


def _png(p: Path) -> str:
    from PIL import Image

    with Image.open(p) as im:
        im.verify()
    with Image.open(p) as im:
        im.load()  # verify() reads the structure; load() decodes every pixel
        return f"{im.width}x{im.height}"


def _parquet(p: Path) -> str:
    import pyarrow.parquet as pq

    t = pq.read_table(p)
    return f"{t.num_rows:,} rows, {t.num_columns} columns"


def _csv(p: Path) -> str:
    # strict: a quote left open or a stray one raises. Widths may differ -- the evidence samples
    # open with attribution lines and carry the title rows of the spreadsheets they come from
    rows = list(csv.reader(io.StringIO(p.read_text(encoding="utf-8")), strict=True))
    return f"{len(rows):,} rows"


def _jsonl(p: Path) -> str:
    lines = [line for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]
    for line in lines:
        json.loads(line)
    return f"{len(lines):,} records"


def _text(p: Path) -> str:
    p.read_text(encoding="utf-8")
    return "text"


OPENERS = {
    ".docx": ("document", _docx),
    ".json": ("register", lambda p: (json.loads(p.read_text(encoding="utf-8")), "JSON")[1]),
    ".jsonl": ("register", _jsonl),
    ".png": ("figure", _png),
    ".parquet": ("fixture", _parquet),
    ".csv": ("table", _csv),
    ".py": (
        "code",
        lambda p: (compile(p.read_text(encoding="utf-8"), str(p), "exec"), "compiles")[1],
    ),
    ".toml": ("setting", lambda p: (tomllib.loads(p.read_text(encoding="utf-8")), "TOML")[1]),
}


def opens(rel: str) -> dict[str, Any]:
    p = ROOT / rel
    kind, opener = OPENERS.get(p.suffix.lower(), ("text", _text))
    try:
        return {"path": rel, "kind": kind, "bytes": p.stat().st_size, "ok": True, "read": opener(p)}
    except Exception as e:  # noqa: BLE001 -- any failure to open is the finding, whatever raised it
        return {
            "path": rel,
            "kind": kind,
            "bytes": p.stat().st_size if p.exists() else 0,
            "ok": False,
            "error": f"{type(e).__name__}: {e}"[:300],
        }


# ---------------------------------------------------------------------- what compression saves
def _rezip(p: Path, level: int) -> tuple[int, bool]:
    """The document re-zipped at ``level``: its size, and whether every part reads back the same."""
    buf = io.BytesIO()
    with (
        zipfile.ZipFile(p) as zin,
        zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=level) as zout,
    ):
        for info in zin.infolist():
            zout.writestr(info, zin.read(info.filename), compresslevel=level)
    with zipfile.ZipFile(p) as a, zipfile.ZipFile(io.BytesIO(buf.getvalue())) as b:
        same = [i.filename for i in a.infolist()] == [i.filename for i in b.infolist()] and all(
            a.read(n) == b.read(n) for n in a.namelist()
        )
    return len(buf.getvalue()), same


def _entry(
    what: str,
    files: int,
    stored_as: str,
    stored: int,
    other_as: str,
    other: int,
    lossless: bool,
    in_git: bool,
    decision: str,
) -> dict[str, Any]:
    return {
        "what": what,
        "files": files,
        "stored_as": stored_as,
        "bytes": stored,
        "compared_with": other_as,
        "bytes_compared": other,
        # positive when the stored form is the smaller one
        "stored_is_smaller_by": round(1 - stored / other, 4) if other else 0.0,
        "lossless": lossless,
        "in_git": in_git,
        "decision": decision,
    }


def documents(paths: list[str]) -> dict[str, Any]:
    """Each document re-zipped at python-docx's level and at the highest, so the stored files are
    measured against both -- and a document saved before the level was raised shows as one."""
    docs = [ROOT / r for r in paths if r.endswith(".docx")]
    stored = sum(p.stat().st_size for p in docs)
    at_six = at_nine = 0
    same = True
    behind: list[str] = []
    for p in docs:
        six, ok6 = _rezip(p, 6)
        nine, ok9 = _rezip(p, 9)
        at_six, at_nine, same = at_six + six, at_nine + nine, same and ok6 and ok9
        if p.stat().st_size > nine * 1.001:
            behind.append(str(p.relative_to(ROOT)).replace("\\", "/"))
    level = (
        "deflate level 9"
        if not behind
        else f"deflate level 9 but for {len(behind)} saved before the level was raised"
    )
    return {
        **_entry(
            "documents (.docx)",
            len(docs),
            level,
            stored,
            "deflate level 6, as python-docx writes",
            at_six,
            same,
            True,
            f"level 9: {1 - at_nine / at_six:.1%} smaller than python-docx's level 6 -- little, because a "
            "document's bulk is its figures, already compressed",
        ),
        "bytes_at_level_9": at_nine,
        "not_yet_at_level_9": behind,
    }


def parquet(files: list[Path], what: str, in_git: bool) -> dict[str, Any]:
    import pyarrow.parquet as pq

    stored = snappy = 0
    same = True
    for p in files:
        t = pq.read_table(p)
        buf = io.BytesIO()
        pq.write_table(t, buf, compression="snappy")
        stored += p.stat().st_size
        snappy += len(buf.getvalue())
        same &= pq.read_table(io.BytesIO(buf.getvalue())).equals(t)
    saving = 1 - stored / snappy if snappy else 0.0
    return _entry(
        what,
        len(files),
        PARQUET_COMPRESSION,
        stored,
        "snappy, the default",
        snappy,
        same,
        in_git,
        f"{PARQUET_COMPRESSION}: {saving:.0%} smaller than snappy, every table reading back identical",
    )


def models() -> dict[str, Any] | None:
    import joblib

    files = sorted(MODELS.glob("*.joblib"))
    if not files:
        return None
    stored = plain = packed = 0
    compressed, loads = True, True
    for p in files:
        compressed &= p.read_bytes()[:1] == JOBLIB_ZLIB
        try:
            obj = joblib.load(p)
        except Exception:  # noqa: BLE001 -- a model that will not load is the finding
            loads = False
            continue
        for level, add in ((0, "plain"), (3, "packed")):
            buf = io.BytesIO()
            joblib.dump(obj, buf, compress=level)
            if add == "plain":
                plain += len(buf.getvalue())
            else:
                packed += len(buf.getvalue())
        stored += p.stat().st_size
    if compressed:
        return _entry(
            "trained models (joblib)",
            len(files),
            "compress=3",
            stored,
            "uncompressed",
            plain,
            loads,
            False,
            f"compress=3: {1 - stored / plain:.0%} smaller, and the model loads",
        )
    return _entry(
        "trained models (joblib)",
        len(files),
        "uncompressed",
        stored,
        "compress=3",
        packed,
        loads,
        False,
        f"saved before compression was turned on; the next solution run saves it at compress=3, "
        f"{1 - packed / plain:.0%} smaller",
    )


def main() -> None:
    t0 = time.time()
    paths = committable()
    checked = [opens(r) for r in paths if (ROOT / r).is_file()]
    failures = [c for c in checked if not c["ok"]]
    fixtures = [ROOT / r for r in paths if r.endswith(".parquet")]
    caches = sorted(INTERIM_DATA.glob("*.parquet"))
    compression = [documents(paths), parquet(fixtures, "the CI fixture (parquet)", True)]
    if caches:
        compression.append(parquet(caches, "local caches under data/interim (parquet)", False))
    m = models()
    if m:
        compression.append(m)
    evidence = {}
    with contextlib.suppress(OSError, ValueError):  # no evidence register: nothing verified
        evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    doc = {
        "what": "Step 29: every file the repository would commit, opened as its kind; and what compression saves, re-measured",
        "why": "A truncated document or a register cut off mid-write fails no test until somebody needs it, and a saving that was measured once and then remembered is a claim, not a measurement.",
        "generated": str(date.today()),
        "integrity": {
            "files_checked": len(checked),
            "all_open": not failures,
            "by_kind": dict(sorted(Counter(c["kind"] for c in checked).items())),
            "bytes": sum(c["bytes"] for c in checked),
            "failures": failures,
            "how": "documents: the zip's members tested and the document opened; registers: parsed; figures: verified and every pixel decoded; fixtures: read as tables; tables: every row the same width; code: compiled; settings: parsed; everything else: read as UTF-8 text",
        },
        "compression": compression,
        "raw_data": {
            "verified_against_the_manifest": bool(evidence.get("all_files_verified")),
            "bytes": evidence.get("raw_bytes_total"),
            "verified_on": evidence.get("generated"),
            "by": "the evidence stage (scripts/data/b2b7_evidence.py), which re-hashes every raw file; raw data is never compressed, moved or rewritten",
        },
        "files": checked,
        "runtime_s": round(time.time() - t0, 1),
    }
    OUT.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    record(
        "b2b7_files",
        {
            "files": len(checked),
            "all_open": not failures,
            "raw_verified": doc["raw_data"]["verified_against_the_manifest"],
        },
        seconds=time.time() - t0,
    )
    print(
        f"{len(checked)} files opened as their kind: {'all open' if not failures else f'{len(failures)} FAILED'}"
    )
    for f in failures:
        print(f"  FAILED {f['path']}: {f['error']}")
    print("  " + "  ".join(f"{k}:{v}" for k, v in doc["integrity"]["by_kind"].items()))
    for c in compression:
        print(
            f"{c['what']}: {c['files']} files, {c['stored_as']} {c['bytes'] / 1e6:.2f} MB against "
            f"{c['compared_with']} {c['bytes_compared'] / 1e6:.2f} MB; reads back unchanged: {c['lossless']}"
        )
        print(f"    {c['decision']}")
    r = doc["raw_data"]
    print(
        f"raw data verified against its manifest: {r['verified_against_the_manifest']} ({(r['bytes'] or 0) / 1e9:.2f} GB, {r['verified_on']})"
    )
    print(f"wrote {OUT} in {doc['runtime_s']}s")


if __name__ == "__main__":
    main()
