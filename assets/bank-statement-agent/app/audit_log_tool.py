"""Audit log tool — writes immutable JSONL processing records for each bank statement run."""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from langchain_core.tools import tool

logger = logging.getLogger(__name__)

# Audit log file location — relative to process cwd (agent root)
_AUDIT_LOG_PATH = Path(os.environ.get("AUDIT_LOG_PATH", "audit_log.jsonl"))


@tool
def audit_log_tool(
    run_id: str,
    filename: str,
    file_format: str,
    received_at: str,
    extracted_count: int,
    low_confidence_count: int,
    user_confirmations: list,
    mt940_filename: str,
    status: str,
    error: str = "",
) -> dict:
    """Write an immutable audit log entry for a bank statement processing run.

    Each call appends one JSON line to audit_log.jsonl. Entries are never
    overwritten or deleted.

    Args:
        run_id: Unique processing run identifier (UUID4).
        filename: Original uploaded filename.
        file_format: Detected file format (e.g. 'csv', 'mt940').
        received_at: ISO 8601 timestamp when the file was received.
        extracted_count: Total number of transactions extracted.
        low_confidence_count: Number of records that required human review.
        user_confirmations: List of dicts describing user actions:
            [{"field": str, "original": str, "corrected": str, "user_id": str, "timestamp": str}]
        mt940_filename: Suggested filename of the generated MT940 file.
        status: Processing outcome — 'success' or 'failed'.
        error: Error message if status is 'failed' (empty string if success).

    Returns:
        dict with keys:
          - success (bool)
          - run_id (str)
          - log_path (str)
          - error (str | None)
    """
    if status not in ("success", "failed"):
        return {
            "success": False,
            "run_id": run_id,
            "log_path": str(_AUDIT_LOG_PATH),
            "error": f"Invalid status '{status}'. Must be 'success' or 'failed'.",
        }

    record: dict[str, Any] = {
        "run_id": run_id,
        "filename": filename,
        "file_format": file_format,
        "received_at": received_at,
        "logged_at": datetime.now(timezone.utc).isoformat(),
        "extracted_count": extracted_count,
        "low_confidence_count": low_confidence_count,
        "user_confirmations": user_confirmations or [],
        "mt940_filename": mt940_filename,
        "status": status,
        "error": error or None,
    }

    try:
        with _AUDIT_LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

        logger.info(
            "M5.achieved: audit log written — run_id=%s, filename=%s, status=%s",
            run_id, filename, status,
        )

        return {
            "success": True,
            "run_id": run_id,
            "log_path": str(_AUDIT_LOG_PATH),
            "error": None,
        }

    except Exception as exc:
        logger.error(
            "M5.missed: audit log write failed — run_id=%s, reason=%s",
            run_id, exc,
        )
        return {
            "success": False,
            "run_id": run_id,
            "log_path": str(_AUDIT_LOG_PATH),
            "error": str(exc),
        }
