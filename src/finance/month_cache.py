"""Short-lived cache of month rows, shared by both spending-summary backends.

Opening one dashboard page reads the same months several times over (journal,
summary, trend, forecast window, sidebar). This keeps the rows of recently read
months in memory so storage is asked once.

Freshness is the caller's contract, expressed as a ``token``: a value that
changes whenever the underlying data may have changed. Rows are only served
while the token they were loaded under is still current, and a load that
straddles a change is returned to its caller but never stored.
"""

import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Hashable
from typing import Any

# 14 months is the widest window any one endpoint reads (upcoming charges), and
# the largest reader mix uses three projections of it.
_MAX_ENTRIES = 64

type Rows = list[dict[str, Any]]


class MonthCache:
    """Single-flight LRU of month rows keyed by (month, projection)."""

    def __init__(self, ttl_seconds: float | None = None) -> None:
        self._ttl = ttl_seconds
        self._lock = threading.Lock()
        self._entries: OrderedDict[Hashable, tuple[Hashable, float, Rows]] = OrderedDict()
        self._key_locks: dict[Hashable, threading.Lock] = {}

    def get_or_load(self, key: Hashable, token: Callable[[], Hashable], load: Callable[[], Rows]) -> Rows:
        """Rows for ``key``, loading at most once across concurrent callers.

        Every caller gets its own list of row copies, so mutating a result can
        never leak into another request.
        """
        with self._lock:
            key_lock = self._key_locks.setdefault(key, threading.Lock())
        with key_lock:
            before = token()
            rows = self._fresh(key, before)
            if rows is None:
                rows = load()
                if token() == before:
                    self._store(key, before, rows)
        return [dict(row) for row in rows]

    def _fresh(self, key: Hashable, token: Hashable) -> Rows | None:
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None
            stored_token, stored_at, rows = entry
            expired = self._ttl is not None and time.monotonic() - stored_at > self._ttl
            if stored_token != token or expired:
                del self._entries[key]
                return None
            self._entries.move_to_end(key)
            return rows

    def _store(self, key: Hashable, token: Hashable, rows: Rows) -> None:
        with self._lock:
            self._entries[key] = (token, time.monotonic(), rows)
            while len(self._entries) > _MAX_ENTRIES:
                self._entries.popitem(last=False)


class WriteClock:
    """Counts writes made by this process, for backends that can't report them.

    DynamoDB reads are eventually consistent: a read just after a write may
    still return the old row. ``token`` therefore changes on every call during
    the settle period, which keeps those reads out of the cache.
    """

    def __init__(self, settle_seconds: float = 2.0) -> None:
        self._settle = settle_seconds
        self._lock = threading.Lock()
        self._count = 0
        self._last_write = float("-inf")
        self._latest_seen: dict[str | None, str | None] = {}

    def record_write(self) -> None:
        with self._lock:
            self._count += 1
            self._last_write = time.monotonic()

    def observe_latest(self, year_month: str | None, date_file_name: str | None) -> None:
        """Treat a new newest transaction as a write (another process added it).

        ``year_month`` is the scope the caller asked about, ``None`` for all time.
        """
        with self._lock:
            if self._latest_seen.get(year_month) != date_file_name:
                self._latest_seen[year_month] = date_file_name
                self._count += 1

    def settling(self) -> bool:
        """True while a recent write may still be missing from reads."""
        return time.monotonic() - self._last_write < self._settle

    def token(self) -> Hashable:
        with self._lock:
            if self.settling():
                self._count += 1
            return self._count
