"""Jalur file dan fungsi bersama untuk seluruh pipeline."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "data" / "reports"
MANUAL = ROOT / "data" / "manual"
for _p in (INTERIM, PROCESSED, REPORTS):
    _p.mkdir(parents=True, exist_ok=True)


def norm(teks) -> str:
    """huruf kecil, tanpa tanda baca, spasi tunggal."""
    t = str(teks).lower()
    t = re.sub(r"[^a-z0-9 ]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


ZAT_TKPI = ["AIR_g", "ENERGI_Kal", "PROTEIN_g", "LEMAK_g", "KH_g", "SERAT_g", "ABU_g", "KALSIUM_mg", "FOSFOR_mg", "BESI_mg",
            "NATRIUM_mg", "KALIUM_mg", "TEMBAGA_mg", "SENG_mg", "RETINOL_mcg", "B_KAR_mcg", "KAR_TOTAL_mcg", "THIAMIN_mg",
            "RIBOFLAVIN_mg", "NIASIN_mg", "VIT_C_mg", "BDD_pct"]


def baca_tkpi_mentah():
    """Data TKPI 2020 apa adanya -> kolom KODE,NAMA_BAHAN,SUMBER,KELOMPOK,SUBKELOMPOK + zat (teks).

    Satu-satunya sumber: data/raw/tkpi_2020_tabel_gizi_revisi.csv (tidak diedit). File itu tidak punya kolom kelompok,
    jadi kelompok diturunkan dari dua huruf awal kode (data/manual/kelompok_pangan.csv).
    """
    import pandas as pd
    u = pd.read_csv(RAW / "tkpi_2020_tabel_gizi_revisi.csv", encoding="utf-8-sig", dtype=str, keep_default_na=False)
    kol = list(u.columns)
    assert len(kol) >= 25 and kol[0] == "Kode", "file revisi: kolom tidak sesuai"
    u = u.iloc[:, :25]
    u.columns = ["KODE", "NAMA_BAHAN", "SUMBER"] + ZAT_TKPI
    # 38 bumbu/minuman (NP, NR, QR) tidak ada di file revisi -> dari data/manual/tambahan_tkpi.csv
    tam = pd.read_csv(MANUAL / "tambahan_tkpi.csv", dtype=str, keep_default_na=False)
    tam = tam[~tam.KODE.isin(u.KODE)]
    u = pd.concat([u, tam[["KODE", "NAMA_BAHAN", "SUMBER"] + ZAT_TKPI]], ignore_index=True)
    kel = pd.read_csv(MANUAL / "kelompok_pangan.csv", dtype=str).set_index("awalan")
    u.insert(3, "KELOMPOK", u.KODE.str[:2].map(kel.kelompok))
    u.insert(4, "SUBKELOMPOK", u.KODE.str[:2].map(kel.subkelompok))
    return u
