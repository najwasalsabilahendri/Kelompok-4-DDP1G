from flask import Flask, render_template, request, jsonify
from nutrition_logic import hitung_imt_dan_target, hitung_penukar_dbmp
from database import init_db, tambah_menu_kustom, ambil_semua_menu_kustom

app = Flask(__name__)
init_db()


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/api/hitung-gizi", methods=["POST"])
def api_hitung_gizi():
    try:
        data = request.get_json()
        hasil = hitung_imt_dan_target(
            usia=int(data["usia"]),
            bb=float(data["bb"]),
            tb=float(data["tb"]),
            gender=data["gender"],
            aktivitas=float(data["aktivitas"]),
            tujuan=data["tujuan"],
        )
        return jsonify({"status": "success", "data": hasil})
    except (ValueError, KeyError, TypeError) as e:
        return jsonify({"status": "error", "message": str(e)}), 400


@app.route("/api/penukar-dbmp", methods=["POST"])
def api_penukar_dbmp():
    try:
        data = request.get_json()
        hasil = hitung_penukar_dbmp(
            f1=data["f1"],
            f2=data["f2"],
            multiplier=float(data["multiplier"]),
            kriteria=data["kriteria"],
        )
        return jsonify({"status": "success", "data": hasil})
    except (KeyError, ValueError, ZeroDivisionError) as e:
        return jsonify({"status": "error", "message": str(e)}), 400


@app.route("/api/custom-foods", methods=["GET", "POST"])
def api_custom_foods():
    if request.method == "POST":
        data = request.get_json()
        if not data or not data.get("nama") or float(data.get("kalori", 0)) <= 0:
            return jsonify({"status": "error", "message": "Nama dan kalori wajib valid."}), 400
        new_id = tambah_menu_kustom(data)
        return jsonify({"status": "success", "id": new_id}), 201

    return jsonify({"status": "success", "data": ambil_semua_menu_kustom()})


if __name__ == "__main__":
    app.run(debug=True)