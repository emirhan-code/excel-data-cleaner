"""
Generates a deliberately messy, 100% fake customer file for trying the cleaner:
    python make_sample_data.py   ->  sample_data/messy_customers.csv

It contains the usual real-world problems: duplicate customers, mixed date
formats, extra spaces, blank rows, missing emails/phones and internal columns.
"""
import random
from pathlib import Path

import pandas as pd

FIRST = ["Ayse", "Mehmet", "Elif", "Can", "Zeynep", "Emre", "Selin", "Burak", "Deniz", "Ozan",
         "Merve", "Kaan", "Ece", "Mert", "Derya", "Hakan", "Irem", "Tolga", "Sena", "Baris"]
LAST = ["Yilmaz", "Kaya", "Demir", "Sahin", "Celik", "Aydin", "Ozturk", "Arslan", "Dogan", "Kilic"]
COMPANIES = ["ABC Ltd", "StartUp Co", "Digital Solutions", "Enterprise Systems", "Blue Ocean Trade", ""]
DATE_FORMATS = ["%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%b %d %Y", "%m-%d-%Y"]


def make(rows: int = 200, seed: int = 42) -> pd.DataFrame:
    rng = random.Random(seed)
    people = []
    for i in range(rows):
        first, last = rng.choice(FIRST), rng.choice(LAST)
        email = f"{first}.{last}{i}@example.com".lower()
        phone = f"90555{rng.randint(1000000, 9999999)}"
        day = pd.Timestamp("2024-01-01") + pd.Timedelta(days=rng.randint(0, 364))
        people.append({
            "ID": i + 1,
            "Ad": f"{first} {last}",
            "Email": email if rng.random() > 0.08 else "",
            "Telefon": phone if rng.random() > 0.12 else "",
            "Sirket": rng.choice(COMPANIES) + (" " * rng.randint(0, 3)),
            "Kayit_Tarihi": day.strftime(rng.choice(DATE_FORMATS)),
            "internal_notes": rng.choice(["", "call back", "VIP", "check invoice"]),
            "legacy_id": f"L{rng.randint(10000, 99999)}",
        })
    df = pd.DataFrame(people)
    # Duplicates: same customer entered again (email in different case, extra spaces)
    dup = df.sample(n=rows // 8, random_state=seed).copy()
    dup["Email"] = dup["Email"].str.upper()
    dup["Ad"] = "  " + dup["Ad"] + "  "
    dup["ID"] = range(rows + 1, rows + 1 + len(dup))
    blank = pd.DataFrame([{c: "" for c in df.columns} for _ in range(4)])
    blank["ID"] = range(rows + len(dup) + 1, rows + len(dup) + 5)
    return pd.concat([df, dup, blank]).sample(frac=1, random_state=seed).reset_index(drop=True)


if __name__ == "__main__":
    out = Path(__file__).parent / "sample_data" / "messy_customers.csv"
    out.parent.mkdir(exist_ok=True)
    make().to_csv(out, index=False)
    print(f"Written: {out}")
