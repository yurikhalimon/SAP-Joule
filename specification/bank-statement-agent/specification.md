# Specification: bank-statement-agent

> **Guidelines**: Read all applicable guidelines before executing ANY tasks below:
> - [guidelines.md](../guidelines.md) — Universal execution rules
> - [guidelines-agent.md](../guidelines-agent.md) — Universal agent patterns
> - [guidelines-agent-python.md](../guidelines-agent-python.md) — Python implementation details
> - [guidelines-agent-skills.md](../guidelines-agent-skills.md) — Runtime skills patterns
> - [guidelines-agent-mcp.md](../guidelines-agent-mcp.md) — MCP integration patterns

---

## Basic Setup

- [x] Read `product-requirements-document.md` and `intent.md` to understand the full feature scope before writing any code.
- [x] Bootstrap agent code in `assets/bank-statement-agent/` using instructions from the sap-agent-bootstrap reference. Run all copy commands from inside `assets/bank-statement-agent/` — do NOT create files manually.
- [x] Install dependencies and validate the agent starts and responds at `/.well-known/agent.json`.

---

## Runtime Skills

- [x] Create `assets/bank-statement-agent/app/skills/file-parsing/SKILL.md` with:
  - YAML frontmatter: `name: file-parsing`, `description: Instructions for parsing bank statement files in DBF, CSV, XML, PDF, XLS, MT940 formats`
  - Body: step-by-step parsing instructions per format, confidence scoring rules, Ukrainian locale handling rules (Cyrillic text, DD.MM.YYYY dates, comma-decimal numbers)
- [x] Create `assets/bank-statement-agent/app/skills/mt940-generation/SKILL.md` with:
  - YAML frontmatter: `name: mt940-generation`, `description: Instructions for generating a standards-compliant MT940 file from normalized transaction data`
  - Body: MT940 field mapping rules (`:20:`, `:25:`, `:28C:`, `:60F:`, `:61:`, `:86:`, `:62F:`), character set constraints (SWIFT character set), balance calculation rules

---

## Project-Specific Tasks

### File Ingestion

- [x] Implement a `file_ingest_tool` in `assets/bank-statement-agent/app/file_ingest_tool.py`:
  - Accept a base64-encoded file payload and a filename
  - Detect file format from extension and/or file magic bytes: `.dbf` → DBF, `.csv` → CSV, `.xml` → XML, `.pdf` → PDF, `.xls` / `.xlsx` → Excel, `.mt940` / `.sta` / `.txt` (MT940 header check) → MT940
  - Return: detected format, raw content (decoded), and an error if format is unsupported
  - Supported formats: DBF, CSV, XML, PDF, XLS/XLSX, MT940
  - Unsupported format: return a clear error message with the detected extension

- [x] Add file format detection unit tests in `assets/bank-statement-agent/tests/test_file_ingest_tool.py`:
  - One test per supported format using synthetic file samples
  - One test for unsupported format (expect error response)

### AI-Powered Transaction Extraction

- [x] Implement an `extract_transactions_tool` in `assets/bank-statement-agent/app/extract_transactions_tool.py`:
  - Accept raw file content and detected format
  - Use the LLM (via SAP Generative AI Hub / LiteLLM) to extract all transactions
  - Load and apply the `file-parsing` runtime skill instructions during extraction
  - Return a list of transaction objects, each containing:
    - `transaction_date` (ISO 8601)
    - `value_date` (ISO 8601, if available)
    - `amount` (decimal, sign indicates debit/credit)
    - `currency` (ISO 4217, e.g. UAH, USD, EUR)
    - `description` (UTF-8, Cyrillic preserved)
    - `counterparty_name` (if available)
    - `counterparty_iban` (if available)
    - `reference` (bank reference number, if available)
    - `confidence_score` (0–100 integer)
    - `confidence_reason` (human-readable explanation if confidence < 85)
  - Handle Ukrainian locale: DD.MM.YYYY dates → ISO 8601, comma-decimal numbers → Python Decimal, Cyrillic text → UTF-8 preserved
  - Handle MT940 natively: parse structured MT940 tags (`:61:`, `:86:`) without LLM where structure is deterministic; use LLM only for free-text `:86:` narrative fields

- [x] Add extraction unit tests in `assets/bank-statement-agent/tests/test_extract_transactions_tool.py`:
  - Test with synthetic CSV sample (Ukrainian locale)
  - Test with synthetic XML sample
  - Test with synthetic MT940 sample (deterministic tag parsing)
  - Test confidence score assignment for ambiguous fields

### Confidence Scoring & Human Confirmation

- [x] The agent system prompt (in `app/agent.py`) MUST include the following instructions:
  - "After extracting transactions, check each record's confidence_score. If any record has confidence_score < 85, present ALL low-confidence records to the user for review before proceeding. Show each record with its confidence_reason and ask the user to confirm or correct each field."
  - "Do NOT proceed to MT940 generation until ALL low-confidence records have been explicitly confirmed or corrected by the user."
  - "If ALL records have confidence_score >= 85, inform the user of the count and proceed automatically to MT940 generation."
  - "IMPORTANT: Never fabricate, guess, or invent transaction data. If a field cannot be reliably extracted, set confidence_score to 0 and ask the user to provide the value."

- [x] Implement conversation state tracking to maintain the list of extracted transactions across the confirmation dialogue turns (use the agent's context window — no external state store required for v1).

### MT940 File Generation

- [x] Implement an `generate_mt940_tool` in `assets/bank-statement-agent/app/generate_mt940_tool.py`:
  - Accept a list of confirmed transaction objects, bank account IBAN, bank BIC, statement date, opening balance, and currency
  - Load and apply the `mt940-generation` runtime skill instructions
  - Generate a standards-compliant MT940 file content as a string:
    - `:20:` — transaction reference (use agent-generated unique ID)
    - `:25:` — account identification (IBAN/BIC)
    - `:28C:` — statement number / sequence number
    - `:60F:` — opening balance (debit/credit indicator, date, currency, amount)
    - For each transaction: `:61:` (value date, entry date, debit/credit, amount, reference) + `:86:` (narrative from description field)
    - `:62F:` — closing balance (calculated from opening balance + all transactions)
  - Return the MT940 content as a UTF-8 string and a suggested filename: `<IBAN>_<YYYYMMDD>.mt940`
  - Use only SWIFT character set in MT940 output (transliterate Cyrillic to Latin in `:86:` field only; preserve Cyrillic in audit log)

- [x] Add MT940 generation unit tests in `assets/bank-statement-agent/tests/test_generate_mt940_tool.py`:
  - Test correct `:60F:` / `:62F:` balance calculation (debit and credit mix)
  - Test Cyrillic transliteration in `:86:` field
  - Test that all mandatory MT940 tags are present in output
  - Test with zero-transaction edge case

### Audit Log

- [x] Implement an `audit_log_tool` in `assets/bank-statement-agent/app/audit_log_tool.py`:
  - Accept a processing run record with fields: `run_id`, `filename`, `format`, `received_at`, `extracted_transactions` (count), `low_confidence_count`, `user_confirmations` (list of {field, original, corrected, user_id, timestamp}), `mt940_filename`, `status` (success/failed), `error` (if any)
  - Append the record as a JSON line to `audit_log.jsonl` in the agent's working directory
  - Return the written `run_id` on success
  - Audit log entries are append-only — never overwrite or delete existing entries

- [x] Add audit log unit tests in `assets/bank-statement-agent/tests/test_audit_log_tool.py`:
  - Test that entries are appended (not overwritten) across multiple calls
  - Test that all required fields are present in written entries

### Agent System Prompt & Orchestration

- [x] Update `assets/bank-statement-agent/app/agent.py` system prompt to include:
  - Full role description: "You are a Ukrainian bank statement processing agent. Your job is to accept bank statement files in any supported format (DBF, CSV, XML, PDF, XLS, MT940), extract all transactions accurately, obtain user confirmation for any low-confidence records, generate a standards-compliant MT940 output file, and record a complete audit log of the entire process."
  - Explicit processing sequence: (1) ingest file → (2) extract transactions → (3) confirm low-confidence items with user → (4) generate MT940 → (5) write audit log → (6) deliver MT940 file to user
  - Ukrainian locale handling instructions (dates, numbers, Cyrillic)
  - Confidence threshold: 85 (flag records with confidence_score < 85 for human review)
  - Instruction to generate a unique `run_id` (UUID4) at the start of each processing session
  - Page size limit instruction for any tool that accepts pagination

- [x] Wire all tools into the agent using the standard `get_mcp_tools()` pattern from `mcp_tools` module:
  - `file_ingest_tool`
  - `extract_transactions_tool`
  - `generate_mt940_tool`
  - `audit_log_tool`

### End-to-End Flow Validation

- [x] Write one integration test in `assets/bank-statement-agent/tests/test_integration.py`:
  - Simulate a complete processing run: upload a synthetic CSV file → extract transactions (mock LLM) → simulate user confirmation of one low-confidence item → generate MT940 → write audit log
  - Verify MT940 output contains correct transaction count
  - Verify audit log entry is written with correct `run_id` and status
  - All external systems (LLM, file system) are mocked — test must run offline

---

## Business Instrumentation

- [x] Implement business step instrumentation for all 5 milestones from the PRD using structured logging and OpenTelemetry spans in `app/agent_executor.py` (extract business logic from `stream()` into a plain async helper to avoid `GeneratorExit` context errors):

  | Milestone | Log on achievement | Log on miss |
  |-----------|-------------------|-------------|
  | M1: File Received | `M1.achieved: bank statement file received — format={format}, filename={filename}, timestamp={ts}` | `M1.missed: file rejected — reason={reason}, filename={filename}, timestamp={ts}` |
  | M2: AI Parsing Complete | `M2.achieved: parsing complete — transactions={count}, low_confidence={flagged_count}, filename={filename}` | `M2.missed: parsing failed — reason={reason}, filename={filename}` |
  | M3: Human Confirmation | `M3.achieved: user confirmation complete — confirmed={count}, corrected={count}, user={user_id}` | `M3.missed: user confirmation not completed — pending_items={count}, user={user_id}` |
  | M4: MT940 Generated | `M4.achieved: MT940 file generated — filename={mt940_filename}, transaction_count={count}` | `M4.missed: MT940 generation failed — reason={reason}, run_id={run_id}` |
  | M5: Audit Log Written | `M5.achieved: audit log written — run_id={run_id}, filename={filename}, status=success` | `M5.missed: audit log write failed — run_id={run_id}, reason={reason}` |

- [x] Verify `bootstrap(app)` is called after `app = server.build()` in `main.py`.

---

## MCP Tool Integration

> No SAP API MCP servers are required for this agent. The agent uses internal Python tools only. The integration with SAP F1564 is handled by the user importing the generated MT940 file via SAP's native bank statement import function.

- [x] Confirm that `asset.yaml` does NOT include any `requires` entries for SAP API MCP servers (none needed for this solution).
- [x] Skip `mcp-translation-file`, `setup-solution` (MCP server creation), and `mcp-mock-config` skill invocations — no external MCP servers are used.

---

## Testing

- [x] `conftest.py` sets only `IBD_TESTING=true`
- [x] Confirm all unit tests exist — one per tool:
  - `tests/test_file_ingest_tool.py`
  - `tests/test_extract_transactions_tool.py`
  - `tests/test_generate_mt940_tool.py`
  - `tests/test_audit_log_tool.py`
- [x] `tests/test_integration.py` — one end-to-end integration test (mocked LLM + mocked file system)
- [x] Run `pytest` from `assets/bank-statement-agent/` (no args — `pytest.ini` configures everything). Fix any failures before proceeding.
- [x] If coverage < 70%, add tests until threshold is met.
- [x] Run `pytest` again from `assets/bank-statement-agent/` to generate final `test_report.json`.
- [x] Verify `test_report.json` exists in `assets/bank-statement-agent/`. If not, run pytest again until it does.
