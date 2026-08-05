"""
Skrip untuk menguji semua endpoint REST API.
Mengirim data simulasi untuk 3 skenario:
  1. Data Normal (10 readings untuk mengisi buffer)
  2. Data Indikasi Fouling (rejection rate menurun)
  3. Data Bahaya (pelanggaran rule-based PERMENKES)
"""

import requests
import json
import time

BASE_URL = "http://localhost:8000"

def print_separator(title):
    print(f"\n{'='*70}")
    print(f"  {title}")
    print(f"{'='*70}")


def test_health():
    """Test GET /api/health"""
    print_separator("TEST 1: Health Check")
    r = requests.get(f"{BASE_URL}/api/health")
    print(f"Status Code: {r.status_code}")
    print(json.dumps(r.json(), indent=2))
    return r.status_code == 200


def test_model_info():
    """Test GET /api/model/info"""
    print_separator("TEST 2: Model Info")
    r = requests.get(f"{BASE_URL}/api/model/info")
    print(f"Status Code: {r.status_code}")
    print(json.dumps(r.json(), indent=2))
    return r.status_code == 200


def test_buffer_reset():
    """Test DELETE /api/buffer/reset"""
    print_separator("TEST 3: Buffer Reset")
    r = requests.delete(f"{BASE_URL}/api/buffer/reset")
    print(f"Status Code: {r.status_code}")
    print(json.dumps(r.json(), indent=2))
    return r.status_code == 200


def test_predict_normal():
    """
    Test POST /api/predict - Data Normal
    Kirim 12 readings normal untuk mengisi buffer + prediksi CNN.
    """
    print_separator("TEST 4: Prediksi Normal (12 readings)")

    # Data simulasi kondisi NORMAL
    normal_data = {
        "Turbidity_In": 5.0, "pH_In": 7.0,
        "TDS_In": 250.0,     "Temp_In": 28.0,
        "Turbidity_Out": 0.5, "pH_Out": 7.0,
        "TDS_Out": 12.0,     "Temp_Out": 28.0
    }

    for i in range(12):
        r = requests.post(f"{BASE_URL}/api/predict", json=normal_data)
        result = r.json()
        method = result['method']
        status = result['status_name']
        conf = result['confidence']
        buf = result['buffer_size']
        rr = result['rejection_rate']
        print(f"  Reading {i+1:2d}: method={method:22s} | "
              f"status={status:40s} | conf={conf:.4f} | "
              f"buffer={buf:2d} | RR={rr}%")

    # Tampilkan detail prediksi terakhir
    print(f"\n  Detail prediksi terakhir:")
    print(json.dumps(r.json(), indent=2))
    return r.status_code == 200


def test_predict_fouling():
    """
    Test POST /api/predict - Data Fouling
    TDS_Out merangkak naik (rejection rate menurun).
    """
    print_separator("TEST 5: Prediksi Fouling (Rejection Rate Menurun)")

    # Reset buffer
    requests.delete(f"{BASE_URL}/api/buffer/reset")
    print("  Buffer di-reset.")

    # Kirim data dengan TDS_Out yang semakin tinggi (fouling)
    for i in range(12):
        tds_out = 30.0 + (i * 5)  # TDS_Out merangkak naik
        fouling_data = {
            "Turbidity_In": 8.0,   "pH_In": 7.2,
            "TDS_In": 300.0,       "Temp_In": 28.0,
            "Turbidity_Out": 1.8,  "pH_Out": 7.0,
            "TDS_Out": tds_out,    "Temp_Out": 28.0
        }
        r = requests.post(f"{BASE_URL}/api/predict", json=fouling_data)
        result = r.json()
        print(f"  Reading {i+1:2d}: TDS_Out={tds_out:5.1f} | "
              f"method={result['method']:22s} | "
              f"status={result['status_name']:40s} | "
              f"RR={result['rejection_rate']}%")

    print(f"\n  Detail prediksi terakhir:")
    print(json.dumps(r.json(), indent=2))
    return r.status_code == 200


def test_predict_danger_rule():
    """
    Test POST /api/predict - Pelanggaran Rule-Based
    pH_Out di luar batas atau Turbidity_Out > 3 NTU.
    """
    print_separator("TEST 6: Prediksi Bahaya (Rule-Based Violation)")

    # Skenario A: pH_Out terlalu rendah
    print("\n  --- Skenario A: pH_Out terlalu rendah (5.8) ---")
    danger_ph = {
        "Turbidity_In": 10.0,  "pH_In": 7.0,
        "TDS_In": 350.0,       "Temp_In": 29.0,
        "Turbidity_Out": 2.5,  "pH_Out": 5.8,
        "TDS_Out": 120.0,      "Temp_Out": 29.0
    }
    r = requests.post(f"{BASE_URL}/api/predict", json=danger_ph)
    result = r.json()
    print(f"  Status: {result['status_name']}")
    print(f"  Method: {result['method']}")
    print(f"  Confidence: {result['confidence']}")
    print(f"  Violations:")
    for v in result['rule_violations']:
        print(f"    - {v['parameter']}: {v['description']}")

    # Skenario B: Turbidity_Out melebihi batas
    print("\n  --- Skenario B: Turbidity_Out terlalu tinggi (5.2 NTU) ---")
    danger_turb = {
        "Turbidity_In": 15.0,  "pH_In": 7.0,
        "TDS_In": 400.0,       "Temp_In": 29.0,
        "Turbidity_Out": 5.2,  "pH_Out": 7.0,
        "TDS_Out": 150.0,      "Temp_Out": 29.0
    }
    r = requests.post(f"{BASE_URL}/api/predict", json=danger_turb)
    result = r.json()
    print(f"  Status: {result['status_name']}")
    print(f"  Method: {result['method']}")
    print(f"  Violations:")
    for v in result['rule_violations']:
        print(f"    - {v['parameter']}: {v['description']}")

    # Skenario C: Keduanya melanggar
    print("\n  --- Skenario C: pH_Out DAN Turbidity_Out melanggar ---")
    danger_both = {
        "Turbidity_In": 20.0,  "pH_In": 7.5,
        "TDS_In": 500.0,       "Temp_In": 30.0,
        "Turbidity_Out": 6.0,  "pH_Out": 9.2,
        "TDS_Out": 200.0,      "Temp_Out": 30.0
    }
    r = requests.post(f"{BASE_URL}/api/predict", json=danger_both)
    result = r.json()
    print(f"  Status: {result['status_name']}")
    print(f"  Method: {result['method']}")
    print(f"  Violations: {len(result['rule_violations'])} pelanggaran")
    for v in result['rule_violations']:
        print(f"    - {v['parameter']}: {v['description']}")

    return r.status_code == 200


def test_buffer_status():
    """Test GET /api/buffer/status"""
    print_separator("TEST 7: Buffer Status")
    r = requests.get(f"{BASE_URL}/api/buffer/status")
    print(f"Status Code: {r.status_code}")
    print(json.dumps(r.json(), indent=2))
    return r.status_code == 200


# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    print("=" * 70)
    print("  PENGUJIAN REST API - SISTEM DETEKSI FOULING MEMBRAN RO")
    print("=" * 70)

    results = {
        "Health Check": test_health(),
        "Model Info": test_model_info(),
        "Buffer Reset": test_buffer_reset(),
        "Prediksi Normal": test_predict_normal(),
        "Prediksi Fouling": test_predict_fouling(),
        "Prediksi Bahaya": test_predict_danger_rule(),
        "Buffer Status": test_buffer_status(),
    }

    print_separator("RINGKASAN PENGUJIAN")
    all_pass = True
    for test_name, passed in results.items():
        status = "[PASS]" if passed else "[FAIL]"
        if not passed:
            all_pass = False
        print(f"  {status} {test_name}")

    print(f"\n  Total: {sum(results.values())}/{len(results)} tes berhasil")
    if all_pass:
        print("\n  [SELESAI] Semua pengujian BERHASIL!")
    else:
        print("\n  [PERINGATAN] Ada tes yang gagal!")
