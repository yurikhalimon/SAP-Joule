"""File ingestion tool — detects format and decodes uploaded bank statement files."""

from __future__ import annotations

import base64
import logging
from pathlib import Path

from langchain_core.tools import tool

logger = logging.getLogger(__name__)

SUPPORTED_FORMATS = {"dbf", "csv", "xml", "pdf", "xls", "xlsx", "mt940", "sta"}

# Magic byte signatures for format detection
_MAGIC: list[tuple[bytes, str]] = [
    (b"%PDF", "pdf"),
    (b"<?xml", "xml"),
    (b"<", "xml"),        # bare XML without declaration
    (b"\xd0\xcf\x11\xe0", "xls"),   # OLE2 compound doc (XLS)
    (b"PK\x03\x04", "xlsx"),         # ZIP (XLSX)
]

_MT940_MARKERS = (b":20:", b":25:", b":60F:", b":60M:")


def _detect_format_from_bytes(raw: bytes, ext: str) -> str:
    """Determine file format from magic bytes and/or extension."""
    # MT940 detection: look for SWIFT tags
    sample = raw[:512]
    if any(marker in sample for marker in _MT940_MARKERS):
        return "mt940"

    # Magic bytes
    for magic, fmt in _MAGIC:
        if raw.startswith(magic):
            return fmt

    # DBF: first byte is 0x03, 0x83, 0x8b, 0xcb (dBase versions)
    if raw and raw[0] in (0x03, 0x83, 0x8B, 0xCB, 0xF5):
        return "dbf"

    # Fall back to extension
    return ext.lower().lstrip(".")


@tool
def file_ingest_tool(filename: str, file_content_base64: str) -> dict:
    """Accept a base64-encoded bank statement file, detect its format, and return decoded content.

    Args:
        filename: Original filename including extension (e.g. 'statement.csv').
        file_content_base64: Base64-encoded file content.

    Returns:
        dict with keys:
          - success (bool)
          - filename (str)
          - format (str): detected format, one of: dbf, csv, xml, pdf, xls, xlsx, mt940
          - content_text (str | None): decoded text content for text-based formats
          - content_bytes_b64 (str | None): base64 of raw bytes for binary formats
          - error (str | None): error message if success is False
    """
    try:
        raw = base64.b64decode(file_content_base64)
    except Exception as exc:
        logger.error("Failed to decode base64 file content: %s", exc)
        return {"success": False, "filename": filename, "format": None,
                "content_text": None, "content_bytes_b64": None,
                "error": f"Invalid base64 encoding: {exc}"}

    ext = Path(filename).suffix.lower().lstrip(".")
    if ext == "sta":
        ext = "mt940"

    detected = _detect_format_from_bytes(raw, ext)

    if detected not in SUPPORTED_FORMATS:
        logger.warning("Unsupported format detected: %s (filename: %s)", detected, filename)
        return {
            "success": False,
            "filename": filename,
            "format": detected,
            "content_text": None,
            "content_bytes_b64": None,
            "error": (
                f"Unsupported file format '{detected}'. "
                f"Supported formats: {', '.join(sorted(SUPPORTED_FORMATS))}."
            ),
        }

    logger.info("M1.achieved: bank statement file received — format=%s, filename=%s", detected, filename)

    # For text-based formats, return decoded text; for binary, return base64
    text_formats = {"csv", "xml", "mt940"}
    if detected in text_formats:
        try:
            content_text = raw.decode("utf-8")
        except UnicodeDecodeError:
            try:
                content_text = raw.decode("cp1251")  # Windows Cyrillic fallback
            except UnicodeDecodeError:
                content_text = raw.decode("latin-1")
        return {
            "success": True,
            "filename": filename,
            "format": detected,
            "content_text": content_text,
            "content_bytes_b64": None,
            "error": None,
        }
    else:
        return {
            "success": True,
            "filename": filename,
            "format": detected,
            "content_text": None,
            "content_bytes_b64": base64.b64encode(raw).decode("ascii"),
            "error": None,
        }
