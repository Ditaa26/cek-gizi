"""Semua kelompok umur x jenis kelamin (22 kombinasi) dan ingatan jumlah setelah pertanyaan satuan."""
import pytest
from app import gizi, layanan, menu
from app.db import muat
from app.nlu import NLU

# AKG Permenkes No. 28 Tahun 2019 (ditulis ulang dari buku, terpisah dari data/raw/akg.csv): energi, protein, zat besi, kalsium, vit A
AKG_BUKU = {
    ("1-3", "Laki-laki"): (1350, 20, 7, 650, 400), ("1-3", "Perempuan"): (1350, 20, 7, 650, 400),
    ("4-6", "Laki-laki"): (1400, 25, 10, 1000, 450), ("4-6", "Perempuan"): (1400, 25, 10, 1000, 450),
    ("7-9", "Laki-laki"): (1650, 40, 10, 1000, 500), ("7-9", "Perempuan"): (1650, 40, 10, 1000, 500),
    ("10-12", "Laki-laki"): (2000, 50, 8, 1200, 600), ("10-12", "Perempuan"): (1900, 55, 8, 1200, 600),
    ("13-15", "Laki-laki"): (2400, 70, 11, 1200, 600), ("13-15", "Perempuan"): (2050, 65, 15, 1200, 600),
    ("16-18", "Laki-laki"): (2650, 75, 11, 1200, 700), ("16-18", "Perempuan"): (2100, 65, 15, 1200, 600),
    ("19-29", "Laki-laki"): (2650, 65, 9, 1000, 650), ("19-29", "Perempuan"): (2250, 60, 18, 1000, 600),
    ("30-49", "Laki-laki"): (2550, 65, 9, 1000, 650), ("30-49", "Perempuan"): (2150, 60, 18, 1000, 600),
    ("50-64", "Laki-laki"): (2150, 65, 9, 1200, 650), ("50-64", "Perempuan"): (1800, 60, 8, 1200, 600),
    ("65-80", "Laki-laki"): (1800, 64, 9, 1200, 650), ("65-80", "Perempuan"): (1550, 58, 8, 1200, 600),
    ("80+", "Laki-laki"): (1600, 64, 9, 1200, 650), ("80+", "Perempuan"): (1400, 58, 8, 1200, 600),
}
UMUR_WAKIL = {"1-3": 2, "4-6": 5, "7-9": 8, "10-12": 11, "13-15": 14, "16-18": 17, "19-29": 25, "30-49": 40, "50-64": 55, "65-80": 70, "80+": 90}
KOMBINASI = sorted(AKG_BUKU)  # data AKG: semua kelompok
APP = [k for k in KOMBINASI if k[0] in ("4-6", "7-9", "10-12", "13-15", "16-18")]  # cakupan aplikasi 4-18 tahun


@pytest.fixture(scope="module")
def sistem():
    d = muat()
    return d, NLU(d)


@pytest.mark.parametrize("usia,harap", [(1, "1-3"), (3, "1-3"), (4, "4-6"), (6, "4-6"), (7, "7-9"), (9, "7-9"), (10, "10-12"), (12, "10-12"),
                                        (13, "13-15"), (15, "13-15"), (16, "16-18"), (18, "16-18"), (19, "19-29"), (29, "19-29"),
                                        (30, "30-49"), (49, "30-49"), (50, "50-64"), (64, "50-64"), (65, "65-80"), (80, "65-80"), (81, "80+"), (100, "80+")])
def test_batas_kelompok_umur(usia, harap):
    assert gizi.kelompok_usia(usia) == harap


@pytest.mark.parametrize("kel,gender", KOMBINASI)
def test_akg_sesuai_buku(sistem, kel, gender):
    d, _ = sistem
    a = d.ambil_akg(UMUR_WAKIL[kel], gender)
    assert a["kelompok_usia"] == kel and a["gender"] == gender
    assert (a["kalori"], a["protein_g"], a["zat_besi_mg"], a["kalsium_mg"], a["vitamin_a_mcg"]) == AKG_BUKU[(kel, gender)]


@pytest.mark.parametrize("kel,gender", APP)
def test_cek_makanan_dibandingkan_dengan_kebutuhan_kelompoknya(sistem, kel, gender):
    d, n = sistem
    r = layanan.proses(d, n, "aku makan 1 piring nasi putih dan 1 butir telur", UMUR_WAKIL[kel], gender, layanan.baru_state(), llm=False)
    akg = AKG_BUKU[(kel, gender)]
    assert r["kebutuhan"]["energi_kal"] == akg[0]
    assert r["persen_target"]["energi_kal"] == pytest.approx(r["total"]["energi_kal"] / akg[0] * 100, abs=0.2)
    assert r["persen_target"]["protein_g"] == pytest.approx(r["total"]["protein_g"] / akg[1] * 100, abs=0.2)
    assert kel in r["jawaban"] or kel.replace("-", "–") in r["jawaban"]


@pytest.mark.parametrize("kel,gender", APP)
def test_menu_tiap_kelompok_masuk_akal(sistem, kel, gender):
    d, _ = sistem
    for seed in range(8):
        r = menu.rencana_harian(d, UMUR_WAKIL[kel], gender, [], seed=seed)
        p = r["persen_target"]
        assert 75 <= p["energi_kal"] <= 125, (kel, gender, seed, p["energi_kal"])
        assert len(r["waktu"]) == 3 and all(w["makanan"] if "makanan" in w else True for w in r["waktu"])


def test_jumlah_diingat_setelah_ditanya_satuan(sistem):
    d, n = sistem
    s = layanan.baru_state()
    r1 = layanan.proses(d, n, "sarapan 2 tempe goreng", 15, "Perempuan", s, llm=False)
    assert "Berapa gram" in r1["jawaban"] and not s["makanan"]
    r2 = layanan.proses(d, n, "potong", 15, "Perempuan", s, llm=False)
    assert [m["gram"] for m in r2["makanan"]] == [50.0]
    r3 = layanan.proses(d, n, "sarapan 2 tempe goreng", 15, "Perempuan", layanan.baru_state(), llm=False)
    s = layanan.baru_state()
    layanan.proses(d, n, "sarapan 2 tempe goreng", 15, "Perempuan", s, llm=False)
    r4 = layanan.proses(d, n, "100 gram", 15, "Perempuan", s, llm=False)
    assert [m["gram"] for m in r4["makanan"]] == [100.0]


def test_jumlah_diingat_setelah_pilih_makanan_yang_mirip(sistem):
    d, n = sistem
    s = layanan.baru_state()
    layanan.proses(d, n, "makan bakso 5 mangkok", 15, "Perempuan", s, llm=False)
    r = layanan.proses(d, n, "mie bakso", 15, "Perempuan", s, llm=False)
    assert [m["gram"] for m in r["makanan"]] == [1000.0]


def test_jumlah_lama_tidak_menempel_ke_pesan_lain(sistem):
    d, n = sistem
    s = layanan.baru_state()
    layanan.proses(d, n, "makan bakso 5 mangkok", 15, "Perempuan", s, llm=False)
    r = layanan.proses(d, n, "makan nasi", 15, "Perempuan", s, llm=False)
    assert [m["gram"] for m in r["makanan"]] == [150.0]
    s = layanan.baru_state()
    layanan.proses(d, n, "sarapan 2 tempe goreng", 15, "Perempuan", s, llm=False)
    layanan.proses(d, n, "nasi 1 piring", 15, "Perempuan", s, llm=False)
    r = layanan.proses(d, n, "potong", 15, "Perempuan", s, llm=False)
    assert [m["gram"] for m in r["makanan"]] == [150.0]


# ---------- berat dan tinggi badan ----------
def test_tanpa_berat_tinggi_memakai_acuan_buku(sistem):
    d, _ = sistem
    a = d.ambil_akg(14, "Perempuan")
    assert a["kalori"] == 2050 and a["protein_g"] == 65 and not a.get("disesuaikan")


def test_berat_tinggi_sama_dengan_acuan_tidak_mengubah_kebutuhan(sistem):
    d, _ = sistem
    a = d.ambil_akg(14, "Perempuan", 48, 156)
    assert a["faktor_energi"] == pytest.approx(1.0) and a["kalori"] == pytest.approx(2050, abs=0.1) and a["protein_g"] == pytest.approx(65, abs=0.1)


def test_lebih_besar_butuh_lebih_banyak_tetapi_mineral_tetap(sistem):
    d, _ = sistem
    dasar, besar, kecil = d.ambil_akg(14, "Perempuan"), d.ambil_akg(14, "Perempuan", 60, 165), d.ambil_akg(14, "Perempuan", 40, 150)
    assert kecil["kalori"] < dasar["kalori"] < besar["kalori"] and kecil["protein_g"] < dasar["protein_g"] < besar["protein_g"]
    for z in ("zat_besi_mg", "kalsium_mg", "vitamin_a_mcg"):
        assert besar[z] == dasar[z] == kecil[z]
    assert besar["protein_g"] == pytest.approx(65 * 60 / 48, abs=0.1)


@pytest.mark.parametrize("kel,gender", KOMBINASI)
def test_ukuran_acuan_tiap_kelompok_tidak_mengubah_apa_pun(sistem, kel, gender):
    d, _ = sistem
    dasar = d.ambil_akg(UMUR_WAKIL[kel], gender)
    a = d.ambil_akg(UMUR_WAKIL[kel], gender, dasar["berat_badan_kg"], dasar["tinggi_badan_cm"])
    assert a["kalori"] == pytest.approx(dasar["kalori"], abs=0.1) and a["protein_g"] == pytest.approx(dasar["protein_g"], abs=0.1)


def test_persen_memakai_kebutuhan_yang_disesuaikan(sistem):
    d, n = sistem
    r = layanan.proses(d, n, "aku makan 1 piring nasi putih", 15, "Perempuan", layanan.baru_state(), llm=False, bb=60, tb=165)
    akg = d.ambil_akg(15, "Perempuan", 60, 165)
    assert r["kebutuhan"]["energi_kal"] == akg["kalori"]
    assert r["persen_target"]["energi_kal"] == pytest.approx(r["total"]["energi_kal"] / akg["kalori"] * 100, abs=0.2)
    assert "disesuaikan dengan berat 60 kg dan tinggi 165 cm" in r["jawaban"]


def test_menu_dan_tombol_ganti_dengan_berat_tinggi(sistem):
    from app import tombol
    d, n = sistem
    s = layanan.baru_state()
    r = layanan.proses(d, n, "buatkan menu", 15, "Perempuan", s, llm=False, bb=60, tb=165)
    akg = d.ambil_akg(15, "Perempuan", 60, 165)
    assert 75 <= r["rencana"]["persen_target"]["energi_kal"] <= 125
    assert s["profil_menu"] == (15, "Perempuan", 60, 165)
    k = tombol.ganti_waktu(d, s, s["versi"], 0)
    assert "kartu" in k and "disesuaikan dengan berat 60 kg dan tinggi 165 cm" in " ".join(k["kartu"]["keterangan"])
    # menu lama tidak dipakai bila berat/tinggi berubah
    r2 = layanan.proses(d, n, "gantinya nasi apa?", 15, "Perempuan", s, llm=False, bb=45, tb=155)
    assert r2["jawaban"].startswith("Pengganti")  # tanpa menu yang cocok dengan profil baru: jawaban umum, tidak error


def test_api_berat_tinggi_divalidasi():
    from app.main import app
    c = app.test_client()
    def kirim(**kw):
        return c.post("/api/chat", json={"pesan": "makan nasi", "usia": "15", "gender": "Perempuan", **kw})
    assert kirim(bb="60").status_code == 400
    assert kirim(tb="165").status_code == 400
    assert kirim(bb="abc", tb="165").status_code == 400
    assert kirim(bb="1", tb="165").status_code == 400
    assert kirim(bb="60", tb="900").status_code == 400
    ok = kirim(bb="60,5", tb="165")
    assert ok.status_code == 200 and ok.get_json()["kebutuhan"]["energi_kal"] > 2050
    assert kirim().status_code == 200


def test_di_luar_cakupan_umur_ditolak(sistem):
    from app.main import app
    c = app.test_client()
    for u in ("3", "19", "70", "0"):
        r = c.post("/api/chat", json={"pesan": "makan nasi", "usia": u, "gender": "Perempuan"})
        assert r.status_code == 400 and "4-18" in r.get_json()["error"]
    for u in ("4", "18"):
        assert c.post("/api/chat", json={"pesan": "makan nasi", "usia": u, "gender": "Perempuan"}).status_code == 200
    d, n = sistem
    r = layanan.proses(d, n, "aku makan nasi", 30, "Laki-laki", layanan.baru_state(), llm=False)
    assert "4-18" in r["jawaban"] and not r.get("total")


@pytest.mark.parametrize("tanya,kata", [("apakah protein juga penting?", "protein"), ("kenapa protein penting", "protein"),
                                        ("apa itu karbohidrat", "karbohidrat"), ("lemak penting ga sih", "lemak")])
def test_pertanyaan_fungsi_zat_gizi_dijawab(sistem, tanya, kata):
    d, n = sistem
    j = layanan.proses(d, n, tanya, 15, "Perempuan", layanan.baru_state(), llm=False)["jawaban"]
    assert kata in j.lower() and "Aku bisa (1)" not in j


def test_tombol_ganti_susu_menjelaskan_penggantinya_lauk(sistem):
    from app import tombol
    d, n = sistem
    for _ in range(10):
        s = layanan.baru_state()
        layanan.proses(d, n, "buatkan menu", 15, "Perempuan", s, llm=False)
        i = next((i for i, w in enumerate(s["rencana"]["waktu"]) if any(m["kode"] == "JR006" for m in w["menu"])), None)
        if i is not None:
            break
    assert i is not None
    o = tombol.opsi(d, s, s["versi"], i, "JR006")
    assert "belum ada minuman pengganti" in o["judul"]


@pytest.mark.parametrize("tanya,topik", [("apakah vitamin b penting?", "Vitamin B"), ("kenapa butuh vitamin b12", "Vitamin B"), ("vitamin d itu apa", "Vitamin D"),
                                         ("zink penting ga", "Zink"), ("apa itu yodium", "Yodium"), ("kolesterol bahaya ga", "Kolesterol"),
                                         ("telur bagus ga buat sarapan", "Telur")])
def test_topik_pengetahuan_baru_dan_gaya_bagus_ga(sistem, tanya, topik):
    d, n = sistem
    s = layanan.baru_state()
    r = layanan.proses(d, n, tanya, 15, "Perempuan", s, llm=False)
    assert topik in r["jawaban"] and r["intent"] == "bantuan" and not s.get("rencana") and not s["makanan"]


def test_pertanyaan_pengetahuan_tidak_menelan_permintaan_menu_atau_cerita(sistem):
    d, n = sistem
    r = layanan.proses(d, n, "buatkan menu sarapan yang bagus", 15, "Perempuan", layanan.baru_state(), llm=False)
    assert "rencana" in r
    r = layanan.proses(d, n, "tadi aku makan telur, bagus ga?", 15, "Perempuan", layanan.baru_state(), llm=False)
    assert r.get("total")


def test_eer_dri_nilai_tangan(sistem):
    """Perempuan 14 th (band 14-<19, konstanta 20), low active: -297,54 - 22,25 U + 12,77 TB + 14,73 BB + k."""
    d, _ = sistem
    eer = lambda bb, tb, u=14, k=20: -297.54 - 22.25 * u + 12.77 * tb + 14.73 * bb + k
    a = d.ambil_akg(14, "Perempuan", 60, 165)
    assert a["faktor_energi"] == pytest.approx(eer(60, 165) / eer(48, 156), abs=0.001)
    assert a["kalori"] == pytest.approx(2050 * eer(60, 165) / eer(48, 156), abs=0.2)
    assert d.ambil_akg(14, "Perempuan", 60, 175)["kalori"] > a["kalori"]  # tinggi badan berpengaruh
    l = d.ambil_akg(8, "Laki-laki", 30, 130)  # 4-<9: konstanta 15
    ref = d.ambil_akg(8, "Laki-laki")
    e = lambda bb, tb: 19.12 + 3.68 * 8 + 8.62 * tb + 20.28 * bb + 15
    assert l["faktor_energi"] == pytest.approx(e(30, 130) / e(ref["berat_badan_kg"], ref["tinggi_badan_cm"]), abs=0.001)


def test_sapaan_dijawab_walau_umur_di_luar_rentang():
    from app.main import app
    klien = app.test_client()
    r = klien.post("/api/chat", json={"pesan": "halo", "usia": 3, "gender": "Perempuan"})
    assert r.status_code == 200 and "usia 4-18" not in r.get_json()["jawaban"]
    assert klien.post("/api/chat", json={"pesan": "tadi aku makan nasi", "usia": 3, "gender": "Perempuan"}).status_code == 400


def test_jumlah_di_tengah_dua_makanan_dipisah(sistem):
    _, n = sistem
    hasil = [(x["teks"], x["jumlah"], x["satuan"]) for x in n.parse_makanan("sarapan nasi goreng 2 potong tempe")]
    assert hasil == [("nasi goreng", None, None), ("tempe", 2.0, "potong")]
    assert [x["teks"] for x in n.parse_makanan("nasi 1 piring putih")] == ["nasi putih"]


def test_porsi_karbohidrat_menu_dibatasi(sistem):
    d, _ = sistem
    from app import menu
    for usia, g in ((8, "Laki-laki"), (15, "Perempuan"), (17, "Laki-laki")):
        for seed in range(15):
            r = menu.rencana_harian(d, usia, g, seed=seed)
            for w in r["waktu"]:
                for m in w["menu"]:
                    if m["kode"] in menu.NASI:
                        assert m["gram"] <= 300
                    elif m["kode"] in {k for k, _, _ in menu.KANDIDAT["karbohidrat"]}:
                        assert m["gram"] <= 250


@pytest.mark.parametrize("tanya,topik", [("vitamin e itu apa", "Vitamin E"), ("vitamin k penting ga", "Vitamin K"), ("magnesium buat apa, penting ga", "Magnesium"),
                                         ("kalium apa itu", "Kalium"), ("apa itu vitamin", "Gambaran Umum"), ("mineral apa saja yang dibutuhkan tubuh", "Gambaran Umum"),
                                         ("apa itu vitamin c", "Vitamin C"), ("apa itu vitamin d", "Vitamin D")])
def test_topik_vitamin_mineral_baru_dan_umum_tidak_mencuri(sistem, tanya, topik):
    d, n = sistem
    r = layanan.proses(d, n, tanya, 15, "Perempuan", layanan.baru_state(), llm=False)
    assert topik in r["jawaban"] and r["intent"] == "bantuan"


def test_topik_belum_ada_dijawab_ramah_dengan_daftar_topik(sistem):
    d, n = sistem
    r = layanan.proses(d, n, "selenium itu apa", 15, "Perempuan", layanan.baru_state(), llm=False)
    assert "belum punya penjelasan" in r["jawaban"] and "zat besi" in r["jawaban"] and "Aku bisa (1)" not in r["jawaban"]
