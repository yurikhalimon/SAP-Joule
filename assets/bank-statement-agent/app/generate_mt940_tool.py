"""MT940 generation tool — produces standards-compliant SWIFT MT940 output."""

from __future__ import annotations

import logging
import re
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from langchain_core.tools import tool

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# SWIFT character set enforcement
# ---------------------------------------------------------------------------

_SWIFT_ALLOWED = re.compile(r"[^A-Za-z0-9 /\-?:()\.,'+\n\r]")

_UA_TRANSLIT = {
    "А": "A", "Б": "B", "В": "V", "Г": "H", "Ґ": "G", "Д": "D",
    "Е": "E", "Є": "YE", "Ж": "ZH", "З": "Z", "И": "Y", "І": "I",
    "Ї": "YI", "Й": "Y", "К": "K", "Л": "L", "М": "M", "Н": "N",
    "О": "O", "П": "P", "Р": "R", "С": "S", "Т": "T", "У": "U",
    "Ф": "F", "Х": "KH", "Ц": "TS", "Ч": "CH", "Ш": "SH", "Щ": "SHCH",
    "Ь": "", "Ю": "YU", "Я": "YA",
}
_UA_TRANSLIT.update({k.lower(): v.upper() for k, v in _UA_TRANSLIT.items()})


def _to_swift(text: str) -> str:
    """Transliterate Cyrillic and strip non-SWIFT characters."""
    result = []
    for ch in text:
        if ch in _UA_TRANSLIT:
            result.append(_UA_TRANSLIT[ch])
        else:
            result.append(ch)
    cleaned = "".join(result)
    return _SWIFT_ALLOWED.sub("", cleaned)


def _fmt_amount(amount: Decimal) -> str:
    """Format amount for MT940: comma decimal, no thousands, 2 decimal places minimum."""
    abs_amt = abs(amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return str(abs_amt).replace(".", ",")


def _fmt_date_yymmdd(iso_date: str) -> str:
    """Convert YYYY-MM-DD to YYMMDD."""
    try:
        d = datetime.strptime(iso_date, "%Y-%m-%d")
        return d.strftime("%y%m%d")
    except ValueError:
        return "000000"


def _fmt_date_mmdd(iso_date: str) -> str:
    """Convert YYYY-MM-DD to MMDD."""
    try:
        d = datetime.strptime(iso_date, "%Y-%m-%d")
        return d.strftime("%m%d")
    except ValueError:
        return "0101"


def _wrap_narrative(text: str, max_lines: int = 6, max_chars: int = 65) -> str:
    """Wrap narrative text to fit MT940 :86: constraints (6 lines × 65 chars)."""
    swift_text = _to_swift(text)
    lines = []
    while swift_text and len(lines) < max_lines:
        lines.append(swift_text[:max_chars])
        swift_text = swift_text[max_chars:]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main tool
# ---------------------------------------------------------------------------

@tool
def generate_mt940_tool(
    transactions: list,
    account_iban: str,
    statement_date: str,
    opening_balance: str,
    currency: str = "UAH",
    bank_bic: str = "",
    statement_number: int = 1,
) -> dict:
    """Generate a standards-compliant SWIFT MT940 bank statement file.

    Args:
        transactions: List of confirmed transaction dicts, each with:
            transaction_date (str, ISO 8601), amount (str, positive=credit negative=debit),
            description (str), reference (str, optional).
        account_iban: Account IBAN (e.g. 'UA213996220000026007233566001').
        statement_date: Statement date in ISO 8601 (YYYY-MM-DD).
        opening_balance: Opening balance as a decimal string (e.g. '10500.00').
            Positive = credit balance, negative = debit balance.
        currency: ISO 4217 currency code (default: 'UAH').
        bank_bic: BIC/SWIFT code of the bank (optional).
        statement_number: Statement sequence number (default: 1).

    Returns:
        dict with keys:
          - success (bool)
          - mt940_content (str): full MT940 file content
          - filename (str): suggested filename
          - transaction_count (int)
          - closing_balance (str)
          - error (str | None)
    """
    try:
        opening = Decimal(str(opening_balance))
        date_yymmdd = _fmt_date_yymmdd(statement_date)
        date_mmdd = _fmt_date_mmdd(statement_date)
        clean_date = statement_date.replace("-", "")

        # Account identification
        account_id = account_iban
        if bank_bic:
            account_id = f"{account_iban}/{bank_bic}"

        # Reference
        ref = f"STMT{clean_date}{statement_number:02d}"[:16]

        # Statement number tag
        stmt_num = f"{statement_number:05d}/01"

        # Opening balance tag
        ob_indicator = "D" if opening < 0 else "C"
        ob_tag = f":60F:{ob_indicator}{date_yymmdd}{currency}{_fmt_amount(opening)}"

        # Build transaction lines
        txn_lines: list[str] = []
        running_balance = opening

        for txn in transactions:
            txn_date = txn.get("transaction_date") or statement_date
            value_yymmdd = _fmt_date_yymmdd(txn_date)
            entry_mmdd = _fmt_date_mmdd(txn_date)

            try:
                amt = Decimal(str(txn.get("amount", "0")))
            except Exception:
                amt = Decimal("0")

            running_balance += amt
            dc = "C" if amt >= 0 else "D"
            abs_amt = _fmt_amount(amt)

            ref_str = _to_swift(str(txn.get("reference") or "NONREF"))[:16] or "NONREF"

            tag61 = f":61:{value_yymmdd}{entry_mmdd}{dc}{abs_amt}N{ref_str}"

            description = str(txn.get("description") or "")
            narrative = _wrap_narrative(description)
            tag86 = f":86:{narrative}" if narrative else ""

            txn_lines.append(tag61)
            if tag86:
                txn_lines.append(tag86)

        # Closing balance
        cb_indicator = "D" if running_balance < 0 else "C"
        cb_tag = f":62F:{cb_indicator}{date_yymmdd}{currency}{_fmt_amount(running_balance)}"

        # Assemble MT940
        parts = [
            f":20:{ref}",
            f":25:{account_id}",
            f":28C:{stmt_num}",
            ob_tag,
            *txn_lines,
            cb_tag,
        ]
        mt940_content = "\r\n".join(parts) + "\r\n"

        filename = f"{account_iban}_{clean_date}.mt940"

        logger.info(
            "M4.achieved: MT940 file generated — filename=%s, transaction_count=%d",
            filename, len(transactions),
        )

        return {
            "success": True,
            "mt940_content": mt940_content,
            "filename": filename,
            "transaction_count": len(transactions),
            "closing_balance": str(running_balance),
            "error": None,
        }

    except Exception as exc:
        logger.error("M4.missed: MT940 generation failed — reason=%s", exc)
        return {
            "success": False,
            "mt940_content": None,
            "filename": None,
            "transaction_count": 0,
            "closing_balance": None,
            "error": str(exc),
        }
