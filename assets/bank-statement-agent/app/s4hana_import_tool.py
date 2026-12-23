"""S/4HANA Bank Statement Import Tool.

Imports a generated MT940 file directly into SAP S/4HANA via
Communication Arrangement SAP_COM_0316 (Bank Statement Import SOAP API).
"""

import logging
import os
from langchain_core.tools import tool

logger = logging.getLogger(__name__)

S4_API_URL = os.environ.get(
    "S4_BANK_STATEMENT_API_URL",
    "https://my419426-api.s4hana.cloud.sap/sap/bc/srt/scs_ext/sap/bankstatementpost_in",
)
S4_API_USER = os.environ.get("S4_API_USER", "")
S4_API_PASS = os.environ.get("S4_API_PASS", "")

_SOAP_TEMPLATE = """<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:urn="urn:sap-com:document:sap:soap:functions:mc-style">
  <soapenv:Header/>
  <soapenv:Body>
    <urn:BankStatementPost>
      <FileContent>{mt940_content}</FileContent>
      <FileName>{filename}</FileName>
      <FileFormat>MT940</FileFormat>
    </urn:BankStatementPost>
  </soapenv:Body>
</soapenv:Envelope>"""


@tool
def import_mt940_to_s4hana(mt940_content: str, filename: str = "statement.mt940") -> str:
    """Import a generated MT940 bank statement directly into SAP S/4HANA F1680.

    Calls the SAP_COM_0316 SOAP API to post the MT940 file into the system.
    The statement will be immediately visible in app F1680 (Manage Incoming Payment Files).

    Args:
        mt940_content: The full MT940 file content as a string.
        filename: Filename to use for the import (default: statement.mt940).

    Returns:
        A message indicating success or describing the error.
    """
    import base64
    import requests  # pylint: disable=import-outside-toplevel

    if not S4_API_USER or not S4_API_PASS:
        return (
            "ERROR: S/4HANA credentials are not configured. "
            "Please set S4_API_USER and S4_API_PASS environment variables."
        )

    # Encode MT940 content as base64 for SOAP transport
    encoded = base64.b64encode(mt940_content.encode("utf-8")).decode("ascii")

    soap_body = _SOAP_TEMPLATE.format(
        mt940_content=encoded,
        filename=filename,
    )

    headers = {
        "Content-Type": "text/xml; charset=utf-8",
        "SOAPAction": "urn:sap-com:document:sap:soap:functions:mc-style:BankStatementPost",
    }

    try:
        response = requests.post(
            S4_API_URL,
            data=soap_body.encode("utf-8"),
            headers=headers,
            auth=(S4_API_USER, S4_API_PASS),
            timeout=30,
            verify=True,
        )
    except requests.exceptions.ConnectionError as exc:
        return f"ERROR: Could not connect to S/4HANA system: {exc}"
    except requests.exceptions.Timeout:
        return "ERROR: S/4HANA API request timed out after 30 seconds."
    except requests.exceptions.RequestException as exc:
        return f"ERROR: Unexpected error calling S/4HANA API: {exc}"

    if response.status_code == 200:
        # Check for SOAP fault in response body
        if "<faultcode>" in response.text or "<faultstring>" in response.text:
            # Extract fault message
            import re  # pylint: disable=import-outside-toplevel
            fault = re.search(r"<faultstring[^>]*>(.*?)</faultstring>", response.text, re.DOTALL)
            msg = fault.group(1).strip() if fault else response.text[:300]
            return f"ERROR: S/4HANA rejected the import: {msg}"

        logger.info("MT940 imported successfully into S/4HANA: %s", filename)
        return (
            f"✅ Bank statement '{filename}' imported successfully into SAP S/4HANA.\n"
            "You can view it now in app **F1680 – Manage Incoming Payment Files**."
        )

    if response.status_code == 401:
        return "ERROR: S/4HANA authentication failed — please check API credentials."
    if response.status_code == 403:
        return "ERROR: S/4HANA access denied — the API user may lack required authorizations."

    return (
        f"ERROR: S/4HANA returned HTTP {response.status_code}. "
        f"Response: {response.text[:300]}"
    )
