import os
import sys
import tempfile
from pathlib import Path

# Arahkan DB ke berkas sementara SEBELUM app diimpor (app.py memanggil init_db() saat impor).
_TMP = tempfile.mkdtemp(prefix="nutritrack-test-")
os.environ["NUTRITRACK_DB"] = os.path.join(_TMP, "import.db")
os.environ["SECRET_KEY"] = "kunci-khusus-tes"
os.environ.pop("VERCEL", None)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402

import app as app_module  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """Klien uji dengan database SQLite kosong untuk setiap tes."""
    monkeypatch.setenv("NUTRITRACK_DB", str(tmp_path / "test.db"))
    app_module._failed_logins.clear()
    app_module.app.config.update(TESTING=True)
    return app_module.app.test_client()


@pytest.fixture()
def akun(client):
    """Klien yang sudah mendaftar dan login sebagai pengguna uji."""
    res = client.post("/api/register", json={"email": "uji@contoh.id", "nama": "Penguji", "password": "rahasia123"})
    assert res.status_code == 201
    return client


PROFIL = {"usia": 20, "bb": 60, "tb": 165, "gender": "perempuan", "aktivitas": 1.55, "tujuan": "pertahankan_bb"}
