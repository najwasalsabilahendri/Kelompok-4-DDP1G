from __future__ import annotations

GENDER_VALID = ("laki-laki", "perempuan")
TUJUAN_VALID = ("turun_bb", "pertahankan_bb", "naik_bb")
KRITERIA_VALID = ("kalori", "karbo", "protein")

AKTIVITAS_MIN, AKTIVITAS_MAX = 1.0, 2.5
KALORI_MINIMAL_DIET = 1200.0   # batas bawah aman target kalori saat diet
DEFISIT_TURUN_BB = 500.0       # kkal/hari (~0,5 kg per minggu)
SURPLUS_NAIK_BB = 300.0        # kkal/hari

# Porsi energi makronutrien: karbo 50%, protein 20%, lemak 30%.
PORSI_KARBO, PORSI_PROTEIN, PORSI_LEMAK = 0.50, 0.20, 0.30
KKAL_PER_GRAM_KARBO = 4
KKAL_PER_GRAM_PROTEIN = 4
KKAL_PER_GRAM_LEMAK = 9


def kategori_imt(imt: float) -> str:
    """Kategori status gizi berdasarkan IMT (klasifikasi Kemenkes RI)."""
    if imt < 17.0:
        return "Kurus Berat (< 17,0)"
    if imt <= 18.4:
        return "Kurus Ringan (17,0 - 18,4)"
    if imt <= 25.0:
        return "Normal (18,5 - 25,0)"
    if imt <= 27.0:
        return "Gemuk Ringan (25,1 - 27,0)"
    return "Gemuk Berat / Obesitas (> 27,0)"


def hitung_imt_dan_target(
    usia: int, bb: float, tb: float, gender: str, aktivitas: float, tujuan: str
) -> dict:
    """Menghitung IMT, BMR, TDEE, target kalori, dan target makronutrien harian.

    Raises:
        ValueError: jika ada input di luar rentang atau bernilai tidak dikenal.
    """
    if not (15 <= usia <= 100 and 30 <= bb <= 250 and 120 <= tb <= 230):
        raise ValueError("Input di luar rentang valid (Usia 15-100, BB 30-250 kg, TB 120-230 cm).")
    if gender not in GENDER_VALID:
        raise ValueError("Gender harus 'laki-laki' atau 'perempuan'.")
    if tujuan not in TUJUAN_VALID:
        raise ValueError("Tujuan harus salah satu dari: " + ", ".join(TUJUAN_VALID) + ".")
    if not (AKTIVITAS_MIN <= aktivitas <= AKTIVITAS_MAX):
        raise ValueError(f"Faktor aktivitas harus antara {AKTIVITAS_MIN} dan {AKTIVITAS_MAX}.")

    tb_meter = tb / 100.0
    imt = round(bb / (tb_meter ** 2), 1)

    bmr = (10 * bb) + (6.25 * tb) - (5 * usia) + (5 if gender == "laki-laki" else -161)
    tdee = bmr * aktivitas

    if tujuan == "turun_bb":
        target_kalori = max(KALORI_MINIMAL_DIET, tdee - DEFISIT_TURUN_BB)
    elif tujuan == "naik_bb":
        target_kalori = tdee + SURPLUS_NAIK_BB
    else:
        target_kalori = tdee

    return {
        "imt": imt,
        "kategori_imt": kategori_imt(imt),
        "bmr": round(bmr),
        "tdee": round(tdee),
        "target_kalori": round(target_kalori),
        "karbo_g": round((target_kalori * PORSI_KARBO) / KKAL_PER_GRAM_KARBO),
        "protein_g": round((target_kalori * PORSI_PROTEIN) / KKAL_PER_GRAM_PROTEIN),
        "lemak_g": round((target_kalori * PORSI_LEMAK) / KKAL_PER_GRAM_LEMAK),
    }


_FIELD_WAJIB = ("gram", "kalori", "karbo", "protein", "lemak")


def _wajib_angka_positif(makanan: dict, kunci: str, nama: str) -> float:
    try:
        nilai = float(makanan[kunci])
    except (KeyError, TypeError, ValueError):
        raise ValueError(f"Data {nama} tidak lengkap: field '{kunci}' wajib berupa angka.") from None
    if nilai < 0:
        raise ValueError(f"Data {nama} tidak valid: '{kunci}' tidak boleh negatif.")
    return nilai


def hitung_penukar_dbmp(f1: dict, f2: dict, multiplier: float, kriteria: str) -> dict:
    """Menghitung berat dan URT makanan pengganti (F2) yang setara dengan makanan asal (F1).

    Jika kandungan karbo/protein makanan pengganti nyaris nol (< 1 g per takaran),
    kriteria otomatis dialihkan ke kalori agar hasil tidak melonjak tak wajar.
    """
    if kriteria not in KRITERIA_VALID:
        raise ValueError("Kriteria harus salah satu dari: " + ", ".join(KRITERIA_VALID) + ".")
    if not 0 < multiplier <= 100:
        raise ValueError("Pengali porsi harus lebih dari 0 dan maksimal 100.")

    f1 = {k: _wajib_angka_positif(f1, k, "makanan asal") for k in _FIELD_WAJIB}
    f2 = {k: _wajib_angka_positif(f2, k, "makanan pengganti") for k in _FIELD_WAJIB + ("urtJumlah",)}
    if f2["gram"] == 0:
        raise ValueError("Berat takaran makanan pengganti harus lebih dari 0.")

    w1 = f1["gram"] * multiplier
    cal1 = f1["kalori"] * multiplier
    carb1 = f1["karbo"] * multiplier
    prot1 = f1["protein"] * multiplier
    fat1 = f1["lemak"] * multiplier

    kriteria_efektif = kriteria
    if kriteria == "karbo" and f2["karbo"] < 1.0:
        kriteria_efektif = "kalori"
    elif kriteria == "protein" and f2["protein"] < 1.0:
        kriteria_efektif = "kalori"

    if f2[kriteria_efektif] <= 0:
        raise ValueError("Makanan pengganti tidak memiliki kandungan untuk kriteria yang dipilih.")

    if kriteria_efektif == "karbo":
        w2 = w1 * (f1["karbo"] / f2["karbo"])
    elif kriteria_efektif == "protein":
        w2 = w1 * (f1["protein"] / f2["protein"])
    else:
        w2 = w1 * (f1["kalori"] / f2["kalori"])

    rasio2 = w2 / f2["gram"]
    urt2_raw = rasio2 * f2["urtJumlah"]
    urt2_bulat = max(0.25, round(urt2_raw * 4) / 4)

    return {
        "kriteria_digunakan": kriteria_efektif,
        "berat_asal": round(w1),
        "berat_pengganti": round(w2),
        "urt_pengganti": urt2_bulat,
        "asal": {
            "kalori": round(cal1),
            "karbo": round(carb1, 1),
            "protein": round(prot1, 1),
            "lemak": round(fat1, 1),
        },
        "pengganti": {
            "kalori": round(f2["kalori"] * rasio2),
            "karbo": round(f2["karbo"] * rasio2, 1),
            "protein": round(f2["protein"] * rasio2, 1),
            "lemak": round(f2["lemak"] * rasio2, 1),
        },
    }
