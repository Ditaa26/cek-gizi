"""Jalankan seluruh pipeline: python pipeline/run_all.py"""
import importlib.util
import sys
from pathlib import Path

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D))
for nama in ["01_profil", "02_bersihkan_tkpi", "03_bersihkan_kaggle", "04_bersihkan_mendeley", "05_gabung", "06_bangun_db"]:
    spec = importlib.util.spec_from_file_location(nama, D / f"{nama}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    print(f"\n=== {nama}")
    mod.main()
