"""
api/telegram_bot.py
Bot Interaktif Telegram untuk Monitoring Real-Time Kualitas Air Minum.
Mendukung interaksi 2 arah via tombol dan perintah teks (/status, /node1, /node2, /rekap, dll).
"""

import os
import time
import logging
import threading
from typing import Optional, Dict, Any
import requests

from api.database import execute

logger = logging.getLogger(__name__)

# State thread polling
_bot_thread: Optional[threading.Thread] = None
_is_running = False

# Keyboard interaktif Telegram (Tampil di bawah layar HP pengguna)
REPLY_KEYBOARD = {
    "keyboard": [
        [{"text": "💧 Status Kualitas Air"}, {"text": "📊 Rekap 24 Jam"}],
        [{"text": "💧 Node 1 (Inlet)"}, {"text": "🚰 Node 2 (Outlet)"}],
        [{"text": "ℹ️ Panduan / Bantuan"}]
    ],
    "resize_keyboard": True,
    "is_persistent": True
}


def send_telegram_reply(chat_id: Any, text: str, reply_markup: Optional[dict] = None) -> bool:
    """Kirim pesan balasan ke pengguna Telegram."""
    token = os.getenv("WA_API_TOKEN", "").strip()
    if not token:
        return False

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": str(chat_id),
        "text": text,
        "parse_mode": "Markdown",
        "reply_markup": reply_markup or REPLY_KEYBOARD
    }

    try:
        resp = requests.post(url, json=payload, timeout=10)
        return resp.status_code == 200
    except Exception as e:
        logger.error(f"[Telegram Bot] Gagal mengirim pesan ke {chat_id}: {e}")
        return False


def get_latest_monitoring_text() -> str:
    """Ambil dan format data telemetri kualitas air paling mutakhir dari database."""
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

        if not rows:
            return (
                "⚠️ *Belum ada data telemetri di database.*\n\n"
                "Pastikan perangkat IoT Node 1 & Node 2 aktif mengirim data via MQTT atau jalankan simulasi di Dashboard."
            )

        r = rows[0]
        status_code = r.get("status_code", 0)
        status_name = r.get("status_name", "Layak Minum")
        created_at = r.get("created_at")

        if created_at:
            if hasattr(created_at, "strftime"):
                waktu_str = created_at.strftime("%d-%m-%Y %H:%M:%S")
            else:
                waktu_str = str(created_at)
        else:
            waktu_str = time.strftime("%d-%m-%Y %H:%M:%S")

        # Badge status
        if status_code == 2:
            badge = "🚨 *STATUS: TIDAK LAYAK MINUM (BAHAYA)* 🚨"
            icon = "❌"
        elif status_code == 1:
            badge = "⚠️ *STATUS: PERINGATAN (KUALITAS MENURUN)* ⚠️"
            icon = "⚠️"
        else:
            badge = "✅ *STATUS: AIR LAYAK MINUM (NORMAL)*"
            icon = "✅"

        # Rejection rate
        rej_rate = r.get("rejection_rate")
        rej_str = f"{float(rej_rate):.1f}%" if rej_rate is not None else "-"

        # Ambil status node online/offline
        node_status = {}
        try:
            node_rows = execute("SELECT node_id, status, last_seen FROM nodes", fetch=True)
            for n in node_rows:
                node_status[n["node_id"]] = n["status"]
        except Exception:
            pass

        n1_st = "🟢 Online" if node_status.get("node1") == "ONLINE" else "⚪ " + node_status.get("node1", "Tersedia")
        n2_st = "🟢 Online" if node_status.get("node2") == "ONLINE" else "⚪ " + node_status.get("node2", "Tersedia")

        msg = [
            "💧 *MONITORING KUALITAS AIR REAL-TIME*",
            "━━━━━━━━━━━━━━━━━━━━━━",
            f"{badge}",
            f"📅 *Waktu Data:* `{waktu_str}`",
            f"📡 *Sumber:* `{r.get('source', 'MQTT Real').upper()}`",
            "",
            f"🚰 *NODE 2 — OUTLET (Air Minum Hasil Filtrasi)* [{n2_st}]",
            f"  • *Kekeruhan:* `{float(r.get('turbidity_out', 0)):.2f} NTU` _(Batas: ≤3.0)_",
            f"  • *pH Air:* `{float(r.get('ph_out', 7)):.2f}` _(Batas: 6.5 - 8.5)_",
            f"  • *TDS:* `{float(r.get('tds_out', 0)):.1f} ppm` _(Batas: ≤300)_",
            f"  • *Suhu:* `{float(r.get('temp_out', 25)):.1f} °C`",
            "",
            f"💧 *NODE 1 — INLET (Air Baku Sebelum Filtrasi)* [{n1_st}]",
            f"  • *Kekeruhan:* `{float(r.get('turbidity_in', 0)):.2f} NTU`",
            f"  • *pH Air:* `{float(r.get('ph_in', 7)):.2f}`",
            f"  • *TDS:* `{float(r.get('tds_in', 0)):.1f} ppm`",
            f"  • *Suhu:* `{float(r.get('temp_in', 25)):.1f} °C`",
            "",
            "🔬 *Analisis Membran RO & AI:*",
            f"  • *Efisiensi Reduksi TDS (Rejection):* `{rej_str}`",
            f"  • *Metode Analisis:* `{r.get('method', '1D-CNN + Permenkes')}`",
            f"  • *Confidence AI:* `{float(r.get('confidence', 1.0))*100:.1f}%`",
            "",
            "📋 *Diagnosa Sistem:*",
            f"_{r.get('pesan_diagnosa') or 'Kualitas air memenuhi baku mutu Permenkes No. 2 Tahun 2023.'}_",
            "━━━━━━━━━━━━━━━━━━━━━━",
            "_Ketik /status untuk refresh data terbaru kapan saja._"
        ]

        return "\n".join(msg)

    except Exception as e:
        logger.error(f"[Telegram Bot] Error generating status: {e}")
        return f"❌ *Gagal mengambil data monitoring:* `{str(e)}`"


def get_node_telemetry_text(node_id: str) -> str:
    """Ambil data telemetri spesifik per node sensor."""
    node_name = "Node Sensor 1 (Inlet - Air Baku)" if node_id == "node1" else "Node Sensor 2 (Outlet - Air Bersih)"
    try:
        rows = execute(
            """
            SELECT id, node_id, turbidity, ph, tds, temp, created_at
            FROM node_readings
            WHERE node_id = %s
            ORDER BY id DESC LIMIT 1
            """,
            (node_id,),
            fetch=True
        )

        if not rows:
            return f"⚠️ *Belum ada data telemetri individual untuk {node_name}.*"

        r = rows[0]
        created_at = r.get("created_at")
        waktu_str = created_at.strftime("%d-%m-%Y %H:%M:%S") if hasattr(created_at, "strftime") else str(created_at)

        return (
            f"📡 *TELEMETRI {node_name.upper()}*\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📅 *Waktu:* `{waktu_str}`\n"
            f"💧 *Kekeruhan (Turbidity):* `{float(r.get('turbidity', 0)):.2f} NTU`\n"
            f"🧪 *Derajat Keasaman (pH):* `{float(r.get('ph', 7)):.2f}`\n"
            f"🧂 *TDS (Padatan Terlarut):* `{float(r.get('tds', 0)):.1f} ppm`\n"
            f"🌡️ *Suhu Air:* `{float(r.get('temp', 25)):.1f} °C`\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "_Data real-time dari sensor hardware ESP32/IoT._"
        )
    except Exception as e:
        return f"❌ *Gagal mengambil data node:* `{str(e)}`"


def get_24h_summary_text() -> str:
    """Ringkasan statistik pembacaan sensor dalam 24 jam terakhir."""
    try:
        rows = execute(
            """
            SELECT 
                COUNT(*) as total,
                SUM(CASE WHEN status_code = 0 THEN 1 ELSE 0 END) as layak,
                SUM(CASE WHEN status_code = 1 THEN 1 ELSE 0 END) as peringatan,
                SUM(CASE WHEN status_code = 2 THEN 1 ELSE 0 END) as bahaya,
                AVG(turbidity_out) as avg_turb,
                AVG(ph_out) as avg_ph,
                AVG(tds_out) as avg_tds,
                AVG(temp_out) as avg_temp
            FROM sensor_readings
            WHERE created_at >= NOW() - INTERVAL 24 HOUR
            """,
            fetch=True
        )

        if not rows or rows[0].get("total", 0) == 0:
            return "📊 *Belum ada data sensor dalam 24 jam terakhir.*"

        r = rows[0]
        total = r.get("total", 0)
        layak = r.get("layak", 0)
        peringatan = r.get("peringatan", 0)
        bahaya = r.get("bahaya", 0)

        pct_layak = (layak / total * 100) if total else 0
        pct_peringatan = (peringatan / total * 100) if total else 0
        pct_bahaya = (bahaya / total * 100) if total else 0

        return (
            "📊 *REKAP KUALITAS AIR (24 JAM TERAKHIR)*\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📈 *Total Sampel Pembacaan:* `{total}`\n"
            f"✅ *Layak Minum:* `{layak}` ({pct_layak:.1f}%)\n"
            f"⚠️ *Peringatan:* `{peringatan}` ({pct_peringatan:.1f}%)\n"
            f"🚨 *Tidak Layak Minum:* `{bahaya}` ({pct_bahaya:.1f}%)\n"
            "\n"
            "📉 *Rata-Rata Parameter Air Minum (Outlet):*\n"
            f"  • Rata-rata Kekeruhan: `{float(r.get('avg_turb') or 0):.2f} NTU`\n"
            f"  • Rata-rata pH: `{float(r.get('avg_ph') or 7):.2f}`\n"
            f"  • Rata-rata TDS: `{float(r.get('avg_tds') or 0):.1f} ppm`\n"
            f"  • Rata-rata Suhu: `{float(r.get('avg_temp') or 25):.1f} °C`\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "_Sistem EWS Kualitas Air Minum (Permenkes No. 2/2023)_"
        )
    except Exception as e:
        return f"❌ *Gagal mengambil rekap statistik:* `{str(e)}`"


def get_help_text() -> str:
    """Teks bantuan dan panduan perintah bot."""
    return (
        "🤖 *SELAMAT DATANG DI BOT EWS KUALITAS AIR*\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        "Gunakan tombol di bawah layar atau ketik perintah:\n\n"
        "💧 `/status` atau `/cek` — Cek kualitas air & telemetri terbaru\n"
        "💧 `/node1` — Cek data sensor Node 1 (Inlet / Air Baku)\n"
        "🚰 `/node2` — Cek data sensor Node 2 (Outlet / Air Bersih)\n"
        "📊 `/rekap` — Ringkasan statistik 24 jam terakhir\n"
        "ℹ️ `/help` — Tampilkan bantuan ini\n\n"
        "🔔 *Fitur Peringatan Otomatis:*\n"
        "Bot ini akan secara otomatis mengirim pesan darurat jika terdeteksi status *Peringatan* atau *Tidak Layak Minum*!\n"
        "━━━━━━━━━━━━━━━━━━━━━━"
    )


def handle_user_command(chat_id: Any, text: str):
    """Proses perintah atau teks yang dikirim pengguna ke bot Telegram."""
    cmd = (text or "").strip().lower()

    if cmd in ("/start", "/help", "bantuan", "panduan", "ℹ️ panduan / bantuan"):
        response = get_help_text()
    elif cmd in ("/status", "/cek", "/monitoring", "status", "cek", "💧 status kualitas air", "monitoring"):
        response = get_latest_monitoring_text()
    elif cmd in ("/node1", "/inlet", "node1", "inlet", "💧 node 1 (inlet)"):
        response = get_node_telemetry_text("node1")
    elif cmd in ("/node2", "/outlet", "node2", "outlet", "🚰 node 2 (outlet)"):
        response = get_node_telemetry_text("node2")
    elif cmd in ("/rekap", "/stats", "/statistik", "rekap", "statistik", "📊 rekap 24 jam"):
        response = get_24h_summary_text()
    else:
        response = (
            f"Perintah `{text}` tidak dikenali.\n\n"
            "Silakan pilih tombol di bawah atau ketik `/status` untuk melihat kualitas air terkini."
        )

    send_telegram_reply(chat_id, response)


def _telegram_polling_loop():
    """Background polling loop untuk menerima pesan Telegram secara real-time."""
    global _is_running
    offset = 0
    token = os.getenv("WA_API_TOKEN", "").strip()

    logger.info("[Telegram Bot] Polling service aktif & siap menerima perintah dari user.")

    while _is_running:
        token = os.getenv("WA_API_TOKEN", "").strip()
        if not token:
            time.sleep(5)
            continue

        try:
            url = f"https://api.telegram.org/bot{token}/getUpdates"
            params = {
                "offset": offset,
                "timeout": 20,
                "allowed_updates": ["message"]
            }
            resp = requests.get(url, params=params, timeout=25)

            if resp.status_code == 200:
                data = resp.json()
                if data.get("ok"):
                    for update in data.get("result", []):
                        offset = update["update_id"] + 1
                        msg = update.get("message")
                        if msg and "text" in msg:
                            chat_id = msg["chat"]["id"]
                            user_text = msg["text"]
                            user_name = msg.get("from", {}).get("first_name", "User")
                            logger.info(f"[Telegram Bot] Pesan dari {user_name} ({chat_id}): '{user_text}'")
                            handle_user_command(chat_id, user_text)
            elif resp.status_code == 409:
                # Konflik webhook vs getUpdates
                logger.warning("[Telegram Bot] Konflik getUpdates (mungkin webhook masih aktif). Mencoba menghapus webhook...")
                try: requests.post(f"https://api.telegram.org/bot{token}/deleteWebhook", timeout=5)
                except Exception: pass
                time.sleep(3)
            else:
                time.sleep(3)

        except requests.exceptions.Timeout:
            continue
        except Exception as e:
            logger.debug(f"[Telegram Bot] Polling loop error: {e}")
            time.sleep(3)


def start_telegram_bot_service():
    """Mulai layanan Telegram Bot di background thread."""
    global _bot_thread, _is_running
    is_tg = (
        os.getenv("WA_GATEWAY", "fonnte").lower().strip() == "telegram" or
        os.getenv("TELEGRAM_ENABLED", "false").lower() in ("true", "1", "yes")
    )
    token = os.getenv("WA_API_TOKEN", "").strip()

    if not is_tg or not token:
        logger.info("[Telegram Bot] Layanan bot polling tidak diaktifkan (WA_GATEWAY bukan telegram).")
        return None

    if _bot_thread and _bot_thread.is_alive():
        return _bot_thread

    _is_running = True
    _bot_thread = threading.Thread(
        target=_telegram_polling_loop,
        daemon=True,
        name="TelegramBot-Polling"
    )
    _bot_thread.start()
    return _bot_thread


def stop_telegram_bot_service():
    """Hentikan layanan Telegram Bot."""
    global _is_running
    _is_running = False
