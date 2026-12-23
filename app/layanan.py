"""Orkestrasi satu pesan: NLU -> rumus -> saran -> penjelasan. Tidak bergantung pada Flask (mudah diuji)."""
import json
import re
from pathlib import Path

from app import ganti, gizi, menu, pantang, penjelas, tombol
from app.satuan import ke_gram

ROOT = Path(__file__).resolve().parents[1]
PENGETAHUAN = json.loads((ROOT / "data/manual/pengetahuan_gizi.json").read_text(encoding="utf-8"))
CARA = re.compile(r"\b(?:cara(?:nya)?|pakai(?:nya)?|pake|tutorial(?:nya)?|panduan(?:nya)?|petunjuk(?:nya)?|bantuan|help)\b")
SAPAAN = re.compile(r"^\s*(?:halo+|hai+|hi+|hello|hei|selamat (?:pagi|siang|sore|malam)|assalamu'?alaikum|permisi)(?:\s+\w+){0,2}\s*[!.?]*\s*$")
TANYA_ILMU = re.compile(r"\b(?:itu apa|apa itu|fungsi|manfaat|penting|bahaya|kandungan|apa bedanya|kenapa|mengapa|sumber)\b|\?\s*$")
BELUM_ADA = ("Maaf, aku belum punya penjelasan untuk itu. Aku hanya membahas gizi. Yang bisa kamu tanyakan: protein, karbohidrat, lemak, serat; "
             "vitamin A, B, C, D, E, dan K; zat besi, kalsium, zink, yodium, magnesium, dan kalium; serta sarapan, air putih, gula, garam, "
             "kolesterol, dan Isi Piringku. Contoh: \"zat besi penting ga\".")
TANYA_PENGETAHUAN = re.compile(r"\b(?:bagus|baik|penting|pentingnya|manfaat|fungsi|kenapa|mengapa|apakah|apa itu|apa bedanya|beda|bahaya|boleh|sehat|perlu)\b")
MINTA_MENU = re.compile(r"\b(?:buatkan|buatin|bikin(?:kan)?|susun(?:kan)?|rencana|rekomendasi|usulan|saranin|menu)\b")
CERITA_MAKAN = re.compile(r"\b(?:tadi|barusan|semalam|kemarin|habis makan|abis makan|sudah makan|udah makan|(?:aku|saya|gue|gw) (?:makan|minum|sarapan))\b")
KEMAMPUAN_TANYA = re.compile(r"\b(?:bisa apa|apa saja|bisa ngapain|bisa bantu apa|fitur(?:nya)?|kemampuan(?:mu|nya)?|kamu siapa|siapa kamu|apa itu cek gizi)\b")
KEMAMPUAN = (
    "Aku Zizi, asisten gizi untuk siswa TK sampai SMA (umur 4-18 tahun). Yang bisa aku lakukan:\n"
    "1. Menghitung gizi makanan yang kamu ceritakan (energi, protein, lemak, karbohidrat, serat, zat besi, kalsium, vitamin A).\n"
    "2. Membandingkannya dengan kebutuhan harianmu menurut umur dan jenis kelamin (AKG), lalu bilang mana yang belum terpenuhi "
    "dan makanan apa yang bisa ditambah.\n"
    "3. Menyusun usulan menu satu hari (sarapan, makan siang, makan malam) dan menggantinya per makanan atau per waktu makan.\n"
    "4. Menyesuaikan menu dengan alergi atau makanan yang tidak kamu suka.\n"
    "5. Menjawab pertanyaan gizi dasar, misalnya tentang protein, karbohidrat, lemak, serat, vitamin (A, B, C, D), zat besi, kalsium, zink, yodium, kolesterol, sarapan, air putih, dan gula.\n\n"
    "Yang belum bisa: makanan yang tidak ada di data TKPI (aku bilang belum ada datanya), menu lebih dari satu hari, "
    "diagnosis atau saran medis, dan pertanyaan di luar gizi.\n"
    "Ketik \"cara pakai\" untuk panduan dan contoh kalimat."
)
CARA_PAKAI = (
    "Cara pakai Cek Gizi:\n"
    "1. Isi umur dan jenis kelamin di kolom atas. Dari situ aku menentukan kebutuhan gizi hariannya (AKG Permenkes 28/2019).\n"
    "2. Pilih salah satu:\n"
    "A. Cek makananmu. Ceritakan yang kamu makan, contoh:\n"
    "   - \"tadi pagi aku makan nasi putih sama telur\"\n"
    "   - \"makan siang 2 piring nasi, 1 potong ayam goreng, dan sayur bayam\"\n"
    "   - \"aku minum 2 gelas susu\"\n"
    "   Aku hitung energi, protein, lemak, karbohidrat, serat, zat besi, kalsium, dan vitamin A, lalu membandingkannya dengan "
    "kebutuhanmu. Kalau jumlahnya tidak disebut, aku pakai porsi standar dan menuliskannya di catatan.\n"
    "B. Minta usulan menu: \"buatkan menu untuk hari ini\". Klik Ganti pada satu makanan (hanya waktu makan itu yang berubah) "
    "atau Ganti menu untuk seluruh waktu makan.\n"
    "C. Cari pengganti: \"gantinya tempe apa?\" atau \"gantinya nasi tim di makan siang apa?\" "
    "(boleh sebut dua waktu: \"di sarapan dan makan siang\").\n"
    "D. Alergi atau tidak suka: \"aku alergi telur, buatkan menu\", \"aku tidak suka ikan\".\n"
    "3. Klik Mulai hari baru untuk mengosongkan catatan hari ini dan pantanganmu.\n\n"
    "Aku menjawab berdasarkan apa? Angka gizi dari TKPI 2020 (Kemenkes), kebutuhan harian dari AKG Permenkes 28/2019, "
    "dihitung dengan rumus: gizi = kandungan per 100 g / 100 x berat yang dimakan. Kalau makanannya tidak ada di TKPI "
    "(misalnya nasi goreng atau teh manis), aku bilang belum ada datanya dan tidak menebak. "
    "Ini panduan gizi umum, bukan diagnosis. Untuk pertanyaan di luar gizi aku tidak bisa membantu."
)
BANTUAN_UMUM = ("Aku bisa (1) menghitung gizi dari makanan yang kamu ceritakan, misalnya \"tadi aku makan 1 piring nasi dan 1 butir telur\", "
                "dan (2) menyusun usulan menu sehat. Ketik \"cara pakai\" untuk panduan dan contoh kalimat. Untuk pertanyaan di luar gizi aku tidak bisa membantu.")


def _jawab_pengetahuan(pesan: str):
    """Cocokkan per kata: sebuah kata kunci cocok bila SEMUA katanya ada di pesan; kata kunci terpanjang menang.
    Topik bertanda "umum" (gambaran umum) hanya dipakai bila tidak ada topik khusus yang cocok."""
    kata = set(re.findall(r"[a-z0-9]+", pesan.lower()))
    best = {False: (None, 0), True: (None, 0)}
    for t in PENGETAHUAN:
        umum = bool(t.get("umum"))
        for k in t.get("kata_kunci", []):
            tk = set(re.findall(r"[a-z0-9]+", k.lower()))
            if tk and tk <= kata and len(tk) > best[umum][1]:
                best[umum] = (t, len(tk))
    pilih = best[False][0] or best[True][0]
    if pilih:
        return pilih["topik"] + ": " + " ".join(pilih["inti"][:3])
    return None


def _tanya_ragu(it: dict) -> str:
    """Pertanyaan untuk makanan yang pencocokannya ragu: tawarkan yang mirip hanya bila memang cukup mirip."""
    mirip = [k["nama"] for k in it.get("kandidat", []) if k["skor"] >= 0.5][:3]
    if mirip:
        return f"Maksudmu '{it['teks']}' yang mana? Kalau cocok, ketik salah satu: {', '.join(mirip)}."
    return f"'{it['teks']}' belum bisa aku hitung karena belum ada datanya di TKPI."


_SAT_JAWAB = re.compile(r"^(?:(\d+(?:[.,]\d+)?)\s*)?(potong|piring|mangkok|gelas|buah|butir|porsi|sdm|sendok makan|bungkus|lembar|iris|biji|"
                        r"gram|gr|g|ml|kg|ons|liter)(?:\s+(?:aja|saja|ya|deh|dong))?\s*$")


def _lanjut_tunda(state, pesan, info):
    """Jawaban singkat atas pertanyaan satuan ("potong", "2 potong", "100 gram"): lengkapi makanan yang tertunda
    dengan jumlah yang tadi sudah disebut, supaya tidak terhitung 1 porsi."""
    tunda = [t for t in state.get("tunda", []) if t.get("kode")]
    m = _SAT_JAWAB.match(pesan.strip().lower())
    if m and len(tunda) == 1:
        t = tunda[0]
        jml = float(m.group(1).replace(",", ".")) if m.group(1) else t["jumlah"]
        return {"intent": "cek_menu", "hindari": [], "items": [{"teks": t["teks"], "jumlah": jml, "satuan": m.group(2), "kode": t["kode"],
                "skor": 1.0, "kandidat": [], "pesan": None, "tanya": False}]}
    # makanan yang tadi ragu / belum ada: kalau pengguna menyebut satu makanan tanpa jumlah, pakai jumlah yang tadi
    awal = [t for t in state.get("tunda", []) if not t.get("kode")]
    kosong = [i for i in info["items"] if i["jumlah"] is None and not i["tanya"]]
    pendek = len(pesan.split()) <= 4 and not re.search(r"\b(?:makan|minum|sarapan|tadi|juga|lagi|\d+)\b", pesan.lower())
    if pendek and len(awal) == 1 and len(info["items"]) == 1 and len(kosong) == 1:
        kosong[0]["jumlah"], kosong[0]["satuan"] = awal[0]["jumlah"], awal[0]["satuan"]
    return None


def baru_state():
    return {"makanan": [], "hindari": [], "menu_terakhir": [], "rencana": None, "tunda": []}


def _profil(usia, gender, bb=None, tb=None) -> tuple:
    """Kunci profil menu; tanpa berat/tinggi tetap (usia, gender) seperti sebelumnya."""
    return (usia, gender, bb, tb) if (bb and tb) else (usia, gender)


def _proses_pantangan(data, nlu, u, pesan, usia, gender, state, llm, bb=None, tb=None) -> dict:
    """Pesan berisi "tidak suka / alergi ...": catat, lalu buat menu baru atau ganti hanya makanan itu."""
    state["hindari"] += [h for h in u["hindari"] if h not in state["hindari"]]
    usia = int(usia) if usia else None
    sisa = u["sisa"]
    punya = bool(state.get("rencana")) and state.get("profil_menu") == _profil(usia, gender, bb, tb)
    catatan = pantang.catatan(u)
    if ganti.BUAT_MENU.search(sisa) or "menu baru" in sisa or (not punya and nlu.pahami(pesan)["intent"] == "minta_rencana_menu"):
        res = proses(data, nlu, "buatkan menu", usia, gender, state, llm, bb, tb)
        res["pengantar"] = "\n".join(catatan + ["Usulan menu untuk satu hari:"])
        res["jawaban"] = "\n".join(catatan) + "\n" + res["jawaban"]
        return res
    ubah = pantang.sesuaikan(data, state) if punya and u["hindari"] else []
    if punya and u["hindari"]:
        catatan += ubah or ["Di menu sekarang tidak ada makanan itu, jadi tidak ada yang diubah."]
    elif u["hindari"]:
        catatan.append("Menu yang kamu minta berikutnya akan menyesuaikan.")
    # pesan yang sama bisa sekaligus bercerita makan atau bertanya pengganti
    if sisa and (ganti.CERITA.search(sisa) or ganti.LAPOR.search(sisa) or (ganti.diminta(sisa) and any(ganti._urai(sisa)))):
        res = proses(data, nlu, sisa, usia, gender, state, llm, bb, tb)
        res["jawaban"] = "\n".join(catatan) + "\n\n" + res["jawaban"]
    else:
        res = {"intent": "pantangan", "hindari": state["hindari"], "profil_lengkap": bool(usia and gender),
               "jawaban": "\n".join(catatan)}
    if ubah:
        res |= {"rencana": state["rencana"], "kartu": tombol.kartu(data, state), "pengantar": "\n".join(catatan)}
    return res


def proses(data, nlu, pesan: str, usia=None, gender=None, state=None, llm=True, bb=None, tb=None) -> dict:
    state = state if state is not None else baru_state()
    u = pantang.urai(pesan)
    if u:
        return _proses_pantangan(data, nlu, u, pesan, usia, gender, state, llm, bb, tb)
    info = nlu.pahami(pesan)
    for h in info["hindari"]:
        if h not in state["hindari"]:
            state["hindari"].append(h)
    usia = int(usia) if usia else None
    if usia and not gizi.USIA_MIN <= usia <= gizi.USIA_MAX:  # di luar cakupan: jangan menghitung dengan kelompok yang tidak diuji
        return {"intent": info["intent"], "hindari": state["hindari"], "profil_lengkap": False, "jawaban": gizi.PESAN_USIA}
    lengkap = bool(usia and gender)  # tanpa profil lengkap tidak ada persentase: tidak menebak umur/jenis kelamin
    akg = data.ambil_akg(usia, gender, bb, tb) if lengkap else None
    res = {"intent": info["intent"], "hindari": state["hindari"], "profil_lengkap": lengkap}
    lanjut = _lanjut_tunda(state, pesan, info) if lengkap and state.get("tunda") else None
    state["tunda"] = []  # hanya pesan berikutnya yang boleh melengkapi pertanyaan tadi
    if lanjut:
        info = lanjut
        res["intent"] = "cek_menu"

    if ganti.diminta(pesan):  # pertanyaan pengganti: tidak dicatat sebagai makanan yang dimakan
        res["intent"] = "ganti_makanan"
        if not lengkap:
            res["jawaban"] = "Isi umur dan jenis kelamin dulu ya, supaya penggantinya sesuai kebutuhan gizimu."
            return res
        # menu lama hanya dipakai bila dibuat untuk profil yang sama
        r = state.get("rencana") if state.get("profil_menu") == _profil(usia, gender, bb, tb) else None
        res |= ganti.jawab(data, akg, pesan, r, state["hindari"])
        res["jawaban"] += "\n\n" + penjelas.catatan_patokan(usia, gender, akg["kelompok_usia"], akg)
        return res

    # pertanyaan gaya "bagus ga / penting ga / kenapa ..." diutamakan sebagai pertanyaan pengetahuan, bukan permintaan menu
    low = pesan.lower()
    if info["intent"] != "bantuan" and TANYA_PENGETAHUAN.search(low) and not MINTA_MENU.search(low) and not CERITA_MAKAN.search(low):
        pg = _jawab_pengetahuan(pesan)
        if pg:
            res["intent"], res["jawaban"] = "bantuan", pg
            return res

    if info["intent"] == "bantuan":
        res["jawaban"] = _jawab_pengetahuan(pesan) or (CARA_PAKAI if CARA.search(pesan.lower()) else KEMAMPUAN if KEMAMPUAN_TANYA.search(pesan.lower())
                                                               else BELUM_ADA if TANYA_ILMU.search(pesan.lower()) and not MINTA_MENU.search(pesan.lower()) else BANTUAN_UMUM)
        return res

    if info["intent"] == "minta_rencana_menu":
        if not lengkap:
            res["jawaban"] = ("Isi umur dan jenis kelamin dulu ya, supaya porsi menunya sesuai kebutuhanmu. "
                              "Setelah itu minta menunya lagi.")
            return res
        r = menu.rencana_harian(data, usia, gender, state["hindari"], sebelumnya=state.get("menu_terakhir", []), bb=bb, tb=tb)
        tombol.simpan(state, r, _profil(usia, gender, bb, tb))
        catatan = penjelas.catatan_patokan(usia, gender, akg["kelompok_usia"], akg)
        res |= {"rencana": r, "kartu": tombol.kartu(data, state), "jawaban": penjelas.teks_rencana(r) + "\n\n" + catatan
                + " Pembagian per waktu makan (sekitar sepertiga kebutuhan harian) hanya perkiraan."}
        return res

    # cek_menu: tanpa umur dan jenis kelamin hasilnya tidak bisa dibandingkan dengan kebutuhan, jadi minta diisi dulu
    if not lengkap:
        res["jawaban"] = ("Isi umur dan jenis kelamin dulu ya (kolom di atas), supaya hasilnya langsung dibandingkan dengan "
                          "kebutuhan gizimu. Setelah itu kirim lagi ceritamu.")
        return res
    tanya, baru, tunda_baru = [], [], []
    for it in info["items"]:
        if it["tanya"]:
            if it["jumlah"] is not None:
                tunda_baru.append({"kode": None, "teks": it["teks"], "jumlah": it["jumlah"], "satuan": it["satuan"]})
            tanya.append({"teks": it["teks"], "pertanyaan": it.get("pesan") or _tanya_ragu(it),
                          "kandidat": it["kandidat"]})
            continue
        row = data.baris(it["kode"])
        jumlah = it["jumlah"] if it["jumlah"] is not None else 1
        sat = it["satuan"] if it["satuan"] else ("porsi" if it["jumlah"] is None else None)
        g = ke_gram(jumlah, sat, row["nama"], row["kelompok"], data)
        if g["gram"] is None:
            tunda_baru.append({"kode": it["kode"], "teks": it["teks"], "jumlah": it["jumlah"] if it["jumlah"] is not None else 1, "satuan": None})
            tanya.append({"teks": it["teks"], "pertanyaan": f"Berapa gram (atau berapa piring/potong) {row['nama']}?" + (" Jawab satuannya saja, misalnya \"potong\" atau \"100 gram\"; jumlah yang tadi kamu sebut aku ingat." if it["jumlah"] is not None else ""), "kandidat": []})
            continue
        kotor = (sat == "buah" and str(row["kelompok"]).startswith("4.5")) or (sat == "butir" and str(row["kelompok"]).startswith("4.8"))
        baru.append({"kode": it["kode"], "nama": row["nama"], "gram": round(float(g["gram"]), 1), "g_min": round(float(g["g_min"]), 1),
                     "g_maks": round(float(g["g_maks"]), 1), "kotor": kotor, "dasar": g["dasar"], "skor_cocok": it["skor"],
                     "asumsi": it["jumlah"] is None})
    state["makanan"] += baru
    state["tunda"] = tunda_baru
    res["ditambahkan"] = baru
    res["tanya"] = tanya
    if not state["makanan"]:
        res["jawaban"] = ("Aku belum menangkap makanan apa pun. " + " ".join(t["pertanyaan"] for t in tanya)) if tanya else \
            "Ceritakan dulu makanan yang kamu makan, misalnya: \"tadi aku makan 1 piring nasi, 1 potong ayam goreng, dan bayam\"."
        return res

    per_item = [gizi.gizi_bahan(data.baris(m["kode"]), m["gram"], m["kotor"]) for m in state["makanan"]]
    ag = gizi.jumlahkan(per_item)
    total = ag["total"]
    persen = gizi.persen_target(total, akg, 1.0) if lengkap else {}
    nm = gizi.nar_mar(persen, [z for z in menu.UTAMA if z in persen]) if lengkap else {"mar": None, "nar": {}}
    peringatan = []
    for z in ("besi_mg", "kalsium_mg", "vit_a"):
        if ag["bahan_tanpa_data"][z]:
            peringatan.append(f"{ag['bahan_tanpa_data'][z]} bahan tidak punya data {penjelas.NAMA[z]}, jadi totalnya minimal.")
    for m in baru:  # catatan hanya untuk makanan di pesan ini (makanan sebelumnya sudah dicatat di balasan sebelumnya)
        kisaran = f"{m['g_min']:.0f}-{m['g_maks']:.0f} g"
        if m["asumsi"]:  # satu catatan per makanan
            tambah = f", kisaran {kisaran}" if "estimasi" in m["dasar"] else ""
            peringatan.append(f"jumlah {m['nama']} tidak disebut, dihitung 1 porsi standar ({m['gram']:.0f} g{tambah}).")
        elif "estimasi" in m["dasar"]:
            peringatan.append(f"berat {m['nama']} diperkirakan ({kisaran}).")
    res |= {"makanan": state["makanan"], "total": total, "persen_target": persen,
            "kebutuhan": {z: akg[k] for z, k in gizi.PETA_AKG.items()} if lengkap else {},
            "status": {z: gizi.status(v) for z, v in persen.items()}, "mar": nm["mar"], "nar": nm["nar"],
            "bahan_tanpa_data": ag["bahan_tanpa_data"], "cek_atwater": gizi.hasil_ke_energi_cek(total),
            "saran": menu.saran_tambahan(data, persen, akg, 1.0, state["hindari"]) if lengkap else [],
            "peringatan": list(dict.fromkeys(peringatan))}
    dasar = penjelas.teks_cek(res)
    res["jawaban"] = (penjelas.rapikan_llm(dasar) if llm else None) or dasar
    if tanya:
        res["jawaban"] += "\nPerlu dicek: " + " ".join(t["pertanyaan"] for t in tanya)
    res["jawaban"] += "\n\n" + penjelas.catatan_patokan(usia, gender, akg["kelompok_usia"] if lengkap else None, akg)
    return res
