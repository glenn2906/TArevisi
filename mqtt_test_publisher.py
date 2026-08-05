"""
Script test MQTT publisher — mensimulasikan perangkat IoT
Kirim data sensor ke topic aquaguard/sensor di HiveMQ public broker

Jalankan: python mqtt_test_publisher.py
"""

import os
import json
import time
import math
import random
from dotenv import load_dotenv
import paho.mqtt.client as mqtt

load_dotenv()

BROKER = os.getenv("MQTT_BROKER", "broker.hivemq.com")
PORT   = int(os.getenv("MQTT_PORT", "1883"))
TOPIC  = os.getenv("MQTT_TOPIC_NODE1", "aquaguard/sensor")
MQTT_USER = os.getenv("MQTT_USER", "")
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD", "")
MQTT_USE_TLS = os.getenv("MQTT_USE_TLS", "false").lower() in ("true", "1", "yes")

def noise(base, spread):
    return base + (random.random() - 0.5) * spread

def generate_reading(tick):
    phase = tick * 0.05
    # Rotasi status kelayakan air setiap 10 detik
    status_cycle = int(time.time() / 10) % 3

    turbidity_in = max(1.0, noise(6.0 + math.sin(phase) * 3, 2.5))
    ph_in        = max(5.5, min(9.0, noise(7.0 + math.cos(phase * 0.7) * 0.3, 0.4)))
    tds_in       = max(80,  noise(270 + math.sin(phase * 0.5) * 40, 60))
    temp_in      = max(22,  min(35, noise(28.5, 1.5)))

    # Parameter kimia & biologi SELALU konstan (tidak pernah berubah dalam simulasi)
    mangan = 0.05
    besi = 0.04
    nitrat = 10.0
    ecoli = 0
    coliform = 0

    if status_cycle == 0:
        # Layak Minum (Fuzzy: pH Normal, TDS Rendah, Kekeruhan Jernih) -> R1 (Sangat Layak)
        rr = max(0.93, min(0.98, noise(0.95, 0.02)))
        turbidity_out = max(0.05, min(1.0, noise(0.5, 0.1))) # Jernih
        ph_out = max(7.0, min(7.6, noise(7.3, 0.1))) # Normal
        tds_out = max(10, min(45, noise(25, 5))) # Rendah (<100)
        temp_out = temp_in + noise(0, 0.2)
    elif status_cycle == 1:
        # Peringatan (Fuzzy: pH Normal, TDS Rendah, Kekeruhan Keruh) -> R2 (Layak)
        rr = max(0.70, min(0.74, noise(0.72, 0.02)))
        turbidity_out = max(1.8, min(2.8, noise(2.2, 0.1))) # Keruh (>1.5)
        ph_out = max(7.0, min(7.6, noise(7.3, 0.1))) # Normal
        tds_out = max(10, min(45, noise(25, 5))) # Rendah (<100)
        temp_out = temp_in + noise(0, 0.2)
    else:
        # Tidak Layak Minum (Fuzzy: pH Asam, TDS Tinggi, Kekeruhan Keruh) -> R12 (Tidak Layak)
        rr = max(0.50, min(0.65, noise(0.58, 0.05)))
        turbidity_out = max(3.5, min(5.5, noise(4.5, 0.3))) # Keruh (>1.5)
        ph_out = max(5.0, min(6.2, noise(5.8, 0.1))) # Asam (<6.5)
        tds_out = max(520, min(650, noise(580, 20))) # Tinggi (>500)
        temp_out = temp_in + noise(0, 0.3)

    return {
        "Turbidity_In":  round(turbidity_in, 2),
        "pH_In":         round(ph_in, 2),
        "TDS_In":        round(tds_in, 1),
        "Temp_In":       round(temp_in, 1),
        "Turbidity_Out": round(turbidity_out, 2),
        "pH_Out":        round(ph_out, 2),
        "TDS_Out":       round(tds_out, 1),
        "Temp_Out":      round(temp_out, 1),
        "Mangan":        round(mangan, 4),
        "Besi":          round(besi, 4),
        "Nitrat":        round(nitrat, 2),
        "EColi":         ecoli,
        "Coliform":      coliform,
    }

def on_connect(client, userdata, flags, rc):
    if rc == 0:
        print(f"[OK] Terhubung ke {BROKER}")
    else:
        print(f"[ERROR] Gagal connect, rc={rc}")

def on_publish(client, userdata, mid):
    print(f"  [PUBLISH] Message ID: {mid}")

try:
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1, client_id="aquaguard-iot-test")
except AttributeError:
    client = mqtt.Client(client_id="aquaguard-iot-test")

client.on_connect = on_connect
client.on_publish = on_publish

if MQTT_USE_TLS or PORT == 8883:
    client.tls_set()
    print("[MQTT] TLS/SSL diaktifkan")

if MQTT_USER and MQTT_PASSWORD:
    client.username_pw_set(MQTT_USER, MQTT_PASSWORD)
    print(f"[MQTT] Autentikasi user '{MQTT_USER}' diaktifkan")

print(f"Menghubungkan ke {BROKER}:{PORT} ...")
client.connect(BROKER, PORT, keepalive=60)
client.loop_start()

time.sleep(1.5)  # Tunggu koneksi

tick = 0
try:
    print(f"Mengirim data ke topic '{TOPIC}' setiap 2 detik. Ctrl+C untuk berhenti.\n")
    while True:
        tick += 1
        payload = generate_reading(tick)
        msg = json.dumps(payload)
        client.publish(TOPIC, msg, qos=1)
        print(f"[Tick {tick:04d}] Turbidity_Out={payload['Turbidity_Out']} | pH_Out={payload['pH_Out']} | Mangan={payload['Mangan']} | EColi={payload['EColi']}")
        time.sleep(2)
except KeyboardInterrupt:
    print("\nDihentikan.")
finally:
    client.loop_stop()
    client.disconnect()
