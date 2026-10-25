# ruff: noqa: E501
"""The generic invoice-ledger contract: the shape a supplier's export has to reach.

The four schemas in ``shironeko.data.schemas`` are shaped to named sources -- IBM's sample, the
UK and Australian registers, Oklahoma's payment file. None of them is the shape an
accounts-receivable export arrives in, so none can be handed to a reader. This module is the
shape the model actually consumes, stated as a contract that a supplier can be asked to meet.

The design problem is which fields are required. Of the eight field groups a partner ledger was
specified to carry (roadmap.json, ``partner_fields``), the four the model would most like to have
are the four public data barely carries: contact events and credit control appear in no public
source at all, agreed terms in one (two of Los Angeles's three payment systems, Feasibility 02),
and purchase-order dates in part of one (a purchase-order number in Oklahoma's files). When this
was written, on 16 October, all four were missing everywhere. A schema that required them would
reject nearly every export in existence. So the required set is the minimum that still produces
an honest label, and everything else is optional with a declared fallback and a named cost.

One thing is deliberately not optional. Lateness has to be measured against something, and the
two available conventions are not interchangeable: days past an agreed due date is a fact about
the payer, while days from the invoice date is a fact about the payer and the terms together.
Oklahoma publishes no due date, which is why every Oklahoma figure in this project is a
``days from invoice`` number. If a reader supplies neither a due date nor terms, this module
refuses rather than assuming thirty days, because assuming terms invents the label and the
resulting figures would look exactly like the real ones.

    from shironeko.data.ledger_schema import CANONICAL, LEDGER_SCHEMA, required_names
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandera.pandas as pa
from pandera.pandas import Check, Column, DataFrameSchema

# How long after the due date an unpaid invoice is treated as written off, when the reader does
# not say. Matches features.ledger.WRITE_OFF_HORIZON_DAYS so a label built here and a feature
# built there agree about when an outcome became known.
WRITE_OFF_HORIZON_DAYS = 180


@dataclass(frozen=True)
class FieldSpec:
    """One canonical column, and what happens when a reader does not have it."""

    name: str
    dtype: str
    what: str
    required: bool = False
    derive_from: tuple[str, ...] = ()
    derivation: str = ""
    fallback: str = ""
    absent_cost: str = ""
    # How bad the absence is, which a flat list of warnings cannot convey. "signal" is a real
    # loss of predictive information, "label" changes what is being predicted or its base rate,
    # "action" leaves the prediction intact but takes away something the business could do with
    # it, and "unverified" is an assumption that happens to be true on most books but cannot be
    # checked. Reporting a missing currency column at the same volume as a missing dispute flag
    # teaches a reader to skim all of them.
    severity: str = "unverified"
    partner_group: int | None = None
    aliases: tuple[str, ...] = field(default_factory=tuple)
    # A snapshot field carries the value on the day of the export, not on each invoice's date.
    # A credit hold set this morning says nothing about an invoice raised last year, so a
    # snapshot field may drive an action on today's list but never a feature (D-13).
    snapshot: bool = False

    @property
    def obtainable(self) -> str:
        if self.required:
            return "required"
        if self.derive_from:
            return "derivable"
        return "optional"


# --------------------------------------------------------------------------- the contract
#
# Ordered as a reader would meet them: identity, dates, money, then the fields that only some
# exports carry. ``aliases`` are header spellings seen in the wild, used only to *suggest* a
# mapping for a human to confirm -- never to apply one silently (see ledger_adapter).
CANONICAL: tuple[FieldSpec, ...] = (
    FieldSpec(
        name="invoice_id",
        dtype="str",
        what="a unique identifier per invoice line",
        required=True,
        partner_group=1,
        aliases=("invoice_no", "invoice_number", "inv_id", "document_no", "doc_no", "billing_doc"),
    ),
    FieldSpec(
        name="customer_id",
        dtype="str",
        what="the payer. A stable key, not a name -- names fuse distinct payers together",
        required=True,
        partner_group=1,
        absent_cost="without a payer key there is no history, and payer history is the whole model",
        aliases=("payer_id", "customer", "customer_no", "account_no", "debtor_id", "bp_number"),
    ),
    FieldSpec(
        name="inv_dt",
        dtype="datetime64[ns]",
        what="the invoice issue date. Every feature is computed as of this date",
        required=True,
        partner_group=1,
        aliases=("invoice_date", "issue_date", "document_date", "billing_date", "inv_date"),
    ),
    FieldSpec(
        name="amount",
        dtype="float",
        what="the invoice amount, gross, in one currency",
        required=True,
        partner_group=1,
        aliases=("invoice_amount", "amt", "gross_amount", "net_amount", "value", "total"),
    ),
    FieldSpec(
        name="due_dt",
        dtype="datetime64[ns]",
        what="the agreed due date. What lateness is measured against",
        derive_from=("inv_dt", "terms"),
        derivation="inv_dt + terms days",
        fallback="inv_dt + the net_terms_default the reader declares",
        absent_cost="with no due date, no terms and no declared default, the label cannot be built "
        "and loading fails. This is the one absence that is not tolerated",
        severity="label",
        partner_group=1,
        aliases=("due_date", "net_due_date", "payment_due", "baseline_date"),
    ),
    FieldSpec(
        name="terms",
        dtype="float",
        what="agreed payment terms in days, per invoice",
        derive_from=("inv_dt", "due_dt"),
        derivation="(due_dt - inv_dt) in days",
        fallback="the net_terms_default the reader declares, applied to every row",
        absent_cost="the `terms` feature becomes a constant and the terms effect -- the strongest "
        "lever found in both registers -- cannot be measured on this book",
        severity="signal",
        partner_group=3,
        aliases=("payment_terms", "terms_days", "net_terms", "payment_term_days", "zterm"),
    ),
    FieldSpec(
        name="pay_dt",
        dtype="datetime64[ns]",
        what="the settlement date. Null means the invoice is still open, which is correct and "
        "expected -- open invoices are the ones worth scoring",
        partner_group=2,
        fallback="null, treated as open and excluded from training labels",
        absent_cost="with no settlement dates at all there are no labels, so the file can be "
        "scored by an existing model but cannot train or evaluate one",
        severity="label",
        aliases=("settled_date", "payment_date", "clearing_date", "paid_date", "settlement_date"),
    ),
    FieldSpec(
        name="days_late",
        dtype="float",
        what="days past the due date at settlement, floored at zero",
        derive_from=("pay_dt", "due_dt"),
        derivation="(pay_dt - due_dt) in days, clipped at 0",
        absent_cost="nothing, when a settlement date is present -- it is recomputed from the "
        "dates even if supplied, because an export's own days-overdue column is often counted "
        "from the invoice date or in working days, and that difference is invisible",
        severity="unverified",
        partner_group=2,
        aliases=("days_overdue", "dbt", "days_beyond_terms", "arrears_days"),
    ),
    FieldSpec(
        name="late",
        dtype="int",
        what="the label: 1 if the invoice settled late or was written off",
        derive_from=("days_late", "written_off"),
        derivation="days_late > 0, or written_off == 1",
        absent_cost="nothing, when a settlement date is present. Null for open invoices, which "
        "is correct -- they are the rows worth scoring and they carry no outcome yet",
        severity="unverified",
        partner_group=2,
        aliases=("is_late", "overdue_flag", "late_flag"),
    ),
    FieldSpec(
        name="written_off",
        dtype="int",
        what="1 if the invoice was written off rather than settled",
        fallback="0 for every row, i.e. the book has no write-offs",
        absent_cost="write-offs look like permanently open invoices, which removes them from the "
        "label base and understates the late rate. The cost model's write-off recovery term "
        "cannot be estimated at all",
        severity="label",
        partner_group=2,
        aliases=("bad_debt", "writeoff", "write_off_flag", "is_written_off"),
    ),
    FieldSpec(
        name="disputed",
        dtype="int",
        what="1 if the invoice was disputed",
        fallback="0 for every row",
        absent_cost="`disputed` and `h_dispute_rate` become constants. Disputes roughly double "
        "the late rate on the one source that records them, so this is a real loss of signal "
        "rather than a cosmetic one",
        severity="signal",
        partner_group=4,
        aliases=("dispute_flag", "is_disputed", "in_dispute", "disputed_flag", "blocked"),
    ),
    FieldSpec(
        name="currency",
        dtype="str",
        what="the currency of `amount`, one code per row",
        fallback="a single implied currency, and amounts are compared as given",
        absent_cost="single currency cannot be verified, only assumed. A book that is in fact "
        "mixed would compare unlike amounts in every value-ranked result and pass undetected; "
        "supplied, the column is checked and a mixed file is refused",
        partner_group=1,
        aliases=("currency_code", "ccy", "curr", "waerk"),
    ),
    FieldSpec(
        name="open_amount",
        dtype="float",
        what="the balance still outstanding on the invoice, after part-payments and credit notes",
        fallback="the invoice amount, i.e. no invoice is part-paid",
        absent_cost="a part-paid invoice counts at its full amount towards its payer's exposure, "
        "the credit-limit check and the giant flag (flaw FL-9)",
        severity="unverified",
        partner_group=2,
        aliases=(
            "open_balance",
            "outstanding_amount",
            "amount_open",
            "balance_due",
            "residual_amount",
            "amount_outstanding",
        ),
    ),
    # The credit-control group (roadmap partner field group 6), in no public source. Each is
    # carried as exported -- today's value -- and is therefore a snapshot field.
    FieldSpec(
        name="credit_limit",
        dtype="float",
        what="the payer's credit limit, as it stands on the day of the export",
        fallback="none: no credit-limit check is made",
        absent_cost="the list cannot turn a score into a credit action: a payer over its limit is "
        "not told to hold its next order",
        severity="action",
        partner_group=6,
        snapshot=True,
        aliases=("credit_line", "credit_limit_amount", "approved_limit", "klimk"),
    ),
    FieldSpec(
        name="credit_hold",
        dtype="bool",
        what="whether the payer's account is on credit hold on the day of the export",
        fallback="none: no account is known to be on hold",
        absent_cost="the list cannot turn a score into a credit action: an account already on "
        "hold is chased as if it were not",
        severity="action",
        partner_group=6,
        snapshot=True,
        aliases=("on_hold", "account_on_hold", "credit_hold_flag", "hold_flag"),
    ),
    FieldSpec(
        name="order_block",
        dtype="bool",
        what="whether the payer's orders are blocked on the day of the export",
        fallback="none: no account is known to be blocked",
        absent_cost="the list cannot turn a score into a credit action: a blocked account is "
        "chased as if its orders still flowed",
        severity="action",
        partner_group=6,
        snapshot=True,
        aliases=("order_blocked", "delivery_block", "credit_block", "sales_block"),
    ),
)

BY_NAME: dict[str, FieldSpec] = {f.name: f for f in CANONICAL}


def required_names() -> list[str]:
    """Columns a reader must supply under their own name or a declared mapping."""
    return [f.name for f in CANONICAL if f.required]


def derivable_names() -> list[str]:
    return [f.name for f in CANONICAL if f.derive_from and not f.required]


def optional_names() -> list[str]:
    return [f.name for f in CANONICAL if not f.required and not f.derive_from]


def snapshot_names() -> list[str]:
    """Fields carried as they stand on the day of the export: actions only, never features."""
    return [f.name for f in CANONICAL if f.snapshot]


def alias_index() -> dict[str, str]:
    """Lowercased alias -> canonical name, for suggesting a mapping.

    Collisions are a real possibility across ERP exports; the first spec wins and the suggestion
    is always offered to a human rather than applied, so a wrong guess costs a confirmation
    rather than a silently mislabelled column.
    """
    out: dict[str, str] = {}
    for spec in CANONICAL:
        for a in (spec.name, *spec.aliases):
            out.setdefault(a.lower(), spec.name)
    return out


# --------------------------------------------------------------------------- the schema
#
# Validates the canonical frame *after* the adapter has mapped, derived and filled. The checks
# are the ones that catch a broken export rather than a dirty one: dates out of order, a label
# that disagrees with the dates it was derived from, a payer key that is actually a name.
LEDGER_SCHEMA = DataFrameSchema(
    {
        "invoice_id": Column(str, nullable=False, unique=True),
        "customer_id": Column(str, nullable=False),
        "inv_dt": Column("datetime64[ns]", nullable=False),
        "due_dt": Column("datetime64[ns]", nullable=False),
        "amount": Column(float, Check.gt(0), nullable=False),
        # Bounded by the guard (C-2) at what a contract can say, not here: one mistyped row
        # refused the whole export, where the guard unlabels that row and reports it.
        "terms": Column(float, Check.ge(0), nullable=False),
        "pay_dt": Column("datetime64[ns]", nullable=True),
        "days_late": Column(float, Check.ge(0), nullable=True),
        # float, not int: an open invoice has no label and pandas int64 cannot hold null.
        # Declared int, this column rejected every export carrying an unsettled invoice.
        "late": Column(float, Check.isin([0.0, 1.0]), nullable=True),
        "written_off": Column(int, Check.isin([0, 1]), nullable=False),
        "disputed": Column(int, Check.isin([0, 1]), nullable=False),
        "open_amount": Column(float, Check.ge(0), nullable=False, required=False),
        "credit_limit": Column(float, Check.ge(0), nullable=True, required=False),
        "credit_hold": Column(bool, nullable=False, required=False),
        "order_block": Column(bool, nullable=False, required=False),
    },
    checks=[
        Check(
            lambda df: (df.due_dt >= df.inv_dt).all(),
            error="due date before invoice date",
        ),
        Check(
            lambda df: (df.pay_dt.isna() | (df.pay_dt >= df.inv_dt)).all(),
            error="settled before invoiced",
        ),
        Check(
            lambda df: _days_late_consistent(df),
            error="days_late disagrees with pay_dt minus due_dt",
        ),
        Check(
            lambda df: _label_consistent(df),
            error="late disagrees with days_late and written_off",
        ),
    ],
    strict=False,
    coerce=True,
)


def _days_late_consistent(df) -> bool:
    """days_late must be what the dates say, for the rows that have both.

    Checked rather than trusted because a supplied ``days_overdue`` column is often computed
    against a different convention -- from the invoice date, or excluding weekends -- and that
    difference is invisible in the numbers while changing what the label means.
    """
    m = df.pay_dt.notna() & df.days_late.notna()
    if not m.any():
        return True
    expected = (df.pay_dt[m] - df.due_dt[m]).dt.days.clip(lower=0).astype(float)
    return bool((expected - df.days_late[m]).abs().le(1.0).all())


def _label_consistent(df) -> bool:
    m = df.late.notna()
    if not m.any():
        return True
    expected = ((df.days_late[m].fillna(0) > 0) | (df.written_off[m] == 1)).astype(int)
    return bool(expected.eq(df.late[m].astype(int)).all())


__all__ = [
    "CANONICAL",
    "BY_NAME",
    "LEDGER_SCHEMA",
    "WRITE_OFF_HORIZON_DAYS",
    "FieldSpec",
    "required_names",
    "derivable_names",
    "optional_names",
    "snapshot_names",
    "alias_index",
    "pa",
]
