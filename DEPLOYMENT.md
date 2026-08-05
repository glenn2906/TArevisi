# 🎁 Panduan Hosting 100% GRATIS (Tanpa Biaya / Tanpa Kartu Kredit)

Dokumen ini berisi panduan langkah-demi-langkah untuk mempublikasikan (hosting) seluruh sistem **Smart Water EWS** ke Cloud secara **100% GRATIS** menggunakan kombinasi platform cloud populer.

---

## 🧩 Komponen Hosting Gratisan

| Komponen | Platform Gratis | Fitur Free Tier | Domain / Access |
|----------|-----------------|-----------------|-----------------|
| **Frontend (React)** | **Vercel** | Gratis selamanya, HTTPS gratis | `https://smartwater.vercel.app` |
| **Backend (FastAPI + AI)** | **Render.com** atau **Koyeb** | Free Docker Web Service (HTTPS & WSS) | `https://api-smartwater.onrender.com` |
| **MQTT Broker** | **HiveMQ Cloud** | Gratis hingga 100 perangkat IoT | `*.hivemq.cloud:8883` |
| **Database MySQL** | **Aiven.io** | Free MySQL 5GB Storage | Remote Host MySQL |

---

## 🚀 Langkah 1: Push Kode ke GitHub

1. Upload seluruh folder proyek (`TArevisi-main`) ke **GitHub Repository** pribadi atau publik Anda.

---

## 🌐 Langkah 2: Deploy Frontend React di Vercel (Gratis)

1. Buka [Vercel.com](https://vercel.com) dan login menggunakan akun GitHub Anda.
2. Klik tombol **"Add New"** → **"Project"**.
3. Pilih repository GitHub proyek Anda (`TArevisi-main`).
4. Pada bagian **Root Directory**, klik Edit dan pilih folder `dashboard`.
5. Masukkan **Environment Variables**:
   - `VITE_API_URL` = `https://nama-backend-anda.onrender.com`
6. Klik **Deploy**. Dalam 1-2 menit, Vercel akan memberikan URL frontend gratis (misal: `https://smartwater-dashboard.vercel.app`).

---

## ⚙️ Langkah 3: Deploy Backend FastAPI di Render.com (Gratis)

1. Buka [Render.com](https://render.com) dan buat akun gratis.
2. Klik **"New +"** → **"Web Service"**.
3. Hubungkan ke repository GitHub proyek Anda (`TArevisi-main`).
4. Isi konfigurasi berikut:
   - **Name**: `smartwater-backend` (atau nama lain)
   - **Environment**: `Docker`
   - **Dockerfile Path**: `Dockerfile.backend`
   - **Instance Type**: `Free`
5. Di bagian **Environment Variables**, tambahkan:
   - `MQTT_BROKER` = `e7125e4dc1b04001b239409aa25580b9.s1.eu.hivemq.cloud`
   - `MQTT_PORT` = `8883`
   - `MQTT_USER` = `Glennd`
   - `MQTT_PASSWORD` = `Glenn2906`
   - `MQTT_USE_TLS` = `true`
   - `DB_HOST` = `<host_mysql_aiven_anda>`
   - `DB_USER` = `avnadmin`
   - `DB_PASSWORD` = `<password_mysql_aiven>`
   - `DB_NAME` = `smartwater_ews`
6. Klik **Create Web Service**. Render akan otomatis mem-build Docker container backend Anda dan memberikan URL HTTPS gratis (misal: `https://smartwater-backend.onrender.com`).

---

## 🗄️ Langkah 4: Database MySQL Gratis di Aiven.io (Gratis)

1. Buka [Aiven.io](https://aiven.io) dan daftar akun gratis (Tanpa Kartu Kredit).
2. Buat Service baru → Pilih **MySQL** → Pilih plan **Free Tier**.
3. Setelah database aktif, salin:
   - `Host`
   - `Port`
   - `User` (`avnadmin`)
   - `Password`
4. Buka **Query Editor** atau phpMyAdmin / DBeaver local, sambungkan ke host Aiven tersebut, lalu jalankan query dari file `database/schema.sql` di proyek ini.
5. Masukkan rincian koneksi Aiven ke **Environment Variables** di Render.com (Langkah 3).

---

## 📡 Langkah 5: Perangkat Hardware IoT (Node 1 & Node 2)

Perangkat ESP32 / Arduino IoT Anda tetap mengirim data MQTT ke broker **HiveMQ Cloud** seperti biasa:
- **Broker**: `e7125e4dc1b04001b239409aa25580b9.s1.eu.hivemq.cloud`
- **Port**: `8883` (SSL)
- **User**: `Glennd`
- **Password**: `Glenn2906`
- **Topic Node 1**: `aquaguard/sensor/node1`

---

## 💡 Keuntungan Kombinasi Gratis Ini
1. **Rp 0 / Selamanya**: Tidak membutuhkan kartu kredit.
2. **Keamanan SSL/TLS Otomatis**: Vercel & Render langsung menyediakan SSL/HTTPS dan Secure WebSockets (`wss://`).
3. **Cocok untuk Presentasi / Sidang Skripsi**: Dapat diakses di mana saja melalui HP maupun Laptop penguji.
