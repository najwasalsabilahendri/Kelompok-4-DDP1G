import os
import re
import time
from collections import defaultdict, deque
from datetime import date

from flask import Flask, jsonify, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from database import (
    ambil_log_harian,
    ambil_pengguna_by_email,
    ambil_pengguna_by_id,
    ambil_profil_gizi,
    ambil_semua_menu_kustom,
    buat_pengguna,
    catat_login,
    hapus_log_harian,
    hapus_menu_kustom,
    init_db,
    reset_log_harian,
    simpan_profil_gizi,
    tambah_log_harian,
    tambah_menu_kustom,
)
from nutrition_logic import hitung_imt_dan_target, hitung_penukar_dbmp

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or "kunci-rahasia-kelompok4-ddp1"
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE", "1") == "1",
)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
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


def _current_user() -> dict | None:
    uid = session.get("uid")
    if not uid:
        return None
    user = ambil_pengguna_by_id(uid)
    if not user:
        session.clear()
        return None
    return user


def _resolve_date(raw_date: str | None) -> str:
    if raw_date and DATE_RE.match(str(raw_date)):
        return str(raw_date)
    return date.today().isoformat()


def _user_bundle(user: dict, log_date: str | None = None) -> dict:
    today_str = _resolve_date(log_date)
    uid = user["id"]
    return {
        "authenticated": True,
        "user": _public_user(user),
        "profile": ambil_profil_gizi(uid),
        "custom_foods": ambil_semua_menu_kustom(uid),
        "daily_logs": ambil_log_harian(uid, today_str),
    }


def _is_locked(key: tuple[str, str]) -> bool:
    attempts = _failed_logins[key]
    cutoff = time.time() - LOCKOUT_SECONDS
    while attempts and attempts[0] < cutoff:
        attempts.popleft()
    return len(attempts) >= MAX_FAILED_LOGINS


def _start_session(user: dict) -> None:
    session.clear()
    session["uid"] = user["id"]
    session.permanent = False


@app.route("/")
def home():
    return render_template("index.html")


# ---------- Perhitungan Gizi & Penukar DBMP (nutrition_logic.py) ----------

@app.route("/api/hitung-gizi", methods=["POST"])
def api_hitung_gizi():
    try:
        data = _read_json() or {}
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
        data = _read_json() or {}
        hasil = hitung_penukar_dbmp(
            f1=data["f1"],
            f2=data["f2"],
            multiplier=float(data["multiplier"]),
            kriteria=data["kriteria"],
        )
        return jsonify({"status": "success", "data": hasil})
    except (KeyError, ValueError, TypeError, ZeroDivisionError) as e:
        return jsonify({"status": "error", "message": str(e)}), 400


# ---------- Profil Gizi Tersimpan Per Akun ----------

@app.route("/api/profile", methods=["GET", "POST"])
def api_profile():
    user = _current_user()
    if not user:
        return _auth_error("Silakan masuk terlebih dahulu untuk menyimpan profil gizi.", 401)

    if request.method == "GET":
        return jsonify({"status": "success", "profile": ambil_profil_gizi(user["id"])})

    data = _read_json() or {}
    try:
        usia = int(data["usia"])
        bb = float(data["bb"])
        tb = float(data["tb"])
        gender = str(data["gender"])
        aktivitas = float(data["aktivitas"])
        tujuan = str(data["tujuan"])
        hasil = hitung_imt_dan_target(
            usia=usia, bb=bb, tb=tb, gender=gender, aktivitas=aktivitas, tujuan=tujuan
        )
    except (ValueError, KeyError, TypeError) as e:
        return jsonify({"status": "error", "message": str(e)}), 400

    profil_lengkap = {
        "nama_panggilan": str(data.get("nama_panggilan") or user["nama"]).strip()[:60],
        "gender": gender,
        "usia": usia,
        "bb": bb,
        "tb": tb,
        "aktivitas": aktivitas,
        "tujuan": tujuan,
        "fokus": str(data.get("fokus") or "Jurnal Nutrisi Harian (URT)").strip()[:100],
        **hasil,
    }
    saved = simpan_profil_gizi(user["id"], profil_lengkap)
    return jsonify({"status": "success", "profile": saved})


# ---------- Menu Kustom Per Akun ----------

@app.route("/api/custom-foods", methods=["GET", "POST"])
def api_custom_foods():
    user = _current_user()
    uid = user["id"] if user else None

    if request.method == "POST":
        data = _read_json() or {}
        if not data.get("nama") or float(data.get("kalori", 0)) <= 0:
            return jsonify({"status": "error", "message": "Nama dan kalori wajib valid."}), 400
        item = tambah_menu_kustom(data, user_id=uid)
        return jsonify({"status": "success", "item": item, "id": item["db_id"]}), 201

    return jsonify({"status": "success", "data": ambil_semua_menu_kustom(uid)})


@app.delete("/api/custom-foods/<int:food_id>")
def api_delete_custom_food(food_id: int):
    user = _current_user()
    if not user:
        return _auth_error("Silakan masuk terlebih dahulu.", 401)
    deleted = hapus_menu_kustom(food_id, user["id"])
    return jsonify({"status": "success", "deleted": deleted})


# ---------- Jurnal Makanan Harian Per Akun ----------

@app.route("/api/daily-logs", methods=["GET", "POST", "DELETE"])
def api_daily_logs():
    user = _current_user()
    if not user:
        return _auth_error("Silakan masuk terlebih dahulu untuk menyimpan jurnal harian.", 401)

    if request.method == "GET":
        log_date = _resolve_date(request.args.get("date"))
        return jsonify({"status": "success", "logs": ambil_log_harian(user["id"], log_date)})

    if request.method == "DELETE":
        log_date = _resolve_date(request.args.get("date"))
        reset_log_harian(user["id"], log_date)
        return jsonify({"status": "success"})

    data = _read_json() or {}
    if not data.get("nama") or float(data.get("kalori", 0)) <= 0:
        return jsonify({"status": "error", "message": "Data makanan tidak valid."}), 400

    log_date = _resolve_date(data.get("logDate"))
    entry = tambah_log_harian(user["id"], data, log_date)
    return jsonify({"status": "success", "entry": entry}), 201


@app.delete("/api/daily-logs/<int:log_id>")
def api_delete_daily_log(log_id: int):
    user = _current_user()
    if not user:
        return _auth_error("Silakan masuk terlebih dahulu.", 401)
    deleted = hapus_log_harian(log_id, user["id"])
    return jsonify({"status": "success", "deleted": deleted})


# ---------- Autentikasi Login Email ----------

@app.post("/api/register")
def api_register():
    data = _read_json()
    if data is None:
        return _auth_error("Permintaan harus berupa JSON.", 400)

    email = str(data.get("email", "")).strip().lower()
    nama = str(data.get("nama", "")).strip()
    password = str(data.get("password", ""))
    log_date = data.get("logDate")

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
    return jsonify(_user_bundle(user, log_date)), 201


@app.post("/api/login")
def api_login():
    data = _read_json()
    if data is None:
        return _auth_error("Permintaan harus berupa JSON.", 400)

    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    log_date = data.get("logDate")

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
    return jsonify(_user_bundle(user, log_date))


@app.post("/api/logout")
def api_logout():
    session.clear()
    return jsonify(authenticated=False)


@app.get("/api/me")
def api_me():
    user = _current_user()
    if not user:
        return jsonify(authenticated=False)
    return jsonify(_user_bundle(user, request.args.get("date")))


if __name__ == "__main__":
    app.run(debug=True)
