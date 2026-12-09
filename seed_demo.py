"""Mengisi database dengan akun demo + jurnal 30 hari agar laporan langsung terlihat.

Pemakaian:
    python seed_demo.py                 # akun demo@nutritrack.id / demo12345
    python seed_demo.py --reset         # hapus akun demo lama lalu buat ulang

Data dibangkitkan acak tetapi deterministik (seed tetap) supaya demo bisa diulang.
"""

from __future__ import annotations

import argparse
import random
from datetime import date, timedelta

from werkzeug.security import generate_password_hash

from database import (
    buat_pengguna,
    ambil_pengguna_by_email,
    get_connection,
    init_db,
    simpan_profil_gizi,
    tambah_log_harian,
)
from nutrition_logic import hitung_imt_dan_target

HARI_LUPA = {9, 17, 24}  # n hari lalu yang tidak dicatat
EMAIL, PASSWORD, NAMA = "demo@nutritrack.id", "demo12345", "Mahasiswa Demo"

# (nama, porsi, satuan, kalori, karbo, protein, lemak)
MENU = {
    "sarapan": [
        ("Nasi Uduk + Telur Dadar", 1, "piring", 580, 72, 18, 24),
        ("Bubur Ayam", 1, "mangkuk", 440, 62, 16, 14),
        ("Roti Gandum + Telur Rebus", 2, "lembar", 350, 45, 16, 12),
    ],
    "siang": [
        ("Nasi Putih + Ayam Goreng + Sayur Asem", 1, "porsi", 790, 95, 35, 30),
        ("Gado-gado + Lontong", 1, "porsi", 630, 75, 20, 28),
        ("Nasi + Tempe Orek + Capcay", 1, "porsi", 650, 90, 22, 22),
    ],
    "malam": [
        ("Nasi + Ikan Bakar + Lalapan", 1, "porsi", 575, 70, 38, 16),
        ("Mie Goreng", 1, "piring", 675, 85, 16, 30),
        ("Soto Ayam + Nasi", 1, "mangkuk", 530, 68, 28, 16),
    ],
    "camilan": [
        ("Pisang", 1, "buah", 110, 27, 1, 0),
        ("Es Teh Manis", 1, "gelas", 90, 22, 0, 0),
        ("Gorengan (Bakwan)", 2, "buah", 235, 24, 3, 14),
        ("Kopi Susu Gula Aren", 1, "gelas", 190, 28, 4, 7),
    ],
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Isi data demo NutriTrack")
    parser.add_argument("--reset", action="store_true", help="hapus akun demo yang sudah ada")
    args = parser.parse_args()

    init_db()
    if args.reset:
        with get_connection() as conn:
            row = conn.execute("SELECT id FROM users WHERE email = ?", (EMAIL,)).fetchone()
            if row:
                for tabel in ("daily_logs", "custom_foods", "user_profiles"):
                    conn.execute(f"DELETE FROM {tabel} WHERE user_id = ?", (row["id"],))
                conn.execute("DELETE FROM users WHERE id = ?", (row["id"],))
                conn.commit()

    user = ambil_pengguna_by_email(EMAIL) or buat_pengguna(EMAIL, NAMA, generate_password_hash(PASSWORD))
    if user is None:
        raise SystemExit("Gagal membuat akun demo.")

    profil = dict(usia=20, bb=62, tb=168, gender="perempuan", aktivitas=1.55, tujuan="pertahankan_bb")
    simpan_profil_gizi(
        user["id"],
        {"nama_panggilan": "Demo", "fokus": "Jurnal Nutrisi Harian (URT)", **profil, **hitung_imt_dan_target(**profil)},
    )

    rng = random.Random(2026)
    hari_ini = date.today()
    jumlah = 0
    for mundur in range(29, -1, -1):
        tanggal = (hari_ini - timedelta(days=mundur)).isoformat()
        if mundur in HARI_LUPA:  # beberapa hari sengaja kosong agar grafik realistis
            continue
        waktu = ["sarapan", "siang", "malam"] + ["camilan"] * rng.choice([1, 1, 2, 2, 2])
        for sesi in waktu:
            nama, porsi, satuan, kal, karbo, prot, lemak = rng.choice(MENU[sesi])
            tambah_log_harian(
                user["id"],
                {"nama": nama, "urtJumlah": porsi, "urtSatuan": satuan, "kalori": kal,
                 "karbo": karbo, "protein": prot, "lemak": lemak},
                tanggal,
            )
            jumlah += 1

    print(f"Selesai: {jumlah} catatan untuk {EMAIL} (kata sandi: {PASSWORD}).")


if __name__ == "__main__":
    main()
