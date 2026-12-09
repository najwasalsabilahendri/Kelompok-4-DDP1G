from datetime import date

import pytest

from reports import (
    distribusi_makro,
    hitung_streak,
    ke_csv_baris,
    rentang_tanggal,
    ringkas_laporan,
    status_harian,
)

HARI_INI = date(2026, 12, 9)


def baris(tgl, kal, karbo=0, prot=0, lemak=0):
    return {"log_date": tgl, "kalori": kal, "karbo": karbo, "protein": prot, "lemak": lemak}


def test_rentang_tanggal_inklusif():
    assert rentang_tanggal("weekly", HARI_INI) == (date(2026, 12, 3), HARI_INI)
    awal, akhir = rentang_tanggal("monthly", HARI_INI)
    assert (akhir - awal).days == 29
    with pytest.raises(ValueError):
        rentang_tanggal("tahunan", HARI_INI)


@pytest.mark.parametrize(
    "kalori,status",
    [(0, "belum_dicatat"), (1799, "kurang"), (1800, "sesuai"), (2200, "sesuai"), (2201, "lebih")],
)
def test_status_harian_dengan_target_2000(kalori, status):
    assert status_harian(kalori, 2000) == status


def test_status_tanpa_target():
    assert status_harian(1500, None) == "tanpa_target"


def test_distribusi_makro_berjumlah_100():
    d = distribusi_makro(250, 100, 67)
    assert sum(d.values()) == pytest.approx(100, abs=0.2)
    assert d["karbo"] > d["lemak"] > 0
    assert distribusi_makro(0, 0, 0) == {"karbo": 0.0, "protein": 0.0, "lemak": 0.0}


def test_streak_dihitung_mundur_dan_toleran_hari_ini_kosong():
    ada = {"2026-12-09", "2026-12-08", "2026-12-07", "2026-12-05"}
    assert hitung_streak(ada, HARI_INI) == 3
    # Hari ini belum dicatat: mulai dari kemarin.
    assert hitung_streak({"2026-12-08", "2026-12-07"}, HARI_INI) == 2
    assert hitung_streak(set(), HARI_INI) == 0


def test_ringkas_laporan_mingguan():
    data = [baris("2026-12-09", 2000, 250, 100, 67), baris("2026-12-08", 1500, 180, 60, 50), baris("2026-12-07", 2900)]
    r = ringkas_laporan(data, "weekly", HARI_INI, target_kalori=2000)
    assert r["jumlah_hari"] == 7
    assert r["hari_tercatat"] == 3
    assert r["rata_kalori"] == round((2000 + 1500 + 2900) / 3)
    assert r["hari_sesuai_target"] == 1
    assert r["skor_kepatuhan"] == 33
    assert [h["status"] for h in r["hari"]][-3:] == ["lebih", "kurang", "sesuai"]
    assert r["hari"][0]["status"] == "belum_dicatat"
    assert r["streak"] == 3
    assert r["insight"]


def test_laporan_kosong_dan_tanpa_target():
    r = ringkas_laporan([], "monthly", HARI_INI, target_kalori=None)
    assert r["jumlah_hari"] == 30 and r["hari_tercatat"] == 0
    assert r["skor_kepatuhan"] is None and r["rata_kalori"] == 0
    assert "Belum ada catatan" in r["insight"][0]

    r2 = ringkas_laporan([baris("2026-12-09", 1800, 200, 60, 60)], "weekly", HARI_INI, target_kalori=None)
    assert r2["skor_kepatuhan"] is None
    assert any("profil gizi" in s for s in r2["insight"])


def test_csv_menetralkan_rumus_berbahaya():
    rows = [{"logDate": "2026-12-09", "nama": "=HYPERLINK(\"x\")", "urtJumlah": 1, "urtSatuan": "porsi",
             "kalori": 100, "karbo": 10, "protein": 5, "lemak": 2}]
    hasil = ke_csv_baris(rows)
    assert hasil[0][0] == "tanggal"
    assert hasil[1][1].startswith("'=")
