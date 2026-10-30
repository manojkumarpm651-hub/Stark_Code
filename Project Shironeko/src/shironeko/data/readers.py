# ruff: noqa: E501
"""Invoice data of every supported type, read into what the adapter takes (component C-16, step 50).

The adapter (shironeko.data.ledger_adapter) reads CSV, TSV, Excel and Parquet, and it is frozen
since phase D3: the logic is not changed to make the application friendlier. So everything else a
team might hold -- JSON, XML, UBL e-invoices, a SQLite database, a folder, a ZIP, rows pasted from a
spreadsheet -- is read here, into a frame the adapter is given instead of a path. And what the
design check found the adapter reads wrongly (FL-39 to FL-43) is put right here, before it arrives:

    dates      written with slashes, dots or dashes are read in the order their own values prove,
               and asked about when they prove neither; every one reaches the adapter as YYYY-MM-DD
    money      written as text -- '$1,234.50', '1.234,56', '(120.00)' -- becomes the number it shows
    delimiter  and encoding are found, not assumed (FL-41)
    sheet      and header row are found in a report-style workbook (FL-42)
    lines      of one invoice are grouped when asked, and an invoice number that repeats across
               payers is joined to its payer when asked (FL-43)

An export the adapter has always read, and that needs none of this, still reaches it as the same
path, exactly as before (source_for): its invoice ids, and every past list's join to its outcomes,
are unchanged. Nothing here opens a network connection, and nothing is written -- a ZIP is read in
memory, a SQLite file is opened read-only, and an XML file is parsed with entities and network
access off.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import importlib.util
import io
import json
import re
import sqlite3
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from shironeko.data.ledger_adapter import suggest_mapping

# What a ZIP member or a decompressed file may expand to before it is refused (FL-53).
ARCHIVE_CAP_BYTES = 500_000_000
HEADER_SCAN_ROWS = 20
# How much of a delimited file a preview reads: enough for its first rows, never the whole (FL-51).
PREVIEW_BYTES = 1_000_000
# How many rows the corrections are judged on before an export the adapter reads natively is
# passed to it unchanged.
SAMPLE_ROWS = 5_000
DATE_FIELDS = ("inv_dt", "due_dt", "pay_dt")
MONEY_FIELDS = ("amount", "open_amount", "credit_limit")


class ReadError(ValueError):
    """Invoice data that cannot be read here, with what to do instead."""


# Every type, how it is read, and -- for one this installation cannot read -- what to export instead.
FILE_TYPES: tuple[dict[str, Any], ...] = (
    {"type": "CSV", "extensions": (".csv",), "kind": "delimited", "package": None},
    {
        "type": "Tab-separated or plain text",
        "extensions": (".tsv", ".tab", ".txt", ".dat"),
        "kind": "delimited",
        "package": None,
    },
    {
        "type": "Excel workbook",
        "extensions": (".xlsx", ".xlsm"),
        "kind": "excel",
        "package": "openpyxl",
    },
    {"type": "Parquet", "extensions": (".parquet", ".pq"), "kind": "parquet", "package": "pyarrow"},
    {
        "type": "Feather or Arrow",
        "extensions": (".feather", ".arrow"),
        "kind": "feather",
        "package": "pyarrow",
    },
    {"type": "JSON", "extensions": (".json",), "kind": "json", "package": None},
    {"type": "JSON Lines", "extensions": (".jsonl", ".ndjson"), "kind": "jsonl", "package": None},
    {"type": "XML, or UBL e-invoices", "extensions": (".xml",), "kind": "xml", "package": "lxml"},
    {
        "type": "SQLite database",
        "extensions": (".db", ".sqlite", ".sqlite3"),
        "kind": "sqlite",
        "package": None,
    },
    {"type": "ZIP", "extensions": (".zip",), "kind": "zip", "package": None},
    {"type": "GZip", "extensions": (".gz",), "kind": "gzip", "package": None},
    {
        "type": "Excel 97-2003",
        "extensions": (".xls",),
        "kind": "xls",
        "package": "xlrd",
        "instead": "Save it again from Excel as an .xlsx workbook or a .csv file, then choose that.",
    },
    {
        "type": "OpenDocument spreadsheet",
        "extensions": (".ods",),
        "kind": "ods",
        "package": "odfpy",
        "instead": "Save it as an .xlsx workbook or a .csv file, then choose that.",
    },
    {
        "type": "PDF or a picture of an invoice",
        "extensions": (".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".gif", ".bmp", ".heic"),
        "kind": "document",
        "package": None,
        "declined": True,
        "instead": "An invoice document is not a ledger: it records when an invoice was issued, never when it was paid, and reading it would mean sending it to Claude. Export the ledger from your accounts system as .csv or .xlsx and choose that.",
    },
)
_BY_EXT = {ext: t for t in FILE_TYPES for ext in t["extensions"]}
# what the adapter has always read itself, from a path
ADAPTER_NATIVE = (".csv", ".tsv", ".tab", ".xlsx", ".xls", ".parquet", ".pq")
_ARCHIVES = (".zip", ".gz", ".7z", ".rar", ".tar", ".tgz", ".bz2", ".xz")


def type_of(path: Path | str) -> dict[str, Any] | None:
    return _BY_EXT.get(Path(path).suffix.lower())


def supported(path: Path | str) -> tuple[bool, str]:
    """Whether this installation reads the file, and if not, what to export instead."""
    p = Path(path)
    if p.is_dir():
        return True, "a folder: every supported file in it, read as one ledger"
    t = type_of(p)
    if t is None:
        return False, (
            f"'{p.suffix or p.name}' is not a type the window reads. Supported: "
            + ", ".join(
                x["type"] for x in FILE_TYPES if not x.get("declined") and "instead" not in x
            )
            + "."
        )
    if t.get("declined"):
        return False, t["instead"]
    if t["package"] and importlib.util.find_spec(t["package"]) is None:
        return False, (
            f"{t['type']} files need the {t['package']} package, which this installation does not have. "
            + t.get("instead", "")
        ).strip()
    return True, t["type"]


@dataclass
class Reading:
    """What was read, from where, and everything found, converted, or still to be decided."""

    frame: pd.DataFrame
    source: str
    kind: str
    found: list[str] = field(default_factory=list)
    converted: list[str] = field(default_factory=list)
    needs: dict[str, Any] = field(default_factory=dict)
    sheets: list[str] = field(default_factory=list)
    sheet: str | None = None
    header_row: int = 0
    members: list[str] = field(default_factory=list)
    open_only: bool = False
    complete: bool = True
    bytes_read: int = 0
    delimiter: str | None = None
    encoding: str | None = None

    def notes(self) -> list[str]:
        """Every line a team should read before running on it, in plain words."""
        out = [*self.found, *self.converted]
        for what, detail in self.needs.items():
            out.append(_NEEDS_TEXT.get(what, what).format(detail=_list(detail)))
        if self.open_only:
            out.append(
                "These invoices carry no payment dates: a store with a model trained on your history can score them, but they cannot train one."
            )
        return out


_NEEDS_TEXT = {
    "date_order": "The dates in {detail} could be day-first or month-first: say which.",
    "group_lines": "Invoice numbers repeat with different amounts ({detail}): these look like invoice lines -- group them into invoices?",
    "join_ids": "Invoice numbers repeat across payers ({detail}): join each to its payer to make one invoice id?",
    "members": "This holds more than one ledger ({detail}): choose one.",
    "table": "This database holds more than one table ({detail}): choose one.",
}


def _list(detail: Any) -> str:
    if isinstance(detail, (list, tuple)):
        return ", ".join(str(x) for x in detail[:8]) + (" ..." if len(detail) > 8 else "")
    if isinstance(detail, dict):
        return ", ".join(f"{k}: {v}" for k, v in list(detail.items())[:8])
    return str(detail)


# --------------------------------------------------------------------------- text and headers


def _decode(data: bytes) -> tuple[str, str]:
    """Text, and the encoding it was read in: UTF-8 first, then Windows-1252 (FL-41)."""
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1", errors="replace"), "latin-1"


def _sniff(text: str) -> str:
    """The delimiter the first lines agree on most often, among comma, semicolon, tab and bar."""
    lines = [ln for ln in text.splitlines()[:60] if ln.strip()]
    if not lines:
        return ","
    best, best_score = ",", (-1.0, 0)
    for d in (",", ";", "\t", "|"):
        counts = [len(row) for row in csv.reader(lines, delimiter=d)]
        common, freq = Counter(counts).most_common(1)[0]
        if common < 2:
            continue
        score = (freq / len(counts), common)
        if score > best_score:
            best, best_score = d, score
    return best


def _aliases() -> set[str]:
    from shironeko.data.ledger_schema import alias_index

    return set(alias_index())


def _norm(name: Any) -> str:
    return str(name).strip().lower().replace(" ", "_").replace("-", "_")


def _header_score(cells: list[Any], aliases: set[str]) -> int:
    return sum(_norm(c) in aliases for c in cells if c is not None and str(c).strip())


def _find_header(rows: list[list[Any]]) -> int:
    """The row within the first twenty that names the most ledger fields; the first row when none
    names two (FL-42)."""
    aliases = _aliases()
    scores = [_header_score(r, aliases) for r in rows[:HEADER_SCAN_ROWS]]
    if not scores or max(scores) < 2:
        return 0
    return int(np.argmax(scores))


def _frame_from_text(
    text: str, *, nrows: int | None, header_row: int | None, delimiter: str | None = None
) -> tuple[pd.DataFrame, list[str], int, str]:
    d = delimiter or _sniff(text)
    head_rows = list(csv.reader(text.splitlines()[:HEADER_SCAN_ROWS], delimiter=d))
    h = _find_header(head_rows) if header_row is None else int(header_row)
    df = pd.read_csv(
        io.StringIO(text),
        sep=d,
        header=0,
        skiprows=h,
        nrows=nrows,
        dtype=str,
        engine="python" if d not in (",", "\t", ";", "|") else "c",
        skipinitialspace=True,
    )
    df.columns = [str(c).strip() for c in df.columns]
    df = df.dropna(how="all")
    found = []
    if d != ",":
        found.append(f"fields are separated by {_DELIMS.get(d, repr(d))}")
    if h:
        found.append(
            f"the header is on row {h + 1}; the {h} row(s) above it are a title, and are skipped"
        )
    return df, found, h, d


_DELIMS = {";": "semicolons", "\t": "tabs", "|": "bars", ",": "commas"}


# --------------------------------------------------------------------------- one reader per type


def _read_delimited(data: bytes, name: str, *, nrows, header_row, complete: bool) -> Reading:
    text, enc = _decode(data)
    expected = {".csv": ",", ".tsv": "	", ".tab": "	"}.get(Path(name).suffix.lower())
    df, found, h, d = _frame_from_text(text, nrows=nrows, header_row=header_row)
    if expected is not None and d == expected:
        # the delimiter its extension promises is not a finding: the adapter assumes it too
        found = [x for x in found if not x.startswith("fields are separated by")]
    if enc == "cp1252":
        found.append("the file is in the Windows-1252 encoding, not UTF-8, and was read as such")
    elif enc == "latin-1":
        found.append("the file's encoding could not be told; it was read as Latin-1")
    return Reading(
        df,
        name,
        "delimited",
        found=found,
        header_row=h,
        complete=complete,
        bytes_read=len(data),
        delimiter=d,
        encoding=enc,
    )


def _read_excel(data: bytes | Path, name: str, *, nrows, header_row, sheet) -> Reading:
    src = io.BytesIO(data) if isinstance(data, bytes) else data
    heads = pd.read_excel(src, sheet_name=None, header=None, nrows=HEADER_SCAN_ROWS, dtype=str)
    sheets = list(heads)
    aliases = _aliases()
    if sheet is None:
        # the sheet whose best row names the most ledger fields; ties go to the first
        scored = [
            (
                max(
                    (_header_score(list(r), aliases) for r in heads[s].itertuples(index=False)),
                    default=0,
                ),
                -i,
                s,
            )
            for i, s in enumerate(sheets)
        ]
        sheet = max(scored)[2] if scored else sheets[0]
    if sheet not in sheets:
        raise ReadError(
            f"there is no sheet called '{sheet}' in {name}; its sheets are {', '.join(sheets)}"
        )
    h = (
        _find_header([list(r) for r in heads[sheet].itertuples(index=False)])
        if header_row is None
        else int(header_row)
    )
    if isinstance(src, io.BytesIO):
        src.seek(0)
    df = pd.read_excel(src, sheet_name=sheet, header=h, nrows=nrows, dtype=str)
    df.columns = [str(c).strip() for c in df.columns]
    df = df.dropna(how="all")
    found = []
    if len(sheets) > 1:
        found.append(f"the workbook has {len(sheets)} sheets; the ledger was found on '{sheet}'")
    if h:
        found.append(
            f"the header is on row {h + 1}; the {h} row(s) above it are a title, and are skipped"
        )
    nbytes = len(data) if isinstance(data, bytes) else Path(data).stat().st_size
    return Reading(
        df,
        name,
        "excel",
        found=found,
        sheets=sheets,
        sheet=sheet,
        header_row=h,
        complete=nrows is None,
        bytes_read=nbytes,
    )


def _read_parquet(data: bytes | Path, name: str, *, nrows) -> Reading:
    import pyarrow.parquet as pq

    src = io.BytesIO(data) if isinstance(data, bytes) else data
    if nrows:
        pf = pq.ParquetFile(src)
        batch = next(pf.iter_batches(batch_size=nrows), None)
        df = batch.to_pandas() if batch is not None else pd.DataFrame()
    else:
        df = pd.read_parquet(src)
    return Reading(df, name, "parquet", complete=nrows is None)


def _read_feather(data: bytes | Path, name: str, *, nrows) -> Reading:
    src = io.BytesIO(data) if isinstance(data, bytes) else data
    df = pd.read_feather(src)
    return Reading(df.head(nrows) if nrows else df, name, "feather", complete=nrows is None)


def _records(obj: Any) -> list[dict]:
    """The records a JSON document holds: a list of objects, or the longest such list inside one."""
    if isinstance(obj, list):
        return [r for r in obj if isinstance(r, dict)]
    if isinstance(obj, dict):
        lists = [v for v in obj.values() if isinstance(v, list) and v and isinstance(v[0], dict)]
        if lists:
            return max(lists, key=len)
        nested = [_records(v) for v in obj.values() if isinstance(v, dict)]
        nested = [n for n in nested if n]
        return max(nested, key=len) if nested else [obj]
    return []


def _read_json(data: bytes, name: str, *, nrows) -> Reading:
    text, _enc = _decode(data)
    recs = _records(json.loads(text))
    if not recs:
        raise ReadError(
            f"{name} holds no records: a ledger in JSON is a list of objects, one per invoice"
        )
    df = pd.json_normalize(recs[:nrows] if nrows else recs)
    return Reading(df, name, "json", complete=nrows is None or len(recs) <= nrows)


def _read_jsonl(data: bytes, name: str, *, nrows) -> Reading:
    text, _enc = _decode(data)
    recs = []
    for ln in text.splitlines():
        if ln.strip():
            recs.append(json.loads(ln))
            if nrows and len(recs) >= nrows:
                break
    return Reading(pd.json_normalize(recs), name, "jsonl", complete=nrows is None)


def _xml_root(data: bytes):
    from lxml import etree

    parser = etree.XMLParser(
        resolve_entities=False, no_network=True, huge_tree=False, recover=False
    )
    try:
        return etree.fromstring(data, parser=parser)
    except etree.XMLSyntaxError as e:
        raise ReadError(f"the XML could not be read: {e}") from e


def _local(tag: Any) -> str:
    return str(tag).rsplit("}", 1)[-1]


def _is_ubl(root) -> bool:
    ns = str(root.tag)[1:].split("}", 1)[0] if str(root.tag).startswith("{") else ""
    return _local(root.tag) in ("Invoice", "CreditNote") and ns.startswith(
        "urn:oasis:names:specification:ubl"
    )


def _first(node, path: str) -> str | None:
    hit = node.xpath(path)
    if not hit:
        return None
    v = hit[0]
    return (v if isinstance(v, str) else (v.text or "")).strip() or None


def ubl_row(root) -> dict[str, Any]:
    """One UBL 2.1 invoice or credit note as a ledger row, from the standard's own fields. An
    invoice records when it was issued and when it is due, never when it was paid (FL-44)."""
    ln = "*[local-name()='{}']"

    def p(*steps: str) -> str:
        return "./" + "/".join(ln.format(s) for s in steps)

    credit = _local(root.tag) == "CreditNote"
    customer = p("AccountingCustomerParty", "Party")
    supplier = p("AccountingSupplierParty", "Party")
    amount = _first(root, p("LegalMonetaryTotal", "PayableAmount")) or _first(
        root, p("LegalMonetaryTotal", "TaxInclusiveAmount")
    )
    currency = _first(root, p("DocumentCurrencyCode")) or _first(
        root, p("LegalMonetaryTotal", "PayableAmount") + "/@currencyID"
    )
    due = _first(root, p("DueDate")) or _first(root, p("PaymentMeans", "PaymentDueDate"))
    try:
        value = float(amount) if amount is not None else None
    except ValueError:
        value = None
    if credit and value is not None:
        value = -abs(value)
    return {
        "invoice_id": _first(root, p("ID")),
        "customer_id": _first(
            root, customer + "/" + ln.format("PartyIdentification") + "/" + ln.format("ID")
        )
        or _first(root, customer + "/" + ln.format("EndpointID"))
        or _first(
            root,
            customer + "/" + ln.format("PartyLegalEntity") + "/" + ln.format("RegistrationName"),
        )
        or _first(root, customer + "/" + ln.format("PartyName") + "/" + ln.format("Name")),
        "customer_name": _first(
            root, customer + "/" + ln.format("PartyName") + "/" + ln.format("Name")
        )
        or _first(
            root,
            customer + "/" + ln.format("PartyLegalEntity") + "/" + ln.format("RegistrationName"),
        ),
        "supplier_name": _first(
            root, supplier + "/" + ln.format("PartyName") + "/" + ln.format("Name")
        )
        or _first(
            root,
            supplier + "/" + ln.format("PartyLegalEntity") + "/" + ln.format("RegistrationName"),
        ),
        "inv_dt": _first(root, p("IssueDate")),
        "due_dt": due,
        "amount": value,
        "currency": currency,
        "document": "credit note" if credit else "invoice",
    }


def _read_xml(data: bytes, name: str, *, nrows) -> Reading:
    root = _xml_root(data)
    if _is_ubl(root):
        r = Reading(pd.DataFrame([ubl_row(root)]), name, "ubl", open_only=True)
        r.found.append("a UBL e-invoice")
        return r
    kids = [k for k in root if isinstance(k.tag, str)]
    if kids and all(_is_ubl(k) for k in kids):
        df = pd.DataFrame([ubl_row(k) for k in kids])
        r = Reading(df, name, "ubl", open_only=True)
        r.found.append(f"{len(kids)} UBL e-invoices in one file")
        return r
    if not kids:
        raise ReadError(
            f"{name} holds no repeated records: a ledger in XML repeats one element per invoice"
        )
    tag = Counter(_local(k.tag) for k in kids).most_common(1)[0][0]
    recs = []
    for k in kids:
        if _local(k.tag) != tag:
            continue
        rec = {_local(a): v for a, v in k.attrib.items()}
        for c in k:
            if isinstance(c.tag, str):
                rec[_local(c.tag)] = (c.text or "").strip() or None
        recs.append(rec)
        if nrows and len(recs) >= nrows:
            break
    return Reading(
        pd.DataFrame(recs),
        name,
        "xml",
        found=[f"one record per <{tag}> element"],
        complete=nrows is None,
    )


def _read_sqlite(path: Path, name: str, *, nrows, table) -> Reading:
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    try:
        tables = [
            r[0]
            for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
        ]
        if not tables:
            raise ReadError(f"{name} holds no tables")
        sizes = {
            t: con.execute(f'SELECT COUNT(*) FROM "{t.replace(chr(34), chr(34) * 2)}"').fetchone()[
                0
            ]
            for t in tables
        }
        chosen = table or max(tables, key=lambda t: (sizes[t], t))
        if chosen not in tables:
            raise ReadError(
                f"there is no table called '{chosen}' in {name}; its tables are {', '.join(tables)}"
            )
        q = f'SELECT * FROM "{chosen.replace(chr(34), chr(34) * 2)}"' + (
            f" LIMIT {int(nrows)}" if nrows else ""
        )
        df = pd.read_sql_query(q, con)
    finally:
        con.close()
    r = Reading(
        df,
        name,
        "sqlite",
        found=[f"the table '{chosen}', opened read-only"],
        complete=nrows is None,
    )
    if len(tables) > 1 and table is None:
        r.needs["table"] = [f"{t} ({sizes[t]:,} rows)" for t in tables]
    return r


def _dispatch(data: bytes, name: str, *, nrows, header_row, sheet) -> Reading:
    """One file's bytes, read by its type -- for members of a ZIP, a folder, or a decompressed file."""
    t = type_of(name)
    kind = t["kind"] if t else "delimited"
    if t is not None:
        ok, why = supported(name)
        if not ok:
            raise ReadError(f"{name}: {why}")
    if kind == "delimited":
        if nrows:
            data = _head_bytes(data)
        return _read_delimited(
            data, name, nrows=nrows, header_row=header_row, complete=nrows is None
        )
    if kind == "excel":
        return _read_excel(data, name, nrows=nrows, header_row=header_row, sheet=sheet)
    if kind == "parquet":
        return _read_parquet(data, name, nrows=nrows)
    if kind == "feather":
        return _read_feather(data, name, nrows=nrows)
    if kind == "json":
        return _read_json(data, name, nrows=nrows)
    if kind == "jsonl":
        return _read_jsonl(data, name, nrows=nrows)
    if kind == "xml":
        return _read_xml(data, name, nrows=nrows)
    raise ReadError(
        f"{name}: a {t['type'] if t else 'file'} cannot be read from inside an archive or a folder"
    )


def _head_bytes(data: bytes) -> bytes:
    if len(data) <= PREVIEW_BYTES:
        return data
    cut = data[:PREVIEW_BYTES]
    return cut[: cut.rfind(b"\n") + 1] or cut


def _combine(readings: list[Reading], name: str, kind: str) -> Reading:
    """Several members as one ledger, each row naming its file -- when they share their columns."""
    if all(r.kind == "ubl" for r in readings):
        df = pd.concat([r.frame for r in readings], ignore_index=True)
        r = Reading(df, name, "ubl", open_only=True, members=[x.source for x in readings])
        r.found.append(f"{len(readings)} UBL e-invoices")
        return r
    cols = {tuple(r.frame.columns) for r in readings}
    if len(cols) == 1:
        df = pd.concat([r.frame.assign(source_file=r.source) for r in readings], ignore_index=True)
        out = Reading(
            df,
            name,
            kind,
            members=[x.source for x in readings],
            complete=all(x.complete for x in readings),
        )
        out.found.append(
            f"{len(readings)} files with the same columns, read as one ledger; each row names its file"
        )
        for x in readings:
            out.found += [f"{x.source}: {f}" for f in x.found]
        return out
    first = readings[0]
    first.needs["members"] = [x.source for x in readings]
    first.members = [x.source for x in readings]
    first.source = f"{name} / {first.source}"
    return first


def _read_zip(data: bytes, name: str, *, nrows, header_row, sheet, member) -> Reading:
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as e:
        raise ReadError(f"{name} is not a ZIP that can be opened: {e}") from e
    infos = [
        i
        for i in zf.infolist()
        if not i.is_dir()
        and not i.filename.startswith("__MACOSX/")
        and not Path(i.filename).name.startswith(".")
    ]
    for i in infos:
        if Path(i.filename).suffix.lower() in _ARCHIVES:
            raise ReadError(
                f"{name} holds another archive ({i.filename}); unpack it and choose the ledger inside"
            )
        if i.file_size > ARCHIVE_CAP_BYTES:
            raise ReadError(
                f"{i.filename} in {name} expands to {i.file_size / 1e9:.1f} GB, over the {ARCHIVE_CAP_BYTES / 1e9:.1f} GB the window reads from an archive"
            )
    usable = [i for i in infos if type_of(i.filename) and not type_of(i.filename).get("declined")]
    if member is not None:
        usable = [i for i in usable if i.filename == member or Path(i.filename).name == member]
    if not usable:
        raise ReadError(f"{name} holds no file of a type the window reads")
    readings = [
        _dispatch(
            zf.read(i), Path(i.filename).name, nrows=nrows, header_row=header_row, sheet=sheet
        )
        for i in usable
    ]
    out = readings[0] if len(readings) == 1 else _combine(readings, name, "zip")
    out.found.insert(0, f"read from the ZIP {name}, in memory")
    out.bytes_read = len(data)
    return out


def _read_gzip(data: bytes, name: str, *, nrows, header_row, sheet) -> Reading:
    inner = name[: -len(".gz")] if name.lower().endswith(".gz") else name
    out = io.BytesIO()
    with gzip.GzipFile(fileobj=io.BytesIO(data)) as g:
        while chunk := g.read(1 << 20):
            out.write(chunk)
            if out.tell() > ARCHIVE_CAP_BYTES:
                raise ReadError(f"{name} expands to more than {ARCHIVE_CAP_BYTES / 1e9:.1f} GB")
    r = _dispatch(out.getvalue(), inner, nrows=nrows, header_row=header_row, sheet=sheet)
    r.found.insert(0, f"decompressed {name} in memory")
    return r


def _read_folder(p: Path, *, nrows, header_row, sheet, member) -> Reading:
    files = sorted(
        f
        for f in p.iterdir()
        if f.is_file()
        and not f.name.startswith((".", "~$"))
        and type_of(f)
        and not type_of(f).get("declined")
    )
    if member is not None:
        files = [f for f in files if f.name == member]
    if not files:
        raise ReadError(f"the folder {p.name} holds no file of a type the window reads")
    readings = [
        _read_path(f, nrows=nrows, header_row=header_row, sheet=sheet, member=None, table=None)
        for f in files
    ]
    out = readings[0] if len(readings) == 1 else _combine(readings, p.name, "folder")
    out.found.insert(0, f"the folder {p.name}: {len(files)} file(s)")
    return out


def _read_path(p: Path, *, nrows, header_row, sheet, member, table) -> Reading:
    if p.is_dir():
        return _read_folder(p, nrows=nrows, header_row=header_row, sheet=sheet, member=member)
    if not p.exists():
        raise ReadError(f"there is no file at {p}")
    ok, why = supported(p)
    if not ok:
        raise ReadError(why)
    kind = type_of(p)["kind"]
    if kind == "sqlite":
        return _read_sqlite(p, p.name, nrows=nrows, table=table)
    if kind == "excel":
        return _read_excel(p, p.name, nrows=nrows, header_row=header_row, sheet=sheet)
    if kind == "parquet":
        return _read_parquet(p, p.name, nrows=nrows)
    if kind == "delimited" and nrows:
        with p.open("rb") as fh:
            data = _head_bytes(fh.read(PREVIEW_BYTES))
        r = _read_delimited(data, p.name, nrows=nrows, header_row=header_row, complete=False)
        return r
    data = p.read_bytes()
    if kind == "zip":
        return _read_zip(
            data, p.name, nrows=nrows, header_row=header_row, sheet=sheet, member=member
        )
    if kind == "gzip":
        return _read_gzip(data, p.name, nrows=nrows, header_row=header_row, sheet=sheet)
    return _dispatch(data, p.name, nrows=nrows, header_row=header_row, sheet=sheet)


# --------------------------------------------------------------------------- the corrections


def fields_of(columns: list[str], mapping: dict[str, str] | None) -> dict[str, str]:
    """canonical name -> the column that holds it: the mapping first, then canonical names, then
    the adapter's own suggestions."""
    out: dict[str, str] = {}
    for col, canon in (mapping or {}).items():
        if canon and col in columns:
            out.setdefault(canon, col)
    for col in columns:
        if col in DATE_FIELDS + MONEY_FIELDS + ("invoice_id", "customer_id"):
            out.setdefault(col, col)
    for col, canon in suggest_mapping([c for c in columns if c not in out.values()]).items():
        out.setdefault(canon, col)
    return out


_DMY = re.compile(r"^\s*(\d{1,4})[/.\-](\d{1,2})[/.\-](\d{1,4})(?:[ T].*)?\s*$")
_ISO = re.compile(r"^\s*\d{4}-\d{1,2}-\d{1,2}(?:[ T].*)?\s*$")


def date_order(values: pd.Series) -> str | None:
    """How a column's dates are written: 'iso', 'dmy', 'mdy', 'ymd', 'ambiguous' (no value proves
    which), 'mixed' (values prove both), or None for a column of no such dates."""
    s = values.dropna().astype(str)
    s = s[s.str.strip() != ""]
    if s.empty:
        return None
    if s.str.match(_ISO).all():
        return "iso"
    parts = s.str.extract(_DMY)
    parts = parts.dropna()
    if parts.empty:
        return None
    a, b = parts[0].astype(int), parts[1].astype(int)
    if (parts[0].str.len() == 4).all():
        return "ymd"
    day_first = bool((a > 12).any())
    month_first = bool((b > 12).any())
    if day_first and month_first:
        return "mixed"
    if day_first:
        return "dmy"
    if month_first:
        return "mdy"
    return "ambiguous"


def _to_iso(values: pd.Series, order: str) -> tuple[pd.Series, int]:
    """Dates as YYYY-MM-DD, read in the given order; how many could not be read (left as they were)."""
    s = values.astype("string")
    parts = s.str.extract(_DMY)
    if order == "ymd":
        y, m, d = parts[0], parts[1], parts[2]
    elif order == "dmy":
        d, m, y = parts[0], parts[1], parts[2]
    else:
        m, d, y = parts[0], parts[1], parts[2]
    y = y.where(y.str.len() != 2, "20" + y)
    iso = y.str.zfill(4) + "-" + m.str.zfill(2) + "-" + d.str.zfill(2)
    ok = pd.to_datetime(iso, format="%Y-%m-%d", errors="coerce").notna()
    out = s.where(~ok, iso)
    bad = int((s.notna() & ~ok & ~s.str.match(_ISO).fillna(False)).sum())
    return out.astype(object), bad


_MARKS = re.compile(r"[\s\u00a0\u202f'$£€¥₹]|(?i:\b(?:usd|gbp|eur|aud|cad|nzd|inr|jpy|chf)\b)")
_PLAIN = re.compile(r"^-?\d+(?:\.\d+)?$")
_COMMA_DECIMAL = re.compile(r"^-?\d{1,3}(?:\.\d{3})+,\d+$|^-?\d+,\d{1,2}$")
_POINT_DECIMAL = re.compile(r"^-?\d{1,3}(?:,\d{3})+\.\d+$|^-?\d+\.\d{1,2}$|^-?\d{1,3}(?:,\d{3})+$")


def _money(values: pd.Series) -> tuple[pd.Series, int, int, bool]:
    """Money written as text, as the number it shows; how many were converted, how many could not
    be read, and whether the column writes its decimals with a comma (FL-40)."""
    s = values.astype("string").str.strip()
    filled = s.notna() & (s != "")
    if not filled.any() or s[filled].str.match(_PLAIN).all():
        return values, 0, 0, False
    neg = s.str.match(r"^\(.*\)$").fillna(False) | s.str.endswith("-").fillna(False)
    core = (
        s.str.replace(r"^\((.*)\)$", r"\1", regex=True)
        .str.rstrip("-")
        .str.replace(_MARKS, "", regex=True)
    )
    core = core.str.replace(r"^(-?)\+?", r"\1", regex=True)
    comma = bool(core[filled].str.match(_COMMA_DECIMAL).fillna(False).any()) and not bool(
        core[filled].str.match(_POINT_DECIMAL).fillna(False).any()
    )
    if comma:
        num = core.str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
    else:
        num = core.str.replace(",", "", regex=False)
    num = num.where(~neg, "-" + num.str.lstrip("-"))
    good = num.str.match(_PLAIN).fillna(False)
    out = s.where(~good, num)
    converted = int((good & filled & (num != s)).sum())
    unreadable = int((filled & ~good).sum())
    return out.astype(object), converted, unreadable, comma


def correct(
    reading: Reading,
    mapping: dict[str, str] | None = None,
    *,
    day_first: bool | None = None,
    group_lines: bool = False,
    join_ids: bool = False,
) -> Reading:
    """The corrections the adapter needs, made on a reading, each said in its report."""
    df = reading.frame.copy()
    cols = [str(c) for c in df.columns]
    f = fields_of(cols, mapping)
    # ---------------------------------------------------------------- dates (FL-39)
    ambiguous = []
    for canon in DATE_FIELDS:
        col = f.get(canon)
        if col is None or df[col].dtype.kind == "M":
            continue
        order = date_order(df[col])
        if order in (None, "iso"):
            continue
        if order == "ambiguous":
            if day_first is None:
                ambiguous.append(col)
                continue
            order = "dmy" if day_first else "mdy"
        if order == "mixed":
            order = "dmy" if day_first else ("mdy" if day_first is False else "mixed")
            if order == "mixed":
                reading.converted.append(
                    f"the dates in {col} prove both orders -- some day-first, some month-first -- and were left as written"
                )
                continue
        df[col], bad = _to_iso(df[col], order)
        how = {"dmy": "day-first", "mdy": "month-first", "ymd": "year-first"}[order]
        reading.converted.append(
            f"the dates in {col} are written {how}, and were read that way"
            + (f"; {bad:,} could not be read and are left blank" if bad else "")
        )
    if ambiguous:
        reading.needs["date_order"] = ambiguous
    # ---------------------------------------------------------------- money (FL-40)
    for canon in MONEY_FIELDS:
        col = f.get(canon)
        if col is None or df[col].dtype.kind in "fiu":
            continue
        df[col], conv, bad, comma = _money(df[col])
        if conv or bad:
            reading.converted.append(
                f"{conv:,} amounts in {col} were written as text"
                + (" with a decimal comma" if comma else "")
                + " and were read as the numbers they show"
                + (f"; {bad:,} could not be read and are left blank" if bad else "")
            )
    # ---------------------------------------------------------------- lines and repeated ids (FL-43)
    inv, payer = f.get("invoice_id"), f.get("customer_id")
    if inv is not None and inv in df.columns:
        ids = df[inv].astype("string")
        dup = ids.duplicated(keep=False) & ids.notna()
        if dup.any():
            groups = df[dup].assign(_id=ids[dup])
            if payer is not None and payer in df.columns:
                across = groups.groupby("_id")[payer].nunique()
                across_ids = set(across[across > 1].index)
            else:
                across_ids = set()
            within = groups[~groups["_id"].isin(across_ids)] if across_ids else groups
            amt = f.get("amount")
            line_ids = (
                within.groupby("_id")[amt].nunique().pipe(lambda s: set(s[s > 1].index))
                if amt is not None and amt in df.columns and len(within)
                else set()
            )
            if across_ids:
                if join_ids:
                    df[inv] = np.where(
                        ids.isin(across_ids),
                        df[payer].astype(str) + "/" + ids.astype(str),
                        ids.astype(str),
                    )
                    reading.converted.append(
                        f"{len(across_ids):,} invoice numbers repeat across payers; each was joined to its payer to make one id"
                    )
                else:
                    reading.needs["join_ids"] = (
                        f"{len(across_ids):,} numbers, such as {sorted(across_ids)[0]}"
                    )
            if line_ids:
                if group_lines:
                    df = group_into_invoices(df, f)
                    reading.converted.append(
                        f"rows were grouped into invoices: {len(line_ids):,} invoices had more than one line"
                    )
                else:
                    reading.needs["group_lines"] = (
                        f"{len(line_ids):,} invoices with more than one row"
                    )
    reading.frame = df
    return reading


def group_into_invoices(df: pd.DataFrame, f: dict[str, str]) -> pd.DataFrame:
    """Lines into invoices: amounts summed, the earliest invoice date, the latest payment date,
    everything else as the first line gives it."""
    keys = [c for c in (f.get("customer_id"), f.get("invoice_id")) if c]
    agg: dict[str, Any] = {}
    work = df.copy()
    for canon, how in (
        ("amount", "sum"),
        ("open_amount", "sum"),
        ("inv_dt", "min"),
        ("due_dt", "min"),
        ("pay_dt", "max"),
    ):
        col = f.get(canon)
        if col is None or col in keys or col not in work.columns:
            continue
        if canon in ("amount", "open_amount"):
            work[col] = pd.to_numeric(work[col], errors="coerce")
        else:
            work[col] = pd.to_datetime(work[col], errors="coerce")
        agg[col] = how
    for c in work.columns:
        if c not in keys and c not in agg:
            agg[c] = "first"
    out = work.groupby(keys, dropna=False, sort=False).agg(agg).reset_index()
    for canon in ("inv_dt", "due_dt", "pay_dt"):
        col = f.get(canon)
        if col in out.columns:
            out[col] = out[col].dt.strftime("%Y-%m-%d")
    return out[[c for c in df.columns if c in out.columns]]


# --------------------------------------------------------------------------- the public face


def read(
    source: Path | str,
    *,
    mapping: dict[str, str] | None = None,
    sheet: str | None = None,
    header_row: int | None = None,
    day_first: bool | None = None,
    group_lines: bool = False,
    join_ids: bool = False,
    member: str | None = None,
    table: str | None = None,
    nrows: int | None = None,
) -> Reading:
    """Invoice data of any supported type, read and corrected, with its report."""
    r = _read_path(
        Path(source), nrows=nrows, header_row=header_row, sheet=sheet, member=member, table=table
    )
    return correct(r, mapping, day_first=day_first, group_lines=group_lines, join_ids=join_ids)


def preview(source: Path | str, rows: int = 20, **choices: Any) -> Reading:
    """The first rows only, as read() would read them (FL-51)."""
    return read(source, nrows=rows, **choices)


def read_pasted(text: str, **choices: Any) -> Reading:
    """Rows pasted from a spreadsheet: tab-separated, as a spreadsheet copies them."""
    if not text.strip():
        raise ReadError("nothing was pasted")
    df, found, h, d = _frame_from_text(
        text.strip("\n"), nrows=None, header_row=choices.pop("header_row", None)
    )
    r = Reading(
        df, "pasted rows", "pasted", found=found, header_row=h, bytes_read=len(text.encode("utf-8"))
    )
    mapping = choices.pop("mapping", None)
    return correct(
        r,
        mapping,
        **{k: v for k, v in choices.items() if k in ("day_first", "group_lines", "join_ids")},
    )


def columns(source: Path | str, **choices: Any) -> list[str]:
    """The column names a mapping is written from."""
    return [str(c) for c in preview(source, rows=5, **choices).frame.columns]


def digest(source: Path | str) -> str:
    """A file's sha256, as the store has always computed it; a folder's, over its files' names and
    bytes, so the same folder is never run twice."""
    p = Path(source)
    if p.is_dir():
        h = hashlib.sha256()
        for f in sorted(x for x in p.iterdir() if x.is_file() and type_of(x)):
            h.update(f.name.encode("utf-8") + b"\0")
            h.update(hashlib.sha256(f.read_bytes()).digest())
        return h.hexdigest()
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def source_for(
    path: Path | str,
    mapping: dict[str, str] | None = None,
    *,
    day_first: bool | None = None,
    group_lines: bool = False,
    join_ids: bool = False,
    sheet: str | None = None,
    header_row: int | None = None,
    member: str | None = None,
    table: str | None = None,
) -> tuple[Path | pd.DataFrame, Reading | None]:
    """What the adapter is given: the path itself for an export it has always read and that needs
    no correction -- so a team's ids, and every past list's join to its outcomes, are unchanged --
    and otherwise the frame read and corrected here, with its report."""
    p = Path(path)
    choices = dict(sheet=sheet, header_row=header_row, member=member, table=table)
    asked = (
        day_first is not None
        or group_lines
        or join_ids
        or any(v is not None for v in choices.values())
    )
    suffix = p.suffix.lower()
    if p.is_file() and suffix in ADAPTER_NATIVE and not asked and supported(p)[0]:
        sample = read(p, mapping=mapping, nrows=SAMPLE_ROWS)
        # read as the adapter has always read it: its own delimiter, UTF-8, the header on row one,
        # the first sheet -- and nothing to correct in its dates or its money
        native = (
            sample.header_row == 0 and not sample.converted and "date_order" not in sample.needs
        )
        if sample.kind == "delimited":
            native = (
                native
                and sample.encoding == "utf-8-sig"
                and sample.delimiter == ("," if suffix == ".csv" else "	")
            )
        if sample.kind == "excel":
            native = native and sample.sheet == (sample.sheets or [None])[0]
        if native:
            return p, sample
    r = read(
        p,
        mapping=mapping,
        day_first=day_first,
        group_lines=group_lines,
        join_ids=join_ids,
        **choices,
    )
    if "members" in r.needs or "table" in r.needs:
        pick = "members" if "members" in r.needs else "table"
        raise ReadError(
            f"{p.name} holds more than one ledger ({_list(r.needs[pick])}); choose one"
            + (" with --member" if pick == "members" else " with --table")
        )
    return r.frame, r


__all__ = [
    "ADAPTER_NATIVE",
    "FILE_TYPES",
    "ReadError",
    "Reading",
    "columns",
    "correct",
    "date_order",
    "digest",
    "fields_of",
    "group_into_invoices",
    "preview",
    "read",
    "read_pasted",
    "source_for",
    "supported",
    "type_of",
    "ubl_row",
]
