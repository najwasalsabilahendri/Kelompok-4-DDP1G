import sqlite3
import os


DB_NAME = "/tmp/nutritrack.db" if os.environ.get("VERCEL") else "nutritrack.db"


def get_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Membuat tabel SQLite untuk menu kustom dan jurnal harian jika belum ada."""
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS custom_foods (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nama TEXT NOT NULL,
                kategori TEXT NOT NULL,
                gram REAL NOT NULL,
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
        conn.commit()


def tambah_menu_kustom(data: dict) -> int:
    with get_connection() as conn:
        cursor = conn.execute(
            """INSERT INTO custom_foods (nama, kategori, gram, urt_jumlah, urt_satuan, kalori, karbo, protein, lemak)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                data["nama"], data["kategori"], data["gram"], data["urtJumlah"],
                data["urtSatuan"], data["kalori"], data["karbo"], data["protein"], data["lemak"]
            ),
        )
        conn.commit()
        return cursor.lastrowid


def ambil_semua_menu_kustom() -> list:
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM custom_foods ORDER BY id DESC").fetchall()
        return [dict(row) for row in rows]


# ---------- Pengguna (login email) ----------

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
