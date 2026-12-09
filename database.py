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