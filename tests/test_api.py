from datetime import date, timedelta

from conftest import PROFIL

HARI_INI = date.today().isoformat()


def makanan(nama="Nasi Putih", kalori=200, **extra):
    return {"nama": nama, "kalori": kalori, "karbo": 40, "protein": 4, "lemak": 1,
            "urtJumlah": 1, "urtSatuan": "piring", **extra}


# ---------- Halaman & dasar ----------

def test_halaman_utama_dan_health(client):
    assert client.get("/").status_code == 200
    assert client.get("/api/health").get_json() == {"status": "ok"}


def test_header_keamanan_dan_error_json(client):
    res = client.get("/api/tidak-ada")
    assert res.status_code == 404
    assert res.get_json()["status"] == "error"
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert res.headers["Cache-Control"] == "no-store"


# ---------- Kalkulator ----------

def test_hitung_gizi_sukses_dan_gagal(client):
    ok = client.post("/api/hitung-gizi", json=PROFIL)
    assert ok.status_code == 200 and ok.get_json()["data"]["bmr"] == 1370
    for rusak in ({**PROFIL, "bb": "abc"}, {**PROFIL, "gender": "x"}, {**PROFIL, "tb": 10}, {}):
        assert client.post("/api/hitung-gizi", json=rusak).status_code == 400


def test_penukar_dbmp_api(client):
    f1 = {"gram": 100, "kalori": 130, "karbo": 28, "protein": 2.7, "lemak": 0.3, "urtJumlah": 1, "urtSatuan": "piring"}
    f2 = {"gram": 100, "kalori": 77, "karbo": 17, "protein": 2, "lemak": 0.1, "urtJumlah": 1, "urtSatuan": "buah"}
    ok = client.post("/api/penukar-dbmp", json={"f1": f1, "f2": f2, "multiplier": 1, "kriteria": "karbo"})
    assert ok.status_code == 200 and ok.get_json()["data"]["berat_pengganti"] == 165
    assert client.post("/api/penukar-dbmp", json={"f1": f1, "f2": "x", "multiplier": 1, "kriteria": "karbo"}).status_code == 400
    assert client.post("/api/penukar-dbmp", json={"f1": f1, "f2": f2, "multiplier": 0, "kriteria": "karbo"}).status_code == 400


# ---------- Autentikasi ----------

def test_register_login_logout_dan_me(client):
    assert client.get("/api/me").get_json() == {"authenticated": False}
    data = {"email": "A@Contoh.ID ", "nama": "Ani", "password": "panjang123"}
    res = client.post("/api/register", json=data)
    assert res.status_code == 201 and res.get_json()["user"]["email"] == "a@contoh.id"
    assert client.get("/api/me").get_json()["authenticated"] is True
    client.post("/api/logout")
    assert client.get("/api/me").get_json()["authenticated"] is False
    assert client.post("/api/login", json={"email": "a@contoh.id", "password": "panjang123"}).status_code == 200
    assert client.post("/api/register", json=data).status_code == 409


def test_register_validasi(client):
    assert client.post("/api/register", json={"email": "bukan-email", "nama": "A", "password": "panjang123"}).status_code == 400
    assert client.post("/api/register", json={"email": "a@b.id", "nama": "", "password": "panjang123"}).status_code == 400
    assert client.post("/api/register", json={"email": "a@b.id", "nama": "A", "password": "pendek"}).status_code == 400
    assert client.post("/api/register", data="bukan json").status_code == 400


def test_password_disimpan_sebagai_hash(client):
    import database

    client.post("/api/register", json={"email": "hash@contoh.id", "nama": "Hash", "password": "rahasia-banget"})
    tersimpan = database.ambil_pengguna_by_email("hash@contoh.id")["password_hash"]
    assert "rahasia-banget" not in tersimpan
    assert tersimpan.startswith(("scrypt:", "pbkdf2:"))


def test_login_salah_dan_pembatasan_percobaan(client):
    client.post("/api/register", json={"email": "b@contoh.id", "nama": "Budi", "password": "panjang123"})
    client.post("/api/logout")
    for _ in range(5):
        assert client.post("/api/login", json={"email": "b@contoh.id", "password": "salah-salah"}).status_code == 401
    # Percobaan ke-6 diblokir meskipun kata sandi benar.
    assert client.post("/api/login", json={"email": "b@contoh.id", "password": "panjang123"}).status_code == 429


# ---------- Otorisasi ----------

def test_endpoint_privat_butuh_login(client):
    for method, url in [("get", "/api/profile"), ("get", "/api/daily-logs"), ("get", "/api/reports"),
                        ("get", "/api/export.csv"), ("delete", "/api/daily-logs/1"), ("delete", "/api/custom-foods/1")]:
        assert getattr(client, method)(url).status_code == 401, url
    assert client.post("/api/daily-logs", json=makanan()).status_code == 401
    assert client.post("/api/custom-foods", json={}).status_code == 401


# ---------- Profil ----------

def test_simpan_dan_ambil_profil(akun):
    res = akun.post("/api/profile", json={**PROFIL, "nama_panggilan": "Nia"})
    assert res.status_code == 200
    profil = akun.get("/api/profile").get_json()["profile"]
    assert profil["nama_panggilan"] == "Nia" and profil["target_kalori"] == 2124
    assert akun.post("/api/profile", json={**PROFIL, "usia": 5}).status_code == 400


# ---------- Jurnal harian ----------

def test_tambah_ambil_hapus_jurnal(akun):
    res = akun.post("/api/daily-logs", json={**makanan(), "logDate": HARI_INI})
    assert res.status_code == 201
    entry_id = res.get_json()["entry"]["id"]
    assert len(akun.get(f"/api/daily-logs?date={HARI_INI}").get_json()["logs"]) == 1
    assert akun.delete(f"/api/daily-logs/{entry_id}").get_json()["deleted"] is True
    assert akun.get(f"/api/daily-logs?date={HARI_INI}").get_json()["logs"] == []


def test_jurnal_validasi_input(akun):
    for rusak in (makanan(kalori=0), makanan(kalori=-5), makanan(kalori="abc"), makanan(kalori=10**6),
                  {**makanan(), "nama": "  "}, makanan(karbo=-1)):
        assert akun.post("/api/daily-logs", json=rusak).status_code == 400


def test_reset_jurnal_hari_ini(akun):
    akun.post("/api/daily-logs", json=makanan())
    akun.post("/api/daily-logs", json=makanan("Tempe", 150))
    akun.delete(f"/api/daily-logs?date={HARI_INI}")
    assert akun.get(f"/api/daily-logs?date={HARI_INI}").get_json()["logs"] == []


def test_data_antar_pengguna_terisolasi(client):
    client.post("/api/register", json={"email": "satu@x.id", "nama": "Satu", "password": "panjang123"})
    log_id = client.post("/api/daily-logs", json=makanan()).get_json()["entry"]["id"]
    client.post("/api/logout")
    client.post("/api/register", json={"email": "dua@x.id", "nama": "Dua", "password": "panjang123"})
    assert client.get(f"/api/daily-logs?date={HARI_INI}").get_json()["logs"] == []
    assert client.delete(f"/api/daily-logs/{log_id}").get_json()["deleted"] is False


# ---------- Menu kustom ----------

MENU = {"nama": "Soto Betawi", "kategori": "Lauk Hewani", "gram": 250, "urtJumlah": 1, "urtSatuan": "mangkuk",
        "kalori": 320, "karbo": 15, "protein": 18, "lemak": 20}


def test_menu_kustom_crud(akun):
    res = akun.post("/api/custom-foods", json=MENU)
    assert res.status_code == 201
    item = res.get_json()["item"]
    assert item["dbmp"] == "II_Protein_Hewani"
    assert len(akun.get("/api/custom-foods").get_json()["data"]) == 1
    assert akun.delete(f"/api/custom-foods/{item['db_id']}").get_json()["deleted"] is True
    assert akun.get("/api/custom-foods").get_json()["data"] == []


def test_menu_kustom_validasi(akun):
    for rusak in ({**MENU, "kategori": "Ngawur"}, {**MENU, "kalori": 0}, {**MENU, "nama": ""}, {**MENU, "gram": "x"}):
        assert akun.post("/api/custom-foods", json=rusak).status_code == 400


# ---------- Laporan & ekspor ----------

def test_laporan_mingguan_dengan_target(akun):
    akun.post("/api/profile", json=PROFIL)  # target 2124 kkal
    kemarin = (date.today() - timedelta(days=1)).isoformat()
    akun.post("/api/daily-logs", json={**makanan(kalori=2100), "logDate": HARI_INI})
    akun.post("/api/daily-logs", json={**makanan(kalori=1000), "logDate": kemarin})
    res = akun.get(f"/api/reports?period=weekly&end={HARI_INI}")
    assert res.status_code == 200
    r = res.get_json()["report"]
    assert r["jumlah_hari"] == 7 and r["hari_tercatat"] == 2
    assert r["target_kalori"] == 2124 and r["skor_kepatuhan"] == 50
    assert r["streak"] == 2
    assert r["hari"][-1]["status"] == "sesuai" and r["hari"][-2]["status"] == "kurang"


def test_laporan_parameter_dan_bulanan(akun):
    assert akun.get("/api/reports?period=tahunan").status_code == 400
    r = akun.get("/api/reports?period=monthly&end=bukan-tanggal").get_json()["report"]
    assert r["jumlah_hari"] == 30 and r["tanggal_akhir"] == HARI_INI  # tanggal salah -> hari ini


def test_ekspor_csv(akun):
    akun.post("/api/daily-logs", json={**makanan("Nasi, Goreng"), "logDate": HARI_INI})
    res = akun.get(f"/api/export.csv?period=weekly&end={HARI_INI}")
    assert res.status_code == 200 and res.mimetype == "text/csv"
    assert "attachment" in res.headers["Content-Disposition"]
    teks = res.get_data(as_text=True)
    assert teks.startswith("﻿tanggal,makanan") and '"Nasi, Goreng"' in teks
