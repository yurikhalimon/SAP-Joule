"""Google Drive integration — public folder access via gdown.

No API key, no OAuth, no credentials of any kind.
Works with any Google Drive folder shared as 'Anyone with the link can view'.
"""

import logging
import os
import re
import tempfile

import gdown
import requests
from langchain_core.tools import tool

logger = logging.getLogger(__name__)

GDRIVE_FOLDER_ID = os.environ.get(
    "GDRIVE_FOLDER_ID", "1-IMKIGEu98bAZSp9uXD_y3OKFenk3HWv"
)

SUPPORTED_EXTENSIONS = {".csv", ".xml", ".pdf", ".xls", ".xlsx", ".dbf", ".sta", ".mt940", ".txt"}


@tool
def list_drive_files(folder_id: str = "") -> str:
    """List bank statement files in the shared public Google Drive folder.

    Args:
        folder_id: Optional override for the Drive folder ID.

    Returns:
        A text summary of files found, ready to process.
    """
    target = folder_id or GDRIVE_FOLDER_ID
    url = f"https://drive.google.com/drive/folders/{target}"

    try:
        resp = requests.get(url, timeout=20)
        resp.raise_for_status()
    except requests.RequestException as exc:
        return f"ERROR reaching Google Drive folder: {exc}"

    # Extract file entries from Drive HTML
    pattern = r'"([\w-]{25,})"[^>]*"([^"]+\.(?:csv|xml|pdf|xls|xlsx|dbf|sta|mt940|txt))"'
    matches = re.findall(pattern, resp.text, re.IGNORECASE)

    # Deduplicate by name
    seen = {}
    for file_id, name in matches:
        if name not in seen:
            seen[name] = file_id

    if not seen:
        return (
            "No supported bank statement files found in the Google Drive folder. "
            "Please add your file (CSV, XML, PDF, XLS, MT940, DBF) "
            "and click 'Process Files' again."
        )

    lines = [f"Found {len(seen)} file(s) ready to process:"]
    for name, file_id in seen.items():
        lines.append(f"  • {name}  (id={file_id})")
    return "\n".join(lines)


@tool
def download_drive_file(file_id: str, filename: str) -> str:
    """Download a file from the public Google Drive folder to a local temp path.

    Args:
        file_id: The Google Drive file ID.
        filename: Original filename — used to preserve the file extension.

    Returns:
        Local file path where the file was saved, or an error message.
    """
    suffix = os.path.splitext(filename)[1] or ".bin"
    tmp_path = os.path.join(tempfile.gettempdir(), f"gdrive_{file_id}{suffix}")

    url = f"https://drive.google.com/uc?id={file_id}"
    try:
        gdown.download(url=url, output=tmp_path, quiet=True, use_cookies=False)
    except Exception as exc:  # pylint: disable=broad-except
        return f"ERROR downloading '{filename}': {exc}"

    if not os.path.exists(tmp_path):
        return f"ERROR: file '{filename}' could not be downloaded."

    logger.info("Downloaded Drive file '%s' (id=%s) -> %s", filename, file_id, tmp_path)
    return tmp_path
