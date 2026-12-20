"""Transaction extraction tool — parses bank statement content and returns structured transactions."""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from langchain_core.tools import tool

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Ukrainian locale helpers
# ---------------------------------------------------------------------------

_UA_TRANSLITERATION = {
    "А": "A", "Б": "B", "В": "V", "Г": "H", "Ґ": "G", "Д": "D",
    "Е": "E", "Є": "YE", "Ж": "ZH", "З": "Z", "И": "Y", "І": "I",
    "Ї": "YI", "Й": "Y", "К": "K", "Л": "L", "М": "M", "Н": "N",
    "О": "O", "П": "P", "Р": "R", "С": "S", "Т": "T", "У": "U",
    "Ф": "F", "Х": "KH", "Ц": "TS", "Ч": "CH", "Ш": "SH", "Щ": "SHCH",
    "Ь": "", "Ю": "YU", "Я": "YA",
}
_UA_TRANSLITERATION.update({k.lower(): v.lower() for k, v in _UA_TRANSLITERATION.items()})


def _normalize_date(raw: str) -> str | None:
    """Convert common Ukrainian date formats to ISO 8601 (YYYY-MM-DD)."""
    raw = raw.strip()
    for fmt in ("%d.%m.%Y", "%d/%m/%Y", "%Y-%m-%d", "%d%m%Y", "%Y%m%d"):
        try:
            return datetime.strptime(raw, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def _normalize_amount(raw: str) -> Decimal | None:
    """Parse Ukrainian number format: period=thousands separator, comma=decimal."""
    raw = raw.strip().replace(" ", "").replace("\xa0", "")
    if not raw:
        return None
    # Determine decimal separator: if last separator is comma with ≤2 trailing digits
    # treat as comma-decimal; otherwise treat period as decimal
    comma_pos = raw.rfind(",")
    dot_pos = raw.rfind(".")
    if comma_pos > dot_pos:
        # comma is the decimal separator
        raw = raw.replace(".", "").replace(",", ".")
    else:
        # period is the decimal separator (or no decimal separator)
        raw = raw.replace(",", "")
    try:
        return Decimal(raw)
    except InvalidOperation:
        return None


def _normalize_currency(raw: str) -> str:
    """Normalize Ukrainian currency strings to ISO 4217."""
    mapping = {
        "грн": "UAH", "ГРН": "UAH", "UAN": "UAH", "гривня": "UAH",
        "uah": "UAH", "usd": "USD", "eur": "EUR", "USD": "USD", "EUR": "EUR",
    }
    return mapping.get(raw.strip(), raw.strip().upper()[:3])


# ---------------------------------------------------------------------------
# MT940 native parser
# ---------------------------------------------------------------------------

def _parse_mt940(content: str) -> list[dict[str, Any]]:
    """Parse MT940 tags deterministically without LLM."""
    transactions: list[dict[str, Any]] = []
    lines = content.splitlines()
    current_61: str | None = None
    current_86: list[str] = []
    currency = "UAH"

    # Extract currency from :60F:
    for line in lines:
        m = re.match(r":60[FM]:[DC](\d{6})([A-Z]{3})([\d,]+)", line)
        if m:
            currency = m.group(2)
            break

    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith(":61:"):
            if current_61:
                transactions.append(_build_mt940_txn(current_61, current_86, currency))
            current_61 = line[4:]
            current_86 = []
        elif line.startswith(":86:") and current_61:
            current_86.append(line[4:])
        elif current_86 is not None and not line.startswith(":") and current_61:
            # continuation of :86:
            current_86.append(line)
        i += 1

    if current_61:
        transactions.append(_build_mt940_txn(current_61, current_86, currency))

    return transactions


def _build_mt940_txn(tag61: str, tag86_lines: list[str], currency: str) -> dict[str, Any]:
    """Build a transaction dict from :61: and :86: content."""
    # :61: format: YYMMDD[MMDD][D|C|RD|RC]<amount>N<ref>[//bankref]
    m = re.match(r"(\d{6})(\d{4})?([DC]|RD|RC)([\d,]+)N?(\S+)?", tag61)
    if not m:
        return {
            "transaction_date": None, "value_date": None,
            "amount": None, "currency": currency,
            "description": " ".join(tag86_lines),
            "confidence_score": 40,
            "confidence_reason": "Could not parse :61: tag structure",
        }
    yy_mm_dd = m.group(1)
    dc = m.group(3)
    amount_str = m.group(4).replace(",", ".")
    reference = m.group(5) or "NONREF"
    description = " ".join(tag86_lines)

    try:
        year = 2000 + int(yy_mm_dd[:2])
        month = int(yy_mm_dd[2:4])
        day = int(yy_mm_dd[4:6])
        iso_date = f"{year:04d}-{month:02d}-{day:02d}"
    except ValueError:
        iso_date = None

    try:
        amount = Decimal(amount_str)
        if dc in ("D", "RD"):
            amount = -amount
    except InvalidOperation:
        amount = None

    confidence = 95 if iso_date and amount is not None else 50

    return {
        "transaction_date": iso_date,
        "value_date": iso_date,
        "amount": str(amount) if amount is not None else None,
        "currency": currency,
        "description": description,
        "counterparty_name": None,
        "counterparty_iban": None,
        "reference": reference,
        "confidence_score": confidence,
        "confidence_reason": None if confidence >= 85 else "Partial MT940 parse",
    }


# ---------------------------------------------------------------------------
# CSV parser
# ---------------------------------------------------------------------------

def _parse_csv(content: str) -> list[dict[str, Any]]:
    """Parse common Ukrainian bank CSV formats."""
    import csv
    import io

    transactions: list[dict[str, Any]] = []
    # Try different delimiters
    for delimiter in (",", ";", "\t", "|"):
        reader = csv.reader(io.StringIO(content), delimiter=delimiter)
        rows = list(reader)
        if len(rows) > 1 and len(rows[0]) >= 3:
            # Find header row
            header_row_idx = 0
            for idx, row in enumerate(rows[:5]):
                row_lower = " ".join(row).lower()
                if any(kw in row_lower for kw in ["date", "дата", "amount", "сума", "sum"]):
                    header_row_idx = idx
                    break

            headers = [h.strip().lower() for h in rows[header_row_idx]]
            data_rows = rows[header_row_idx + 1:]

            for row in data_rows:
                if not any(row):
                    continue
                txn = _map_csv_row(headers, row)
                if txn:
                    transactions.append(txn)
            if transactions:
                break
    return transactions


def _map_csv_row(headers: list[str], row: list[str]) -> dict[str, Any] | None:
    """Map a CSV row to transaction fields using flexible header matching."""
    date_keys = ["date", "дата", "operation_date", "dat"]
    amount_keys = ["amount", "сума", "sum", "debit", "credit", "дебет", "кредит", "turnover"]
    desc_keys = ["description", "опис", "purpose", "narrative", "details", "призначення"]
    curr_keys = ["currency", "валюта", "ccy"]
    iban_keys = ["iban", "account", "рахунок", "counterparty_iban"]
    name_keys = ["counterparty", "контрагент", "name", "назва", "partner"]
    ref_keys = ["reference", "ref", "document", "docnum", "номер"]

    def find(keys):
        for k in keys:
            for i, h in enumerate(headers):
                if k in h and i < len(row):
                    return row[i].strip()
        return None

    raw_date = find(date_keys)
    raw_amount = find(amount_keys)

    if not raw_date and not raw_amount:
        return None  # skip non-data rows

    iso_date = _normalize_date(raw_date) if raw_date else None
    amount = _normalize_amount(raw_amount) if raw_amount else None
    currency_raw = find(curr_keys) or "UAH"
    currency = _normalize_currency(currency_raw)
    description = find(desc_keys) or ""
    counterparty_iban = find(iban_keys)
    counterparty_name = find(name_keys)
    reference = find(ref_keys)

    # Confidence scoring
    confidence = 100
    reason = None
    if iso_date is None:
        confidence = min(confidence, 55)
        reason = f"Date field could not be parsed: '{raw_date}'"
    if amount is None:
        confidence = min(confidence, 45)
        reason = f"Amount field could not be parsed: '{raw_amount}'"

    return {
        "transaction_date": iso_date,
        "value_date": iso_date,
        "amount": str(amount) if amount is not None else None,
        "currency": currency,
        "description": description,
        "counterparty_name": counterparty_name,
        "counterparty_iban": counterparty_iban,
        "reference": reference,
        "confidence_score": confidence,
        "confidence_reason": reason,
    }


# ---------------------------------------------------------------------------
# XML parser
# ---------------------------------------------------------------------------

def _parse_xml(content: str) -> list[dict[str, Any]]:
    """Parse common Ukrainian bank XML statement formats."""
    import xml.etree.ElementTree as ET

    try:
        root = ET.fromstring(content)
    except ET.ParseError:
        return []

    transactions: list[dict[str, Any]] = []
    # Look for transaction elements by common tag names
    txn_tags = ["transaction", "trn", "oper", "operation", "операція", "проводка", "row", "record"]
    txn_elements = []
    for tag in txn_tags:
        txn_elements = root.findall(f".//{tag}")
        if txn_elements:
            break
    if not txn_elements:
        # Try all second-level children
        txn_elements = list(root)

    for elem in txn_elements:
        txn = _map_xml_element(elem)
        if txn:
            transactions.append(txn)

    return transactions


def _map_xml_element(elem) -> dict[str, Any] | None:
    """Extract transaction fields from an XML element."""
    import xml.etree.ElementTree as ET

    def find_text(*names):
        for name in names:
            node = elem.find(name) or elem.find(f".//{name}")
            if node is not None and node.text:
                return node.text.strip()
            # Also check attributes
            val = elem.get(name)
            if val:
                return val.strip()
        return None

    raw_date = find_text("date", "Date", "DATE", "TRANDATE", "operDate", "дата", "DATEA")
    raw_amount = find_text("amount", "Amount", "AMOUNT", "SUM", "debit", "credit", "DEBIT", "CREDIT", "сума")
    if not raw_date and not raw_amount:
        return None

    iso_date = _normalize_date(raw_date) if raw_date else None
    amount = _normalize_amount(raw_amount) if raw_amount else None
    currency_raw = find_text("currency", "Currency", "CCY", "валюта") or "UAH"
    currency = _normalize_currency(currency_raw)
    description = find_text("description", "Description", "PURPOSE", "purpose", "narrative", "DETPAYMENT", "призначення") or ""
    counterparty_name = find_text("counterparty", "CORR_NAME", "partnerName", "контрагент")
    counterparty_iban = find_text("iban", "CORR_ACCOUNT", "IBAN", "account")
    reference = find_text("reference", "REF", "docNum", "DOCNO")

    confidence = 100
    reason = None
    if iso_date is None:
        confidence = min(confidence, 55)
        reason = f"Date field could not be parsed: '{raw_date}'"
    if amount is None:
        confidence = min(confidence, 45)
        reason = f"Amount field could not be parsed: '{raw_amount}'"

    return {
        "transaction_date": iso_date,
        "value_date": iso_date,
        "amount": str(amount) if amount is not None else None,
        "currency": currency,
        "description": description,
        "counterparty_name": counterparty_name,
        "counterparty_iban": counterparty_iban,
        "reference": reference,
        "confidence_score": confidence,
        "confidence_reason": reason,
    }


# ---------------------------------------------------------------------------
# Main tool
# ---------------------------------------------------------------------------

@tool
def extract_transactions_tool(
    file_format: str,
    content_text: str = "",
) -> dict:
    """Extract and normalize all transactions from a bank statement file.

    Uses deterministic parsers for structured formats (MT940, CSV, XML).
    Returns a list of transaction objects with confidence scores.

    Args:
        file_format: Detected file format ('mt940', 'csv', 'xml', 'pdf', 'xls', 'xlsx', 'dbf').
        content_text: Text content of the file (for text-based formats).

    Returns:
        dict with keys:
          - success (bool)
          - transactions (list[dict]): extracted transaction objects
          - total_count (int)
          - low_confidence_count (int): count of records with confidence_score < 85
          - error (str | None)
    """
    if not content_text and file_format not in ("pdf", "xls", "xlsx", "dbf"):
        return {
            "success": False, "transactions": [], "total_count": 0,
            "low_confidence_count": 0,
            "error": "content_text is required for text-based formats.",
        }

    try:
        if file_format == "mt940":
            transactions = _parse_mt940(content_text)
        elif file_format == "csv":
            transactions = _parse_csv(content_text)
        elif file_format == "xml":
            transactions = _parse_xml(content_text)
        else:
            # For binary formats (pdf, xls, xlsx, dbf) the LLM should handle extraction
            # via its own reasoning using the file-parsing skill; return placeholder
            transactions = []
            logger.warning("Binary format %s requires LLM-based extraction via skill.", file_format)
            return {
                "success": True,
                "transactions": [],
                "total_count": 0,
                "low_confidence_count": 0,
                "error": None,
                "note": (
                    f"Format '{file_format}' requires AI-based extraction. "
                    "Please use the file-parsing skill to extract transactions and "
                    "then call this tool again with the extracted content as CSV or XML."
                ),
            }

        low_conf = sum(1 for t in transactions if (t.get("confidence_score") or 0) < 85)

        if transactions:
            logger.info(
                "M2.achieved: parsing complete — transactions=%d, low_confidence=%d",
                len(transactions), low_conf,
            )
        else:
            logger.warning("M2.missed: parsing returned 0 transactions — format=%s", file_format)

        return {
            "success": True,
            "transactions": transactions,
            "total_count": len(transactions),
            "low_confidence_count": low_conf,
            "error": None,
        }

    except Exception as exc:
        logger.error("M2.missed: parsing failed — reason=%s", exc)
        return {
            "success": False,
            "transactions": [],
            "total_count": 0,
            "low_confidence_count": 0,
            "error": str(exc),
        }
