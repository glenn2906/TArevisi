---
title: AquaGuard EWS Backend
emoji: 💧
colorFrom: blue
colorTo: cyan
sdk: docker
pinned: false
app_port: 7860
---

# AquaGuard EWS — Backend API

Sistem Early Warning System (EWS) Kualitas Air Minum berbasis Machine Learning.

## Endpoints

- `GET /` → Redirect ke docs
- `GET /api/health` → Health check
- `GET /api/model/info` → Info model ML
- `POST /api/predict` → Prediksi kualitas air
- `WS /ws/sensor` → WebSocket real-time stream

## Tech Stack

- **FastAPI** + **Uvicorn**
- **TensorFlow / Keras** (model klasifikasi)
- **MQTT** (HiveMQ Cloud TLS)
- **MySQL** (TiDB Cloud Serverless)
