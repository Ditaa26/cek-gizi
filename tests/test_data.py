import sqlite3
import pandas as pd
from pipeline_path import DB, BATAS


def test_pangan_bersih():
    p = pd.read_sql("select * from pangan", sqlite3.connect(DB))
    assert p.kode.is_unique and p.nama_norm.is_unique
    for c, mx in BATAS.items():
        if c in p:
            assert (p[c].dropna() <= mx).all() and (p[c].dropna() >= 0).all(), c
    ok = p[p.lolos.astype(bool)]
    dev = (ok.energi_kal - (4 * ok.protein_g + 9 * ok.lemak_g + 4 * ok.kh_g)).abs() / ok.energi_kal.where(ok.energi_kal > 0)
    assert (dev.dropna() <= 0.25).all()
    assert p.bdd_pct.between(0, 100).all()


def test_tabel_lain():
    con = sqlite3.connect(DB)
    assert con.execute("select count(*) from akg").fetchone()[0] == 22
    assert con.execute("select count(*) from satuan_rumah_tangga").fetchone()[0] >= 40
