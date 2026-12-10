"""Behavioral contract for the dual-backend service pairs.

Of the 9 dual-backend service pairs, this file covers 7 (MerchantAlias,
Category, Override, CategoryIcon, IgnoreRule, Budget, Transactions); the
remaining two pairs live in sibling files — the spending-summary pair in
``test_spending_summary_contract.py`` and the parse-failure store in
``test_parse_failure_store.py``.

CLAUDE.md tells contributors to update both implementations when changing a
config service, but no test enforces parity — the audit (/review-tests) flagged
the resulting drift risk (DynamoDB-side modules at 64-89% coverage; SQLite
twins at 95-100%).

This file fills that gap: each ``Test*Contract`` class is parametrized over
``(dynamodb, sqlite)``, so every scenario runs against *both* implementations
and asserts identical observable behavior. If one twin diverges in shape,
return value, exception type, or version-bump cadence, the assertion fails
and the diff points at exactly which protocol is broken.

Backends
--------
- DynamoDB-side: real ``boto3`` resource against a ``moto`` in-memory fake.
  Concrete tables (``CategoryConfig``, ``BudgetConfig``, ``Transactions``)
  are created once per test via ``mock_aws``, so optimistic-locking
  (``ConditionExpression``) and update-expression evaluation runs through
  the same code path that production uses.
- SQLite-side: ``tmp_path``-scoped DB file via the existing ``*_local``
  classes — no mocking, real schema migrations and queries.

JSON-backup writes (``_write_backup``) are stubbed in both backends so tests
don't touch the developer's ``data/config/`` directory.
"""

from __future__ import annotations

import sqlite3
from typing import TYPE_CHECKING, Any

import pytest
from botocore.exceptions import ClientError

from src.finance.budget_service import BudgetService
from src.finance.budget_service_local import BudgetServiceLocal
from src.finance.category_icon_service import CategoryIconService
from src.finance.category_icon_service_local import CategoryIconServiceLocal
from src.finance.category_service import CategoryService
from src.finance.category_service_local import CategoryServiceLocal
from src.finance.exceptions import VersionConflictError
from src.finance.ignore_rule_service import IgnoreRuleService
from src.finance.ignore_rule_service_local import IgnoreRuleServiceLocal
from src.finance.merchant_alias_service import MerchantAliasService
from src.finance.merchant_alias_service_local import MerchantAliasServiceLocal
from src.finance.override_service import OverrideService
from src.finance.override_service_local import OverrideServiceLocal
from src.finance.transaction_db import TransactionsDB
from src.finance.transaction_db_base import TransactionsDBBase
from src.finance.transaction_db_local import TransactionsDBLocal

if TYPE_CHECKING:
    from pathlib import Path


# The shared moto ``dyn_resource`` fixture (a real boto3 resource with the
# CategoryConfig/BudgetConfig/Transactions tables provisioned) lives in
# tests/unit/conftest.py so any unit test can opt into storage fidelity.


def _silence_backup(svc: Any) -> Any:
    """Stub the JSON-backup writer so tests don't pollute ``data/config/``."""
    svc._write_backup = lambda *_a, **_kw: None
    return svc


# ---------------------------------------------------------------------------
# MerchantAliasService contract
# ---------------------------------------------------------------------------


class TestMerchantAliasContract:
    @pytest.fixture(params=["dynamodb", "sqlite"])
    def service(self, request: pytest.FixtureRequest, dyn_resource: Any, tmp_path: Path) -> Any:
        if request.param == "dynamodb":
            return _silence_backup(MerchantAliasService(dyn_resource=dyn_resource))
        return _silence_backup(MerchantAliasServiceLocal(db_path=tmp_path / "aliases.db"))

    def test_returns_none_when_unseeded(self, service: Any) -> None:
        assert service.get_aliases() is None
        assert service.get_aliases_map() == {}

    def test_put_then_get_round_trips(self, service: Any) -> None:
        v = service.put_alias("COSTCO #1234", "Costco")
        assert v == 1
        # Both backends lowercase the storage key.
        assert service.get_aliases_map() == {"costco #1234": "Costco"}

    def test_version_increments_per_mutation(self, service: Any) -> None:
        assert service.put_alias("a", "A") == 1
        assert service.put_alias("b", "B") == 2
        assert service.put_alias("a", "A2") == 3  # update bumps too

    def test_delete_missing_raises_key_error(self, service: Any) -> None:
        with pytest.raises(KeyError):
            service.delete_alias("never-existed")

    def test_delete_existing_removes_entry(self, service: Any) -> None:
        service.put_alias("a", "A")
        service.put_alias("b", "B")
        service.delete_alias("a")
        assert service.get_aliases_map() == {"b": "B"}


# ---------------------------------------------------------------------------
# CategoryService contract
# ---------------------------------------------------------------------------


class TestCategoryServiceContract:
    @pytest.fixture(params=["dynamodb", "sqlite"])
    def service(self, request: pytest.FixtureRequest, dyn_resource: Any, tmp_path: Path) -> Any:
        if request.param == "dynamodb":
            return _silence_backup(CategoryService(dyn_resource=dyn_resource))
        return _silence_backup(CategoryServiceLocal(db_path=tmp_path / "categories.db"))

    def test_unseeded_get_returns_none(self, service: Any) -> None:
        assert service.get_categories() is None

    def test_add_persists_and_lists(self, service: Any) -> None:
        # `get_categories_list()` falls back to disk defaults until a row
        # exists, so we baseline against pre-add state rather than asserting
        # an exact set.
        baseline = set(service.get_categories_list())
        service.add_category("ContractA")
        service.add_category("ContractB")
        listed = set(service.get_categories_list())
        assert "ContractA" in listed
        assert "ContractB" in listed
        assert listed >= baseline

    def test_add_duplicate_raises_value_error(self, service: Any) -> None:
        service.add_category("ContractDup")
        with pytest.raises(ValueError, match="already exists"):
            service.add_category("ContractDup")

    def test_rename_updates(self, service: Any) -> None:
        service.add_category("ContractOld")
        service.rename_category("ContractOld", "ContractNew")
        listed = service.get_categories_list()
        assert "ContractNew" in listed
        assert "ContractOld" not in listed

    def test_delete_removes(self, service: Any) -> None:
        service.add_category("ContractDelMe")
        service.delete_category("ContractDelMe")
        assert "ContractDelMe" not in service.get_categories_list()


# ---------------------------------------------------------------------------
# OverrideService contract
# ---------------------------------------------------------------------------


class TestOverrideServiceContract:
    @pytest.fixture(params=["dynamodb", "sqlite"])
    def service(self, request: pytest.FixtureRequest, dyn_resource: Any, tmp_path: Path) -> Any:
        if request.param == "dynamodb":
            return _silence_backup(OverrideService(dyn_resource=dyn_resource))
        return _silence_backup(OverrideServiceLocal(db_path=tmp_path / "overrides.db"))

    def test_unseeded_returns_none(self, service: Any) -> None:
        assert service.get_overrides() is None

    def test_put_then_lookup(self, service: Any) -> None:
        service.put_override("AMAZON.CA", "Miscellaneous")
        item = service.get_overrides()
        assert item is not None
        assert item["Data"]["AMAZON.CA"] == "Miscellaneous"

    def test_lookup_category_finds_exact_match(self, service: Any) -> None:
        service.put_override("Costco", "Groceries")
        assert service.lookup_category("Costco") == "Groceries"

    def test_delete_missing_raises(self, service: Any) -> None:
        with pytest.raises((KeyError, ValueError)):
            service.delete_override("never-existed")


# ---------------------------------------------------------------------------
# CategoryIconService contract
# ---------------------------------------------------------------------------


class TestCategoryIconServiceContract:
    @pytest.fixture(params=["dynamodb", "sqlite"])
    def service(self, request: pytest.FixtureRequest, dyn_resource: Any, tmp_path: Path) -> Any:
        if request.param == "dynamodb":
            return _silence_backup(CategoryIconService(dyn_resource=dyn_resource))
        return _silence_backup(CategoryIconServiceLocal(db_path=tmp_path / "icons.db"))

    # Both backends store the override map keyed by lowercased category name;
    # the contract is *parity*, not the case convention itself.

    def test_set_then_get(self, service: Any) -> None:
        service.set_icon("Groceries", "ShoppingCart")
        assert service.get_icons_map().get("groceries") == "ShoppingCart"

    def test_clear_removes_override(self, service: Any) -> None:
        service.set_icon("Rent", "Home")
        service.clear_icon("Rent")
        assert "rent" not in service.get_icons_map()

    def test_rename_propagates(self, service: Any) -> None:
        service.set_icon("Food", "Utensils")
        service.rename_category("Food", "Dining")
        m = service.get_icons_map()
        assert m.get("dining") == "Utensils"
        assert "food" not in m


# ---------------------------------------------------------------------------
# IgnoreRuleService contract
# ---------------------------------------------------------------------------


class TestIgnoreRuleContract:
    @pytest.fixture(params=["dynamodb", "sqlite"])
    def service(self, request: pytest.FixtureRequest, dyn_resource: Any, tmp_path: Path) -> Any:
        if request.param == "dynamodb":
            return _silence_backup(IgnoreRuleService(dyn_resource=dyn_resource))
        return _silence_backup(IgnoreRuleServiceLocal(db_path=tmp_path / "ignore_rules.db"))

    def test_unseeded_returns_none_and_empty(self, service: Any) -> None:
        assert service.get_rules() is None
        assert service.get_patterns() == []
        assert service.get_dismissed() == {}
        assert service.list_dismissed() == []

    def test_add_then_list_round_trips(self, service: Any) -> None:
        assert service.add_rule("Netflix") == 1
        assert service.add_rule("  Spotify  ") == 2
        assert service.get_patterns() == ["Netflix", "Spotify"]
        item = service.get_rules()
        assert int(item["Version"]) == 2
        assert item["Data"] == {"Netflix": "", "Spotify": ""}

    def test_add_duplicate_keeps_casing_and_bumps_version(self, service: Any) -> None:
        service.add_rule("Netflix")
        assert service.add_rule("NETFLIX") == 2
        assert service.get_patterns() == ["Netflix"]

    def test_add_empty_raises_value_error(self, service: Any) -> None:
        with pytest.raises(ValueError, match="empty"):
            service.add_rule("   ")

    def test_delete_is_case_insensitive(self, service: Any) -> None:
        service.add_rule("Netflix")
        service.add_rule("Spotify")
        assert service.delete_rule("netflix") == 3
        assert service.get_patterns() == ["Spotify"]

    def test_delete_missing_raises_key_error(self, service: Any) -> None:
        with pytest.raises(KeyError):
            service.delete_rule("never-existed")
        service.add_rule("Netflix")
        with pytest.raises(KeyError):
            service.delete_rule("never-existed")

    def test_put_all_rules_replaces_set(self, service: Any) -> None:
        service.add_rule("Netflix")
        assert service.put_all_rules(["Hulu", " ", "Disney"], expected_version=1) == 2
        assert service.get_patterns() == ["Disney", "Hulu"]

    def test_put_all_rules_stale_version_raises(self, service: Any) -> None:
        service.add_rule("Netflix")  # -> v1
        service.add_rule("Spotify")  # -> v2
        with pytest.raises(VersionConflictError):
            service.put_all_rules(["Hulu"], expected_version=1)
        assert service.get_patterns() == ["Netflix", "Spotify"]

    def test_put_all_rules_create_over_existing_raises(self, service: Any) -> None:
        # A create (expected_version=None) racing an existing item is a version
        # conflict on both backends — not a raw storage error.
        service.add_rule("Netflix")
        with pytest.raises(VersionConflictError):
            service.put_all_rules(["Hulu"], expected_version=None)
        assert service.get_patterns() == ["Netflix"]

    def test_matches_uses_stored_patterns(self, service: Any) -> None:
        assert service.matches("NETFLIX") is None
        service.add_rule("Netflix")
        hit = service.matches("NETFLIX")
        assert hit is not None
        assert hit.matched_rule == "Netflix"

    def test_dismiss_undismiss_round_trip(self, service: Any) -> None:
        service.add_rule("Netflix")
        service.dismiss_suggestion("  Corner Cafe ")
        dismissed = service.get_dismissed()
        assert list(dismissed) == ["corner cafe"]
        assert dismissed["corner cafe"]["merchant"] == "Corner Cafe"
        listed = service.list_dismissed()
        assert [d["merchant"] for d in listed] == ["Corner Cafe"]
        assert listed[0]["dismissed_at"] == dismissed["corner cafe"]["dismissed_at"]
        # Dismissing never disturbs the rule set, but it does bump the version.
        assert service.get_patterns() == ["Netflix"]
        assert int(service.get_rules()["Version"]) == 2

        service.undismiss_suggestion("CORNER CAFE")
        assert service.get_dismissed() == {}
        assert service.list_dismissed() == []
        assert service.get_patterns() == ["Netflix"]
        assert int(service.get_rules()["Version"]) == 3

    def test_dismiss_on_unseeded_creates_item(self, service: Any) -> None:
        service.dismiss_suggestion("Corner Cafe")
        assert service.get_patterns() == []
        assert list(service.get_dismissed()) == ["corner cafe"]
        assert int(service.get_rules()["Version"]) == 1

    def test_undismiss_missing_is_noop(self, service: Any) -> None:
        service.undismiss_suggestion("nobody")  # unseeded: no write
        assert service.get_rules() is None
        service.add_rule("Netflix")
        service.undismiss_suggestion("nobody")  # seeded but absent: no write
        assert int(service.get_rules()["Version"]) == 1

    def test_rule_writes_preserve_dismissed_map(self, service: Any) -> None:
        service.dismiss_suggestion("Corner Cafe")
        service.add_rule("Netflix")
        service.delete_rule("Netflix")
        assert list(service.get_dismissed()) == ["corner cafe"]


# ---------------------------------------------------------------------------
# BudgetService contract — narrower than the others because the API also
# touches historical-averages logic that depends on a SpendingSummary impl.
# Stick to the storage primitives.
# ---------------------------------------------------------------------------


class TestBudgetServiceContract:
    @pytest.fixture(params=["dynamodb", "sqlite"])
    def service(self, request: pytest.FixtureRequest, dyn_resource: Any, tmp_path: Path) -> Any:
        if request.param == "dynamodb":
            return BudgetService(dyn_resource=dyn_resource)
        return BudgetServiceLocal(db_path=tmp_path / "budget.db")

    def test_unseeded_returns_none(self, service: Any) -> None:
        assert service.get_targets(2026) is None
        assert service.get_groups(2026) is None

    def test_put_targets_round_trip(self, service: Any) -> None:
        targets = {
            "spending_ceiling": 5000,
            "categories": {
                "groceries": {
                    "target": 600,
                    "input_mode": "monthly",
                    "monthly_amount": 600,
                    "category_type": "variable",
                },
            },
        }
        v = service.put_targets(2026, targets, expected_version=None)
        assert v == 1
        item = service.get_targets(2026)
        assert item is not None
        assert int(item["Data"]["spending_ceiling"]) == 5000

    def test_version_conflict_raises(self, service: Any) -> None:
        service.put_targets(2026, {"spending_ceiling": 1, "categories": {}}, expected_version=None)
        with pytest.raises(VersionConflictError):
            service.put_targets(2026, {"spending_ceiling": 2, "categories": {}}, expected_version=99)

    def test_put_groups_round_trip(self, service: Any) -> None:
        groups = [{"name": "Essentials", "categories": ["groceries", "rent"]}]
        v = service.put_groups(2026, {"groups": groups}, expected_version=None)
        assert v == 1
        item = service.get_groups(2026)
        assert item is not None
        assert item["Data"]["groups"][0]["name"] == "Essentials"


# ---------------------------------------------------------------------------
# TransactionsDB contract — the highest-risk gap (DynamoDB at 71% coverage,
# SQLite at 95%). Beyond add/get_item/set_ignored/get_latest_date_file_name,
# this exercises the update / query / delete surface (update_category,
# update_fields, enrich_transaction, mark_category_reviewed, set_deleted,
# set_comment, permanently_delete, update_context, scan_by_category,
# count_by_category, query_month_partition, scan_all_transactions,
# get_recent_audits) — the real-boto3 paths that MagicMock tests never run.
# ---------------------------------------------------------------------------


def _seed_txn(**overrides: Any) -> dict[str, Any]:
    base = {
        "forwarded_to": "user@example.com",
        "date": "02/15/2026 10:30 PST",
        "amount": 42.50,
        "company": "Test Store",
        "category": "groceries",
        "institution": "RBC",
        "transaction_type": "purchase",
        "name": "Alice",
        "subject": "Receipt",
        "body": "$42.50",
        "file_name": "fixture.eml",
    }
    base.update(overrides)
    return base


def _num(value: Any) -> float:
    """Normalize a numeric across backends — DynamoDB returns Decimal, SQLite float."""
    return float(value)


class TestTransactionsDBContract:
    @pytest.fixture(params=["dynamodb", "sqlite"])
    def db(
        self,
        request: pytest.FixtureRequest,
        dyn_resource: Any,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> Any:
        # ``get_latest_date_file_name`` on the DynamoDB twin queries one
        # partition per address returned by user_mapping.get_forwarded_to_addresses().
        # Pin to the seeded address so the test doesn't depend on the
        # contributor's data/config/user_mappings.csv.
        monkeypatch.setattr(
            "src.finance.user_mapping.get_forwarded_to_addresses",
            lambda: ["user@example.com"],
        )
        if request.param == "dynamodb":
            return TransactionsDB(dyn_resource=dyn_resource)
        return TransactionsDBLocal(db_path=tmp_path / "txns.db")

    def test_add_returns_truthy_date_file_name(self, db: Any) -> None:
        result = db.add_transaction(_seed_txn())
        # Both backends return a string (DateFileName) on success; SQLite may
        # also return False on dup, DynamoDB may return None on a swallowed
        # ClientError. Truthy-ness is the contract.
        assert result, f"expected truthy result, got {result!r}"

    def test_duplicate_add_returns_falsy(self, db: Any) -> None:
        db.add_transaction(_seed_txn())
        result = db.add_transaction(_seed_txn())
        assert not result, f"expected falsy on dup, got {result!r}"

    def test_get_latest_date_file_name(self, db: Any) -> None:
        assert db.get_latest_date_file_name() is None
        db.add_transaction(_seed_txn(date="02/15/2026 10:30 PST"))
        db.add_transaction(_seed_txn(date="02/16/2026 10:30 PST", file_name="other.eml"))
        latest = db.get_latest_date_file_name()
        assert latest is not None
        assert "2026.02.16" in latest

    def test_set_ignored_round_trip(self, db: Any) -> None:
        dfn = db.add_transaction(_seed_txn())
        assert isinstance(dfn, str)
        db.set_ignored("user@example.com", dfn, ignored=True)
        item = db.get_item("user@example.com", dfn)
        assert item is not None
        assert bool(item.get("Ignored")) is True

    # -- repeated bank alerts (issue #86) ------------------------------------

    def test_resent_alert_is_stored_ignored_with_duplicate_of(self, db: Any) -> None:
        original = db.add_transaction(_seed_txn(date="02/15/2026 10:30 PST", file_name="first.eml"))
        resend = _seed_txn(date="02/15/2026 11:45 PST", file_name="second.eml")
        copy = db.add_transaction(resend)

        assert isinstance(copy, str)
        assert copy != original
        assert resend["duplicate_of"] == original
        assert resend["ignored"] is True
        stored = db.get_item("user@example.com", copy)
        assert stored is not None
        assert bool(stored.get("Ignored")) is True
        assert stored.get("DuplicateOf") == original
        first = db.get_item("user@example.com", original)
        assert first is not None
        assert not first.get("Ignored")
        assert first.get("DuplicateOf") is None

    def test_same_alert_next_day_stays_a_transaction(self, db: Any) -> None:
        db.add_transaction(_seed_txn(date="02/15/2026 08:00 PST", file_name="mon.eml"))
        repeat = _seed_txn(date="02/16/2026 07:55 PST", file_name="tue.eml")
        dfn = db.add_transaction(repeat)

        assert "duplicate_of" not in repeat
        stored = db.get_item("user@example.com", dfn)
        assert stored is not None
        assert not stored.get("Ignored")

    # -- card payments (issue #98) -------------------------------------------

    def _card_payment(self, **overrides: Any) -> dict[str, Any]:
        base = _seed_txn(
            date="02/15/2026 09:30 PST",
            file_name="pay-first.eml",
            amount=250.00,
            company="MBNA Mastercard",
            institution="MBNA",
            transaction_type="card-payment",
            name="Alice",
            body="A payment of $250.00 was received on your MBNA Mastercard card ending in 1234.",
        )
        base.update(overrides)
        return base

    def test_card_payment_arrives_ignored(self, db: Any) -> None:
        dfn = db.add_transaction(self._card_payment())
        assert isinstance(dfn, str)
        stored = db.get_item("user@example.com", dfn)
        assert stored is not None
        assert bool(stored.get("Ignored")) is True
        assert stored.get("DuplicateOf") is None

    def test_second_cardholder_copy_is_stored_ignored_with_duplicate_of(self, db: Any) -> None:
        original = db.add_transaction(self._card_payment())
        copy = self._card_payment(
            date="02/15/2026 10:05 PST",
            file_name="pay-second.eml",
            name="Bob",
            body="A payment of $250.00 was received on your MBNA Mastercard card ending in 5678.",
        )
        dfn = db.add_transaction(copy)

        assert isinstance(dfn, str)
        assert dfn != original
        assert copy["duplicate_of"] == original
        assert copy["ignored"] is True
        stored = db.get_item("user@example.com", dfn)
        assert stored is not None
        assert bool(stored.get("Ignored")) is True
        assert stored.get("DuplicateOf") == original
        first = db.get_item("user@example.com", original)
        assert first is not None
        assert bool(first.get("Ignored")) is True
        assert first.get("DuplicateOf") is None

    def test_same_amount_card_payment_next_day_is_kept(self, db: Any) -> None:
        db.add_transaction(self._card_payment())
        repeat = self._card_payment(date="02/16/2026 09:30 PST", file_name="pay-next-day.eml")
        dfn = db.add_transaction(repeat)

        assert "duplicate_of" not in repeat
        stored = db.get_item("user@example.com", dfn)
        assert stored is not None
        assert bool(stored.get("Ignored")) is True
        assert stored.get("DuplicateOf") is None

    def test_same_amount_purchase_same_day_is_kept(self, db: Any) -> None:
        """Two cardholders spending the same amount on the same day stay two rows.

        The purchases differ in merchant and alert text, so the re-send rule
        does not fire either — only the account-event rule could collapse
        them, and it only ever applies to card payments.
        """
        db.add_transaction(_seed_txn(date="02/15/2026 09:30 PST", file_name="buy-first.eml", name="Alice"))
        repeat = _seed_txn(
            date="02/15/2026 10:05 PST",
            file_name="buy-second.eml",
            name="Bob",
            company="Other Store",
            body="$42.50 at Other Store",
        )
        dfn = db.add_transaction(repeat)

        assert "duplicate_of" not in repeat
        stored = db.get_item("user@example.com", dfn)
        assert stored is not None
        assert not stored.get("Ignored")

    def test_racing_writers_leave_one_live_copy(self, db: Any) -> None:
        """Two writers past the pre-write hash check: whichever reconciles marks the later key."""
        first = _seed_txn(file_name="b-copy.eml")
        second = _seed_txn(file_name="a-copy.eml")
        # Simulate both pre-write checks having passed: write the first copy,
        # then force-insert the second so add_transaction's dedup can't stop it.
        db.add_transaction(first)
        racer_key = db._insert_imported({**second, "category": "groceries"}, None)
        # The racer's writer now reconciles and sees both rows.
        db._reconcile_duplicate_alerts(dict(second), racer_key)

        rows = [db.get_item("user@example.com", key) for key in (racer_key, "2026.02.15_10.30_b-copy.eml")]
        live = [row for row in rows if row is not None and not row.get("Ignored")]
        assert [row["DateFileName"] for row in live] == [racer_key]
        hidden = rows[1]
        assert hidden is not None
        assert hidden.get("DuplicateOf") == racer_key

    def test_extraction_audit_round_trips(self, db: Any) -> None:
        """add_transaction(extraction_audit=...) persists an intact ExtractionAudit map.

        The map carries a string method, a string model, a bool, and an int
        schema_version — DynamoDB coerces ints to Decimal on the wire, so the
        contract is value-equality after the int() round, not type identity.
        """
        audit = {
            "method": "ai_fallback",
            "model": "gpt-5.4-nano",
            "validated": True,
            "extracted_at": "2026-06-09T12:00:00-07:00",
            "schema_version": 1,
        }
        dfn = db.add_transaction(_seed_txn(), extraction_audit=audit)
        assert isinstance(dfn, str)
        item = db.get_item("user@example.com", dfn)
        assert item is not None
        stored = item.get("ExtractionAudit")
        assert stored is not None, "ExtractionAudit missing from stored row"
        assert stored.get("method") == "ai_fallback"
        assert stored.get("model") == "gpt-5.4-nano"
        assert bool(stored.get("validated")) is True
        assert stored.get("extracted_at") == "2026-06-09T12:00:00-07:00"
        # DynamoDB stores ints as Decimal; SQLite round-trips JSON ints.
        assert int(stored.get("schema_version")) == 1

    def test_extraction_audit_absent_when_not_provided(self, db: Any) -> None:
        """A plain add_transaction leaves no ExtractionAudit on the row."""
        dfn = db.add_transaction(_seed_txn())
        assert isinstance(dfn, str)
        item = db.get_item("user@example.com", dfn)
        assert item is not None
        assert item.get("ExtractionAudit") is None

    # -- update surface -----------------------------------------------------

    def test_update_category_returns_old_and_lowercases(self, db: Any) -> None:
        dfn = db.add_transaction(_seed_txn(category="groceries"))
        old = db.update_category("user@example.com", dfn, "Dining", source="manual")
        assert old == "groceries"
        item = db.get_item("user@example.com", dfn)
        assert item is not None
        # Both backends lowercase the stored category and stamp the audit source.
        assert item["Category"] == "dining"
        assert item["CategoryAudit"]["source"] == "manual"

    def test_mark_category_reviewed_writes_audit_without_changing_category(self, db: Any) -> None:
        dfn = db.add_transaction(_seed_txn(category="groceries"))
        db.mark_category_reviewed("user@example.com", dfn, source="audit")
        item = db.get_item("user@example.com", dfn)
        assert item is not None
        assert item["Category"] == "groceries"
        assert item["CategoryAudit"]["source"] == "audit"

    def test_update_fields_returns_old_values_and_applies_new(self, db: Any) -> None:
        dfn = db.add_transaction(_seed_txn(company="Old Co", amount=10.0, transaction_type="purchase"))
        old = db.update_fields(
            "user@example.com",
            dfn,
            {"company": "New Co", "amount": 25.5, "transaction_type": "refund"},
        )
        assert old is not None
        assert old["old_company"] == "Old Co"
        assert _num(old["old_amount"]) == 10.0
        assert old["old_transaction_type"] == "purchase"
        item = db.get_item("user@example.com", dfn)
        assert item is not None
        assert item["Company"] == "New Co"
        assert _num(item["Amount"]) == 25.5
        assert item["TransactionType"] == "refund"

    def test_update_fields_empty_returns_none(self, db: Any) -> None:
        dfn = db.add_transaction(_seed_txn())
        assert db.update_fields("user@example.com", dfn, {}) is None

    def test_enrich_transaction_updates_company_and_category(self, db: Any) -> None:
        dfn = db.add_transaction(_seed_txn(company="RAW MERCHANT", category="uncategorized"))
        result = db.enrich_transaction("user@example.com", dfn, "Clean Co", "Dining", statement_source="stmt.pdf")
        # No manual audit and a real (non-misc) incoming category → overwrite path.
        assert result == {"old_company": "RAW MERCHANT", "old_category": "uncategorized", "category_preserved": False}
        item = db.get_item("user@example.com", dfn)
        assert item is not None
        assert item["Company"] == "Clean Co"
        assert item["Category"] == "dining"

    def test_enrich_preserves_manual_category_over_misc_default(self, db: Any) -> None:
        # The real bug's fixture: a manually-set category must survive a
        # statement_enrich whose category defaults to "miscellaneous".
        dfn = db.add_transaction(_seed_txn(company="RAW MERCHANT", category="insurance"))
        db.update_category("user@example.com", dfn, "insurance", source="manual")
        before = db.get_item("user@example.com", dfn)
        assert before is not None
        audit_before = dict(before["CategoryAudit"])

        result = db.enrich_transaction(
            "user@example.com", dfn, "NORTHWINDINS.", "miscellaneous", source="statement_enrich"
        )
        assert result == {"old_company": "RAW MERCHANT", "old_category": "insurance", "category_preserved": True}

        item = db.get_item("user@example.com", dfn)
        assert item is not None
        assert item["Company"] == "NORTHWINDINS."  # enrichment still improves the merchant
        assert item["Category"] == "insurance"  # manual intent preserved
        # Audit left byte-identical — no rewrite to statement_enrich.
        assert item["CategoryAudit"]["source"] == "manual"
        assert dict(item["CategoryAudit"]) == audit_before

    def test_enrich_overwrites_ai_sourced_with_real_category(self, db: Any) -> None:
        dfn = db.add_transaction(_seed_txn(company="RAW MERCHANT", category="groceries"))
        db.update_category("user@example.com", dfn, "groceries", source="ai")
        result = db.enrich_transaction("user@example.com", dfn, "Clean Co", "Dining", source="statement_enrich")
        assert result == {"old_company": "RAW MERCHANT", "old_category": "groceries", "category_preserved": False}
        item = db.get_item("user@example.com", dfn)
        assert item is not None
        assert item["Company"] == "Clean Co"
        assert item["Category"] == "dining"
        # Audit rewritten; previous state recorded.
        assert item["CategoryAudit"]["source"] == "statement_enrich"
        assert item["CategoryAudit"]["previous_category"] == "groceries"
        assert item["CategoryAudit"]["previous_source"] == "ai"

    def test_enrich_preserves_ai_category_over_misc_default(self, db: Any) -> None:
        dfn = db.add_transaction(_seed_txn(company="RAW MERCHANT", category="groceries"))
        db.update_category("user@example.com", dfn, "groceries", source="ai")
        before = db.get_item("user@example.com", dfn)
        assert before is not None
        audit_before = dict(before["CategoryAudit"])

        result = db.enrich_transaction("user@example.com", dfn, "Clean Co", "miscellaneous", source="statement_enrich")
        assert result == {"old_company": "RAW MERCHANT", "old_category": "groceries", "category_preserved": True}
        item = db.get_item("user@example.com", dfn)
        assert item is not None
        assert item["Company"] == "Clean Co"
        assert item["Category"] == "groceries"  # misc default never beats real info
        assert dict(item["CategoryAudit"]) == audit_before  # audit untouched

    def test_enrich_with_manual_source_overwrites_previous_manual(self, db: Any) -> None:
        # The preview-edit path (source="manual") is a fresh explicit user
        # edit and always wins, even over a previously manual row.
        dfn = db.add_transaction(_seed_txn(company="RAW MERCHANT", category="insurance"))
        db.update_category("user@example.com", dfn, "insurance", source="manual")
        result = db.enrich_transaction("user@example.com", dfn, "Clean Co", "Dining", source="manual")
        assert result == {"old_company": "RAW MERCHANT", "old_category": "insurance", "category_preserved": False}
        item = db.get_item("user@example.com", dfn)
        assert item is not None
        assert item["Category"] == "dining"
        assert item["CategoryAudit"]["source"] == "manual"
        assert item["CategoryAudit"]["previous_category"] == "insurance"
        assert item["CategoryAudit"]["previous_source"] == "manual"

    def test_enrich_statement_reimport_preserves_manual(self, db: Any) -> None:
        # Covers the "update" action path (source="statement_reimport").
        dfn = db.add_transaction(_seed_txn(company="RAW MERCHANT", category="insurance"))
        db.update_category("user@example.com", dfn, "insurance", source="manual")
        result = db.enrich_transaction(
            "user@example.com", dfn, "Clean Co", "miscellaneous", source="statement_reimport"
        )
        assert result == {"old_company": "RAW MERCHANT", "old_category": "insurance", "category_preserved": True}
        item = db.get_item("user@example.com", dfn)
        assert item is not None
        assert item["Company"] == "Clean Co"
        assert item["Category"] == "insurance"
        assert item["CategoryAudit"]["source"] == "manual"

    def test_enrich_preserves_unaudited_category_over_misc_default(self, db: Any) -> None:
        # No CategoryAudit at all: a real category still beats the misc default.
        dfn = db.add_transaction(_seed_txn(company="RAW MERCHANT", category="insurance"))
        result = db.enrich_transaction("user@example.com", dfn, "Clean Co", "miscellaneous", source="statement_enrich")
        assert result == {"old_company": "RAW MERCHANT", "old_category": "insurance", "category_preserved": True}
        item = db.get_item("user@example.com", dfn)
        assert item is not None
        assert item["Company"] == "Clean Co"
        assert item["Category"] == "insurance"

    def test_update_context_round_trips(self, db: Any) -> None:
        dfn = db.add_transaction(_seed_txn())
        db.update_context("user@example.com", dfn, {"note": "hi", "score": 5, "flag": True})
        item = db.get_item("user@example.com", dfn)
        assert item is not None
        ctx = item.get("TransactionContext")
        assert ctx is not None, "TransactionContext missing after update_context"
        assert ctx.get("note") == "hi"
        # DynamoDB stores numbers as Decimal; SQLite re-coerces on read — both are Decimal.
        assert _num(ctx.get("score")) == 5
        assert ctx.get("flag") is True

    # -- delete surface -----------------------------------------------------

    def test_set_deleted_round_trip(self, db: Any) -> None:
        dfn = db.add_transaction(_seed_txn())
        assert db.set_deleted("user@example.com", dfn, deleted=True) is None
        item = db.get_item("user@example.com", dfn)
        assert item is not None
        assert item.get("DeletedAt")  # a timestamp string is present
        db.set_deleted("user@example.com", dfn, deleted=False)
        restored = db.get_item("user@example.com", dfn)
        assert restored is not None
        assert restored.get("DeletedAt") is None

    def test_set_comment_round_trip(self, db: Any) -> None:
        dfn = db.add_transaction(_seed_txn())
        assert db.set_comment("user@example.com", dfn, "hello") is None
        item = db.get_item("user@example.com", dfn)
        assert item is not None
        assert item.get("Comment") == "hello"
        # Clearing returns the previous value and removes the attribute.
        assert db.set_comment("user@example.com", dfn, None) == "hello"
        cleared = db.get_item("user@example.com", dfn)
        assert cleared is not None
        assert cleared.get("Comment") is None

    def test_permanently_delete_returns_item_then_none(self, db: Any) -> None:
        dfn = db.add_transaction(_seed_txn(company="ByeCo"))
        deleted = db.permanently_delete("user@example.com", dfn)
        assert deleted is not None
        assert deleted.get("Company") == "ByeCo"
        assert db.get_item("user@example.com", dfn) is None
        # A second delete of the now-absent row returns falsy on both backends.
        assert not db.permanently_delete("user@example.com", dfn)

    # -- query surface ------------------------------------------------------

    def test_scan_and_count_by_category_exclude_deleted(self, db: Any) -> None:
        dfn_a = db.add_transaction(_seed_txn(company="Store A", date="02/15/2026 10:30 PST", category="groceries"))
        db.add_transaction(_seed_txn(company="Store B", date="02/16/2026 10:30 PST", category="groceries"))
        db.add_transaction(_seed_txn(company="Diner", date="02/17/2026 10:30 PST", category="dining"))
        # Soft-deleted rows drop out of both scan and count.
        db.set_deleted("user@example.com", dfn_a, deleted=True)

        assert db.count_by_category("groceries") == 1
        keys = db.scan_by_category("groceries")
        assert len(keys) == 1
        assert keys[0]["ForwardedTo"] == "user@example.com"
        assert "DateFileName" in keys[0]
        # Query is case-insensitive on both backends.
        assert db.count_by_category("Dining") == 1
        assert db.count_by_category("nonexistent") == 0
        assert db.scan_by_category("nonexistent") == []

    def test_query_month_partition_scopes_to_month(self, db: Any) -> None:
        db.add_transaction(_seed_txn(company="Feb Store", amount=10.0, date="02/15/2026 10:30 PST"))
        db.add_transaction(_seed_txn(company="Mar Store", amount=20.0, date="03/20/2026 10:30 PST"))

        feb = db.query_month_partition("user@example.com", "2026-02")
        assert len(feb) == 1
        assert feb[0]["Company"] == "Feb Store"
        assert _num(feb[0]["Amount"]) == 10.0
        assert len(db.query_month_partition("user@example.com", "2026-03")) == 1
        assert db.query_month_partition("user@example.com", "2026-04") == []

    def test_scan_all_transactions_returns_every_row(self, db: Any) -> None:
        db.add_transaction(_seed_txn(company="A", date="02/15/2026 10:30 PST"))
        db.add_transaction(_seed_txn(company="B", date="02/16/2026 10:30 PST"))
        rows = db.scan_all_transactions()
        assert len(rows) == 2
        assert {r["Company"] for r in rows} == {"A", "B"}
        # Both backends return rows sorted ascending by DateFileName.
        assert [r["DateFileName"] for r in rows] == sorted(r["DateFileName"] for r in rows)

    def test_get_recent_audits_newest_first_bounded_and_excludes_deleted(self, db: Any) -> None:
        db.add_transaction(_seed_txn(company="A", date="02/15/2026 10:30 PST", category="groceries"))
        dfn_b = db.add_transaction(_seed_txn(company="B", date="02/16/2026 10:30 PST", category="dining"))
        db.add_transaction(_seed_txn(company="C", date="02/17/2026 10:30 PST", category="transport"))
        db.set_deleted("user@example.com", dfn_b, deleted=True)

        audits = db.get_recent_audits(limit=25)
        assert len(audits) == 2  # soft-deleted row excluded
        cats = [a["Category"].lower() for a in audits]
        assert set(cats) == {"groceries", "transport"}
        assert cats[0] == "transport"  # newest DateFileName first
        # The limit is honored and returns the newest row.
        limited = db.get_recent_audits(limit=1)
        assert len(limited) == 1
        assert limited[0]["Category"].lower() == "transport"

    def test_get_hash_index_maps_partition_hashes(self, db: Any) -> None:
        from src.finance.transaction_hash import generate_transaction_hash

        a = _seed_txn(company="A", file_name="a.eml")
        b = _seed_txn(company="B", date="03/01/2026 09:00 PST", file_name="b.eml")
        dfn_a = db.add_transaction(dict(a))
        dfn_b = db.add_transaction(dict(b))
        db.add_transaction(_seed_txn(forwarded_to="other@example.com", company="C", file_name="c.eml"))

        index = db.get_hash_index("user@example.com")
        assert index == {generate_transaction_hash(a): dfn_a, generate_transaction_hash(b): dfn_b}
        assert db.get_hash_index("nobody@example.com") == {}

    def test_get_hash_index_lowest_date_file_name_wins(self, db: Any) -> None:
        from src.finance.transaction_hash import generate_transaction_hash

        # Two stored rows sharing one hash (legacy duplicates): force-insert both.
        row = _seed_txn()
        late = db._insert_imported(dict(row, file_name="z_late.eml"), None)
        early = db._insert_imported(dict(row, file_name="a_early.eml"), None)
        assert early < late
        assert db.get_hash_index("user@example.com") == {generate_transaction_hash(row): early}

    def test_bulk_import_dedups_in_batch_and_reads_index_once(self, db: Any, monkeypatch: pytest.MonkeyPatch) -> None:
        db.add_transaction(_seed_txn(company="Existing", file_name="existing.eml"))
        index_loads: list[str] = []
        real_index = db.get_hash_index

        def counting_index(forwarded_to: str) -> dict[str, str]:
            index_loads.append(forwarded_to)
            return real_index(forwarded_to)

        def no_per_row_lookup(*_a: Any, **_kw: Any) -> None:
            raise AssertionError("bulk import must not look up hashes row by row")

        monkeypatch.setattr(db, "get_hash_index", counting_index)
        monkeypatch.setattr(db, "find_date_file_name_by_hash", no_per_row_lookup)

        new = _seed_txn(company="New", date="02/20/2026 10:30 PST", file_name="new.eml")
        rows = [
            _seed_txn(company="Existing", file_name="existing.eml"),  # already stored
            dict(new),
            dict(new),  # in-batch duplicate of the row above
            _seed_txn(forwarded_to="other@example.com", company="Elsewhere", file_name="o.eml"),
        ]
        counts = db.bulk_add_transactions(rows, strategy="skip")
        assert counts == {"inserted": 2, "updated": 0, "skipped": 2, "invalid": 0, "errors": 0}
        assert sorted(index_loads) == ["other@example.com", "user@example.com"]

    def test_bulk_keep_both_walks_occurrences_within_batch(self, db: Any) -> None:
        row = _seed_txn(file_name="dup.eml")
        db.add_transaction(dict(row))
        counts = db.bulk_add_transactions([dict(row), dict(row)], strategy="keep_both")
        assert counts["inserted"] == 2
        names = sorted(db.get_hash_index("user@example.com").values())
        assert len(names) == 3
        assert [n.rsplit("_", 1)[-1] for n in names] == ["dup.eml", "dup.eml.occ1", "dup.eml.occ2"]

    def test_bulk_overwrite_replaces_then_overwrites_again(self, db: Any) -> None:
        from src.finance.transaction_hash import generate_transaction_hash

        row = _seed_txn(file_name="dup.eml")
        db.add_transaction(dict(row))
        counts = db.bulk_add_transactions(
            [dict(row, comment="first"), dict(row, comment="second")], strategy="overwrite"
        )
        assert counts["updated"] == 2
        index = db.get_hash_index("user@example.com")
        assert list(index) == [generate_transaction_hash(row)]
        item = db.get_item("user@example.com", index[generate_transaction_hash(row)])
        assert item is not None
        assert item["Comment"] == "second"

    def test_set_ignored_many_flips_every_key(self, db: Any) -> None:
        dfn_a = db.add_transaction(_seed_txn(company="A", file_name="a.eml"))
        dfn_b = db.add_transaction(_seed_txn(company="B", file_name="b.eml"))
        dfn_c = db.add_transaction(_seed_txn(company="C", file_name="c.eml"))
        keys = [("user@example.com", dfn_a), ("user@example.com", dfn_b)]
        assert db.set_ignored_many(keys, True) == 2
        assert bool(db.get_item("user@example.com", dfn_a).get("Ignored")) is True
        assert bool(db.get_item("user@example.com", dfn_b).get("Ignored")) is True
        assert bool(db.get_item("user@example.com", dfn_c).get("Ignored")) is False
        assert db.set_ignored_many(keys[:1], False) == 1
        assert bool(db.get_item("user@example.com", dfn_a).get("Ignored")) is False

    @staticmethod
    def _stmt_txn(**overrides: Any) -> dict[str, Any]:
        base = {
            "forwarded_to": "user@example.com",
            "date": "2026-02-10",
            "amount": 25.0,
            "company": "Hydro",
            "institution": "RBC",
            "transaction_type": "withdrawal",
            "category": "utilities",
            "statement_source": "RBC_Chequing_2026-02",
        }
        base.update(overrides)
        return base

    def test_statement_import_with_known_hashes_matches_storage_check(self, db: Any) -> None:
        existing = db.add_statement_transaction(self._stmt_txn())
        known = db.get_hash_index("user@example.com")
        assert list(known.values()) == [existing]

        # Preloaded map: duplicate detected without a storage lookup ...
        assert db.add_statement_transaction(self._stmt_txn(), known_hashes=known) is False
        # ... a new row is written and joins the map ...
        new = db.add_statement_transaction(self._stmt_txn(amount=30.0), known_hashes=known)
        assert isinstance(new, str)
        assert sorted(known.values()) == sorted([existing, new])
        assert known == db.get_hash_index("user@example.com")
        # ... so a repeat within the same import is a duplicate too.
        assert db.add_statement_transaction(self._stmt_txn(amount=30.0), known_hashes=known) is False

    def test_classify_duplicates_reads_each_partition_once(self, db: Any, monkeypatch: pytest.MonkeyPatch) -> None:
        from src.finance.backup_import import classify_duplicates
        from src.finance.transaction_hash import generate_transaction_hash

        stored = _seed_txn(company="Stored", file_name="stored.eml")
        db.add_transaction(dict(stored))
        loads: list[str] = []
        real_index = db.get_hash_index

        def counting_index(forwarded_to: str) -> dict[str, str]:
            loads.append(forwarded_to)
            return real_index(forwarded_to)

        monkeypatch.setattr(db, "get_hash_index", counting_index)
        rows = [
            dict(stored),
            _seed_txn(company="Fresh", file_name="fresh.eml"),
            _seed_txn(company="Fresh 2", file_name="fresh2.eml"),
            _seed_txn(forwarded_to="other@example.com", company="Stored", file_name="stored.eml"),
        ]
        assert classify_duplicates(db, rows) == [generate_transaction_hash(stored)]
        assert sorted(loads) == ["other@example.com", "user@example.com"]


# ---------------------------------------------------------------------------
# bulk_add_transactions error semantics (AUDIT Q2 / L7)
#
# The writer helpers now RAISE on infrastructure failure instead of returning
# None, and ``bulk_add_transactions`` catches per-row exceptions into a distinct
# ``errors`` bucket. This must hold identically for both backends: an
# infrastructure exception is an ``errors`` row, while a bad-data row (missing
# amount) stays an ``invalid`` row — the two are never conflated.
# ---------------------------------------------------------------------------


class TestBulkImportErrorSemantics:
    @pytest.fixture(params=["dynamodb", "sqlite"])
    def db_and_error(self, request: pytest.FixtureRequest, dyn_resource: Any, tmp_path: Path) -> tuple[Any, Exception]:
        """Return (db, representative_infrastructure_error) for each backend."""
        if request.param == "dynamodb":
            return (
                TransactionsDB(dyn_resource=dyn_resource),
                ClientError({"Error": {"Code": "InternalServerError", "Message": "boom"}}, "PutItem"),
            )
        return (
            TransactionsDBLocal(db_path=tmp_path / "txns.db"),
            sqlite3.OperationalError("database is locked"),
        )

    def test_infra_failure_counts_as_error_not_invalid(
        self, db_and_error: tuple[Any, Exception], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A write that raises mid-batch lands in ``errors`` — not ``invalid`` — and the batch keeps going."""
        db, infra_error = db_and_error
        real_insert = db._insert_imported

        def flaky_insert(row: dict[str, Any], audit: Any, occurrence: int = 0) -> Any:
            if row.get("company") == "Boom Co":
                raise infra_error
            return real_insert(row, audit, occurrence=occurrence)

        monkeypatch.setattr(db, "_insert_imported", flaky_insert)
        rows = [
            _seed_txn(company="Good Co", amount=10.0, date="02/15/2026 10:30 PST"),
            _seed_txn(company="Boom Co", amount=20.0, date="02/16/2026 10:30 PST"),
        ]
        counts = db.bulk_add_transactions(rows, strategy="skip")
        assert counts["inserted"] == 1
        assert counts["errors"] == 1
        assert counts["invalid"] == 0

    def test_invalid_data_and_infra_failure_are_distinct_buckets(
        self, db_and_error: tuple[Any, Exception], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """One batch with a bad-data row AND an infrastructure failure pins the two buckets apart."""
        db, infra_error = db_and_error
        real_insert = db._insert_imported

        def flaky_insert(row: dict[str, Any], audit: Any, occurrence: int = 0) -> Any:
            if row.get("company") == "Boom Co":
                raise infra_error
            return real_insert(row, audit, occurrence=occurrence)

        monkeypatch.setattr(db, "_insert_imported", flaky_insert)
        rows = [
            _seed_txn(company="Good Co", amount=10.0, date="02/15/2026 10:30 PST"),
            _seed_txn(company="No Amount Co", amount=None, date="02/16/2026 10:30 PST"),  # invalid data
            _seed_txn(company="Boom Co", amount=20.0, date="02/17/2026 10:30 PST"),  # infra failure
        ]
        counts = db.bulk_add_transactions(rows, strategy="skip")
        assert counts["inserted"] == 1
        assert counts["invalid"] == 1
        assert counts["errors"] == 1


# ---------------------------------------------------------------------------
# _resolve_enrich_category — pure decision function (storage-agnostic)
# ---------------------------------------------------------------------------


class TestResolveEnrichCategory:
    _resolve = staticmethod(TransactionsDBBase._resolve_enrich_category)  # pyright: ignore[reportPrivateUsage]

    def test_falsy_existing_category_never_preserved(self) -> None:
        assert self._resolve(None, "manual", "miscellaneous", "statement_enrich") is False
        assert self._resolve("", "manual", "miscellaneous", "statement_enrich") is False

    def test_equal_category_not_preserved(self) -> None:
        # No-op write is fine — case-insensitive equality short-circuits to False.
        assert self._resolve("Insurance", "manual", "insurance", "statement_enrich") is False

    def test_manual_incoming_source_always_overwrites(self) -> None:
        assert self._resolve("insurance", "manual", "dining", "manual") is False

    def test_manual_existing_source_preserved(self) -> None:
        assert self._resolve("insurance", "manual", "dining", "statement_enrich") is True

    def test_misc_incoming_over_real_existing_preserved(self) -> None:
        assert self._resolve("groceries", "ai", "miscellaneous", "statement_enrich") is True
        assert self._resolve("groceries", None, "miscellaneous", "statement_enrich") is True

    def test_non_manual_real_incoming_overwrites(self) -> None:
        assert self._resolve("groceries", "ai", "dining", "statement_enrich") is False
