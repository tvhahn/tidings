"""The month cache must never serve rows from before a write it could know about."""

import threading
import time
from pathlib import Path
from typing import Any

import pytest

from src.finance import storage
from src.finance.forecast_service import FORECAST_PROJECTION
from src.finance.month_cache import MonthCache, WriteClock
from src.finance.spending_summary import SpendingSummary
from src.finance.spending_summary_local import SpendingSummaryLocal
from src.finance.transaction_db import TransactionsDB
from src.finance.transaction_db_local import TransactionsDBLocal

FORWARDED_TO = "user@example.com"


def _txn(**overrides: Any) -> dict[str, Any]:
    return {
        "forwarded_to": FORWARDED_TO,
        "date": "02/15/2026 10:30 PST",
        "amount": 50.0,
        "company": "Store A",
        "category": "groceries",
        "institution": "RBC",
        "transaction_type": "purchase",
        "name": "Alice",
        "subject": "Receipt",
        "body": "a long email body",
        "file_name": "a.eml",
        **overrides,
    }


class TestMonthCache:
    def test_repeat_reads_load_once_and_hand_out_copies(self) -> None:
        cache, loads = MonthCache(), []

        def load() -> list[dict[str, Any]]:
            loads.append(1)
            return [{"Company": "Store A"}]

        first = cache.get_or_load("2026-02", lambda: 1, load)
        first[0]["Company"] = "mutated"
        assert cache.get_or_load("2026-02", lambda: 1, load) == [{"Company": "Store A"}]
        assert len(loads) == 1

    def test_load_that_straddles_a_write_is_not_kept(self) -> None:
        cache, version, loads = MonthCache(), [1], []

        def load() -> list[dict[str, Any]]:
            loads.append(1)
            if len(loads) == 1:
                version[0] = 2  # a write lands mid-read
            return []

        cache.get_or_load("2026-02", lambda: version[0], load)
        cache.get_or_load("2026-02", lambda: version[0], load)
        assert len(loads) == 2

    def test_ttl_expires_entries(self) -> None:
        cache, loads = MonthCache(ttl_seconds=0.0), []
        for _ in range(2):
            cache.get_or_load("2026-02", lambda: 1, lambda: loads.append(1) or [])
            time.sleep(0.001)
        assert len(loads) == 2

    def test_concurrent_callers_share_one_load(self) -> None:
        cache, loads = MonthCache(), []

        def load() -> list[dict[str, Any]]:
            loads.append(1)
            time.sleep(0.02)
            return []

        threads = [threading.Thread(target=cache.get_or_load, args=("k", lambda: 1, load)) for _ in range(6)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        assert len(loads) == 1


class TestWriteClock:
    def test_nothing_is_reusable_while_a_write_settles(self) -> None:
        clock = WriteClock(settle_seconds=60)
        assert clock.token() == clock.token()
        clock.record_write()
        assert clock.settling()
        assert clock.token() != clock.token()

    def test_a_new_latest_transaction_counts_as_a_write(self) -> None:
        clock = WriteClock()
        clock.observe_latest(None, "2026.02.15_a")
        before = clock.token()
        clock.observe_latest(None, "2026.02.15_a")
        assert clock.token() == before
        clock.observe_latest(None, "2026.02.16_b")
        assert clock.token() != before


class TestSqliteBackend:
    def test_writes_from_another_connection_are_seen_at_once(self, tmp_path: Path) -> None:
        summary = SpendingSummaryLocal(db_path=tmp_path / "f.db")
        db = TransactionsDBLocal(db_path=tmp_path / "f.db")
        assert summary.query_month("2026-02", FORECAST_PROJECTION) == []
        db.add_transaction(_txn())
        (row,) = summary.query_month("2026-02", FORECAST_PROJECTION)
        db.set_ignored(row["ForwardedTo"], row["DateFileName"], True)
        assert summary.query_month("2026-02", FORECAST_PROJECTION)[0]["Ignored"] is True

    def test_only_unprojected_reads_carry_the_email_body(self, tmp_path: Path) -> None:
        summary = SpendingSummaryLocal(db_path=tmp_path / "f.db")
        TransactionsDBLocal(db_path=tmp_path / "f.db").add_transaction(_txn())
        assert "Body" not in summary.query_month("2026-02", FORECAST_PROJECTION)[0]
        assert summary.query_month("2026-02")[0]["Body"] == "a long email body"


class TestDynamoBackend:
    @pytest.fixture
    def addresses(self, monkeypatch: pytest.MonkeyPatch) -> None:
        for module in ("spending_summary", "user_mapping"):
            monkeypatch.setattr(f"src.finance.{module}.get_forwarded_to_addresses", lambda: [FORWARDED_TO])

    @pytest.mark.usefixtures("addresses")
    def test_own_writes_reach_the_clock_and_the_next_read(
        self, dyn_resource: Any, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        clock = WriteClock(settle_seconds=0.0)
        monkeypatch.setattr(storage, "transaction_write_clock", clock)
        summary = SpendingSummary(dyn_resource=dyn_resource, write_clock=clock)
        db = TransactionsDB(storage._watched_dynamo_resource())
        assert summary.query_month("2026-02", FORECAST_PROJECTION) == []
        db.add_transaction(_txn())
        assert len(summary.query_month("2026-02", FORECAST_PROJECTION)) == 1

    @pytest.mark.usefixtures("addresses")
    def test_warming_a_window_means_the_loop_after_it_reads_nothing(
        self, dyn_resource: Any, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        summary = SpendingSummary(dyn_resource=dyn_resource, write_clock=WriteClock())
        reads: list[str] = []
        real = summary._read_month
        monkeypatch.setattr(summary, "_read_month", lambda ym, *a: reads.append(ym) or real(ym, *a))
        months = [f"2026-{m:02d}" for m in range(1, 7)]
        summary.warm_months(months)
        assert sorted(reads) == months
        for ym in months:
            summary.get_summary(ym)
        assert len(reads) == 6
