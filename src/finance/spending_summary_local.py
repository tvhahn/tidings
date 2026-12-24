"""SQLite implementation of SpendingSummary — mirrors the DynamoDB public API."""

import logging
import sqlite3
import threading
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

from src.finance.local_db import DEFAULT_DB_PATH, LIST_COLUMNS, ensure_schema, get_connection, row_to_item
from src.finance.month_cache import MonthCache
from src.finance.spending_summary_base import SpendingSummaryBase

if TYPE_CHECKING:
    from src.finance.protocols import TransactionItem

logger = logging.getLogger(__name__)

# GLOB (case-sensitive) lets SQLite turn the month prefix into an index range on
# idx_transactions_date_file_name; LIKE is case-insensitive and forces a full SCAN.
# The prefix is 'YYYY.MM' — digits and a dot, no GLOB metacharacters.
_QUERY_MONTH_SQL = "SELECT * FROM transactions WHERE date_file_name GLOB ?"
# Same rows without the email body, which is most of a row's bytes.
_QUERY_MONTH_LIST_SQL = f"SELECT {', '.join(LIST_COLUMNS)} FROM transactions WHERE date_file_name GLOB ?"  # noqa: S608 — constant column names


class SpendingSummaryLocal(SpendingSummaryBase):
    """Query and aggregate monthly transaction data from SQLite."""

    def __init__(self, db_path: Path | None = None):
        self._db_path = db_path or DEFAULT_DB_PATH
        ensure_schema(self._db_path)
        self._cache = MonthCache()
        # SQLite reads are microseconds of I/O wrapped in Python row-building, so
        # fanning them out over threads only makes them fight for the GIL (12
        # months: 24 ms one at a time, ~350 ms on 12 threads). One at a time.
        self._read_lock = threading.Lock()
        self._watch_lock = threading.Lock()
        self._watch_conn: sqlite3.Connection | None = None
        self._watch_inode: int | None = None

    def _data_token(self) -> tuple[int, int]:
        """Changes whenever anyone (this process or the poller) commits a write.

        ``PRAGMA data_version`` is only comparable on one connection, so a single
        connection is kept open to watch for commits. The inode covers the file
        being replaced underneath it.
        """
        with self._watch_lock:
            inode = self._db_path.stat().st_ino
            if self._watch_conn is None or inode != self._watch_inode:
                if self._watch_conn is not None:
                    self._watch_conn.close()
                self._watch_conn = sqlite3.connect(str(self._db_path), check_same_thread=False)
                self._watch_inode = inode
            version = self._watch_conn.execute("PRAGMA data_version").fetchone()[0]
        return inode, version

    def query_month(
        self,
        year_month: str,
        projection: str | None = None,
        expression_names: dict[str, str] | None = None,
    ) -> "list[TransactionItem]":
        """Query all transactions for a given YYYY-MM month.

        ``projection`` is honored only as far as the email body: a caller that
        projects never gets ``Body`` (as on DynamoDB) and reads through the month
        cache. An unprojected read returns every column and is never cached, so
        email bodies don't pile up in memory. ``expression_names`` is accepted for
        API compatibility and ignored.
        """
        if projection is None:
            rows = self._read_month(_QUERY_MONTH_SQL, year_month)
        else:
            rows = self._cache.get_or_load(
                year_month, self._data_token, lambda: self._read_month(_QUERY_MONTH_LIST_SQL, year_month)
            )
        # sqlite boundary: row_to_item builds the stored PascalCase shape.
        return cast("list[TransactionItem]", rows)

    def _read_month(self, sql: str, year_month: str) -> list[dict[str, Any]]:
        pattern = f"{year_month.replace('-', '.')}*"
        with self._read_lock:
            conn = get_connection(self._db_path)
            try:
                return [row_to_item(row) for row in conn.execute(sql, (pattern,)).fetchall()]
            finally:
                conn.close()

    # aggregate, get_summary, get_summary_with_comparison inherited from SpendingSummaryBase
