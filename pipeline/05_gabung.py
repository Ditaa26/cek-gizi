"""Tahap 3.4: satukan TKPI (+ Kaggle opsional) ke satu tabel `pangan` -> processed/pangan.parquet"""
import pandas as pd
from common import INTERIM, PROCESSED

ZAT = ["air_g", "energi_kal", "protein_g", "lemak_g", "kh_g", "serat_g", "abu_g", "kalsium_mg", "fosfor_mg", "besi_mg",
       "natrium_mg", "kalium_mg", "tembaga_mg", "seng_mg", "retinol_mcg", "b_kar_mcg", "kar_total_mcg", "thiamin_mg",
       "riboflavin_mg", "niasin_mg", "vit_c_mg"]
# Kaggle ikut hanya bila basis nilainya SUDAH Anda verifikasi (set True di 03 atau ubah ini).
PAKAI_KAGGLE = False


def main():
    t = pd.read_parquet(INTERIM / "tkpi_bersih.parquet")
    p = t[["kode", "nama_bahan", "nama_norm", "kelompok"] + ZAT + ["bdd_pct", "lolos", "mikro_terisi", "bdd_default"]].rename(columns={"nama_bahan": "nama"})
    p["sumber"] = "TKPI2020"
    if PAKAI_KAGGLE:
        k = pd.read_parquet(INTERIM / "kaggle_bersih.parquet")
        k = k[k.lolos & k.basis_terverifikasi & ~k.nama_norm.isin(p.nama_norm)]
        kk = pd.DataFrame({"kode": [f"KG{i:04d}" for i in range(len(k))], "nama": k.nama.values, "nama_norm": k.nama_norm.values,
                           "kelompok": "Kaggle", "energi_kal": k.energi.values, "protein_g": k.protein.values,
                           "lemak_g": k.lemak.values, "kh_g": k.kh.values, "serat_g": k.serat.values,
                           "natrium_mg": k.natrium.values, "bdd_pct": 100.0, "lolos": True, "mikro_terisi": 0.0,
                           "bdd_default": True, "sumber": "Kaggle"})
        p = pd.concat([p, kk], ignore_index=True)
    p = p.drop_duplicates("nama_norm").reset_index(drop=True)
    p.insert(0, "id", range(1, len(p) + 1))
    p.to_parquet(PROCESSED / "pangan.parquet", index=False)
    print(f"pangan: {len(p)} baris ({p.sumber.value_counts().to_dict()}), lolos {int(p.lolos.sum())}")


if __name__ == "__main__":
    main()
