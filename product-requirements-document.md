# Product Requirements Document (PRD)

**Title:** Ukrainian Bank Statement AI Agent
**Date:** 2026-12-16
**Owner:** Finance / Treasury Team
**Solution Category:** AI Agent

---

## Product Purpose & Value Proposition

**Elevator Pitch:**
Ukrainian finance teams receive bank statements from multiple banks in up to 6 different file formats, each with its own internal structure. Today every statement is processed manually — a slow, error-prone task that delays cash visibility and burdens treasury staff. This AI agent eliminates that effort: it accepts any supported file, reads it intelligently, and posts a standardized statement to SAP F1564 Manage Bank Statements in under one minute, with near-zero data entry errors.

**Business Need:**
There is no standard SAP tool capable of handling the diversity of Ukrainian bank statement formats (DBF, CSV, XML, PDF, XLS, MT940) with bank-specific internal structures. Manual processing creates bottlenecks in treasury operations, reduces cash position accuracy, and leaves no structured audit trail. An AI-powered agent that bridges the gap between raw bank files and SAP F1564 is required.

**Expected Value:**
- Processing time reduced to under 1 minute per statement (from ~15 minutes)
- 100% of statements processed automatically without manual data entry
- Data entry error rate below 1%
- Full audit trail for every processed statement

**Product Objectives (Prioritized):**
1. Achieve 100% automated processing of incoming bank statements across all supported formats
2. Reduce data entry error rate to below 1% through AI parsing and human confirmation of low-confidence items
3. Post all validated statements to SAP F1564 within 1 minute of file receipt
4. Provide a complete, queryable audit log for every processing step

---

## Business Metrics

| Metric | Baseline | Target | Timeline | Process / Capability | Source |
|--------|----------|--------|----------|----------------------|--------|
| Processing time per bank statement | — | < 1 min | — | Cash & Liquidity Management / Bank Statement Import | user |
| Statement processing automation rate | — | 100% | — | Bank Statement Import | user |
| Data entry error rate | — | < 1% | — | Bank Reconciliation | user |

---

## User Profiles & Personas

### Primary Persona: Olena — Finance / Treasury Accountant

Olena is a 34-year-old treasury accountant at a mid-sized Ukrainian company. Each morning she downloads bank statements from 3–4 banks, manually re-enters transaction data into SAP, and reconciles balances before the daily cash position meeting at 9:00 AM. She works with 6 different file formats depending on the bank. She is comfortable with SAP and standard Office tools but has no programming background. Her biggest frustration is the repetitive, error-prone manual entry — a single mistyped amount can cause a reconciliation failure that takes hours to trace. She measures success by getting to the cash position meeting on time with clean, confirmed data.

### Secondary Persona: Dmytro — Bank Reconciliation Specialist

Dmytro is a 41-year-old reconciliation specialist responsible for end-of-month bank reconciliation and audit readiness. He does not process statements daily but needs to trace every posted entry back to its source file, the person who confirmed it, and the timestamp. He has been burned by reconciliation gaps caused by missing audit trails. He needs the agent to produce structured logs that he can query during internal and external audits. His success measure is a clean audit report with zero unexplained entries.

### Other User Types

- **Iryna — AP/AR Accountant**: Verifies that incoming payments posted to F1564 match open invoices. Needs confidence that posted statement data is accurate before she begins matching.
- **Finance Manager**: Reviews daily cash position reports derived from posted bank statements. Needs timely, accurate postings to make liquidity decisions.

---

## User Goals & Tasks

### For Olena (Treasury Accountant):

**Goals:**
- Process all daily bank statements before the 9:00 AM cash position meeting
- Avoid manual data entry errors that cause reconciliation failures

**Key Tasks:**
- Upload a bank statement file (any supported format) to the agent
- Review flagged low-confidence transactions and confirm or correct them
- Confirm that the statement has been posted to SAP F1564

### For Dmytro (Bank Reconciliation Specialist):

**Goals:**
- Maintain a complete, queryable audit trail for every posted bank statement
- Support internal and external audits without manual evidence collection

**Key Tasks:**
- Query the audit log for a specific statement by date, bank, or transaction ID
- Export audit records for a given period for review

---

## Product Principles

1. **Accuracy over Speed**: When in doubt, ask the user — never post a low-confidence record autonomously. A 1-second delay for confirmation is preferable to a posting error.
2. **Format Agnostic**: The agent must not require configuration per bank or format. It adapts to the input, not the other way around.
3. **Transparent Processing**: Every decision the agent makes — including confidence scores and format detection — must be visible to the user.
4. **Audit by Design**: Every processing step is logged from the moment a file is received. Logging is not optional and cannot be disabled.
5. **Fail Safe**: If the agent cannot parse a file or post to SAP with sufficient confidence, it escalates to the user rather than failing silently.

---

## Business Context

**Current State:**
Finance staff manually download bank statements from bank portals in various formats, re-key transaction data into SAP, and reconcile balances. Each statement takes approximately 15 minutes. With multiple banks and daily statements, this consumes significant staff time and introduces regular data entry errors. There is no structured audit trail linking posted SAP entries back to source files.

**Strategic Alignment:**
Automating bank statement import supports the Finance treasury strategy of improving cash visibility, reducing operational risk, and enabling finance staff to focus on analysis rather than data entry. It aligns with SAP S/4HANA Cash & Liquidity Management best practices.

**Success Criteria:**
See the Business Metrics section above.

---

## Goals and Non-Goals

### Goals (In Scope)

- Accept bank statement files in DBF, CSV, XML, PDF, XLS, and MT940 formats via manual upload
- AI-powered extraction and normalization of transaction data from any supported format
- Confidence scoring per transaction with human confirmation step for low-confidence items
- Automatic posting of validated statements to SAP F1564 via `BANKSTATEMENTPOST_IN` API
- Full audit log covering file receipt, parse result, user actions, posting outcome, and errors
- Support for Ukrainian/Cyrillic text, local date formats (DD.MM.YYYY), and locale-specific number formatting

### Non-Goals (Out of Scope)

- Automated bank statement reconciliation (matching statements to open items in SAP)
- Payment initiation or approval workflows
- Bank-specific configuration UI or format mapping maintenance screens
- Master data management (bank accounts, company codes)
- Automatic file pickup from bank portals or email (manual upload only in v1)
- Support for formats beyond the 6 specified types

---

## Requirements

### Must-Have Requirements

**R01**: Multi-Format File Ingestion

- **Problem to Solve**: Finance staff receive bank statements in 6 different file formats and cannot process them in SAP without manual reformatting.
- **User Story**: As Olena, I need to upload a bank statement file in any supported format so that the agent processes it without requiring me to convert or reformat the file first.
- **Acceptance Criteria**:
  - Given a file in DBF, CSV, XML, PDF, XLS, or MT940 format, when I upload it to the agent, then the agent accepts it and begins processing without error.
  - Given an unsupported file format, when I upload it, then the agent returns a clear error message identifying the unsupported format.
- **Maps to Objective**: Objective 1 — 100% automated processing across all supported formats
- **Priority Rank**: 1

**R02**: AI-Powered Transaction Extraction with Confidence Scoring

- **Problem to Solve**: Each bank uses its own internal structure within a given format, making rule-based parsers insufficient. Extracted data must be trustworthy enough to post to SAP.
- **User Story**: As Olena, I need the agent to extract all transactions from the uploaded file and assign a confidence score to each record so that I can identify which items need my review.
- **Acceptance Criteria**:
  - Given a successfully ingested file, when the agent parses it, then all transactions are extracted with amount, date, description, and currency fields populated.
  - Each transaction record includes a confidence score (0–100%) and a reason for low confidence where applicable.
  - Ukrainian/Cyrillic text, DD.MM.YYYY dates, and comma-decimal numbers are correctly parsed.
- **Maps to Objective**: Objective 2 — error rate below 1%
- **Priority Rank**: 2

**R03**: Human Confirmation for Low-Confidence Items

- **Problem to Solve**: AI parsing of scanned PDFs and ambiguous formats can produce incorrect extractions. Posting unreviewed errors to SAP causes reconciliation failures.
- **User Story**: As Olena, I need to review and confirm any transaction records flagged as low-confidence before they are posted to SAP so that I can prevent errors from reaching the financial system.
- **Acceptance Criteria**:
  - Given one or more transactions with confidence below the defined threshold, when parsing is complete, then the agent presents those records for user review before proceeding.
  - The user can correct field values inline and confirm or reject individual records.
  - No low-confidence record is posted to SAP without explicit user confirmation.
  - High-confidence records (above threshold) proceed to posting without requiring user action.
- **Maps to Objective**: Objective 2 — error rate below 1%
- **Priority Rank**: 3

**R04**: Automated Posting to SAP F1564

- **Problem to Solve**: Manual data entry into SAP F1564 is slow and error-prone, and prevents timely cash position updates.
- **User Story**: As Olena, I need the agent to post the validated bank statement to SAP F1564 automatically so that I do not have to enter transaction data manually.
- **Acceptance Criteria**:
  - Given all transactions confirmed (or auto-approved as high-confidence), when posting is triggered, then the agent calls the `BANKSTATEMENTPOST_IN` SOAP API and creates a bank statement entry in F1564.
  - The agent reports the SAP document number and posting status to the user upon success.
  - If the SOAP API returns an error, the agent displays the error details and does not retry automatically.
- **Maps to Objective**: Objectives 1 and 3 — 100% automation and < 1 min processing time
- **Priority Rank**: 4

**R05**: Full Audit Log

- **Problem to Solve**: There is no structured record linking SAP bank statement entries back to source files, parsing results, and user actions — making audits and reconciliation investigations difficult.
- **User Story**: As Dmytro, I need a complete audit log for every processed statement so that I can trace any posted SAP entry back to its source file, extraction result, and the person who confirmed it.
- **Acceptance Criteria**:
  - For every processed file, the audit log records: file name, format, receipt timestamp, extracted transactions, confidence scores, user confirmation actions (with user ID and timestamp), SOAP posting request and response, and final posting status.
  - Audit logs are queryable by date range, bank name, and posting status.
  - Audit log entries are immutable once written.
- **Maps to Objective**: Objective 4 — complete audit trail
- **Priority Rank**: 5

**R06**: Ukrainian Locale and Language Support

- **Problem to Solve**: Ukrainian bank statements use Cyrillic text, DD.MM.YYYY date formats, and comma as decimal separator — standard parsers fail without explicit locale handling.
- **User Story**: As Olena, I need the agent to correctly interpret Ukrainian-language fields, local date formats, and number formats so that extracted data is accurate without manual correction.
- **Acceptance Criteria**:
  - Cyrillic text in description and payee fields is preserved and correctly encoded (UTF-8).
  - Dates in DD.MM.YYYY format are correctly parsed to ISO 8601.
  - Numbers with comma decimal separator (e.g., 1.234,56) are correctly interpreted.
- **Maps to Objective**: Objective 2 — error rate below 1%
- **Priority Rank**: 6

### High-Want Requirements

**R07**: Processing Status Notifications

- **Problem to Solve**: Users upload a file and have no visibility into whether processing is in progress, complete, or failed without actively checking.
- **User Story**: As Olena, I need to receive a notification when processing is complete or when my input is required so that I do not have to monitor the agent manually.
- **Priority Rank**: 1

**R08**: Batch Processing of Multiple Files

- **Problem to Solve**: On busy days, Olena may need to process statements from several banks at once. Sequential upload is inefficient.
- **User Story**: As Olena, I need to upload multiple bank statement files at once so that the agent processes them in parallel and I can review all flagged items in a single session.
- **Priority Rank**: 2

---

## Non-Functional Requirements

### Performance

- **Latency**: End-to-end processing (file ingestion → SAP posting) must complete in under 60 seconds for well-structured formats (MT940, CSV, XML). PDF processing may take up to 90 seconds.
- **Throughput**: The agent must handle at least 20 concurrent file processing requests.

### Reliability

- **Availability**: 99.5% uptime during business hours (07:00–20:00 Kyiv time, Monday–Friday).
- **Fallback**: If SAP posting fails, the parsed and confirmed data is retained and the user is offered a retry option. Data is never lost on a posting failure.

### Explainability

- **Traceability**: Every posted SAP entry can be traced back to a source file and extraction run via the audit log.
- **Decision Logging**: Confidence scores, format detection results, and user confirmation actions are all logged.
- **Uncertainty Communication**: The agent displays confidence scores and flags low-confidence items with a human-readable reason (e.g., "Amount field ambiguous — multiple numeric values found in cell").

---

## Solution Architecture

**Architecture Overview:**
A Python-based AI agent following the A2A protocol, deployed on SAP BTP. The agent exposes a file upload interface, orchestrates AI parsing, manages the human confirmation step, and integates with SAP S/4HANA via a custom SOAP client.

**Key Components:**

- **File Ingestion Module**: Accepts uploaded files, detects format (DBF, CSV, XML, PDF, XLS, MT940), and routes to the appropriate parser.
- **AI Parsing Engine**: Uses an LLM (via SAP Generative AI Hub) to extract and normalize transaction data from any supported format, with Ukrainian locale handling.
- **Confidence Scorer**: Assigns a confidence score (0–100%) to each extracted transaction and flags items below the threshold for human review.
- **Human Confirmation Interface**: Presents low-confidence items to the user for inline review, correction, and confirmation before posting.
- **SOAP Integration Client**: Posts validated bank statement data to SAP S/4HANA F1564 via the `BANKSTATEMENTPOST_IN` SOAP API.
- **Audit Log Store**: Immutable, queryable record of every processing step per file.

**Integration Points:**

- **SAP S/4HANA `BANKSTATEMENTPOST_IN`** (SOAP): Outbound, write — creates bank statement entries in F1564. Called once per validated statement. Requires SAP credentials and network connectivity from BTP.

**Deployment Environments:**

- **Dev**: Connected to SAP S/4HANA sandbox; test files only; no production data.
- **QA**: Connected to SAP S/4HANA quality system; full end-to-end testing with anonymized real-format files.
- **Prod**: Connected to SAP S/4HANA production system; full audit logging active.

### Agent Extensibility & Instrumentation

**Agent Extensibility:**
The agent is designed with the following extension points to support future capabilities:

- **Format Parser Registry**: New file formats can be registered as plugins without modifying core agent logic.
- **Confidence Threshold Configuration**: The threshold for human review is externally configurable per deployment (default: 85%).
- **SAP Connection Profile**: SOAP endpoint, credentials, and company code are externally configured — no hardcoding.
- **Audit Log Adapter**: The audit log backend (file system, database, SAP application log) is pluggable.

**Business Step Instrumentation:**
All five milestones are instrumented with structured log statements. Log format: `[MILESTONE_ID].[achieved|missed]: [description]`.

### Automation & Agent Behaviour

**Automation Level:** Hybrid — AI-autonomous for high-confidence items; human-in-the-loop for low-confidence items and all final SAP postings.

**Actions the system performs without human approval:**
- File format detection and routing to parser
- AI-based transaction extraction for all formats
- Confidence score calculation
- Posting of high-confidence transactions (above threshold) to SAP F1564

**Actions that require human review or approval:**
- Correction and confirmation of transactions with confidence score below threshold
- Resubmission after a SOAP posting error

**Model or engine used:** LLM via SAP Generative AI Hub (GPT-4o or equivalent) for document understanding and transaction extraction.

**Knowledge & data sources accessed:**
- Uploaded bank statement file (user-provided, transient — not stored beyond the processing session)
- SAP S/4HANA F1564 (write only — posting endpoint)
- Audit log store (write and read)

**Tools or connectors invoked:**
- **File Ingestion Tool**: Accepts and validates uploaded file; detects format — read-only side effect.
- **AI Parsing Tool**: Calls SAP Generative AI Hub LLM to extract transactions from file content — read-only side effect.
- **BANKSTATEMENTPOST_IN SOAP Client**: Posts validated statement to SAP F1564 — **write, high-risk**. Only invoked after user confirmation of all flagged items.

**Guardrails & fail-safes:**
- Never post to SAP without user confirmation of all low-confidence records.
- Never overwrite or delete an existing bank statement entry in SAP — post only, no updates.
- If the AI parser returns fewer transactions than detected line items in the source file, flag the discrepancy and require user review before proceeding.
- If the SOAP API call fails, retain parsed data and present a retry option — do not lose confirmed transaction data.
- If file format cannot be detected, return an error to the user immediately — do not attempt blind parsing.

---

## Governance, Risk & Compliance

**Data Handling:**
- Bank statement files contain financial transaction data. Files are processed in-memory and are not persisted beyond the active session.
- Audit logs do not store raw file content — only extracted structured fields (amount, date, description, IBAN, currency).
- All data is processed within the SAP BTP tenant boundary of the customer.

**Compliance Frameworks:**
- Ukrainian National Bank regulations for bank statement retention (7 years) must be satisfied by the SAP F1564 system of record, not the agent.
- GDPR: No personal data beyond payee names (which appear in bank statement descriptions) is processed. Payee names in audit logs are treated as business data.

**Approval Flows:**
- All SAP postings are gated by user confirmation of low-confidence items. No fully autonomous posting path exists for flagged records.

---

## Milestones

### M1: File Received

- **Description**: The agent has accepted a bank statement file and confirmed it is in a supported format.
- **Achieved when**: File is uploaded, format is detected, and the file is queued for parsing.
- **Log on achievement**: `M1.achieved: bank statement file received — format={format}, filename={filename}, timestamp={ts}`
- **Log on miss**: `M1.missed: file rejected — reason={reason}, filename={filename}, timestamp={ts}`

### M2: AI Parsing Complete

- **Description**: The AI engine has extracted all transactions from the file and assigned confidence scores.
- **Achieved when**: All transactions are extracted with amount, date, description, currency, and confidence score fields populated.
- **Log on achievement**: `M2.achieved: parsing complete — transactions={count}, low_confidence={flagged_count}, filename={filename}`
- **Log on miss**: `M2.missed: parsing failed — reason={reason}, filename={filename}`

### M3: Human Confirmation

- **Description**: The user has reviewed all low-confidence items and confirmed or corrected them.
- **Achieved when**: All flagged transactions have been explicitly confirmed or corrected by the user, or no flagged transactions exist.
- **Log on achievement**: `M3.achieved: user confirmation complete — confirmed={count}, corrected={count}, user={user_id}`
- **Log on miss**: `M3.missed: user confirmation not completed — pending_items={count}, user={user_id}`

### M4: Statement Posted to SAP F1564

- **Description**: The validated bank statement has been successfully posted to SAP F1564 via the BANKSTATEMENTPOST_IN API.
- **Achieved when**: The SOAP API returns a success response with an SAP document number.
- **Log on achievement**: `M4.achieved: statement posted to SAP F1564 — sap_doc_number={doc_number}, company_code={cc}, bank={bank}`
- **Log on miss**: `M4.missed: SAP posting failed — error_code={code}, error_message={msg}, filename={filename}`

### M5: Audit Log Written

- **Description**: A complete, immutable audit record for the entire processing run has been stored.
- **Achieved when**: All processing steps (M1–M4), user actions, and posting result are written to the audit log store.
- **Log on achievement**: `M5.achieved: audit log written — run_id={run_id}, filename={filename}, sap_doc_number={doc_number}`
- **Log on miss**: `M5.missed: audit log write failed — run_id={run_id}, reason={reason}`

---

## Risks, Assumptions, and Dependencies

### Risks

- **Scanned PDF quality variance**: Low-resolution or complex-layout PDF bank statements may produce low accuracy. Confidence thresholds and PDF-specific testing must be prioritized during QA.
- **SOAP API authentication setup**: The `BANKSTATEMENTPOST_IN` API requires SAP credentials, destination configuration on BTP, and network connectivity. This setup must be completed and tested before end-to-end testing can begin.
- **Ukrainian locale edge cases**: Non-standard date and number formats vary by bank. Locale handling must be tested against real samples from each supported bank.

### Assumptions (Validate These)

- The customer has an active SAP S/4HANA system with F1564 Manage Bank Statements enabled and accessible via the `BANKSTATEMENTPOST_IN` SOAP API.
- SAP Generative AI Hub is available and licensed in the customer's BTP tenant.
- Bank statement files are provided in one of the 6 supported formats — no additional formats are required in v1.
- Bank account master data (IBANs, house bank assignments) is already maintained in SAP and does not need to be created by the agent.

### Dependencies

- SAP S/4HANA `BANKSTATEMENTPOST_IN` SOAP API — available and reachable from BTP.
- SAP Generative AI Hub — LLM endpoint available for document extraction.
- BTP tenant — Python runtime (Cloud Foundry or Kyma) available for agent deployment.

---

## Open Questions

- What is the defined confidence threshold below which human review is mandatory? (Recommended default: 85% — confirm with business owner.)
- Should the agent support automated file pickup from a shared folder or email inbox in a future version? (Affects architecture design for v1.)
- Are there any banks whose formats require special handling that is known upfront? (Affects early test case design.)

---

## Appendix

### Glossary

- **F1564**: SAP Fiori application "Manage Bank Statements" in SAP S/4HANA Finance / Cash & Liquidity Management.
- **BANKSTATEMENTPOST_IN**: SAP SOAP API used to post electronic bank statements to SAP F1564.
- **MT940**: SWIFT standard format for electronic bank statements, widely used in Ukraine and Europe.
- **DBF**: dBase file format used by several Ukrainian banks for statement exports.
- **Confidence Score**: A 0–100% score assigned by the AI parser to each extracted transaction, indicating how certain the agent is that the extracted values are correct.
- **A2A Protocol**: Agent-to-Agent protocol used for Python-based AI agents on SAP BTP.
- **Low-confidence item**: Any transaction with a confidence score below the configured threshold, requiring user review before posting.

### References

- SAP Help: Manage Bank Statements (F1564) — SAP S/4HANA Finance
- SAP API Business Hub: BANKSTATEMENTPOST_IN
- SAP BTP: AI Core / Generative AI Hub documentation
- SWIFT MT940 standard specification
