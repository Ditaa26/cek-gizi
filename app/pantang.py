"""Kalimat "tidak suka X" / "alergi X": catat, lalu langsung ganti makanan itu di menu yang sedang aktif."""
import re
from app import ganti, menu, tombol

_TIDAK = r"(?:tidak|tdk|ga|gak|gk|g|nggak|ngga|enggak|engga|kurang|tak|ndak)"
PEMICU = re.compile(rf"\b(?:{_TIDAK} ?(?:(?:terlalu|begitu|pernah) )?(?:suka|doyan|demen)|{_TIDAK} (?:mau|bisa|boleh)(?: makan| minum)|{_TIDAK} mau"
                    rf"|{_TIDAK} (?:makan|minum)|alergi(?: sama| dengan| terhadap)?|pantang(?:an)?|menghindari|hindari|tanpa"
                    rf"|jangan(?: ada| pakai| pake| kasih| masukin| masukkan)?)\b")
SELERA = re.compile(r"suka|doyan|demen|alergi|pantang")  # pemicu yang boleh didahului nama makanannya
WAKTU_LAMPAU = re.compile(r"\b(?:tadi|kemarin|barusan|belum|seharian|hari ini|dari (?:pagi|siang|kemarin|semalam))\b")
GOLONGAN = ("sayuran", "sayur", "buah", "lauk")
TIDAK_ADA = ("udang", "cumi", "kepiting", "kerang")  # memang tidak ada di daftar menu
IKAN_LAIN = re.compile(r"\s+(lele|nila|gurame|gurami|bandeng|patin|salmon|tuna|bawal|kakap|sarden)\b")  # tidak ada di daftar menu
ISI = r"(?:(?:sama sekali|sekali|banget|bgt|juga|makan|minum|sama|dengan|si|yang|namanya|menu|jenis|lauk(?= [a-z])|sayur(?= [a-z])|buah(?= [a-z])) )*"
BUKAN = {"apa", "apakah", "bisa", "boleh", "ya", "yah", "dong", "deh", "itu", "ini", "sama", "dengan", "makan", "ganti", "menu",
         "tahu", "kalau", "kalo", "jadi", "lagi", "banget", "juga", "diganti"}


def _daftar_kata():
    dasar = set(ganti.KATA) | menu.KATA_PANTANGAN | {"makanan laut", "hasil laut", *GOLONGAN, *TIDAK_ADA}
    return sorted(dasar, key=len, reverse=True)


def urai(pesan: str):
    """-> {"hindari": [...], "golongan": [...], "asing": [...], "sisa": pesan tanpa pernyataan itu} atau None."""
    p = " ".join(pesan.lower().replace(",", " , ").split())
    makanan = "(?:" + "|".join(map(re.escape, _daftar_kata())) + ")"
    cerita = bool(ganti.CERITA.search(p) or ganti.LAPOR.search(p))
    temu, asing, buang = [], [], []
    for m in PEMICU.finditer(p):
        if any(a <= m.start() < b for a, b in buang):
            continue
        selera = bool(SELERA.search(m[0]))
        if cerita and not selera:  # "tadi aku makan bubur tanpa ayam" adalah cerita makan
            continue
        if re.search(r"(?:makan|minum)$", m[0]) and WAKTU_LAMPAU.search(p):  # "ga makan nasi dari pagi"
            continue
        if m[0].endswith("mau") and "pokoknya" in p and re.compile(r"\s*tahu\b").match(p, m.end()):  # "pokoknya ga mau tahu"
            continue
        pos = m.end()
        awal_isi = re.compile(rf"\s*{ISI}").match(p, pos).end()
        dapat = []
        while True:
            f = re.compile(rf"({makanan})(?:nya)?(?:(?: (?:goreng|rebus|kukus|dadar|ambon|manis))(?![a-z]))?(?![a-z])").match(p, awal_isi)
            if not f:
                break
            lain = f[1] == "ikan" and "alergi" not in m[0] and IKAN_LAIN.match(p, f.end())
            if lain:  # "ga suka ikan lele" tidak menghilangkan semua ikan
                asing.append(f"ikan {lain[1]}")
                pos = lain.end()
                break
            penuh = f[0][:-3] if f[0].endswith("nya") else f[0]
            dapat.append(penuh if penuh in ganti.KATA else f[1])
            pos = f.end()
            s = re.compile(r"\s*(?:,|&|\bdan\b|\bsama\b|\batau\b|\bserta\b)\s*(?:juga\s+)?").match(p, pos)
            if not s:
                break
            awal_isi = s.end()
        awal = m.start()
        if not dapat and selera:  # "ayam aku ga suka"
            depan = re.search(rf"\b({makanan})(?:nya)?(?: (?:goreng|rebus|kukus|dadar))?"
                              r"(?: (?:saya|aku|dia|anak(?: saya|ku|nya)?|si anak|itu))*\s*$", p[:m.start()])
            if depan:
                dapat, awal = [depan[1]], depan.start()
        if not dapat and selera:
            w = re.compile(rf"\s*{ISI}([a-z]+)").match(p, m.end())
            if w and w[1] not in BUKAN:
                asing.append(w[1])
                pos = w.end()
        while dapat:  # "ayam aku ga suka, ikan juga"
            j = re.compile(rf"\s*(?:,\s*)?(?:dan )?({makanan})(?:nya)? juga(?![a-z])").match(p, pos)
            if not j:
                break
            dapat.append(j[1])
            pos = j.end()
        if dapat or (selera and asing):
            temu += dapat
            buang.append((awal, pos))
    if not temu and not asing:
        return None
    sisa = p
    for a, b in sorted(buang, reverse=True):
        sisa = sisa[:a] + " " + sisa[b:]
    sisa = " ".join(sisa.replace(" , ", " ").split()).strip(" ,")
    temu = list(dict.fromkeys(temu))
    return {"hindari": [x for x in temu if x not in GOLONGAN], "golongan": [x for x in temu if x in GOLONGAN],
            "asing": list(dict.fromkeys(asing)), "sisa": sisa}


def catatan(u: dict) -> list:
    baris = []
    if u["hindari"]:
        baris.append(f"Oke, {', '.join(u['hindari'])} tidak aku pakai lagi.")
    for g in u["golongan"]:
        baris.append(f"{g.capitalize()} tetap dibutuhkan supaya seimbang. Sebutkan nama {g} yang tidak disukai, nanti aku ganti.")
    for a in u["asing"]:
        baris.append(f"Aku belum mengenali \"{a}\" sebagai makanan di daftar menu, jadi belum bisa menyaringnya. "
                     "Cek sendiri bahan menunya ya.")
    return baris


def sesuaikan(data, state: dict) -> list:
    """Ganti semua makanan pantangan di menu aktif dengan pengganti sejenis terbaik. -> daftar kalimat perubahan."""
    akg = data.ambil_akg(*state["profil_menu"])
    r, baris, berubah = state["rencana"], [], False
    while True:
        nomor = [i for i, w in enumerate(r["waktu"]) for _ in w["menu"]]
        j = next((j for j, m in enumerate(r["menu"]) if menu._dihindari(data, m["kode"], state["hindari"])), None)
        if j is None:
            break
        kode, nama = r["menu"][j]["kode"], r["menu"][j]["nama"]
        grup = tombol._bersama(r, nomor[j])
        kena = {k for k, m in enumerate(r["menu"]) if m["kode"] == kode and nomor[k] in grup}
        opsi = ganti.pilihan(data, akg, kode, r["menu"], state["hindari"], kena=kena, acuan=r.get("acuan"))["pilihan"]
        kapan = tombol._nama_waktu(r, grup)
        if opsi:
            o = opsi[0]
            r = tombol.pasang(data, akg, r, grup, kode, o)
            plus = "".join(f", ditambah {t['nama']} {t['gram']} g" for t in o["tambahan"])
            baris.append(f"{kapan.capitalize()}: {nama} diganti {o['nama']} {o['gram']} g{plus}.")
        else:
            r = menu.susun_ulang(data, akg, r, [
                {"waktu": w["waktu"], "menu": [m for m in w["menu"] if not (i in grup and m["kode"] == kode)]}
                for i, w in enumerate(r["waktu"])])
            baris.append(f"{kapan.capitalize()}: {nama} dihapus karena belum ada pengganti yang sesuai.")
        berubah = True
    if berubah:
        tombol.simpan(state, r, state["profil_menu"])
        ps = r["persen_target"]
        if not (80 <= ps["energi_kal"] <= 120 and ps["protein_g"] >= 80):
            baris.append("Perhatian: setelah diganti, energi atau protein sehari belum di rentang seimbang.")
    return baris
