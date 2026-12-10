import re
from typing import Any

from src.finance.parser_base import AMOUNT_PATTERN, TransactionParser, merge_details, parse_amount


class CIBCParser(TransactionParser):
    def parse_purchase(self, email_body_text: str) -> dict[str, Any] | None:
        pattern = rf"Dear\s+(\w+),.*?made a purchase.*?\$({AMOUNT_PATTERN}).*?at\s+(.+?)\s+You can sign"
        match = re.search(pattern, email_body_text, re.DOTALL)
        if match:
            name, amount, company = match.groups()
            return {
                "name": name,
                "amount": parse_amount(amount),
                "company": company.rstrip("."),
                "transaction_type": "purchase",
            }
        return None

    def parse_credit(self, email_body_text: str) -> dict[str, Any] | None:
        # Mirror of the purchase alert: "You've recently received a credit
        # to your CIBC ... for $XX.XX from [MERCHANT]." A merchant credit
        # is money back, so it is typed "refund", never "purchase".
        pattern = rf"Dear\s+(\w+),.*?received a credit.*?\$({AMOUNT_PATTERN}).*?from\s+(.+?)\s+You can sign"
        match = re.search(pattern, email_body_text, re.DOTALL)
        if match:
            name, amount, company = match.groups()
            return {
                "name": name,
                "amount": parse_amount(amount),
                "company": company.rstrip("."),
                "transaction_type": "refund",
            }
        return None

    def parse_preauth_payment(self, email_body_text: str) -> dict[str, Any] | None:
        pattern = rf"Dear\s+(\w+),.*?preauthorized payment.*?\$({AMOUNT_PATTERN}).*?to\s+(.+?)\s+on"
        match = re.search(pattern, email_body_text, re.DOTALL)
        if match:
            name, amount, company = match.groups()
            return {
                "name": name,
                "amount": parse_amount(amount),
                "company": company,
                "transaction_type": "preauth",
            }
        return None

    def parse_email(self, email_body_text: str, email_details: dict[str, Any]) -> dict[str, Any]:
        # Credit first: the credit alert's footer mentions purchases, so
        # dispatch on the credit wording before the purchase wording.
        if "received a credit" in email_body_text:
            parsed_data = self.parse_credit(email_body_text)
        elif "made a purchase" in email_body_text:
            parsed_data = self.parse_purchase(email_body_text)
        elif "preauthorized payment" in email_body_text:
            parsed_data = self.parse_preauth_payment(email_body_text)
        else:
            parsed_data = None

        email_details["institution"] = "CIBC"
        return merge_details(email_details, parsed_data)
