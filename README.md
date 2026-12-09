**Aplikasi web pelacak nutrisi dan penukar pangan berbasis makanan Indonesia.**
Proyek Kelompok 4 — Dasar-Dasar Pemrograman 1 (Kelas G), Fakultas Ilmu Komputer Universitas Indonesia, Semester Gasal 2026/2027.

| Anggota | NPM |
|---|---|
| Blessing Bara Christian | 2606887582 |
| Najwa Salsabila Hendri | 2606859881 |
| Khayla Berries | 2606859433 |

![Tests](https://github.com/najwasalsabilahendri/Kelompok-4-DDP1G/actions/workflows/tests.yml/badge.svg)

---

## 1. Masalah yang Diangkat

Banyak orang ingin makan lebih sehat, tetapi terbentur tiga hal yang sehari-hari kita temui:

1. **Tidak tahu kebutuhan tubuhnya sendiri.** Berapa kalori, protein, karbohidrat, dan lemak yang sebenarnya dibutuhkan per hari bergantung pada berat, tinggi, usia, gender, aktivitas, dan tujuan.
2. **Aplikasi gizi populer berpusat pada makanan global.** Satuan seperti "1 piring nasi uduk", "1 potong tempe", atau "1 mangkuk soto" jarang tersedia, sehingga pengguna harus menebak-nebak.
3. **Sulit mengganti makanan tanpa merusak target.** Jika bosan dengan nasi, berapa gram kentang atau ubi yang setara? Ahli gizi memakai **Daftar Bahan Makanan Penukar (DBMP)**, tetapi hitungannya manual dan jarang diketahui orang awam.

NutriTrack membantu pengguna **memahami kebutuhan gizi, mencatat asupan harian dengan takaran rumah tangga (URT) lokal, menukar makanan secara setara, dan memantau kepatuhan dari minggu ke minggu**.

## 2. Fitur

| Fitur | Penjelasan |
|---|---|
| **Kalkulator IMT & kebutuhan gizi** | IMT dengan kategori Kemenkes RI, BMR (Mifflin-St Jeor), TDEE, target kalori sesuai tujuan (turun / jaga / naik BB), dan target karbo-protein-lemak. Batas aman minimal 1.200 kkal saat diet. |
| **Penukar pangan cerdas (DBMP)** | Menghitung berat dan URT makanan pengganti yang setara berdasarkan kalori, karbohidrat, atau protein. Otomatis beralih ke kalori bila makanan pengganti nyaris tanpa karbo/protein. |
| **Database pangan Indonesia** | Makanan per kategori (pokok, lauk hewani/nabati, sayur, buah, camilan) dengan gizi per takaran URT, bisa dicari dan difilter. |
| **Menu kustom** | Pengguna menambah makanan sendiri; tersimpan per akun. |
| **Jurnal makanan harian** | Cincin kalori dan progres makro real-time; entri dapat dihapus atau direset. |
| **Akun & keamanan** | Daftar/masuk dengan email; kata sandi di-hash, sesi bercookie `HttpOnly`, pembatasan percobaan login. |
| **Laporan 7 / 30 hari** | Grafik kalori harian vs target, skor kepatuhan, streak pencatatan, distribusi makronutrien, dan saran otomatis berbasis aturan. |
| **Ekspor CSV** | Unduh jurnal sebagai CSV (aman dari CSV injection, kompatibel Excel). |

## 3. Teknologi dan Konsep di Luar Materi Kelas

Materi kelas mencakup dasar Python (variabel, kontrol alur, fungsi, list/dict, file, OOP dasar). Proyek ini memperluasnya dengan:

| Konsep / teknologi | Di mana dipakai |
|---|---|
| **Flask** (web framework, routing, session, error handler, `after_request`) | `app.py` |
| **REST API & JSON** dengan kode status HTTP yang tepat (200/201/400/401/404/409/429) | `app.py` |
| **SQLite via modul `sqlite3`**: skema relasional, `FOREIGN KEY`, indeks, migrasi kolom aman, `ON CONFLICT DO UPDATE` (upsert), agregasi `GROUP BY` | `database.py` |
| **Hashing kata sandi** (Werkzeug scrypt/pbkdf2), pembanding waktu-konstan, pembatasan laju login dengan `deque` | `app.py` |
| **Type hints**, `from __future__ import annotations`, validasi input berlapis | seluruh modul |
| **Pemisahan logika murni dan I/O** agar mudah diuji | `nutrition_logic.py`, `reports.py` |
| **Pengujian otomatis dengan pytest** (parametrize, fixture, Flask test client, DB sementara) + **GitHub Actions CI** | `tests/`, `.github/workflows/` |
| **Modul `csv`, `io`, `datetime`, `secrets`, `re`** | `app.py`, `reports.py` |
| **Frontend**: HTML, Tailwind CSS (CDN), JavaScript murni (`fetch`, async/await, SVG dibangkitkan lewat kode, IntersectionObserver), Lucide Icons | `templates/index.html` |
| **Deployment serverless** (Vercel + `@vercel/python`) | `vercel.json` |

## 4. Struktur Proyek

```
.
├── app.py                 # Server Flask: halaman, REST API, autentikasi, laporan, CSV
├── database.py            # Akses SQLite: skema, CRUD, query agregasi
├── nutrition_logic.py     # IMT, BMR/TDEE, target makro, penukar DBMP (murni)
├── reports.py             # Ringkasan laporan 7/30 hari, skor, streak, insight (murni)
├── seed_demo.py           # Isi akun demo + data 30 hari untuk demo/video
├── templates/index.html   # Antarmuka (Tailwind + JavaScript)
├── tests/                 # Tes pytest (logika, laporan, API)
├── docs/
│   ├── ARSITEKTUR.md      # Alur data, skema DB, keputusan desain
│   └── NASKAH_VIDEO.md    # Rencana video demonstrasi 15 menit
├── requirements.txt       # Dependensi runtime
├── requirements-dev.txt   # + pytest
├── vercel.json            # Konfigurasi deployment
└── .env.example           # Contoh variabel lingkungan
```

## 5. Menjalankan Secara Lokal

Butuh **Python 3.10+**.

```bash
git clone https://github.com/najwasalsabilahendri/Kelompok-4-DDP1G.git
cd Kelompok-4-DDP1G

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt

export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"   # Windows PowerShell: $env:SECRET_KEY="isi-string-acak"
python app.py                      # buka http://127.0.0.1:5000
```

Isi data contoh agar laporan langsung terlihat (opsional):

```bash
python seed_demo.py --reset        # masuk dengan demo@nutritrack.id / demo12345
```

Jalankan tes:

```bash
python -m pytest -q
```

> Tanpa `SECRET_KEY`, aplikasi tetap jalan dengan kunci acak sementara (sesi login hilang tiap restart) dan menampilkan peringatan. Kunci rahasia sengaja **tidak** ditulis di kode karena repositori ini publik.

## 6. Referensi API

Semua respons berformat JSON. Endpoint bertanda 🔒 membutuhkan login (kode 401 bila belum).

| Metode & rute | Fungsi |
|---|---|
| `POST /api/register` | Daftar (`email`, `nama`, `password` ≥ 8 karakter) dan langsung masuk |
| `POST /api/login` | Masuk; dibatasi 5 percobaan gagal per 5 menit per (IP, email) |
| `POST /api/logout` · `GET /api/me` | Keluar · status sesi beserta profil, menu kustom, dan jurnal hari ini |
| `POST /api/hitung-gizi` | IMT, BMR, TDEE, dan target makro dari data tubuh |
| `POST /api/penukar-dbmp` | Berat/URT makanan pengganti setara (`f1`, `f2`, `multiplier`, `kriteria`) |
| `GET/POST /api/profile` 🔒 | Ambil / simpan profil gizi (target dihitung ulang di server) |
| `GET/POST /api/custom-foods` · `DELETE /api/custom-foods/<id>` 🔒 | Menu kustom per akun |
| `GET/POST/DELETE /api/daily-logs` · `DELETE /api/daily-logs/<id>` 🔒 | Jurnal harian (`?date=YYYY-MM-DD`) |
| `GET /api/reports?period=weekly\|monthly&end=YYYY-MM-DD` 🔒 | Laporan: deret harian, rata-rata, skor, streak, makro, saran |
| `GET /api/export.csv?period=weekly\|monthly` 🔒 | Unduh jurnal CSV |
| `GET /api/health` | Pemeriksaan status server |

## 7. Cara Kerja Singkat

- **IMT** = BB / TB² (m). **BMR** (Mifflin-St Jeor) = 10·BB + 6,25·TB − 5·usia + 5 (laki-laki) atau −161 (perempuan). **TDEE** = BMR × faktor aktivitas.
- **Target kalori**: TDEE − 500 (turun BB, minimal 1.200), TDEE (jaga), TDEE + 300 (naik). Distribusi energi 50% karbo / 20% protein / 30% lemak.
- **Penukar**: berat pengganti = berat asal × (kandungan zat asal ÷ kandungan zat pengganti per gram), lalu dikonversi ke URT dan dibulatkan ke 0,25.
- **Skor kepatuhan** = persentase hari tercatat dengan kalori 90–110% target.

Penjelasan lebih dalam (alur data, skema tabel, keputusan desain) ada di [`docs/ARSITEKTUR.md`](docs/ARSITEKTUR.md).

## 8. Keterbatasan yang Perlu Diketahui

- **Bukan alat medis.** Hasil bersifat estimasi umum dan tidak menggantikan konsultasi dokter atau ahli gizi, terutama untuk kondisi seperti diabetes atau gangguan makan.
- **Email belum diverifikasi** dan belum ada fitur lupa kata sandi; cocok untuk demo dan tugas, bukan data sensitif produksi.
- **Penyimpanan di Vercel bersifat sementara.** Filesystem Vercel hanya dapat ditulis di `/tmp` dan dapat dihapus kapan saja, sehingga SQLite di sana akan reset. Untuk penggunaan nyata, jalankan di server dengan disk persisten atau ganti ke database terkelola (mis. PostgreSQL); lapisan `database.py` sudah terpisah sehingga penggantian terlokalisasi.
- Nilai gizi bersifat perkiraan per takaran URT dan dapat berbeda antar resep/produk.

## 9. Pengembangan Lanjutan

Verifikasi email dan pemulihan kata sandi, impor data gizi lengkap (mis. Tabel Komposisi Pangan Indonesia), serta pemindaian barcode kemasan.
