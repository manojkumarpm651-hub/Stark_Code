# ruff: noqa: E501
"""Render evidence/README.md and evidence/VERIFICATION.md from evidence/verification.json.

Kept separate from b2b7_evidence.py so the markdown can be regenerated without re-hashing
530 MB. Both files are generated: nothing in the evidence folder is typed by hand.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/data/b2b7_evidence_readme.py"
"""

from __future__ import annotations

import json

from shironeko.paths import PROJECT_ROOT

EVID = PROJECT_ROOT / "evidence"
V = json.loads((EVID / "verification.json").read_text(encoding="utf-8"))

NAMES = {
    "uk_ppr": "UK Payment Practices and Performance Reporting",
    "us_ap": "State of Oklahoma vendor payments, FY2019",
    "au_ptrs": "Australian Payment Times Reports Register",
    "ibm_ar": "IBM Watson Analytics accounts-receivable sample",
}
GRAIN = {
    "uk_ppr": "one row per company per six-month reporting period",
    "us_ap": "one row per invoice (payment lines aggregated to vouchers)",
    "au_ptrs": "one row per reporting entity per period",
    "ibm_ar": "one row per invoice",
}
WHY = {
    "uk_ppr": "The only large real source of payer behaviour over time. Establishes that lateness persists, and measures the terms, payment-code and transparency effects.",
    "us_ap": "The only large real invoice-level source. Every real-data model result, calibration finding and unseen-payer figure comes from it.",
    "au_ptrs": "Independent replication of the UK findings in a second country and scheme, and the only source built to detect late payment to small business.",
    "ibm_ar": "The only invoice-level source with a real agreed due date and a dispute flag. Proves the modelling pattern; its effect sizes are evidence of nothing.",
}


def main() -> None:
    files, samples, loaded = V["files"], V["samples"], V["loaded"]
    verified = sum(1 for f in files if f["state"] == "VERIFIED")

    # ---------------------------------------------------------------- README.md
    L = []
    L.append("# Evidence\n")
    L.append(
        "Proof of the data this project required and used.\n\n"
        "The raw data is **529.7 MB across 7 files** and is deliberately never committed: it is "
        "large, it is obtainable from its publishers, and one of the four sources must not be "
        "redistributed. What *is* committed is everything needed to verify it without holding it — "
        "a checksum per file, a column-level profile of what each one contains after the project's "
        "own loader has read it, and a small licensed extract from the three sources whose licence "
        "permits one.\n"
    )
    L.append(f"All figures below are generated from `verification.json` on {V['generated']}.\n")

    L.append("## Verification\n")
    L.append(
        f"**{verified} of {len(files)} files verified**"
        + ("" if V["all_files_verified"] else " — **a mismatch is recorded below**")
        + ". Each file was re-hashed at generation time and compared with "
        "`data/raw/b2b7/MANIFEST.json`, which recorded it at download.\n"
    )
    L.append("| File | Bytes | SHA-256 matches | Downloaded | State |")
    L.append("|---|---:|:---:|---|---|")
    for f in files:
        ok = "yes" if f.get("actual_sha256") == f.get("manifest_sha256") else "**no**"
        L.append(
            f"| `{f['file']}` | {f.get('actual_bytes', 0):,} | {ok} | {f.get('downloaded', '?')} | {f['state']} |"
        )
    L.append("")
    L.append(
        "Re-run the check at any time — it reads the raw data and writes this folder:\n\n"
        "```powershell\n"
        "..\\Dependencies\\.venv\\Scripts\\python.exe scripts\\b2b7_evidence.py\n"
        "..\\Dependencies\\.venv\\Scripts\\python.exe scripts\\b2b7_evidence_readme.py\n"
        "```\n"
    )

    L.append("## The four sources\n")
    for key in ("uk_ppr", "us_ap", "au_ptrs", "ibm_ar"):
        s, lo = samples[key], loaded[key]
        L.append(f"### {NAMES[key]}\n")
        L.append(f"- **Grain** — {GRAIN[key]}")
        L.append(f"- **After loading** — {lo['rows']:,} rows, {lo['columns']} columns")
        L.append(f"- **Why the project needs it** — {WHY[key]}")
        L.append(f"- **Profile** — [`profiles/{key}.json`](profiles/{key}.json)")
        if s["published"]:
            L.append(
                f"- **Extract** — [`{s['file']}`](<{s['file']}>), {s['rows']} rows\n"
                f"- **Licence and attribution** — {s['attribution']}"
            )
        else:
            L.append(f"- **Extract** — none published. {s['reason']}")
        L.append("")

    L.append("## What is deliberately not here\n")
    L.append(
        "- **The raw files.** 529.7 MB, obtainable from the publishers recorded in the manifest, "
        "and git is the wrong place for them. The checksums above are what make the committed "
        "results checkable.\n"
        "- **Any extract of the IBM sample.** Our own manifest classifies it as demonstration data "
        "with no licence stated on the mirror it came from, so it gets a checksum and a profile "
        "and no rows. A profile describes; an extract redistributes.\n"
        "- **Interim caches and the trained model.** Regenerable from the raw data by one command, "
        "and so not evidence of anything the pipeline does not already prove.\n"
    )

    L.append("## The figures each phase published, and where each came from\n")
    L.append(
        "Phase A1 required **no new data** — both its steps correct something already published "
        "using analysis already run. Phase A2 required 2.18 GB of it. Either way the point is "
        "the same: every figure traces back to the file and key it came from, so a claim in a "
        "document can be followed to the data instead of taken on trust.\n"
    )
    L.append(
        "Until Audit 03 (V-4) this section covered A1 alone, and so did the checksums: the "
        "folder proved the data behind the oldest phase and none of the series every finding "
        "since rests on. A folder whose job is to say which data was used had stopped covering "
        "the data being used.\n"
    )
    traced = {**V["a1_inputs"], **V.get("phase_inputs", {})}
    for step, body in traced.items():
        title = step.replace("_", " ").replace("step ", "Step ").strip()
        L.append(f"### {title}\n")
        L.append(
            f"- **Source dataset** — {NAMES.get(body['source_dataset'], body['source_dataset'])}"
        )
        L.append(f"- **New data required** — {body['new_data_required']}")
        if body.get("root_cause"):
            L.append(f"- **Why it was still wrong** — {body['root_cause']}")
        L.append("")
        L.append("| Figure | Value | Traced to |")
        L.append("|---|---|---|")
        for name, rec in body["figures"].items():
            L.append(f"| {name.replace('_', ' ')} | `{rec['value']}` | `{rec['from']}` |")
        L.append("")

    (EVID / "README.md").write_text("\n".join(L), encoding="utf-8")

    # ---------------------------------------------------------------- VERIFICATION.md
    M = ["# Verification log\n"]
    series = V.get("series", {})
    s_files = series.get("files", [])
    s_verified = sum(1 for f in s_files if f["state"] == "VERIFIED")
    M.append(
        f"Generated {V['generated']}. {verified + s_verified}/{len(files) + len(s_files)} files "
        f"verified, {V['raw_bytes_total'] / 1e9:.2f} GB total — "
        f"{V['raw_bytes_by_part']['four_datasets'] / 1e6:.1f} MB across the four datasets and "
        f"{V['raw_bytes_by_part']['fiscal_year_series'] / 1e9:.2f} GB in the fiscal-year series. "
        "Machine-readable form, including every series checksum: `verification.json`.\n"
    )
    M.append("## Checksums\n")
    for f in files:
        M.append(f"### `{f['file']}`\n")
        M.append(f"- dataset: `{f['dataset']}`")
        M.append(f"- state: **{f['state']}**")
        M.append(
            f"- bytes: manifest `{f.get('manifest_bytes'):,}` / actual `{f.get('actual_bytes'):,}`"
        )
        M.append(f"- sha256 (manifest): `{f.get('manifest_sha256')}`")
        M.append(f"- sha256 (recomputed): `{f.get('actual_sha256')}`")
        M.append(f"- rows at download: `{f.get('manifest_rows')}`")
        M.append("")
    if s_files:
        M.append("## The fiscal-year series\n")
        M.append(
            f"{len(s_files)} files acquired for phase A2 under "
            f"{series['licence'].rstrip('.')}. Checksums for "
            "each are in `verification.json` rather than listed here; what matters at this level "
            "is which years are in the study and which are not.\n"
        )
        M.append("| Fiscal year | Files | Bytes | Layout | In the study |")
        M.append("|---|---:|---:|---|---|")
        for fy, rec in sorted(series["by_fiscal_year"].items()):
            M.append(
                f"| FY{fy} | {rec['files']} | {rec['bytes']:,} | `{rec['layout']}` | "
                f"{'yes' if rec['in_the_study'] else '**no**'} |"
            )
        held = series.get("fy2019_held_elsewhere", {})
        for fy in held:
            M.append(f"| FY{fy} | — | — | `quarterly_29col` | yes, held in the main manifest |")
        M.append("")
        on_disk = {str(f["fiscal_year"]) for f in s_files}
        for fy, reason in series.get("exclusion_reasons", {}).items():
            verb = "is held and excluded" if str(fy) in on_disk else "was never downloaded"
            text = reason[0].upper() + reason[1:] if reason else ""
            M.append(f"**FY{fy} {verb}.** {text}\n")
        M.append(
            "The years disqualified on inspection are kept on disk rather than deleted, "
            "because the evidence for a disqualification is the file that was disqualified. The "
            "years ruled out at discovery were never fetched, so there is nothing to keep. Of "
            f"the "
            f"{series['bytes_total'] / 1e9:.2f} GB, "
            f"{series['bytes_in_the_study'] / 1e9:.2f} GB is in the study.\n"
        )

    M.append("## What loading them produces\n")
    M.append("| Dataset | Rows after loading | Columns | Profile |")
    M.append("|---|---:|---:|---|")
    for key, lo in loaded.items():
        M.append(f"| {NAMES[key]} | {lo['rows']:,} | {lo['columns']} | `profiles/{key}.json` |")
    if sp := V.get("series_profile"):
        M.append(
            f"| State of Oklahoma vendor payments, FY2017–FY2021 | {sp['rows']:,} | "
            f"{sp['columns']} | `profiles/us_ap_series.json` |"
        )
    M.append(
        "\nRow counts differ from the download counts because each loader drops what it cannot "
        "use and records why in its cleaning ledger — cancelled vouchers, missing dates, "
        "non-positive amounts, reports with empty payment-time bins. Every profile carries that "
        "ledger, so nothing is dropped silently.\n"
    )
    if sp := V.get("series_profile"):
        M.append("### The series, by fiscal year\n")
        M.append("| Fiscal year | Invoices | Payees | Late rate | Withheld payee share |")
        M.append("|---|---:|---:|---:|---:|")
        for fy, rec in sorted(sp["per_fiscal_year"].items()):
            M.append(
                f"| FY{fy} | {rec['invoices']:,} | {rec['payees']:,} | "
                f"{rec['late45_rate']:.4f} | {rec['withheld_payee_share']:.4f} |"
            )
        M.append(
            "\nRead through `load_ok_series`, which is what proves the two published layouts "
            "harmonise into one frame rather than merely that the files are intact.\n"
        )
    (EVID / "VERIFICATION.md").write_text("\n".join(M), encoding="utf-8")

    print(f"wrote {EVID / 'README.md'} and {EVID / 'VERIFICATION.md'}")


if __name__ == "__main__":
    main()
