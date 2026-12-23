"""Pemahaman kalimat: intent (model B) + pemisahan makanan/jumlah/satuan + pencocokan nama (model A).

Aturan yang tidak boleh dilanggar: bila pencocokan ragu (skor < AMBANG) atau berat tidak bisa ditentukan,
hasilnya ditandai `tanya` -- aplikasi bertanya balik, tidak menebak diam-diam.
"""
import difflib
import re
from pathlib import Path

import joblib

from app.matcher import norm

ROOT = Path(__file__).resolve().parents[1]
AMBANG = 0.6
ANGKA = {"satu": 1, "dua": 2, "tiga": 3, "empat": 4, "lima": 5, "enam": 6, "tujuh": 7, "delapan": 8, "sembilan": 9,
         "sepuluh": 10, "setengah": 0.5, "seperempat": 0.25}
SATUAN = ["sendok makan", "sendok teh", "piring", "mangkok", "gelas", "potong", "buah", "butir", "lembar", "porsi", "bungkus",
          "biji", "iris", "gram", "gr", "kg", "ons", "ml", "liter", "sdm", "sdt", "cangkir", "slice", "g", "l"]
FILLER = {"tadi", "aku", "saya", "kami", "makan", "minum", "sarapan", "siang", "malam", "pagi", "sore", "barusan", "kemarin", "hari",
          "ini", "ngemil", "makanku", "cek", "gizi", "gizinya", "berapa", "kalori", "hitung", "tolong", "menu", "dari", "yang",
          "sudah", "dengan", "di", "sekolah", "terus", "lalu", "ya", "dong", "sedikit", "habis", "sebanyak", "total", "buat", "untuk",
          "pas", "waktu", "kalau", "cukup", "nggak", "gak", "makananku", "giziku",
          # bahasa santai
          "gue", "gw", "gua", "cuma", "cuman", "doang", "aja", "juga", "sih", "nih", "tuh", "deh", "kok", "kalo", "udah", "udh",
          "belum", "blm", "kurang", "kenyang", "abis", "semalam", "semalem", "sarapanku", "siangku", "malamku", "bekal", "bekalku",
          "protein", "jajan", "beli", "kantin", "lauk", "lauknya", "hitungin", "itungin", "kalorinya", "masuk", "asupan", "asupanku",
          "makanan", "rekap", "jumlah", "tusuk", "apa", "ga"}
PISAH = re.compile(r"\s*(?:,|;|\+|\bdan\b|\bsama\b|\bserta\b|\blalu\b|\bterus\b|\bplus\b|\bdengan\b|\bsambil\b|\bpake\b|\bpakai\b)\s*")
SE = re.compile(r"\bse(piring|mangkok|gelas|potong|buah|butir|lembar|bungkus|porsi|iris|biji)\b")
PANTANGAN = re.compile(r"(?:alergi|tanpa|hindari|menghindari|tidak (?:makan|suka|boleh)|nggak (?:makan|boleh)|pantang(?:an)?)\s+([a-z ,]+?)(?:\s+(?:tapi|dan aku|karena|ya|dong)\b|[.?!]|$)")


PENGUBAH = {"putih", "merah", "kuning", "hijau", "goreng", "rebus", "kukus", "bakar", "panggang", "manis", "pedas", "panas", "dingin",
            "hangat", "segar", "kering", "basah", "mentah", "matang", "utuh", "kecil", "besar"}


def _pisah_jumlah(seg: str, satuan_re: str) -> list:
    """"nasi goreng 2 potong tempe" -> ["nasi goreng", "2 potong tempe"]: jumlah+satuan di tengah dua nama makanan.
    Tidak dipisah bila kata setelahnya hanya pengubah (mis. "nasi 1 piring putih")."""
    m = re.search(r"(\d+(?:[.,]\d+)?|\d+/\d+)\s*(?:" + satuan_re + r")\b", seg)
    if not m:
        return [seg]
    sebelum, sesudah = seg[:m.start()].split(), seg[m.end():].split()
    if sebelum and sesudah and sesudah[0] not in PENGUBAH:
        return [" ".join(sebelum), seg[m.start():]]
    return [seg]


class NLU:
    def __init__(self, data):
        self.data = data
        self.pencocok = self._muat("matcher.joblib")
        self.intent_model = self._muat("intent.joblib")

    @staticmethod
    def _muat(nama):
        p = ROOT / "models" / nama
        return joblib.load(p) if p.exists() else None

    # ---------- intent
    def intent(self, pesan: str) -> str:
        if self.intent_model is not None:
            return str(self.intent_model.predict([pesan.lower()])[0])
        p = pesan.lower()
        if re.search(r"rekomendasi|rencana|saran menu|buatkan menu|masak apa", p):
            return "minta_rencana_menu"
        if re.search(r"\b(makan|minum|sarapan|ngemil)\b", p) and not p.strip().endswith("?"):
            return "cek_menu"
        return "bantuan"

    # ---------- pantangan
    def pantangan(self, pesan: str) -> list:
        out = []
        for m in PANTANGAN.finditer(pesan.lower()):
            out += [x.strip() for x in re.split(r",|\bdan\b|\batau\b", m.group(1)) if x.strip()]
        return sorted(set(out))

    # ---------- makanan
    def parse_makanan(self, pesan: str) -> list:
        p = SE.sub(lambda m: f"1 {m.group(1)}", pesan.lower().replace("mangkuk", "mangkok"))
        p = re.sub(r"\b(sedikit|banyak)\b", " ", p)
        # buang bagian pantangan agar tidak terbaca sebagai makanan
        p = PANTANGAN.sub(" ", p)
        hasil = []
        segmen = [x for s in PISAH.split(p) if s.strip() for x in _pisah_jumlah(s, "|".join(map(re.escape, SATUAN)))]
        for seg in segmen:
            qty, sat = None, None
            m = re.search(r"(\d+(?:[.,]\d+)?|\d+/\d+|" + "|".join(ANGKA) + r")\s*(" + "|".join(map(re.escape, SATUAN)) + r")?\b", seg)
            if m:
                raw = m.group(1)
                if raw in ANGKA:
                    qty = ANGKA[raw]
                elif "/" in raw:
                    a, b = raw.split("/"); qty = int(a) / int(b)
                else:
                    qty = float(raw.replace(",", "."))
                sat = m.group(2)
                seg = seg[:m.start()] + " " + seg[m.end():]
            kata = [w for w in norm(seg).split() if w not in FILLER and w not in SATUAN]
            if not kata:
                continue
            hasil.append({"teks": " ".join(kata), "jumlah": qty, "satuan": sat})
        return hasil

    def _belum_ada(self, q: str):
        """Makanan yang diketahui tidak ada di data (atau terlalu umum). Frasa terpanjang menang."""
        cocok = [r for r in self.data.belum_ada.itertuples()
                 if q == norm(r.frasa) or (r.cocok == "mengandung" and f" {norm(r.frasa)} " in f" {q} ")]
        return max(cocok, key=lambda r: len(r.frasa)) if cocok else None

    @staticmethod
    def _tolak(teks: str, saran: str = "") -> dict:
        pesan = f"'{teks}' belum bisa aku hitung karena belum ada data yang pas."
        if saran:
            pesan += " Kalau cocok, ketik salah satu: " + ", ".join(saran.split(";")) + "."
        return {"kode": None, "skor": 0.0, "kandidat": [], "pesan": pesan}

    def cocokkan(self, teks: str) -> dict:
        q = norm(teks)
        alias = {norm(a) for a in self.data.alias.alias}
        # nama yang persis ada (alias atau nama TKPI lengkap) selalu dipercaya
        persis = q in alias or q in set(self.data.pangan.nama_norm)
        if not persis:
            r = self._belum_ada(q)
            if r is not None:
                return self._tolak(teks, r.saran)
        if self.pencocok is None:
            return {"kode": None, "skor": 0.0, "kandidat": []}
        c = self.pencocok.cari(teks, 3)
        if not c:
            return {"kode": None, "skor": 0.0, "kandidat": []}
        # 'goreng' menambah banyak lemak: jangan dipasangkan diam-diam ke bahan yang tidak digoreng
        # termasuk salah ketik ("gorengg", "gorng", "goreeng")
        ada_goreng = any(difflib.SequenceMatcher(None, w, "goreng").ratio() >= 0.8 for w in q.split())
        if ada_goreng and q not in alias and "goreng" not in norm(self.data.by_kode.loc[c[0][0], "nama"]).split():
            return self._tolak(teks)
        return {"kode": c[0][0], "skor": round(c[0][1], 3),
                "kandidat": [{"kode": k, "nama": self.data.by_kode.loc[k, "nama"], "skor": round(s, 3)} for k, s in c]}

    def pahami(self, pesan: str) -> dict:
        it = self.intent(pesan)
        out = {"intent": it, "hindari": self.pantangan(pesan), "items": []}
        if it != "cek_menu":
            return out
        for f in self.parse_makanan(pesan):
            m = self.cocokkan(f["teks"])
            f |= m
            f["tanya"] = m["kode"] is None or m["skor"] < AMBANG
            out["items"].append(f)
        return out
