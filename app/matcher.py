"""Model A: pencocok nama makanan (teks bebas -> kode TKPI). TF-IDF karakter n-gram + pencarian tetangga terdekat.

'Pelatihan' = menyusun indeks dari: nama TKPI (hanya baris `lolos`), alias buatan sendiri, dan pasangan
(teks bahan, kode) dari resep Mendeley. Lihat training/11_latih_matcher.py untuk evaluasi dan penyimpanan.
"""
import re
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

SLANG = {"telor": "telur", "tlur": "telur", "ayem": "ayam", "mi": "mie", "gorengan": "goreng"}


def norm(t) -> str:
    t = re.sub(r"[^a-z0-9 ]", " ", str(t).lower())
    t = " ".join(SLANG.get(w, w) for w in t.split())
    return t.strip()


def bangun_dokumen(pangan: pd.DataFrame, alias: pd.DataFrame, pasangan: pd.DataFrame | None = None) -> pd.DataFrame:
    """Kembalikan DataFrame (teks, kode, asal). Hanya kode yang lolos validasi yang diindeks."""
    ok = pangan[pangan.lolos.astype(bool)]
    boleh = set(ok.kode)
    d = [pd.DataFrame({"teks": ok.nama.map(norm), "kode": ok.kode, "asal": "tkpi"}),
         pd.DataFrame({"teks": alias.alias.map(norm), "kode": alias.kode, "asal": "alias"})]
    if pasangan is not None and len(pasangan):
        d.append(pd.DataFrame({"teks": pasangan.teks.map(norm), "kode": pasangan.kode, "asal": "mendeley"}))
    d = pd.concat(d, ignore_index=True)
    d = d[d.kode.isin(boleh) & (d.teks.str.len() > 1)].drop_duplicates(["teks", "kode"]).reset_index(drop=True)
    return d


class Pencocok:
    def __init__(self):
        self.vec = None

    def latih(self, dokumen: pd.DataFrame):
        self.dok = dokumen.reset_index(drop=True)
        self.vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True)
        self.X = self.vec.fit_transform(self.dok.teks)
        self.persis = {}
        for r in self.dok.itertuples():          # alias > mendeley > tkpi saat teks sama
            rank = {"alias": 0, "mendeley": 1, "tkpi": 2}[r.asal]
            if r.teks not in self.persis or rank < self.persis[r.teks][1]:
                self.persis[r.teks] = (r.kode, rank)
        return self

    def cari(self, teks: str, k: int = 3) -> list:
        """[(kode, skor)] urut menurun; skor 1.0 bila teks persis ada di indeks."""
        q = norm(teks)
        if not q:
            return []
        if q in self.persis:
            return [(self.persis[q][0], 1.0)]
        sim = (self.X @ self.vec.transform([q]).T).toarray().ravel()
        hasil, lihat = [], set()
        for i in np.argsort(-sim):
            kode = self.dok.kode.iat[i]
            if kode in lihat:
                continue
            lihat.add(kode)
            hasil.append((kode, float(sim[i])))
            if len(hasil) == k:
                break
        return hasil
