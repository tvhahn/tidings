"""Transaction types and how each one moves the month's totals.

Every stored transaction carries a positive ``Amount``; its ``TransactionType``
says which way that amount moves money:

* **Spending** (``SPENDING_TYPES``) adds to spending.
* **Deposit** (``DEPOSIT_TYPES``) is money coming in. It counts as income.
* **Card payment** (``TRANSFER_TYPES``) pays down a card from another account.
  The purchases on the card already count as spending, so the payment counts
  as neither spending nor income.

This module is the single source of truth for those sets. Code that needs to
know whether a type is a card payment — the per-cardholder duplicate rule in
``duplicate_alerts`` and the ignored-by-default rule in
``transaction_db_base`` — imports the sets from here instead of repeating the
literal. The spending-total modules keep their own local copies of
``SPENDING_TYPES`` / ``DEPOSIT_TYPES`` for now; they already exclude card
payments (a card payment is in neither set), so their totals are correct
without a rewire.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "ALL_TRANSACTION_TYPES",
    "CARD_PAYMENT",
    "DEPOSIT_TYPES",
    "SPENDING_TYPES",
    "TRANSFER_TYPES",
]

CARD_PAYMENT: Final = "card-payment"

SPENDING_TYPES: Final = frozenset({"purchase", "withdrawal", "preauth", "e-transfer"})
DEPOSIT_TYPES: Final = frozenset({"deposit"})
TRANSFER_TYPES: Final = frozenset({CARD_PAYMENT})

# Ordered for prompts, enums and pickers: the common types first.
ALL_TRANSACTION_TYPES: Final = (
    "purchase",
    "withdrawal",
    "preauth",
    "e-transfer",
    "deposit",
    CARD_PAYMENT,
)
