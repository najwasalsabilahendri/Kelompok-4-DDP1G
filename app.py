from __future__ import annotations

import csv
import io
import logging
import os
import re
import secrets
import time
from collections import defaultdict, deque
from datetime import date

from flask import Flask, Response, jsonify, render_template, request, session
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

from database import (
    ambil_log_harian,
    ambil_log_rentang,
    ambil_pengguna_by_email,
    ambil_pengguna_by_id,
    ambil_profil_gizi,
    ambil_semua_menu_kustom,
    ambil_tanggal_tercatat,
    ambil_total_harian,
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
from reports import PERIODE_HARI, ke_csv_baris, rentang_tanggal, ringkas_laporan

logger = logging.getLogger("nutritrack")

app = Flask(__name__)


def _load_secret_key() -> str:
    """Secret key dari environment. Tanpa itu, buat kunci acak per proses.

    Kunci tidak boleh ditulis di kode sumber karena repositori ini publik:
    siapa pun yang tahu kuncinya dapat memalsukan cookie sesi.
    """
    key = os.environ.get("SECRET_KEY")
    if key:
        return key
    logger.warning(
        "SECRET_KEY belum diatur: memakai kunci acak sementara. "
        "Sesi login akan hilang setiap server restart. Atur SECRET_KEY untuk produksi."
    )
    return secrets.token_hex(32)


app.secret_key = _load_secret_key()
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    # Cookie 'Secure' hanya terkirim lewat HTTPS, jadi aktif otomatis di Vercel
    # dan bisa dipaksa lewat SESSION_COOKIE_SECURE=1/0.
    SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE", "1" if os.environ.get("VERCEL") else "0") == "1",
    MAX_CONTENT_LENGTH=64 * 1024,
)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LEN = 8
MAX_PASSWORD_LEN = 128
MAX_FAILED_LOGINS = 5
LOCKOUT_SECONDS = 300
MAX_NAMA_MAKANAN = 100
MAX_KALORI_ENTRI = 10000

_DUMMY_HASH = generate_password_hash("kata-sandi-palsu")
_failed_logins: dict[tuple[str, str], deque] = defaultdict(deque)

init_db()


# ---------- Helper ----------

def _public_user(user: dict) -> dict:
    return {"id": user["id"], "email": user["email"], "nama": user["nama"]}


def _auth_error(message: str, status: int, **extra):
    return jsonify(error=message, **extra), status


def _api_error(message: str, status: int = 400):
    return jsonify({"status": "error", "message": message}), status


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


def _parse_date(raw) -> date | None:
    """Parse 'YYYY-MM-DD' yang benar-benar valid (menolak 2026-13-45)."""
    if not raw or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(raw)):
        return None
    try:
        return date.fromisoformat(str(raw))
    except ValueError:
        return None


def _resolve_date(raw_date) -> str:
    parsed = _parse_date(raw_date)
    return parsed.isoformat() if parsed else date.today().isoformat()


def _angka(data: dict, key: str, *, minimum: float = 0.0, maximum: float | None = None, default=None) -> float:
    """Ambil angka dari JSON dengan validasi; melempar ValueError berpesan jelas."""
    raw = data.get(key, default)
    if raw is None or isinstance(raw, bool):
        raise ValueError(f"Field '{key}' wajib berupa angka.")
    try:
        nilai = float(raw)
    except (TypeError, ValueError):
        raise ValueError(f"Field '{key}' wajib berupa angka.") from None
    if nilai != nilai or nilai in (float("inf"), float("-inf")):
        raise ValueError(f"Field '{key}' tidak valid.")
    if nilai < minimum:
        raise ValueError(f"Field '{key}' tidak boleh kurang dari {minimum:g}.")
    if maximum is not None and nilai > maximum:
        raise ValueError(f"Field '{key}' tidak boleh lebih dari {maximum:g}.")
    return nilai


def _teks(data: dict, key: str, max_len: int, *, wajib: bool = True, default: str = "") -> str:
    nilai = str(data.get(key) or default).strip()
    if wajib and not nilai:
        raise ValueError(f"Field '{key}' wajib diisi.")
    return nilai[:max_len]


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


# ---------- Header keamanan & penanganan error ----------

@app.after_request
def _security_headers(response: Response) -> Response:
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.errorhandler(HTTPException)
def _http_error(err: HTTPException):
    if request.path.startswith("/api/"):
        return jsonify({"status": "error", "message": err.description or err.name}), err.code
    return err


@app.errorhandler(Exception)
def _unhandled_error(err: Exception):
    logger.exception("Kesalahan tak terduga pada %s", request.path)
    if request.path.startswith("/api/"):
        return jsonify({"status": "error", "message": "Terjadi kesalahan pada server."}), 500
    return "Terjadi kesalahan pada server.", 500


# ---------- Halaman ----------

@app.route("/")
def home():
    return render_template("index.html")


@app.get("/api/health")
def api_health():
    return jsonify(status="ok")


# ---------- Perhitungan Gizi & Penukar DBMP (nutrition_logic.py) ----------

@app.post("/api/hitung-gizi")
def api_hitung_gizi():
    data = _read_json() or {}
    try:
        hasil = hitung_imt_dan_target(
            usia=int(_angka(data, "usia")),
            bb=_angka(data, "bb"),
            tb=_angka(data, "tb"),
            gender=str(data.get("gender", "")),
            aktivitas=_angka(data, "aktivitas"),
            tujuan=str(data.get("tujuan", "")),
        )
    except ValueError as e:
        return _api_error(str(e))
    return jsonify({"status": "success", "data": hasil})


@app.post("/api/penukar-dbmp")
def api_penukar_dbmp():
    data = _read_json() or {}
    f1, f2 = data.get("f1"), data.get("f2")
    if not isinstance(f1, dict) or not isinstance(f2, dict):
        return _api_error("Data makanan asal (f1) dan pengganti (f2) wajib berupa objek.")
    try:
        hasil = hitung_penukar_dbmp(
            f1=f1,
            f2=f2,
            multiplier=_angka(data, "multiplier"),
            kriteria=str(data.get("kriteria", "")),
        )
    except (ValueError, ZeroDivisionError) as e:
        return _api_error(str(e))
    return jsonify({"status": "success", "data": hasil})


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
        usia = int(_angka(data, "usia"))
        bb = _angka(data, "bb")
        tb = _angka(data, "tb")
        gender = str(data.get("gender", ""))
        aktivitas = _angka(data, "aktivitas")
        tujuan = str(data.get("tujuan", ""))
        hasil = hitung_imt_dan_target(
            usia=usia, bb=bb, tb=tb, gender=gender, aktivitas=aktivitas, tujuan=tujuan
        )
        nama_panggilan = _teks(data, "nama_panggilan", 60, wajib=False, default=user["nama"])
        fokus = _teks(data, "fokus", 100, wajib=False, default="Jurnal Nutrisi Harian (URT)")
    except ValueError as e:
        return _api_error(str(e))

    profil_lengkap = {
        "nama_panggilan": nama_panggilan,
        "gender": gender,
        "usia": usia,
        "bb": bb,
        "tb": tb,
        "aktivitas": aktivitas,
        "tujuan": tujuan,
        "fokus": fokus,
        **hasil,
    }
    saved = simpan_profil_gizi(user["id"], profil_lengkap)
    return jsonify({"status": "success", "profile": saved})


# ---------- Menu Kustom Per Akun ----------

KATEGORI_VALID = ("Makanan Pokok", "Lauk Hewani", "Lauk Nabati", "Sayuran", "Buah-buahan", "Minuman & Camilan")


def _validasi_menu_kustom(data: dict) -> dict:
    kategori = str(data.get("kategori", ""))
    if kategori not in KATEGORI_VALID:
        raise ValueError("Kategori tidak dikenal.")
    gram = _angka(data, "gram", minimum=0.1, maximum=5000)
    urt_jumlah = _angka(data, "urtJumlah", minimum=0.1, maximum=1000)
    return {
        "nama": _teks(data, "nama", MAX_NAMA_MAKANAN),
        "kategori": kategori,
        "gram": gram,
        "unitSatuan": "ml" if data.get("unitSatuan") == "ml" else "g",
        "urtJumlah": urt_jumlah,
        "urtSatuan": _teks(data, "urtSatuan", 40),
        "kalori": _angka(data, "kalori", minimum=0.1, maximum=MAX_KALORI_ENTRI),
        "karbo": _angka(data, "karbo", maximum=2000),
        "protein": _angka(data, "protein", maximum=2000),
        "lemak": _angka(data, "lemak", maximum=2000),
    }


@app.route("/api/custom-foods", methods=["GET", "POST"])
def api_custom_foods():
    user = _current_user()

    if request.method == "POST":
        if not user:
            return _auth_error("Silakan masuk terlebih dahulu untuk menyimpan menu kustom.", 401)
        try:
            bersih = _validasi_menu_kustom(_read_json() or {})
        except ValueError as e:
            return _api_error(str(e))
        item = tambah_menu_kustom(bersih, user_id=user["id"])
        return jsonify({"status": "success", "item": item, "id": item["db_id"]}), 201

    if not user:
        return jsonify({"status": "success", "data": []})
    return jsonify({"status": "success", "data": ambil_semua_menu_kustom(user["id"])})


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
    try:
        entri = {
            "nama": _teks(data, "nama", MAX_NAMA_MAKANAN),
            "urtJumlah": _angka(data, "urtJumlah", minimum=0.01, maximum=1000, default=1),
            "urtSatuan": _teks(data, "urtSatuan", 40, wajib=False, default="porsi"),
            "kalori": _angka(data, "kalori", minimum=0.1, maximum=MAX_KALORI_ENTRI),
            "karbo": _angka(data, "karbo", maximum=2000, default=0),
            "protein": _angka(data, "protein", maximum=2000, default=0),
            "lemak": _angka(data, "lemak", maximum=2000, default=0),
        }
    except ValueError as e:
        return _api_error(str(e))

    entry = tambah_log_harian(user["id"], entri, _resolve_date(data.get("logDate")))
    return jsonify({"status": "success", "entry": entry}), 201


@app.delete("/api/daily-logs/<int:log_id>")
def api_delete_daily_log(log_id: int):
    user = _current_user()
    if not user:
        return _auth_error("Silakan masuk terlebih dahulu.", 401)
    deleted = hapus_log_harian(log_id, user["id"])
    return jsonify({"status": "success", "deleted": deleted})


# ---------- Laporan Mingguan / Bulanan & Ekspor ----------

@app.get("/api/reports")
def api_reports():
    """Laporan asupan: ?period=weekly|monthly&end=YYYY-MM-DD (end = hari terakhir, default hari ini)."""
    user = _current_user()
    if not user:
        return _auth_error("Silakan masuk terlebih dahulu untuk melihat laporan.", 401)

    periode = request.args.get("period", "weekly")
    if periode not in PERIODE_HARI:
        return _api_error("Parameter 'period' harus 'weekly' atau 'monthly'.")
    akhir = _parse_date(request.args.get("end")) or date.today()

    awal, akhir = rentang_tanggal(periode, akhir)
    profil = ambil_profil_gizi(user["id"])
    laporan = ringkas_laporan(
        baris_harian=ambil_total_harian(user["id"], awal.isoformat(), akhir.isoformat()),
        periode=periode,
        akhir=akhir,
        target_kalori=profil["target_kalori"] if profil else None,
        tanggal_semua_catatan=ambil_tanggal_tercatat(user["id"]),
    )
    return jsonify({"status": "success", "report": laporan})


@app.get("/api/export.csv")
def api_export_csv():
    """Unduh jurnal makanan sebagai CSV: ?period=weekly|monthly&end=YYYY-MM-DD."""
    user = _current_user()
    if not user:
        return _auth_error("Silakan masuk terlebih dahulu untuk mengekspor data.", 401)

    periode = request.args.get("period", "monthly")
    if periode not in PERIODE_HARI:
        return _api_error("Parameter 'period' harus 'weekly' atau 'monthly'.")
    awal, akhir = rentang_tanggal(periode, _parse_date(request.args.get("end")) or date.today())

    buffer = io.StringIO()
    csv.writer(buffer).writerows(ke_csv_baris(ambil_log_rentang(user["id"], awal.isoformat(), akhir.isoformat())))
    nama_file = f"nutritrack_{awal.isoformat()}_{akhir.isoformat()}.csv"
    return Response(
        "﻿" + buffer.getvalue(),  # BOM agar Excel membaca UTF-8 dengan benar
        mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{nama_file}"'},
    )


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
    if len(password) > MAX_PASSWORD_LEN:
        return _auth_error(f"Kata sandi maksimal {MAX_PASSWORD_LEN} karakter.", 400, field="password")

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
    # Selalu memeriksa hash (palsu jika email tak ada) agar waktu respons tidak membocorkan akun.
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
    app.run(debug=os.environ.get("FLASK_DEBUG", "0") == "1")
