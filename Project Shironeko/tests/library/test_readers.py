# ruff: noqa: E501
"""The readers (C-16, step 50): every supported type into the same frame, and what the design check
found the adapter reads wrongly (FL-38 to FL-44, FL-51, FL-53) put right before it arrives."""

from __future__ import annotations

import gzip
import importlib.util
import json
import sqlite3
import zipfile
from pathlib import Path

import pandas as pd
import pytest
from shironeko.data import readers as R

LEDGER = pd.DataFrame(
    {
        "invoice_no": ["0042", "0043", "0044", "0045"],
        "customer": ["A", "B", "A", "C"],
        "invoice_date": ["2025-01-03", "2025-01-04", "2025-02-01", "2025-02-11"],
        "payment_date": ["2025-02-01", "2025-03-01", "", "2025-02-20"],
        "amount": ["100.5", "200", "50.25", "75"],
    }
)


def _write_all(tmp: Path, df: pd.DataFrame) -> dict[str, Path]:
    out = {}
    out["csv"] = tmp / "l.csv"
    df.to_csv(out["csv"], index=False)
    out["tsv"] = tmp / "l.tsv"
    df.to_csv(out["tsv"], index=False, sep="\t")
    out["xlsx"] = tmp / "l.xlsx"
    df.to_excel(out["xlsx"], index=False)
    out["parquet"] = tmp / "l.parquet"
    df.to_parquet(out["parquet"], index=False)
    out["feather"] = tmp / "l.feather"
    df.to_feather(out["feather"])
    recs = df.to_dict("records")
    out["json"] = tmp / "l.json"
    out["json"].write_text(json.dumps({"invoices": recs}), encoding="utf-8")
    out["jsonl"] = tmp / "l.jsonl"
    out["jsonl"].write_text("\n".join(json.dumps(r) for r in recs), encoding="utf-8")
    out["xml"] = tmp / "l.xml"
    out["xml"].write_text(
        "<ledger>"
        + "".join(
            "<invoice>" + "".join(f"<{k}>{v}</{k}>" for k, v in r.items()) + "</invoice>"
            for r in recs
        )
        + "</ledger>",
        encoding="utf-8",
    )
    out["sqlite"] = tmp / "l.db"
    con = sqlite3.connect(out["sqlite"])
    df.to_sql("invoices", con, index=False)
    con.close()
    out["zip"] = tmp / "l.zip"
    with zipfile.ZipFile(out["zip"], "w") as z:
        z.write(out["csv"], "inside/l.csv")
    out["gz"] = tmp / "l.csv.gz"
    out["gz"].write_bytes(gzip.compress(out["csv"].read_bytes()))
    return out


def _as_text(df: pd.DataFrame) -> pd.DataFrame:
    return df.fillna("").astype(str).replace({"None": "", "nan": ""}).reset_index(drop=True)


def test_every_supported_type_reads_into_the_same_frame(tmp_path):
    files = _write_all(tmp_path, LEDGER)
    want = _as_text(LEDGER)
    for kind, path in files.items():
        got = _as_text(R.read(path).frame[list(LEDGER.columns)])
        pd.testing.assert_frame_equal(got, want, obj=kind)


def test_an_export_the_adapter_always_read_reaches_it_unchanged(tmp_path):
    """The path itself, for every type the adapter has always read and that needs no correction:
    its ids, and every past list's join to its outcomes, stay exactly as they were."""
    files = _write_all(tmp_path, LEDGER)
    for kind in ("csv", "tsv", "xlsx", "parquet"):
        source, _ = R.source_for(files[kind])
        assert isinstance(source, Path), kind
    for kind in ("json", "xml", "sqlite", "zip", "gz", "feather"):
        source, _ = R.source_for(files[kind])
        assert isinstance(source, pd.DataFrame), kind


def test_the_cycle_reads_an_export_of_every_supported_type(exporter, tmp_path):
    from shironeko.cycle import run_cycle

    f, mapping = exporter("2024-12-31", name="as_csv.csv")
    text = pd.read_csv(f, dtype=str)
    as_json = tmp_path / "as_json.json"
    as_json.write_text(json.dumps(text.fillna("").to_dict("records")), encoding="utf-8")
    as_xlsx = tmp_path / "as_xlsx.xlsx"
    text.to_excel(as_xlsx, index=False)
    lists = {}
    for name, path in (("csv", f), ("json", as_json), ("xlsx", as_xlsx)):
        report = run_cycle(path, mapping, tmp_path / f"store_{name}")
        assert report.status == "list written", (name, report.refused)
        lists[name] = report
    assert lists["csv"].rows == lists["json"].rows == lists["xlsx"].rows
    assert lists["csv"].as_of == lists["json"].as_of == lists["xlsx"].as_of


def test_a_folder_is_read_as_one_ledger(tmp_path):
    folder = tmp_path / "monthly"
    folder.mkdir()
    for i, chunk in enumerate((LEDGER.iloc[:2], LEDGER.iloc[2:3], LEDGER.iloc[3:])):
        chunk.to_csv(folder / f"month_{i + 1}.csv", index=False)
    r = R.read(folder)
    assert len(r.frame) == len(LEDGER)
    assert set(r.frame.source_file) == {"month_1.csv", "month_2.csv", "month_3.csv"}
    assert r.members == ["month_1.csv", "month_2.csv", "month_3.csv"]


def test_pasted_rows_read_as_the_tab_separated_file_they_came_from(tmp_path):
    tsv = tmp_path / "l.tsv"
    LEDGER.to_csv(tsv, index=False, sep="\t")
    pasted = R.read_pasted(tsv.read_text(encoding="utf-8"))
    pd.testing.assert_frame_equal(_as_text(pasted.frame), _as_text(R.read(tsv).frame))


def test_a_files_digest_is_the_one_the_store_has_always_used(tmp_path):
    from shironeko.cycles import sha256_of

    f = _write_all(tmp_path, LEDGER)["csv"]
    assert R.digest(f) == sha256_of(f)
    folder = tmp_path / "d"
    folder.mkdir()
    LEDGER.to_csv(folder / "a.csv", index=False)
    first = R.digest(folder)
    LEDGER.iloc[:2].to_csv(folder / "a.csv", index=False)
    assert R.digest(folder) != first


def test_a_type_this_installation_cannot_read_is_refused_with_what_to_export(tmp_path):
    from shironeko.cycle import run_cycle

    for ext, package in ((".xls", "xlrd"), (".ods", "odfpy")):
        if importlib.util.find_spec(package) is None:
            ok, why = R.supported(f"ledger{ext}")
            assert not ok and ".xlsx" in why and ".csv" in why
    ok, why = R.supported("invoice.pdf")
    assert not ok and "ledger" in why and "Claude" in why
    pdf = tmp_path / "invoice.pdf"
    pdf.write_bytes(b"%PDF-1.4 not a ledger")
    report = run_cycle(pdf, None, tmp_path / "store")
    assert report.status == "refused" and "ledger" in report.refused


def test_day_first_dates_are_read_day_first_and_an_unproven_order_is_asked(tmp_path):
    f = tmp_path / "uk.csv"
    f.write_text(
        "invoice_no,customer,invoice_date,payment_date,amount\n"
        "1,A,03/04/2025,13/05/2025,10\n2,B,15/04/2025,02/05/2025,20\n",
        encoding="utf-8",
    )
    r = R.read(f)
    assert list(r.frame.invoice_date) == ["2025-04-03", "2025-04-15"]
    assert list(r.frame.payment_date) == ["2025-05-13", "2025-05-02"]
    unsure = tmp_path / "unsure.csv"
    unsure.write_text(
        "invoice_no,customer,invoice_date,amount\n1,A,03/04/2025,10\n2,B,05/06/2025,20\n",
        encoding="utf-8",
    )
    r = R.read(unsure)
    assert r.needs["date_order"] == ["invoice_date"]
    told = R.read(unsure, day_first=True)
    assert list(told.frame.invoice_date) == ["2025-04-03", "2025-06-05"]
    assert "date_order" not in told.needs


def test_money_written_as_text_is_read_as_the_number_it_shows(tmp_path):
    f = tmp_path / "money.csv"
    f.write_text(
        'invoice_no,customer,invoice_date,amount\n1,A,2025-01-01,"$1,234.50"\n'
        "2,A,2025-01-02,(120.00)\n3,B,2025-01-03,£99\n4,B,2025-01-04,TBC\n",
        encoding="utf-8",
    )
    r = R.read(f)
    assert list(r.frame.amount[:3]) == ["1234.50", "-120.00", "99"]
    assert r.frame.amount[3] == "TBC"  # counted as unreadable, never invented
    assert any("could not be read" in c for c in r.converted)
    eu = tmp_path / "eu.csv"
    eu.write_text(
        "invoice_no;customer;invoice_date;amount\n1;A;2025-01-01;1.234,56\n2;A;2025-01-02;12,5\n",
        encoding="utf-8",
    )
    assert list(R.read(eu).frame.amount) == ["1234.56", "12.5"]


def test_a_semicolon_export_in_a_windows_encoding_reads_like_its_comma_twin(tmp_path):
    rows = [("1", "Müller", "2025-01-03", "10.5"), ("2", "Café Ltd", "2025-01-04", "20")]
    comma = tmp_path / "comma.csv"
    comma.write_text(
        "invoice_no,customer,invoice_date,amount\n" + "\n".join(",".join(r) for r in rows),
        encoding="utf-8",
    )
    semi = tmp_path / "semi.csv"
    semi.write_bytes(
        ("invoice_no;customer;invoice_date;amount\n" + "\n".join(";".join(r) for r in rows)).encode(
            "cp1252"
        )
    )
    a, b = R.read(comma), R.read(semi)
    pd.testing.assert_frame_equal(_as_text(a.frame), _as_text(b.frame))
    assert b.encoding == "cp1252" and b.delimiter == ";"


def test_the_ledger_sheet_and_its_header_row_are_found_in_a_report_style_workbook(tmp_path):
    f = tmp_path / "report.xlsx"
    with pd.ExcelWriter(f) as w:
        pd.DataFrame({"Summary": ["Total", "Count"], "Value": [425.75, 4]}).to_excel(
            w, sheet_name="Summary", index=False
        )
        title = pd.DataFrame([["Aged debtors report"], ["as at 30/09/2025"], [""]])
        title.to_excel(w, sheet_name="Ledger", index=False, header=False)
        LEDGER.to_excel(w, sheet_name="Ledger", index=False, startrow=3)
    r = R.read(f)
    assert r.sheet == "Ledger" and r.header_row == 3
    assert list(r.frame.columns) == list(LEDGER.columns)
    assert len(r.frame) == len(LEDGER)


def test_line_level_rows_are_grouped_into_invoices_when_asked_and_counted_when_not(tmp_path):
    f = tmp_path / "lines.csv"
    f.write_text(
        "invoice_no,customer,invoice_date,payment_date,amount\n"
        "7,A,2025-01-03,2025-02-01,10\n7,A,2025-01-03,2025-02-05,15\n8,A,2025-01-04,2025-02-01,5\n"
        "1,B,2025-01-05,2025-02-01,40\n1,C,2025-01-06,2025-02-02,60\n",
        encoding="utf-8",
    )
    r = R.read(f)
    assert "group_lines" in r.needs and "join_ids" in r.needs
    grouped = R.read(f, group_lines=True, join_ids=True)
    g = grouped.frame.set_index("invoice_no")
    assert float(g.loc["7", "amount"]) == 25.0
    assert g.loc["7", "payment_date"] == "2025-02-05"
    assert {"B/1", "C/1"} <= set(g.index)
    assert "group_lines" not in grouped.needs and "join_ids" not in grouped.needs


UBL = """<?xml version="1.0" encoding="UTF-8"?>
<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
 xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
 xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">
  <cbc:ID>{id}</cbc:ID>
  <cbc:IssueDate>2026-09-01</cbc:IssueDate>
  <cbc:DueDate>2026-10-01</cbc:DueDate>
  <cbc:DocumentCurrencyCode>EUR</cbc:DocumentCurrencyCode>
  <cac:AccountingSupplierParty><cac:Party><cac:PartyName><cbc:Name>Seller BV</cbc:Name></cac:PartyName></cac:Party></cac:AccountingSupplierParty>
  <cac:AccountingCustomerParty><cac:Party><cac:PartyIdentification><cbc:ID>{buyer}</cbc:ID></cac:PartyIdentification><cac:PartyName><cbc:Name>Buyer Ltd</cbc:Name></cac:PartyName></cac:Party></cac:AccountingCustomerParty>
  <cac:LegalMonetaryTotal><cbc:PayableAmount currencyID="EUR">{amount}</cbc:PayableAmount></cac:LegalMonetaryTotal>
</Invoice>"""


def test_e_invoices_are_read_as_open_invoices_and_say_what_that_means(tmp_path):
    folder = tmp_path / "einvoices"
    folder.mkdir()
    for i, (buyer, amount) in enumerate((("B-7", "1210.00"), ("B-9", "99.50"))):
        (folder / f"inv{i}.xml").write_text(
            UBL.format(id=f"INV-{i}", buyer=buyer, amount=amount), encoding="utf-8"
        )
    r = R.read(folder)
    assert r.kind == "ubl" and r.open_only
    rows = r.frame.set_index("invoice_id")
    assert rows.loc["INV-0", "customer_id"] == "B-7"
    assert rows.loc["INV-1", "amount"] == 99.5
    assert rows.loc["INV-0", "due_dt"] == "2026-10-01" and rows.loc["INV-0", "currency"] == "EUR"
    assert "pay_dt" not in r.frame.columns
    assert any("cannot train" in n for n in r.notes())


def test_a_preview_reads_only_the_first_rows(tmp_path):
    big = pd.DataFrame(
        {
            "invoice_no": range(200_000),
            "customer": "A",
            "invoice_date": "2025-01-01",
            "amount": 1.0,
        }
    )
    f = tmp_path / "big.csv"
    big.to_csv(f, index=False)
    r = R.preview(f, rows=20)
    assert len(r.frame) == 20 and not r.complete
    assert r.bytes_read <= R.PREVIEW_BYTES < f.stat().st_size


def test_a_zip_is_read_in_memory_and_its_members_are_named(tmp_path, monkeypatch):
    LEDGER.to_csv(tmp_path / "a.csv", index=False)
    LEDGER.to_csv(tmp_path / "b.csv", index=False)
    z = tmp_path / "two.zip"
    with zipfile.ZipFile(z, "w") as w:
        w.write(tmp_path / "a.csv", "a.csv")
        w.write(tmp_path / "b.csv", "b.csv")
    before = sorted(p.name for p in tmp_path.rglob("*"))
    r = R.read(z)
    assert sorted(p.name for p in tmp_path.rglob("*")) == before  # nothing extracted to disk
    assert r.members == ["a.csv", "b.csv"] and len(r.frame) == 2 * len(LEDGER)
    nested = tmp_path / "nested.zip"
    with zipfile.ZipFile(nested, "w") as w:
        w.write(z, "inner.zip")
    with pytest.raises(R.ReadError, match="another archive"):
        R.read(nested)
    monkeypatch.setattr(R, "ARCHIVE_CAP_BYTES", 10)
    with pytest.raises(R.ReadError, match="expands"):
        R.read(z)
