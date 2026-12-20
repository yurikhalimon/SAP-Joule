"""Unit tests for extract_transactions_tool."""

import pytest
from extract_transactions_tool import (
    extract_transactions_tool,
    _normalize_date,
    _normalize_amount,
    _normalize_currency,
    _parse_mt940,
    _parse_csv,
    _parse_xml,
)
from decimal import Decimal


# ---------------------------------------------------------------------------
# Helper / locale tests
# ---------------------------------------------------------------------------

def test_normalize_date_dd_mm_yyyy(add_agent_to_path):
    assert _normalize_date("15.01.2024") == "2024-01-15"


def test_normalize_date_dd_slash_mm_yyyy(add_agent_to_path):
    assert _normalize_date("15/01/2024") == "2024-01-15"


def test_normalize_date_iso(add_agent_to_path):
    assert _normalize_date("2024-01-15") == "2024-01-15"


def test_normalize_amount_comma_decimal(add_agent_to_path):
    assert _normalize_amount("1.234,56") == Decimal("1234.56")


def test_normalize_amount_plain(add_agent_to_path):
    assert _normalize_amount("500.00") == Decimal("500.00")


def test_normalize_currency_hryvnia_variants(add_agent_to_path):
    assert _normalize_currency("грн") == "UAH"
    assert _normalize_currency("UAN") == "UAH"
    assert _normalize_currency("UAH") == "UAH"


# ---------------------------------------------------------------------------
# MT940 parser tests
# ---------------------------------------------------------------------------

MT940_SAMPLE = """:20:STMT2024011501
:25:UA213996220000026007233566001/PBANUA2X
:28C:00001/01
:60F:C240115UAH10500,00
:61:2401150115C1000,00NNONREF
:86:OPLATA ZA POSLUHY
:61:2401150115D500,00NNONREF
:86:KOMISIYA BANKU
:62F:C240115UAH11000,00
"""


def test_mt940_parses_transactions(add_agent_to_path):
    txns = _parse_mt940(MT940_SAMPLE)
    assert len(txns) == 2


def test_mt940_credit_positive(add_agent_to_path):
    txns = _parse_mt940(MT940_SAMPLE)
    credit_txn = next(t for t in txns if Decimal(t["amount"]) > 0)
    assert Decimal(credit_txn["amount"]) == Decimal("1000.00")


def test_mt940_debit_negative(add_agent_to_path):
    txns = _parse_mt940(MT940_SAMPLE)
    debit_txn = next(t for t in txns if Decimal(t["amount"]) < 0)
    assert Decimal(debit_txn["amount"]) == Decimal("-500.00")


def test_mt940_high_confidence(add_agent_to_path):
    txns = _parse_mt940(MT940_SAMPLE)
    for t in txns:
        assert t["confidence_score"] >= 85


# ---------------------------------------------------------------------------
# CSV parser tests
# ---------------------------------------------------------------------------

CSV_SAMPLE = """date,amount,currency,description,counterparty_name
15.01.2024,1.000,00,UAH,Oplata za posluhy,TOV Romashka
16.01.2024,-500,00,UAH,Komisiya,BANK
"""

CSV_SEMICOLON = "date;amount;currency;description\n15.01.2024;1000,50;UAH;Test payment\n"


def test_csv_parses_transactions(add_agent_to_path):
    txns = _parse_csv("date,amount,description\n15.01.2024,1000.00,Test\n")
    assert len(txns) >= 1


def test_csv_semicolon_delimiter(add_agent_to_path):
    txns = _parse_csv(CSV_SEMICOLON)
    assert len(txns) >= 1


def test_csv_low_confidence_on_bad_date(add_agent_to_path):
    txns = _parse_csv("date,amount\nNOT-A-DATE,1000.00\n")
    if txns:
        assert txns[0]["confidence_score"] < 85
        assert txns[0]["confidence_reason"] is not None


# ---------------------------------------------------------------------------
# XML parser tests
# ---------------------------------------------------------------------------

XML_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<statement>
  <transaction>
    <date>15.01.2024</date>
    <amount>1000.00</amount>
    <currency>UAH</currency>
    <description>Oplata za posluhy</description>
  </transaction>
  <transaction>
    <date>16.01.2024</date>
    <amount>-500.00</amount>
    <currency>UAH</currency>
    <description>Komisiya banku</description>
  </transaction>
</statement>
"""


def test_xml_parses_transactions(add_agent_to_path):
    txns = _parse_xml(XML_SAMPLE)
    assert len(txns) == 2


def test_xml_date_normalized(add_agent_to_path):
    txns = _parse_xml(XML_SAMPLE)
    assert txns[0]["transaction_date"] == "2024-01-15"


# ---------------------------------------------------------------------------
# Tool-level tests
# ---------------------------------------------------------------------------

def test_tool_csv_success(add_agent_to_path):
    result = extract_transactions_tool.invoke({
        "file_format": "csv",
        "content_text": "date,amount,description\n15.01.2024,1000.00,Test\n",
    })
    assert result["success"] is True
    assert result["total_count"] >= 1


def test_tool_mt940_success(add_agent_to_path):
    result = extract_transactions_tool.invoke({
        "file_format": "mt940",
        "content_text": MT940_SAMPLE,
    })
    assert result["success"] is True
    assert result["total_count"] == 2


def test_tool_xml_success(add_agent_to_path):
    result = extract_transactions_tool.invoke({
        "file_format": "xml",
        "content_text": XML_SAMPLE,
    })
    assert result["success"] is True
    assert result["total_count"] == 2


def test_tool_missing_content_error(add_agent_to_path):
    result = extract_transactions_tool.invoke({
        "file_format": "csv",
        "content_text": "",
    })
    assert result["success"] is False
