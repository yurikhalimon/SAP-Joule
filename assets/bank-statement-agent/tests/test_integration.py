"""Integration test — simulates a complete bank statement processing run end-to-end."""

import base64
import json
import os
import pytest
from pathlib import Path
from decimal import Decimal
from unittest.mock import patch, AsyncMock, MagicMock

from file_ingest_tool import file_ingest_tool
from extract_transactions_tool import extract_transactions_tool
from generate_mt940_tool import generate_mt940_tool
from audit_log_tool import audit_log_tool


# ---------------------------------------------------------------------------
# Sample data
# ---------------------------------------------------------------------------

CSV_CONTENT = """date,amount,currency,description,reference
15.01.2024,5000.00,UAH,Otrymano vid klienta TOV ROMASHKA,INV-2024-001
15.01.2024,-200.00,UAH,Komisiya banku za pererakhuvannya,FEE-001
16.01.2024,3000.00,UAH,Oplata za posluhy vid FOP KOVALENKO,INV-2024-002
"""


def _b64(content: str) -> str:
    return base64.b64encode(content.encode("utf-8")).decode()


# ---------------------------------------------------------------------------
# Integration test
# ---------------------------------------------------------------------------

def test_full_processing_run(tmp_path, add_agent_to_path):
    """
    Simulate the complete agent processing pipeline:
    1. Ingest CSV file
    2. Extract transactions
    3. Simulate user confirmation of one low-confidence item
    4. Generate MT940
    5. Write audit log
    Verify MT940 contains correct transaction count and audit log is written.
    """
    # Step 1: Ingest file
    ingest_result = file_ingest_tool.invoke({
        "filename": "statement_privatbank.csv",
        "file_content_base64": _b64(CSV_CONTENT),
    })
    assert ingest_result["success"] is True, f"Ingestion failed: {ingest_result.get('error')}"
    assert ingest_result["format"] == "csv"
    file_content = ingest_result["content_text"]

    # Step 2: Extract transactions
    extract_result = extract_transactions_tool.invoke({
        "file_format": "csv",
        "content_text": file_content,
    })
    assert extract_result["success"] is True, f"Extraction failed: {extract_result.get('error')}"
    transactions = extract_result["transactions"]
    assert len(transactions) >= 1

    # Step 3: Simulate human confirmation
    # In the real agent, low-confidence items would be presented for user review.
    # Here we simulate the user confirming all items (possibly correcting one).
    user_confirmations = []
    confirmed_transactions = []
    for txn in transactions:
        if txn.get("confidence_score", 100) < 85:
            # Simulate user correcting and confirming
            corrected = {**txn, "confidence_score": 100, "confidence_reason": None}
            user_confirmations.append({
                "field": "amount",
                "original": str(txn.get("amount")),
                "corrected": str(txn.get("amount")),
                "user_id": "olena@example.com",
                "timestamp": "2024-01-15T09:30:00Z",
            })
            confirmed_transactions.append(corrected)
        else:
            confirmed_transactions.append(txn)

    # Step 4: Generate MT940
    mt940_result = generate_mt940_tool.invoke({
        "transactions": confirmed_transactions,
        "account_iban": "UA213996220000026007233566001",
        "statement_date": "2024-01-15",
        "opening_balance": "10000.00",
        "currency": "UAH",
        "bank_bic": "PBANUA2X",
    })
    assert mt940_result["success"] is True, f"MT940 generation failed: {mt940_result.get('error')}"
    assert mt940_result["transaction_count"] == len(confirmed_transactions)
    assert mt940_result["filename"].endswith(".mt940")

    # Verify MT940 content has mandatory tags
    content = mt940_result["mt940_content"]
    for tag in [":20:", ":25:", ":28C:", ":60F:", ":62F:"]:
        assert tag in content, f"Tag {tag} missing from MT940"

    # Step 5: Write audit log
    log_file = tmp_path / "audit_log.jsonl"
    run_id = "integration-test-run-001"
    with patch("audit_log_tool._AUDIT_LOG_PATH", log_file):
        audit_result = audit_log_tool.invoke({
            "run_id": run_id,
            "filename": "statement_privatbank.csv",
            "file_format": "csv",
            "received_at": "2024-01-15T09:00:00Z",
            "extracted_count": len(transactions),
            "low_confidence_count": extract_result["low_confidence_count"],
            "user_confirmations": user_confirmations,
            "mt940_filename": mt940_result["filename"],
            "status": "success",
            "error": "",
        })
    assert audit_result["success"] is True, f"Audit log failed: {audit_result.get('error')}"

    # Verify audit log content
    assert log_file.exists()
    entry = json.loads(log_file.read_text().strip().splitlines()[0])
    assert entry["run_id"] == run_id
    assert entry["status"] == "success"
    assert entry["mt940_filename"] == mt940_result["filename"]


def test_processing_run_with_failed_status(tmp_path, add_agent_to_path):
    """Verify that a failed run is correctly recorded in the audit log."""
    log_file = tmp_path / "audit_log.jsonl"
    with patch("audit_log_tool._AUDIT_LOG_PATH", log_file):
        result = audit_log_tool.invoke({
            "run_id": "failed-run-001",
            "filename": "corrupt.csv",
            "file_format": "csv",
            "received_at": "2024-01-15T10:00:00Z",
            "extracted_count": 0,
            "low_confidence_count": 0,
            "user_confirmations": [],
            "mt940_filename": "",
            "status": "failed",
            "error": "File parsing returned 0 transactions",
        })
    assert result["success"] is True
    entry = json.loads(log_file.read_text().strip())
    assert entry["status"] == "failed"
    assert "0 transactions" in entry["error"]
