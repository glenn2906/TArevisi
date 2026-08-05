"""
=============================================================================
TAHAP 2: PRAPEMROSESAN DATA
Sistem Deteksi Fouling Membran Reverse Osmosis (RO)
=============================================================================

Deskripsi:
    Skrip ini melakukan prapemrosesan data dari dataset sintetis (Tahap 1)
    agar siap digunakan sebagai input model 1D-CNN.

Langkah-langkah:
    1. Memuat dataset CSV
    2. Memilih 8 kolom fitur sensor (tanpa Timestamp, Label, Rejection_Rate)
    3. Normalisasi Min-Max Scaler (rentang [0, 1])
    4. Pembentukan Sliding Window (sekuensial time-series)
    5. Pembagian data: Train (70%) / Validation (15%) / Test (15%)
    6. Menyimpan hasil sebagai file .npy dan scaler sebagai .joblib

Penjelasan Sliding Window:
    - 1D-CNN membutuhkan input berbentuk (samples, timesteps, features)
    - Sliding window mengambil N pembacaan berurutan sebagai 1 sequence
    - Label ditentukan berdasarkan pembacaan TERAKHIR dalam window
    - Contoh: window_size=10 → 10 pembacaan berurutan × 8 fitur = 1 input

Author : [Nama Mahasiswa]
Tanggal: 2026
=============================================================================
"""

import numpy as np
import pandas as pd
import os
import json
from sklearn.preprocessing import MinMaxScaler
from sklearn.model_selection import train_test_split
import joblib

# ============================================================================
# KONFIGURASI
# ============================================================================
SEED = 42
np.random.seed(SEED)

# Path
INPUT_FILE  = os.path.join("data", "dataset_kualitas_air.csv")
OUTPUT_DIR  = os.path.join("data", "processed")

# Parameter preprocessing
WINDOW_SIZE = 10   # Jumlah timestep per sequence (10 pembacaan berurutan)
TEST_SIZE   = 0.15 # 15% untuk test
VAL_SIZE    = 0.15 # 15% untuk validation (dari sisa setelah test)

# Kolom fitur yang digunakan (8 parameter sensor)
FEATURE_COLS = [
    'Turbidity_In', 'pH_In', 'TDS_In', 'Temp_In',
    'Turbidity_Out', 'pH_Out', 'TDS_Out', 'Temp_Out'
]
LABEL_COL = 'Label'
N_CLASSES = 3  # 0=Normal, 1=Peringatan, 2=Bahaya


# ============================================================================
# LANGKAH 1: MEMUAT DATASET
# ============================================================================

def load_dataset(filepath: str) -> pd.DataFrame:
    """
    Memuat dataset CSV dan mengurutkan berdasarkan Timestamp.

    Pengurutan penting karena sliding window memerlukan data
    yang berurutan secara temporal (time-series).

    Args:
        filepath: Path ke file CSV

    Returns:
        DataFrame yang sudah diurutkan berdasarkan Timestamp
    """
    print(f"[1/6] Memuat dataset dari: {filepath}")

    df = pd.read_csv(filepath, parse_dates=['Timestamp'])
    df = df.sort_values('Timestamp').reset_index(drop=True)

    print(f"      [OK] {len(df)} sampel dimuat")
    print(f"      Kolom: {list(df.columns)}")
    print(f"      Rentang waktu: {df['Timestamp'].min()} - {df['Timestamp'].max()}")

    return df


# ============================================================================
# LANGKAH 2: NORMALISASI MIN-MAX SCALER
# ============================================================================

def normalize_features(df: pd.DataFrame, feature_cols: list,
                       output_dir: str) -> tuple:
    """
    Normalisasi fitur menggunakan Min-Max Scaler ke rentang [0, 1].

    Rumus Min-Max Scaler:
        X_scaled = (X - X_min) / (X_max - X_min)

    Mengapa Min-Max Scaler?
        - Cocok untuk data sensor yang memiliki rentang berbeda-beda
          (contoh: TDS dalam ratusan ppm vs pH dalam satuan)
        - Menjaga distribusi relatif antar fitur
        - Sesuai untuk aktivasi sigmoid/ReLU pada CNN

    Scaler disimpan sebagai file .joblib untuk digunakan kembali
    saat inferensi pada FastAPI (Tahap 4).

    Args:
        df: DataFrame sumber data
        feature_cols: Daftar nama kolom fitur
        output_dir: Direktori output untuk menyimpan scaler

    Returns:
        Tuple (data_normalized, labels, scaler)
    """
    print(f"\n[2/6] Normalisasi Min-Max Scaler...")

    # Ekstrak fitur dan label
    features = df[feature_cols].values
    labels   = df[LABEL_COL].values

    print(f"      Shape fitur awal: {features.shape}")
    print(f"      Distribusi label: {dict(zip(*np.unique(labels, return_counts=True)))}")

    # Tampilkan rentang sebelum normalisasi
    print(f"\n      Rentang SEBELUM normalisasi:")
    for i, col in enumerate(feature_cols):
        col_data = features[:, i]
        print(f"        {col:20s}: min={col_data.min():8.2f}, "
              f"max={col_data.max():8.2f}, mean={col_data.mean():8.2f}")

    # Fit & Transform
    scaler = MinMaxScaler(feature_range=(0, 1))
    features_scaled = scaler.fit_transform(features)

    # Simpan scaler
    os.makedirs(output_dir, exist_ok=True)
    scaler_path = os.path.join(output_dir, "minmax_scaler.joblib")
    joblib.dump(scaler, scaler_path)
    print(f"\n      [OK] Scaler disimpan ke: {scaler_path}")

    # Simpan juga parameter scaler dalam format JSON (untuk referensi)
    scaler_params = {
        'feature_columns': feature_cols,
        'data_min': scaler.data_min_.tolist(),
        'data_max': scaler.data_max_.tolist(),
        'scale': scaler.scale_.tolist(),
        'min_vals': scaler.min_.tolist(),
    }
    params_path = os.path.join(output_dir, "scaler_params.json")
    with open(params_path, 'w') as f:
        json.dump(scaler_params, f, indent=2)
    print(f"      [OK] Parameter scaler disimpan ke: {params_path}")

    # Tampilkan rentang setelah normalisasi
    print(f"\n      Rentang SESUDAH normalisasi:")
    for i, col in enumerate(feature_cols):
        col_data = features_scaled[:, i]
        print(f"        {col:20s}: min={col_data.min():8.4f}, "
              f"max={col_data.max():8.4f}, mean={col_data.mean():8.4f}")

    return features_scaled, labels, scaler


# ============================================================================
# LANGKAH 3: PEMBENTUKAN SLIDING WINDOW
# ============================================================================

def create_sliding_windows(features: np.ndarray, labels: np.ndarray,
                           window_size: int) -> tuple:
    """
    Membentuk sliding window dari data time-series.

    Cara kerja:
        Data: [t0, t1, t2, t3, t4, t5, t6, ...]
        Window size: 3

        Window 0: [t0, t1, t2] → label dari t2
        Window 1: [t1, t2, t3] → label dari t3
        Window 2: [t2, t3, t4] → label dari t4
        ...

    Input shape:  (total_samples, n_features)
    Output shape: (total_samples - window_size + 1, window_size, n_features)

    Label strategy:
        Label diambil dari timestep TERAKHIR dalam window.
        Alasan: Kita ingin memprediksi status SAAT INI berdasarkan
        riwayat N pembacaan terakhir.

    Args:
        features: Array fitur ternormalisasi, shape (samples, features)
        labels: Array label, shape (samples,)
        window_size: Ukuran jendela sliding

    Returns:
        Tuple (X_windows, y_windows)
        X_windows shape: (n_windows, window_size, n_features)
        y_windows shape: (n_windows,)
    """
    print(f"\n[3/6] Membentuk Sliding Window (size={window_size})...")

    n_samples, n_features = features.shape
    n_windows = n_samples - window_size + 1

    # Pre-alokasi array untuk efisiensi memori
    X_windows = np.zeros((n_windows, window_size, n_features), dtype=np.float32)
    y_windows = np.zeros(n_windows, dtype=np.int32)

    for i in range(n_windows):
        X_windows[i] = features[i : i + window_size]
        y_windows[i] = labels[i + window_size - 1]  # Label = timestep terakhir

    print(f"      Total windows dibentuk: {n_windows}")
    print(f"      Shape X: {X_windows.shape}  "
          f"-> (samples, timesteps={window_size}, features={n_features})")
    print(f"      Shape y: {y_windows.shape}")
    print(f"      Distribusi label windows: "
          f"{dict(zip(*np.unique(y_windows, return_counts=True)))}")

    # Visualisasi contoh 1 window
    print(f"\n      Contoh Window pertama (index 0):")
    print(f"      Shape: {X_windows[0].shape}")
    print(f"      Data (timestep x fitur):")
    header = "        " + " ".join([f"{col[:8]:>8}" for col in FEATURE_COLS])
    print(header)
    for t in range(min(window_size, 5)):  # Tampilkan max 5 timestep
        row = " ".join([f"{X_windows[0][t][f]:8.4f}" for f in range(n_features)])
        print(f"   t={t:2d}: {row}")
    if window_size > 5:
        print(f"        ... ({window_size - 5} timestep lainnya)")
    print(f"      Label: {y_windows[0]}")

    return X_windows, y_windows


# ============================================================================
# LANGKAH 4: SPLIT DATA (TRAIN / VALIDATION / TEST)
# ============================================================================

def split_data(X: np.ndarray, y: np.ndarray,
               test_size: float, val_size: float,
               random_state: int) -> dict:
    """
    Membagi data menjadi 3 set: Train, Validation, dan Test.

    Strategi pembagian:
        1. Split pertama: Data → (Train+Val) + Test
        2. Split kedua:   (Train+Val) → Train + Val

    Menggunakan stratified split untuk menjaga proporsi kelas
    di setiap subset tetap seimbang.

    Proporsi akhir (default):
        - Train     : 70% (~6,994 windows)
        - Validation: 15% (~1,499 windows)
        - Test      : 15% (~1,498 windows)

    Args:
        X: Fitur windowed, shape (samples, timesteps, features)
        y: Label, shape (samples,)
        test_size: Proporsi test set (0.15)
        val_size: Proporsi validation set (0.15)
        random_state: Seed untuk reproduksibilitas

    Returns:
        Dictionary berisi X_train, X_val, X_test, y_train, y_val, y_test
    """
    print(f"\n[4/6] Membagi data (Train/Validation/Test)...")

    # Split 1: Pisahkan test set
    X_temp, X_test, y_temp, y_test = train_test_split(
        X, y,
        test_size=test_size,
        random_state=random_state,
        stratify=y
    )

    # Split 2: Pisahkan validation set dari sisa
    # Hitung proporsi val terhadap sisa data
    val_ratio = val_size / (1 - test_size)
    X_train, X_val, y_train, y_val = train_test_split(
        X_temp, y_temp,
        test_size=val_ratio,
        random_state=random_state,
        stratify=y_temp
    )

    splits = {
        'X_train': X_train, 'y_train': y_train,
        'X_val':   X_val,   'y_val':   y_val,
        'X_test':  X_test,  'y_test':  y_test,
    }

    # Laporan
    total = len(y)
    class_names = {0: "Normal", 1: "Peringatan", 2: "Bahaya"}

    for name, X_split, y_split in [
        ("Train",      X_train, y_train),
        ("Validation", X_val,   y_val),
        ("Test",       X_test,  y_test),
    ]:
        pct = len(y_split) / total * 100
        dist = dict(zip(*np.unique(y_split, return_counts=True)))
        print(f"\n      {name:12s}: {len(y_split):,} sampel ({pct:.1f}%)")
        print(f"      {'':12s}  Shape X: {X_split.shape}")
        for cls_id, cls_name in class_names.items():
            count = dist.get(cls_id, 0)
            cls_pct = count / len(y_split) * 100
            print(f"      {'':12s}  Kelas {cls_id} ({cls_name}): "
                  f"{count:,} ({cls_pct:.1f}%)")

    return splits


# ============================================================================
# LANGKAH 5: MENYIMPAN HASIL
# ============================================================================

def save_preprocessed(splits: dict, output_dir: str, window_size: int):
    """
    Menyimpan data yang sudah diproses dalam format .npy.

    File yang disimpan:
        - X_train.npy, y_train.npy
        - X_val.npy,   y_val.npy
        - X_test.npy,  y_test.npy
        - preprocessing_config.json (metadata konfigurasi)

    Format .npy dipilih karena:
        - Loading cepat dengan np.load()
        - Mempertahankan shape dan dtype secara eksak
        - Ukuran file lebih kecil dibanding CSV
        - Native format untuk NumPy/TensorFlow

    Args:
        splits: Dictionary hasil split_data()
        output_dir: Direktori output
        window_size: Ukuran window (untuk metadata)
    """
    print(f"\n[5/6] Menyimpan data terproses ke: {output_dir}")

    os.makedirs(output_dir, exist_ok=True)

    # Simpan setiap split
    for key, data in splits.items():
        filepath = os.path.join(output_dir, f"{key}.npy")
        np.save(filepath, data)
        print(f"      [OK] {key}.npy  -> shape: {data.shape}, "
              f"dtype: {data.dtype}")

    # Simpan konfigurasi preprocessing
    config = {
        'window_size': window_size,
        'n_features': splits['X_train'].shape[2],
        'n_classes': N_CLASSES,
        'feature_columns': FEATURE_COLS,
        'input_shape': list(splits['X_train'].shape[1:]),
        'train_samples': len(splits['y_train']),
        'val_samples': len(splits['y_val']),
        'test_samples': len(splits['y_test']),
        'total_samples': (len(splits['y_train']) +
                          len(splits['y_val']) +
                          len(splits['y_test'])),
        'normalization': 'MinMaxScaler(0, 1)',
        'label_strategy': 'last_timestep_in_window',
        'class_mapping': {
            '0': 'Normal',
            '1': 'Peringatan (Fouling)',
            '2': 'Bahaya (Pelanggaran Mutu)'
        }
    }

    config_path = os.path.join(output_dir, "preprocessing_config.json")
    with open(config_path, 'w') as f:
        json.dump(config, f, indent=2)
    print(f"      [OK] preprocessing_config.json disimpan")

    return config


# ============================================================================
# LANGKAH 6: RINGKASAN AKHIR
# ============================================================================

def print_summary(config: dict):
    """Cetak ringkasan akhir prapemrosesan."""
    print("\n" + "=" * 70)
    print("  RINGKASAN PRAPEMROSESAN DATA")
    print("=" * 70)

    print(f"""
    Dataset Awal        : 10,000 sampel x 8 fitur
    Normalisasi         : Min-Max Scaler [0, 1]
    Sliding Window Size : {config['window_size']}
    Input Shape CNN     : ({config['input_shape'][0]}, {config['input_shape'][1]})
                          -> (timesteps={config['input_shape'][0]}, features={config['input_shape'][1]})
    Total Windows       : {config['total_samples']:,}
    ---------------------------------------------
    Train Set           : {config['train_samples']:,} sampel (70%)
    Validation Set      : {config['val_samples']:,} sampel (15%)
    Test Set            : {config['test_samples']:,} sampel (15%)
    ---------------------------------------------
    Jumlah Kelas        : {config['n_classes']}
    Kelas 0             : Normal
    Kelas 1             : Peringatan (Indikasi Fouling)
    Kelas 2             : Bahaya (Pelanggaran Mutu PERMENKES)

    File Output:
    - data/processed/X_train.npy, y_train.npy
    - data/processed/X_val.npy,   y_val.npy
    - data/processed/X_test.npy,  y_test.npy
    - data/processed/minmax_scaler.joblib
    - data/processed/scaler_params.json
    - data/processed/preprocessing_config.json
    """)


# ============================================================================
# MAIN
# ============================================================================

def main():
    print("=" * 70)
    print("  PRAPEMROSESAN DATA - SISTEM DETEKSI FOULING MEMBRAN RO")
    print("=" * 70)

    # 1. Muat dataset
    df = load_dataset(INPUT_FILE)

    # 2. Normalisasi
    features_scaled, labels, scaler = normalize_features(
        df, FEATURE_COLS, OUTPUT_DIR
    )

    # 3. Sliding Window
    X_windows, y_windows = create_sliding_windows(
        features_scaled, labels, WINDOW_SIZE
    )

    # 4. Split data
    splits = split_data(X_windows, y_windows, TEST_SIZE, VAL_SIZE, SEED)

    # 5. Simpan
    config = save_preprocessed(splits, OUTPUT_DIR, WINDOW_SIZE)

    # 6. Ringkasan
    print_summary(config)

    # --- Verifikasi cepat: muat kembali dan cek shape ---
    print("[6/6] Verifikasi: memuat kembali data tersimpan...")
    X_train_check = np.load(os.path.join(OUTPUT_DIR, "X_train.npy"))
    y_train_check = np.load(os.path.join(OUTPUT_DIR, "y_train.npy"))
    scaler_check  = joblib.load(os.path.join(OUTPUT_DIR, "minmax_scaler.joblib"))

    assert X_train_check.shape == splits['X_train'].shape, "Shape X_train tidak cocok!"
    assert y_train_check.shape == splits['y_train'].shape, "Shape y_train tidak cocok!"
    assert hasattr(scaler_check, 'transform'), "Scaler tidak valid!"

    print(f"      [OK] X_train: {X_train_check.shape} - COCOK")
    print(f"      [OK] y_train: {y_train_check.shape} - COCOK")
    print(f"      [OK] Scaler berhasil dimuat dan diverifikasi")
    print(f"\n[SELESAI] Tahap 2 selesai! Data siap untuk training 1D-CNN (Tahap 3).")

    return splits, scaler


if __name__ == "__main__":
    splits, scaler = main()
