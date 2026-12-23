"""Saran dan rencana menu: pencarian sederhana (acak) menuju kebutuhan gizi (AKG) harian."""
import random
import re
from app import gizi

# peran -> (kode TKPI, gram porsi standar (perkiraan), kotor?)
KANDIDAT = {
    "karbohidrat": [("AP001", 150, False), ("AP005", 150, False), ("AP002", 150, False), ("BR013", 150, True), ("BP011", 120, False),
                    ("AP010", 150, False), ("BP008", 120, False), ("BP010", 150, False)],
    "lauk_hewani": [("FP024", 50, False), ("HP001", 50, False), ("HR002", 55, True), ("GR070", 60, True), ("GR050", 60, True), ("GR068", 20, True),
                    ("HR011", 50, True), ("GP021", 60, False), ("FP046", 40, False)],
    "lauk_nabati": [("CP076", 50, False), ("CP062", 50, False), ("CP005", 80, False), ("CP061", 80, False), ("CP007", 40, False),
                    ("CP009", 70, False), ("CP014", 60, False), ("CP013", 30, False)],
    "sayur": [("DP002", 60, False), ("DP001", 60, False), ("DP020", 60, False), ("DP003", 60, False), ("DR141", 60, True),
              ("DP005", 60, False), ("DP006", 60, False), ("DP012", 60, False), ("DP019", 60, False), ("DP010", 60, False)],
    "buah": [("ER074", 100, True), ("ER039", 120, True), ("ER004", 100, True), ("ER105", 150, True), ("ER031", 100, True),
             ("ER067", 150, True), ("ER070", 100, True), ("ER058", 120, True), ("ER097", 120, True), ("ER006", 120, True)],
    "susu": [("JR006", 200, False)],
}
# nama yang ditampilkan (cara masak yang disarankan)
NAMA_SAJI = {
    "AP001": "Nasi", "AP005": "Nasi merah", "AP002": "Nasi tim", "BR013": "Kentang rebus", "BP011": "Ubi kuning kukus",
    "AP010": "Jagung rebus", "BP008": "Singkong kukus", "BP010": "Talas kukus",
    "FP024": "Ayam goreng", "HP001": "Telur dadar", "HR002": "Telur rebus", "GR070": "Ikan tongkol kukus",
    "GR050": "Ikan kembung kukus", "GR068": "Ikan teri kukus", "HR011": "Telur puyuh rebus", "GP021": "Pepes ikan mujair",
    "FP046": "Empal daging sapi", "CP076": "Tempe goreng", "CP062": "Tahu goreng", "CP005": "Kacang hijau rebus",
    "CP061": "Tahu kukus", "CP007": "Kedelai rebus", "CP009": "Kacang merah rebus", "CP014": "Kacang tolo rebus",
    "CP013": "Kacang tanah rebus", "DP002": "Bayam rebus", "DP001": "Bayam kukus", "DP020": "Wortel rebus",
    "DP003": "Buncis rebus", "DR141": "Sawi rebus", "DP005": "Daun katuk rebus", "DP006": "Daun kelor rebus",
    "DP012": "Kacang panjang rebus", "DP019": "Terung kukus", "DP010": "Daun ubi kukus", "ER074": "Pisang ambon",
    "ER039": "Jeruk manis", "ER004": "Apel", "ER105": "Semangka", "ER031": "Jambu biji", "ER067": "Melon", "ER070": "Nanas",
    "ER058": "Mangga harumanis", "ER097": "Rambutan", "ER006": "Belimbing", "JR006": "Susu sapi",
}
# disajikan matang, angkanya dari data bahan mentah
DATA_MENTAH = {"BR013", "HR002", "HR011", "GR070", "GR050", "GR068", "CP061", "DR141"}
# bahan sama, beda cara masak
GRUP = {"HP001": "telur", "HR002": "telur", "HR011": "telur", "DP001": "bayam", "DP002": "bayam", "CP061": "tahu", "CP062": "tahu"}
NASI = {"AP001", "AP005", "AP002"}
# kata pantangan yang tidak selalu tertulis di nama makanan
_IKAN = "ikan seafood laut"
LABEL = {"GR070": _IKAN, "GR050": _IKAN, "GR068": _IKAN, "GP021": _IKAN, "FP024": "ayam daging unggas", "FP046": "daging sapi",
         "CP076": "tempe kedelai", "CP062": "tahu kedelai", "CP061": "tahu kedelai", "CP007": "kedelai kacang",
         "JR006": "susu laktosa"}
KATA_PANTANGAN = {"ikan", "seafood", "laut", "telur", "ayam", "unggas", "daging", "sapi", "susu", "laktosa", "kedelai", "tahu",
                  "tempe", "kacang"}
LAUK = ("lauk_hewani", "lauk_nabati")
KARBO_MAKS = {"nasi": 300, "lain": 250}  # gram: porsi karbohidrat yang masuk akal untuk satu waktu makan


def batas_karbo(kode: str) -> int:
    return KARBO_MAKS["nasi" if kode in NASI else "lain"]
PROTEIN_MAKS = 120  # persen kebutuhan harian; di atas ini disebut "melebihi"
UTAMA = ["energi_kal", "protein_g", "lemak_g", "kh_g", "serat_g", "besi_mg", "kalsium_mg"]


def _hitung(data, pilih):
    return gizi.jumlahkan([gizi.gizi_bahan(data.baris(k), w, kotor) for k, w, kotor in pilih])["total"]


def _skor(total, akg, f):
    p = gizi.persen_target(total, akg, f)
    # penalti jarak dari 100% (kelebihan juga dihukum, kecuali serat/kalsium/besi yang hanya kekurangan)
    s = 0.0
    for z in UTAMA:
        v = p.get(z, 0)
        s += max(0, 100 - v) if z in ("serat_g", "kalsium_mg", "besi_mg") else abs(100 - v)
    return s


# nama lengkap makanan ("ikan kembung", "kacang panjang") hanya menyaring makanan itu, bukan semua ikan/kacang
NAMA_TEPAT: dict = {}
for _kode, _nama in NAMA_SAJI.items():
    for _kata in {_nama.lower(), re.sub(r" (?:goreng|rebus|kukus|dadar)$", "", _nama.lower())} - KATA_PANTANGAN - {"nasi"}:
        NAMA_TEPAT.setdefault(_kata, set()).add(_kode)


def _dihindari(data, kode, hindari):
    teks = f"{data.by_kode.loc[kode, 'nama']} {NAMA_SAJI[kode]} {LABEL.get(kode, '')}".lower()
    teks = re.sub(r"telur ayam(?: ras| kampung)?", "telur", teks)  # pantang ayam tidak ikut membuang telur
    teks = teks.replace("susu sapi", "susu")  # pantang daging sapi tidak ikut membuang susu
    kata = set(re.findall(r"[a-z]+", teks)) & KATA_PANTANGAN
    for h in hindari:
        h = h.replace("susu sapi", "susu").replace("telur ayam", "telur")
        h = re.sub(r"\b(?:empal )?daging sapi\b|\bempal daging\b", "sapi", h)
        h = re.sub(r"\bpepes ikan(?: mujair)?\b", "pepes ikan mujair", h.replace("terong", "terung"))
        h = "ubi kuning" if h == "ubi" else h  # daun ubi itu sayur lain
        if h in NAMA_TEPAT:
            if kode in NAMA_TEPAT[h]:
                return True
            continue
        # cocok sebagai frasa, atau lewat kata kunci di dalamnya (mis. "ikan sama telur")
        # harus kata utuh: "ayam" tidak boleh mencocoki "bayam"
        if h and (re.search(rf"\b{re.escape(h)}\b", teks) or kata & set(re.findall(r"[a-z]+", h))):
            return True
    return False


WAKTU_MAKAN = ["Sarapan", "Makan siang", "Makan malam"]
BERVARIASI = ("lauk_hewani", "lauk_nabati", "sayur", "buah")  # tidak berulang antar masakan yang berbeda
# waktu makan memakai masakan ke berapa; supaya tidak masak (dan belanja) berbeda dari pagi sampai malam
POLA = {"pagi_siang": (0, 0, 1), "siang_malam": (0, 1, 1), "seharian": (0, 0, 0)}
# pola turunan: hanya muncul setelah pengguna mengganti satu makanan di satu waktu makan (tidak dipakai saat menyusun menu)
POLA_TURUNAN = {"terpisah": (0, 1, 2)}


def pola_dari(nama: str) -> tuple:
    return POLA.get(nama) or POLA_TURUNAN[nama]


def _calon(data, hindari, terpakai, sebelumnya, rnd):
    """Beberapa pilihan acak per peran; dahulukan yang belum muncul hari ini dan di menu sebelumnya."""
    pil = {}
    for r, cs in KANDIDAT.items():
        boleh = [c for c in cs if not _dihindari(data, c[0], hindari)]
        if r in BERVARIASI:
            boleh = [c for c in boleh if GRUP.get(c[0], c[0]) not in terpakai] or boleh
        if r == "karbohidrat":  # satu jenis nasi dan satu sumber lain
            nasi = [c for c in boleh if c[0] in NASI]
            lain = [c for c in boleh if c[0] not in NASI]
            lain = [c for c in lain if c[0] not in terpakai] or lain  # selain nasi, tidak diulang dalam sehari
            lain = [c for c in lain if c[0] not in sebelumnya] or lain
            pil[r] = [rnd.choice(x) for x in (nasi, lain) if x]
        else:
            boleh = [c for c in boleh if c[0] not in sebelumnya] or boleh
            pil[r] = rnd.sample(boleh, min(3, len(boleh)))
    return pil


def _nilai(total, akg):
    """Kunci urut menu sehari (makin kecil makin baik): batas bawah dulu, lalu protein berlebih, lalu jarak ke 100%."""
    p = gizi.persen_target(total, akg, 1.0)
    e, pr = p.get("energi_kal", 0), p.get("protein_g", 0)
    kurang = not (80 <= e <= 120 and pr >= 80)
    lebih = max(0, pr - PROTEIN_MAKS)
    return (kurang, lebih, _skor(total, akg, 1.0) if kurang else 0)


def _satu_waktu(data, akg, f, hindari, terpakai, sebelumnya, rnd, percobaan=300):
    pil = _calon(data, hindari, terpakai, sebelumnya, rnd)
    terbaik, sk = [], 1e18
    for _ in range(percobaan):
        peran = ["karbohidrat", "lauk_hewani", "lauk_nabati", "sayur", "buah"]
        pilih = [(r, rnd.choice(pil[r])) for r in peran if pil[r]]
        skala = {"karbohidrat": rnd.choice([0.75, 1.0, 1.25, 1.5, 1.75, 2.0])}
        skala |= {r: rnd.choice([0.5, 0.75, 1.0]) for r in LAUK}  # porsi lauk boleh dikecilkan supaya protein tidak berlebih
        pilih = [(k, 5 * round(w * skala[r] / 5) if r in LAUK else (min(w * skala[r], batas_karbo(k)) if r == "karbohidrat" else w), kt)
                 for r, (k, w, kt) in pilih]
        total = _hitung(data, pilih)
        p = gizi.persen_target(total, akg, f)
        # energi kurang dan protein berlebih dihukum lebih berat
        s = _skor(total, akg, f) + 3 * max(0, p.get("protein_g", 0) - 110) + 3 * max(0, 90 - p.get("energi_kal", 0))
        if s < sk:
            terbaik, sk = pilih, s
    return terbaik


def _satu_hari(data, akg, hindari, sebelumnya, rnd, pola):
    masakan, terpakai = [], set()
    for _ in range(max(POLA[pola]) + 1):
        pilih = _satu_waktu(data, akg, 1 / 3, hindari, terpakai, sebelumnya, rnd)
        terpakai |= {GRUP.get(k, k) for k, _, _ in pilih}
        masakan.append(pilih)
    hari = [list(masakan[i]) for i in POLA[pola]]
    # susu cukup sekali sehari, ditambahkan bila membuat total sehari lebih mendekati kebutuhan
    for susu in KANDIDAT["susu"]:
        if not _dihindari(data, susu[0], hindari):
            semua = [x for h in hari for x in h]
            tanpa, dengan = _hitung(data, semua), _hitung(data, semua + [susu])
            lewat = _nilai(dengan, akg)[1] > _nilai(tanpa, akg)[1]
            if _skor(dengan, akg, 1.0) < _skor(tanpa, akg, 1.0) and not lewat:
                hari[0].append(susu)
    return hari


def rencana_harian(data, usia, gender, hindari=(), seed=None, sebelumnya=(), bb=None, tb=None):
    """Tiga waktu makan; minimal dua di antaranya memakai masakan yang sama (lihat POLA).

    Tiap masakan dibidik sekitar sepertiga AKG harian (perkiraan untuk menyusun menu).
    Tanpa `seed` menunya berganti tiap dipanggil. `sebelumnya` = kode makanan di menu terakhir, sebisanya dihindari.
    Dicoba sampai 8 kali agar energi dan protein 80-120%; kalau tidak ada (mis. kebutuhan protein anak kecil sangat
    rendah), dipakai yang batas bawahnya terpenuhi dan proteinnya paling rendah.
    """
    akg, rnd, sebelumnya = data.ambil_akg(usia, gender, bb, tb), random.Random(seed), set(sebelumnya)
    pola = rnd.choice(list(POLA))
    terbaik, sk = None, None
    for ke in range(8):
        hari = _satu_hari(data, akg, hindari, sebelumnya, rnd, pola)
        tot = _hitung(data, [x for h in hari for x in h])
        s = _nilai(tot, akg)
        if sk is None or s < sk:
            terbaik, sk = (hari, tot), s
        if s == (False, 0, 0) or (ke >= 3 and not sk[0]):  # batas atas tidak tercapai: jangan menunggu terlalu lama
            break
    hari, tot = terbaik
    waktu = [{"waktu": nama, "menu": [{"kode": k, "nama": NAMA_SAJI[k], "gram": round(w), "kotor": kt} for k, w, kt in pilih]}
             for nama, pilih in zip(WAKTU_MAKAN, hari)]
    mentah = list(dict.fromkeys(NAMA_SAJI[k] for h in hari for k, _, _ in h if k in DATA_MENTAH))
    return {"pola": pola, "waktu": waktu, "menu": [m for x in waktu for m in x["menu"]], "total": tot, "data_mentah": mentah,
            "persen_target": gizi.persen_target(tot, akg, 1.0)}


def susun_ulang(data, akg, rencana, waktu):
    """Rencana baru dari daftar `waktu` yang sudah diubah: hitung ulang total dan persentase."""
    semua = [m for w in waktu for m in w["menu"]]
    total = _hitung(data, [(m["kode"], m["gram"], m["kotor"]) for m in semua])
    mentah = list(dict.fromkeys(m["nama"] for m in semua if m["kode"] in DATA_MENTAH))
    return rencana | {"waktu": waktu, "menu": semua, "total": total, "data_mentah": mentah,
                      "persen_target": gizi.persen_target(total, akg, 1.0)}


def ganti_masakan(data, usia, gender, rencana, indeks, hindari=(), seed=None, bb=None, tb=None):
    """Ganti masakan di waktu makan `indeks` (ikut mengubah waktu lain yang memakai masakan yang sama)."""
    akg, rnd = data.ambil_akg(usia, gender, bb, tb), random.Random(seed)
    pola = pola_dari(rencana["pola"])
    kena = [i for i in range(len(pola)) if pola[i] == pola[indeks]]
    lama = {m["kode"] for i in kena for m in rencana["waktu"][i]["menu"]} - {"JR006"}
    terpakai = {GRUP.get(m["kode"], m["kode"]) for i, w in enumerate(rencana["waktu"]) if i not in kena for m in w["menu"]}
    terbaik, sk = None, None
    for _ in range(8):
        pilih = _satu_waktu(data, akg, 1 / 3, hindari, terpakai, lama, rnd)
        waktu = []
        for i, w in enumerate(rencana["waktu"]):
            if i in kena:
                isi = [{"kode": k, "nama": NAMA_SAJI[k], "gram": round(g), "kotor": kt} for k, g, kt in pilih]
                w = {"waktu": w["waktu"], "menu": isi + [m for m in w["menu"] if m["kode"] == "JR006"]}
            waktu.append(w)
        hasil = susun_ulang(data, akg, rencana, waktu)
        s = _nilai(hasil["total"], akg)
        if sk is None or s < sk:
            terbaik, sk = hasil, s
        if s == (False, 0, 0):
            break
    return terbaik | {"acuan": terbaik["persen_target"]}


def saran_tambahan(data, persen, akg, f, hindari=(), jumlah=3):
    """Makanan (porsi standar) yang paling banyak menutup zat yang masih di bawah 80% target."""
    kurang = [z for z in UTAMA if persen.get(z, 100) < 80]
    if not kurang:
        return []
    skor = []
    for cs in KANDIDAT.values():
        for k, w, kt in cs:
            if _dihindari(data, k, hindari):
                continue
            p = gizi.persen_target(gizi.gizi_bahan(data.baris(k), w, kt), akg, f)
            skor.append((sum(min(p.get(z, 0), 100 - persen.get(z, 0)) for z in kurang), NAMA_SAJI[k], w))
    skor.sort(reverse=True)
    return [{"nama": n, "gram": w, "menutup": kurang} for _, n, w in skor[:jumlah]]
