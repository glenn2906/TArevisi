"""
=============================================================================
SCHEMAS: Pydantic Models untuk Request & Response API
=============================================================================

Mendefinisikan struktur data input/output untuk REST API.
Menggunakan Pydantic v2 untuk validasi otomatis.
"""

from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime


# ============================================================================
# REQUEST MODELS
# ============================================================================

class SensorReading(BaseModel):
    """
    Model untuk satu pembacaan sensor (8 parameter).

    Inlet (Sebelum Filtrasi):
        - Turbidity_In : Kekeruhan air baku (NTU)
        - pH_In        : Tingkat keasaman air baku
        - TDS_In       : Total Dissolved Solids air baku (ppm)
        - Temp_In      : Temperatur air baku (Celsius)

    Outlet (Sesudah Filtrasi):
        - Turbidity_Out: Kekeruhan air bersih (NTU)
        - pH_Out       : Tingkat keasaman air bersih
        - TDS_Out      : Total Dissolved Solids air bersih (ppm)
        - Temp_Out     : Temperatur air bersih (Celsius)
    """
    Turbidity_In:  float = Field(..., ge=0, le=100,  description="Kekeruhan air baku (NTU)")
    pH_In:         float = Field(..., ge=0, le=14,   description="pH air baku")
    TDS_In:        float = Field(..., ge=0, le=2000, description="TDS air baku (ppm)")
    Temp_In:       float = Field(..., ge=-150, le=100, description="Temperatur air baku (°C)")
    Turbidity_Out: float = Field(..., ge=0, le=100,  description="Kekeruhan air bersih (NTU)")
    pH_Out:        float = Field(..., ge=0, le=14,   description="pH air bersih")
    TDS_Out:       float = Field(..., ge=0, le=2000, description="TDS air bersih (ppm)")
    Temp_Out:      float = Field(..., ge=-150, le=100, description="Temperatur air bersih (°C)")


class BatchSensorReading(BaseModel):
    """Model untuk batch prediksi (multiple readings sekaligus)."""
    readings: List[SensorReading] = Field(
        ..., min_length=1, max_length=1000,
        description="Daftar pembacaan sensor"
    )


# ============================================================================
# RESPONSE MODELS
# ============================================================================

class RuleViolation(BaseModel):
    """Detail pelanggaran rule-based PERMENKES 2023."""
    parameter:   str   = Field(..., description="Parameter yang melanggar")
    value:       float = Field(..., description="Nilai aktual terukur")
    threshold:   str   = Field(..., description="Batas ambang yang dilanggar")
    description: str   = Field(..., description="Penjelasan pelanggaran")


class PredictionResult(BaseModel):
    """
    Model response untuk hasil prediksi Early Warning System.

    Fields:
        status_code    : 0=Layak Minum (Normal), 1=Peringatan (Air Bersih), 2=Tidak Layak Minum (Bahaya)
        status_name    : Nama status dalam bahasa Indonesia
        confidence     : Tingkat keyakinan prediksi CNN (0.0–1.0)
        method         : Metode yang digunakan (RULE_BASED / CNN / BUFFER_INSUFFICIENT)
        rejection_rate : Rejection Rate membran RO (%)
        rule_violations: Daftar pelanggaran rule-based PERMENKES (jika ada)
        recommendation : Rekomendasi tindakan teknis operasional
        pesan_diagnosa : Pesan diagnosa tekstual dari Explainability Engine
        timestamp      : Waktu prediksi (ISO format)
        buffer_size    : Jumlah data dalam buffer sliding window saat ini
        input_data     : Data sensor yang diterima (opsional)
    """
    status_code:     int   = Field(..., description="0=Layak Minum, 1=Peringatan, 2=Tidak Layak Minum")
    status_name:     str   = Field(..., description="Nama status klasifikasi")
    confidence:      float = Field(..., description="Tingkat keyakinan CNN (0-1)")
    method:          str   = Field(..., description="Metode: RULE_BASED / CNN / BUFFER_INSUFFICIENT")
    rejection_rate:  float = Field(..., description="Rejection Rate membran (%)")
    rule_violations: List[RuleViolation] = Field(
        default_factory=list, description="Daftar pelanggaran PERMENKES 2023"
    )
    recommendation:  str = Field(..., description="Rekomendasi tindakan teknis")
    pesan_diagnosa:  str = Field(..., description="Pesan diagnosa tekstual (Explainability Engine)")
    timestamp:       str = Field(..., description="Waktu prediksi ISO format")
    buffer_size:     int = Field(..., description="Ukuran buffer sliding window saat ini")
    input_data:      Optional[dict] = Field(None, description="Data sensor input")


class BatchPredictionResult(BaseModel):
    """Response untuk batch prediksi."""
    results: List[PredictionResult]
    total:   int
    summary: dict


class BufferStatus(BaseModel):
    """Status buffer sliding window."""
    current_size: int  = Field(..., description="Jumlah data dalam buffer")
    max_size:     int  = Field(..., description="Kapasitas maksimum (window_size)")
    is_ready:     bool = Field(..., description="Apakah buffer siap untuk inferensi CNN")
    oldest_entry: Optional[str] = Field(None, description="Timestamp data tertua")
    newest_entry: Optional[str] = Field(None, description="Timestamp data terbaru")


class ModelInfo(BaseModel):
    """Informasi model dan konfigurasi sistem."""
    model_name:       str
    architecture:     str
    input_shape:      list
    n_classes:        int
    class_mapping:    dict
    window_size:      int
    normalization:    str
    rule_based_rules: list
    version:          str


class HealthResponse(BaseModel):
    """Response health check API."""
    status:         str
    model_loaded:   bool
    scaler_loaded:  bool
    buffer_size:    int
    uptime_seconds: float
    version:        str
