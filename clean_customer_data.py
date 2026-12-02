"""
Customer Data Cleaning Script
==============================
Cleans a messy customer data file (CSV or Excel) and produces:
  1. A clean Excel file with two sheets:
       "Cleaned Data"       - the cleaned customer list
       "Removed Duplicates" - every row that was removed, and which kept row it matched
  2. A cleanup summary report (printed + saved as a text file)

USAGE
-----
    python clean_customer_data.py input_file.csv
    python clean_customer_data.py input_file.xlsx -o my_output.xlsx

See README.md for full setup instructions.

WHAT THIS SCRIPT DOES (per project scope)
-------------------------------------------
- Removes duplicate customers:
    -> Same email address = duplicate
    -> If email is missing, falls back to (name + phone) as the match key
- Removes blank/empty rows
- Standardizes signup_date to YYYY-MM-DD (handles DD/MM/YYYY, MM-DD-YYYY,
  and "Jan 15 2024"-style formats)
- Trims extra whitespace from company names (and all text fields)
- Stores email addresses in lowercase
- Keeps the oldest record (lowest ID) of each duplicate group
- Missing phone/email are NOT deleted — they are flagged as "N/A" so the
  customer record is preserved
- Drops the columns: internal_notes, legacy_id
- Prints + saves a cleanup summary (duplicates removed, dates fixed, etc.)
"""

import argparse
import sys
from pathlib import Path

import pandas as pd

# ----------------------------------------------------------------------
# CONFIG — edit these if your column names or rules are different
# ----------------------------------------------------------------------
COLUMNS_TO_DROP = ["internal_notes", "legacy_id"]
ID_COL = "ID"
EMAIL_COL = "Email"
PHONE_COL = "Telefon"
NAME_COL = "Ad"
COMPANY_COL = "Sirket"
DATE_COL = "Kayit_Tarihi"
DATE_OUTPUT_FORMAT = "%Y-%m-%d"
# If more than this share of rows are removed as duplicates, the summary
# prints a warning - it usually means the match key (email) is shared by
# different people (e.g. a company's info@ address) and should be reviewed.
DUPLICATE_WARNING_SHARE = 0.30


def load_file(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path, dtype=str, keep_default_na=False)
    elif path.suffix.lower() in (".xlsx", ".xls"):
        return pd.read_excel(path, dtype=str)
    else:
        raise ValueError(f"Unsupported file type: {path.suffix}. Use .csv or .xlsx")


def clean_text_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Trim leading/trailing/multiple internal spaces from all text columns."""
    for col in df.columns:
        if pd.api.types.is_string_dtype(df[col]) or df[col].dtype == object:
            df[col] = (
                df[col]
                .astype(str)
                .str.strip()
                .str.replace(r"\s+", " ", regex=True)
                .replace({"nan": "", "None": ""})
            )
    return df


def standardize_dates(df: pd.DataFrame, col: str) -> tuple[pd.DataFrame, int]:
    """Parse mixed date formats and convert to YYYY-MM-DD. Returns (df, fixed_count)."""
    if col not in df.columns:
        return df, 0

    original = df[col].copy()
    parsed = pd.to_datetime(df[col], errors="coerce", format="mixed", dayfirst=False)

    # Retry failed ones with dayfirst=True (covers ambiguous DD/MM/YYYY cases)
    still_missing = parsed.isna() & (original.str.strip() != "")
    if still_missing.any():
        retry = pd.to_datetime(original[still_missing], errors="coerce", dayfirst=True)
        parsed.loc[still_missing] = retry

    fixed_count = int((parsed.notna() & (original.str.strip() != "")).sum())
    df[col] = parsed.dt.strftime(DATE_OUTPUT_FORMAT)
    df[col] = df[col].fillna("")
    return df, fixed_count


def normalize_emails(df: pd.DataFrame) -> pd.DataFrame:
    """Email addresses are case-insensitive: store them in lowercase."""
    if EMAIL_COL in df.columns:
        df[EMAIL_COL] = df[EMAIL_COL].str.lower()
    return df


def flag_missing_contact_info(df: pd.DataFrame) -> tuple[pd.DataFrame, int, int]:
    """Replace blank email/phone with 'N/A' instead of dropping the row."""
    missing_email = 0
    missing_phone = 0
    if EMAIL_COL in df.columns:
        missing_email = int((df[EMAIL_COL].str.strip() == "").sum())
        df[EMAIL_COL] = df[EMAIL_COL].replace("", "N/A")
    if PHONE_COL in df.columns:
        missing_phone = int((df[PHONE_COL].str.strip() == "").sum())
        df[PHONE_COL] = df[PHONE_COL].replace("", "N/A")
    return df, missing_email, missing_phone


def remove_blank_rows(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    before = len(df)
    # A row is "blank" if every field except the ID column is empty
    check_cols = [c for c in df.columns if c != ID_COL]
    mask_blank = (df[check_cols].apply(lambda r: all(str(v).strip() == "" for v in r), axis=1))
    df = df[~mask_blank].copy()
    return df, before - len(df)


def dedupe_customers(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Duplicate rule:
      - Same email -> duplicate (keep first occurrence)
      - If email is 'N/A'/missing -> fall back to (name + phone) as the key

    Returns (kept_rows, removed_rows). removed_rows has an extra
    "duplicate_of" column with the ID of the row that was kept, so every
    removal can be checked by a person.
    """

    def dedupe_key(row):
        email = row.get(EMAIL_COL, "")
        if email and email != "N/A":
            return f"email::{email.lower()}"
        name = str(row.get(NAME_COL, "")).lower()
        phone = str(row.get(PHONE_COL, "")).lower()
        return f"nameandphone::{name}::{phone}"

    df = df.copy()
    # Keep the oldest record (lowest ID) of each customer, not just whichever
    # row happens to come first in the file.
    if ID_COL in df.columns:
        order = pd.to_numeric(df[ID_COL], errors="coerce")
        df = df.assign(_order=order).sort_values("_order", kind="stable").drop(columns="_order")
    df["_dedupe_key"] = df.apply(dedupe_key, axis=1)
    is_duplicate = df.duplicated(subset="_dedupe_key", keep="first")
    kept = df[~is_duplicate]
    removed = df[is_duplicate].copy()
    if ID_COL in df.columns:
        first_id = kept.set_index("_dedupe_key")[ID_COL]
        removed["duplicate_of"] = removed["_dedupe_key"].map(first_id)
    return kept.drop(columns="_dedupe_key"), removed.drop(columns="_dedupe_key")


def drop_unwanted_columns(df: pd.DataFrame) -> pd.DataFrame:
    cols_present = [c for c in COLUMNS_TO_DROP if c in df.columns]
    return df.drop(columns=cols_present)


def clean_data(input_path: Path) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    summary = {}

    df = load_file(input_path)
    summary["rows_in_original"] = len(df)

    df = clean_text_columns(df)

    df, blank_removed = remove_blank_rows(df)
    summary["blank_rows_removed"] = blank_removed

    df, dates_fixed = standardize_dates(df, DATE_COL)
    summary["dates_standardized"] = dates_fixed

    df = normalize_emails(df)
    df, missing_email, missing_phone = flag_missing_contact_info(df)
    summary["missing_emails_flagged"] = missing_email
    summary["missing_phones_flagged"] = missing_phone

    rows_before_dedupe = len(df)
    df, removed = dedupe_customers(df)
    summary["duplicate_rows_removed"] = len(removed)
    summary["duplicate_share"] = len(removed) / rows_before_dedupe if rows_before_dedupe else 0.0

    df = drop_unwanted_columns(df)
    removed = drop_unwanted_columns(removed)
    summary["columns_dropped"] = [c for c in COLUMNS_TO_DROP]

    summary["rows_final"] = len(df)

    return df, removed, summary


def print_and_save_summary(summary: dict, out_path: Path):
    lines = [
        "CLEANUP SUMMARY",
        "=" * 40,
        f"Original rows:            {summary['rows_in_original']}",
        f"Blank rows removed:       {summary['blank_rows_removed']}",
        f"Duplicate rows removed:   {summary['duplicate_rows_removed']}",
        f"Dates standardized:       {summary['dates_standardized']} (-> YYYY-MM-DD)",
        f"Missing emails flagged:   {summary['missing_emails_flagged']} (-> 'N/A')",
        f"Missing phones flagged:   {summary['missing_phones_flagged']} (-> 'N/A')",
        f"Columns removed:          {', '.join(summary['columns_dropped'])}",
        "-" * 40,
        f"Final row count:          {summary['rows_final']}",
    ]
    if summary["duplicate_share"] > DUPLICATE_WARNING_SHARE:
        lines += [
            "",
            f"WARNING: {summary['duplicate_share']:.0%} of rows were removed as duplicates.",
            "Please review the 'Removed Duplicates' sheet - if different people share",
            "the same email address, the matching rule should be adjusted.",
        ]
    text = "\n".join(lines)
    print(text)
    out_path.write_text(text, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Clean customer data (CSV/Excel).")
    parser.add_argument("input_file", help="Path to the raw CSV or Excel file")
    parser.add_argument("-o", "--output", default="cleaned_customer_data.xlsx",
                         help="Output Excel file path (default: cleaned_customer_data.xlsx)")
    args = parser.parse_args()

    input_path = Path(args.input_file)
    if not input_path.exists():
        print(f"ERROR: File not found: {input_path}")
        sys.exit(1)

    output_path = Path(args.output)
    summary_path = output_path.with_suffix(".summary.txt")

    df, removed, summary = clean_data(input_path)

    with pd.ExcelWriter(output_path) as writer:
        df.to_excel(writer, index=False, sheet_name="Cleaned Data")
        removed.to_excel(writer, index=False, sheet_name="Removed Duplicates")
    print(f"\nSaved cleaned file -> {output_path}")

    print_and_save_summary(summary, summary_path)
    print(f"Saved summary -> {summary_path}")


if __name__ == "__main__":
    main()
