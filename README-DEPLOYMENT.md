# 🚀 Panduan Deployment AquaGuard EWS — Free Hosting

Sistem EWS Kualitas Air Minum ini terdiri dari 3 komponen yang di-hosting secara terpisah:

| Komponen | Platform | Biaya |
| :--- | :--- | :--- |
| 🗄️ Database MySQL | TiDB Cloud Serverless | GRATIS (25GB) |
| ⚙️ Backend FastAPI | Koyeb | GRATIS (1 service) |
| 🌐 Frontend React | Vercel | GRATIS (unlimited) |

---

## Langkah 1: Database — TiDB Cloud Serverless

### 1.1 Buat Akun & Cluster
1. Buka [https://tidbcloud.com](https://tidbcloud.com) → klik **Start for Free**
2. Daftar dengan akun Google/GitHub (tidak perlu kartu kredit)
3. Klik **Create Cluster** → pilih **Serverless**
4. Pilih region: **AWS - ap-southeast-1 (Singapore)** (paling dekat Indonesia)
5. Beri nama cluster, lalu klik **Create**

### 1.2 Setup Database
1. Di halaman cluster, klik **Connect** → pilih **General**
2. Catat informasi berikut (akan dipakai di Koyeb nanti):
   ```
   Host: gateway01.ap-southeast-1.prod.aws.tidbcloud.com
   Port: 4000
   Username: your_username.root
   Password: (klik "Generate Password" lalu simpan!)
   Database: test (kita ganti dengan smartwater_ews)
   ```
3. Klik **SQL Editor** di sidebar kiri
4. Jalankan perintah berikut untuk membuat database:
   ```sql
   CREATE DATABASE smartwater_ews;
   USE smartwater_ews;
   ```
5. Salin dan jalankan seluruh isi file `database/schema.sql`

> ⚠️ **Penting**: TiDB Cloud menggunakan SSL/TLS. Kita perlu menambahkan `ssl_disabled=False` di koneksi. Backend sudah dikonfigurasi untuk ini.

---

## Langkah 2: Backend — Koyeb

### 2.1 Buat Akun Koyeb
1. Buka [https://www.koyeb.com](https://www.koyeb.com) → **Sign Up**
2. Bisa daftar dengan akun GitHub

### 2.2 Deploy Backend
1. Di dashboard Koyeb, klik **Create App**
2. Pilih **GitHub** sebagai sumber
3. Connect ke repo: `glenn2906/TArevisi`
4. Konfigurasi deployment:

   | Setting | Nilai |
   | :--- | :--- |
   | **Branch** | `main` |
   | **Build method** | Docker |
   | **Dockerfile path** | `Dockerfile.backend` |
   | **Port** | `8000` |
   | **Region** | Singapore |

5. Di bagian **Environment Variables**, tambahkan:

   ```
   DB_HOST          = gateway01.ap-southeast-1.prod.aws.tidbcloud.com
   DB_PORT          = 4000
   DB_USER          = your_tidb_username.root
   DB_PASSWORD      = your_tidb_password
   DB_NAME          = smartwater_ews
   JWT_SECRET       = (buat random string panjang, min 32 karakter)
   JWT_ALGORITHM    = HS256
   JWT_EXPIRE_HOURS = 8
   MQTT_BROKER      = e7125e4dc1b04001b239409aa25580b9.s1.eu.hivemq.cloud
   MQTT_PORT        = 8883
   MQTT_USER        = Glennd
   MQTT_PASSWORD    = (password HiveMQ kamu)
   MQTT_USE_TLS     = true
   MQTT_TOPIC_NODE1 = aquaguard/sensor/node1
   MQTT_TOPIC_NODE2 = aquaguard/sensor/node2
   WA_ENABLED       = true
   WA_GATEWAY       = telegram
   WA_API_TOKEN     = (Telegram bot token kamu)
   WA_ADMIN_PHONE   = (Telegram chat ID kamu)
   ```

6. Klik **Deploy** dan tunggu ~5-10 menit untuk build pertama
7. Setelah selesai, catat URL backend: `https://nama-app.koyeb.app`

### 2.3 Verifikasi Backend
Buka URL berikut di browser:
- `https://nama-app.koyeb.app/` → harus redirect ke `/docs`
- `https://nama-app.koyeb.app/api/health` → harus tampil `{"status": "ok"}`
- `https://nama-app.koyeb.app/api/model/info` → harus tampil info model ML

---

## Langkah 3: Frontend — Vercel

### 3.1 Buat Akun Vercel
1. Buka [https://vercel.com](https://vercel.com) → **Sign Up with GitHub**

### 3.2 Deploy Frontend
1. Di dashboard Vercel, klik **Add New Project**
2. Import repo `glenn2906/TArevisi`
3. Konfigurasi:

   | Setting | Nilai |
   | :--- | :--- |
   | **Framework Preset** | Vite |
   | **Root Directory** | `dashboard` |
   | **Build Command** | `npm run build` |
   | **Output Directory** | `dist` |

4. Di bagian **Environment Variables**, tambahkan:

   ```
   VITE_API_URL = https://nama-app.koyeb.app
   VITE_WS_URL  = wss://nama-app.koyeb.app
   ```

   > ⚠️ **Penting**: Gunakan `wss://` (bukan `ws://`) karena Koyeb sudah HTTPS otomatis.

5. Klik **Deploy**

### 3.3 Verifikasi Frontend
- Buka URL Vercel yang diberikan (contoh: `https://tarevisi.vercel.app`)
- Dashboard harus tampil dan bisa login
- Cek indikator koneksi WebSocket di dashboard

---

## Arsitektur Final

```
IoT Sensor (ESP32/Arduino)
        │
        │ MQTT TLS (port 8883)
        ▼
HiveMQ Cloud ──────────────────────────────────────────────┐
                                                           │ subscribe
                                                           ▼
                                              Koyeb Backend (FastAPI)
                                              ├── /api/health
                                              ├── /api/predict
                                              ├── /ws/sensor (WebSocket)
                                              └── MySQL koneksi
                                                           │
                                              ┌────────────┴────────────┐
                                              ▼                         ▼
                                    TiDB Cloud (MySQL)       Vercel (React Dashboard)
                                    smartwater_ews DB         https://xxx.vercel.app
                                                                        │
                                                             Telegram Bot Notifikasi
```

---

## Troubleshooting

### Backend tidak bisa connect ke TiDB Cloud
TiDB Cloud memerlukan SSL. Jika error koneksi, coba tambahkan env var:
```
DB_SSL = true
```

### WebSocket tidak connect dari dashboard
Pastikan `VITE_WS_URL` menggunakan `wss://` bukan `ws://`.

### Build Koyeb gagal karena TensorFlow terlalu besar
Koyeb free tier memiliki limit build time. Jika gagal, coba Hugging Face Spaces sebagai alternatif backend.

### Halaman 404 saat refresh di Vercel
File `dashboard/vercel.json` sudah dibuat untuk mengatasi ini. Pastikan file ini ter-commit ke GitHub.

---

## Estimasi Waktu Setup

| Langkah | Waktu |
| :--- | :--- |
| Setup TiDB Cloud | 15 menit |
| Deploy Koyeb (build pertama) | 10-20 menit |
| Deploy Vercel | 5 menit |
| **Total** | **~40 menit** |
