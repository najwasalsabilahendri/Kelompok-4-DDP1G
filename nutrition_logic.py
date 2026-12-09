def hitung_imt_dan_target(usia: int, bb: float, tb: float, gender: str, aktivitas: float, tujuan: str) -> dict:
    """Menghitung IMT standar Kemenkes RI, BMR Mifflin-St Jeor, TDEE, dan target makro."""
    if not (15 <= usia <= 100 and 30 <= bb <= 250 and 120 <= tb <= 230):
        raise ValueError("Input di luar rentang valid (Usia 15-100, BB 30-250 kg, TB 120-230 cm).")

    tb_meter = tb / 100.0
    imt = round(bb / (tb_meter ** 2), 1)

    if imt < 17.0:
        kategori_imt = "Kurus Berat (< 17,0)"
    elif imt <= 18.4:
        kategori_imt = "Kurus Ringan (17,0 - 18,4)"
    elif imt <= 25.0:
        kategori_imt = "Normal (18,5 - 25,0)"
    elif imt <= 27.0:
        kategori_imt = "Gemuk Ringan (25,1 - 27,0)"
    else:
        kategori_imt = "Gemuk Berat / Obesitas (> 27,0)"

    bmr = (10 * bb) + (6.25 * tb) - (5 * usia) + (5 if gender == "laki-laki" else -161)
    tdee = bmr * aktivitas

    if tujuan == "turun_bb":
        target_kalori = max(1200.0, tdee - 500)
    elif tujuan == "naik_bb":
        target_kalori = tdee + 300
    else:
        target_kalori = tdee

    return {
        "imt": imt,
        "kategori_imt": kategori_imt,
        "bmr": round(bmr),
        "tdee": round(tdee),
        "target_kalori": round(target_kalori),
        "karbo_g": round((target_kalori * 0.50) / 4),
        "protein_g": round((target_kalori * 0.20) / 4),
        "lemak_g": round((target_kalori * 0.30) / 9),
    }


def hitung_penukar_dbmp(f1: dict, f2: dict, multiplier: float, kriteria: str) -> dict:
    """Menghitung berat dan URT makanan pengganti (F2) yang setara dengan makanan asal (F1)."""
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
        "asal": {"kalori": round(cal1), "karbo": round(carb1, 1), "protein": round(prot1, 1), "lemak": round(fat1, 1)},
        "pengganti": {
            "kalori": round(f2["kalori"] * rasio2),
            "karbo": round(f2["karbo"] * rasio2, 1),
            "protein": round(f2["protein"] * rasio2, 1),
            "lemak": round(f2["lemak"] * rasio2, 1),
        },
    }
