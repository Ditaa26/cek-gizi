"""Tahap 3.5: bangun data/processed/gizi.db (pangan, akg, satuan_rumah_tangga, target_mbg, resep_uji, riwayat)"""
import sqlite3
import numpy as np
import pandas as pd
from common import INTERIM, PROCESSED, RAW, MANUAL


def main():
    db = PROCESSED / "gizi.db"
    if db.exists():
        db.unlink()
    con = sqlite3.connect(db)
    pangan = pd.read_parquet(PROCESSED / "pangan.parquet")
    pangan.to_sql("pangan", con, index=False)
    con.execute("CREATE INDEX ix_pangan_norm ON pangan(nama_norm)")

    akg = pd.read_csv(RAW / "akg.csv")
    akg.to_sql("akg", con, index=False)

    pd.read_csv(PROCESSED / "satuan_rumah_tangga.csv").to_sql("satuan_rumah_tangga", con, index=False)

    tm = MANUAL / "target_mbg.csv"
    pd.read_csv(tm).to_sql("target_mbg", con, index=False)

    # resep uji: hitung ulang energi/porsi dari TKPI (bukan kolom bawaan dataset)
    r = pd.read_parquet(INTERIM / "resep_bersih.parquet")
    kal = pangan.set_index("nama")["energi_kal"]
    r["energi_100"] = r.nama_tkpi.map(kal)
    r["energi"] = r.energi_100 * r.berat_g / 100
    g = r.groupby("recipe_id").agg(judul=("title", "first"), porsi=("porsi", "first"), energi=("energi", "sum"),
                                   n_bahan=("x", "size"), n_terhitung=("energi", lambda s: s.notna().sum()))
    g["energi_per_porsi"] = (g.energi / g.porsi).round(0)
    g["tinjau"] = (g.energi_per_porsi < 100) | (g.energi_per_porsi > 1500) | (g.n_terhitung / g.n_bahan < 0.5)
    g.reset_index().to_sql("resep_uji", con, index=False)

    con.execute("""CREATE TABLE riwayat (id INTEGER PRIMARY KEY AUTOINCREMENT, waktu TEXT DEFAULT CURRENT_TIMESTAMP,
                   kelompok_usia TEXT, gender TEXT, pesan TEXT, hasil_json TEXT)""")
    con.commit()
    for t in ("pangan", "akg", "satuan_rumah_tangga", "target_mbg", "resep_uji"):
        print(t, con.execute(f"select count(*) from {t}").fetchone()[0])
    con.close()


if __name__ == "__main__":
    main()
