import os
import sqlite3


def db_path() -> str:
    """Lokasi berkas SQLite.

    Urutan prioritas: variabel NUTRITRACK_DB, /tmp saat berjalan di Vercel
    (filesystem lain bersifat read-only), lalu nutritrack.db di folder kerja.
    """
    if os.environ.get("NUTRITRACK_DB"):
        return os.environ["NUTRITRACK_DB"]
    return "/tmp/nutritrack.db" if os.environ.get("VERCEL") else "nutritrack.db"


# Path yang skemanya sudah dipastikan ada di proses ini (hindari DDL di tiap koneksi).
_schema_ready: set[str] = set()

CATEGORY_TO_DBMP = {
    "Makanan Pokok": ("I_Karbohidrat", "Golongan I: Karbohidrat"),
    "Lauk Hewani": ("II_Protein_Hewani", "Golongan II: Protein Hewani"),
    "Lauk Nabati": ("III_Protein_Nabati", "Golongan III: Protein Nabati"),
    "Sayuran": ("IV_Sayuran", "Golongan IV: Sayuran"),
    "Buah-buahan": ("V_Buah", "Golongan V: Buah-buahan"),
    "Minuman & Camilan": ("VI_Susu_Lemak", "Golongan VI: Camilan & Lemak"),
}


def _ensure_column(conn: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    cols = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def _ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL UNIQUE,
            nama TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_login TIMESTAMP
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS user_profiles (
            user_id INTEGER PRIMARY KEY,
            nama_panggilan TEXT,
            gender TEXT NOT NULL,
            usia INTEGER NOT NULL,
            bb REAL NOT NULL,
            tb REAL NOT NULL,
            aktivitas REAL NOT NULL,
            tujuan TEXT NOT NULL,
            fokus TEXT,
            imt REAL NOT NULL,
            kategori_imt TEXT NOT NULL,
            bmr INTEGER NOT NULL,
            tdee INTEGER NOT NULL,
            target_kalori INTEGER NOT NULL,
            karbo_g INTEGER NOT NULL,
            protein_g INTEGER NOT NULL,
            lemak_g INTEGER NOT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS custom_foods (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            nama TEXT NOT NULL,
            kategori TEXT NOT NULL,
            gram REAL NOT NULL,
            unit_satuan TEXT DEFAULT 'g',
            urt_jumlah REAL NOT NULL,
            urt_satuan TEXT NOT NULL,
            kalori REAL NOT NULL,
            karbo REAL NOT NULL,
            protein REAL NOT NULL,
            lemak REAL NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS daily_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            log_date TEXT,
            nama TEXT NOT NULL,
            urt_jumlah REAL NOT NULL,
            urt_satuan TEXT NOT NULL,
            kalori REAL NOT NULL,
            karbo REAL NOT NULL,
            protein REAL NOT NULL,
            lemak REAL NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    # Migrasi aman jika tabel lama sudah terlanjur dibuat tanpa kolom user_id / unit_satuan / log_date
    _ensure_column(conn, "custom_foods", "user_id", "INTEGER")
    _ensure_column(conn, "custom_foods", "unit_satuan", "TEXT DEFAULT 'g'")
    _ensure_column(conn, "daily_logs", "user_id", "INTEGER")
    _ensure_column(conn, "daily_logs", "log_date", "TEXT")

    # Indeks untuk query per pengguna dan per tanggal (laporan, jurnal harian).
    conn.execute("CREATE INDEX IF NOT EXISTS idx_daily_logs_user_date ON daily_logs (user_id, log_date)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_custom_foods_user ON custom_foods (user_id)")
    conn.commit()


def get_connection() -> sqlite3.Connection:
    path = db_path()
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    if path not in _schema_ready:
        _ensure_schema(conn)
        _schema_ready.add(path)
    return conn


def init_db() -> None:
    """Membuat seluruh tabel SQLite jika belum ada."""
    with get_connection():
        pass


# ---------- Menu Kustom ----------

def _format_custom_food(row: sqlite3.Row) -> dict:
    item = dict(row)
    dbmp_code, dbmp_label = CATEGORY_TO_DBMP.get(
        item["kategori"], ("I_Karbohidrat", "Golongan I: Karbohidrat")
    )
    return {
        "id": f"custom_{item['id']}",
        "db_id": item["id"],
        "nama": item["nama"],
        "kategori": item["kategori"],
        "dbmp": dbmp_code,
        "dbmpLabel": dbmp_label,
        "gram": float(item["gram"]),
        "unitSatuan": item.get("unit_satuan") or "g",
        "urtJumlah": float(item["urt_jumlah"]),
        "urtSatuan": item["urt_satuan"],
        "kalori": float(item["kalori"]),
        "karbo": float(item["karbo"]),
        "protein": float(item["protein"]),
        "lemak": float(item["lemak"]),
        "isCustom": True,
    }


def tambah_menu_kustom(data: dict, user_id: int | None = None) -> dict:
    with get_connection() as conn:
        cursor = conn.execute(
            """INSERT INTO custom_foods
               (user_id, nama, kategori, gram, unit_satuan, urt_jumlah, urt_satuan, kalori, karbo, protein, lemak)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                user_id,
                data["nama"],
                data["kategori"],
                float(data["gram"]),
                data.get("unitSatuan") or "g",
                float(data["urtJumlah"]),
                data["urtSatuan"],
                float(data["kalori"]),
                float(data["karbo"]),
                float(data["protein"]),
                float(data["lemak"]),
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM custom_foods WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return _format_custom_food(row)


def ambil_semua_menu_kustom(user_id: int | None = None) -> list[dict]:
    with get_connection() as conn:
        if user_id is not None:
            rows = conn.execute(
                "SELECT * FROM custom_foods WHERE user_id = ? ORDER BY id DESC",
                (user_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM custom_foods WHERE user_id IS NULL ORDER BY id DESC"
            ).fetchall()
        return [_format_custom_food(row) for row in rows]


def hapus_menu_kustom(db_id: int, user_id: int) -> bool:
    with get_connection() as conn:
        cursor = conn.execute(
            "DELETE FROM custom_foods WHERE id = ? AND user_id = ?",
            (db_id, user_id),
        )
        conn.commit()
        return cursor.rowcount > 0


# ---------- Profil Gizi Per Pengguna ----------

def simpan_profil_gizi(user_id: int, profil: dict) -> dict:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO user_profiles (
                user_id, nama_panggilan, gender, usia, bb, tb, aktivitas, tujuan, fokus,
                imt, kategori_imt, bmr, tdee, target_kalori, karbo_g, protein_g, lemak_g, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(user_id) DO UPDATE SET
                nama_panggilan = excluded.nama_panggilan,
                gender = excluded.gender,
                usia = excluded.usia,
                bb = excluded.bb,
                tb = excluded.tb,
                aktivitas = excluded.aktivitas,
                tujuan = excluded.tujuan,
                fokus = excluded.fokus,
                imt = excluded.imt,
                kategori_imt = excluded.kategori_imt,
                bmr = excluded.bmr,
                tdee = excluded.tdee,
                target_kalori = excluded.target_kalori,
                karbo_g = excluded.karbo_g,
                protein_g = excluded.protein_g,
                lemak_g = excluded.lemak_g,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                user_id,
                profil.get("nama_panggilan", ""),
                profil["gender"],
                int(profil["usia"]),
                float(profil["bb"]),
                float(profil["tb"]),
                float(profil["aktivitas"]),
                profil["tujuan"],
                profil.get("fokus", ""),
                float(profil["imt"]),
                profil["kategori_imt"],
                int(profil["bmr"]),
                int(profil["tdee"]),
                int(profil["target_kalori"]),
                int(profil["karbo_g"]),
                int(profil["protein_g"]),
                int(profil["lemak_g"]),
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM user_profiles WHERE user_id = ?", (user_id,)).fetchone()
        return dict(row)


def ambil_profil_gizi(user_id: int) -> dict | None:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM user_profiles WHERE user_id = ?", (user_id,)).fetchone()
        return dict(row) if row else None


# ---------- Jurnal Makanan Harian Per Pengguna ----------

def _format_daily_log(row: sqlite3.Row) -> dict:
    item = dict(row)
    return {
        "id": item["id"],
        "nama": item["nama"],
        "urtJumlah": float(item["urt_jumlah"]),
        "urtSatuan": item["urt_satuan"],
        "kalori": float(item["kalori"]),
        "karbo": float(item["karbo"]),
        "protein": float(item["protein"]),
        "lemak": float(item["lemak"]),
        "logDate": item["log_date"],
    }


def tambah_log_harian(user_id: int, data: dict, log_date: str) -> dict:
    with get_connection() as conn:
        cursor = conn.execute(
            """INSERT INTO daily_logs
               (user_id, log_date, nama, urt_jumlah, urt_satuan, kalori, karbo, protein, lemak)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                user_id,
                log_date,
                data["nama"],
                float(data.get("urtJumlah", 1)),
                data.get("urtSatuan", "porsi"),
                float(data["kalori"]),
                float(data.get("karbo", 0)),
                float(data.get("protein", 0)),
                float(data.get("lemak", 0)),
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM daily_logs WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return _format_daily_log(row)


def ambil_log_harian(user_id: int, log_date: str) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM daily_logs WHERE user_id = ? AND log_date = ? ORDER BY id DESC",
            (user_id, log_date),
        ).fetchall()
        return [_format_daily_log(row) for row in rows]


def hapus_log_harian(log_id: int, user_id: int) -> bool:
    with get_connection() as conn:
        cursor = conn.execute(
            "DELETE FROM daily_logs WHERE id = ? AND user_id = ?",
            (log_id, user_id),
        )
        conn.commit()
        return cursor.rowcount > 0


def ambil_total_harian(user_id: int, tanggal_awal: str, tanggal_akhir: str) -> list[dict]:
    """Total kalori & makronutrien per hari (agregasi SQL) untuk rentang tanggal inklusif."""
    with get_connection() as conn:
        rows = conn.execute(
            """SELECT log_date,
                      SUM(kalori)  AS kalori,
                      SUM(karbo)   AS karbo,
                      SUM(protein) AS protein,
                      SUM(lemak)   AS lemak
               FROM daily_logs
               WHERE user_id = ? AND log_date BETWEEN ? AND ?
               GROUP BY log_date
               ORDER BY log_date""",
            (user_id, tanggal_awal, tanggal_akhir),
        ).fetchall()
        return [dict(row) for row in rows]


def ambil_tanggal_tercatat(user_id: int) -> set[str]:
    """Semua tanggal yang memiliki setidaknya satu catatan (untuk menghitung streak)."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT DISTINCT log_date FROM daily_logs WHERE user_id = ? AND log_date IS NOT NULL",
            (user_id,),
        ).fetchall()
        return {row["log_date"] for row in rows}


def ambil_log_rentang(user_id: int, tanggal_awal: str, tanggal_akhir: str) -> list[dict]:
    """Seluruh catatan jurnal pada rentang tanggal inklusif, terurut kronologis."""
    with get_connection() as conn:
        rows = conn.execute(
            """SELECT * FROM daily_logs
               WHERE user_id = ? AND log_date BETWEEN ? AND ?
               ORDER BY log_date, id""",
            (user_id, tanggal_awal, tanggal_akhir),
        ).fetchall()
        return [_format_daily_log(row) for row in rows]


def reset_log_harian(user_id: int, log_date: str) -> None:
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM daily_logs WHERE user_id = ? AND log_date = ?",
            (user_id, log_date),
        )
        conn.commit()


# ---------- Pengguna (Login Email) ----------

def buat_pengguna(email: str, nama: str, password_hash: str) -> dict | None:
    """Buat pengguna baru. Mengembalikan None bila email sudah terdaftar."""
    try:
        with get_connection() as conn:
            cursor = conn.execute(
                "INSERT INTO users (email, nama, password_hash) VALUES (?, ?, ?)",
                (email, nama, password_hash),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM users WHERE id = ?", (cursor.lastrowid,)).fetchone()
    except sqlite3.IntegrityError:
        return None
    return dict(row)


def ambil_pengguna_by_email(email: str) -> dict | None:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    return dict(row) if row else None


def ambil_pengguna_by_id(user_id: int) -> dict | None:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return dict(row) if row else None


def catat_login(user_id: int) -> None:
    with get_connection() as conn:
        conn.execute("UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = ?", (user_id,))
        conn.commit()
