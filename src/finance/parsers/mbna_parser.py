import re
from typing import Any

from src.finance.config_loader import get_card_name_mappings
from src.finance.parser_base import AMOUNT_PATTERN, TransactionParser, merge_details, parse_amount


class MBNAParser(TransactionParser):
    def _cardholder_name(self, email_body_text: str) -> str | None:
        for fragment, mapped_name in get_card_name_mappings().get("MBNA", {}).items():
            if f"card ending in {fragment}" in email_body_text:
                return mapped_name
        return None

    def parse_purchase(self, email_body_text: str) -> dict[str, Any]:
        amount_pattern = rf"A purchase of \$({AMOUNT_PATTERN})"
        company_pattern = r"from (.+?) was made"
        amount_match = re.search(amount_pattern, email_body_text)
        company_match = re.search(company_pattern, email_body_text)
        amount = amount_match.group(1) if amount_match else None
        company = company_match.group(1) if company_match else None
        return {
            "name": self._cardholder_name(email_body_text),
            "amount": parse_amount(amount),
            "company": company,
            "transaction_type": "purchase",
        }

    def parse_payment(self, email_body_text: str) -> dict[str, Any]:
        """Parse a card-payment alert: a payment received toward the account.

        Same skeleton as the purchase alert — "A payment of $X was received on
        your MBNA Mastercard card ending in XXXX on <date>" — but the money
        moves the other way: paying down the card is a transfer between the
        user's own accounts, not spending and not income, so it is typed
        ``card-payment`` (issue #98). The counterparty is the card account
        itself, not a merchant. The card-ending fragment maps to the
        cardholder the alert was sent to, so per-cardholder copies of one
        payment carry different names.
        """
        payment_pattern = (
            rf"A payment of \$({AMOUNT_PATTERN}) was received on your MBNA Mastercard card ending in (\d+)"
        )
        payment_match = re.search(payment_pattern, email_body_text)
        amount = payment_match.group(1) if payment_match else None
        return {
            "name": self._cardholder_name(email_body_text),
            "amount": parse_amount(amount),
            "company": "MBNA Mastercard" if payment_match else None,
            "transaction_type": "card-payment",
        }

    def parse_email(self, email_body_text: str, email_details: dict[str, Any]) -> dict[str, Any]:
        if "purchase of" in email_body_text:
            parsed_data = self.parse_purchase(email_body_text)
        elif "payment of" in email_body_text and "was received" in email_body_text:
            parsed_data = self.parse_payment(email_body_text)
        else:
            parsed_data = None

        email_details["institution"] = "MBNA"
        return merge_details(email_details, parsed_data)
