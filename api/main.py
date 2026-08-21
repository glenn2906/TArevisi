"""
=============================================================================
EWS Kualitas Air Minum — FastAPI Backend
=============================================================================

Endpoints:
    GET  /                    -> Redirect ke docs
    GET  /api/health          -> Health check
    GET  /api/model/info      -> Info model
    POST /api/predict         -> Prediksi single reading
    POST /api/predict/batch   -> Prediksi batch
    GET  /api/buffer/status   -> Status buffer
    DELETE /api/buffer/reset  -> Reset buffer
    WS   /ws/sensor           -> WebSocket real-time stream (MQTT bridge)

Alur MQTT → WebSocket:
    IoT Device → MQTT (HiveMQ broker.hivemq.com:1883)
    → Backend subscribe topic: aquaguard/sensor
    → Forward JSON ke semua WebSocket client (dashboard)

MQTT Payload Format (JSON):
    {
      "Turbidity_In": 5.2, "pH_In": 7.1, "TDS_In": 250, "Temp_In": 28.5,
      "Turbidity_Out": 0.8, "pH_Out": 7.0, "TDS_Out": 15,  "Temp_Out": 28.0,
      "Mangan": 0.05, "Besi": 0.05, "Nitrat": 10.0,
      "EColi": 0, "Coliform": 0
    }

Klasifikasi Output:
    Kelas 0 → Layak Minum (Normal)
    Kelas 1 → Air Bersih (Peringatan)
    Kelas 2 → Tidak Layak Minum (Bahaya)

Author : [Nama Mahasiswa]
Tanggal: 2026
============================================================================="""

import os
import re
import time
import json
import asyncio
import logging
import threading
from typing import List, Set, Optional
from contextlib import asynccontextmanager

# Load environment variables SEBELUM import apapun yang butuh env
from dotenv import load_dotenv
load_dotenv()

import paho.mqtt.client as mqtt
from fastapi import (
    FastAPI, HTTPException, WebSocket, WebSocketDisconnect,
    Request, Form, Depends, Query,
)

from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from api.schemas import (
    SensorReading,
    BatchSensorReading,
    PredictionResult,
    BatchPredictionResult,
    BufferStatus,
    ModelInfo,
    HealthResponse,
)
from api.predictor import ROFoulingPredictor

# Tambahan untuk MySQL persistence + JWT auth + Notifikasi WhatsApp
from api.database import execute
from api.auth import (
    hash_password, verify_password, create_token, get_current_admin,
)
from api.notification import send_whatsapp_async, send_whatsapp_alert

# ============================================================================
# KONFIGURASI
# ============================================================================

# Path ke artefak model
MODEL_PATH  = os.path.join("model", "best_model.keras")
SCALER_PATH = os.path.join("data", "processed", "minmax_scaler.joblib")
CONFIG_PATH = os.path.join("data", "processed", "preprocessing_config.json")

API_VERSION = "2.0.0"

# Konfigurasi MQTT (Mendukung HiveMQ Cloud TLS & Public Broker)
MQTT_BROKER      = os.getenv("MQTT_BROKER", "e7125e4dc1b04001b239409aa25580b9.s1.eu.hivemq.cloud")
MQTT_PORT        = int(os.getenv("MQTT_PORT", "8883"))
MQTT_TOPIC_NODE1 = os.getenv("MQTT_TOPIC_NODE1", "aquaguard/sensor/node1")
MQTT_TOPIC_NODE2 = os.getenv("MQTT_TOPIC_NODE2", "aquaguard/sensor/node2")
MQTT_USER        = os.getenv("MQTT_USER", "")
MQTT_PASSWORD    = os.getenv("MQTT_PASSWORD", "")
MQTT_USE_TLS     = os.getenv("MQTT_USE_TLS", "true").lower() in ("true", "1", "yes")
MQTT_CLIENT_ID   = f"aquaguard-backend-{os.getpid()}"



# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)

# Global state
predictor: ROFoulingPredictor = None
start_time: float = None
mqtt_client: mqtt.Client = None
mqtt_connected: bool = False

# WebSocket connection manager
class ConnectionManager:
    def __init__(self):
        self.active: Set[WebSocket] = set()

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.add(ws)
        logger.info(f"WS client connected. Total: {len(self.active)}")

    def disconnect(self, ws: WebSocket):
        self.active.discard(ws)
        logger.info(f"WS client disconnected. Total: {len(self.active)}")

    async def broadcast(self, message: str):
        dead = set()
        for ws in self.active:
            try:
                await ws.send_text(message)
            except Exception:
                dead.add(ws)
        self.active -= dead

manager = ConnectionManager()
_loop: asyncio.AbstractEventLoop = None


# ============================================================================
# DB PERSISTENCE HELPER
# ============================================================================

def save_reading_to_db(sensor_data: dict, prediction_result, source: str = "mqtt") -> int:
    """
    Simpan data sensor + hasil prediksi ke tabel sensor_readings.
    Dipanggil setiap kali ada prediksi baru (dari MQTT atau input manual).
    Return: ID baris yang baru disimpan, atau None jika gagal.
    """
    try:
        # Ambil fuzzy_score dari pesan diagnosa jika ada
        fuzzy_score = None
        if hasattr(prediction_result, "pesan_diagnosa") and prediction_result.pesan_diagnosa:
            match = re.search(r"Skor Kelayakan:\s*(\d+)", prediction_result.pesan_diagnosa)
            if match:
                fuzzy_score = float(match.group(1))

        row_id = execute(
            """
            INSERT INTO sensor_readings (
                source,
                turbidity_in, ph_in, tds_in, temp_in,
                turbidity_out, ph_out, tds_out, temp_out,
                mangan, besi, nitrat, ecoli, coliform,
                status_code, status_name, confidence,
                method, rejection_rate, fuzzy_score,
                pesan_diagnosa, server_timestamp
            ) VALUES (
                %s,
                %s, %s, %s, %s,
                %s, %s, %s, %s,
                %s, %s, %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s,
                %s, %s
            )
            """,
            (
                source,
                sensor_data.get("Turbidity_In"),
                sensor_data.get("pH_In"),
                sensor_data.get("TDS_In"),
                sensor_data.get("Temp_In"),
                sensor_data.get("Turbidity_Out"),
                sensor_data.get("pH_Out"),
                sensor_data.get("TDS_Out"),
                sensor_data.get("Temp_Out"),
                sensor_data.get("Mangan", 0),
                sensor_data.get("Besi", 0),
                sensor_data.get("Nitrat", 0),
                sensor_data.get("EColi", 0),
                sensor_data.get("Coliform", 0),
                prediction_result.status_code,
                prediction_result.status_name,
                prediction_result.confidence,
                prediction_result.method,
                prediction_result.rejection_rate,
                fuzzy_score,
                prediction_result.pesan_diagnosa,
                sensor_data.get("_server_ts"),
            ),
        )
        return row_id
    except Exception as e:
        logger.error("[DB] Gagal simpan reading: %s", e)
        return None


def update_node_heartbeat(node_id: str):
    """Update last_seen & status untuk node di DB (Upsert agar node1/node2 terbuat otomatis jika belum ada)."""
    try:
        node_name = "Node Sensor 1 (Inlet)" if node_id == "node1" else "Node Sensor 2 (Outlet)"
        topic = f"aquaguard/sensor/{node_id}"
        node_type = "INLET" if node_id == "node1" else "OUTLET"
        execute(
            """
            INSERT INTO nodes (node_id, node_name, topic, node_type, last_seen, status)
            VALUES (%s, %s, %s, %s, NOW(), 'ONLINE')
            ON DUPLICATE KEY UPDATE last_seen = NOW(), status = 'ONLINE'
            """,
            (node_id, node_name, topic, node_type)
        )
    except Exception as e:
        logger.warning(f"[NODE] Update heartbeat node '{node_id}' gagal: {e}")


def save_node_reading_to_db(node_id: str, data: dict):
    """Simpan pembacaan telemetry individual node ke tabel node_readings."""
    try:
        if node_id == "node1":
            turb = float(data.get("Turbidity_In", data.get("turbidity", 0)))
            ph = float(data.get("pH_In", data.get("ph", 7.0)))
            tds = float(data.get("TDS_In", data.get("tds", 0)))
            temp = float(data.get("Temp_In", data.get("temp", data.get("temperature", 25.0))))
        else:
            turb = float(data.get("Turbidity_Out", data.get("turbidity", 0)))
            ph = float(data.get("pH_Out", data.get("ph", 7.0)))
            tds = float(data.get("TDS_Out", data.get("tds", 0)))
            temp = float(data.get("Temp_Out", data.get("temp", data.get("temperature", 25.0))))
            
        execute(
            """
            INSERT INTO node_readings (
                node_id, turbidity, ph, tds, temp,
                mangan, besi, nitrat, ecoli, coliform
            ) VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s
            )
            """,
            (
                node_id, turb, ph, tds, temp,
                float(data.get("Mangan", 0)), float(data.get("Besi", 0)),
                float(data.get("Nitrat", 0)), float(data.get("EColi", 0)),
                float(data.get("Coliform", 0))
            )
        )
    except Exception as e:
        logger.warning(f"[DB] Gagal simpan node reading '{node_id}': {e}")



# Cache data per Node Sensor
node_cache = {
    "node1": {"Turbidity_In": 8.0, "pH_In": 7.2, "TDS_In": 400.0, "Temp_In": 28.0},
    "node2": {"Turbidity_Out": 0.5, "pH_Out": 7.0, "TDS_Out": 20.0, "Temp_Out": 28.0, "Mangan": 0, "Besi": 0, "Nitrat": 0, "EColi": 0, "Coliform": 0}
}

# ============================================================================
# MQTT BRIDGE
# ============================================================================

def _on_mqtt_connect(client, userdata, flags, rc):
    global mqtt_connected
    if rc == 0:
        mqtt_connected = True
        # Subscribe ke kedua topic node sensor
        client.subscribe(MQTT_TOPIC_NODE1)
        client.subscribe(MQTT_TOPIC_NODE2)
        # Juga subscribe wildcard untuk fleksibilitas
        client.subscribe("aquaguard/sensor")
        logger.info(f"MQTT connected → subscribed to '{MQTT_TOPIC_NODE1}' & '{MQTT_TOPIC_NODE2}'")
    else:
        mqtt_connected = False
        logger.warning(f"MQTT connection failed, rc={rc}")

def _on_mqtt_disconnect(client, userdata, rc):
    global mqtt_connected
    mqtt_connected = False
    logger.warning(f"MQTT disconnected, rc={rc}")

def _on_mqtt_message(client, userdata, msg):
    """Terima MQTT message dari Node 1 / Node 2 / Combined topic, jalankan prediksi, simpan ke DB, forward ke WebSocket."""
    global _loop
    try:
        topic = msg.topic
        payload = msg.payload.decode("utf-8")
        raw_data = json.loads(payload)

        # Normalisasi key dari payload hardware IoT (misal: "node": 1, "type": "pre_filtration", "temperature", "ph", "tds", "turbidity")
        node_id_val = raw_data.get("node")
        node_type_val = str(raw_data.get("type", "")).lower()

        is_node1 = (
            "node1" in topic or topic.endswith("/1") or
            node_id_val == 1 or node_id_val == "1" or
            "pre_filtration" in node_type_val or "inlet" in node_type_val
        )
        is_node2 = (
            "node2" in topic or topic.endswith("/2") or
            node_id_val == 2 or node_id_val == "2" or
            "post_filtration" in node_type_val or "outlet" in node_type_val
        )

        # Deteksi Node 1 atau Node 2 dari topic atau payload & update heartbeat
        node_name = "Node Sensor 1 & 2"
        if is_node1:
            if "turbidity" in raw_data: raw_data["Turbidity_In"] = float(raw_data["turbidity"])
            if "ph" in raw_data: raw_data["pH_In"] = float(raw_data["ph"])
            if "tds" in raw_data: raw_data["TDS_In"] = float(raw_data["tds"])
            if "temperature" in raw_data: raw_data["Temp_In"] = float(raw_data["temperature"])
            elif "temp" in raw_data: raw_data["Temp_In"] = float(raw_data["temp"])

            node_cache["node1"].update(raw_data)
            node_name = "Node Sensor 1 (Inlet)"
            update_node_heartbeat("node1")
            save_node_reading_to_db("node1", raw_data)

        elif is_node2:
            if "turbidity" in raw_data: raw_data["Turbidity_Out"] = float(raw_data["turbidity"])
            if "ph" in raw_data: raw_data["pH_Out"] = float(raw_data["ph"])
            if "tds" in raw_data: raw_data["TDS_Out"] = float(raw_data["tds"])
            if "temperature" in raw_data: raw_data["Temp_Out"] = float(raw_data["temperature"])
            elif "temp" in raw_data: raw_data["Temp_Out"] = float(raw_data["temp"])

            node_cache["node2"].update(raw_data)
            node_name = "Node Sensor 2 (Outlet)"
            update_node_heartbeat("node2")
            save_node_reading_to_db("node2", raw_data)

        else:
            if any(k in raw_data for k in ["Turbidity_In", "pH_In", "TDS_In", "turbidity", "ph", "tds"]):
                if "turbidity" in raw_data: raw_data["Turbidity_In"] = float(raw_data["turbidity"])
                if "ph" in raw_data: raw_data["pH_In"] = float(raw_data["ph"])
                if "tds" in raw_data: raw_data["TDS_In"] = float(raw_data["tds"])
                if "temperature" in raw_data: raw_data["Temp_In"] = float(raw_data["temperature"])
                elif "temp" in raw_data: raw_data["Temp_In"] = float(raw_data["temp"])
                node_cache["node1"].update(raw_data)
                update_node_heartbeat("node1")
                save_node_reading_to_db("node1", raw_data)
            if any(k in raw_data for k in ["Turbidity_Out", "pH_Out", "TDS_Out"]):
                node_cache["node2"].update(raw_data)
                update_node_heartbeat("node2")
                save_node_reading_to_db("node2", raw_data)
            node_name = raw_data.get("node_id", "Combined Node")


        # Gabungkan data terbaru dari kedua node

        data = {}
        data.update(node_cache["node1"])
        data.update(node_cache["node2"])
        data.update(raw_data)  # override dengan parameter spesifik di payload jika ada
        data["node_id"] = node_name
        data["topic"] = topic
        data["_server_ts"] = time.time()

        # ── TAMBAHAN: Jalankan prediksi + simpan ke DB ──
        if predictor:
            try:
                def _sf(val, default):
                    try: return float(val)
                    except Exception: return default

                reading = SensorReading(
                    Turbidity_In=max(0.0, min(100.0, _sf(data.get("Turbidity_In"), 0.0))),
                    pH_In=max(0.0, min(14.0, _sf(data.get("pH_In"), 7.0))),
                    TDS_In=max(0.0, min(2000.0, _sf(data.get("TDS_In"), 0.0))),
                    Temp_In=_sf(data.get("Temp_In"), 25.0),
                    Turbidity_Out=max(0.0, min(100.0, _sf(data.get("Turbidity_Out"), 0.0))),
                    pH_Out=max(0.0, min(14.0, _sf(data.get("pH_Out"), 7.0))),
                    TDS_Out=max(0.0, min(2000.0, _sf(data.get("TDS_Out"), 0.0))),
                    Temp_Out=_sf(data.get("Temp_Out"), 25.0),
                )
                result = predictor.predict(reading)
                row_id = save_reading_to_db(data, result, source="mqtt")
                data["_db_id"] = row_id
                data["_prediction"] = {
                    "status_code": result.status_code,
                    "status_name": result.status_name,
                    "confidence": result.confidence,
                    "method": result.method,
                    "rejection_rate": result.rejection_rate,
                    "pesan_diagnosa": result.pesan_diagnosa,
                }

                # Kirim Notifikasi WhatsApp Otomatis ke Admin jika terdeteksi Peringatan (1) atau Tidak Layak Minum (2)
                send_whatsapp_async(
                    status_code=result.status_code,
                    status_name=result.status_name,
                    sensor_data=data,
                    pesan_diagnosa=result.pesan_diagnosa,
                    node_name="Node Sensor 2 (Outlet)"
                )
            except Exception as e:
                logger.warning("[MQTT] Prediksi/simpan DB gagal: %s", e)

        out = json.dumps(data)
        if _loop and _loop.is_running():
            asyncio.run_coroutine_threadsafe(manager.broadcast(out), _loop)
    except Exception as e:
        logger.error("Error parsing MQTT message: %s", e)


def _start_mqtt():
    global mqtt_client
    import ssl
    try:
        mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1, client_id=MQTT_CLIENT_ID)
    except AttributeError:
        mqtt_client = mqtt.Client(client_id=MQTT_CLIENT_ID)

    mqtt_client.on_connect    = _on_mqtt_connect
    mqtt_client.on_disconnect = _on_mqtt_disconnect
    mqtt_client.on_message    = _on_mqtt_message

    # Konfigurasi TLS / SSL jika port 8883 atau MQTT_USE_TLS=True
    if MQTT_USE_TLS or MQTT_PORT == 8883:
        mqtt_client.tls_set()
        logger.info("[MQTT] TLS/SSL diaktifkan untuk koneksi broker")

    # Konfigurasi Username & Password jika disetting
    if MQTT_USER and MQTT_PASSWORD:
        mqtt_client.username_pw_set(MQTT_USER, MQTT_PASSWORD)
        logger.info(f"[MQTT] Autentikasi user '{MQTT_USER}' diaktifkan")

    try:
        logger.info(f"[MQTT] Menghubungkan ke broker {MQTT_BROKER}:{MQTT_PORT}...")
        mqtt_client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
        mqtt_client.loop_forever()
    except Exception as e:
        logger.error(f"[MQTT] Loop error: {e}")




# ============================================================================
# LIFESPAN (Startup & Shutdown)
# ============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    global predictor, start_time, _loop
    start_time = time.time()
    _loop = asyncio.get_event_loop()

    logger.info("=" * 60)
    logger.info("  MEMULAI SERVER API - EWS Kualitas Air Minum v2")
    logger.info("=" * 60)

    # Load model
    try:
        predictor = ROFoulingPredictor(
            model_path=MODEL_PATH,
            scaler_path=SCALER_PATH,
            config_path=CONFIG_PATH
        )
        logger.info("Predictor berhasil diinisialisasi!")
    except Exception as e:
        logger.error(f"GAGAL menginisialisasi predictor: {e}")
        raise

    # Start MQTT bridge di background thread
    mqtt_thread = threading.Thread(target=_start_mqtt, daemon=True)
    mqtt_thread.start()
    logger.info(f"MQTT bridge dimulai → {MQTT_BROKER}:{MQTT_PORT} topics='{MQTT_TOPIC_NODE1}' & '{MQTT_TOPIC_NODE2}'")

    # Start ETL scheduler untuk OLAP agregasi per jam
    from api.olap_etl import start_etl_scheduler
    etl_scheduler = start_etl_scheduler()

    # Start Telegram Interactive Bot Service (untuk monitoring 2 arah & tombol chat)
    from api.telegram_bot import start_telegram_bot_service, stop_telegram_bot_service
    start_telegram_bot_service()

    yield  # Aplikasi berjalan

    # Shutdown
    stop_telegram_bot_service()
    if etl_scheduler:
        etl_scheduler.shutdown(wait=False)
    if mqtt_client:
        mqtt_client.disconnect()
        mqtt_client.loop_stop()
    logger.info("Server API dihentikan.")


# ============================================================================
# INISIALISASI FASTAPI
# ============================================================================

app = FastAPI(
    title="EWS Kualitas Air Minum — API Backend",
    description=(
        "Early Warning System (EWS) berbasis Kecerdasan Buatan untuk "
        "mengklasifikasikan Tingkat Kelayakan Air Minum. "
        "Mengintegrasikan 1D-CNN, Filter Aturan Mutlak Permenkes No. 2 Tahun 2023, "
        "dan Explainability Engine untuk diagnosa tekstual. "
        "Output: Layak Minum / Air Bersih (Peringatan) / Tidak Layak Minum."
    ),
    version=API_VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS - Mengizinkan akses dari frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Untuk development; batasi di production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================================
# ROUTES
# ============================================================================

# --- Root ---
@app.get("/", include_in_schema=False)
async def root():
    """Redirect ke halaman dokumentasi API."""
    return RedirectResponse(url="/docs")


# --- WebSocket Sensor Stream ---
@app.websocket("/ws/sensor")
async def ws_sensor(websocket: WebSocket):
    """
    WebSocket endpoint — real-time stream data sensor dari MQTT bridge.
    Dashboard connect ke sini untuk menerima data IoT secara live.
    """
    await manager.connect(websocket)
    # Kirim status koneksi awal
    await websocket.send_text(json.dumps({
        "type": "connection",
        "mqtt_connected": mqtt_connected,
        "broker": MQTT_BROKER,
        "topics": [MQTT_TOPIC_NODE1, MQTT_TOPIC_NODE2],
    }))
    try:
        while True:
            # Tunggu ping dari client (keepalive)
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)


# --- MQTT Status ---
@app.get("/api/mqtt/status", tags=["System"])
async def mqtt_status():
    """Status koneksi MQTT broker."""
    return {
        "mqtt_connected": mqtt_connected,
        "broker": MQTT_BROKER,
        "port": MQTT_PORT,
        "topics": [MQTT_TOPIC_NODE1, MQTT_TOPIC_NODE2],
        "ws_clients": len(manager.active),
    }


# --- Node Health Status Endpoint ---
@app.get("/api/nodes/status", tags=["System"])
async def get_nodes_status():
    """Mengembalikan status kesehatan Node 1 & Node 2 (ONLINE / OFFLINE / TIMEOUT)."""
    try:
        rows = execute("SELECT node_id, node_name, topic, node_type, last_seen, status FROM nodes", fetch=True)
        result = {}
        now = time.time()
        for r in rows:
            n_id = r["node_id"]
            last_dt = r["last_seen"]
            last_ts = last_dt.timestamp() if (last_dt and hasattr(last_dt, "timestamp")) else 0
            secs_ago = round(now - last_ts, 1) if last_ts > 0 else 999999
            
            # Jika > 60 detik tidak kirim data, status = OFFLINE
            computed_status = "ONLINE" if (last_ts > 0 and secs_ago <= 60) else "OFFLINE"
            
            result[n_id] = {
                "node_id": n_id,
                "node_name": r["node_name"],
                "node_type": r["node_type"],
                "topic": r["topic"],
                "status": computed_status,
                "last_seen": last_dt.strftime("%Y-%m-%d %H:%M:%S") if last_dt else None,
                "seconds_ago": secs_ago if last_ts > 0 else None
            }
        return {"nodes": result}
    except Exception as e:
        logger.error("Error fetching nodes status: %s", e)
        return {"nodes": {}}



# --- Health Check ---
@app.get("/api/health", response_model=HealthResponse, tags=["System"])
async def health_check():
    """
    Memeriksa status kesehatan server API.

    Returns:
        Status server, model, scaler, buffer, dan uptime.
    """
    uptime = time.time() - start_time if start_time else 0

    return HealthResponse(
        status="OK" if predictor else "ERROR",
        model_loaded=predictor.model_loaded if predictor else False,
        scaler_loaded=predictor.scaler_loaded if predictor else False,
        buffer_size=len(predictor.buffer) if predictor else 0,
        uptime_seconds=round(uptime, 2),
        version=API_VERSION
    )


# --- Latest Reading Public Endpoint ---
@app.get("/api/latest", tags=["Prediction"])
async def get_latest_reading():
    """Mengambil 1 data pembacaan sensor terbaru dari DB."""
    try:
        rows = execute(
            """
            SELECT id, source, created_at, status_code, status_name, confidence,
                   method, rejection_rate, fuzzy_score, pesan_diagnosa,
                   turbidity_in, ph_in, tds_in, temp_in,
                   turbidity_out, ph_out, tds_out, temp_out,
                   mangan, besi, nitrat, ecoli, coliform
            FROM sensor_readings
            ORDER BY id DESC LIMIT 1
            """,
            fetch=True
        )
        if rows:
            r = rows[0]
            ts = r["created_at"].timestamp() if hasattr(r["created_at"], "timestamp") else time.time()
            return {
                "Turbidity_In": r["turbidity_in"],
                "pH_In": r["ph_in"],
                "TDS_In": r["tds_in"],
                "Temp_In": r["temp_in"],
                "Turbidity_Out": r["turbidity_out"],
                "pH_Out": r["ph_out"],
                "TDS_Out": r["tds_out"],
                "Temp_Out": r["temp_out"],
                "Mangan": r.get("mangan", 0),
                "Besi": r.get("besi", 0),
                "Nitrat": r.get("nitrat", 0),
                "EColi": r.get("ecoli", 0),
                "Coliform": r.get("coliform", 0),
                "_server_ts": ts,
                "_db_id": r["id"],
                "_prediction": {
                    "status_code": r["status_code"],
                    "status_name": r["status_name"],
                    "confidence": r["confidence"],
                    "method": r["method"],
                    "rejection_rate": r["rejection_rate"],
                    "pesan_diagnosa": r.get("pesan_diagnosa", ""),
                }
            }
        return {}
    except Exception as e:
        logger.error("Error fetching latest reading: %s", e)
        return {}


# --- Public History Endpoint ---
@app.get("/api/history", tags=["Prediction"])
async def get_public_history(
    limit: int = Query(100, le=1000),
    node_id: str = Query("all"),
    start_date: Optional[str] = Query(None, description="Tanggal mulai (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="Tanggal akhir (YYYY-MM-DD)"),
    status: Optional[int] = Query(None, description="Filter status_code: 0, 1, 2")
):
    """
    Daftar histori pembacaan sensor dari DB dengan filter Node, Rentang Tanggal, dan Status.
    node_id: 'all' | 'node1' | 'node2'
    start_date / end_date: format YYYY-MM-DD
    """
    try:
        if node_id in ("node1", "node2"):
            where_clauses = ["r.node_id = %s"]
            params = [node_id]

            if start_date:
                clean_start = start_date.strip()[:10]
                where_clauses.append("r.created_at >= %s")
                params.append(f"{clean_start} 00:00:00")
            if end_date:
                clean_end = end_date.strip()[:10]
                where_clauses.append("r.created_at <= %s")
                params.append(f"{clean_end} 23:59:59")

            where_sql = " AND ".join(where_clauses)
            params.append(limit)

            rows = execute(
                f"""
                SELECT r.id, r.node_id, n.node_name, r.created_at,
                       r.turbidity, r.ph, r.tds, r.temp,
                       r.mangan, r.besi, r.nitrat, r.ecoli, r.coliform
                FROM node_readings r
                JOIN nodes n ON r.node_id = n.node_id
                WHERE {where_sql}
                ORDER BY r.id DESC LIMIT %s
                """,
                tuple(params),
                fetch=True
            )
            return {"data": rows, "node_filter": node_id, "start_date": start_date, "end_date": end_date}
        else:
            where_clauses = ["1=1"]
            params = []

            if status is not None:
                where_clauses.append("status_code = %s")
                params.append(status)

            if start_date:
                clean_start = start_date.strip()[:10]
                where_clauses.append("created_at >= %s")
                params.append(f"{clean_start} 00:00:00")
            if end_date:
                clean_end = end_date.strip()[:10]
                where_clauses.append("created_at <= %s")
                params.append(f"{clean_end} 23:59:59")

            where_sql = " AND ".join(where_clauses)
            params.append(limit)

            rows = execute(
                f"""
                SELECT id, source, created_at, status_code, status_name, confidence,
                       method, rejection_rate, fuzzy_score, pesan_diagnosa,
                       turbidity_in, ph_in, tds_in, temp_in,
                       turbidity_out, ph_out, tds_out, temp_out,
                       mangan, besi, nitrat, ecoli, coliform
                FROM sensor_readings
                WHERE {where_sql}
                ORDER BY id DESC LIMIT %s
                """,
                tuple(params),
                fetch=True
            )
            return {"data": rows, "node_filter": "all", "start_date": start_date, "end_date": end_date}
    except Exception as e:
        logger.error("Error fetching history: %s", e)
        return {"data": [], "node_filter": node_id, "error": str(e)}


# --- WhatsApp Test Endpoint ---
@app.post("/api/whatsapp/test", tags=["Notification"])
async def test_whatsapp(
    phone: Optional[str] = Query(None, description="Nomor WA tujuan custom (opsional)"),
    status_code: int = Query(2, description="Simulasi status (1=Peringatan, 2=Tidak Layak Minum)"),
):
    """Endpoint uji coba kirim pesan notifikasi WhatsApp ke Admin."""
    status_name = "Tidak Layak Minum (Simulasi)" if status_code == 2 else "Peringatan (Simulasi)"
    dummy_sensor = {
        "Turbidity_Out": 4.85,
        "pH_Out": 5.70,
        "TDS_Out": 350.0,
        "Temp_Out": 28.5
    }
    diagnosa = "Uji coba pengiriman alert WhatsApp dari EWS Kualitas Air Minum. Sistem mendeteksi parameter outlet melampaui ambang batas."
    success = send_whatsapp_alert(
        status_code=status_code,
        status_name=status_name,
        sensor_data=dummy_sensor,
        pesan_diagnosa=diagnosa,
        node_name="Node Sensor 2 (Outlet) - Uji Coba",
        force=True
    )
    return {
        "success": success,
        "message": "Pesan WhatsApp berhasil dikirim ke nomor admin!" if success else "Gagal mengirim pesan WhatsApp. Pastikan WA_API_TOKEN dan WA_ADMIN_PHONE sudah diisi dengan benar di file .env.",
        "status_code": status_code,
        "status_name": status_name
    }




# --- Model Info ---
@app.get("/api/model/info", response_model=ModelInfo, tags=["System"])
async def model_info():
    """
    Menampilkan informasi model CNN dan konfigurasi sistem.

    Returns:
        Arsitektur model, input shape, class mapping, dan rule-based rules.
    """
    if not predictor:
        raise HTTPException(status_code=503, detail="Model belum dimuat")

    return ModelInfo(
        model_name="1D-CNN EWS Kualitas Air Minum",
        architecture="Conv1D(64) -> BatchNorm -> Conv1D(128) -> BatchNorm -> MaxPool -> Dropout(0.3) -> Dense(128) -> Dropout(0.3) -> Dense(3, Softmax)",
        input_shape=predictor.config['input_shape'],
        n_classes=predictor.n_classes,
        class_mapping={
            "0": "Layak Minum (Normal)",
            "1": "Air Bersih (Peringatan)",
            "2": "Tidak Layak Minum (Bahaya)"
        },
        window_size=predictor.window_size,
        normalization=predictor.config['normalization'],
        rule_based_rules=[
            "Turbidity_Out > 3.0 NTU → otomatis Tidak Layak Minum (Permenkes No. 2 Tahun 2023)",
            "pH_Out < 6.5 atau > 8.5 → otomatis Tidak Layak Minum (Permenkes No. 2 Tahun 2023)",
            "Pelanggaran salah satu aturan di atas mengoverride hasil CNN (Veto Mutlak)"
        ],
        version=API_VERSION
    )


# --- Prediksi Single ---
@app.post("/api/predict", response_model=PredictionResult, tags=["Prediction"])
async def predict_single(reading: SensorReading):
    """
    Melakukan prediksi status membran RO dari satu pembacaan sensor.

    Alur:
    1. Validasi data input (otomatis oleh Pydantic)
    2. Cek rule-based PERMENKES 2023
    3. Jika aman -> tambah ke buffer -> inferensi CNN (jika buffer cukup)
    4. Return hasil prediksi

    Args:
        reading: 8 parameter sensor (Turbidity_In/Out, pH_In/Out,
                 TDS_In/Out, Temp_In/Out)

    Returns:
        PredictionResult: Status, confidence, method, recommendation
    """
    if not predictor:
        raise HTTPException(status_code=503, detail="Model belum dimuat")

    try:
        result = predictor.predict(reading)

        # ── TAMBAHAN: simpan ke DB dengan source='manual' + Notifikasi Otomatis ──
        try:
            sensor_dict = reading.model_dump()
            sensor_dict["_server_ts"] = time.time()
            save_reading_to_db(sensor_dict, result, source="manual")

            # Kirim Notifikasi WhatsApp Otomatis ke Admin jika status Peringatan (1) atau Tidak Layak Minum (2)
            if result.status_code in (1, 2):
                send_whatsapp_async(
                    status_code=result.status_code,
                    status_name=result.status_name,
                    sensor_data=sensor_dict,
                    pesan_diagnosa=result.pesan_diagnosa,
                    node_name="Node Sensor 2 (Outlet)"
                )
        except Exception as db_err:
            logger.warning("[DB] Manual predict error saat simpan/notif: %s", db_err)
        # ── AKHIR TAMBAHAN ──

        return result
    except Exception as e:
        logger.error(f"Error saat prediksi: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error prediksi: {str(e)}")


# --- Prediksi Batch ---
@app.post("/api/predict/batch", response_model=BatchPredictionResult,
          tags=["Prediction"])
async def predict_batch(batch: BatchSensorReading):
    """
    Melakukan prediksi batch untuk multiple pembacaan sensor sekaligus.

    Setiap reading diproses secara berurutan sehingga buffer
    terisi secara natural (sesuai urutan time-series).

    Args:
        batch: Object berisi list of SensorReading

    Returns:
        BatchPredictionResult: Daftar hasil prediksi + summary
    """
    if not predictor:
        raise HTTPException(status_code=503, detail="Model belum dimuat")

    try:
        results = predictor.predict_batch(batch.readings)

        # Buat summary
        status_counts = {}
        for r in results:
            status_counts[r.status_name] = status_counts.get(r.status_name, 0) + 1

        summary = {
            "total_readings": len(results),
            "status_distribution": status_counts,
            "methods_used": list(set(r.method for r in results)),
            "avg_confidence": round(
                sum(r.confidence for r in results) / len(results), 4
            ) if results else 0,
            "avg_rejection_rate": round(
                sum(r.rejection_rate for r in results) / len(results), 2
            ) if results else 0,
        }

        return BatchPredictionResult(
            results=results,
            total=len(results),
            summary=summary
        )
    except Exception as e:
        logger.error(f"Error saat batch prediksi: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error batch: {str(e)}")


# --- Buffer Status ---
@app.get("/api/buffer/status", response_model=BufferStatus, tags=["Buffer"])
async def buffer_status():
    """
    Menampilkan status buffer sliding window saat ini.

    Returns:
        Ukuran buffer, kapasitas, dan status kesiapan untuk CNN.
    """
    if not predictor:
        raise HTTPException(status_code=503, detail="Model belum dimuat")

    oldest = predictor.timestamps[0] if predictor.timestamps else None
    newest = predictor.timestamps[-1] if predictor.timestamps else None

    return BufferStatus(
        current_size=len(predictor.buffer),
        max_size=predictor.window_size,
        is_ready=len(predictor.buffer) >= predictor.window_size,
        oldest_entry=oldest,
        newest_entry=newest
    )


# --- Buffer Reset ---
@app.delete("/api/buffer/reset", tags=["Buffer"])
async def buffer_reset():
    """
    Reset (kosongkan) buffer sliding window.

    Berguna saat ingin memulai sesi pemantauan baru
    tanpa data historis sebelumnya.

    Returns:
        Konfirmasi reset.
    """
    if not predictor:
        raise HTTPException(status_code=503, detail="Model belum dimuat")

    predictor.reset_buffer()
    return {
        "status": "OK",
        "message": "Buffer berhasil di-reset",
        "buffer_size": 0
    }

# ============================================================================
# AUTH ENDPOINTS
# ============================================================================


@app.post("/api/auth/login", tags=["Auth"])
async def login(
    username: str = Form(...),
    password: str = Form(...),
    request: Request = None,
):
    """Login admin. Return JWT token jika berhasil."""
    try:
        rows = execute(
            "SELECT * FROM users WHERE username = %s",
            (username,),
            fetch=True,
        )

        # Jika user 'admin' belum ada di DB, buat otomatis
        if not rows and username == "admin" and password == "admin123":
            h = hash_password("admin123")
            execute(
                "INSERT INTO users (username, password_hash, role) VALUES (%s, %s, %s)",
                ("admin", h, "admin"),
            )
            rows = execute("SELECT * FROM users WHERE username = %s", ("admin",), fetch=True)

        if rows and verify_password(password, rows[0]["password_hash"]):
            user = rows[0]
            token = create_token(user["id"], user["username"], user["role"])
            execute("UPDATE users SET last_login = NOW() WHERE id = %s", (user["id"],))
            execute(
                """
                INSERT INTO access_logs (user_id, username, action, endpoint, status_code)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (user["id"], username, "LOGIN", "/api/auth/login", 200),
            )
            return {
                "access_token": token,
                "token_type": "bearer",
                "user": {"username": user["username"], "role": user["role"]},
            }
    except Exception as e:
        logger.warning(f"[AUTH] Error query/seed DB user: {e}")

    # Fallback jika DB belum dikonfigurasi / offline
    if username == "admin" and password == "admin123":
        token = create_token(1, "admin", "admin")
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": {"username": "admin", "role": "admin"},
        }

    raise HTTPException(status_code=401, detail="Username atau password salah.")


@app.get("/api/auth/verify", tags=["Auth"])
async def verify_token_endpoint(current_user: dict = Depends(get_current_admin)):
    """Verifikasi apakah token masih valid."""
    return {"valid": True, "user": current_user}


# ============================================================================
# PUBLIC ENDPOINTS (untuk guest dashboard)
# ============================================================================


@app.get("/api/readings/latest", tags=["Public"])
async def public_latest(n: int = 10):
    """N pembacaan terbaru — endpoint publik untuk guest dashboard."""
    rows = execute(
        """
        SELECT id, created_at, source, status_code, status_name,
               turbidity_out, ph_out, tds_out, temp_out,
               turbidity_in, ph_in, tds_in, temp_in,
               confidence, method, rejection_rate, fuzzy_score
        FROM sensor_readings
        ORDER BY created_at DESC LIMIT %s
        """,
        (n,),
        fetch=True,
    )
    return {"data": rows}


@app.get("/api/readings/stats", tags=["Public"])
async def public_stats():
    """Statistik ringkas — endpoint publik untuk kartu summary di guest."""
    rows = execute(
        """
        SELECT
            COUNT(*) as total,
            SUM(CASE WHEN status_code = 0 THEN 1 ELSE 0 END) as layak,
            SUM(CASE WHEN status_code = 1 THEN 1 ELSE 0 END) as peringatan,
            SUM(CASE WHEN status_code = 2 THEN 1 ELSE 0 END) as tidak_layak,
            ROUND(AVG(rejection_rate), 2) as avg_rejection_rate,
            MAX(created_at) as last_reading
        FROM sensor_readings
        WHERE created_at >= NOW() - INTERVAL 24 HOUR
        """,
        fetch=True,
    )
    return {"data": rows[0] if rows else {}}


# Tambahan router admin (semua endpoint /api/admin/*)
from api.routes_admin import router as admin_router

app.include_router(admin_router)


# ============================================================================
# ENTRY POINT
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "api.main:app",
        host="0.0.0.0",
        port=8080,
        reload=True,
        log_level="info"
    )
