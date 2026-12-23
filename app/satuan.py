"""Ubah (jumlah, satuan) menjadi gram + rentang ketidakpastian."""
import re

LANGSUNG = {"g": 1, "gr": 1, "gram": 1, "kg": 1000, "ons": 100, "ml": 1, "l": 1000, "liter": 1000}
ALIAS_SATUAN = {"biji": "buah", "bh": "buah", "sendok makan": "sdm", "sendok teh": "sdt", "iris": "potong", "slice": "lembar",
                "lbr": "lembar", "cangkir": "gelas"}
TIPE_DARI_KELOMPOK = {"4.1": "Serealia", "4.2": "Umbi", "4.3": "Kacang", "4.4": "Sayur", "4.5": "Buah", "4.6": "Daging",
                      "4.7": "Ikan dsb", "4.8": "Telur", "4.9": "Susu", "4.10": "Lemak", "4.11": "Gula", "4.12": "Bumbu"}


def _tipe(kelompok: str):
    m = re.match(r"^(4\.\d+)", str(kelompok))
    return TIPE_DARI_KELOMPOK.get(m.group(1)) if m else None


def _porsi(nama: str, kelompok: str, tabel):
    """Porsi standar: cocokkan kata PERTAMA nama pangan, lalu kelompok TKPI, terakhir '*'.
    Kata pertama dipakai supaya 'Bubur ayam' tidak dianggap porsi ayam."""
    t = tabel[tabel.satuan == "porsi"]
    kata = re.findall(r"[a-z]+", nama)
    m = re.match(r"^(4\.\d+)", str(kelompok))
    for kunci in (kata[0] if kata else None, f"kelompok:{m.group(1)}" if m else None, "*"):
        cocok = t[t.kata_kunci == kunci]
        if not cocok.empty:
            return cocok.iloc[0]
    return None


def ke_gram(jumlah: float, satuan, nama_pangan: str, kelompok: str, data) -> dict:
    """Kembalikan {gram, g_min, g_maks, dasar} atau {gram: None, dasar:'butuh_berat'}."""
    s = ALIAS_SATUAN.get(satuan, satuan) if satuan else None
    nama = str(nama_pangan).lower()
    if s in LANGSUNG:
        g = jumlah * LANGSUNG[s]
        return {"gram": g, "g_min": g, "g_maks": g, "dasar": "berat langsung"}
    if s:
        t = data.satuan_porsi
        if s == "porsi":
            r = _porsi(nama, kelompok, t)
        else:
            cand = t[(t.satuan == s) & ((t.kata_kunci == "*") | t.kata_kunci.map(lambda k: k in nama))]
            r = None if cand.empty else cand.sort_values("kata_kunci", key=lambda c: (c == "*")).iloc[0]
        if r is not None:
            return {"gram": jumlah * r.g_tipikal, "g_min": jumlah * r.g_min, "g_maks": jumlah * r.g_maks,
                    "dasar": f"estimasi porsi: {r.catatan}"}
        tipe = _tipe(kelompok)
        u = data.urt[(data.urt.measurement == s) & (data.urt.type == tipe)]
        if not u.empty:
            r = u.iloc[0]
            return {"gram": jumlah * r["median"], "g_min": jumlah * r.q1, "g_maks": jumlah * r.q3,
                    "dasar": f"median data resep (n={int(r.n)})"}
    return {"gram": None, "dasar": "butuh_berat"}
