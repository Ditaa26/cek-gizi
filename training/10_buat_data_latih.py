"""Buat data latih intent secara sintetis (templat + variasi). Jalankan: python training/10_buat_data_latih.py

Hasil: data/processed/intent_latih.csv (teks,intent). Data sintetis hanya titik awal; tambahkan
kalimat NYATA dari pengguna (data/manual/intent_nyata.csv, kolom teks,intent) agar model tahan bahasa asli.
data/manual/intent_tambahan.csv berisi kalimat variasi yang ditulis manual (BUKAN dari pengguna nyata).
Set uji (tests/gold_intent.json, tests/uji_intent_variasi.json) TIDAK dipakai di sini.
"""
import random
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
random.seed(42)

MAKAN = ["nasi putih", "nasi uduk", "ayam goreng", "tempe goreng", "tahu", "telur dadar", "telur rebus", "sayur bayam", "sayur sop",
         "ikan goreng", "bihun goreng", "mie ayam", "pisang", "jeruk", "apel", "susu", "roti tawar", "gado gado", "soto ayam",
         "capcay", "kentang rebus", "ubi", "bubur", "nasi goreng", "bakso", "sate ayam", "rendang", "pepes ikan"]
SAT = ["piring", "mangkok", "gelas", "potong", "buah", "butir", "lembar", "porsi", "bungkus"]
WAKTU = ["tadi pagi", "tadi siang", "tadi malam", "barusan", "kemarin", "hari ini", "tadi sore", "pas sarapan", "waktu makan siang"]
ZAT = ["protein", "karbohidrat", "lemak", "serat", "kalsium", "zat besi", "vitamin a", "vitamin c", "kalori", "gula", "natrium"]
NEGARA = ["jepang", "brasil", "mesir", "kanada", "italia", "india"]


def porsi():
    f = random.choice(MAKAN)
    r = random.random()
    if r < .6:
        return f"{random.randint(1, 3)} {random.choice(SAT)} {f}"
    if r < .8:
        return f"{random.randint(50, 250)} gram {f}"
    return f


def daftar(n=None):
    n = n or random.choice([1, 1, 2, 2, 3])
    sep = random.choice([" dan ", " sama ", ", ", " plus "])
    return sep.join(porsi() for _ in range(n))


def cek():
    t = random.choice([
        "{w} aku makan {d}", "{w} saya makan {d}", "aku sarapan {d}", "{w} makan {d}, gizinya berapa?", "{d} berapa kalori ya",
        "cek gizi {d}", "aku makan {d} terus minum {m}", "makan malamku {d}", "tadi ngemil {d}", "{w} kami makan {d} di sekolah",
        "total kalori yang sudah aku makan berapa?", "sudah cukup belum gizi dari makananku hari ini?", "gizi makanan tadi gimana?",
        "hitung gizi dari {d}", "kalau makan {d} gizinya cukup nggak?", "jumlah protein dari makananku hari ini berapa?",
        "tolong cek menu makanku: {d}"])
    return t.format(w=random.choice(WAKTU), d=daftar(), m=random.choice(["susu", "jus jeruk", "air putih", "teh manis"]))


def rencana():
    t = random.choice([
        "buatkan menu {x} yang sehat", "rekomendasi menu {x} dong", "besok masak apa ya yang bergizi?", "saran menu harian untuk {s}",
        "minta ide menu tanpa {f}", "aku alergi {f}, tolong buatkan rencana menu", "rencana makan seharian untuk {s} dong",
        "bisa kasih menu {x} yang seimbang?", "tolong susun menu {x} untuk besok", "menu bergizi untuk anak {s} apa saja ya?",
        "aku mau diet sehat, kasih rencana menu {x}", "besok bawa bekal apa ya yang bergizi?"])
    return t.format(x=random.choice(["sarapan", "makan siang", "makan malam", "seharian", "mingguan"]),
                    f=random.choice(["udang", "ikan", "telur", "kacang", "susu"]), s=random.choice(["sd", "smp", "sma", "remaja", "siswa"]))


def bantuan():
    z, z2 = random.sample(ZAT, 2)
    t = random.choice([
        "apa itu {z}?", "kenapa {z} penting untuk tubuh?", "apa manfaat {z} bagi remaja?", "apa bedanya {z} dengan {z2}?",
        "berapa kebutuhan {z} harian anak usia {u} tahun?", "halo", "hai selamat siang", "terima kasih ya", "makasih banyak",
        "kamu siapa dan bisa apa?", "bagaimana cara pakai aplikasi ini?", "apa ibukota {n}?", "siapa penemu telepon?",
        "kenapa perut sakit setelah makan pedas?", "makanan apa yang mengandung banyak {z}?", "apakah {z} berbahaya kalau berlebihan?",
        "selamat pagi asisten", "bantuin dong", "tolong jelaskan fungsi {z}", "cuaca hari ini bagaimana?"])
    return t.format(z=z, z2=z2, u=random.randint(6, 18), n=random.choice(NEGARA))


def main():
    rows = [(cek(), "cek_menu") for _ in range(700)] + [(rencana(), "minta_rencana_menu") for _ in range(450)] + [(bantuan(), "bantuan") for _ in range(550)]
    df = pd.DataFrame(rows, columns=["teks", "intent"])
    for nama in ("intent_tambahan.csv", "intent_nyata.csv"):
        f = ROOT / "data/manual" / nama
        if f.exists():
            df = pd.concat([df, pd.read_csv(f)], ignore_index=True)
    df = df.drop_duplicates("teks").sample(frac=1, random_state=42)
    df.to_csv(ROOT / "data/processed/intent_latih.csv", index=False)
    print(len(df), df.intent.value_counts().to_dict())


if __name__ == "__main__":
    main()
