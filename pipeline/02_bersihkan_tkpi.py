"""Tahap 3.1: bersihkan TKPI 2020 -> data/interim/tkpi_bersih.parquet + reports/tkpi_*.csv

Aturan: '-'/kosong = tidak ada data (NaN, bukan 0); nilai di luar batas fisik dikosongkan dan
dicatat; baris yang energinya menyimpang dari Atwater ditandai 'tinjau' (TIDAK dikoreksi otomatis);
koreksi manual dibaca dari data/manual/koreksi_tkpi.csv (kode,kolom,nilai).
"""
import numpy as np
import pandas as pd
from common import INTERIM, REPORTS, MANUAL, norm, baca_tkpi_mentah

BATAS = {"air_g": 100, "protein_g": 100, "lemak_g": 100, "kh_g": 100, "serat_g": 100, "abu_g": 100,
         "energi_kal": 902, "kalsium_mg": 10000, "fosfor_mg": 5000, "besi_mg": 100, "natrium_mg": 40000,
         "kalium_mg": 15000, "tembaga_mg": 20, "seng_mg": 100, "retinol_mcg": 40000, "b_kar_mcg": 60000,
         "kar_total_mcg": 60000, "thiamin_mg": 20, "riboflavin_mg": 40, "niasin_mg": 200, "vit_c_mg": 3000}
MIKRO = ["kalsium_mg", "besi_mg", "seng_mg", "retinol_mcg", "vit_c_mg", "natrium_mg", "kalium_mg"]


def main():
    df = baca_tkpi_mentah()
    df.columns = df.columns.str.lower()
    zat = list(df.columns[5:])
    # nama yang salah baca di file revisi dibetulkan lewat data/manual/koreksi_nama.csv (kode,nama)
    kn = MANUAL / "koreksi_nama.csv"
    if kn.exists():
        peta = dict(pd.read_csv(kn, dtype=str).itertuples(index=False, name=None))
        df["nama_bahan"] = [peta.get(k, n) for k, n in zip(df.kode, df.nama_bahan)]
    df["nama_bahan"] = df["nama_bahan"].str.strip().str.replace(r"\s+", " ", regex=True)
    for c in zat:
        df[c] = pd.to_numeric(df[c].str.strip().replace({"-": np.nan, "": np.nan}), errors="coerce")

    # koreksi manual (nilai file revisi yang beda dari dua sumber lain; lihat data/reports/koreksi_dibanding_file_revisi.csv)
    kor = MANUAL / "koreksi_tkpi.csv"
    if kor.exists():
        for r in pd.read_csv(kor, dtype=str).itertuples():
            df.loc[df.kode == r.kode, r.kolom] = float(r.nilai) if str(r.nilai) not in ("", "nan") else np.nan

    catatan = []
    for c, mx in BATAS.items():
        bad = df[c] > mx
        for i in df.index[bad]:
            catatan.append((df.at[i, "kode"], df.at[i, "nama_bahan"], c, df.at[i, c], "melebihi batas fisik"))
        df.loc[bad, c] = np.nan
    pd.DataFrame(catatan, columns=["kode", "nama", "kolom", "nilai", "alasan"]).to_csv(REPORTS / "tkpi_dikosongkan.csv", index=False)

    df["energi_atwater"] = 4 * df.protein_g + 9 * df.lemak_g + 4 * df.kh_g
    dev = (df.energi_kal - df.energi_atwater).abs() / df.energi_kal.where(df.energi_kal > 0)
    df["status_energi"] = np.where(dev > 0.25, "tinjau", "ok")
    s = df[["air_g", "protein_g", "lemak_g", "kh_g", "abu_g"]].sum(axis=1, min_count=5)
    df["status_proksimat"] = np.where(s.between(90, 105) | s.isna(), "ok", "tinjau")
    df["bdd_default"] = df.bdd_pct.isna()
    df["bdd_pct"] = df.bdd_pct.fillna(100)
    df["lolos"] = (df.status_energi == "ok") & (df.status_proksimat == "ok")
    df["mikro_terisi"] = df[MIKRO].notna().mean(axis=1).round(2)
    df["nama_norm"] = df.nama_bahan.map(norm)
    assert df.kode.is_unique, "kode TKPI harus unik"

    df[~df.lolos][["kode", "nama_bahan", "energi_kal", "energi_atwater", "air_g", "protein_g", "lemak_g", "kh_g", "abu_g",
                   "status_energi", "status_proksimat"]].to_csv(REPORTS / "tkpi_tinjau.csv", index=False)
    df.to_parquet(INTERIM / "tkpi_bersih.parquet", index=False)
    print(f"TKPI: {len(df)} baris | dikosongkan {len(catatan)} nilai | tinjau energi {(df.status_energi=='tinjau').sum()}"
          f" | tinjau proksimat {(df.status_proksimat=='tinjau').sum()} | bdd default {df.bdd_default.sum()}")


if __name__ == "__main__":
    main()
