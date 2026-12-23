"""Akses data: gizi.db (hasil pipeline/06_bangun_db.py)."""
import sqlite3
from functools import lru_cache
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "processed" / "gizi.db"
MANUAL = ROOT / "data" / "manual"


class Data:
    def __init__(self, db_path=DB):
        if not Path(db_path).exists():
            raise FileNotFoundError(f"{db_path} belum ada. Jalankan: python pipeline/run_all.py")
        con = sqlite3.connect(db_path)
        self.pangan = pd.read_sql("select * from pangan", con)
        self.akg = pd.read_sql("select * from akg", con)
        self.urt = pd.read_sql("select * from satuan_rumah_tangga", con)
        self.target_mbg = pd.read_sql("select * from target_mbg", con)
        con.close()
        self.pangan["lolos"] = self.pangan["lolos"].astype(bool)
        self.by_kode = self.pangan.set_index("kode")
        self.satuan_porsi = pd.read_csv(MANUAL / "satuan_porsi.csv")
        self.alias = pd.read_csv(MANUAL / "alias.csv")
        self.belum_ada = pd.read_csv(MANUAL / "belum_ada.csv").fillna("")

    def baris(self, kode: str) -> dict:
        return self.by_kode.loc[kode].to_dict() | {"kode": kode}

    def fraksi_mbg(self) -> float:
        return float(self.target_mbg.fraksi_akg.iloc[0])

    def ambil_akg(self, usia: int, gender, bb=None, tb=None) -> dict:
        """gender None -> rata-rata laki-laki dan perempuan (profil belum lengkap)."""
        from app.gizi import kelompok_usia
        kel = kelompok_usia(usia)
        if not gender:
            r = self.akg[self.akg.kelompok_usia == kel]
            return r.select_dtypes("number").mean().to_dict() | {"kelompok_usia": kel, "gender": "rata-rata"}
        g = "Laki-laki" if str(gender).lower().startswith("l") else "Perempuan"
        r = self.akg[(self.akg.kelompok_usia == kel) & (self.akg.gender == g)]
        if r.empty:
            raise ValueError(f"AKG tidak ditemukan untuk {kel}/{g}")
        akg = r.iloc[0].to_dict()
        if bb and tb:  # berat dan tinggi diisi: kebutuhan disesuaikan dengan ukuran tubuh
            from app.gizi import sesuaikan_akg
            return sesuaikan_akg(akg, usia, g, float(bb), float(tb))
        return akg


@lru_cache(maxsize=1)
def muat() -> Data:
    return Data()
