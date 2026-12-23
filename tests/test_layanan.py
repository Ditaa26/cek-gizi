import pytest
from app import ganti, gizi, layanan, menu, pantang, penjelas, tombol
from app.db import muat
from app.nlu import NLU


@pytest.fixture(scope="module")
def sistem():
    d = muat()
    return d, NLU(d)


def test_parse_dasar(sistem):
    _, n = sistem
    f = n.parse_makanan("aku makan 2 piring nasi putih sama 1 potong ayam goreng dan sayur bayam")
    assert [(x["teks"], x["jumlah"], x["satuan"]) for x in f] == [("nasi putih", 2.0, "piring"), ("ayam goreng", 1.0, "potong"), ("sayur bayam", None, None)]


def test_setengah_dan_se(sistem):
    _, n = sistem
    f = n.parse_makanan("aku minum segelas susu dan makan setengah piring nasi")
    assert f[0]["jumlah"] == 1 and f[0]["satuan"] == "gelas" and f[1]["jumlah"] == 0.5


def test_pantangan(sistem):
    _, n = sistem
    assert "udang" in n.pantangan("buatkan menu tapi aku alergi udang")
    assert "ikan" in n.pantangan("minta ide menu tanpa ikan dan cumi") and "cumi" in n.pantangan("minta ide menu tanpa ikan dan cumi")


def test_tidak_menebak_makanan_asing(sistem):
    d, n = sistem
    r = layanan.proses(d, n, "tadi aku makan 1 piring xyzqwv", 14, "Laki-laki", layanan.baru_state(), llm=False)
    assert r["tanya"] and not r.get("total")


def test_cek_menu_ujung_ke_ujung(sistem):
    d, n = sistem
    st = layanan.baru_state()
    r = layanan.proses(d, n, "tadi aku makan 150 gram nasi putih dan 50 gram ayam goreng dan 50 gram bayam", 14, "Laki-laki", st, llm=False)
    assert r["total"]["energi_kal"] == pytest.approx(150 * 1.8 + 50 * 2.75 + 50 * 0.23, abs=0.2)
    assert r["cek_atwater"]["selisih_persen"] < 5
    # pesan kedua menambah ke riwayat yang sama
    r2 = layanan.proses(d, n, "terus minum 200 ml susu", 14, "Laki-laki", st, llm=False)
    assert r2["total"]["energi_kal"] > r["total"]["energi_kal"] and len(r2["makanan"]) == 4


def test_rencana_menu_menghormati_pantangan(sistem):
    d, n = sistem
    r = layanan.proses(d, n, "buatkan menu makan siang tapi aku alergi ikan dan telur", 14, "Perempuan", layanan.baru_state(), llm=False)
    nama = " ".join(m["nama"].lower() for m in r["rencana"]["menu"])
    assert "ikan" not in nama and "telur" not in nama


def test_gold_intent(sistem):
    import json, pathlib
    gold = json.loads((pathlib.Path(__file__).parent / "gold_intent.json").read_text())
    _, n = sistem
    benar = sum(n.intent(g["pesan"]) == g["target_intent"] for g in gold)
    assert benar / len(gold) >= 0.9


def test_llm_tidak_boleh_ubah_angka():
    from app.penjelas import _angka
    assert _angka("total 500 kkal dan 24,6 g") == {"500", "24.6"}


@pytest.mark.parametrize("usia,gender", [(None, None), (14, None), (None, "Perempuan")])
def test_profil_tidak_lengkap_minta_diisi(sistem, usia, gender):
    d, n = sistem
    r = layanan.proses(d, n, "aku makan 150 gram nasi putih", usia, gender, layanan.baru_state(), llm=False)
    assert "total" not in r and "Isi umur dan jenis kelamin" in r["jawaban"]
    m = layanan.proses(d, n, "buatkan menu makan siang yang sehat", usia, gender, layanan.baru_state(), llm=False)
    assert "rencana" not in m


def test_patokan_harian(sistem):
    d, n = sistem
    r = layanan.proses(d, n, "aku makan 150 gram nasi putih dan 50 gram ayam goreng", 14, "Laki-laki", layanan.baru_state(), llm=False)
    assert r["persen_target"]["energi_kal"] == pytest.approx(407.5 / 2400 * 100, abs=0.1)
    assert "Permenkes No. 28 Tahun 2019" in r["jawaban"] and "13-15" in r["jawaban"] and "MBG" not in r["jawaban"]


def test_menu_tiga_waktu(sistem):
    d, n = sistem
    r = layanan.proses(d, n, "besok masak apa ya yang bergizi?", 14, "Laki-laki", layanan.baru_state(), llm=False)
    assert [w["waktu"] for w in r["rencana"]["waktu"]] == ["Sarapan", "Makan siang", "Makan malam"]


@pytest.mark.parametrize("teks", ["mie goreng", "sambal", "bubur ayam", "ikan goreng", "nasi goreng", "nasi goreng spesial",
                                  "pisang goreng", "teh manis", "bakso", "sambal terasi"])
def test_tidak_salah_kenal(sistem, teks):
    _, n = sistem
    r = n.cocokkan(teks)
    assert r["kode"] is None and "belum bisa aku hitung" in r["pesan"]


@pytest.mark.parametrize("teks,kode", [("mie ayam", "AP085"), ("mie bakso", "AP086"), ("tempe goreng", "CP076"), ("tahu goreng", "CP062"),
                                       ("ayam goreng", "FP024"), ("nasi putih", "AP001"), ("ikan teri", "GR068"), ("kentang rebus", "BR013"), ("minyak goreng", "KR011")])
def test_yang_benar_tetap_dikenali(sistem, teks, kode):
    _, n = sistem
    assert n.cocokkan(teks)["kode"] == kode


def test_saran_bisa_dihitung(sistem):
    d, n = sistem
    for s in d.belum_ada.saran:
        for x in filter(None, s.split(";")):
            r = n.cocokkan(x)
            assert r["kode"] and r["skor"] >= 0.6, (x, r)


def test_sebagian_tidak_dikenal(sistem):
    d, n = sistem
    r = layanan.proses(d, n, "aku makan 150 gram nasi putih dan sambal", 14, "Laki-laki", layanan.baru_state(), llm=False)
    assert r["total"]["energi_kal"] == pytest.approx(270) and "'sambal' belum bisa" in r["jawaban"]


def test_semua_porsi_perkiraan_diberi_catatan(sistem):
    d, n = sistem
    r = layanan.proses(d, n, "tadi aku makan tempe, sayur sop, nasi putih, pisang", 14, "Perempuan", layanan.baru_state(), llm=False)
    assert sum("tidak disebut" in w for w in r["peringatan"]) == 4


@pytest.mark.parametrize("usia,gender", [(8, "Laki-laki"), (14, "Laki-laki"), (14, "Perempuan"), (17, "Perempuan"), (11, "Perempuan")])
def test_menu_nama_matang_dan_tidak_berulang(sistem, usia, gender):
    d, n = sistem
    r = layanan.proses(d, n, "besok masak apa ya yang bergizi?", usia, gender, layanan.baru_state(), llm=False)
    nama = [m["nama"].lower() for m in r["rencana"]["menu"]]
    assert not any("segar" in x for x in nama)
    pola = menu.POLA[r["rencana"]["pola"]]
    for bahan in ("telur", "bayam"):  # tidak muncul di dua masakan yang berbeda
        assert len({pola[i] for i, w in enumerate(r["rencana"]["waktu"]) if any(bahan in m["nama"].lower() for m in w["menu"])}) <= 1


def test_menu_berganti_tiap_diminta(sistem):
    d, n = sistem
    st = layanan.baru_state()
    hasil = [layanan.proses(d, n, "besok masak apa ya yang bergizi?", 15, "Perempuan", st, llm=False)["rencana"] for _ in range(4)]
    for a, b in zip(hasil, hasil[1:]):
        lauk = lambda r: {m["kode"] for m in r["menu"] if m["kode"][0] not in "AB"} - {"JR006"}
        assert not lauk(a) & lauk(b)


@pytest.mark.parametrize("pantang,terlarang", [
    (["ikan"], ["ikan"]), (["seafood"], ["ikan"]), (["makanan laut"], ["ikan"]), (["telur"], ["telur"]),
    (["kedelai"], ["tahu", "tempe", "kedelai"]), (["kacang"], ["kacang", "kedelai"]), (["susu sapi"], ["susu"]),
    (["daging"], ["daging", "ayam goreng"]), (["ikan sama telur"], ["ikan", "telur"]), (["ikan nih"], ["ikan"])])
def test_menu_menghormati_pantangan(sistem, pantang, terlarang):
    d, _ = sistem
    for seed in range(8):
        nama = [m["nama"].lower() for m in menu.rencana_harian(d, 15, "Perempuan", pantang, seed=seed)["menu"]]
        assert nama and not [x for x in nama for t in terlarang if t in x]


def test_menu_tidak_beda_dari_pagi_sampai_malam(sistem):
    d, _ = sistem
    muncul = set()
    for seed in range(24):
        r = menu.rencana_harian(d, 15, "Perempuan", seed=seed)
        muncul.add(r["pola"])
        isi = [[(m["kode"], m["gram"]) for m in w["menu"] if m["kode"] != "JR006"] for w in r["waktu"]]
        pola = menu.POLA[r["pola"]]
        for i in range(3):
            for j in range(3):
                assert (isi[i] == isi[j]) == (pola[i] == pola[j])
        assert sum(m["kode"] == "JR006" for m in r["menu"]) <= 1
    assert muncul == set(menu.POLA)


def test_tanya_pengganti_tidak_dicatat_dan_sejenis(sistem):
    d, n = sistem
    st = layanan.baru_state()
    r = layanan.proses(d, n, "gantinya belimbing buah apaya?", 16, "Perempuan", st, llm=False)
    assert r["intent"] == "ganti_makanan" and st["makanan"] == [] and "total" not in r
    opsi = r["ganti"][0]["pilihan"]
    assert opsi and all(o["kode"].startswith("ER") and o["kode"] != "ER006" for o in opsi)


@pytest.mark.parametrize("usia,gender", [(8, "Laki-laki"), (15, "Perempuan"), (22, "Laki-laki"), (40, "Perempuan")])
def test_pengganti_menjaga_gizi_seimbang(sistem, usia, gender):
    d, _ = sistem
    akg = d.ambil_akg(usia, gender)
    for seed in range(4):
        r = menu.rencana_harian(d, usia, gender, seed=seed)
        awal = r["persen_target"]
        for kode in {m["kode"] for m in r["menu"]}:
            for o in ganti.pilihan(d, akg, kode, r["menu"])["pilihan"]:
                assert min(80, awal["energi_kal"] - 2) <= o["persen_energi"] <= 120, (seed, kode, o)
                assert o["persen_protein"] >= min(80, awal["protein_g"]), (seed, kode, o)
                if kode not in ("HP001", "HR002", "HR011") and any("Telur" in m["nama"] for m in r["menu"]):
                    assert "Telur" not in o["nama"], (seed, kode, o)


def test_pengganti_menghormati_pantangan(sistem):
    d, n = sistem
    st = layanan.baru_state()
    layanan.proses(d, n, "buatkan menu tapi aku alergi ikan", 15, "Perempuan", st, llm=False)
    for teks in ("selain ayam lauknya apa?", "lauknya bisa diganti apa?", "ganti telur dong"):
        r = layanan.proses(d, n, teks, 15, "Perempuan", st, llm=False)
        assert not any("ikan" in o["nama"].lower() for g in r["ganti"] for o in g["pilihan"])
    assert st["makanan"] == []


@pytest.mark.parametrize("teks,hasil", [
    ("gantinya tempe apa", True), ("selain nasi apa ya", True), ("ikan bisa diganti apa?", True),
    ("tadi selain nasi aku makan pisang", False), ("aku makan 1 piring nasi", False), ("ganti menunya", False),
    ("buatkan menu lagi", False)])
def test_kenali_permintaan_ganti(teks, hasil):
    assert ganti.diminta(teks) is hasil


def _menu_contoh(d):
    """Menu tetap: pisang ambon di sarapan, rambutan di makan siang dan malam."""
    pagi = [("BP011", 240), ("HR002", 55), ("CP005", 80), ("DP005", 60), ("ER074", 100), ("JR006", 200)]
    lain = [("BP010", 300), ("GR050", 60), ("CP076", 50), ("DP002", 60), ("ER097", 120)]
    kotor = {c[0]: c[2] for cs in menu.KANDIDAT.values() for c in cs}
    waktu = [{"waktu": nama, "menu": [{"kode": k, "nama": menu.NAMA_SAJI[k], "gram": g, "kotor": kotor[k]} for k, g in isi]}
             for nama, isi in zip(menu.WAKTU_MAKAN, (pagi, lain, lain))]
    semua = [m for w in waktu for m in w["menu"]]
    total = menu._hitung(d, [(m["kode"], m["gram"], m["kotor"]) for m in semua])
    return {"pola": "siang_malam", "waktu": waktu, "menu": semua, "total": total,
            "persen_target": gizi.persen_target(total, d.ambil_akg(13, "Perempuan"), 1.0)}


@pytest.mark.parametrize("teks", ["selain pisang ambon apaya?bisa rambutan juga?", "jika pagi sampai malam rambutan bisa?",
                                  "ganti pisang pakai rambutan bisa?", "rambutan seharian boleh?"])
def test_usulan_pengganti_dinilai_dan_tidak_dicatat(sistem, teks):
    d, n = sistem
    r = _menu_contoh(d)
    st = layanan.baru_state()
    st["rencana"], st["profil_menu"] = r, (13, "Perempuan")
    h = layanan.proses(d, n, teks, 13, "Perempuan", st, llm=False)
    assert h["intent"] == "ganti_makanan" and st["makanan"] == []
    assert "diganti Rambutan" in h["jawaban"] and "Sehari jadi" in h["jawaban"]
    assert "Pisang ambon" in h["jawaban"] and "diganti Pisang" not in h["jawaban"]


def test_usulan_beda_jenis_ditolak(sistem):
    d, n = sistem
    st = layanan.baru_state()
    r = layanan.proses(d, n, "buatkan menu lagi", 13, "Perempuan", st, llm=False)["rencana"]
    pokok = next(m for m in r["menu"] if m["kode"][0] in "AB")
    h = layanan.proses(d, n, f"ganti {pokok['nama'].split()[0].lower()} pakai apel bisa?", 13, "Perempuan", st, llm=False)
    assert "bukan pengganti" in h["jawaban"] and st["makanan"] == []


@pytest.mark.parametrize("teks,hasil", [
    ("jika pagi sampai malam rambutan bisa?", True), ("bisa rambutan juga?", True), ("belimbing bisa diganti apa?", True),
    ("aku makan nasi, boleh tambah apa?", False), ("tadi aku makan rambutan", False), ("aku makan 100 gram rambutan", False)])
def test_kenali_usulan(teks, hasil):
    assert ganti.diminta(teks) is hasil


def _menu_jeruk_apel(d):
    """Menu tetap: jeruk di sarapan, apel di makan siang dan malam."""
    r = _menu_contoh(d)
    for i, w in enumerate(r["waktu"]):
        for m in w["menu"]:
            if m["kode"].startswith("ER"):
                m["kode"], m["nama"], m["gram"] = ("ER039", "Jeruk manis", 120) if i == 0 else ("ER004", "Apel", 100)
    return r


@pytest.mark.parametrize("teks", [
    "apakah kalau dipagi hari jeruk manis bisa diganti dengan buah apel juga?pagi-malam buah apel",
    "kalau pagi jeruk diganti apel bisa?", "jeruknya diganti apel bisa ga", "jeruk bisa diganti apel?",
    "ganti jeruk pakai apel", "selain jeruk bisa apel juga?", "bisa ga paginya apel aja?", "sarapan boleh pakai buah apel?",
    "apel dari pagi sampai malam bisa?", "pagi-malam buah apel", "boleh gak kalo apel semua?", "apel seharian boleh",
    "apakah apel bisa dimakan pagi sampai malam?", "gantinya jeruk pakai buah apel bisa?",
    "gimana kalau paginya apel juga", "apel aja deh buat pagi", "jeruk pagi diganti apel boleh?"])
def test_ragam_kalimat_minta_apel(sistem, teks):
    d, n = sistem
    st = layanan.baru_state()
    st["rencana"], st["profil_menu"] = _menu_jeruk_apel(d), (13, "Perempuan")
    h = layanan.proses(d, n, teks, 13, "Perempuan", st, llm=False)
    assert h["intent"] == "ganti_makanan" and st["makanan"] == [], h["jawaban"]
    assert "Sarapan: Jeruk manis 120 g diganti Apel" in h["jawaban"], h["jawaban"]
    assert h["jawaban"].count("Sehari jadi") == 1


@pytest.mark.parametrize("teks,nama", [
    ("gantinya jeruk apa?", ["Jeruk manis"]), ("jeruk bisa diganti apa?", ["Jeruk manis"]), ("selain jeruk apa ya", ["Jeruk manis"]),
    ("jeruk gantinya apa", ["Jeruk manis"]), ("gantinya jeruk sama apel apa?", ["Jeruk manis", "Apel"]),
    ("selain tempe dan bayam apaya?", ["Tempe goreng", "Bayam rebus"])])
def test_ragam_kalimat_tanya_pengganti(sistem, teks, nama):
    d, n = sistem
    st = layanan.baru_state()
    st["rencana"], st["profil_menu"] = _menu_jeruk_apel(d), (13, "Perempuan")
    h = layanan.proses(d, n, teks, 13, "Perempuan", st, llm=False)
    assert st["makanan"] == [] and len(h["ganti"]) == len(nama), h["jawaban"]


@pytest.mark.parametrize("teks", ["dari pagi sampai malam aku cuma makan nasi", "seharian cuma makan 2 pisang",
                                  "sarapan nasi sama telur", "aku makan semua nasinya"])
def test_cerita_makan_tetap_dicatat(teks):
    assert not ganti.diminta(teks)


def _menu_satu(d, kode):
    """Menu sehari yang berisi `kode` (diulang di siang dan malam) plus satu makanan lain."""
    lain = "ER004" if kode != "ER004" else "ER039"
    kotor = {c[0]: c[2] for cs in menu.KANDIDAT.values() for c in cs}
    gram = {c[0]: c[1] for cs in menu.KANDIDAT.values() for c in cs}
    waktu = [{"waktu": w, "menu": [{"kode": k, "nama": menu.NAMA_SAJI[k], "gram": gram[k], "kotor": kotor[k]} for k in isi]}
             for w, isi in zip(menu.WAKTU_MAKAN, ([lain], [kode], [kode]))]
    semua = [m for w in waktu for m in w["menu"]]
    total = menu._hitung(d, [(m["kode"], m["gram"], m["kotor"]) for m in semua])
    return {"pola": "siang_malam", "waktu": waktu, "menu": semua, "total": total,
            "persen_target": gizi.persen_target(total, d.ambil_akg(17, "Laki-laki"), 1.0)}


TANYA_PENGGANTI = ["kalau lauk {} diganti lauk lain, lauk apa?", "gantinya {} apa?", "{} bisa diganti apa?",
                   "selain {} apa ya", "kalau {} diganti yang lain apa", "{}nya diganti apa dong"]


@pytest.mark.parametrize("kode", list(menu.NAMA_SAJI))
def test_setiap_nama_menu_dikenali_utuh(sistem, kode):
    d, n = sistem
    nama = menu.NAMA_SAJI[kode].lower()
    st = layanan.baru_state()
    st["rencana"], st["profil_menu"] = _menu_satu(d, kode), (17, "Laki-laki")
    for pola in TANYA_PENGGANTI:
        teks = pola.format(nama)
        assert ganti.diminta(teks), teks
        assert ganti._urai(teks) == (ganti.KATA[nama], []), teks  # "nasi" berarti nasi jenis apa pun
    h = layanan.proses(d, n, TANYA_PENGGANTI[0].format(nama), 17, "Laki-laki", st, llm=False)
    assert [g["kode"] for g in h["ganti"]] == [kode] and "Pengganti" in h["jawaban"] and st["makanan"] == []


@pytest.mark.parametrize("kode", list(menu.NAMA_SAJI))
def test_setiap_nama_menu_bisa_diusulkan(sistem, kode):
    peran = ganti.PERAN[kode]
    sejenis = [c[0] for c in menu.KANDIDAT[peran] if c[0] != kode]
    if not sejenis:
        pytest.skip("tidak ada makanan sejenis")
    teks = f"ganti {menu.NAMA_SAJI[sejenis[0]].lower()} pakai {menu.NAMA_SAJI[kode].lower()} bisa?"
    lama, baru = (ganti.KATA[menu.NAMA_SAJI[k].lower()] for k in (sejenis[0], kode))
    assert ganti._urai(teks) == (lama, [baru]), teks


@pytest.mark.parametrize("teks", [
    "singkong kukus ganti dengan menu lain", "singkong diganti menu lain dong", "ganti menu singkong kukus",
    "menu singkong kukusnya ganti", "singkong kukus mau menu lain", "ganti singkong kukus dengan makanan lain",
    "saya mau ganti menu singkong kukus"])
def test_ganti_satu_makanan_bukan_menu_baru(sistem, teks):
    d, n = sistem
    st = layanan.baru_state()
    st["rencana"], st["profil_menu"] = _menu_satu(d, "BP008"), (17, "Laki-laki")
    lama = st["rencana"]
    h = layanan.proses(d, n, teks, 17, "Laki-laki", st, llm=False)
    assert h["intent"] == "ganti_makanan" and [g["kode"] for g in h["ganti"]] == ["BP008"], h["jawaban"]
    assert st["rencana"] is lama and st["makanan"] == []


@pytest.mark.parametrize("teks", ["saya mau ganti menu lain", "ganti menunya", "buatkan menu lagi", "minta menu baru",
                                  "buatkan menu tanpa ikan", "ganti menu lain tanpa singkong", "menu lain dong"])
def test_menu_baru_tetap_menu_baru(sistem, teks):
    d, n = sistem
    st = layanan.baru_state()
    h = layanan.proses(d, n, teks, 17, "Laki-laki", st, llm=False)
    assert h["intent"] == "minta_rencana_menu" and "rencana" in h, h["jawaban"]


@pytest.mark.parametrize("teks", [
    "saya tidak suka ayam", "saya gasuka ayam", "aku ga suka ayam", "saya nggak suka ayam, bisa ganti menu?",
    "saya tidak suka ayam apakah bisa ganti menu", "gak doyan ayam", "aku alergi ayam", "ayam aku ga suka",
    "anak saya tidak mau makan ayam", "jangan pakai ayam ya", "saya gak suka ayam goreng", "ayamnya gak doyan"])
def test_tidak_suka_langsung_ganti_hanya_makanan_itu(sistem, teks):
    d, n = sistem
    st = layanan.baru_state()
    tombol.simpan(st, _menu_satu(d, "FP024"), (17, "Laki-laki"))
    sarapan = st["rencana"]["waktu"][0]["menu"]
    h = layanan.proses(d, n, teks, 17, "Laki-laki", st, llm=False)
    kode = [m["kode"] for m in st["rencana"]["menu"]]
    assert "FP024" not in kode and st["makanan"] == [] and "kartu" in h, h["jawaban"]
    assert st["rencana"]["waktu"][0]["menu"] == sarapan and "diganti" in h["jawaban"]
    assert not ganti.pilihan(d, d.ambil_akg(17, "Laki-laki"), "HP001", st["rencana"]["menu"], st["hindari"])["pilihan"] == []


@pytest.mark.parametrize("teks,hasil", [
    ("saya tidak suka ayam", ["ayam"]), ("aku alergi ikan sama telur", ["ikan", "telur"]), ("gak suka ikan kembung", ["ikan kembung"]),
    ("alergi kacang, telur dan susu", ["kacang", "telur", "susu"]), ("buatkan menu, saya tidak suka ayam", ["ayam"]),
    ("tanpa seafood dong", ["seafood"]), ("alergi makanan laut", ["makanan laut"]),
    ("saya tidak suka sama sekali ayam", ["ayam"]), ("aku ga terlalu suka bayam", ["bayam"]),
    ("saya tidak suka ayam dan juga ikan", ["ayam", "ikan"]), ("ayam saya tidak suka, ikan juga", ["ayam", "ikan"]),
    ("alergi ikan lele", ["ikan"])])
def test_kenali_pantangan(teks, hasil):
    assert pantang.urai(teks)["hindari"] == hasil


@pytest.mark.parametrize("teks", [
    "aku suka ayam", "tadi aku makan bubur tanpa ayam", "aku makan nasi dan ayam", "gantinya ayam apa?", "menu lain dong",
    "ayam tidak bisa diganti ya?", "jangan lupa buatkan menu",
    "tidak makan nasi dari pagi", "tadi pagi aku ga makan nasi", "pokoknya ga mau tahu, buatkan menu", "saya kurang suka ikan lele"])
def test_bukan_pantangan(teks):
    u = pantang.urai(teks)
    assert u is None or not u["hindari"]


def test_pantang_ayam_tidak_membuang_telur_dan_nama_khusus_tidak_melebar(sistem):
    d, _ = sistem
    assert menu._dihindari(d, "FP024", ["ayam"]) and not any(menu._dihindari(d, k, ["ayam"]) for k in ("HP001", "HR002"))
    assert menu._dihindari(d, "GR050", ["ikan kembung"]) and not menu._dihindari(d, "GR070", ["ikan kembung"])
    assert all(menu._dihindari(d, k, ["ikan"]) for k in ("GR070", "GR050", "GR068", "GP021"))


@pytest.mark.parametrize("pantangan", ["ayam", "ikan", "telur", "tempe", "tahu", "kacang", "susu", "nasi", "pisang", "bayam"])
def test_ganti_otomatis_tetap_bersih_dan_seimbang(sistem, pantangan):
    d, n = sistem
    for seed in range(6):
        st = layanan.baru_state()
        tombol.simpan(st, menu.rencana_harian(d, 15, "Perempuan", seed=seed), (15, "Perempuan"))
        layanan.proses(d, n, f"aku tidak suka {pantangan}", 15, "Perempuan", st, llm=False)
        r = st["rencana"]
        assert not [m for m in r["menu"] if menu._dihindari(d, m["kode"], st["hindari"])], r["menu"]
        assert r["persen_target"]["protein_g"] >= 80 and 75 <= r["persen_target"]["energi_kal"] <= 120, r["persen_target"]


def test_pantangan_disimpan_untuk_menu_berikutnya(sistem):
    d, n = sistem
    st = layanan.baru_state()
    h = layanan.proses(d, n, "aku tidak suka ayam", 15, "Perempuan", st, llm=False)
    assert h["intent"] == "pantangan" and st["makanan"] == []
    for _ in range(4):
        r = layanan.proses(d, n, "buatkan menu lagi", 15, "Perempuan", st, llm=False)
        assert all(m["kode"] != "FP024" for m in r["rencana"]["menu"])
        assert any("Tidak dipakai: ayam" in k for k in r["kartu"]["keterangan"])


def test_pantangan_mencocoki_kata_utuh_saja(sistem):
    d, _ = sistem
    kena = lambda h: {k for cs in menu.KANDIDAT.values() for k, *_ in cs if menu._dihindari(d, k, [h])}
    assert kena("ayam") == {"FP024"}
    assert kena("daging sapi") == kena("sapi") == {"FP046"}
    assert kena("telur ayam") == kena("telur")
    assert "FP024" not in kena("telur") and "JR006" in kena("susu sapi")
    assert kena("terong") and kena("pepes ikan") == {"GP021"} and len(kena("ubi")) == 1



@pytest.mark.parametrize("usia,gender", [(8, "Perempuan"), (14, "Laki-laki"), (15, "Perempuan"), (17, "Laki-laki"), (11, "Perempuan")])
def test_protein_menu_tidak_berlebihan(sistem, usia, gender):
    d, _ = sistem
    for seed in range(10):
        p = menu.rencana_harian(d, usia, gender, seed=seed)["persen_target"]
        assert 80 <= p["protein_g"] <= 120.5 and 75 <= p["energi_kal"] <= 120, (seed, p)


def test_porsi_pengganti_lauk_tidak_menambah_protein(sistem):
    d, _ = sistem
    lama = ganti._zat(d, "HP001", 50, False)
    for kode in ("FP024", "FP046", "GR070"):
        std, kotor = ganti.STANDAR[kode][1], ganti.STANDAR[kode][2]
        gram = ganti._porsi(d, kode, std, kotor, lama)
        z = ganti._zat(d, kode, gram, kotor)
        assert gram <= std and (z["protein_g"] <= lama["protein_g"] * 1.15 or gram <= std * 0.55), (kode, gram, z)


def test_catatan_bila_protein_masih_di_atas_batas(sistem):
    d, _ = sistem
    r = menu.rencana_harian(d, 15, "Perempuan", seed=1)
    assert "di atas 120%" not in penjelas.teks_rencana(r)
    r["persen_target"] = r["persen_target"] | {"protein_g": 140}
    assert "di atas 120%" in penjelas.teks_rencana(r)


def test_uji_intent_variasi(sistem):
    import json, pathlib
    _, n = sistem
    uji = json.loads((pathlib.Path(__file__).parent / "uji_intent_variasi.json").read_text(encoding="utf-8"))
    benar = sum(n.intent(g["pesan"]) == g["target_intent"] for g in uji)
    assert benar / len(uji) >= 0.9, f"{benar}/{len(uji)}"


@pytest.mark.parametrize("teks,makanan", [
    ("barusan gue makan soto ayam semangkok", ["soto ayam"]), ("tadi jajan cilok 10 biji", ["cilok"]),
    ("sarapanku cuma pisang sebiji", ["pisang"]), ("semalem makan mie rebus pake telur", ["mie rebus", "telur"]),
    ("hitungin dong nasi goreng satu piring", ["nasi goreng"]), ("kalo bakso semangkuk tuh berapa kalorinya", ["bakso"]),
    ("udah kenyang nih abis makan ayam bakar 2 potong", ["ayam bakar"]), ("gizi hari ini udah pas belum?", []),
    ("protein aku hari ini kurang gak?", [])])
def test_kata_santai_bukan_nama_makanan(sistem, teks, makanan):
    _, n = sistem
    assert [x["teks"] for x in n.parse_makanan(teks)] == makanan


def test_ganti_satu_makanan_hanya_waktu_makan_itu(sistem):
    """Sarapan dan makan siang boleh memakai masakan yang sama, tapi "Ganti" pada satu makanan hanya mengubah waktu itu."""
    d, n = sistem
    for _ in range(60):
        st = layanan.baru_state()
        layanan.proses(d, n, "buatkan menu", 12, "Perempuan", st, llm=False)
        if st["rencana"]["pola"] == "pagi_siang":
            break
    else:
        pytest.skip("pola pagi_siang tidak muncul")
    r = st["rencana"]
    isi = lambda x: [[m["kode"] for m in w["menu"]] for w in x["waktu"]]
    kode = r["waktu"][0]["menu"][0]["kode"]
    o = tombol.opsi(d, st, st["versi"], 0, kode)
    assert o["pilihan"] and "sarapan" in o["judul"] and "makan siang" not in o["judul"]
    tombol.terapkan(d, st, st["versi"], 0, kode, o["pilihan"][0]["kode"])
    baru = st["rencana"]
    assert isi(baru)[1] == isi(r)[1] and isi(baru)[0] != isi(r)[0] and baru["pola"] == "terpisah"
    assert menu.pola_dari("terpisah") == (0, 1, 2)


def _menu_siang_malam(sistem):
    d, n = sistem
    for _ in range(80):
        st = layanan.baru_state()
        layanan.proses(d, n, "buatkan menu", 12, "Perempuan", st, llm=False)
        if st["rencana"]["pola"] == "siang_malam":
            return d, n, st
    pytest.skip("pola siang_malam tidak muncul")


def test_tanya_pengganti_lewat_chat_satu_waktu_atau_dua_waktu(sistem):
    d, n, st = _menu_siang_malam(sistem)
    r = st["rencana"]
    pagi = {m["kode"] for m in r["waktu"][0]["menu"]}
    # makanan yang hanya ada di makan siang dan makan malam (tidak ikut muncul di sarapan)
    for m in r["waktu"][1]["menu"]:
        if m["kode"] in pagi:
            continue
        nama = m["nama"].lower()
        satu = layanan.proses(d, n, f"gantinya {nama} di makan malam apa?", 12, "Perempuan", st, llm=False)["jawaban"]
        if not satu.startswith(f"Pengganti {m['nama']} "):
            continue  # kata kunci memetakan ke makanan lain; coba makanan berikutnya
        assert "(makan malam)" in satu.split("\n")[0] and "juga ada di makan siang" in satu
        tanpa = layanan.proses(d, n, f"gantinya {nama} apa ya?", 12, "Perempuan", st, llm=False)["jawaban"]
        assert "(makan siang)" in tanpa.split("\n")[0] and "juga ada di makan malam" in tanpa
        dua = layanan.proses(d, n, f"gantinya {nama} di makan siang dan makan malam apa?", 12, "Perempuan", st, llm=False)["jawaban"]
        assert "(makan siang dan makan malam)" in dua.split("\n")[0] and "juga ada di" not in dua
        return
    pytest.skip("tidak ada makanan khusus siang-malam yang bisa diuji")


@pytest.mark.parametrize("pesan", ["cara pakainya gimana", "tolong kasih panduan"])
def test_cara_pakai_berisi_contoh_dan_dasar(sistem, pesan):
    d, n = sistem
    j = layanan.proses(d, n, pesan, None, None, layanan.baru_state(), llm=False)["jawaban"]
    assert "Cara pakai" in j and "buatkan menu" in j and "TKPI 2020" in j and "gantinya" in j


def test_makanan_asing_tidak_bertanya_tanpa_pilihan(sistem):
    d, n = sistem
    j = layanan.proses(d, n, "aku makan sushi", 16, "Perempuan", layanan.baru_state(), llm=False)["jawaban"]
    assert "belum ada datanya" in j and "yang mana" not in j


@pytest.mark.parametrize("pesan", ["ada tutorialnya?", "mana panduannya"])
def test_cara_pakai_dengan_akhiran_nya(sistem, pesan):
    d, n = sistem
    assert "Cara pakai" in layanan.proses(d, n, pesan, None, None, layanan.baru_state(), llm=False)["jawaban"]


@pytest.mark.parametrize("pesan", ["bisa apa saja kamu?", "kamu bisa apa", "fiturnya apa saja"])
def test_kemampuan_bukan_cara_pakai(sistem, pesan):
    d, n = sistem
    j = layanan.proses(d, n, pesan, None, None, layanan.baru_state(), llm=False)["jawaban"]
    assert "Yang bisa aku lakukan" in j and "Yang belum bisa" in j and "Cara pakai Cek Gizi" not in j
