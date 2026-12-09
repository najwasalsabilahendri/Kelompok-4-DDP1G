import os
import re
import secrets
import time
from collections import defaultdict, deque, session

from flask import Flask, render_template, request, jsonify, session
from werkzeug.security import check_password_hash, generate_password_hash

from nutrition_logic import hitung_imt_dan_target, hitung_penukar_dbmp
from database import (
    init_db, tambah_menu_kustom, ambil_semua_menu_kustom,
    buat_pengguna, ambil_pengguna_by_email, ambil_pengguna_by_id, catat_login,
)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or "kunci-rahasia-kelompok4-ddp1"
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE", "1") == "1",
)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LEN = 8
MAX_FAILED_LOGINS = 5
LOCKOUT_SECONDS = 300


_DUMMY_HASH = generate_password_hash("kata-sandi-palsu")
_failed_logins: dict[tuple[str, str], deque] = defaultdict(deque)

init_db()


def _public_user(user: dict) -> dict:
    return {"id": user["id"], "email": user["email"], "nama": user["nama"]}


def _auth_error(message: str, status: int, **extra):
    return jsonify(error=message, **extra), status


def _read_json() -> dict | None:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None


def _is_locked(key: tuple[str, str]) -> bool:
    attempts = _failed_logins[key]
    cutoff = time.time() - LOCKOUT_SECONDS
    while attempts and attempts[0] < cutoff:
        attempts.popleft()
    return len(attempts) >= MAX_FAILED_LOGINS


def _start_session(user: dict) -> None:
    session.clear()  # cegah session fixation
    session["uid"] = user["id"]
    session.permanent = False


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/api/hitung-gizi", methods=["POST"])
def api_hitung_gizi():
    try:
        data = request.get_json()
        hasil = hitung_imt_dan_target(
            usia=int(data["usia"]),
            bb=float(data["bb"]),
            tb=float(data["tb"]),
            gender=data["gender"],
            aktivitas=float(data["aktivitas"]),
            tujuan=data["tujuan"],
        )
        return jsonify({"status": "success", "data": hasil})
    except (ValueError, KeyError, TypeError) as e:
        return jsonify({"status": "error", "message": str(e)}), 400


@app.route("/api/penukar-dbmp", methods=["POST"])
def api_penukar_dbmp():
    try:
        data = request.get_json()
        hasil = hitung_penukar_dbmp(
            f1=data["f1"],
            f2=data["f2"],
            multiplier=float(data["multiplier"]),
            kriteria=data["kriteria"],
        )
        return jsonify({"status": "success", "data": hasil})
    except (KeyError, ValueError, ZeroDivisionError) as e:
        return jsonify({"status": "error", "message": str(e)}), 400


@app.route("/api/custom-foods", methods=["GET", "POST"])
def api_custom_foods():
    if request.method == "POST":
        data = request.get_json()
        if not data or not data.get("nama") or float(data.get("kalori", 0)) <= 0:
            return jsonify({"status": "error", "message": "Nama dan kalori wajib valid."}), 400
        new_id = tambah_menu_kustom(data)
        return jsonify({"status": "success", "id": new_id}), 201

    return jsonify({"status": "success", "data": ambil_semua_menu_kustom()})


# ---------- Login email ----------

@app.post("/api/register")
def api_register():
    data = _read_json()
    if data is None:
        return _auth_error("Permintaan harus berupa JSON.", 400)

    email = str(data.get("email", "")).strip().lower()
    nama = str(data.get("nama", "")).strip()
    password = str(data.get("password", ""))

    if not EMAIL_RE.match(email) or len(email) > 254:
        return _auth_error("Format email tidak valid.", 400, field="email")
    if not 1 <= len(nama) <= 60:
        return _auth_error("Nama wajib diisi (maksimal 60 karakter).", 400, field="nama")
    if len(password) < MIN_PASSWORD_LEN:
        return _auth_error(f"Kata sandi minimal {MIN_PASSWORD_LEN} karakter.", 400, field="password")
    if len(password) > 128:
        return _auth_error("Kata sandi maksimal 128 karakter.", 400, field="password")

    user = buat_pengguna(email, nama, generate_password_hash(password))
    if user is None:
        return _auth_error("Email sudah terdaftar. Silakan masuk.", 409, field="email")

    catat_login(user["id"])
    _start_session(user)
    return jsonify(authenticated=True, user=_public_user(user)), 201


@app.post("/api/login")
def api_login():
    data = _read_json()
    if data is None:
        return _auth_error("Permintaan harus berupa JSON.", 400)

    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    key = (request.remote_addr or "?", email)
    if _is_locked(key):
        return _auth_error("Terlalu banyak percobaan gagal. Coba lagi dalam beberapa menit.", 429)

    user = ambil_pengguna_by_email(email)
    password_ok = check_password_hash(user["password_hash"] if user else _DUMMY_HASH, password)
    if not user or not password_ok:
        _failed_logins[key].append(time.time())
        return _auth_error("Email atau kata sandi salah.", 401)

    _failed_logins.pop(key, None)
    catat_login(user["id"])
    _start_session(user)
    return jsonify(authenticated=True, user=_public_user(user))


@app.post("/api/logout")
def api_logout():
    session.clear()
    return jsonify(authenticated=False)


@app.get("/api/me")
def api_me():
    """Dipakai frontend untuk mengetahui status login."""
    uid = session.get("uid")
    user = ambil_pengguna_by_id(uid) if uid else None
    if not user:
        session.clear()
        return jsonify(authenticated=False)
    return jsonify(authenticated=True, user=_public_user(user))


if __name__ == "__main__":
    app.run(debug=True)
