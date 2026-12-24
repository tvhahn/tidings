"""Abstract base class for SpendingSummary (DynamoDB) and SpendingSummaryLocal (SQLite).

Contains shared business logic (aggregate, get_summary, get_summary_with_comparison).
Storage-specific query_month is left abstract for each backend.
"""

import logging
from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from datetime import date
from typing import TYPE_CHECKING, Any

from dateutil.relativedelta import relativedelta

from src.finance.spending_aggregator import aggregate as _shared_aggregate

if TYPE_CHECKING:
    from src.finance.protocols import TransactionItem

logger = logging.getLogger(__name__)

# Only the attributes _shared_aggregate reads — spares DynamoDB from
# returning email bodies when a summary is fanned out across 12-24 months
# (trend/budget/income-statement). SQLite only leaves out the bodies (documented
# asymmetry; see docs/guides/api-conventions.md). None of these six keys is a
# DynamoDB reserved word, so no #-placeholder ExpressionAttributeNames dict is
# needed.
SUMMARY_PROJECTION = "Amount, Category, Company, TransactionType, Ignored, DeletedAt"


class SpendingSummaryBase(ABC):
    """Storage-agnostic contract and shared logic for spending summaries."""

    # ------------------------------------------------------------------
    # Abstract: storage-specific queries (implemented per backend)
    # ------------------------------------------------------------------

    @abstractmethod
    def query_month(
        self,
        year_month: str,
        projection: str | None = None,
        expression_names: dict[str, str] | None = None,
    ) -> "list[TransactionItem]":
        """Query all transactions for a given YYYY-MM month.

        Args:
            year_month: Month in YYYY-MM format.
            projection: Optional ProjectionExpression (DynamoDB); on SQLite any value just omits email bodies.
            expression_names: Optional ExpressionAttributeNames (DynamoDB) or ignored (SQLite).
        """

    def warm_months(  # noqa: B027 — optional hook, deliberately not abstract
        self,
        year_months: Sequence[str],
        projection: str = SUMMARY_PROJECTION,
        expression_names: dict[str, str] | None = None,
    ) -> None:
        """Hint that these months are about to be read one after another.

        A no-op unless reads wait on a network: the DynamoDB backend overlaps
        them into its month cache, so the loop that follows doesn't pay one
        round trip per month.
        """

    # ------------------------------------------------------------------
    # Concrete: shared business logic
    # ------------------------------------------------------------------

    def aggregate(self, items: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
        """Aggregate a list of transaction items into a spending summary.

        Returns a dict with total_spending, spending_count, deposit_total,
        deposit_count, by_category, by_company, and top_categories.
        """
        return _shared_aggregate(items)

    def get_summary(self, year_month: str) -> dict[str, Any]:
        """Query and aggregate transactions for a single month."""
        items = self.query_month(year_month, SUMMARY_PROJECTION)
        result = self.aggregate(items)
        result["year_month"] = year_month
        return result

    def get_summary_with_comparison(self, year_month: str) -> dict[str, Any]:
        """Get current month summary with month-over-month comparison.

        ``delta_percent`` is ``None`` when the previous month has no spending
        to compare against (a percent change is undefined), and ``0.0`` when
        both months are empty.
        """
        parts = year_month.split("-")
        current_date = date(int(parts[0]), int(parts[1]), 1)
        prev_date = current_date - relativedelta(months=1)
        prev_month = prev_date.strftime("%Y-%m")

        self.warm_months([year_month, prev_month])
        return compare_summaries(self.get_summary(year_month), self.get_summary(prev_month))


def compare_summaries(current: dict[str, Any], previous: dict[str, Any]) -> dict[str, Any]:
    """Month-over-month comparison of two ``get_summary`` results.

    The shape ``get_summary_with_comparison`` returns; exposed so callers that
    already hold both month summaries (insights context) needn't re-query them.
    ``delta_percent`` is ``None`` when the previous month has no spending to
    compare against, and ``0.0`` when both months are empty.
    """
    delta_amount = current["total_spending"] - previous["total_spending"]
    if previous["total_spending"] > 0:
        delta_percent: float | None = float(delta_amount / previous["total_spending"] * 100)
    elif current["total_spending"] > 0:
        delta_percent = None  # no baseline: a percent change is undefined
    else:
        delta_percent = 0.0

    return {
        "current": current,
        "previous": previous,
        "delta_amount": delta_amount,
        "delta_percent": delta_percent,
    }
