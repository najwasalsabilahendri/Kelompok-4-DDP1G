# Naskah Video Demonstrasi (maks. 15 menit, target ±12 menit)

Persiapan sebelum merekam:
1. `python seed_demo.py --reset` lalu `python app.py` (agar laporan sudah berisi data).
2. Siapkan satu akun baru untuk didaftarkan secara langsung di video.
3. Buka editor dengan `app.py`, `database.py`, `nutrition_logic.py`, `reports.py` dan folder `tests/`.
4. Bagi peran: **setiap anggota tampil**, karena rubrik menekankan setiap anggota memahami kodenya. Sesuaikan pembagian di bawah dengan kontribusi nyata di riwayat commit.

| Waktu | Bagian | Isi | Pembicara |
|---|---|---|---|
| 0:00–0:45 | Pembuka | Nama proyek, anggota, satu kalimat tujuan. | A |
| 0:45–2:45 | Latar belakang masalah | Tiga masalah: tidak tahu kebutuhan gizi, aplikasi tidak lokal, sulit menukar makanan. Sebutkan siapa penggunanya (mahasiswa, anak kos, orang yang diet). | A |
| 2:45–4:30 | Demo 1: profil & kalkulator | Isi data tubuh → tampil IMT, BMR, TDEE, target makro. Ubah tujuan ke "turun BB" dan tunjukkan batas minimal 1.200 kkal. | B |
| 4:30–6:00 | Demo 2: penukar pangan | Tukar nasi putih → kentang/ubi. Jelaskan kriteria karbo/protein/kalori dan kasus otomatis beralih ke kalori. | B |
| 6:00–7:30 | Demo 3: akun & jurnal | Daftar akun, catat 2–3 makanan, tambah menu kustom, lihat cincin kalori berubah; tunjukkan data tetap ada setelah refresh dan logout-login. | C |
| 7:30–9:00 | Demo 4: laporan | Masuk akun demo → bagian Laporan: 7 vs 30 hari, skor kepatuhan, streak, distribusi makro, saran. Unduh CSV dan buka di Excel. | C |
| 9:00–11:30 | Arsitektur kode | Tampilkan diagram di `docs/ARSITEKTUR.md`. Jelaskan pemisahan logika murni vs I/O, lalu telusuri satu permintaan (mis. tambah jurnal) dari JavaScript → `app.py` → `database.py` → SQLite. | A, B, C bergantian |
| 11:30–13:00 | Konsep baru di luar kelas | Flask & REST, SQLite + `GROUP BY`, hashing kata sandi, rate limiting, pytest + CI. Jalankan `pytest` langsung di layar. | A |
| 13:00–14:00 | Tantangan & pelajaran | Contoh jujur: README awal salah menyebut React; SQLite di Vercel bersifat sementara; kunci rahasia tidak boleh di repo; bagaimana kalian memperbaikinya. | B |
| 14:00–14:45 | Penutup | Dampak, keterbatasan (bukan alat medis), rencana lanjutan. | C |

## Tips agar nilai video maksimal
- Tampilkan **riwayat commit** (tab Insights/Contributors di GitHub) sebentar untuk membuktikan kontribusi semua anggota.
- Jelaskan *mengapa*, bukan hanya *apa*: mengapa hash kata sandi, mengapa target dihitung di server, mengapa validasi berlapis.
- Bila memakai bantuan AI/LLM, katakan terbuka bagian mana yang dibantu dan tunjukkan bahwa kalian bisa menjelaskan serta memodifikasinya.
- Rekam layar minimal 1080p, suara jelas, dan cek durasi ≤ 15 menit sebelum unggah ke YouTube (setel *Unlisted* atau *Public* sesuai ketentuan).

## Latihan pertanyaan pemahaman (tiap anggota harus bisa menjawab)
1. Mengapa `login` tetap memanggil `check_password_hash` saat email tidak ditemukan?
2. Apa beda `hitung_imt_dan_target` dan endpoint `/api/hitung-gizi`? Mengapa logikanya dipisah dari Flask?
3. Bagaimana `GROUP BY log_date` bekerja, dan mengapa hari tanpa catatan diisi di `ringkas_laporan`, bukan di SQL?
4. Apa itu `ON CONFLICT DO UPDATE` pada `simpan_profil_gizi`?
5. Mengapa SQLite di Vercel tidak cocok untuk produksi, dan apa alternatifnya?
6. Apa risiko CSV injection dan bagaimana `_netralkan_rumus` mencegahnya?
7. Bagaimana streak dihitung dan mengapa hari ini yang kosong tidak langsung memutusnya?
