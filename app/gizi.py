"""Rumus perhitungan gizi (dokumen bagian 5). Fungsi murni, tanpa akses file/DB."""
import math

# zat TKPI -> nama kolom AKG
PETA_AKG = {"energi_kal": "kalori", "protein_g": "protein_g", "lemak_g": "lemak_g", "kh_g": "karbohidrat_g",
            "serat_g": "serat_g", "besi_mg": "zat_besi_mg", "kalsium_mg": "kalsium_mg", "vit_a": "vitamin_a_mcg"}
ZAT_NILAI = ["energi_kal", "protein_g", "lemak_g", "kh_g", "serat_g", "besi_mg", "kalsium_mg", "natrium_mg", "vit_a"]
VITA_DIV = 6  # RE = retinol + beta-karoten/6. Ganti 12 bila AKG Anda dalam RAE (cek lampiran Permenkes 28/2019).


def _ada(v):
    return v is not None and not (isinstance(v, float) and math.isnan(v))


USIA_MIN, USIA_MAX = 4, 18  # cakupan aplikasi: TK sampai SMA (data AKG tetap lengkap 1-80+)
PESAN_USIA = f"Cek Gizi saat ini untuk usia {USIA_MIN}-{USIA_MAX} tahun (TK sampai SMA)."


def kelompok_usia(usia: float) -> str:
    batas = [(3, "1-3"), (6, "4-6"), (9, "7-9"), (12, "10-12"), (15, "13-15"), (18, "16-18"),
             (29, "19-29"), (49, "30-49"), (64, "50-64"), (80, "65-80")]
    for mx, nama in batas:
        if usia <= mx:
            return nama
    return "80+"


# Persamaan EER anak dan remaja (3-18 th), kategori "low active", dari umur, berat, tinggi:
# EER = c0 + c_umur x umur + c_tinggi x tinggi(cm) + c_berat x berat(kg) + konstanta energi pertumbuhan (menurut umur).
# Rujukan: National Academies of Sciences, Engineering, and Medicine (2023). Dietary Reference Intakes for Energy.
# Washington, DC: The National Academies Press. doi:10.17226/26818 (tabel persamaan juga dimuat Health Canada).
_EER = {"L": (19.12, 3.68, 8.62, 20.28), "P": (-297.54, -22.25, 12.77, 14.73)}
_EER_KONSTANTA = {"L": ((9, 15.0), (14, 25.0), (999, 20.0)), "P": ((9, 15.0), (14, 30.0), (999, 20.0))}


def _eer(bb: float, tb: float, usia: float, laki: bool) -> float:
    """Perkiraan kebutuhan energi (kkal/hari) dari umur, berat, tinggi. Dipakai hanya sebagai PERBANDINGAN antara
    orang yang diinput dengan orang acuan di tabel AKG, bukan sebagai angka kebutuhan itu sendiri."""
    k = "L" if laki else "P"
    c0, cu, ct, cb = _EER[k]
    tambah = next(v for batas, v in _EER_KONSTANTA[k] if usia < batas)
    return c0 + cu * usia + ct * tb + cb * bb + tambah


def sesuaikan_akg(akg: dict, usia: float, gender: str, bb: float, tb: float) -> dict:
    """AKG di Permenkes 28/2019 berlaku untuk orang acuan (BB dan TB tertentu per kelompok umur).
    Energi, lemak, karbohidrat, serat diskalakan dengan rasio EER DRI 2023 (orang input / orang acuan; memakai umur, berat, tinggi); protein dengan rasio berat.
    Zat besi, kalsium, vitamin A tidak diubah (di tabel tidak bergantung berat badan)."""
    laki = str(gender).lower().startswith("l")
    fe = _eer(bb, tb, usia, laki) / _eer(akg["berat_badan_kg"], akg["tinggi_badan_cm"], usia, laki)
    fp = bb / akg["berat_badan_kg"]
    out = dict(akg)
    for k in ("kalori", "lemak_g", "karbohidrat_g", "serat_g"):
        out[k] = round(akg[k] * fe, 1)
    out["protein_g"] = round(akg["protein_g"] * fp, 1)
    out |= {"bb_input": bb, "tb_input": tb, "faktor_energi": round(fe, 3), "faktor_protein": round(fp, 3), "disesuaikan": True}
    return out


def berat_dimakan(berat_g: float, bdd_pct: float, kotor: bool) -> float:
    """w_dimakan = w x BDD/100 hanya bila berat adalah berat kotor."""
    return berat_g * (bdd_pct / 100.0) if kotor else berat_g


def vit_a(retinol, b_kar):
    if not _ada(retinol) and not _ada(b_kar):
        return None
    return (retinol if _ada(retinol) else 0.0) + (b_kar if _ada(b_kar) else 0.0) / VITA_DIV


def gizi_bahan(row: dict, berat_g: float, kotor: bool = False) -> dict:
    """Z_x = N_x,100/100 x w_dimakan. Nilai kosong tetap None (bukan 0)."""
    w = berat_dimakan(berat_g, row.get("bdd_pct", 100.0), kotor)
    out = {"berat_dimakan_g": round(w, 1)}
    nilai = {z: row.get(z) for z in ZAT_NILAI if z != "vit_a"}
    nilai["vit_a"] = vit_a(row.get("retinol_mcg"), row.get("b_kar_mcg"))
    for z, n in nilai.items():
        out[z] = round(n * w / 100.0, 3) if _ada(n) else None
    return out


def jumlahkan(daftar: list) -> dict:
    """Total + jumlah bahan yang datanya kosong per zat ('total minimal' bila >0)."""
    total, kosong = {}, {}
    for z in ZAT_NILAI:
        ada = [d[z] for d in daftar if d.get(z) is not None]
        total[z] = round(sum(ada), 2)
        kosong[z] = len(daftar) - len(ada)
    return {"total": total, "bahan_tanpa_data": kosong}


def energi_atwater(p, l, kh) -> float:
    return 4 * p + 9 * l + 4 * kh


def persen_energi(p, l, kh) -> dict:
    e = energi_atwater(p, l, kh)
    if e <= 0:
        return {"protein": 0.0, "lemak": 0.0, "kh": 0.0}
    return {"protein": round(4 * p / e * 100, 1), "lemak": round(9 * l / e * 100, 1), "kh": round(4 * kh / e * 100, 1)}


def persen_target(total: dict, akg: dict, fraksi: float = 1.0) -> dict:
    """%Target = Z / (f x AKG) x 100. fraksi=1 -> %AKG harian."""
    out = {}
    for z, k in PETA_AKG.items():
        t = akg.get(k)
        if _ada(t) and t > 0 and _ada(total.get(z)):
            out[z] = round(total[z] / (fraksi * t) * 100, 1)
    return out


def nar_mar(persen: dict, zat=None) -> dict:
    """NAR_x = min(%/100, 1); MAR = rata-rata NAR."""
    zat = zat or list(persen)
    nar = {z: round(min(persen[z] / 100.0, 1.0), 3) for z in zat if z in persen}
    mar = round(sum(nar.values()) / len(nar), 3) if nar else 0.0
    return {"nar": nar, "mar": mar}


def status(pct: float) -> str:
    """Terhadap kebutuhan harian. Batas 80-120% adalah usulan awal: perlu disetujui ahli gizi."""
    if pct < 80:
        return "belum terpenuhi"
    if pct <= 120:
        return "terpenuhi"
    return "melebihi"


def hasil_ke_energi_cek(total: dict) -> dict:
    """Bandingkan energi tercatat vs Atwater dari total makro (cek konsistensi)."""
    a = energi_atwater(total["protein_g"], total["lemak_g"], total["kh_g"])
    e = total["energi_kal"]
    return {"energi_atwater": round(a, 1), "selisih_persen": round(abs(e - a) / e * 100, 1) if e else 0.0}
