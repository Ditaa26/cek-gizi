# Cek Gizi v2

Asisten gizi untuk siswa: pengguna menceritakan makanannya, sistem menghitung gizi dengan rumus (bukan tebakan model)
dan membandingkan total satu hari dengan AKG harian (Permenkes No. 28 Tahun 2019). Persentase hanya dihitung
bila umur dan jenis kelamin diisi. Cakupan umur 4-18 tahun (TK sampai SMA; 4 kelompok AKG remaja/anak: 4-6, 7-9, 10-12, 13-15, 16-18). Data AKG di CSV tetap lengkap (1-80+).
Berat dan tinggi badan boleh diisi (opsional, keduanya sekaligus): energi, lemak, karbohidrat, serat diskalakan dengan rasio persamaan EER anak-remaja DRI 2023 (NASEM; umur, berat, tinggi; kategori low active)
(orang input / orang acuan tabel), protein dengan rasio berat; zat besi, kalsium, vitamin A tidak diubah. Ini metode penyesuaian kami, bukan bagian Permenkes.

## Menjalankan dari nol

```bash
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python pipeline/run_all.py                # bersihkan data -> data/processed/gizi.db
python training/10_buat_data_latih.py     # data latih intent (sintetis)
python training/11_latih_matcher.py       # model A: pencocok nama makanan -> models/matcher.joblib
python training/12_latih_intent.py        # model B: intent -> models/intent.joblib
pytest                                    # harus hijau
cp .env.example .env                      # isi SECRET_KEY baru
python -m app.main                        # buka http://127.0.0.1:5000
```

Ollama bersifat opsional (isi `OLLAMA_MODEL` di `.env`); tanpa itu jawaban memakai teks templat. Angka dalam balasan
Ollama divalidasi: balasan yang memuat angka di luar hasil hitung ditolak.

## Sumber data makanan

- Kementerian Kesehatan RI (2020). *Tabel Komposisi Pangan Indonesia*.
- Sumber utama: `data/raw/tkpi_2020_tabel_gizi_revisi.csv` (1.108 makanan, disalin dari buku oleh penulis; kolom "Gambar sumber"
  menunjuk halaman asalnya). File ini dipakai apa adanya. Data TKPI 2017 tidak dipakai lagi.
- File itu tidak punya kolom kelompok, jadi kelompok diturunkan dari dua huruf awal kode (`data/manual/kelompok_pangan.csv`).
- Pengecualian: 38 bumbu dan minuman (kode NP, NR, QR) tidak ada di file itu, jadi ditambahkan dari `data/manual/tambahan_tkpi.csv`
  (hasil baca TKPI 2020; angkanya dicek sama dengan TKPI 2017, 5 dari 743 sel beda). Total 1.146 makanan.
- `data/manual/nama_lama.csv`: nama TKPI 2017 yang beda, agar label bahan Mendeley tetap tersambung ke kode makanan.
- `data/manual/koreksi_tkpi.csv` dan `koreksi_nama.csv` sengaja kosong (mekanisme koreksi tetap ada).
- `data/reports/saran_koreksi_*.csv`: 85 angka dan 47 nama di file itu yang kelihatannya salah baca (beda dari dua sumber lain).
  Tidak diterapkan; cek ke buku lalu salin baris yang benar ke `data/manual/koreksi_tkpi.csv` / `koreksi_nama.csv`.
- Kolom "Perlu dicek" di file itu (29 baris) belum ditinjau ulang.

## Struktur

| Folder | Isi |
| --- | --- |
| `data/raw/` | CSV mentah (TKPI 2020 revisi, Mendeley, Kaggle) + akg.csv (disalin dari Lampiran I-III Permenkes 28/2019; akg_permenkes_2019_lengkap.csv memuat bayi, ibu hamil, menyusui, dan zat gizi lain) |
| `data/manual/` | koreksi_tkpi.csv, koreksi_nama.csv, tambahan_tkpi.csv, kelompok_pangan.csv, nama_lama.csv, alias.csv, satuan_porsi.csv, target_mbg.csv, pengetahuan_gizi.json (diedit manusia) |
| `data/reports/` | laporan anomali (tkpi_tinjau.csv, tkpi_dikosongkan.csv, profil_*.csv) |
| `pipeline/` | skrip pembersihan 01-06 (`run_all.py`) |
| `training/` | pembuatan data latih dan pelatihan model |
| `models/` | model terlatih + `metrics.json` |
| `app/` | `gizi.py` (rumus), `satuan.py`, `matcher.py`, `nlu.py`, `menu.py`, `penjelas.py`, `layanan.py`, `main.py` |
| `tests/` | uji data, rumus, parser, ujung-ke-ujung, API |

## Hasil ukur (lihat `models/metrics.json`)

- Pencocok nama pada resep Mendeley yang tidak dilihat saat latih: top-1 97,4%, top-3 98,9%; pada teks bahan baru 95,6%
  (tanpa latihan, hanya nama TKPI: 66,2% dan 64,4%).
- Intent pada 29 kalimat uji emas lama: 100%. Set itu terlalu kecil; kumpulkan 150+ kalimat siswa nyata dan simpan di
  `data/manual/intent_nyata.csv` (kolom `teks,intent`) lalu latih ulang.

## Yang HARUS Anda lakukan sebelum dipakai nyata

1. Cocokkan 57 baris di `data/reports/tkpi_tinjau.csv` ke buku TKPI 2020 dan isi `data/manual/koreksi_tkpi.csv`, lalu `run_all.py` ulang.
2. Verifikasi `data/manual/satuan_porsi.csv` (semua berlabel estimasi) dan alias di `alias.csv`.
3. Cocokkan angka `data/raw/akg.csv` dengan lampiran Permenkes No. 28 Tahun 2019.
4. Pastikan basis nilai Kaggle sebelum `PAKAI_KAGGLE = True` di `pipeline/05_gabung.py` (default: tidak dipakai).
5. Cek satuan vitamin A pada AKG (`VITA_DIV` di `app/gizi.py`: 6 untuk RE, 12 untuk RAE).
6. Fine-tune IndoBERT (NER) belum dikerjakan; parser jumlah/satuan memakai aturan regex. Lihat panduan bagian 6.
