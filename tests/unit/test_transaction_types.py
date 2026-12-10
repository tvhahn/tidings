"""Transaction-type sets (``src/finance/transaction_types.py``).

A card payment is a transfer between the user's own accounts: the purchases
on the card already count as spending, so the payment is neither spending
nor income. Pins that classification, and that the API's manual-entry
``TransactionType`` literal stays in step with the finance module's list.
"""

from __future__ import annotations

from typing import get_args

from src.api.models.ingestion import TransactionType
from src.finance.transaction_types import (
    ALL_TRANSACTION_TYPES,
    CARD_PAYMENT,
    DEPOSIT_TYPES,
    SPENDING_TYPES,
    TRANSFER_TYPES,
)


def test_card_payment_is_a_transfer() -> None:
    assert CARD_PAYMENT == "card-payment"
    assert {"card-payment"} == TRANSFER_TYPES


def test_card_payment_is_neither_spending_nor_income() -> None:
    assert CARD_PAYMENT not in SPENDING_TYPES
    assert CARD_PAYMENT not in DEPOSIT_TYPES


def test_spending_and_deposit_sets_are_disjoint() -> None:
    assert SPENDING_TYPES.isdisjoint(DEPOSIT_TYPES)
    assert SPENDING_TYPES.isdisjoint(TRANSFER_TYPES)
    assert DEPOSIT_TYPES.isdisjoint(TRANSFER_TYPES)


def test_all_types_covers_every_set() -> None:
    assert set(ALL_TRANSACTION_TYPES) == SPENDING_TYPES | DEPOSIT_TYPES | TRANSFER_TYPES


def test_api_literal_matches_the_finance_module() -> None:
    assert set(get_args(TransactionType)) == set(ALL_TRANSACTION_TYPES)
