"""Pandera schemas for the cleaned B2B-7 frames.

Every loader in shironeko.data.loaders validates its output against one of these before
returning it, so a silently broken download or a changed column cannot reach the models.
"""

from __future__ import annotations

import pandera.pandas as pa
from pandera.pandas import Check, Column, DataFrameSchema

IBM_SCHEMA = DataFrameSchema(
    {
        "customerID": Column(str, nullable=False),
        "InvoiceDate": Column("datetime64[ns]", nullable=False),
        "DueDate": Column("datetime64[ns]", nullable=False),
        "SettledDate": Column("datetime64[ns]", nullable=False),
        "InvoiceAmount": Column(float, Check.gt(0), nullable=False),
        "Disputed": Column(str, Check.isin(["Yes", "No"])),
        "PaperlessBill": Column(str, Check.isin(["Paper", "Electronic"])),
        "DaysToSettle": Column(int, Check.ge(0)),
        "DaysLate": Column(int, Check.ge(0)),
        "late": Column(int, Check.isin([0, 1])),
    },
    checks=[
        Check(lambda df: (df.DueDate >= df.InvoiceDate).all(), error="due before invoice"),
        Check(lambda df: (df.SettledDate >= df.InvoiceDate).all(), error="settled before invoice"),
        Check(
            lambda df: ((df.SettledDate - df.DueDate).dt.days.clip(lower=0) == df.DaysLate).all(),
            error="DaysLate inconsistent with dates",
        ),
    ],
    strict=False,
    coerce=True,
)

UK_SCHEMA = DataFrameSchema(
    {
        "cnum": Column(str, nullable=False),
        "end": Column("datetime64[ns]", nullable=False),
        "avg_days": Column(float, Check.in_range(0, 365)),
        "pct_late": Column(float, Check.in_range(0, 100)),
        "pct_30": Column(float, Check.in_range(0, 100), nullable=True),
        "pct_60p": Column(float, Check.in_range(0, 100), nullable=True),
        "pct_dispute": Column(float, Check.in_range(0, 100), nullable=True),
        "terms_short": Column(float, Check.in_range(0, 400), nullable=True),
        "einv": Column(int, Check.isin([0, 1])),
        "scf": Column(int, Check.isin([0, 1])),
        "code_any": Column(int, Check.isin([0, 1])),
    },
    checks=[
        Check(
            lambda df: df.end.between("2017-01-01", "2026-12-31").all(),
            error="period end outside 2017-2026",
        ),
    ],
    strict=False,
    coerce=True,
)

OK_SCHEMA = DataFrameSchema(
    {
        "agency": Column(str, nullable=False),
        "vendor": Column(str, nullable=False),
        "inv_dt": Column("datetime64[ns]", nullable=False),
        "pay_dt": Column("datetime64[ns]", nullable=False),
        "amt": Column(float, Check.gt(0)),
        "days": Column(int, Check.in_range(0, 365)),
        "late30": Column(int, Check.isin([0, 1])),
        "late45": Column(int, Check.isin([0, 1])),
    },
    checks=[
        Check(lambda df: (df.pay_dt >= df.inv_dt).all(), error="paid before invoiced"),
        Check(
            lambda df: ((df.pay_dt - df.inv_dt).dt.days == df.days).all(), error="days inconsistent"
        ),
    ],
    strict=False,
    coerce=True,
)

AU_SCHEMA = DataFrameSchema(
    {
        "abn": Column(str, nullable=False),
        "end": Column("datetime64[ns]", nullable=False),
        "pct_30": Column(float, Check.in_range(0, 100)),
        "pct_31_60": Column(float, Check.in_range(0, 100), nullable=True),
        "pct_60p": Column(float, Check.in_range(0, 100)),
        "terms": Column(float, Check.in_range(0, 400), nullable=True),
        "scf": Column(int, Check.isin([0, 1])),
        "scheme": Column(str, Check.isin(["historical", "standard"])),
    },
    checks=[
        Check(
            lambda df: df.end.between("2020-01-01", "2027-12-31").all(),
            error="period end outside 2020-2027",
        ),
    ],
    strict=False,
    coerce=True,
)

__all__ = ["IBM_SCHEMA", "UK_SCHEMA", "OK_SCHEMA", "AU_SCHEMA", "pa"]
