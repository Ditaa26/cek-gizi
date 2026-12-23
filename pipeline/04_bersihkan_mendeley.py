"""Tahap 3.3: bersihkan Mendeley -> interim/resep_bersih.parquet, processed/satuan_rumah_tangga.csv

Kolom hasil hitung bawaan dataset (total_*, *_per_gram) TIDAK dipakai; dihitung ulang dari TKPI.
"""
import re
import numpy as np
import pandas as pd
from common import RAW, INTERIM, PROCESSED, MANUAL, norm


def qty(s):
    """'1/2', '1 1/2', '1,5-2', '2 buah' -> angka; 'secukupnya' -> NaN."""
    if pd.isna(s):
        return np.nan
    s = str(s).lower().replace(",", ".").strip()
    if m := re.match(r"^(\d+)\s+(\d+)/(\d+)", s):
        return int(m[1]) + int(m[2]) / int(m[3])
    if m := re.match(r"^(\d+)/(\d+)", s):
        return int(m[1]) / int(m[2])
    if m := re.match(r"^(\d+(\.\d+)?)\s*-\s*(\d+(\.\d+)?)", s):
        return (float(m[1]) + float(m[3])) / 2
    if m := re.match(r"^(\d+(\.\d+)?)", s):
        return float(m[1])
    return np.nan


def main():
    m = pd.read_csv(RAW / "mendeley.csv", sep=";", encoding="utf-8-sig", dtype=str, engine="python")
    m["berat_g"] = pd.to_numeric(m.weight_in_grams, errors="coerce")
    m.loc[~m.berat_g.between(0.1, 5000), "berat_g"] = np.nan
    m["jumlah"] = m.value.map(qty)
    m["porsi"] = pd.to_numeric(m.portion, errors="coerce")
    m["secukupnya"] = m.is_secukupnya.fillna("0").astype(float).eq(1) | m.value.fillna("").str.lower().str.contains("secukupnya|selera")
    m["x"] = m.ingredient.fillna("").map(norm)
    # Mendeley memakai nama TKPI 2017; samakan dengan nama di TKPI 2020 (kode makanannya sama)
    lama = pd.read_csv(MANUAL / "nama_lama.csv")
    m["nama_tkpi"] = m.name_of_material.replace(dict(zip(lama.nama_lama, lama.nama_2020)))
    keep = ["recipe_id", "title", "porsi", "ingredient", "x", "jumlah", "measurement", "berat_g", "type", "secukupnya", "nama_tkpi"]
    m[keep].to_parquet(INTERIM / "resep_bersih.parquet", index=False)

    ok = m[m.berat_g.notna() & (m.jumlah > 0) & m.measurement.notna() & m.type.notna()].copy()
    ok["g_per_satuan"] = ok.berat_g / ok.jumlah
    urt = (ok.groupby(["measurement", "type"]).g_per_satuan
           .agg(n="count", median="median", q1=lambda s: s.quantile(.25), q3=lambda s: s.quantile(.75))
           .query("n >= 20").round(1).reset_index())
    urt.to_csv(PROCESSED / "satuan_rumah_tangga.csv", index=False)
    print(f"Mendeley: {len(m)} baris bahan, {m.recipe_id.nunique()} resep | bahan berlabel TKPI {m.nama_tkpi.notna().sum()}"
          f" | tabel URT {len(urt)} pasangan")


if __name__ == "__main__":
    main()
