"""Unit tests for generate_mt940_tool."""

import pytest
from decimal import Decimal
from generate_mt940_tool import generate_mt940_tool, _fmt_amount, _to_swift


SAMPLE_TRANSACTIONS = [
    {
        "transaction_date": "2024-01-15",
        "amount": "1000.00",
        "description": "Payment for services",
        "reference": "INV-001",
    },
    {
        "transaction_date": "2024-01-15",
        "amount": "-500.00",
        "description": "Bank commission",
        "reference": "FEE-001",
    },
]


def test_mt940_generation_success(add_agent_to_path):
    result = generate_mt940_tool.invoke({
        "transactions": SAMPLE_TRANSACTIONS,
        "account_iban": "UA213996220000026007233566001",
        "statement_date": "2024-01-15",
        "opening_balance": "10000.00",
        "currency": "UAH",
        "bank_bic": "PBANUA2X",
    })
    assert result["success"] is True
    assert result["mt940_content"] is not None
    assert result["transaction_count"] == 2
    assert result["filename"].endswith(".mt940")


def test_all_mandatory_tags_present(add_agent_to_path):
    result = generate_mt940_tool.invoke({
        "transactions": SAMPLE_TRANSACTIONS,
        "account_iban": "UA213996220000026007233566001",
        "statement_date": "2024-01-15",
        "opening_balance": "10000.00",
        "currency": "UAH",
    })
    content = result["mt940_content"]
    for tag in [":20:", ":25:", ":28C:", ":60F:", ":61:", ":62F:"]:
        assert tag in content, f"Mandatory tag {tag} missing from MT940 output"


def test_closing_balance_calculation(add_agent_to_path):
    result = generate_mt940_tool.invoke({
        "transactions": SAMPLE_TRANSACTIONS,
        "account_iban": "UA213996220000026007233566001",
        "statement_date": "2024-01-15",
        "opening_balance": "10000.00",
        "currency": "UAH",
    })
    # 10000 + 1000 - 500 = 10500
    assert result["closing_balance"] == "10500.00"
    assert ":62F:C240115UAH10500,00" in result["mt940_content"]


def test_cyrillic_transliteration_in_narrative(add_agent_to_path):
    txns = [{
        "transaction_date": "2024-01-15",
        "amount": "1000.00",
        "description": "Оплата за послуги",
        "reference": "REF001",
    }]
    result = generate_mt940_tool.invoke({
        "transactions": txns,
        "account_iban": "UA213996220000026007233566001",
        "statement_date": "2024-01-15",
        "opening_balance": "0.00",
        "currency": "UAH",
    })
    content = result["mt940_content"]
    # Cyrillic should not appear in MT940
    for ch in "ОПЛАТАЗПОСЛУГИ":
        assert ch not in content, f"Cyrillic character '{ch}' found in MT940 output"


def test_zero_transactions(add_agent_to_path):
    result = generate_mt940_tool.invoke({
        "transactions": [],
        "account_iban": "UA213996220000026007233566001",
        "statement_date": "2024-01-15",
        "opening_balance": "5000.00",
        "currency": "UAH",
    })
    assert result["success"] is True
    assert result["transaction_count"] == 0
    # Closing balance should equal opening balance
    assert result["closing_balance"] == "5000.00"


def test_fmt_amount(add_agent_to_path):
    assert _fmt_amount(Decimal("1234.56")) == "1234,56"
    assert _fmt_amount(Decimal("1000")) == "1000,00"
    assert _fmt_amount(Decimal("0.5")) == "0,50"


def test_to_swift_strips_non_swift(add_agent_to_path):
    result = _to_swift("Test#123@example.com&more")
    assert "#" not in result
    assert "@" not in result
    assert "&" not in result
    assert "Test" in result


def test_filename_format(add_agent_to_path):
    result = generate_mt940_tool.invoke({
        "transactions": [],
        "account_iban": "UA213996220000026007233566001",
        "statement_date": "2024-01-15",
        "opening_balance": "0.00",
        "currency": "UAH",
    })
    assert result["filename"] == "UA213996220000026007233566001_20240115.mt940"
