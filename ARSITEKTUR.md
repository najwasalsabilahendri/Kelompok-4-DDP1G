# Arsitektur NutriTrack

## 1. Gambaran Umum

```mermaid
flowchart LR
    B[Browser<br/>HTML + Tailwind + JavaScript] -- "fetch (JSON)" --> F[app.py<br/>Flask: routing, sesi, validasi]
    F --> N[nutrition_logic.py<br/>IMT, TDEE, penukar DBMP]
    F --> R[reports.py<br/>skor, streak, insight]
    F --> D[database.py<br/>sqlite3]
    D --> S[(nutritrack.db<br/>SQLite)]
```

Prinsip utama: **logika murni dipisahkan dari I/O.** `nutrition_logic.py` dan `reports.py` hanya menerima dan mengembalikan dict/angka (tanpa Flask, tanpa SQL), sehingga dapat diuji tanpa server atau database. `database.py` adalah satu-satunya modul yang menulis SQL. `app.py` hanya menyambungkan keduanya dan menangani HTTP.

## 2. Skema Database

```mermaid
erDiagram
    users ||--o| user_profiles : "1 profil"
    users ||--o{ custom_foods : "menu kustom"
    users ||--o{ daily_logs : "jurnal"
    users {
        int id PK
        text email UK
        text nama
        text password_hash
        timestamp last_login
    }
    user_profiles {
        int user_id PK,FK
        real bb
        real tb
        int usia
        int target_kalori
        int karbo_g
        int protein_g
        int lemak_g
    }
    custom_foods {
        int id PK
        int user_id
        text nama
        text kategori
        real kalori
    }
    daily_logs {
        int id PK
        int user_id
        text log_date
        text nama
        real kalori
    }
```

Catatan: indeks `idx_daily_logs_user_date (user_id, log_date)` mempercepat jurnal harian dan laporan. Tabel lama dimigrasi aman lewat `_ensure_column` (menambah kolom bila belum ada).

## 3. Alur Utama

**Login & sesi.** `POST /api/login` memeriksa email, membandingkan hash dengan `check_password_hash`, lalu menyimpan `uid` di cookie sesi bertanda tangan (`HttpOnly`, `SameSite=Lax`). Bila email tidak ada, tetap diperiksa terhadap hash palsu agar waktu respons tidak membocorkan keberadaan akun. Lima kegagalan dalam 5 menit untuk pasangan (IP, email) memicu HTTP 429.

**Mencatat makanan.** Frontend mengirim `POST /api/daily-logs` → server memvalidasi tiap angka (`_angka`) → `tambah_log_harian` menyisipkan baris → respons memuat entri berikut `id` → frontend memperbarui cincin kalori lalu menjadwalkan pembaruan laporan (debounce 400 ms).

**Laporan.** `GET /api/reports` → `ambil_total_harian` menjalankan `SUM ... GROUP BY log_date` pada rentang 7/30 hari → `ringkas_laporan` mengisi hari kosong, memberi status tiap hari, menghitung skor, streak, distribusi makro, dan saran → frontend menggambar grafik batang SVG dari JSON tersebut (tanpa library grafik).

## 4. Keputusan Desain

| Keputusan | Alasan |
|---|---|
| Target gizi **dihitung ulang di server** saat profil disimpan | Klien tidak dipercaya; nilai tersimpan selalu konsisten dengan rumus. |
| Validasi input berlapis (tipe, rentang, panjang, daftar nilai valid) | Mencegah data rusak dan error 500; semua kegagalan kembali sebagai 400 dengan pesan jelas. |
| `SECRET_KEY` dari environment, bukan di kode | Repositori publik; kunci yang terlihat memungkinkan pemalsuan cookie sesi. |
| Menu kustom & jurnal **wajib login** | Mencegah penulisan anonim ke data bersama. Pengguna tamu tetap bisa mencoba fitur; menu kustom tamu disimpan di `localStorage`. |
| Sel CSV yang diawali `= + - @` diberi awalan `'` | Mencegah CSV/formula injection saat dibuka di Excel. |
| Grafik SVG dibuat dengan JavaScript sendiri | Tanpa dependensi tambahan, ringan, dan aksesibel (`role="img"`, `<title>` pada tiap batang). |
| SQLite | Tanpa server terpisah, cukup untuk skala tugas; akses terpusat di `database.py` memudahkan migrasi ke PostgreSQL. |

## 5. Pengujian

`python -m pytest -q` menjalankan tes untuk (a) rumus gizi dan penukar (nilai batas, input tidak valid), (b) ringkasan laporan (status harian, streak, hari kosong), dan (c) API ujung ke ujung dengan Flask test client dan database sementara per tes: registrasi, login dan pembatasan percobaan, otorisasi, isolasi data antar pengguna, CRUD, laporan, dan CSV. GitHub Actions menjalankan tes yang sama pada Python 3.10 dan 3.12 di setiap push.
