"""Latih + evaluasi model A (pencocok nama). Jalankan: python training/11_latih_matcher.py

Evaluasi: bagi resep Mendeley per recipe_id (80/20, seed 42). Indeks hanya memakai resep latih;
kueri = teks bahan dari resep uji. Dibandingkan dengan indeks hanya-nama-TKPI (tanpa latihan).
Model akhir dilatih pada SEMUA data dan disimpan ke models/matcher.joblib.
"""
import json
import sqlite3
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.matcher import Pencocok, bangun_dokumen, norm  # noqa: E402


def main():
    con = sqlite3.connect(ROOT / "data/processed/gizi.db")
    pangan = pd.read_sql("select * from pangan", con)
    pangan["lolos"] = pangan.lolos.astype(bool)
    alias = pd.read_csv(ROOT / "data/manual/alias.csv")
    assert alias.kode.isin(pangan.kode).all(), "alias memuat kode yang tidak ada di TKPI"

    r = pd.read_parquet(ROOT / "data/interim/resep_bersih.parquet")
    kode_dari_nama = pangan.set_index("nama").kode
    r = r[r.nama_tkpi.notna() & (r.x.str.len() > 1)].copy()
    r["kode"] = r.nama_tkpi.map(kode_dari_nama)
    r = r[r.kode.notna()]
    pas = pd.DataFrame({"teks": r.x, "kode": r.kode, "recipe_id": r.recipe_id}).drop_duplicates()

    tr, te = next(GroupShuffleSplit(1, test_size=0.2, random_state=42).split(pas, groups=pas.recipe_id))
    pas_tr, pas_te = pas.iloc[tr], pas.iloc[te]
    uji = pas_te.assign(teks=pas_te.teks.map(norm)).drop_duplicates(["teks", "kode"])
    uji = uji[uji.kode.isin(set(pangan[pangan.lolos].kode))]
    teks_latih = set(bangun_dokumen(pangan, alias, pas_tr).teks)

    def evaluasi(model, nama):
        top = [[k for k, _ in model.cari(t, 3)] for t in uji.teks]
        t1 = np.mean([y == p[0] if p else False for p, y in zip(top, uji.kode)])
        t3 = np.mean([y in p for p, y in zip(top, uji.kode)])
        baru = ~uji.teks.isin(teks_latih).values
        t1b = np.mean([top[i][0] == uji.kode.iat[i] if top[i] else False for i in np.where(baru)[0]]) if baru.any() else float("nan")
        print(f"{nama}: top1={t1:.3f} top3={t3:.3f} | teks BARU (n={baru.sum()}) top1={t1b:.3f}")
        return {"top1": round(t1, 4), "top3": round(t3, 4), "n_uji": len(uji), "n_teks_baru": int(baru.sum()), "top1_teks_baru": round(float(t1b), 4)}

    m_dasar = Pencocok().latih(bangun_dokumen(pangan, alias.iloc[0:0]))
    m_latih = Pencocok().latih(bangun_dokumen(pangan, alias, pas_tr))
    metrik = {"tanpa_latihan_hanya_nama_tkpi": evaluasi(m_dasar, "tanpa latihan (nama TKPI saja)"),
              "terlatih_alias_mendeley": evaluasi(m_latih, "terlatih (TKPI+alias+Mendeley latih)")}

    final = Pencocok().latih(bangun_dokumen(pangan, alias, pas))
    (ROOT / "models").mkdir(exist_ok=True)
    joblib.dump(final, ROOT / "models/matcher.joblib")
    mp = ROOT / "models/metrics.json"
    m = json.loads(mp.read_text()) if mp.exists() else {}
    m["matcher"] = metrik | {"random_state": 42, "catatan": "Uji pada resep Mendeley terpisah; BUKAN pengganti uji kalimat siswa nyata."}
    mp.write_text(json.dumps(m, indent=1, ensure_ascii=False))
    print("disimpan: models/matcher.joblib")


if __name__ == "__main__":
    main()
