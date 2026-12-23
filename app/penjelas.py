"""Menyusun kalimat penjelasan dari angka yang SUDAH dihitung gizi.py.

Teks templat selalu tersedia. Ollama (opsional) hanya merapikan bahasa; balasannya ditolak bila memuat
angka yang tidak ada di hasil hitung, sehingga LLM tidak bisa mengarang atau mengubah nilai.
"""
import os
import re

import requests

NAMA = {"energi_kal": "energi (kkal)", "protein_g": "protein (g)", "lemak_g": "lemak (g)", "kh_g": "karbohidrat (g)",
        "serat_g": "serat (g)", "besi_mg": "zat besi (mg)", "kalsium_mg": "kalsium (mg)", "vit_a": "vitamin A (mcg)"}


SATUAN = {z: n[n.index("(") + 1:-1] for z, n in NAMA.items()}


def _nama(z):
    return NAMA[z].split(" (")[0]


def teks_cek(h: dict) -> str:
    t, p = h["total"], h.get("persen_target") or {}
    baris = [f"Hari ini totalnya {t['energi_kal']:.0f} kkal, protein {t['protein_g']:.1f} g, lemak {t['lemak_g']:.1f} g, "
             f"karbohidrat {t['kh_g']:.1f} g."]
    if p:
        akg = h["kebutuhan"]
        ok = [_nama(z) for z, v in p.items() if 80 <= v <= 120]
        kurang = [f"{_nama(z)} {v:.0f}% (sisa {max(akg[z] - t[z], 0):.0f} {SATUAN[z]})" for z, v in p.items() if v < 80]
        lebih = [f"{_nama(z)} {v:.0f}%" for z, v in p.items() if v > 120]
        if ok:
            baris.append("Sudah terpenuhi: " + ", ".join(ok) + ".")
        if kurang:
            baris.append("Belum terpenuhi dari kebutuhan harian: " + ", ".join(kurang) + ".")
        if lebih:
            baris.append("Melebihi kebutuhan harian: " + ", ".join(lebih) + ".")
    if h.get("saran"):
        baris.append("Untuk melengkapi kebutuhan hari ini, bisa tambah: "
                     + "; ".join(f"{s['nama']} ({s['gram']} g)" for s in h["saran"]) + ".")
    for w in h.get("peringatan", []):
        baris.append("Catatan: " + w)
    baris.append("Ini panduan gizi umum, bukan diagnosis; untuk kondisi medis atau alergi, tanya tenaga gizi atau dokter.")
    return "\n".join(baris)


PESAN_POLA = {
    "pagi_siang": "Sarapan dan makan siang memakai masakan yang sama, jadi cukup masak sekali untuk keduanya.",
    "siang_malam": "Makan siang dan makan malam memakai masakan yang sama, jadi cukup masak sekali untuk keduanya.",
    "seharian": "Menu hari ini sama dari pagi sampai malam, jadi cukup masak sekali untuk seharian.",
    "terpisah": "Sebagian makanan sudah kamu ganti, jadi tiap waktu makan bisa berbeda.",
}


def teks_rencana(r: dict) -> str:
    baris = ["Usulan menu untuk satu hari:"]
    for w in r["waktu"]:
        baris.append(f"{w['waktu']}: " + ", ".join(f"{m['nama']} {m['gram']} g" for m in w["menu"]) + ".")
    baris.append(PESAN_POLA[r["pola"]])
    t, p = r["total"], r["persen_target"]
    baris.append(f"Perkiraan sehari: {t['energi_kal']:.0f} kkal ({p.get('energi_kal', 0):.0f}% kebutuhan energi), "
                 f"protein {t['protein_g']:.1f} g ({p.get('protein_g', 0):.0f}%).")
    if round(p.get("protein_g", 0)) > 120:
        baris.append(f"Catatan: protein menu ini {p['protein_g']:.0f}% dari kebutuhan, masih di atas 120%. "
                     "Dengan pilihan makanan yang ada, porsi lauknya belum berhasil diturunkan sampai batas itu.")
    if r.get("data_mentah"):
        baris.append("Angka gizi " + ", ".join(r["data_mentah"]) + " memakai data bahan mentah, jadi minyak atau bumbu untuk memasaknya belum dihitung.")
    baris.append("Ini usulan awal; sesuaikan dengan bahan yang tersedia dan arahan ahli gizi.")
    return "\n".join(baris)


def catatan_patokan(usia, gender, kelompok=None, akg=None) -> str:
    """Ditempel oleh kode (tidak lewat LLM) supaya dasar perhitungan selalu tampil."""
    if usia and gender:
        t = (f"Patokan: AKG harian Permenkes No. 28 Tahun 2019, {gender.lower()} usia {kelompok} tahun "
             f"(kamu: {usia} tahun). Data makanan: TKPI 2020.")
        if akg and akg.get("disesuaikan"):
            t += (f" Kebutuhan energi dan protein disesuaikan dengan berat {akg['bb_input']:g} kg dan tinggi {akg['tb_input']:g} cm "
                  f"(acuan kelompokmu: {akg['berat_badan_kg']:g} kg, {akg['tinggi_badan_cm']:g} cm): energi {akg['kalori']:.0f} kkal, "
                  f"protein {akg['protein_g']:.0f} g per hari. Zat besi, kalsium, dan vitamin A tidak disesuaikan.")
            if not 0.8 <= akg["faktor_energi"] <= 1.25:
                t += " Ukuran tubuhmu cukup jauh dari acuan kelompok umurnya, jadi anggap ini perkiraan kasar dan tanyakan ke tenaga gizi."
        return t
    kosong = " dan ".join(n for n, v in (("umur", usia), ("jenis kelamin", gender)) if not v)
    return (f"Data makanan: TKPI 2020. Persentase kecukupan belum dihitung karena {kosong} belum diisi. "
            "Lengkapi, lalu ketik \"total gizi hari ini\".")


def _angka(s: str) -> set:
    return {x.replace(",", ".").rstrip(".") for x in re.findall(r"\d+(?:[.,]\d+)?", s)}


def rapikan_llm(teks_dasar: str):
    """Kembalikan teks hasil Ollama bila valid, selain itu None (pakai templat)."""
    model = os.getenv("OLLAMA_MODEL", "").strip()
    if not model:
        return None
    try:
        r = requests.post(os.getenv("OLLAMA_URL", "http://localhost:11434") + "/api/chat", timeout=20, json={
            "model": model, "stream": False, "options": {"temperature": 0.3, "num_predict": 300},
            "messages": [{"role": "system", "content": "Kamu asisten gizi untuk siswa. Tulis ulang teks berikut dengan bahasa ramah dan ringkas. "
                          "JANGAN mengubah, menambah, atau menghitung angka. Jangan memberi diagnosis."},
                         {"role": "user", "content": teks_dasar}]})
        out = r.json()["message"]["content"].strip()
    except Exception:
        return None
    return out if _angka(out) <= _angka(teks_dasar) and len(out) > 20 else None
