---
name: file-parsing
description: Instructions for parsing Ukrainian bank statement files in DBF, CSV, XML, PDF, XLS, MT940 formats with confidence scoring and Ukrainian locale handling.
---

# File Parsing Skill

## Supported Formats

| Format | Extension(s) | Detection |
|--------|-------------|-----------|
| MT940  | .mt940, .sta, .txt | First bytes contain `:20:` tag |
| CSV    | .csv        | Extension + comma/semicolon delimiter detection |
| XML    | .xml        | First bytes `<?xml` or `<` |
| Excel  | .xls, .xlsx | Extension |
| DBF    | .dbf        | Extension + first byte `0x03` or `0x83` |
| PDF    | .pdf        | First bytes `%PDF` |

## Confidence Scoring Rules

Assign a confidence_score (0–100) to each transaction record:

- **100**: All fields (date, amount, currency, description) extracted cleanly with no ambiguity.
- **90–99**: One minor field (e.g. counterparty name) is missing but all financial fields are clear.
- **80–89**: Description field is truncated or partially illegible, but financial data is clear.
- **60–79**: Date or amount field has multiple plausible values or slight ambiguity (e.g. two numbers on one row).
- **0–59**: Amount, date, or currency field cannot be reliably determined.

If confidence_score < 85, populate `confidence_reason` with a human-readable explanation, e.g.:
- "Amount field ambiguous — found two numeric values in cell, used the larger one"
- "Date format unclear — could be DD/MM/YYYY or MM/DD/YYYY, assumed DD/MM/YYYY"
- "Description partially illegible due to scan quality"

## Ukrainian Locale Handling

### Dates
- Input format: `DD.MM.YYYY` or `DD/MM/YYYY` or `DDMMYYYY`
- Output: ISO 8601 `YYYY-MM-DD`
- If day > 12, the first segment is unambiguously the day.
- If both segments ≤ 12, assume DD.MM.YYYY (Ukrainian standard).

### Numbers
- Ukrainian banks use period (`.`) as thousands separator and comma (`,`) as decimal separator.
- Example: `1.234,56` → `1234.56`
- Some banks reverse this (period for decimal). If the last separator is `.` and it separates 2 digits, treat as decimal.

### Currency Codes
- `UAH` = Ukrainian hryvnia (also written as `ГРН`, `грн`, `UAN`)
- `USD` = US Dollar
- `EUR` = Euro
- Normalize all variants to ISO 4217 three-letter codes.

### Cyrillic Text
- Preserve all Cyrillic text in UTF-8 encoding in internal transaction records.
- Do NOT transliterate at this stage — that is handled only during MT940 generation.

## Format-Specific Parsing Notes

### MT940
- Parse structured tags deterministically: `:20:` (reference), `:25:` (account), `:28C:` (statement), `:60F:` (opening balance), `:61:` (transaction lines), `:86:` (description), `:62F:` (closing balance).
- Use LLM only for `:86:` free-text narrative when it contains unstructured content.
- Each `:61:` line contains: value date (YYMMDD), entry date (MMDD optional), debit/credit indicator (D/C/RD/RC), amount, and reference.

### CSV
- Auto-detect delimiter (comma, semicolon, pipe).
- Look for column headers matching: date, amount, description, debit/credit, balance, IBAN, currency.
- If no headers, infer columns from data patterns.

### XML
- Look for common Ukrainian bank XML schemas: elements named `transaction`, `trn`, `oper`, `операція`.
- Extract nested date/amount/description from child elements.

### Excel (XLS/XLSX)
- Read the first sheet unless a sheet named "transactions", "operations", or "виписка" exists.
- Ignore header rows (detect by checking if the row contains no numeric amounts).

### DBF
- Read all records; map field names to transaction attributes by name pattern matching (DATE, AMOUNT, SUM, DEBIT, CREDIT, DESCR, NAME, REF).

### PDF
- Use LLM-based extraction for all PDF content.
- Set confidence_score lower (60–80) for scanned PDFs by default; raise only if extraction appears clean.
- For digital PDFs (selectable text), confidence can reach 90+.
