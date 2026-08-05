# 💧 Smart Water — Early Warning System Kualitas Air Minum

> **IMPLEMENTASI LOGIKA KONTROL DAN OTOMASI SISTEM PENGELOLAAN DEPOT AIR MINUM MENGGUNAKAN METODE CNN**

Sistem *Early Warning* berbasis kecerdasan buatan untuk memantau kualitas air minum secara **real-time** dari perangkat IoT via **MQTT**. Menggunakan model **1D-CNN** dan validasi **Rule-Based PERMENKES No. 2 Tahun 2023** untuk mengklasifikasikan kelayakan air minum.

---

## 📋 Daftar Isi

- [Fitur Utama](#-fitur-utama)
- [Arsitektur Sistem](#-arsitektur-sistem)
- [Parameter Sensor](#-parameter-sensor)
- [Teknologi](#-teknologi)
- [Prasyarat](#-prasyarat)
- [Instalasi](#-instalasi)
- [Cara Menjalankan](#-cara-menjalankan)
- [Struktur Proyek](#-struktur-proyek)
- [Pipeline AI](#-pipeline-ai)
- [REST API & WebSocket](#-rest-api--websocket)
- [Dashboard](#-dashboard)
- [Hasil Evaluasi Model](#-hasil-evaluasi-model)

---

## ✨ Fitur Utama

| Fitur | Deskripsi |
|-------|-----------|
| 🧠 **1D-CNN Deep Learning** | Analisis 10 pembacaan sensor berurutan (sliding window) untuk mendeteksi pola degradasi kualitas air |
| ⚖️ **Rule-Based PERMENKES 2023** | Validasi parameter Turbidity, pH, Mangan, Besi, Nitrat, E. Coli, Coliform. Pelanggaran → otomatis **Tidak Layak Minum** |
| 📡 **MQTT Real-Time** | Data IoT diterima via MQTT (HiveMQ public broker) dan diteruskan ke dashboard via WebSocket |
| 📊 **Dashboard Monitoring** | Grafik real-time Inlet & Outlet, 8 metric cards, status kelayakan, badge koneksi MQTT/WebSocket |
| 🧪 **Input Manual** | Form input data real parameter fisika, kimia, dan biologi untuk prediksi manual |
| 🔬 **Simulasi Sementara** | Mode simulasi data sensor lokal (digunakan sementara sebelum perangkat IoT siap) |
| 🔔 **3-Level Early Warning** | Layak Minum (hijau), Peringatan (kuning), Tidak Layak Minum (merah) |
| 🛡️ **Dual Protection** | Rule-based sebagai garis pertama, CNN untuk deteksi pola anomali |

---

## 🏗 Arsitektur Sistem

```
┌─────────────────────────────────────────────────────────────────┐
│                  PERANGKAT IoT (Sensor)                         │
│  Turbidity | pH | TDS | Suhu | Mangan | Besi | Nitrat          │
│            E. Coli | Coliform                                   │
└──────────────────────┬──────────────────────────────────────────┘
                       │ MQTT Publish
                       ▼ topic: aquaguard/sensor
┌─────────────────────────────────────────────────────────────────┐
│              MQTT BROKER — HiveMQ (broker.hivemq.com)           │
└──────────────────────┬──────────────────────────────────────────┘
                       │ Subscribe (paho-mqtt)
                       ▼
┌─────────────────────────────────────────────────────────────────┐
│                  BACKEND — FastAPI (Python)                      │
│                                                                 │
│  MQTT Bridge Thread ──► ConnectionManager ──► WebSocket /ws/sensor │
│                                                                 │
│  REST Endpoints:                                                │
│  POST /api/predict  │  GET /api/health  │  GET /api/mqtt/status │
│  ┌──────────────┐   ┌─────────────┐   ┌──────────────────────┐ │
│  │   Pydantic   │──►│ Rule-Based  │──►│  CNN Inference        │ │
│  │  Validation  │   │ PERMENKES   │   │  (buffer ≥ 10)       │ │
│  └──────────────┘   └─────────────┘   └──────────────────────┘ │
└──────────────────────┬──────────────────────────────────────────┘
                       │ WebSocket (ws://)
                       ▼
┌─────────────────────────────────────────────────────────────────┐
│                  FRONTEND — React + Vite                        │
│                                                                 │
│  /dashboard   ── Monitoring real-time (Inlet/Outlet chart,      │
│                   8 metric cards, badge MQTT/WS, simulasi)      │
│  /input       ── Form input manual (fisika + kimia + biologi)   │
│  /history     ── Riwayat prediksi                               │
│  /about       ── Informasi proyek                               │
└─────────────────────────────────────────────────────────────────┘
```

### Alur Data Real-Time

```
IoT Device → MQTT Publish → broker.hivemq.com:1883
    → FastAPI subscribe (thread) → broadcast WebSocket /ws/sensor
    → Dashboard (React) menerima JSON → update chart + status
```

### Alur Prediksi (POST /api/predict)

```
Data Sensor (8 param) → Validasi Pydantic → Rule-Based PERMENKES
  ├─ Melanggar → TIDAK LAYAK MINUM (status=2, confidence=100%)
  └─ Aman → Tambah ke Buffer Sliding Window
       ├─ Buffer < 10 → Menunggu data (buffer filling)
       └─ Buffer ≥ 10 → Normalisasi → CNN Inference → Prediksi Kelas
```

---

## 🔬 Parameter Sensor

### Parameter Utama (Input Model 1D-CNN)

| # | Parameter | Satuan | Posisi | Deskripsi |
|---|-----------|--------|--------|-----------|
| 1 | `Turbidity_In` | NTU | Inlet | Kekeruhan air baku |
| 2 | `pH_In` | — | Inlet | Keasaman air baku |
| 3 | `TDS_In` | ppm | Inlet | Total Dissolved Solids air baku |
| 4 | `Temp_In` | °C | Inlet | Temperatur air baku |
| 5 | `Turbidity_Out` | NTU | Outlet | Kekeruhan air hasil filtrasi |
| 6 | `pH_Out` | — | Outlet | Keasaman air hasil filtrasi |
| 7 | `TDS_Out` | ppm | Outlet | Total Dissolved Solids hasil filtrasi |
| 8 | `Temp_Out` | °C | Outlet | Temperatur air hasil filtrasi |

### Parameter Kimia & Biologis (Explainability Engine)

| Parameter | Satuan | Batas Permenkes | Keterangan |
|-----------|--------|-----------------|------------|
| `Mangan` | mg/L | maks **0.4** | Logam berat |
| `Besi` | mg/L | maks **0.3** | Logam terlarut |
| `Nitrat` | mg/L | maks **50** | Senyawa nitrogen |
| `EColi` | CFU/100mL | **0** | Bakteri E. Coli |
| `Coliform` | CFU/100mL | **0** | Total Coliform |

---

## 🔧 Teknologi

| Layer | Teknologi | Keterangan |
|-------|-----------|------------|
| **AI/ML** | TensorFlow, Keras | Model 1D-CNN |
| **Data** | NumPy, Pandas, Scikit-learn | Preprocessing & evaluasi |
| **Backend** | FastAPI, Uvicorn, Pydantic | REST API + WebSocket server |
| **MQTT** | paho-mqtt | Subscribe dari HiveMQ broker |
| **MQTT Broker** | HiveMQ Public (`broker.hivemq.com`) | Cloud broker gratis |
| **Frontend** | React 18, Vite, Recharts | Dashboard interaktif |
| **Styling** | Tailwind CSS | UI components |
| **Bahasa** | Python 3.10+, JavaScript (ES2022) | — |

---

## 📦 Prasyarat

- **Python** 3.10 atau lebih baru
- **Node.js** 18 atau lebih baru
- **pip** dan **npm**
- Koneksi internet (untuk MQTT broker HiveMQ)

---

## 🚀 Instalasi

### 1. Masuk ke Direktori Proyek

```bash
cd "g:\Smester 8\TArevisi"
```

### 2. Install Dependensi Python (Backend + AI)

```bash
pip install numpy pandas scikit-learn matplotlib seaborn joblib
pip install tensorflow keras
pip install fastapi uvicorn pydantic
pip install paho-mqtt
```

### 3. Install Dependensi Frontend

```bash
cd dashboard
npm install
cd ..
```

---

## 🐳 Menjalankan dengan Docker (Rekomendasi)

Cara termudah menjalankan seluruh sistem (Backend + Frontend) adalah menggunakan Docker. Pastikan Anda sudah menginstal Docker dan Docker Compose.

1. Buka terminal di direktori proyek (`TArevisi`).
2. Jalankan perintah berikut:

```bash
docker-compose up --build -d
```

3. Akses aplikasi:
   - **Dashboard**: http://localhost:5173
   - **API Docs**: http://localhost:8000/docs

Untuk menghentikan server:
```bash
docker-compose down
```

---

## ▶ Cara Menjalankan (Manual)

### Langkah 1 — Jalankan Backend API (FastAPI + MQTT Bridge)

```bash
uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
```

- API: **http://localhost:8000**
- Swagger Docs: **http://localhost:8000/docs**
- WebSocket: **ws://localhost:8000/ws/sensor**
- MQTT Status: **http://localhost:8000/api/mqtt/status**

Backend otomatis terhubung ke HiveMQ dan subscribe topic `aquaguard/sensor`.

### Langkah 2 — Jalankan Frontend Dashboard

```bash
cd dashboard
npm run dev
```

Dashboard: **http://localhost:5173**

### Langkah 3 — (Opsional) Jalankan Simulasi Data IoT

Jika perangkat IoT belum tersedia, gunakan script publisher untuk mensimulasikan data:

```bash
python mqtt_test_publisher.py
```

Script ini publish data sensor dummy ke HiveMQ setiap 2 detik (topic: `aquaguard/sensor`).

> Alternatif: klik tombol **"Simulasi Sementara"** di halaman Dashboard untuk simulasi lokal tanpa MQTT.

### Langkah 4 — (Opsional) Preprocessing & Training Ulang Model

```bash
# Generate dataset
python generate_dataset.py

# Preprocessing
python preprocess_data.py

# Training model
python train_model.py
```

### Format MQTT Payload (dari IoT Device)

IoT device harus mengirim JSON ke topic `aquaguard/sensor`:

```json
{
  "Turbidity_In": 5.2,
  "pH_In": 7.1,
  "TDS_In": 250.0,
  "Temp_In": 28.5,
  "Turbidity_Out": 0.8,
  "pH_Out": 7.0,
  "TDS_Out": 15.0,
  "Temp_Out": 28.0,
  "Mangan": 0.05,
  "Besi": 0.04,
  "Nitrat": 10.0,
  "EColi": 0,
  "Coliform": 0
}
```

---

## 📁 Struktur Proyek

```
TArevisi/
│
├── generate_dataset.py          # Tahap 1: Generator dataset sintetis
├── preprocess_data.py           # Tahap 2: Preprocessing & sliding window
├── train_model.py               # Tahap 3: Training & evaluasi 1D-CNN
├── test_api.py                  # Skrip pengujian otomatis REST API
├── mqtt_test_publisher.py       # Simulator IoT: publish data ke HiveMQ
├── README.md                    # Dokumentasi proyek (file ini)
│
├── data/
│   ├── dataset_kualitas_air.csv     # Dataset latihan (10.000 sampel)
│   └── processed/
│       ├── X_train.npy              # Data training
│       ├── y_train.npy
│       ├── X_val.npy                # Data validasi
│       ├── y_val.npy
│       ├── X_test.npy               # Data testing
│       ├── y_test.npy
│       ├── minmax_scaler.joblib     # Scaler normalisasi
│       ├── scaler_params.json       # Parameter min/max per fitur
│       └── preprocessing_config.json
│
├── model/
│   ├── best_model.keras             # Model terbaik (digunakan inferensi)
│   ├── final_model.keras            # Model akhir training
│   └── training_history.json        # Riwayat training per epoch
│
├── plots/
│   ├── training_history.png         # Grafik loss & accuracy
│   ├── confusion_matrix.png         # Heatmap confusion matrix
│   └── classification_report.txt
│
├── api/
│   ├── __init__.py
│   ├── main.py                      # FastAPI app + MQTT bridge + WebSocket
│   ├── predictor.py                 # Engine prediksi (Rule-Based + CNN)
│   └── schemas.py                   # Pydantic models
│
└── dashboard/
    ├── index.html
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── main.jsx                 # Entry point React
        ├── App.jsx                  # Router (React Router v6)
        ├── index.css
        ├── components/
        │   ├── Navbar.jsx
        │   ├── layout/
        │   │   ├── MainLayout.jsx
        │   │   └── Sidebar.jsx      # Navigasi sidebar
        │   └── ui/
        │       ├── Button.jsx
        │       ├── Card.jsx
        │       └── StatusChip.jsx
        └── pages/
            ├── LandingPage.jsx      # Halaman beranda
            ├── Dashboard.jsx        # Monitoring real-time (MQTT + simulasi)
            ├── InputPage.jsx        # Input manual (fisika + kimia + biologi)
            ├── HistoryPage.jsx      # Riwayat prediksi
            └── AboutPage.jsx        # Informasi proyek
```

---

## 🧠 Pipeline AI

### Konsep Sliding Window (Input Model)

Model tidak membaca **satu pembacaan** sensor — melainkan **10 pembacaan berurutan** (sliding window):

```
Waktu  | Turb_In | pH_In | TDS_In | Temp_In | Turb_Out | pH_Out | TDS_Out | Temp_Out
-------|---------|-------|--------|---------|----------|--------|---------|----------
T-9    |  5.2    | 7.1   |  250   |  28.5   |   0.8    |  7.0   |   15    |   28.0
T-8    |  5.4    | 7.0   |  255   |  28.4   |   0.9    |  7.0   |   16    |   28.1
...
T-0    |  6.1    | 7.2   |  270   |  28.6   |   1.2    |  6.9   |   18    |   28.2
```

Ini memungkinkan model mendeteksi **tren memburuk secara bertahap** (misal: Turbidity naik perlahan 3 langkah berturut) — sesuatu yang tidak bisa dideteksi dari 1 pembacaan saja.

### Arsitektur Model 1D-CNN (Ringkas — Opsi 1)

```
Input: (10 timesteps × 8 features)
    ↓
Conv1D (32 filter, kernel=3, ReLU) + BatchNormalization
    ↓
GlobalAveragePooling1D   ← rata-rata semua timestep, built-in regularisasi
    ↓
Dense (3, Softmax)
    ↓
Output: [P(Layak Minum), P(Peringatan), P(Tidak Layak)]

Total Parameter: ~3.000 (vs ~120.000 arsitektur sebelumnya)
```

### Penjelasan Tiap Layer

| Layer | Fungsi | Output Shape |
|-------|--------|--------------|
| **Input** | Menerima 10 pembacaan × 8 sensor | `(10, 8)` |
| **Conv1D (32, k=3)** | 32 detektor pola berjalan setiap 3 timestep — menangkap tren lokal (misal: "Turbidity naik 3 langkah berturut") | `(10, 32)` |
| **BatchNormalization** | Normalisasi output antar-filter agar training stabil dan konvergen lebih cepat | `(10, 32)` |
| **GlobalAveragePooling1D** | Rata-rata semua 10 posisi waktu per filter → vektor ringkas 32 angka. Menggantikan Flatten+Dense besar, sekaligus built-in regularisasi | `(32,)` |
| **Dense (3, Softmax)** | Konversi 32 sinyal ke 3 probabilitas kelas. Softmax memastikan total = 1.0 | `(3,)` |

> **Mengapa GlobalAveragePooling vs Flatten+Dense?**  
> GAP merata-rata representasi tiap filter di seluruh timestep — menghasilkan vektor ringkas `[32]` yang langsung masuk ke Dense output.  
> Tidak perlu Flatten + Dense(128) yang boros parameter, dan memiliki efek regularisasi bawaan sehingga **lebih tahan overfitting** dengan data lebih sedikit.


### Klasifikasi Output (3 Kelas)

| Kode | Status | Warna | Kondisi |
|------|--------|-------|---------|
| **0** | Layak Minum | 🟢 Hijau | Seluruh parameter aman, filtrasi optimal |
| **1** | Air Bersih (Peringatan) | 🟡 Kuning | Parameter mendekati batas, waspada |
| **2** | Tidak Layak Minum | 🔴 Merah | Pelanggaran PERMENKES — hentikan distribusi |

### Rule-Based PERMENKES No. 2 Tahun 2023 (Veto Mutlak)

| Parameter | Batas | Aksi jika Dilanggar |
|-----------|-------|---------------------|
| `Turbidity_Out` | ≤ 3.0 NTU | Otomatis **Tidak Layak Minum** |
| `pH_Out` | 6.5 – 8.5 | Otomatis **Tidak Layak Minum** |
| `EColi` | 0 CFU/100mL | Otomatis **Tidak Layak Minum** |
| `Coliform` | 0 CFU/100mL | Otomatis **Tidak Layak Minum** |
| `Mangan` | ≤ 0.4 mg/L | Otomatis **Tidak Layak Minum** |
| `Besi` | ≤ 0.3 mg/L | Otomatis **Tidak Layak Minum** |
| `Nitrat` | ≤ 50 mg/L | Otomatis **Tidak Layak Minum** |

---

## 🌐 REST API & WebSocket

Base URL: `http://localhost:8000`

### Endpoints

| Method | Endpoint | Deskripsi |
|--------|----------|-----------|
| `GET` | `/` | Redirect ke Swagger Docs |
| `GET` | `/api/health` | Health check server & model |
| `GET` | `/api/model/info` | Informasi model & konfigurasi |
| `GET` | `/api/mqtt/status` | Status koneksi MQTT broker |
| `POST` | `/api/predict` | Prediksi single reading |
| `POST` | `/api/predict/batch` | Prediksi batch |
| `GET` | `/api/buffer/status` | Status buffer sliding window |
| `DELETE` | `/api/buffer/reset` | Reset buffer |
| `WS` | `/ws/sensor` | **WebSocket stream data IoT real-time** |

### WebSocket `/ws/sensor`

Dashboard terhubung ke endpoint ini untuk menerima data sensor secara live.

Pesan pertama yang dikirim server (metadata koneksi):
```json
{
  "type": "connection",
  "mqtt_connected": true,
  "broker": "broker.hivemq.com",
  "topic": "aquaguard/sensor"
}
```

Pesan selanjutnya adalah payload JSON sensor dari IoT (format di atas) + field `_server_ts` (timestamp server).

### Contoh Request — `POST /api/predict`

```json
{
  "Turbidity_In": 5.0,
  "pH_In": 7.0,
  "TDS_In": 250.0,
  "Temp_In": 28.0,
  "Turbidity_Out": 0.5,
  "pH_Out": 7.0,
  "TDS_Out": 12.0,
  "Temp_Out": 28.0
}
```

---

## 🖥 Dashboard

### Halaman

| Halaman | URL | Fungsi |
|---------|-----|--------|
| **Beranda** | `/` | Landing page — hero section & fitur |
| **Dashboard** | `/dashboard` | Monitoring real-time via MQTT/WebSocket |
| **Data & Input** | `/input` | Form input manual + performa model AI |
| **Riwayat** | `/history` | Riwayat prediksi historis |
| **Tentang** | `/about` | Informasi proyek & arsitektur |

### Fitur Dashboard (`/dashboard`)

- **Badge koneksi**: Status WebSocket (Terhubung/Terputus) & MQTT (Online/Menunggu)
- **Tombol Simulasi Sementara**: Generate data dummy lokal (sementara sebelum IoT siap) — auto-stop saat data MQTT nyata masuk
- **Banner peringatan**: Muncul saat mode simulasi aktif
- **Badge sumber data**: `⚗ Data Simulasi` atau `📡 Data MQTT Real`
- **8 Metric Cards**: Turbidity/pH/TDS/Suhu Inlet & Outlet
- **2 Grafik Real-Time**: Parameter Inlet & Outlet (maks 40 titik data)
- **Status Panel**: Klasifikasi kelayakan + pesan diagnosa
- **Info MQTT**: Konfigurasi broker, port, topic, WS bridge

### Fitur Input Manual (`/input`)

- **Tab "Input Manual"**: Form 3 bagian — Parameter Inlet, Outlet, dan Kimia & Biologis
  - Kimia: Mangan, Besi (Fe), Nitrat
  - Biologi: E. Coli, Total Coliform
- **Tab "Performa Model"**: Arsitektur CNN, akurasi 99.6%, loss curve, confusion matrix
- **Hasil Prediksi**: Status, pesan diagnosa, info parameter, radar chart vs batas Permenkes

---

## 📈 Hasil Evaluasi Model

### Performa pada Test Set (1.499 sampel)

| Metrik | Nilai |
|--------|-------|
| **Test Accuracy** | **99.67%** |
| Total Parameter | **~3.000** |
| Precision (avg) | 99.7% |
| Recall (avg) | 99.7% |
| F1-Score (avg) | 99.7% |
| Epoch terbaik | 53 (EarlyStopping di epoch 68) |
| Salah prediksi | **4 dari 1.499 sampel** |

### Classification Report

| Kelas | Precision | Recall | F1-Score | Support |
|-------|-----------|--------|----------|---------|
| Layak Minum (0) | 1.0000 | 0.9989 | 0.9994 | 899 |
| Peringatan (1) | 0.9894 | 0.9973 | 0.9934 | 375 |
| Tidak Layak (2) | 0.9955 | 0.9867 | 0.9911 | 225 |
| **Weighted Avg** | **0.9967** | **0.9967** | **0.9967** | **1.499** |

### Confusion Matrix

```
              Prediksi →
Aktual ↓     Layak   Peringatan  Tidak Layak
Layak          898        1           0
Peringatan       0      374           1
Tidak Layak      0        3         222
```

Total salah prediksi: **4 dari 1.499 sampel**

### Perbandingan Arsitektur

| | Arsitektur Lama | **Arsitektur Baru** |
|---|---|---|
| Lapisan | Conv1D(64)+BN+Conv1D(128)+BN+MaxPool+Flatten+Dense(128) | **Conv1D(32)+BN+GAP** |
| Parameter | ~120.000 | **~3.000** |
| Test Accuracy | 99.60% | **99.67%** |
| Salah prediksi | 24 | **4** |
| Kompleksitas | Tinggi | **Sangat Rendah** |

---

## 📝 Catatan

- Data latihan model sudah dianggap **data real** (bukan simulasi)
- Fitur "Simulasi Sementara" di dashboard bersifat **sementara** — akan dihapus setelah perangkat IoT selesai dikembangkan
- Untuk pengembangan: parameter kimia & biologis (Mangan, Besi, Nitrat, E.Coli, Coliform) saat ini diproses oleh **Explainability Engine lokal** (rule-based), belum masuk ke input CNN

---

## 📝 Lisensi

Proyek ini dibuat untuk keperluan Skripsi D4 Teknik Informatika.

© 2026 — Smart Water
