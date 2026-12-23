"""Jawab "gantinya X apa?", "selain X apa?" dan "bisa pakai Y?" sambil menjaga gizi sehari tetap seimbang."""
import re
from app import gizi, menu

MINTA = re.compile(r"\b(?:ganti(?:nya|in|kan)?|di ?ganti(?:in|kan)?|peng+ganti(?:nya)?|tukar|di ?tukar|alternatif(?:nya)?)\b")
SELAIN = re.compile(r"\bselain\b")
TANYA = re.compile(r"\?|\bapa(?:ya|an|lagi)?\b")
CERITA = re.compile(r"\b(?:tadi|barusan|kemarin|sudah makan|udah makan|habis makan)\b")  # laporan makan, bukan permintaan ganti
BUAT_MENU = re.compile(r"\b(?:buatkan|bikinkan|buat|bikin|minta) menu\b")  # selalu menu baru
MENU_LAIN = re.compile(r"\b(?:ganti(?:in|kan)? menu(?:nya)?|menu(?:nya)? (?:diganti|lain|baru))\b")
PANTANG = re.compile(r"\b(?:alergi|tanpa|hindari|pantang(?:an)?|tidak suka|ga suka|gak suka)(?: [a-z]+){1,4}")

# kata di pesan -> kode makanan; frasa panjang diperiksa lebih dulu
KATA = {
    "nasi merah": ["AP005"], "nasi tim": ["AP002"], "nasi": ["AP001", "AP005", "AP002"], "kentang": ["BR013"], "daun ubi": ["DP010"],
    "ubi": ["BP011"], "jagung": ["AP010"], "singkong": ["BP008"], "talas": ["BP010"], "ayam": ["FP024"],
    "telur puyuh": ["HR011"], "telur dadar": ["HP001"], "telur rebus": ["HR002"], "telur": ["HP001", "HR002", "HR011"],
    "tongkol": ["GR070"], "kembung": ["GR050"], "teri": ["GR068"], "mujair": ["GP021"],
    "ikan": ["GR070", "GR050", "GR068", "GP021"], "empal": ["FP046"], "daging": ["FP046"], "tempe": ["CP076"],
    "tahu goreng": ["CP062"], "tahu kukus": ["CP061"], "tahu": ["CP062", "CP061"], "kedelai": ["CP007"],
    "kacang hijau": ["CP005"], "kacang merah": ["CP009"], "kacang tolo": ["CP014"], "kacang tanah": ["CP013"],
    "kacang panjang": ["DP012"], "bayam": ["DP002", "DP001"], "wortel": ["DP020"], "buncis": ["DP003"], "sawi": ["DR141"],
    "katuk": ["DP005"], "kelor": ["DP006"], "terung": ["DP019"], "terong": ["DP019"], "pisang": ["ER074"], "jeruk": ["ER039"],
    "apel": ["ER004"], "semangka": ["ER105"], "jambu": ["ER031"], "melon": ["ER067"], "nanas": ["ER070"], "mangga": ["ER058"],
    "rambutan": ["ER097"], "belimbing": ["ER006"], "susu": ["JR006"],
}
# nama lengkap harus terbaca sebagai SATU makanan (mis. "ikan kembung kukus", bukan "ikan" + "kembung")
KATA |= {"empal daging": ["FP046"], "daging sapi": ["FP046"], "pepes ikan": ["GP021"], "ubi kuning": ["BP011"],
         "ubi jalar": ["BP011"], "telur ayam": ["HP001", "HR002", "HR011"]}
for _kode, _nama in menu.NAMA_SAJI.items():
    _penuh = _nama.lower()
    KATA.setdefault(_penuh, [_kode])
    KATA.setdefault(re.sub(r" (?:goreng|rebus|kukus|dadar)$", "", _penuh), [_kode])
GOLONGAN = {"buah": ("buah",), "sayur": ("sayur",), "sayuran": ("sayur",), "lauk": ("lauk_hewani", "lauk_nabati")}
PERAN = {c[0]: r for r, cs in menu.KANDIDAT.items() for c in cs}
STANDAR = {c[0]: c for cs in menu.KANDIDAT.values() for c in cs}  # kode -> (kode, gram, kotor)


LAPOR = re.compile(r"\b(?:aku|saya|gue|gw) (?:udah |sudah |lagi )?(?:makan|minum)\b")
BOLEH = re.compile(r"\b(?:bisa|boleh)\b")
AJAKAN = re.compile(r"\b(?:gimana|gmn|gmna|kalau|kalo)\b|\b(?:aja|saja) (?:deh|dong|ya)\b")
# Dalam pertanyaan, sebuah makanan adalah "sasaran" (yang mau diganti) bila diapit kata di bawah ini;
# selain itu dianggap "usulan" (yang mau dipakai).
SASARAN_SEBELUM = re.compile(r"\b(?:selain|ganti(?:nya|in|kan)?|peng+ganti(?:nya)?|tukar|alergi|tanpa|tidak suka|ga suka|gak suka)"
                             r"(?: dari| buat| untuk| si| buah| sayur| lauk| menu| yang ada)*\s*$")
SASARAN_SESUDAH = re.compile(r"^(?: (?:di ?)?(?:pagi|sarapan|siang|malam)(?: hari)?(?:nya)?)*(?: (?:bisa|boleh))?(?: (?:ga|gak|nggak|enggak))?(?: (?:bisa|boleh))?"
                             r" (?:(?:di ?)?ganti(?:nya|in|kan)?|peng+ganti(?:nya)?|jadi|di ?tukar)\b")
SAMBUNG = re.compile(r"^\s*(?:sama|dan|atau|,|&)\s*$")
RENTANG = re.compile(r"\b(?:di ?)?(pagi|sarapan|siang)(?:nya)?\b[ a-z]*?(?:sampai|sampe|sampek|hingga|smp|s/d|-)\s*\b(siang|malam)(?:nya)?\b")
SEHARIAN = re.compile(r"\bseharian\b|\bsemua(?:nya)?\b")
URUTAN = {"pagi": 0, "sarapan": 0, "siang": 1, "malam": 2}
KELOMPOK = {"karbohidrat": "makanan pokok", "lauk_hewani": "lauk", "lauk_nabati": "lauk", "sayur": "sayur", "buah": "buah", "susu": "susu"}


def _urai(pesan: str):
    """-> (kode sasaran, daftar usulan; tiap usulan berupa daftar kode untuk satu kata)."""
    p = re.sub(r"\b(?:ga|gak|nggak|enggak|tidak|mau|kasih) tahu\b", " ", pesan.lower())
    temu, sisa = [], p
    for kata in sorted(KATA, key=len, reverse=True):
        for m in list(re.finditer(rf"\b{kata}(?:nya)?\b", sisa)):
            temu.append((m.start(), m.end(), kata))
            sisa = sisa[:m.start()] + " " * (m.end() - m.start()) + sisa[m.end():]
    sasaran, usul, lalu = [], [], None  # lalu = (akhir kata sebelumnya, apakah sasaran)
    for awal, akhir, kata in sorted(temu):
        # lewati sambungan nama, mis. "jeruk manis", "pisang ambon"
        buntut = re.match(r"(?: (?:ambon|manis|biji|harumanis|goreng|rebus|kukus|dadar))*", p[akhir:])
        akhir += buntut.end()
        kena = bool(SASARAN_SEBELUM.search(p[:awal]) or SASARAN_SESUDAH.search(p[akhir:])
                    or (lalu and lalu[1] and SAMBUNG.match(p[lalu[0]:awal])))
        (sasaran if kena else usul).append(kata)
        lalu = (akhir, kena)
    kode = lambda daftar: list(dict.fromkeys(k for kata in daftar for k in KATA[kata]))
    if not (BOLEH.search(p) or AJAKAN.search(p) or re.search(r"\b(?:pakai|pake|dengan|jadi|diganti)\b", p) or RENTANG.search(p) or SEHARIAN.search(p)
            or (sasaran and usul)):
        return kode(sasaran + usul), []  # tidak ada tanda usulan: semuanya yang ditanyakan penggantinya
    return kode(sasaran), [KATA[kata] for kata in dict.fromkeys(usul)]


def _waktu(pesan: str):
    """Waktu makan yang disebut -> set indeks, atau None bila tidak disebut."""
    p = pesan.lower()
    if SEHARIAN.search(p):
        return {0, 1, 2}
    m = RENTANG.search(p)
    if m:
        return set(range(URUTAN[m[1]], URUTAN[m[2]] + 1))
    return {i for kata, i in URUTAN.items() if re.search(rf"\b(?:di ?)?{kata}(?:nya)?\b", p)} or None


def diminta(pesan: str) -> bool:
    p = pesan.lower()
    if CERITA.search(p) or BUAT_MENU.search(p) or LAPOR.search(p):
        return False
    if MENU_LAIN.search(p):  # "singkong ganti menu lain" = ganti singkongnya saja; tanpa nama makanan = menu baru
        return any(_urai(PANTANG.sub(" ", p)))
    if MINTA.search(p) or (SELAIN.search(p) and TANYA.search(p)):
        return True
    # tanpa "bisa/boleh", rentang waktu atau ajakan ("gimana kalau ...") hanya dianggap usulan
    # bila bukan cerita makan (tanpa "makan/minum" dan angka)
    lain = bool(RENTANG.search(p) or SEHARIAN.search(p) or AJAKAN.search(p)) and not re.search(r"\b(?:makan|minum)\b|\d", p)
    return bool((BOLEH.search(p) or lain) and _urai(p)[1])


def _zat(data, k, gram, kotor):
    return gizi.jumlahkan([gizi.gizi_bahan(data.baris(k), gram, kotor)])["total"]


def _tambahan(data, akg, baru, hindari, terlarang, cukup, maks=3):
    """Makanan pendamping (porsi standar, sekali sehari) untuk menutup kekurangan setelah diganti.

    -> (daftar tambahan, total sehari) atau None bila tetap tidak seimbang.
    """
    dipakai = {k for k, _, _ in baru} | set(terlarang)
    calon = [c for r in ("lauk_nabati", "buah", "susu") for c in menu.KANDIDAT[r]
             if c[0] not in dipakai and not menu._dihindari(data, c[0], hindari)]
    calon.sort(key=lambda c: -_zat(data, *c).get("energi_kal", 0))
    tambah = []
    for c in calon[:maks]:
        tambah.append(c)
        tot = menu._hitung(data, baru + tambah)
        if cukup(gizi.persen_target(tot, akg, 1.0)):
            return [{"kode": k, "nama": menu.NAMA_SAJI[k], "gram": w} for k, w, _ in tambah], tot
    return None


def _porsi(data, kode, std, kotor, z_lama) -> int:
    """Gram pengganti: energinya setara porsi semula. Untuk lauk, proteinnya juga tidak boleh lebih dari semula."""
    z = _zat(data, kode, std, kotor)
    rasio = lambda n: z_lama.get(n, 0) / z[n] if z.get(n) else 1
    skala, bawah = rasio("energi_kal"), 0.75
    if PERAN[kode] in menu.LAUK:
        skala, bawah = min(skala, rasio("protein_g")), 0.5
    gram = 5 * round(std * min(max(skala, bawah), 2.0) / 5)
    return min(gram, menu.batas_karbo(kode)) if PERAN[kode] == "karbohidrat" else gram


def pilihan(data, akg, kode, isi, hindari=(), terlarang=(), jumlah=3, kena=None, acuan=None):
    """Pengganti `kode` pada menu `isi` (list item menu; kosong = belum ada menu).

    Porsi pengganti disetarakan energinya dengan porsi semula. Diutamakan yang menjaga energi dan protein sehari,
    lalu yang kandungan gizinya paling mirip. `kena` = nomor baris menu yang diganti (bawaan: semua yang berkode sama);
    `acuan` = persentase menu awal sebagai batas seimbang.
    """
    if kena is None:
        kena = {j for j, m in enumerate(isi) if m["kode"] == kode}
    lama = [m for j, m in enumerate(isi) if j in kena]
    _, w, kt = STANDAR[kode]
    gram_lama, kotor_lama = (lama[0]["gram"], lama[0]["kotor"]) if lama else (w, kt)
    z_lama = _zat(data, kode, gram_lama, kotor_lama)
    p_lama = gizi.persen_target(z_lama, akg, 1.0)
    peran = PERAN[kode]
    if peran == "susu":  # belum ada minuman pengganti: pakai lauk nabati yang paling mirip
        peran = "lauk_nabati"
    grup = lambda k: menu.GRUP.get(k, k)
    calon = [c for c in menu.KANDIDAT[peran] if grup(c[0]) != grup(kode) and c[0] not in terlarang
             and not menu._dihindari(data, c[0], hindari)]
    # sebisanya bahan yang belum ada di menu (mis. tidak menawarkan telur bila sudah ada telur)
    ada = {grup(m["kode"]) for m in isi}
    calon = [c for c in calon if grup(c[0]) not in ada] or calon
    if isi:
        awal = gizi.persen_target(menu._hitung(data, [(m["kode"], m["gram"], m["kotor"]) for m in isi]), akg, 1.0)

    def cukup(ps):  # seimbang = tidak lebih buruk dari batas 80% (atau dari menu semula) dan energi maksimal 120%
        batas = acuan or awal
        return (min(80, batas["energi_kal"] - 2) <= ps.get("energi_kal", 0) <= 120
                and ps.get("protein_g", 0) >= min(80, batas["protein_g"]))
    hasil = []
    for k, std, kotor in calon:
        gram = _porsi(data, k, std, kotor, z_lama)
        z = _zat(data, k, gram, kotor)
        p = gizi.persen_target(z, akg, 1.0)
        jarak = sum(abs(p.get(n, 0) - p_lama.get(n, 0)) for n in menu.UTAMA)
        o = {"kode": k, "nama": menu.NAMA_SAJI[k], "gram": gram, "jarak": jarak, "seimbang": True}
        if isi:
            baru = [(k, gram, kotor) if j in kena else (m["kode"], m["gram"], m["kotor"]) for j, m in enumerate(isi)]
            tot = menu._hitung(data, baru)
            ps = gizi.persen_target(tot, akg, 1.0)
            e, pr = ps.get("energi_kal", 0), ps.get("protein_g", 0)
            o |= {"energi": tot["energi_kal"], "persen_energi": e, "persen_protein": pr, "seimbang": cukup(ps),
                  "tambahan": [], "isi_baru": baru}
        hasil.append(o)
    if isi and not any(o["seimbang"] for o in hasil):  # satu pengganti saja tidak cukup: lengkapi pendamping
        for o in hasil:
            t = _tambahan(data, akg, o["isi_baru"], hindari, [*terlarang, kode], cukup)
            if t:
                ps = gizi.persen_target(t[1], akg, 1.0)
                o |= {"tambahan": t[0], "energi": t[1]["energi_kal"], "persen_energi": ps["energi_kal"],
                      "persen_protein": ps["protein_g"], "seimbang": True}
    # protein yang melewati batas (atau melewati menu semula bila sudah lewat) diletakkan di belakang
    batas = max(menu.PROTEIN_MAKS, (acuan or awal)["protein_g"]) if isi else 0
    lebih = lambda o: round(max(0, o["persen_protein"] - batas)) if isi else 0
    hasil.sort(key=lambda o: (not o["seimbang"], lebih(o), len(o.get("tambahan", [])), o["jarak"]))
    seimbang = [o for o in hasil if o["seimbang"]]
    return {"kode": kode, "nama": menu.NAMA_SAJI[kode], "gram": round(gram_lama), "pilihan": (seimbang or hasil)[:jumlah]}


def _sama_jenis(a, b):
    return KELOMPOK[PERAN[a]] == KELOMPOK[PERAN[b]]


def nilai_usulan(data, akg, usul, sasaran, rencana, waktu=None, hindari=()) -> str:
    """Jawaban untuk "bisa pakai `usul`?": ganti makanan sejenis di waktu yang dimaksud lalu hitung ulang sehari."""
    nama = menu.NAMA_SAJI[usul]
    if menu._dihindari(data, usul, hindari):
        return f"{nama} termasuk pantanganmu, jadi tidak aku sarankan."
    salah = [k for k in sasaran if not _sama_jenis(k, usul)]
    if sasaran and len(salah) == len(sasaran):
        return (f"{nama} termasuk {KELOMPOK[PERAN[usul]]}, jadi bukan pengganti {menu.NAMA_SAJI[sasaran[0]]}. "
                "Supaya seimbang, ganti dengan yang sejenis.")
    isi, baru, ubah = rencana["menu"], [], {}
    for i, w in enumerate(rencana["waktu"]):
        for m in w["menu"]:
            kena = (waktu is None or i in waktu) and m["kode"] != usul and (
                m["kode"] in sasaran if sasaran else PERAN[m["kode"]] == PERAN[usul])
            if kena and _sama_jenis(m["kode"], usul):
                _, std, kotor = STANDAR[usul]
                gram = _porsi(data, usul, std, kotor, _zat(data, m["kode"], m["gram"], m["kotor"]))
                ubah.setdefault((m["nama"], m["gram"], gram), []).append(w["waktu"].lower())
                baru.append((usul, gram, kotor))
            else:
                baru.append((m["kode"], m["gram"], m["kotor"]))
    if not ubah:
        if any(m["kode"] == usul for m in isi):
            return f"{nama} sudah ada di waktu makan itu, jadi tidak ada yang perlu diganti."
        return f"Tidak ada {KELOMPOK[PERAN[usul]]} yang bisa diganti {nama} di menu itu."
    persen = lambda isi_: gizi.persen_target(menu._hitung(data, isi_), akg, 1.0)
    awal = persen([(m["kode"], m["gram"], m["kotor"]) for m in isi])
    cukup = lambda ps: (min(80, awal["energi_kal"] - 2) <= ps.get("energi_kal", 0) <= 120
                        and ps.get("protein_g", 0) >= min(80, awal["protein_g"]))
    tot, tambah = menu._hitung(data, baru), []
    ps = gizi.persen_target(tot, akg, 1.0)
    ok = cukup(ps)
    if not ok:
        t = _tambahan(data, akg, baru, hindari, [lama for lama in sasaran], cukup)
        if t:
            tambah, tot, ok = t[0], t[1], True
            ps = gizi.persen_target(tot, akg, 1.0)
    baris = [f"Bisa, gizinya tetap seimbang." if ok else f"Kurang disarankan, karena gizi sehari jadi belum seimbang."]
    for (lama, g_lama, g_baru), kapan in ubah.items():
        baris.append(f"{' dan '.join(kapan).capitalize()}: {lama} {g_lama} g diganti {nama} {g_baru} g.")
    if tambah:
        baris.append("Tambahkan sekali sehari: " + ", ".join(f"{t['nama']} {t['gram']} g" for t in tambah) + ".")
    t0, p0 = rencana["total"], rencana["persen_target"]
    baris.append(f"Sehari jadi {tot['energi_kal']:.0f} kkal ({ps['energi_kal']:.0f}%), protein {ps['protein_g']:.0f}%. "
                 f"Semula {t0['energi_kal']:.0f} kkal ({p0['energi_kal']:.0f}%), protein {p0['protein_g']:.0f}%.")
    kode_baru = [k for k, _, _ in baru if PERAN[k] == PERAN[usul]]
    if len(kode_baru) > 1 and set(kode_baru) == {usul}:
        baris.append(f"Catatan: {KELOMPOK[PERAN[usul]]} jadi sama seharian, jadi variasi vitaminnya berkurang.")
    if usul in menu.DATA_MENTAH:
        baris.append(f"Angka gizi {nama} memakai data bahan mentah.")
    return "\n".join(baris)


def jawab(data, akg, pesan: str, rencana=None, hindari=()) -> dict:
    """-> {"jawaban": teks, "ganti": [...]}"""
    p = pesan.lower()
    isi = rencana["menu"] if rencana else []
    di_menu = list(dict.fromkeys(m["kode"] for m in isi))
    disebut, usulan = _urai(p)
    if usulan:
        if not rencana:
            return {"jawaban": "Buat menu dulu ya (ketik \"buatkan menu\"), supaya penggantinya bisa aku hitung.", "ganti": []}
        sasaran = [k for k in disebut if k in di_menu]
        teks = []
        for pilihan_kata in usulan[:2]:  # kata umum seperti "telur": pakai jenis pertama yang belum jadi sasaran
            usul = next((k for k in pilihan_kata if k not in sasaran), pilihan_kata[0])
            # "pagi sampai malam X" / "X seharian": semua yang sejenis di rentang itu ikut diganti
            luas = (RENTANG.search(p) or SEHARIAN.search(p)) and all(_sama_jenis(k, usul) for k in sasaran)
            teks.append(nilai_usulan(data, akg, usul, [] if luas else sasaran, rencana, _waktu(p), hindari))
        return {"jawaban": "\n\n".join(teks), "ganti": []}
    if disebut:
        target = [k for k in disebut if k in di_menu] or disebut[:1]
    else:
        peran = next((v for kata, v in GOLONGAN.items() if re.search(rf"\b{kata}(?:nya)?\b", p)), None)
        target = [k for k in di_menu if peran and PERAN[k] in peran]
    if not target:
        return {"jawaban": "Makanan mana yang mau diganti? Sebutkan salah satu yang ada di menu, misalnya \"gantinya tempe apa?\". "
                           "Kalau makanannya di luar daftar menu, aku belum punya penggantinya.", "ganti": []}
    baris, semua = [], []
    sebut = _waktu(p)
    nomor = [i for i, w in enumerate(rencana["waktu"]) for _ in w["menu"]] if rencana else []  # waktu makan tiap baris menu
    for kode in target[:3]:
        # hanya waktu makan yang disebut; tanpa menyebut waktu, hanya kemunculan pertama (yang lain boleh ditanyakan terpisah)
        ada = [i for i, w in enumerate(rencana["waktu"]) if any(m["kode"] == kode for m in w["menu"])] if rencana else []
        pakai = ([i for i in ada if sebut and i in sebut] or ada[:1]) if ada else []
        kena = {j for j, m in enumerate(isi) if m["kode"] == kode and nomor[j] in pakai} if pakai else None
        r = pilihan(data, akg, kode, isi, hindari, terlarang=disebut, kena=kena, acuan=rencana.get("acuan") if rencana else None)
        semua.append(r)
        waktu = [rencana["waktu"][i]["waktu"].lower() for i in pakai]
        di = f" ({' dan '.join(waktu) if len(waktu) < 3 else 'semua waktu makan'})" if waktu else ""
        if not r["pilihan"]:
            baris.append(f"Belum ada pengganti {r['nama']} yang sesuai pantanganmu.")
            continue
        baris.append(f"Pengganti {r['nama']} {r['gram']} g{di}:")
        if PERAN[kode] == "susu":
            baris.append("Belum ada minuman pengganti di daftar; ini lauk nabati yang paling mendekati.")
        for i, o in enumerate(r["pilihan"], 1):
            ekor = (f": sehari jadi {o['energi']:.0f} kkal ({o['persen_energi']:.0f}%), protein {o['persen_protein']:.0f}%"
                    if waktu else "")
            plus = ", ".join(f"{t['nama']} {t['gram']} g" for t in o.get("tambahan", []))
            plus = f" + tambahan sekali sehari: {plus}" if plus else ""
            baris.append(f"{i}. {o['nama']} {o['gram']} g{plus}{ekor}.")
        if waktu and not r["pilihan"][0]["seimbang"]:
            baris.append("Perhatian: dengan pengganti ini gizi sehari belum seimbang, jadi lebih baik pakai menu semula.")
        sisa = [rencana["waktu"][i]["waktu"].lower() for i in ada if i not in pakai]
        if sisa:
            baris.append(f"{r['nama']} juga ada di {' dan '.join(sisa)}. Tulis waktunya kalau mau diganti di sana juga, "
                         f"misalnya \"gantinya {r['nama'].lower()} di {sisa[0]} apa?\" atau sebut dua waktu sekaligus.")
    if rencana:
        t, ps = rencana["total"], rencana["persen_target"]
        baris.append(f"Menu semula: {t['energi_kal']:.0f} kkal ({ps['energi_kal']:.0f}%), protein {ps['protein_g']:.0f}%.")
    baris.append("Porsi pengganti sudah disesuaikan supaya energinya mendekati semula. Pilih satu untuk makanan yang mau diganti."
                 + (" Persentase di atas dihitung bila hanya satu makanan itu yang diganti." if rencana else ""))
    for r in semua:
        for o in r["pilihan"]:
            o.pop("isi_baru", None)
    mentah = list(dict.fromkeys(o["nama"] for r in semua for o in r["pilihan"] if o["kode"] in menu.DATA_MENTAH))
    if mentah:
        baris.append("Angka gizi " + ", ".join(mentah) + " memakai data bahan mentah.")
    return {"jawaban": "\n".join(baris), "ganti": semua}
