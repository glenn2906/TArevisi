"""
api/notification.py
Modul Notifikasi WhatsApp untuk Sistem EWS Kualitas Air Minum.
Mendukung gateway WhatsApp (Fonnte, CallMeBot, Webhook) dengan mekanisme Cooldown/Anti-Spam.
"""

import os
import time
import logging
import threading
from typing import Dict, Any, Optional
import requests

logger = logging.getLogger(__name__)

# State memori untuk Cooldown Anti-Spam
_last_alert_time: float = 0.0
_last_status_code: Optional[int] = None
_lock = threading.Lock()


def format_whatsapp_message(
    status_code: int,
    status_name: str,
    sensor_data: Dict[str, Any],
    pesan_diagnosa: str = "",
    node_name: str = "Node Sensor 2 (Outlet / Hasil Filtrasi)"
) -> str:
    """Format pesan notifikasi WhatsApp yang rapi dan informatif."""
    current_time = time.strftime("%d-%m-%Y %H:%M:%S")
    
    if status_code == 2:
        badge = "🚨 *[BAHAYA: AIR TIDAK LAYAK MINUM]* 🚨"
        level_desc = "Tingkat Kritis: *TIDAK LAYAK MINUM*"
        icon_status = "❌"
    elif status_code == 1:
        badge = "⚠️ *[PERINGATAN: KUALITAS AIR MENURUN]* ⚠️"
        level_desc = "Tingkat Peringatan: *AIR BERSIH / PERLU PENGAWASAN*"
        icon_status = "⚠️"
    else:
        badge = "✅ *[INFORMASI: KUALITAS AIR NORMAL]*"
        level_desc = "Status: *LAYAK MINUM*"
        icon_status = "✅"

    turb_out = sensor_data.get("Turbidity_Out", sensor_data.get("turbidity_out", "-"))
    ph_out = sensor_data.get("pH_Out", sensor_data.get("ph_out", "-"))
    tds_out = sensor_data.get("TDS_Out", sensor_data.get("tds_out", "-"))
    temp_out = sensor_data.get("Temp_Out", sensor_data.get("temp_out", "-"))

    # Format angka desimal jika float
    try: turb_out = f"{float(turb_out):.2f}"
    except (ValueError, TypeError): pass
    try: ph_out = f"{float(ph_out):.2f}"
    except (ValueError, TypeError): pass
    try: tds_out = f"{float(tds_out):.1f}"
    except (ValueError, TypeError): pass
    try: temp_out = f"{float(temp_out):.1f}"
    except (ValueError, TypeError): pass

    msg_lines = [
        badge,
        "━━━━━━━━━━━━━━━━━━━━━━",
        f"📅 *Waktu:* {current_time}",
        f"📍 *Lokasi Sensor:* {node_name}",
        f"{icon_status} *Status:* {status_name}",
        f"ℹ️ {level_desc}",
        "",
        "📊 *Parameter Sensor Kritis (Outlet):*",
        f"  • *Kekeruhan (Turbidity):* {turb_out} NTU _(Batas: ≤3.0)_",
        f"  • *Derajat Keasaman (pH):* {ph_out} _(Batas: 6.5 - 8.5)_",
        f"  • *TDS (Total Padatan):* {tds_out} ppm _(Batas: ≤300)_",
        f"  • *Suhu Air:* {temp_out} °C",
        "",
        "🩺 *Diagnosa & Rekomendasi Sistem:*",
        f"_{pesan_diagnosa or 'Terjadi anomali pada sensor Outlet. Segera lakukan pengecekan membran filter dan instalasi.'}_",
        "",
        "🔗 *Aksi Admin Segera:*",
        "  1. Periksa unit filtrasi membran RO / Filter Sedimen.",
        "  2. Buka Web Dashboard EWS untuk detail grafik telemetri.",
        "━━━━━━━━━━━━━━━━━━━━━━",
        "_Sistem EWS Kualitas Air Minum (Permenkes No. 2/2023)_"
    ]
    
    return "\n".join(msg_lines)


def _send_http_request(message: str, target_phone: Optional[str] = None) -> bool:
    """Kirim HTTP request ke provider WhatsApp gateway."""
    provider = os.getenv("WA_GATEWAY", "fonnte").lower().strip()
    token = os.getenv("WA_API_TOKEN", "").strip()
    target = (target_phone or os.getenv("WA_ADMIN_PHONE", "")).strip()

    if not target:
        logger.warning("[WhatsApp] Nomor tujuan admin belum dikonfigurasi di WA_ADMIN_PHONE!")
        return False

    try:
        if provider == "fonnte":
            if not token:
                logger.warning("[WhatsApp] WA_API_TOKEN kosong untuk provider Fonnte!")
                return False

            url = "https://api.fonnte.com/send"
            headers = {"Authorization": token}
            payload = {
                "target": target,
                "message": message,
                "countryCode": "62",
            }
            resp = requests.post(url, headers=headers, data=payload, timeout=10)
            if resp.status_code == 200:
                try:
                    res_json = resp.json()
                    if res_json.get("status") is True:
                        logger.info(f"[WhatsApp-Fonnte] Pesan BERHASIL terkirim ke {target}!")
                        return True
                    else:
                        reason = res_json.get("reason", "Unknown error")
                        logger.warning(
                            f"[WhatsApp-Fonnte] Gagal mengirim pesan ({reason}). "
                            "Pastikan Device di dashboard Fonnte sudah Connect (Scan QR WhatsApp)!"
                        )
                        return False
                except Exception:
                    logger.info(f"[WhatsApp-Fonnte] Response: {resp.text}")
                    return True
            else:
                logger.error(f"[WhatsApp-Fonnte] Gagal mengirim ({resp.status_code}): {resp.text}")
                return False

        elif provider == "callmebot":
            # CallMeBot WhatsApp API (Free)
            # URL: https://api.callmebot.com/whatsapp.php?phone=[phone]&text=[text]&apikey=[apikey]
            if not token:
                logger.warning("[WhatsApp] WA_API_TOKEN kosong untuk CallMeBot API key!")
                return False

            # Format nomor CallMeBot harus ada kode negara (misal +628...)
            phone = target
            if phone.startswith("0"):
                phone = "+62" + phone[1:]
            elif not phone.startswith("+"):
                phone = "+" + phone

            url = "https://api.callmebot.com/whatsapp.php"
            params = {
                "phone": phone,
                "text": message,
                "apikey": token
            }
            resp = requests.get(url, params=params, timeout=15)
            if resp.status_code == 200:
                logger.info(f"[WhatsApp-CallMeBot] Pesan terkirim ke {phone}")
                return True
            else:
                logger.error(f"[WhatsApp-CallMeBot] Gagal mengirim: {resp.text}")
                return False

        elif provider == "telegram":
            # Telegram Bot API (100% Free & Unlimited)
            chat_id = target or os.getenv("TELEGRAM_CHAT_ID", "")
            if not token:
                logger.warning("[Telegram] WA_API_TOKEN (Bot Token) kosong!")
                return False
            url = f"https://api.telegram.org/bot{token}/sendMessage"
            payload = {
                "chat_id": chat_id,
                "text": message,
            }
            resp = requests.post(url, json=payload, timeout=10)
            if resp.status_code == 200:
                logger.info(f"[Telegram] Pesan alert BERHASIL terkirim ke ID {chat_id}!")
                return True
            else:
                logger.error(f"[Telegram] Gagal mengirim ({resp.status_code}): {resp.text}")
                return False

        elif provider in ("webhook", "custom"):
            webhook_url = os.getenv("WA_WEBHOOK_URL", "").strip()
            if not webhook_url:
                logger.warning("[WhatsApp] WA_WEBHOOK_URL kosong!")
                return False
            payload = {
                "phone": target,
                "message": message,
                "timestamp": time.time()
            }
            headers = {"Content-Type": "application/json"}
            if token:
                headers["Authorization"] = f"Bearer {token}"
            resp = requests.post(webhook_url, json=payload, headers=headers, timeout=10)
            return resp.status_code in (200, 201, 202)

        else:
            logger.warning(f"[WhatsApp] Provider '{provider}' tidak dikenali. Gunakan 'fonnte', 'callmebot', 'telegram', atau 'webhook'.")
            return False

    except Exception as e:
        logger.error(f"[WhatsApp] Exception saat kirim notifikasi: {e}")
        return False


def send_whatsapp_alert(
    status_code: int,
    status_name: str,
    sensor_data: Dict[str, Any],
    pesan_diagnosa: str = "",
    node_name: str = "Node Sensor 2 (Outlet)",
    force: bool = False
) -> bool:
    """
    Kirim notifikasi WhatsApp ke Admin jika status = 1 (Peringatan) atau 2 (Tidak Layak Minum).
    
    Fitur:
    - Hanya memproses status_code 1 (Peringatan) & 2 (Tidak Layak Minum)
    - Mekanisme Cooldown Anti-Spam: Mencegah banjir pesan saat sensor terus mengirim data
    - Escalation trigger: Jika status naik dari Peringatan (1) ke Bahaya (2), langsung dikirim
    - Aman dijalankan di background thread
    """
    global _last_alert_time, _last_status_code

    is_enabled = os.getenv("WA_ENABLED", "true").lower() in ("true", "1", "yes")
    if not is_enabled and not force:
        return False

    # Jika status normal (0), reset status tracking agar jika nanti anomali lagi langsung terkirim
    if status_code == 0:
        with _lock:
            _last_status_code = 0
        return False

    # Hanya kirim jika Peringatan (1) atau Tidak Layak Minum (2)
    if status_code not in (1, 2) and not force:
        return False

    cooldown_minutes = int(os.getenv("WA_COOLDOWN_MINUTES", "15"))
    cooldown_seconds = cooldown_minutes * 60
    now = time.time()

    with _lock:
        # Cek apakah harus di-skip karena cooldown
        if not force:
            # Jika status sama dan belum lewat cooldown -> skip
            if _last_status_code == status_code and (now - _last_alert_time) < cooldown_seconds:
                remaining = int((cooldown_seconds - (now - _last_alert_time)) / 60)
                logger.debug(f"[WhatsApp] Cooldown aktif untuk status {status_code}. Sisa waktu: ~{remaining} menit.")
                return False

        # Update tracking cooldown
        _last_alert_time = now
        _last_status_code = status_code

    # Format pesan
    message = format_whatsapp_message(
        status_code=status_code,
        status_name=status_name,
        sensor_data=sensor_data,
        pesan_diagnosa=pesan_diagnosa,
        node_name=node_name
    )

    # Kirim pesan
    logger.info(f"[WhatsApp] Mengirim alert Kualitas Air ({status_name}) ke admin...")
    return _send_http_request(message)


def send_whatsapp_async(
    status_code: int,
    status_name: str,
    sensor_data: Dict[str, Any],
    pesan_diagnosa: str = "",
    node_name: str = "Node Sensor 2 (Outlet)",
    force: bool = False
):
    """Jalankan send_whatsapp_alert secara non-blocking di background thread."""
    thread = threading.Thread(
        target=send_whatsapp_alert,
        args=(status_code, status_name, sensor_data, pesan_diagnosa, node_name, force),
        daemon=True,
        name="WhatsApp-Notifier"
    )
    thread.start()
