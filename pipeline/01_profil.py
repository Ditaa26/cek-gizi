"""Tahap 2: ukur kondisi 'sebelum' tiap dataset -> data/reports/profil_*.csv"""
import numpy as np
import pandas as pd
from common import RAW, REPORTS, baca_tkpi_mentah


def profil(df: pd.DataFrame, nama: str):
    num = df.apply(pd.to_numeric, errors="coerce")
    r = pd.DataFrame({
        "kosong": df.isna().sum(),
        "bukan_angka": df.notna().sum() - num.notna().sum(),
        "min": num.min(), "median": num.median(), "maks": num.max(),
    })
    r.to_csv(REPORTS / f"profil_{nama}.csv")
    print(f"{nama}: {df.shape[0]} baris x {df.shape[1]} kolom, duplikat baris: {df.duplicated().sum()}")


def main():
    profil(baca_tkpi_mentah(), "tkpi")
    profil(pd.read_csv(RAW / "nilai_gizi_kaggle.csv", sep=";", dtype=str, engine="python", on_bad_lines="skip"), "kaggle_mentah")
    profil(pd.read_csv(RAW / "mendeley.csv", sep=";", encoding="utf-8-sig", dtype=str, engine="python"), "mendeley")


if __name__ == "__main__":
    main()
