# Excel / CSV Customer Data Cleaner

A Python script that turns a messy customer list into a clean, consistent Excel file —
and shows you exactly what it changed.

**Typical problems it fixes:** duplicate customers, mixed date formats, extra spaces,
blank rows, missing contact details and internal columns that should not be shared.

## What it does

| Step | Rule |
|---|---|
| Duplicates | Same email (case-insensitive) = same customer. If the email is missing, name + phone is used. The oldest record (lowest ID) is kept. |
| Dates | Converted to `YYYY-MM-DD` from formats like `01/15/2024`, `20/03/2024`, `Jan 15 2024`, `2024-01-15` |
| Text | Leading, trailing and repeated spaces removed; emails stored in lowercase |
| Blank rows | Removed |
| Missing email/phone | Kept and marked `N/A` (the customer is not deleted) |
| Internal columns | `internal_notes` and `legacy_id` dropped |

### Output
- **`cleaned_customer_data.xlsx`** with two sheets:
  - **Cleaned Data** — the cleaned list
  - **Removed Duplicates** — every removed row and the ID of the record it matched (`duplicate_of`), so a person can verify each removal
- **`cleaned_customer_data.summary.txt`** — a short report:

```
CLEANUP SUMMARY
========================================
Original rows:            229
Blank rows removed:       4
Duplicate rows removed:   25
Dates standardized:       225 (-> YYYY-MM-DD)
Missing emails flagged:   7 (-> 'N/A')
Missing phones flagged:   16 (-> 'N/A')
Columns removed:          internal_notes, legacy_id
----------------------------------------
Final row count:          200
```

If an unusually large share of rows is removed as duplicates (default: over 30%),
the report adds a warning. That usually means different people share an email
address (for example `info@company.com`) and the matching rule should be reviewed
instead of silently deleting customers.

## Quick start

```bash
pip install -r requirements.txt
python make_sample_data.py                          # creates sample_data/messy_customers.csv (fake data)
python clean_customer_data.py sample_data/messy_customers.csv
python clean_customer_data.py your_file.xlsx -o cleaned.xlsx
```

Works with `.csv` and `.xlsx` input. Column names are set at the top of
`clean_customer_data.py` (`CONFIG` section), so the script can be adapted to a
different file layout without touching the cleaning logic.

## A note on ambiguous dates
`07/05/2024` can mean July 5 or May 7. The script reads such dates as `MM/DD/YYYY`
and only switches to `DD/MM/YYYY` when that is the only valid reading
(for example `20/03/2024`). This rule can be changed for files from countries
that write the day first.

## Tests

```bash
pip install pytest
python -m pytest -q
```

All data in `sample_data/` is randomly generated; no real customer data is included.
