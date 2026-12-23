import pytest

from app.main import app


def test_endpoint():
    c = app.test_client()
    assert c.get("/api/health").json["pangan"] > 1000
    r = c.post("/api/chat", json={"pesan": "aku makan 150 gram nasi putih", "usia": 14, "gender": "Laki-laki"})
    assert r.status_code == 200 and r.json["total"]["energi_kal"] > 200
    assert c.post("/api/chat", json={"pesan": ""}).status_code == 400
    assert c.post("/api/chat", json={"pesan": "x", "usia": "abc"}).status_code == 400
    assert c.get("/").status_code == 200


def test_tanpa_jumlah_tidak_error():
    for pesan in ("aku makan bayam", "aku makan dua potong tempe"):
        assert app.test_client().post("/api/chat", json={"pesan": pesan}).status_code == 200


def _menu_baru(c):
    return c.post("/api/chat", json={"pesan": "buatkan menu lagi", "usia": 17, "gender": "Perempuan"}).get_json()["kartu"]


def test_tombol_ganti_makanan():
    c = app.test_client()
    k = _menu_baru(c)
    w = k["waktu"][2]
    m = w["makanan"][0]
    dasar = {"versi": k["versi"], "waktu": 2, "kode": m["kode"]}
    o = c.post("/api/menu/opsi", json=dasar).get_json()
    assert o["pilihan"]
    pilih = o["pilihan"][0]["kode"]
    h = c.post("/api/menu/terapkan", json=dasar | {"pengganti": pilih}).get_json()
    isi = [x["kode"] for x in h["kartu"]["waktu"][2]["makanan"]]
    assert pilih in isi and m["kode"] not in isi and h["kartu"]["versi"] != k["versi"]
    lama = c.post("/api/menu/opsi", json=dasar)  # tombol pada kartu lama tidak berlaku lagi
    assert lama.status_code == 409


def test_tombol_ganti_satu_waktu_makan():
    c = app.test_client()
    k = _menu_baru(c)
    tombol = [w for w in k["waktu"] if w["tombol"]]
    assert 1 <= len(tombol) <= 2
    i = tombol[0]["indeks"]
    h = c.post("/api/menu/ganti-waktu", json={"versi": k["versi"], "waktu": i}).get_json()
    sebelum = [[(m["kode"], m["gram"]) for m in w["makanan"]] for w in k["waktu"]]
    sesudah = [[(m["kode"], m["gram"]) for m in w["makanan"]] for w in h["kartu"]["waktu"]]
    assert sebelum[i] != sesudah[i]
    for a in range(3):  # waktu makan yang tadinya sama tetap sama, yang lain tidak berubah
        sama = [x for x in sebelum[a] if x[0] != "JR006"] == [x for x in sebelum[i] if x[0] != "JR006"]
        if sama:
            assert [x for x in sesudah[a] if x[0] != "JR006"] == [x for x in sesudah[i] if x[0] != "JR006"]
        else:
            assert sesudah[a] == sebelum[a]


@pytest.mark.parametrize("body", [{}, {"versi": "x", "waktu": 0}, {"versi": None, "waktu": "0"}, {"waktu": 9}])
def test_tombol_menolak_permintaan_tidak_sah(body):
    c = app.test_client()
    for aksi in ("opsi", "terapkan", "ganti-waktu"):
        assert c.post(f"/api/menu/{aksi}", json=body).status_code == 409

