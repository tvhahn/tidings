"""Pydantic models for local data ingestion endpoints."""

from typing import Literal

from pydantic import BaseModel, Field

# Canonical set of transaction types accepted across the manual-entry surfaces
# (manual add + parse-failure resolve). ``_VALID_TRANSACTION_TYPES`` in
# ``src/api/routers/transactions.py`` derives its membership set from this alias
# via ``typing.get_args`` — keep the accepted values in one place here. The
# members must match ``ALL_TRANSACTION_TYPES`` in ``src/finance/transaction_types``
# (pinned by a unit test); that module says how each type moves the totals.
# ``refund`` is the type for merchant credits / refunds: it offsets spending
# in month totals, and it is the re-type target for rows the AI fallback
# previously stored as ``purchase``.
TransactionType = Literal["purchase", "withdrawal", "preauth", "e-transfer", "deposit", "refund"]
TRANSACTION_TYPE_DESCRIPTION = (
    "purchase, withdrawal, preauth, e-transfer, deposit, "
    "or refund (money back from a merchant; subtracts from spending)"
)


class ManualTransactionRequest(BaseModel):
    date: str = Field(..., description="Transaction date in YYYY-MM-DD format")
    amount: float = Field(..., gt=0, description="Transaction amount")
    company: str = Field(..., min_length=1, description="Merchant/company name")
    category: str | None = Field(None, description="Category (auto-detected if omitted)")
    transaction_type: TransactionType = Field(
        "purchase",
        description=TRANSACTION_TYPE_DESCRIPTION,
    )
    institution: str | None = Field(None, description="Financial institution")
    name: str | None = Field(None, description="Cardholder name")


class ManualTransactionResponse(BaseModel):
    forwarded_to: str
    date_file_name: str
    category: str
    status: str


class UploadEmlResponse(BaseModel):
    status: str = Field(..., description='"created" on success, "duplicate" if already present')
    date_file_name: str | None = None
    company: str | None = None
    amount: float | None = None
    category: str | None = None
    detail: str | None = None
