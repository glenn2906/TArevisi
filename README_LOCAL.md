# 💧 Panduan Menjalankan Smart Water System di Localhost

Dokumen ini berisi panduan langkah-demi-langkah untuk menjalankan sistem **Smart Water — Early Warning System** (Backend FastAPI & Frontend React Dashboard) di environment **Localhost**.

> ⚠️ **CATATAN PENTING**:  
> Perangkat model AI (`model/best_model.keras`) dan file scaler (`data/processed/minmax_scaler.joblib`) **sudah tersedia** di dalam repositori. **Anda TIDAK PERLU menjalankan script `generate_dataset.py`**, `preprocess_data.py`, atau `train_model.py`.

---

## 📋 Prasyarat

Sebelum memulai, pastikan perangkat komputer Anda sudah terinstal:
- **Python** (versi 3.10 atau lebih baru)
- **Node.js** (versi 18 atau lebih baru) dan **npm**
- **MySQL Database** (Opsional - jika ingin menyimpan histori data ke database)

---

## 🚀 Langkah-Langkah Menjalankan

### 1️⃣ Konfigurasi File `.env` (PENTING untuk MQTT & DB)
Buat / edit file `.env` di folder utama proyek (`TArevisi-main`).

#### Jika Menggunakan **HiveMQ Cloud TLS** (Memerlukan Username & Password):
```env
MQTT_BROKER=e7125e4dc1b04001b239409aa25580b9.s1.eu.hivemq.cloud
MQTT_PORT=8883
MQTT_TOPIC_NODE1=aquaguard/sensor/node1
MQTT_TOPIC_NODE2=aquaguard/sensor/node2
MQTT_USER=username_hivemq_anda
MQTT_PASSWORD=password_hivemq_anda
MQTT_USE_TLS=true
```

#### Jika Menggunakan **Broker Publik HiveMQ** (Tanpa Login):
```env
MQTT_BROKER=broker.hivemq.com
MQTT_PORT=1883
MQTT_TOPIC_NODE1=aquaguard/sensor/node1
MQTT_TOPIC_NODE2=aquaguard/sensor/node2
MQTT_USER=
MQTT_PASSWORD=
MQTT_USE_TLS=false
```

---

### 2️⃣ Install Dependensi Backend (Python)
Buka terminal / PowerShell di direktori utama proyek (`TArevisi-main`) dan jalankan:

```bash
pip install -r requirements.txt
```

---

### 3️⃣ Install Dependensi Frontend (Node.js)
Masuk ke folder `dashboard` dan install paket frontend:

```bash
cd dashboard
npm install
cd ..
```

---

### 4️⃣ Jalankan Server Backend (FastAPI)
Di direktori utama proyek (`TArevisi-main`), jalankan server FastAPI menggunakan `uvicorn`:

```bash
uvicorn api.main:app --reload --host 127.0.0.1 --port 8000
```

- 🌐 **Backend API**: [http://localhost:8000](http://localhost:8000)
- 📜 **Dokumentasi Swagger API**: [http://localhost:8000/docs](http://localhost:8000/docs)
- 🔌 **WebSocket Stream**: `ws://localhost:8000/ws/sensor`

---

### 5️⃣ Jalankan Server Frontend (React + Vite)
Buka **terminal baru** (biarkan terminal backend tetap berjalan), lalu masuk ke folder `dashboard` dan jalankan server pengembangan:

```bash
cd dashboard
npm run dev
```

- 🖥️ **Dashboard Aplikasi**: [http://localhost:5173](http://localhost:5173)

---

### 6️⃣ (Opsional) Setup Database MySQL
Jika ingin menyimpan data telemetry dan histori prediksi ke database local:
1. Pastikan MySQL Server (XAMPP / MySQL Service) aktif di `localhost:3306`.
2. Impor schema database dari file `database/schema.sql` menggunakan phpMyAdmin / MySQL CLI:
   ```bash
   mysql -u root -p < database/schema.sql
   ```
3. Sesuaikan `DB_USER` dan `DB_PASSWORD` di file `.env`.

---

## 📁 Ringkasan Arsitektur & Endpoint Utama

| Layer | URL / Command | Function |
|-------|---------------|----------|
| **Backend API** | `http://localhost:8000` | Server FastAPI, model inference, MQTT bridge |
| **API Docs** | `http://localhost:8000/docs` | Dokumentasi interaktif Swagger |
| **Frontend** | `http://localhost:5173` | Dashboard React + Recharts + Tailwind CSS |
| **Health Check** | `http://localhost:8000/api/health` | Cek status server & model |

---

## 💡 Troubleshooting: Kenapa Data MQTT Node 1 Tidak Masuk?

Jika data Node 1 dari HiveMQ Cloud sudah terkirim namun **tidak muncul di Dashboard dan Database**, penyebabnya adalah:

1. **Autentikasi MQTT Gagal (`rc=5`)**:
   - Backend mencoba terhubung ke HiveMQ Cloud (`*.hivemq.cloud`) di port `8883` tanpa `MQTT_USER` dan `MQTT_PASSWORD`.
   - HiveMQ Cloud menolak koneksi backend dengan respon `Connection Refused: Not Authorized (rc=5)`.
   - **Solusi**: Isi `MQTT_USER` dan `MQTT_PASSWORD` di file `.env`, lalu restart server backend FastAPI.

2. **Backend Tidak Terhubung ke WebSocket Frontend**:
   - Karena backend gagal terhubung ke broker MQTT, callback penerima pesan tidak pernah aktif, sehingga tidak ada payload yang di-broadcast via WebSocket ke Dashboard Frontend.

3. **Database MySQL Belum Dibuat / Service Tidak Aktif**:
   - Data sensor disimpan ke DB hanya saat pesan MQTT berhasil diterima oleh backend.
   - Pastikan database `smartwater_ews` sudah dibuat menggunakan file `database/schema.sql`.
