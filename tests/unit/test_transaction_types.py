"""Transaction-type sets (``src/finance/transaction_types.py``).

A refund is money back from a merchant credit: it subtracts from spending,
so a purchase followed by its refund nets to zero — it is neither new
spending nor income. Pins that classification, and that the API's
manual-entry ``TransactionType`` literal stays in step with the finance
module's list.
"""

from __future__ import annotations

from typing import get_args

from src.api.models.ingestion import TransactionType
from src.finance.transaction_types import (
    ALL_TRANSACTION_TYPES,
    DEPOSIT_TYPES,
    REFUND,
    REFUND_TYPES,
    SPENDING_TYPES,
)


def test_refund_is_a_refund() -> None:
    assert REFUND == "refund"
    assert {"refund"} == REFUND_TYPES


def test_refund_is_neither_spending_nor_income() -> None:
    assert REFUND not in SPENDING_TYPES
    assert REFUND not in DEPOSIT_TYPES


def test_spending_deposit_and_refund_sets_are_disjoint() -> None:
    assert SPENDING_TYPES.isdisjoint(DEPOSIT_TYPES)
    assert SPENDING_TYPES.isdisjoint(REFUND_TYPES)
    assert DEPOSIT_TYPES.isdisjoint(REFUND_TYPES)


def test_all_types_covers_every_set() -> None:
    assert set(ALL_TRANSACTION_TYPES) == SPENDING_TYPES | DEPOSIT_TYPES | REFUND_TYPES


def test_api_literal_matches_the_finance_module() -> None:
    assert set(get_args(TransactionType)) == set(ALL_TRANSACTION_TYPES)
