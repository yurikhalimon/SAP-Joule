---
name: mt940-generation
description: Instructions for generating a standards-compliant SWIFT MT940 bank statement file from normalized transaction data.
---

# MT940 Generation Skill

## MT940 Structure

An MT940 file consists of the following mandatory tags in order:

```
:20:<transaction-reference>
:25:<account-identification>
:28C:<statement-number>/<sequence-number>
:60F:<opening-balance>
[for each transaction:]
:61:<transaction-line>
:86:<narrative>
:62F:<closing-balance>
```

## Tag Specifications

### :20: Transaction Reference Number
- Max 16 alphanumeric characters.
- Use format: `STMT<YYYYMMDD><SEQ>` (e.g., `STMT2024011501`)

### :25: Account Identification
- Format: `<IBAN>/<BIC>` or `<IBAN>` if BIC is unavailable.
- Example: `UA213996220000026007233566001/PBANUA2X`

### :28C: Statement Number / Sequence
- Format: `<statement-number>/<sequence-number>` (both up to 5 digits, left-padded with zeros if needed)
- Example: `00001/01`

### :60F: Opening Balance
- Format: `<D|C><YYMMDD><currency><amount>`
- `D` = debit (negative balance), `C` = credit (positive balance)
- Amount: no thousands separator, comma as decimal separator, minimum 2 decimal places.
- Example: `:60F:C240115UAH10500,00`

### :61: Transaction Line
- Format: `<value-date><entry-date><D|C|RD|RC><amount><ref-no>[//bank-ref]`
- value-date: YYMMDD
- entry-date: MMDD (optional, omit if same as value date)
- `D` = debit, `C` = credit, `RD` = reversal of debit, `RC` = reversal of credit
- amount: comma decimal separator, no thousands separator
- ref-no: max 16 chars, use `NONREF` if no reference available
- Example: `:61:2401150115D500,00NONREF`

### :86: Narrative (Information to Account Owner)
- Max 6 lines of 65 characters each.
- **MUST use SWIFT character set only** (A-Z, a-z, 0-9, space, and: `/ - ? : ( ) . , ' +`)
- Transliterate Cyrillic to Latin using standard Ukrainian transliteration:
  - А→A, Б→B, В→V, Г→H, Ґ→G, Д→D, Е→E, Є→YE, Ж→ZH, З→Z
  - И→Y, І→I, Ї→YI, Й→Y, К→K, Л→L, М→M, Н→N, О→O, П→P
  - Р→R, С→S, Т→T, У→U, Ф→F, Х→KH, Ц→TS, Ч→CH, Ш→SH, Щ→SHCH
  - Ь→(omit), Ю→YU, Я→YA
- Truncate to fit within the 6×65 character limit.
- Example: `:86:OPLATA ZA POSLUHY / INV-2024-001`

### :62F: Closing Balance
- Same format as :60F:.
- Closing balance = Opening balance + sum of all credits - sum of all debits.
- Example: `:62F:C240115UAH12500,00`

## Balance Calculation
- Opening balance is provided as input (positive decimal, with separate debit/credit indicator).
- For each transaction: credit = positive, debit = negative.
- Closing balance = opening balance + Σ credits - Σ debits.
- If closing balance is negative, use `D` indicator; if positive or zero, use `C`.

## Amount Formatting
- Use comma (`,`) as decimal separator in MT940 output.
- Always include at least 2 decimal places: `500,00`
- No thousands separator.
- Remove sign from amount (sign is encoded in D/C indicator).

## Filename Convention
`<IBAN>_<YYYYMMDD>.mt940`
Example: `UA213996220000026007233566001_20240115.mt940`

## Character Set Note
The SWIFT character set permitted in MT940 is:
`A-Z a-z 0-9 / - ? : ( ) . , ' + SPACE newline`
Any other character (including Cyrillic, `#`, `@`, `&`, `"`) must be removed or transliterated before writing to the MT940 file.
