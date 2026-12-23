"""Aplikasi Flask. Jalankan: python -m app.main"""
import os
import secrets

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, session

from app import gizi, layanan, tombol
from app.db import muat
from app.nlu import NLU

load_dotenv()
app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY") or secrets.token_hex(32)  # tanpa .env: kunci acak (sesi hilang saat restart)
_STATE: dict = {}
_data = _nlu = None


def _siap():
    global _data, _nlu
    if _data is None:
        _data = muat()
        _nlu = NLU(_data)
    return _data, _nlu


def _sid():
    if "sid" not in session:
        session["sid"] = secrets.token_hex(8)
    return session["sid"]


@app.route("/")
def index():
    return render_template("chat.html")


@app.route("/api/chat", methods=["POST"])
def chat():
    body = request.get_json(force=True, silent=True) or {}
    pesan = str(body.get("pesan", "")).strip()[:500]
    if not pesan:
        return jsonify({"error": "pesan kosong"}), 400
    try:
        usia = int(body["usia"]) if body.get("usia") not in (None, "") else None
    except (TypeError, ValueError):
        return jsonify({"error": "usia harus angka"}), 400
    if usia is not None and not gizi.USIA_MIN <= usia <= gizi.USIA_MAX and layanan.SAPAAN.match(pesan.lower()):
        usia = None  # sapaan dijawab dulu; penolakan umur hanya untuk permintaan yang butuh umur
    if usia is not None and not gizi.USIA_MIN <= usia <= gizi.USIA_MAX:
        return jsonify({"error": gizi.PESAN_USIA}), 400
    gender = body.get("gender") or None
    try:
        bb = float(str(body["bb"]).replace(",", ".")) if body.get("bb") not in (None, "") else None
        tb = float(str(body["tb"]).replace(",", ".")) if body.get("tb") not in (None, "") else None
    except (TypeError, ValueError):
        return jsonify({"error": "berat dan tinggi badan harus angka"}), 400
    if (bb is None) != (tb is None):
        return jsonify({"error": "isi berat dan tinggi badan sekaligus, atau kosongkan keduanya"}), 400
    if bb is not None and not (3 <= bb <= 250 and 40 <= tb <= 250):
        return jsonify({"error": "berat harus 3-250 kg dan tinggi 40-250 cm"}), 400
    data, nlu = _siap()
    state = _STATE.setdefault(_sid(), layanan.baru_state())
    return jsonify(layanan.proses(data, nlu, pesan, usia, gender, state, bb=bb, tb=tb))


@app.route("/api/reset", methods=["POST"])
def reset():
    _STATE.pop(_sid(), None)
    return jsonify({"ok": True})


@app.route("/api/menu/<aksi>", methods=["POST"])
def aksi_menu(aksi):
    """Tombol pada kartu menu: opsi | terapkan | ganti-waktu."""
    body = request.get_json(force=True, silent=True) or {}
    fungsi = {"opsi": (tombol.opsi, ("kode",)), "terapkan": (tombol.terapkan, ("kode", "pengganti")),
              "ganti-waktu": (tombol.ganti_waktu, ())}.get(aksi)
    if not fungsi:
        return jsonify({"error": "aksi tidak dikenal"}), 404
    data, _ = _siap()
    state = _STATE.get(_sid()) or layanan.baru_state()
    try:
        indeks = body.get("waktu")
        if not isinstance(indeks, int):
            raise tombol.MenuTidakAktif
        return jsonify(fungsi[0](data, state, body.get("versi"), indeks, *[str(body.get(k, "")) for k in fungsi[1]]))
    except tombol.MenuTidakAktif:
        return jsonify({"error": "Menu ini sudah tidak aktif. Minta menu baru ya."}), 409


@app.route("/api/health")
def health():
    data, nlu = _siap()
    return jsonify({"pangan": len(data.pangan), "matcher": nlu.pencocok is not None, "intent_model": nlu.intent_model is not None,
                    "ollama": bool(os.getenv("OLLAMA_MODEL"))})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=os.getenv("FLASK_DEBUG") == "1")
