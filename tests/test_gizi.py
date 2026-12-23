import math
import pytest
from app import gizi
from app.db import muat
from app.satuan import ke_gram


def test_contoh_dokumen_5_11():
    d = muat()
    menu = [("AP001", 150, False), ("FP024", 50, False), ("DP002", 50, False), ("ER074", 100, True)]
    hasil = [gizi.gizi_bahan(d.baris(k), w, kotor) for k, w, kotor in menu]
    tot = gizi.jumlahkan(hasil)["total"]
    assert tot["energi_kal"] == pytest.approx(500.0, abs=0.1)
    assert tot["protein_g"] == pytest.approx(24.55, abs=0.05)
    assert tot["kalsium_mg"] == pytest.approx(185.5, abs=0.1)
    akg = d.ambil_akg(14, "Laki-laki")
    p = gizi.persen_target(tot, akg, fraksi=1 / 3)
    assert p["energi_kal"] == pytest.approx(62.5, abs=0.1)
    assert p["protein_g"] == pytest.approx(105.2, abs=0.1)
    assert gizi.hasil_ke_energi_cek(tot)["selisih_persen"] < 5


def test_bdd_hanya_bila_kotor():
    row = {"bdd_pct": 75.0, "energi_kal": 108.0}
    assert gizi.gizi_bahan(row, 100, kotor=True)["energi_kal"] == pytest.approx(81.0)
    assert gizi.gizi_bahan(row, 100, kotor=False)["energi_kal"] == pytest.approx(108.0)


def test_kosong_bukan_nol():
    r = gizi.gizi_bahan({"bdd_pct": 100.0, "energi_kal": 100.0, "besi_mg": None}, 100)
    assert r["besi_mg"] is None
    j = gizi.jumlahkan([r, gizi.gizi_bahan({"bdd_pct": 100, "energi_kal": 50, "besi_mg": 2.0}, 100)])
    assert j["bahan_tanpa_data"]["besi_mg"] == 1 and j["total"]["besi_mg"] == 2.0


def test_atwater_dan_nar():
    assert gizi.energi_atwater(10, 5, 20) == 165
    assert gizi.nar_mar({"a": 150, "b": 50})["mar"] == pytest.approx(0.75)
    assert gizi.status(70) == "belum terpenuhi" and gizi.status(100) == "terpenuhi" and gizi.status(130) == "melebihi"


def test_kelompok_usia():
    assert gizi.kelompok_usia(14) == "13-15" and gizi.kelompok_usia(7) == "7-9" and gizi.kelompok_usia(70) == "65-80" and gizi.kelompok_usia(90) == "80+"


def test_satuan():
    d = muat()
    assert ke_gram(2, "kg", "ayam", "4.6", d)["gram"] == 2000
    r = ke_gram(1, "piring", "nasi", "4.1", d)
    assert r["g_min"] <= r["gram"] <= r["g_maks"]
    assert ke_gram(1, None, "nasi", "4.1", d)["gram"] is None


@pytest.mark.parametrize("kode,gram", [("AP001", 150), ("CP076", 50), ("CP062", 80), ("ER074", 100), ("DP002", 100), ("JR006", 200)])
def test_porsi_standar_per_jenis(kode, gram):
    d = muat()
    b = d.baris(kode)
    r = ke_gram(1, "porsi", b["nama"], b["kelompok"], d)
    assert r["gram"] == gram and "perkiraan" in r["dasar"] and "estimasi" in r["dasar"]
