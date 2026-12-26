"""Transaction types and how each one moves the month's totals.

Every stored transaction carries a positive ``Amount``; its ``TransactionType``
says which way that amount moves money:

* **Spending** (``SPENDING_TYPES``) adds to spending.
* **Deposit** (``DEPOSIT_TYPES``) is money coming in. It counts as income.
* **Refund** (``REFUND_TYPES``) is money back from a merchant credit. It
  subtracts from spending, so a purchase followed by its refund nets to zero.

This module is the single source of truth for those sets. The spending-total
modules (``spending_aggregator``, ``spending_summary``) import the sets from
here instead of keeping local copies, so a new type lands in one place and
every total agrees. Imports here must stay leaf-level (stdlib only): this
module is imported by both ``src.finance`` and ``src.api``.
"""

from __future__ import annotations

from typing import Literal

# A merchant credit / refund: money back on a card, e.g. a returned purchase
# or a merchant credit alert. It subtracts from spending (see
# ``spending_aggregator``).
REFUND = "refund"

# ---------------------------------------------------------------------------
# Which way each type moves money
# ---------------------------------------------------------------------------

#: Types that add to spending.
SPENDING_TYPES = frozenset({"purchase", "withdrawal", "preauth", "e-transfer"})

#: Types that count as income.
DEPOSIT_TYPES = frozenset({"deposit"})

#: Types that subtract from spending.
REFUND_TYPES = frozenset({REFUND})

#: Every stored transaction type, in the order the API prompt lists them.
ALL_TRANSACTION_TYPES: tuple[str, ...] = (
    "purchase",
    "withdrawal",
    "preauth",
    "e-transfer",
    "deposit",
    "refund",
)

#: The API / DB type for a transaction's ``TransactionType`` field.
TransactionType = Literal[
    "purchase",
    "withdrawal",
    "preauth",
    "e-transfer",
    "deposit",
    "refund",
]

__all__ = [
    "ALL_TRANSACTION_TYPES",
    "DEPOSIT_TYPES",
    "REFUND",
    "REFUND_TYPES",
    "SPENDING_TYPES",
    "TransactionType",
]
