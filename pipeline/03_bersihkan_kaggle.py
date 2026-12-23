"""Tahap 3.2: rapikan Kaggle (nama memuat ';' sehingga kolom bergeser) -> interim/kaggle_bersih.parquet

PENTING: basis nilai (per 100 g atau per sajian) BELUM terverifikasi. Kolom `basis_terverifikasi`
sengaja False; ubah hanya setelah Anda mencocokkan ~20 sampel ke sumber aslinya.
"""
import re
import pandas as pd
from common import RAW, INTERIM, REPORTS, norm

SRV = re.compile(r"^\s*\d+(\.\d+)?\s*g\s*$")


def main():
    rows, rusak = [], []
    with open(RAW / "nilai_gizi_kaggle.csv", encoding="utf-8-sig") as f:
        next(f)
        for n, ln in enumerate(f, start=2):
            p = ln.rstrip("\n").split(";")
            i = next((k for k in range(2, len(p)) if SRV.match(p[k])), None)
            if i is None:
                rusak.append((n, ln[:80]))
                continue
            nama = "; ".join(x.strip() for x in p[:i - 1])
            rows.append([nama, p[i - 1].strip(), p[i].strip()] + p[i + 1:i + 8])
    k = pd.DataFrame(rows, columns=["nama", "produsen", "serving", "energi", "protein", "kh", "lemak", "gula", "natrium", "serat"])
    for c in k.columns[3:]:
        k[c] = pd.to_numeric(k[c], errors="coerce")
    k["energi_atwater"] = 4 * k.protein + 9 * k.lemak + 4 * k.kh
    dev = (k.energi - k.energi_atwater).abs() / k.energi.where(k.energi > 0)
    k["lolos"] = (k.energi > 0) & (dev <= 0.25) & k[["protein", "kh", "lemak"]].notna().all(axis=1)
    k["nama_norm"] = k.nama.map(norm)
    k = k.drop_duplicates("nama_norm")
    k["basis_terverifikasi"] = False
    pd.DataFrame(rusak, columns=["baris", "isi"]).to_csv(REPORTS / "kaggle_baris_rusak.csv", index=False)
    k.to_parquet(INTERIM / "kaggle_bersih.parquet", index=False)
    print(f"Kaggle: {len(k)} baris, lolos Atwater {int(k.lolos.sum())}, rusak {len(rusak)}")


if __name__ == "__main__":
    main()
