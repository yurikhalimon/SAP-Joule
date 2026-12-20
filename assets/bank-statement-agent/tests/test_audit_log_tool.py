"""Unit tests for audit_log_tool."""

import json
import os
import tempfile
import pytest
from pathlib import Path
from unittest.mock import patch

from audit_log_tool import audit_log_tool


SAMPLE_RECORD = {
    "run_id": "test-run-001",
    "filename": "statement.csv",
    "file_format": "csv",
    "received_at": "2024-01-15T09:00:00Z",
    "extracted_count": 5,
    "low_confidence_count": 1,
    "user_confirmations": [
        {"field": "amount", "original": "1,000", "corrected": "1000.00",
         "user_id": "olena@example.com", "timestamp": "2024-01-15T09:01:00Z"}
    ],
    "mt940_filename": "UA213996220000026007233566001_20240115.mt940",
    "status": "success",
    "error": "",
}


def test_audit_log_writes_entry(tmp_path, add_agent_to_path):
    log_file = tmp_path / "audit_log.jsonl"
    with patch("audit_log_tool._AUDIT_LOG_PATH", log_file):
        result = audit_log_tool.invoke(SAMPLE_RECORD)
    assert result["success"] is True
    assert log_file.exists()
    lines = log_file.read_text().strip().splitlines()
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert entry["run_id"] == "test-run-001"
    assert entry["status"] == "success"


def test_audit_log_appends_not_overwrites(tmp_path, add_agent_to_path):
    log_file = tmp_path / "audit_log.jsonl"
    with patch("audit_log_tool._AUDIT_LOG_PATH", log_file):
        # Write first entry
        audit_log_tool.invoke(SAMPLE_RECORD)
        # Write second entry
        second_record = {**SAMPLE_RECORD, "run_id": "test-run-002", "filename": "statement2.csv"}
        audit_log_tool.invoke(second_record)

    lines = log_file.read_text().strip().splitlines()
    assert len(lines) == 2
    ids = [json.loads(line)["run_id"] for line in lines]
    assert "test-run-001" in ids
    assert "test-run-002" in ids


def test_audit_log_all_required_fields(tmp_path, add_agent_to_path):
    log_file = tmp_path / "audit_log.jsonl"
    with patch("audit_log_tool._AUDIT_LOG_PATH", log_file):
        audit_log_tool.invoke(SAMPLE_RECORD)
    entry = json.loads(log_file.read_text().strip())
    required_fields = [
        "run_id", "filename", "file_format", "received_at", "logged_at",
        "extracted_count", "low_confidence_count", "user_confirmations",
        "mt940_filename", "status",
    ]
    for field in required_fields:
        assert field in entry, f"Required field '{field}' missing from audit log entry"


def test_audit_log_failed_status(tmp_path, add_agent_to_path):
    log_file = tmp_path / "audit_log.jsonl"
    failed_record = {**SAMPLE_RECORD, "run_id": "test-run-fail", "status": "failed",
                     "error": "SAP API unavailable"}
    with patch("audit_log_tool._AUDIT_LOG_PATH", log_file):
        result = audit_log_tool.invoke(failed_record)
    assert result["success"] is True
    entry = json.loads(log_file.read_text().strip())
    assert entry["status"] == "failed"
    assert entry["error"] == "SAP API unavailable"


def test_audit_log_invalid_status(tmp_path, add_agent_to_path):
    log_file = tmp_path / "audit_log.jsonl"
    invalid_record = {**SAMPLE_RECORD, "status": "unknown"}
    with patch("audit_log_tool._AUDIT_LOG_PATH", log_file):
        result = audit_log_tool.invoke(invalid_record)
    assert result["success"] is False
    assert "Invalid status" in result["error"]
