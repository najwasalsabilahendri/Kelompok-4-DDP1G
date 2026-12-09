import pytest

from nutrition_logic import hitung_imt_dan_target, hitung_penukar_dbmp, kategori_imt

NASI = {"gram": 100, "kalori": 130, "karbo": 28, "protein": 2.7, "lemak": 0.3, "urtJumlah": 0.5, "urtSatuan": "gelas"}
KENTANG = {"gram": 100, "kalori": 77, "karbo": 17, "protein": 2, "lemak": 0.1, "urtJumlah": 1, "urtSatuan": "buah"}
AIR = {"gram": 100, "kalori": 0.5, "karbo": 0.2, "protein": 0.1, "lemak": 0, "urtJumlah": 1, "urtSatuan": "gelas"}


@pytest.mark.parametrize(
    "imt,kategori",
    [(16.9, "Kurus Berat"), (17.0, "Kurus Ringan"), (18.4, "Kurus Ringan"), (18.5, "Normal"),
     (25.0, "Normal"), (25.1, "Gemuk Ringan"), (27.0, "Gemuk Ringan"), (27.1, "Gemuk Berat")],
)
def test_batas_kategori_imt(imt, kategori):
    assert kategori_imt(imt).startswith(kategori)


def test_mifflin_st_jeor_perempuan_dan_laki_laki():
    # BMR perempuan: 10*60 + 6.25*165 - 5*20 - 161 = 1370,25
    hasil = hitung_imt_dan_target(20, 60, 165, "perempuan", 1.55, "pertahankan_bb")
    assert hasil["bmr"] == 1370
    assert hasil["tdee"] == round(1370.25 * 1.55)
    assert hasil["imt"] == 22.0
    # Laki-laki selisih +166 dibanding perempuan pada data yang sama.
    laki = hitung_imt_dan_target(20, 60, 165, "laki-laki", 1.55, "pertahankan_bb")
    assert laki["bmr"] - hasil["bmr"] == 166


def test_target_kalori_sesuai_tujuan():
    jaga = hitung_imt_dan_target(25, 70, 170, "laki-laki", 1.375, "pertahankan_bb")
    turun = hitung_imt_dan_target(25, 70, 170, "laki-laki", 1.375, "turun_bb")
    naik = hitung_imt_dan_target(25, 70, 170, "laki-laki", 1.375, "naik_bb")
    assert jaga["target_kalori"] == jaga["tdee"]
    assert turun["target_kalori"] == jaga["tdee"] - 500
    assert naik["target_kalori"] == jaga["tdee"] + 300


def test_target_diet_tidak_di_bawah_batas_aman():
    hasil = hitung_imt_dan_target(60, 40, 150, "perempuan", 1.2, "turun_bb")
    assert hasil["target_kalori"] == 1200


def test_makro_menjumlah_ke_target_kalori():
    h = hitung_imt_dan_target(30, 80, 175, "laki-laki", 1.55, "pertahankan_bb")
    kkal = h["karbo_g"] * 4 + h["protein_g"] * 4 + h["lemak_g"] * 9
    assert abs(kkal - h["target_kalori"]) <= 10  # selisih pembulatan gram


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(usia=14, bb=60, tb=165, gender="perempuan", aktivitas=1.55, tujuan="turun_bb"),
        dict(usia=20, bb=29, tb=165, gender="perempuan", aktivitas=1.55, tujuan="turun_bb"),
        dict(usia=20, bb=60, tb=231, gender="perempuan", aktivitas=1.55, tujuan="turun_bb"),
        dict(usia=20, bb=60, tb=165, gender="lainnya", aktivitas=1.55, tujuan="turun_bb"),
        dict(usia=20, bb=60, tb=165, gender="perempuan", aktivitas=9, tujuan="turun_bb"),
        dict(usia=20, bb=60, tb=165, gender="perempuan", aktivitas=1.55, tujuan="ngawur"),
    ],
)
def test_input_tidak_valid_ditolak(kwargs):
    with pytest.raises(ValueError):
        hitung_imt_dan_target(**kwargs)


def test_penukar_berdasarkan_karbo():
    hasil = hitung_penukar_dbmp(NASI, KENTANG, 1, "karbo")
    # 100 g nasi = 28 g karbo -> kentang 17 g karbo/100 g -> ~164,7 g
    assert hasil["berat_pengganti"] == round(100 * 28 / 17)
    assert hasil["kriteria_digunakan"] == "karbo"
    assert hasil["pengganti"]["karbo"] == pytest.approx(28, abs=0.2)


def test_penukar_dengan_pengali():
    satu = hitung_penukar_dbmp(NASI, KENTANG, 1, "kalori")
    dua = hitung_penukar_dbmp(NASI, KENTANG, 2, "kalori")
    assert dua["berat_asal"] == 2 * satu["berat_asal"]
    assert dua["berat_pengganti"] == pytest.approx(2 * satu["berat_pengganti"], abs=1)


def test_penukar_beralih_ke_kalori_bila_pengganti_miskin_karbo():
    hasil = hitung_penukar_dbmp(NASI, AIR, 1, "karbo")
    assert hasil["kriteria_digunakan"] == "kalori"


def test_urt_pengganti_dibulatkan_seperempat():
    hasil = hitung_penukar_dbmp(NASI, KENTANG, 1, "kalori")
    assert (hasil["urt_pengganti"] * 4) % 1 == 0
    assert hasil["urt_pengganti"] >= 0.25


@pytest.mark.parametrize("kriteria,mult", [("lemak", 1), ("karbo", 0), ("karbo", -1), ("karbo", 101)])
def test_penukar_parameter_tidak_valid(kriteria, mult):
    with pytest.raises(ValueError):
        hitung_penukar_dbmp(NASI, KENTANG, mult, kriteria)


def test_penukar_data_makanan_tidak_lengkap_atau_negatif():
    rusak = {k: v for k, v in KENTANG.items() if k != "karbo"}
    with pytest.raises(ValueError):
        hitung_penukar_dbmp(NASI, rusak, 1, "kalori")
    negatif = {**KENTANG, "kalori": -5}
    with pytest.raises(ValueError):
        hitung_penukar_dbmp(NASI, negatif, 1, "kalori")


def test_penukar_gram_nol_tidak_menyebabkan_pembagian_nol():
    nol = {**KENTANG, "gram": 0}
    with pytest.raises(ValueError):
        hitung_penukar_dbmp(NASI, nol, 1, "kalori")


def test_penukar_menerima_angka_berbentuk_string():
    sebagai_string = {k: (str(v) if k != "urtSatuan" else v) for k, v in KENTANG.items()}
    assert hitung_penukar_dbmp(NASI, sebagai_string, 1, "kalori") == hitung_penukar_dbmp(NASI, KENTANG, 1, "kalori")
