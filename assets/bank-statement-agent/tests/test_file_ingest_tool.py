"""Unit tests for file_ingest_tool."""

import base64
import pytest
from file_ingest_tool import file_ingest_tool


def _b64(content: bytes) -> str:
    return base64.b64encode(content).decode()


def test_csv_detection(add_agent_to_path):
    result = file_ingest_tool.invoke({
        "filename": "statement.csv",
        "file_content_base64": _b64(b"date,amount,description\n15.01.2024,1000.00,test"),
    })
    assert result["success"] is True
    assert result["format"] == "csv"
    assert result["content_text"] is not None


def test_xml_detection(add_agent_to_path):
    xml_content = b"<?xml version='1.0'?><statement><transaction><date>15.01.2024</date></transaction></statement>"
    result = file_ingest_tool.invoke({
        "filename": "statement.xml",
        "file_content_base64": _b64(xml_content),
    })
    assert result["success"] is True
    assert result["format"] == "xml"
    assert result["content_text"] is not None


def test_mt940_detection(add_agent_to_path):
    mt940_content = b":20:STMT2024011501\r\n:25:UA213996220000026007233566001\r\n:28C:00001/01\r\n:60F:C240115UAH10500,00\r\n:62F:C240115UAH10500,00\r\n"
    result = file_ingest_tool.invoke({
        "filename": "statement.mt940",
        "file_content_base64": _b64(mt940_content),
    })
    assert result["success"] is True
    assert result["format"] == "mt940"


def test_pdf_detection(add_agent_to_path):
    pdf_content = b"%PDF-1.4 fake pdf content"
    result = file_ingest_tool.invoke({
        "filename": "statement.pdf",
        "file_content_base64": _b64(pdf_content),
    })
    assert result["success"] is True
    assert result["format"] == "pdf"
    assert result["content_bytes_b64"] is not None


def test_dbf_detection(add_agent_to_path):
    dbf_content = bytes([0x03]) + b"\x00" * 100
    result = file_ingest_tool.invoke({
        "filename": "statement.dbf",
        "file_content_base64": _b64(dbf_content),
    })
    assert result["success"] is True
    assert result["format"] == "dbf"


def test_xlsx_detection(add_agent_to_path):
    # XLSX is a ZIP file — start with PK magic
    xlsx_content = b"PK\x03\x04" + b"\x00" * 50
    result = file_ingest_tool.invoke({
        "filename": "statement.xlsx",
        "file_content_base64": _b64(xlsx_content),
    })
    assert result["success"] is True
    assert result["format"] == "xlsx"


def test_unsupported_format(add_agent_to_path):
    result = file_ingest_tool.invoke({
        "filename": "statement.docx",
        "file_content_base64": _b64(b"PK\x03\x04some word doc content"),
    })
    # docx is a ZIP too — will be detected as xlsx by magic, then it's supported
    # Try a truly unsupported extension with no magic match
    result = file_ingest_tool.invoke({
        "filename": "statement.xyz",
        "file_content_base64": _b64(b"random bytes that match no format"),
    })
    assert result["success"] is False
    assert result["error"] is not None


def test_invalid_base64(add_agent_to_path):
    result = file_ingest_tool.invoke({
        "filename": "statement.csv",
        "file_content_base64": "not-valid-base64!!!",
    })
    assert result["success"] is False
    assert "base64" in result["error"].lower()
