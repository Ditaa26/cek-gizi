"""Aksi tombol pada kartu menu: lihat pengganti, terapkan, dan ganti menu satu waktu makan."""
import secrets
from app import ganti, gizi, menu, penjelas


class MenuTidakAktif(Exception):
    pass


def simpan(state: dict, rencana: dict, profil: tuple):
    rencana.setdefault("acuan", rencana["persen_target"])  # patokan seimbang supaya tidak turun sedikit demi sedikit
    state["rencana"], state["profil_menu"], state["versi"] = rencana, profil, secrets.token_hex(4)
    state["menu_terakhir"] = [m["kode"] for m in rencana["menu"]]


def _bersama(rencana, indeks) -> list:
    """Indeks waktu makan yang memakai masakan yang sama dengan `indeks`."""
    pola = menu.pola_dari(rencana["pola"])
    return [i for i in range(len(pola)) if pola[i] == pola[indeks]]


def _nama_waktu(rencana, daftar) -> str:
    return "seharian" if len(daftar) == 3 else " & ".join(rencana["waktu"][i]["waktu"].lower() for i in daftar)


def kartu(data, state: dict) -> dict:
    r, (usia, gender, *tubuh) = state["rencana"], state["profil_menu"]
    waktu = []
    for i, w in enumerate(r["waktu"]):
        grup = _bersama(r, i)
        waktu.append({"indeks": i, "waktu": w["waktu"],
                      "tombol": f"Ganti menu {_nama_waktu(r, grup)}" if i == grup[-1] else None,
                      "makanan": [{"kode": m["kode"], "nama": m["nama"], "gram": m["gram"]} for m in w["menu"]]})
    keterangan = penjelas.teks_rencana(r).split("\n")[1 + len(r["waktu"]):]
    catatan = penjelas.catatan_patokan(usia, gender, data.ambil_akg(*state["profil_menu"])["kelompok_usia"], data.ambil_akg(*state["profil_menu"]))
    if state.get("hindari"):
        keterangan.append(f"Tidak dipakai: {', '.join(state['hindari'])}. Klik \"Mulai hari baru\" untuk menghapusnya.")
    return {"versi": state["versi"], "waktu": waktu,
            "keterangan": keterangan + [catatan + " Pembagian per waktu makan (sekitar sepertiga kebutuhan harian) hanya perkiraan."]}


def _periksa(state, versi, indeks):
    r = state.get("rencana")
    if not r or state.get("versi") != versi or indeks not in range(len(r["waktu"])):
        raise MenuTidakAktif
    return r


def _opsi(data, state, versi, indeks, kode):
    r = _periksa(state, versi, indeks)
    if all(m["kode"] != kode for m in r["waktu"][indeks]["menu"]):
        raise MenuTidakAktif
    grup = [indeks]  # tombol "Ganti" pada satu makanan hanya mengubah waktu makan itu saja
    nomor = [i for i, w in enumerate(r["waktu"]) for _ in w["menu"]]  # waktu makan tiap baris menu
    kena = {j for j, m in enumerate(r["menu"]) if m["kode"] == kode and nomor[j] in grup}
    akg = data.ambil_akg(*state["profil_menu"])
    hasil = ganti.pilihan(data, akg, kode, r["menu"], state["hindari"], kena=kena, acuan=r.get("acuan"))
    return r, grup, akg, hasil


def opsi(data, state, versi, indeks, kode) -> dict:
    r, grup, _, hasil = _opsi(data, state, versi, indeks, kode)
    daftar = []
    for o in hasil["pilihan"]:
        teks = f"{o['nama']} {o['gram']} g"
        if o["tambahan"]:
            teks += " + " + ", ".join(f"{t['nama']} {t['gram']} g" for t in o["tambahan"])
        teks += f" · sehari {o['energi']:.0f} kkal ({o['persen_energi']:.0f}%), protein {o['persen_protein']:.0f}%"
        if not o["seimbang"]:
            teks += " · kurang seimbang"
        daftar.append({"kode": o["kode"], "teks": teks})
    judul = f"Pengganti {hasil['nama']} untuk {_nama_waktu(r, grup)}:" if daftar else "Belum ada pengganti yang sesuai pantanganmu."
    if daftar and ganti.PERAN.get(kode) == "susu":
        judul += " (belum ada minuman pengganti di daftar; ini lauk yang paling mendekati, kalsiumnya tidak sebanyak susu)"
    return {"judul": judul, "pilihan": daftar}


def terapkan(data, state, versi, indeks, kode, pengganti) -> dict:
    r, grup, akg, hasil = _opsi(data, state, versi, indeks, kode)
    o = next((o for o in hasil["pilihan"] if o["kode"] == pengganti), None)
    if o is None:
        raise MenuTidakAktif
    baru = pasang(data, akg, r, grup, kode, o)
    if len(_bersama(r, indeks)) > 1:  # waktu makan ini tadinya kembar dengan yang lain, sekarang berbeda
        baru = baru | {"pola": "terpisah"}
    simpan(state, baru, state["profil_menu"])
    pesan = f"{hasil['nama']} diganti {o['nama']} {o['gram']} g untuk {_nama_waktu(r, grup)}."
    return {"jawaban": pesan, "kartu": kartu(data, state)}


def pasang(data, akg, r, grup, kode, o) -> dict:
    """Rencana baru: `kode` di waktu makan `grup` diganti pilihan `o` (beserta tambahannya)."""
    item = lambda k, gram: {"kode": k, "nama": menu.NAMA_SAJI[k], "gram": gram, "kotor": ganti.STANDAR[k][2]}
    waktu = []
    for i, w in enumerate(r["waktu"]):
        isi = [item(o["kode"], o["gram"]) if i in grup and m["kode"] == kode else m for m in w["menu"]]
        if i == grup[0]:
            isi = isi + [item(t["kode"], t["gram"]) for t in o["tambahan"]]
        waktu.append({"waktu": w["waktu"], "menu": isi})
    return menu.susun_ulang(data, akg, r, waktu)


def ganti_waktu(data, state, versi, indeks) -> dict:
    r = _periksa(state, versi, indeks)
    usia, gender, *tubuh = state["profil_menu"]
    baru = menu.ganti_masakan(data, usia, gender, r, indeks, state["hindari"], bb=(tubuh or [None])[0], tb=(tubuh + [None, None])[1])
    simpan(state, baru, state["profil_menu"])
    pesan = f"Menu {_nama_waktu(r, _bersama(r, indeks))} sudah diganti."
    ps = baru["persen_target"]
    if not (80 <= ps["energi_kal"] <= 120 and ps["protein_g"] >= 80):
        pesan += " Perhatian: energi atau protein sehari belum di rentang seimbang, coba ganti sekali lagi."
    return {"jawaban": pesan, "kartu": kartu(data, state)}
