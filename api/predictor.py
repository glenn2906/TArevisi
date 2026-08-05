"""
=============================================================================
PREDICTOR: Engine Prediksi (Rule-Based + CNN + Explainability)
=============================================================================

Deskripsi:
    Modul inti prediksi Early Warning System Kualitas Air Minum.
    Mengintegrasikan tiga komponen utama:

    1. RULE-BASED CHECK (PERMENKES No. 2 Tahun 2023) — PRIORITAS TERTINGGI:
       - Turbidity_Out > 3.0 NTU  → Otomatis Kelas 2 (Tidak Layak Minum)
       - pH_Out < 6.5 atau > 8.5  → Otomatis Kelas 2 (Tidak Layak Minum)
       * Jika rule dilanggar, CNN TIDAK dipanggil (veto mutlak).

    2. CNN INFERENCE (jika rule-based lolos):
       - Buffer harus berisi >= window_size (10) pembacaan
       - Data dinormalisasi menggunakan Min-Max Scaler
       - Input ke CNN: (1, 10, 8) → output probabilitas 3 kelas
       - Kelas dengan probabilitas tertinggi dipilih

    3. EXPLAINABILITY ENGINE:
       - Menghasilkan pesan_diagnosa (String) berdasarkan kombinasi
         hasil CNN dan evaluasi rule-based
       - Mencakup 3 skenario: Normal, Peringatan, Tidak Layak Minum

Kelas Output:
    Kelas 0 → Layak Minum (Normal)
    Kelas 1 → Air Bersih (Peringatan)
    Kelas 2 → Tidak Layak Minum (Bahaya)

Author : [Nama Mahasiswa]
Tanggal: 2026
=============================================================================
"""

import numpy as np
import os
import json
import logging
from collections import deque
from datetime import datetime
from typing import Tuple, List, Optional

import joblib
import keras

# --- Keras Version Compatibility Patches ---
# 1. Patch GlorotUniform
_org_glorot = keras.initializers.GlorotUniform.__init__
def _patched_glorot_init(self, *args, **kwargs):
    kwargs.pop('input_axes', None)
    kwargs.pop('output_axes', None)
    _org_glorot(self, *args, **kwargs)
keras.initializers.GlorotUniform.__init__ = _patched_glorot_init

# 2. Patch BatchNormalization
_org_bn = keras.layers.BatchNormalization.__init__
def _patched_bn_init(self, *args, **kwargs):
    kwargs.pop('renorm', None)
    kwargs.pop('renorm_clipping', None)
    kwargs.pop('renorm_momentum', None)
    kwargs.pop('synchronized', None)
    _org_bn(self, *args, **kwargs)
keras.layers.BatchNormalization.__init__ = _patched_bn_init

# 3. Patch Dense
_org_dense = keras.layers.Dense.__init__
def _patched_dense_init(self, *args, **kwargs):
    kwargs.pop('quantization_config', None)
    _org_dense(self, *args, **kwargs)
keras.layers.Dense.__init__ = _patched_dense_init

# 4. Patch Conv1D
_org_conv1d = keras.layers.Conv1D.__init__
def _patched_conv1d_init(self, *args, **kwargs):
    kwargs.pop('quantization_config', None)
    _org_conv1d(self, *args, **kwargs)
keras.layers.Conv1D.__init__ = _patched_conv1d_init

# 5. Patch GlobalAveragePooling1D
_org_gap1d = keras.layers.GlobalAveragePooling1D.__init__
def _patched_gap1d_init(self, *args, **kwargs):
    kwargs.pop('quantization_config', None)
    _org_gap1d(self, *args, **kwargs)
keras.layers.GlobalAveragePooling1D.__init__ = _patched_gap1d_init
# -------------------------------------------

from api.schemas import SensorReading, PredictionResult, RuleViolation

# Setup logging
logger = logging.getLogger(__name__)


# ============================================================================
# KONSTANTA
# ============================================================================

# Batas mutlak PERMENKES No. 2 Tahun 2023 untuk air minum
PH_MIN        = 6.5
PH_MAX        = 8.5
TURBIDITY_MAX = 3.0   # NTU

# Mapping kelas (terminologi sesuai konteks proyek)
CLASS_NAMES = {
    0: "Layak Minum",
    1: "Air Bersih (Peringatan)",
    2: "Tidak Layak Minum"
}

# Rekomendasi teknis operasional per kelas
RECOMMENDATIONS = {
    0: (
        "Sistem beroperasi optimal. Kualitas air memenuhi seluruh standar "
        "Permenkes No. 2 Tahun 2023. Lanjutkan pemantauan rutin sesuai jadwal."
    ),
    1: (
        "PERHATIAN: Algoritma mendeteksi tren penurunan kinerja sistem filtrasi. "
        "Meskipun air masih dalam batas aman, lakukan inspeksi visual pada membran, "
        "jadwalkan backwash atau penggantian filter dalam waktu dekat untuk mencegah "
        "eskalasi kondisi ke status Bahaya."
    ),
    2: (
        "PERINGATAN DARURAT: Kualitas air output TIDAK memenuhi standar Permenkes "
        "No. 2 Tahun 2023. HENTIKAN distribusi air kepada konsumen segera. "
        "Lakukan pemeriksaan menyeluruh pada sistem filtrasi dan laporkan kepada "
        "penanggung jawab teknis untuk tindakan korektif segera."
    )
}

# Urutan kolom fitur (HARUS identik dengan urutan saat training)
FEATURE_ORDER = [
    'Turbidity_In', 'pH_In', 'TDS_In', 'Temp_In',
    'Turbidity_Out', 'pH_Out', 'TDS_Out', 'Temp_Out'
]


# ============================================================================
# EXPLAINABILITY ENGINE
# ============================================================================

def generate_diagnosis(
    cnn_class: int,
    violations: List[RuleViolation],
    reading: SensorReading,
    rejection_rate: float,
    method: str
) -> str:
    """
    Generator Diagnosa Tekstual (Explainability Engine).

    Menghasilkan pesan_diagnosa berdasarkan kombinasi:
        - Hasil klasifikasi 1D-CNN (cnn_class)
        - Pelanggaran Aturan Mutlak PERMENKES (violations)
        - Nilai parameter sensor aktual (reading)
        - Rejection Rate membran

    Logika Keputusan:
        1. Jika ada pelanggaran rule-based → status BAHAYA → pesan spesifik
           menyebutkan parameter yang melanggar.
        2. Jika CNN memprediksi kelas 2 (tanpa rule violation) → pesan BAHAYA
           berdasarkan tren CNN.
        3. Jika CNN memprediksi kelas 1 (Peringatan) → pesan PERINGATAN
           menjelaskan tren penurunan yang terdeteksi.
        4. Jika CNN memprediksi kelas 0 (Normal) → pesan NORMAL meyakinkan.
        5. Jika buffer belum cukup → pesan informatif sementara.

    Args:
        cnn_class      : Kelas prediksi dari CNN (0, 1, atau 2)
        violations     : Daftar pelanggaran rule-based PERMENKES
        reading        : Data sensor saat ini
        rejection_rate : Rejection Rate membran (%)
        method         : Metode prediksi yang digunakan

    Returns:
        String pesan diagnosa yang informatif dan mudah dipahami
    """

    # -----------------------------------------------------------------------
    # KASUS: Buffer Belum Cukup
    # -----------------------------------------------------------------------
    if method == "BUFFER_INSUFFICIENT":
        return (
            "SISTEM SEDANG MENGUMPULKAN DATA. Pembacaan sensor diterima dan "
            "divalidasi — parameter air baku dan air bersih berada dalam rentang "
            "normal. Sistem memerlukan akumulasi data historis lebih lanjut "
            "sebelum model 1D-CNN dapat menganalisis tren secara penuh."
        )

    # -----------------------------------------------------------------------
    # KASUS: Pelanggaran Rule-Based PERMENKES (Veto Mutlak)
    # -----------------------------------------------------------------------
    if violations:
        # Kumpulkan nama parameter yang melanggar
        param_names = []
        detail_parts = []

        for v in violations:
            if v.parameter == "pH_Out":
                if reading.pH_Out < PH_MIN:
                    param_names.append("pH (terlalu asam)")
                    detail_parts.append(
                        f"pH air bersih ({reading.pH_Out:.2f}) di bawah batas minimum "
                        f"Permenkes ({PH_MIN})"
                    )
                else:
                    param_names.append("pH (terlalu basa)")
                    detail_parts.append(
                        f"pH air bersih ({reading.pH_Out:.2f}) di atas batas maksimum "
                        f"Permenkes ({PH_MAX})"
                    )
            elif v.parameter == "Turbidity_Out":
                param_names.append(f"Kekeruhan ({reading.Turbidity_Out:.2f} NTU)")
                detail_parts.append(
                    f"Kekeruhan air bersih ({reading.Turbidity_Out:.2f} NTU) "
                    f"melampaui batas aman Permenkes ({TURBIDITY_MAX} NTU)"
                )

        param_str   = " dan ".join(param_names)
        detail_str  = "; ".join(detail_parts)
        rr_info = f" Rejection Rate saat ini: {rejection_rate:.1f}%." if rejection_rate > 0 else ""

        return (
            f"TIDAK LAYAK MINUM. Parameter {param_str} air bersih telah melampaui "
            f"batas aman Permenkes No. 2 Tahun 2023. Detail: {detail_str}."
            f"{rr_info} Hentikan distribusi air dan lakukan pemeriksaan sistem "
            f"filtrasi segera."
        )

    # -----------------------------------------------------------------------
    # KASUS: CNN Prediksi Kelas 2 (Bahaya — tren terdeteksi, tanpa rule violation)
    # -----------------------------------------------------------------------
    if cnn_class == 2:
        # Identifikasi parameter yang paling mendekati batas berbahaya
        concern_parts = []
        if reading.Turbidity_Out > 2.0:
            concern_parts.append(
                f"Kekeruhan mendekati batas ({reading.Turbidity_Out:.2f} NTU, batas: 3.0 NTU)"
            )
        if reading.TDS_Out > 400:
            concern_parts.append(
                f"TDS tinggi ({reading.TDS_Out:.0f} ppm)"
            )
        if reading.pH_Out < 6.7 or reading.pH_Out > 8.3:
            concern_parts.append(
                f"pH tidak stabil ({reading.pH_Out:.2f})"
            )
        if rejection_rate < 70:
            concern_parts.append(
                f"Rejection Rate sangat rendah ({rejection_rate:.1f}%)"
            )

        concern_str = (
            ": " + ", ".join(concern_parts) if concern_parts
            else f" dengan Rejection Rate {rejection_rate:.1f}%"
        )

        return (
            f"TIDAK LAYAK MINUM. Model 1D-CNN mendeteksi tren degradasi "
            f"kualitas air yang signifikan{concern_str}. Meskipun beberapa "
            f"parameter belum melampaui batas mutlak Permenkes, pola time-series "
            f"menunjukkan sistem filtrasi sudah tidak mampu mempertahankan "
            f"standar kualitas air minum. Segera lakukan evaluasi dan "
            f"maintenance sistem filtrasi."
        )

    # -----------------------------------------------------------------------
    # KASUS: CNN Prediksi Kelas 1 (Peringatan — tren penurunan terdeteksi)
    # -----------------------------------------------------------------------
    if cnn_class == 1:
        # Identifikasi parameter yang menunjukkan tren meningkat
        trend_parts = []
        if reading.Turbidity_Out > 1.0:
            trend_parts.append(f"kenaikan Kekeruhan ({reading.Turbidity_Out:.2f} NTU)")
        if rejection_rate < 88:
            trend_parts.append(
                f"penurunan Rejection Rate ({rejection_rate:.1f}%, normal: >93%)"
            )
        if reading.TDS_Out > 80:
            trend_parts.append(f"kenaikan TDS ({reading.TDS_Out:.0f} ppm)")

        trend_str = (
            " yang mengindikasikan " + " dan ".join(trend_parts)
            if trend_parts else ""
        )

        return (
            f"PERINGATAN PENURUNAN KUALITAS. Air masih dalam batas aman "
            f"Permenkes No. 2 Tahun 2023, namun algoritma 1D-CNN mendeteksi "
            f"tren{trend_str} pada data time-series. Ini mengindikasikan awal "
            f"kejenuhan atau penurunan kinerja sistem filtrasi. Tindakan "
            f"pencegahan (backwash, inspeksi filter) disarankan sebelum kondisi "
            f"berkembang menjadi Tidak Layak Minum."
        )

    # -----------------------------------------------------------------------
    # KASUS: CNN Prediksi Kelas 0 (Normal — semua parameter optimal)
    # -----------------------------------------------------------------------
    if cnn_class == 0:
        rr_str = f" Rejection Rate: {rejection_rate:.1f}%." if rejection_rate > 0 else ""
        turbidity_str = (
            f" Kekeruhan output: {reading.Turbidity_Out:.2f} NTU."
            if reading.Turbidity_Out > 0 else ""
        )
        return (
            f"Kualitas Air LAYAK MINUM. Tren penyaringan stabil dan seluruh "
            f"parameter memenuhi standar Permenkes No. 2 Tahun 2023.{turbidity_str}"
            f"{rr_str} Sistem filtrasi beroperasi dalam kondisi optimal."
        )

    # Fallback (seharusnya tidak tercapai)
    return "Status sistem tidak dapat ditentukan. Harap periksa koneksi sensor."


# ============================================================================
# KELAS PREDICTOR
# ============================================================================

class ROFoulingPredictor:
    """
    Engine prediksi Early Warning System Kualitas Air Minum.

    Mengelola:
        - Loading model 1D-CNN dan scaler
        - Buffer sliding window untuk data time-series
        - Logika rule-based mutlak PERMENKES No. 2 Tahun 2023
        - Inferensi CNN untuk deteksi tren kualitas
        - Explainability Engine untuk pesan diagnosa

    Attributes:
        model       : Model Keras 1D-CNN terlatih
        scaler      : MinMaxScaler untuk normalisasi input
        buffer      : Deque berisi N pembacaan sensor terakhir
        window_size : Ukuran sliding window (default: 10)
        config      : Konfigurasi preprocessing
    """

    def __init__(self, model_path: str, scaler_path: str, config_path: str):
        """
        Inisialisasi predictor dengan memuat model, scaler, dan konfigurasi.

        Args:
            model_path  : Path ke file model .keras
            scaler_path : Path ke file scaler .joblib
            config_path : Path ke file preprocessing_config.json
        """
        logger.info("Menginisialisasi ROFoulingPredictor (EWS Kualitas Air Minum)...")

        # Muat konfigurasi preprocessing
        with open(config_path, 'r') as f:
            self.config = json.load(f)

        self.window_size = self.config['window_size']
        self.n_features  = self.config['n_features']
        self.n_classes   = self.config['n_classes']

        # Muat model 1D-CNN
        logger.info(f"Memuat model dari: {model_path}")
        self.model        = keras.models.load_model(model_path)
        self.model_loaded = True
        logger.info(f"Model dimuat. Input shape: {self.model.input_shape}")

        # Muat Min-Max Scaler
        logger.info(f"Memuat scaler dari: {scaler_path}")
        self.scaler        = joblib.load(scaler_path)
        self.scaler_loaded = True
        logger.info("Scaler dimuat.")

        # Inisialisasi buffer sliding window (FIFO, auto-drop data lama)
        self.buffer     = deque(maxlen=self.window_size)
        self.timestamps = deque(maxlen=self.window_size)

        logger.info(
            f"Predictor siap. Window size: {self.window_size}, "
            f"Features: {self.n_features}, Classes: {self.n_classes}"
        )

    # -----------------------------------------------------------------------
    # RULE-BASED CHECK (PERMENKES No. 2 Tahun 2023) — Aturan Mutlak
    # -----------------------------------------------------------------------

    def check_rules(self, reading: SensorReading) -> Tuple[bool, List[RuleViolation]]:
        """
        Memeriksa apakah data melanggar aturan mutlak PERMENKES No. 2 Tahun 2023.

        Aturan Mutlak (Filter Rule-Based):
            1. Turbidity_Out > 3.0 NTU  → TIDAK LAYAK MINUM
            2. pH_Out < 6.5 atau > 8.5  → TIDAK LAYAK MINUM

        Jika satu pun aturan dilanggar, status akhir di-veto menjadi
        Kelas 2 (Tidak Layak Minum) tanpa memandang hasil CNN.

        Args:
            reading: Data pembacaan sensor

        Returns:
            Tuple (has_violation, list_of_violations)
        """
        violations = []

        # Aturan 1: Kekeruhan air bersih melebihi batas
        if reading.Turbidity_Out > TURBIDITY_MAX:
            violations.append(RuleViolation(
                parameter="Turbidity_Out",
                value=reading.Turbidity_Out,
                threshold=f"<= {TURBIDITY_MAX} NTU",
                description=(
                    f"Kekeruhan air bersih ({reading.Turbidity_Out:.2f} NTU) "
                    f"melampaui batas Permenkes No. 2 Tahun 2023 "
                    f"({TURBIDITY_MAX} NTU). Air tidak layak konsumsi."
                )
            ))

        # Aturan 2: pH air bersih di luar rentang aman
        if reading.pH_Out < PH_MIN:
            violations.append(RuleViolation(
                parameter="pH_Out",
                value=reading.pH_Out,
                threshold=f">= {PH_MIN}",
                description=(
                    f"pH air bersih ({reading.pH_Out:.2f}) di bawah batas minimum "
                    f"Permenkes ({PH_MIN}). Air terlalu asam untuk dikonsumsi."
                )
            ))
        elif reading.pH_Out > PH_MAX:
            violations.append(RuleViolation(
                parameter="pH_Out",
                value=reading.pH_Out,
                threshold=f"<= {PH_MAX}",
                description=(
                    f"pH air bersih ({reading.pH_Out:.2f}) di atas batas maksimum "
                    f"Permenkes ({PH_MAX}). Air terlalu basa untuk dikonsumsi."
                )
            ))

        has_violation = len(violations) > 0
        return has_violation, violations

    # -----------------------------------------------------------------------
    # BUFFER MANAGEMENT
    # -----------------------------------------------------------------------

    def add_to_buffer(self, reading: SensorReading) -> int:
        """
        Menambahkan pembacaan sensor ke buffer sliding window.

        Buffer menggunakan deque dengan maxlen=window_size.
        Saat buffer penuh, data tertua otomatis dibuang (FIFO).

        Args:
            reading: Data pembacaan sensor

        Returns:
            Ukuran buffer saat ini setelah penambahan
        """
        features = np.array([
            reading.Turbidity_In,
            reading.pH_In,
            reading.TDS_In,
            reading.Temp_In,
            reading.Turbidity_Out,
            reading.pH_Out,
            reading.TDS_Out,
            reading.Temp_Out
        ], dtype=np.float64)

        self.buffer.append(features)
        self.timestamps.append(datetime.now().isoformat())

        return len(self.buffer)

    def get_buffer_window(self) -> Optional[np.ndarray]:
        """
        Mengambil data window dari buffer untuk inferensi CNN.

        Returns:
            Array shape (window_size, n_features) jika buffer cukup, None jika belum.
        """
        if len(self.buffer) < self.window_size:
            return None

        window = np.array(list(self.buffer), dtype=np.float64)
        return window

    def reset_buffer(self):
        """Reset buffer (kosongkan semua data historis)."""
        self.buffer.clear()
        self.timestamps.clear()
        logger.info("Buffer di-reset.")

    # -----------------------------------------------------------------------
    # CNN INFERENCE
    # -----------------------------------------------------------------------

    def predict_cnn(self, window: np.ndarray) -> Tuple[int, float, np.ndarray]:
        """
        Melakukan inferensi 1D-CNN pada window data time-series.

        Proses:
            1. Normalisasi window menggunakan MinMaxScaler (sama dengan training)
            2. Reshape ke (1, window_size, n_features)
            3. Prediksi probabilitas untuk 3 kelas
            4. Pilih kelas dengan probabilitas tertinggi (argmax)

        Args:
            window: Array shape (window_size, n_features)

        Returns:
            Tuple (predicted_class, confidence, probabilities)
        """
        # Normalisasi — HARUS menggunakan scaler yang sama dengan training
        window_scaled = self.scaler.transform(window)

        # Reshape: (window_size, features) → (1, window_size, features)
        X_input = window_scaled.reshape(1, self.window_size, self.n_features)

        # Inferensi CNN
        probabilities   = self.model.predict(X_input, verbose=0)[0]
        predicted_class = int(np.argmax(probabilities))
        confidence      = float(probabilities[predicted_class])

        return predicted_class, confidence, probabilities

    # -----------------------------------------------------------------------
    # REJECTION RATE CALCULATOR
    # -----------------------------------------------------------------------

    @staticmethod
    def calculate_rejection_rate(reading: SensorReading) -> float:
        """
        Menghitung Rejection Rate membran filtrasi.

        Formula: RR = (TDS_In - TDS_Out) / TDS_In × 100%

        Interpretasi:
            > 93% : Membran berfungsi optimal (Normal)
            75-93%: Rejection Rate menurun (Peringatan/Fouling)
            < 70% : Membran rusak/jenuh (Bahaya)

        Args:
            reading: Data pembacaan sensor

        Returns:
            Rejection Rate dalam persen (0.0 – 100.0)
        """
        if reading.TDS_In == 0:
            return 0.0
        rr = (reading.TDS_In - reading.TDS_Out) / reading.TDS_In * 100
        return round(max(0.0, min(100.0, rr)), 2)

    def predict_fuzzy(self, reading: SensorReading) -> dict:
        # Fuzzify pH
        if reading.pH_Out < 6.5:
            ph_cat = 'Asam'
        elif reading.pH_Out > 8.5:
            ph_cat = 'Basa'
        else:
            ph_cat = 'Normal'

        # Fuzzify TDS
        if reading.TDS_Out < 100:
            tds_cat = 'Rendah'
        elif reading.TDS_Out <= 500:
            tds_cat = 'Sedang'
        else:
            tds_cat = 'Tinggi'

        # Fuzzify Turbidity
        if reading.Turbidity_Out > 1.5:
            turb_cat = 'Keruh'
        else:
            turb_cat = 'Jernih'

        # Matriks Keputusan Fuzzy 18 Aturan (Permutasi Penuh)
        rules = {
            'Normal': {
                'Rendah': { 'Jernih': (85, 0, 'Sangat Layak'), 'Keruh': (45, 1, 'Layak') },
                'Sedang': { 'Jernih': (75, 0, 'Sangat Layak'), 'Keruh': (35, 1, 'Layak') },
                'Tinggi': { 'Jernih': (30, 1, 'Layak'),        'Keruh': (10, 2, 'Tidak Layak') }
            },
            'Asam': {
                'Rendah': { 'Jernih': (50, 1, 'Layak'),        'Keruh': (25, 2, 'Tidak Layak') },
                'Sedang': { 'Jernih': (45, 1, 'Layak'),        'Keruh': (20, 2, 'Tidak Layak') },
                'Tinggi': { 'Jernih': (10, 2, 'Tidak Layak'), 'Keruh': (0,  2, 'Tidak Layak') }
            },
            'Basa': {
                'Rendah': { 'Jernih': (55, 1, 'Layak'),        'Keruh': (25, 2, 'Tidak Layak') },
                'Sedang': { 'Jernih': (45, 1, 'Layak'),        'Keruh': (20, 2, 'Tidak Layak') },
                'Tinggi': { 'Jernih': (10, 2, 'Tidak Layak'), 'Keruh': (0,  2, 'Tidak Layak') }
            }
        }

        score, status, label = rules[ph_cat][tds_cat][turb_cat]
        return {
            'score': score,
            'status_code': status,
            'label': label,
            'ph_cat': ph_cat,
            'tds_cat': tds_cat,
            'turb_cat': turb_cat
        }

    # -----------------------------------------------------------------------
    # PREDIKSI UTAMA (ORCHESTRATOR)
    # -----------------------------------------------------------------------

    def predict(self, reading: SensorReading) -> PredictionResult:
        """
        Fungsi prediksi utama — Menggunakan Logika Fuzzy 18 Aturan.

        Args:
            reading: Data pembacaan 8 sensor

        Returns:
            PredictionResult lengkap dengan pesan_diagnosa
        """
        timestamp      = datetime.now().isoformat()
        rejection_rate = self.calculate_rejection_rate(reading)

        input_data = {
            "Turbidity_In": reading.Turbidity_In,
            "pH_In":        reading.pH_In,
            "TDS_In":       reading.TDS_In,
            "Temp_In":      reading.Temp_In,
            "Turbidity_Out": reading.Turbidity_Out,
            "pH_Out":        reading.pH_Out,
            "TDS_Out":       reading.TDS_Out,
            "Temp_Out":      reading.Temp_Out,
            "Rejection_Rate": rejection_rate
        }

        # Tambahkan ke buffer untuk kontinuitas sliding window
        buffer_size = self.add_to_buffer(reading)

        # Evaluasi dengan Logika Fuzzy
        res = self.predict_fuzzy(reading)
        status_code = res['status_code']
        score = res['score']
        label = res['label']

        pesan = (
            f"{CLASS_NAMES[status_code].upper()}. Keputusan Fuzzy: "
            f"pH {res['ph_cat']}, TDS {res['tds_cat']}, Kekeruhan {res['turb_cat']} → "
            f"Skor Kelayakan: {score} ({label}). Rejection Rate: {rejection_rate:.1f}%."
        )

        return PredictionResult(
            status_code=status_code,
            status_name=CLASS_NAMES[status_code],
            confidence=score / 100.0,
            method="FUZZY",
            rejection_rate=rejection_rate,
            rule_violations=[],
            recommendation=RECOMMENDATIONS[status_code],
            pesan_diagnosa=pesan,
            timestamp=timestamp,
            buffer_size=buffer_size,
            input_data=input_data
        )

    def predict_batch(self, readings: List[SensorReading]) -> List[PredictionResult]:
        """
        Prediksi batch — memproses multiple readings secara berurutan.

        Setiap reading diproses satu per satu melalui predict()
        sehingga buffer terisi secara natural (sesuai urutan time-series).

        Args:
            readings: Daftar pembacaan sensor

        Returns:
            Daftar PredictionResult
        """
        results = []
        for reading in readings:
            result = self.predict(reading)
            results.append(result)
        return results
