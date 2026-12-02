import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import clean_customer_data as c  # noqa: E402


def write(tmp_path, rows):
    p = tmp_path / "in.csv"
    pd.DataFrame(rows).to_csv(p, index=False)
    return p


def row(i, name, email, phone="905551112233", date="2024-01-15", company="ABC Ltd"):
    return {"ID": i, "Ad": name, "Email": email, "Telefon": phone, "Sirket": company,
            "Kayit_Tarihi": date, "internal_notes": "x", "legacy_id": "L1"}


def test_duplicates_are_removed_and_reported(tmp_path):
    p = write(tmp_path, [row(1, "Ali Kaya", "ali@example.com"),
                         row(2, "Ali Kaya", "ALI@example.com"),
                         row(3, "Ece Demir", "ece@example.com")])
    clean, removed, summary = c.clean_data(p)
    assert len(clean) == 2
    assert summary["duplicate_rows_removed"] == 1
    assert removed["duplicate_of"].tolist() == ["1"]


def test_missing_email_falls_back_to_name_and_phone(tmp_path):
    p = write(tmp_path, [row(1, "Can Sahin", "", phone="905550000001"),
                         row(2, "Can Sahin", "", phone="905550000001"),
                         row(3, "Can Sahin", "", phone="905550000002")])
    clean, removed, _ = c.clean_data(p)
    assert len(clean) == 2 and len(removed) == 1
    assert (clean["Email"] == "N/A").all()


def test_dates_text_and_columns(tmp_path):
    p = write(tmp_path, [row(1, "  Elif   Celik ", "elif@example.com", date="Jan 15 2024", company=" StartUp  Co "),
                         row(2, "Mert Arslan", "mert@example.com", date="20/03/2024")])
    clean, _, _ = c.clean_data(p)
    assert clean["Kayit_Tarihi"].tolist() == ["2024-01-15", "2024-03-20"]
    assert clean["Ad"].iloc[0] == "Elif Celik"
    assert clean["Sirket"].iloc[0] == "StartUp Co"
    assert "internal_notes" not in clean.columns and "legacy_id" not in clean.columns


def test_blank_rows_removed(tmp_path):
    blank = {k: "" for k in row(0, "", "")}
    blank["ID"] = 9
    p = write(tmp_path, [row(1, "Ali Kaya", "ali@example.com"), blank])
    clean, _, summary = c.clean_data(p)
    assert len(clean) == 1 and summary["blank_rows_removed"] == 1


def test_high_duplicate_share_triggers_warning(tmp_path):
    rows = [row(i, f"Person {i}", "info@company.com") for i in range(1, 11)]
    _, _, summary = c.clean_data(write(tmp_path, rows))
    out = tmp_path / "summary.txt"
    c.print_and_save_summary(summary, out)
    assert "WARNING" in out.read_text(encoding="utf-8")


def test_keeps_oldest_record_and_lowercases_email(tmp_path):
    p = write(tmp_path, [row(9, "Ali Kaya", "ALI@Example.com"),
                         row(2, "Ali Kaya", "ali@example.com")])
    clean, removed, _ = c.clean_data(p)
    assert clean["ID"].tolist() == ["2"] and removed["duplicate_of"].tolist() == ["2"]
    assert clean["Email"].tolist() == ["ali@example.com"]
