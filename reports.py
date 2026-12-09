"""Ringkasan laporan asupan gizi mingguan/bulanan (logika murni, tanpa Flask/SQLite).

Input berupa total harian hasil agregasi SQL; output berupa struktur data siap
ditampilkan frontend: deret harian, rata-rata, skor kepatuhan, distribusi
makronutrien, streak pencatatan, dan insight berbasis aturan.
"""

from __future__ import annotations

from datetime import date, timedelta

PERIODE_HARI = {"weekly": 7, "monthly": 30}

# Batas toleransi terhadap target kalori harian (90%-110% dianggap sesuai target).
BATAS_KURANG = 0.90
BATAS_LEBIH = 1.10

KKAL_PER_GRAM = {"karbo": 4, "protein": 4, "lemak": 9}


def rentang_tanggal(periode: str, akhir: date) -> tuple[date, date]:
    """Mengembalikan (tanggal_awal, tanggal_akhir) inklusif untuk periode tertentu."""
    if periode not in PERIODE_HARI:
        raise ValueError("Periode harus 'weekly' atau 'monthly'.")
    return akhir - timedelta(days=PERIODE_HARI[periode] - 1), akhir


def status_harian(kalori: float, target_kalori: float | None) -> str:
    """Status satu hari: belum_dicatat | kurang | sesuai | lebih | tanpa_target."""
    if kalori <= 0:
        return "belum_dicatat"
    if not target_kalori:
        return "tanpa_target"
    rasio = kalori / target_kalori
    if rasio < BATAS_KURANG:
        return "kurang"
    if rasio > BATAS_LEBIH:
        return "lebih"
    return "sesuai"


def distribusi_makro(karbo_g: float, protein_g: float, lemak_g: float) -> dict:
    """Persentase energi dari karbohidrat, protein, dan lemak (total = 100%)."""
    energi = {
        "karbo": karbo_g * KKAL_PER_GRAM["karbo"],
        "protein": protein_g * KKAL_PER_GRAM["protein"],
        "lemak": lemak_g * KKAL_PER_GRAM["lemak"],
    }
    total = sum(energi.values())
    if total <= 0:
        return {"karbo": 0.0, "protein": 0.0, "lemak": 0.0}
    return {k: round(v / total * 100, 1) for k, v in energi.items()}


def hitung_streak(tanggal_tercatat: set[str], akhir: date) -> int:
    """Jumlah hari berturut-turut yang ada catatannya, dihitung mundur dari `akhir`.

    Jika hari ini belum dicatat, hitungan dimulai dari kemarin supaya streak
    tidak langsung putus sebelum hari berakhir.
    """
    hari = akhir
    if hari.isoformat() not in tanggal_tercatat:
        hari -= timedelta(days=1)
    streak = 0
    while hari.isoformat() in tanggal_tercatat:
        streak += 1
        hari -= timedelta(days=1)
    return streak


def buat_insight(ringkasan: dict) -> list[str]:
    """Saran singkat berbasis aturan dari ringkasan periode."""
    saran: list[str] = []
    hari_tercatat = ringkasan["hari_tercatat"]
    if hari_tercatat == 0:
        return ["Belum ada catatan pada periode ini. Mulai catat makanan hari ini untuk melihat laporan."]

    if hari_tercatat < ringkasan["jumlah_hari"] / 2:
        saran.append("Pencatatan masih kurang dari separuh periode; catat lebih konsisten agar laporan akurat.")

    target = ringkasan["target_kalori"]
    rata = ringkasan["rata_kalori"]
    if target:
        selisih = rata - target
        if selisih > target * (BATAS_LEBIH - 1):
            saran.append(f"Rata-rata asupan {round(selisih)} kkal di atas target. Kurangi porsi atau camilan manis.")
        elif selisih < -target * (1 - BATAS_KURANG):
            saran.append(f"Rata-rata asupan {round(-selisih)} kkal di bawah target. Tambahkan porsi makanan bergizi.")
        else:
            saran.append("Rata-rata asupan kalori sudah sesuai target. Pertahankan!")
    else:
        saran.append("Isi profil gizi agar asupan dapat dibandingkan dengan target kalori pribadi.")

    makro = ringkasan["distribusi_makro"]
    if makro["protein"] < 15:
        saran.append("Porsi protein relatif rendah (<15% energi). Coba tambah tempe, tahu, telur, atau ikan.")
    if makro["lemak"] > 35:
        saran.append("Porsi lemak tinggi (>35% energi). Kurangi gorengan dan santan berlebih.")
    if makro["karbo"] > 65:
        saran.append("Porsi karbohidrat dominan (>65% energi). Seimbangkan dengan lauk dan sayuran.")

    if ringkasan["streak"] >= 7:
        saran.append(f"Hebat! Anda mencatat {ringkasan['streak']} hari berturut-turut.")
    return saran


def ringkas_laporan(
    baris_harian: list[dict],
    periode: str,
    akhir: date,
    target_kalori: float | None = None,
    tanggal_semua_catatan: set[str] | None = None,
) -> dict:
    """Menyusun laporan lengkap untuk satu periode.

    Args:
        baris_harian: total per hari, tiap item berisi log_date (YYYY-MM-DD),
            kalori, karbo, protein, lemak.
        periode: 'weekly' atau 'monthly'.
        akhir: tanggal terakhir periode (biasanya hari ini).
        target_kalori: target kalori harian pengguna (opsional).
        tanggal_semua_catatan: seluruh tanggal yang punya catatan, untuk streak
            yang bisa melampaui periode.
    """
    awal, akhir = rentang_tanggal(periode, akhir)
    per_tanggal = {b["log_date"]: b for b in baris_harian}

    hari_list = []
    hari = awal
    while hari <= akhir:
        key = hari.isoformat()
        b = per_tanggal.get(key)
        kalori = float(b["kalori"]) if b else 0.0
        hari_list.append(
            {
                "tanggal": key,
                "kalori": round(kalori),
                "karbo": round(float(b["karbo"]), 1) if b else 0.0,
                "protein": round(float(b["protein"]), 1) if b else 0.0,
                "lemak": round(float(b["lemak"]), 1) if b else 0.0,
                "status": status_harian(kalori, target_kalori),
            }
        )
        hari += timedelta(days=1)

    tercatat = [h for h in hari_list if h["kalori"] > 0]
    jumlah_tercatat = len(tercatat)
    total_kalori = sum(h["kalori"] for h in tercatat)
    total_karbo = sum(h["karbo"] for h in tercatat)
    total_protein = sum(h["protein"] for h in tercatat)
    total_lemak = sum(h["lemak"] for h in tercatat)

    hari_sesuai = sum(1 for h in tercatat if h["status"] == "sesuai")
    skor = round(hari_sesuai / jumlah_tercatat * 100) if (jumlah_tercatat and target_kalori) else None

    sumber_streak = tanggal_semua_catatan if tanggal_semua_catatan is not None else {h["tanggal"] for h in tercatat}

    ringkasan = {
        "periode": periode,
        "tanggal_awal": awal.isoformat(),
        "tanggal_akhir": akhir.isoformat(),
        "jumlah_hari": len(hari_list),
        "hari_tercatat": jumlah_tercatat,
        "target_kalori": round(target_kalori) if target_kalori else None,
        "total_kalori": round(total_kalori),
        "rata_kalori": round(total_kalori / jumlah_tercatat) if jumlah_tercatat else 0,
        "rata_protein": round(total_protein / jumlah_tercatat, 1) if jumlah_tercatat else 0.0,
        "hari_sesuai_target": hari_sesuai,
        "skor_kepatuhan": skor,
        "distribusi_makro": distribusi_makro(total_karbo, total_protein, total_lemak),
        "streak": hitung_streak(sumber_streak, akhir),
        "hari": hari_list,
    }
    ringkasan["insight"] = buat_insight(ringkasan)
    return ringkasan


def ke_csv_baris(log_rows: list[dict]) -> list[list]:
    """Mengubah catatan jurnal menjadi baris CSV (dengan header)."""
    header = ["tanggal", "makanan", "porsi", "satuan", "kalori_kkal", "karbo_g", "protein_g", "lemak_g"]
    isi = [
        [
            r["logDate"],
            _netralkan_rumus(r["nama"]),
            r["urtJumlah"],
            _netralkan_rumus(r["urtSatuan"]),
            r["kalori"],
            r["karbo"],
            r["protein"],
            r["lemak"],
        ]
        for r in log_rows
    ]
    return [header, *isi]


def _netralkan_rumus(teks: str) -> str:
    """Mencegah CSV injection: sel yang diawali = + - @ dianggap rumus oleh Excel."""
    teks = str(teks)
    return "'" + teks if teks[:1] in ("=", "+", "-", "@", "\t", "\r") else teks
