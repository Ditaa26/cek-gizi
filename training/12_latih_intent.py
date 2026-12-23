"""Latih model B (intent): TF-IDF kata+karakter + regresi logistik. Evaluasi pada set uji emas.

Jalankan: python training/10_buat_data_latih.py && python training/12_latih_intent.py
"""
import json
import sys
from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import FeatureUnion, make_pipeline

ROOT = Path(__file__).resolve().parents[1]


def buat():
    fu = FeatureUnion([("kata", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
                       ("kar", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True))])
    return make_pipeline(fu, LogisticRegression(C=10, max_iter=3000, class_weight="balanced"))


def main():
    df = pd.read_csv(ROOT / "data/processed/intent_latih.csv")
    tr, va = train_test_split(df, test_size=0.15, random_state=42, stratify=df.intent)
    m = buat().fit(tr.teks.str.lower(), tr.intent)
    acc_va = accuracy_score(va.intent, m.predict(va.teks.str.lower()))
    gold = json.loads((ROOT / "tests/gold_intent.json").read_text())
    X = [g["pesan"].lower() for g in gold]; y = [g["target_intent"] for g in gold]
    p = m.predict(X)
    acc, f1 = accuracy_score(y, p), f1_score(y, p, average="macro")
    print(f"validasi sintetis acc={acc_va:.3f} (mudah, hanya cek bug)")
    print(f"UJI EMAS (n={len(y)}): acc={acc:.3f} macro-F1={f1:.3f}")
    print(classification_report(y, p, zero_division=0))
    for a, b, t in zip(y, p, X):
        if a != b:
            print("SALAH:", a, "->", b, "|", t)
    variasi = json.loads((ROOT / "tests/uji_intent_variasi.json").read_text(encoding="utf-8"))
    yv = [g["target_intent"] for g in variasi]
    pv = m.predict([g["pesan"].lower() for g in variasi])
    acc_v, f1_v = accuracy_score(yv, pv), f1_score(yv, pv, average="macro")
    print(f"UJI VARIASI (n={len(yv)}): acc={acc_v:.3f} macro-F1={f1_v:.3f}")
    for g, b in zip(variasi, pv):
        if g["target_intent"] != b:
            print("SALAH:", g["target_intent"], "->", b, "|", g["pesan"])
    final = buat().fit(df.teks.str.lower(), df.intent)
    joblib.dump(final, ROOT / "models/intent.joblib")
    mp = ROOT / "models/metrics.json"
    mm = json.loads(mp.read_text()) if mp.exists() else {}
    mm["intent"] = {"acc_uji_emas": round(acc, 4), "macro_f1_uji_emas": round(f1, 4), "n_uji_emas": len(y),
                    "acc_uji_variasi": round(acc_v, 4), "macro_f1_uji_variasi": round(f1_v, 4), "n_uji_variasi": len(yv),
                    "acc_validasi_sintetis": round(acc_va, 4), "data_latih": len(df), "random_state": 42,
                    "catatan": "Kalimat uji dan latih tambahan ditulis manual, bukan dari pengguna; tambah kalimat nyata sampai >=150."}
    mp.write_text(json.dumps(mm, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
