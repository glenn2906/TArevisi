"""
=============================================================================
TAHAP 3: PEMBANGUNAN, TRAINING, DAN EVALUASI MODEL 1D-CNN (RINGKAS)
EWS Kualitas Air Minum
=============================================================================

Arsitektur 1D-CNN (Opsi 1 — Sederhana & Efisien):
    Input  : (batch, 10 timesteps, 8 features)
    Conv1D : 32 filter, kernel_size=3, ReLU  -> ekstraksi pola temporal
    BN     : BatchNormalization              -> stabilisasi training
    GAP    : GlobalAveragePooling1D          -> agregasi temporal (ganti Flatten+Dense)
    Output : Dense(3, Softmax)              -> probabilitas 3 kelas

    Total Parameter: ~3.000 (vs ~120.000 versi sebelumnya)

Evaluasi:
    - Confusion Matrix (heatmap)
    - Classification Report (Precision, Recall, F1-Score)
    - Training History Plot (Loss & Accuracy)

Author : [Nama Mahasiswa]
Tanggal: 2026
=============================================================================
"""

import numpy as np
import os
import json
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend untuk server/headless
import matplotlib.pyplot as plt
import seaborn as sns

import tensorflow as tf
import keras
from keras.models import Sequential
from keras.layers import (
    Conv1D, GlobalAveragePooling1D, Dense, BatchNormalization, Input
)
from keras.callbacks import (
    EarlyStopping, ReduceLROnPlateau, ModelCheckpoint
)
from keras.utils import to_categorical

from sklearn.metrics import (
    confusion_matrix, classification_report, accuracy_score
)


# ============================================================================
# KONFIGURASI
# ============================================================================
SEED = 42
np.random.seed(SEED)
tf.random.set_seed(SEED)

# Path
DATA_DIR   = os.path.join("data", "processed")
MODEL_DIR  = "model"
PLOT_DIR   = "plots"

# Hyperparameter
EPOCHS         = 100      # Maksimum epoch (EarlyStopping akan menghentikan lebih awal)
BATCH_SIZE     = 32
LEARNING_RATE  = 0.001
PATIENCE_ES    = 15       # EarlyStopping patience
PATIENCE_LR    = 7        # ReduceLROnPlateau patience

# Kelas
N_CLASSES   = 3
CLASS_NAMES = ['Normal (0)', 'Peringatan (1)', 'Bahaya (2)']


# ============================================================================
# LANGKAH 1: MEMUAT DATA TERPROSES
# ============================================================================

def load_processed_data(data_dir: str) -> dict:
    """
    Memuat data .npy yang telah diproses di Tahap 2.

    Args:
        data_dir: Direktori berisi file .npy

    Returns:
        Dictionary berisi X_train, y_train, X_val, y_val, X_test, y_test
    """
    print("[1/6] Memuat data terproses...")

    data = {}
    for split in ['train', 'val', 'test']:
        X = np.load(os.path.join(data_dir, f"X_{split}.npy"))
        y = np.load(os.path.join(data_dir, f"y_{split}.npy"))
        data[f'X_{split}'] = X
        data[f'y_{split}'] = y
        print(f"      [OK] {split:5s} -> X: {X.shape}, y: {y.shape}")

    # Muat konfigurasi
    config_path = os.path.join(data_dir, "preprocessing_config.json")
    with open(config_path, 'r') as f:
        config = json.load(f)

    print(f"\n      Input shape  : {config['input_shape']}")
    print(f"      Window size  : {config['window_size']}")
    print(f"      N features   : {config['n_features']}")
    print(f"      N classes    : {config['n_classes']}")

    data['config'] = config
    return data


# ============================================================================
# LANGKAH 2: MEMBANGUN ARSITEKTUR 1D-CNN
# ============================================================================

def build_cnn_model(input_shape: tuple, n_classes: int,
                    learning_rate: float) -> keras.Model:
    """
    Membangun arsitektur 1D-CNN ringkas (Opsi 1) untuk klasifikasi time-series.

    Arsitektur:
        Layer 1: Conv1D(32, kernel=3) + BatchNorm + ReLU
            - 32 filter, kernel size 3
            - Mengekstrak pola temporal lokal dari 3 timestep berurutan
            - BatchNorm: stabilisasi dan percepatan konvergensi

        Layer 2: GlobalAveragePooling1D
            - Rata-rata semua timestep per filter → vektor [32]
            - Menggantikan Flatten + Dense(128) yang boros parameter
            - Built-in regularisasi: tahan overfitting tanpa Dropout

        Layer 3: Dense(3, Softmax)
            - Output probabilitas 3 kelas langsung dari GAP
            - Efisien: tidak perlu Dense besar di tengah

    Parameter: ~3.000 (vs ~120.000 arsitektur sebelumnya)

    Args:
        input_shape: Tuple (timesteps, features) = (10, 8)
        n_classes: Jumlah kelas output = 3
        learning_rate: Learning rate awal

    Returns:
        Model Keras yang sudah di-compile
    """
    print("\n[2/6] Membangun arsitektur 1D-CNN (ringkas)...")

    model = Sequential([
        Input(shape=input_shape),

        # Satu blok konvolusi
        Conv1D(filters=32, kernel_size=3, activation='relu', padding='same'),
        BatchNormalization(),

        # Global Average Pooling — agregasi temporal, ganti Flatten+Dense besar
        GlobalAveragePooling1D(),

        # Output langsung
        Dense(n_classes, activation='softmax')
    ])

    optimizer = keras.optimizers.Adam(learning_rate=learning_rate)
    model.compile(
        optimizer=optimizer,
        loss='categorical_crossentropy',
        metrics=['accuracy']
    )

    print("\n      === RINGKASAN ARSITEKTUR 1D-CNN (RINGKAS) ===")
    model.summary()

    total_params = model.count_params()
    trainable = sum(
        tf.keras.backend.count_params(w)
        for w in model.trainable_weights
    )
    non_trainable = total_params - trainable
    print(f"\n      Total Parameters     : {total_params:,}")
    print(f"      Trainable Parameters : {trainable:,}")
    print(f"      Non-trainable Params : {non_trainable:,}")

    return model


# ============================================================================
# LANGKAH 3: TRAINING MODEL
# ============================================================================

def train_model(model: keras.Model, data: dict,
                epochs: int, batch_size: int,
                model_dir: str) -> keras.callbacks.History:
    """
    Melatih model 1D-CNN dengan callbacks untuk optimasi.

    Callbacks yang digunakan:
        1. EarlyStopping:
           - Monitor: val_loss
           - Patience: 15 epoch tanpa perbaikan -> stop
           - restore_best_weights: kembalikan ke bobot terbaik

        2. ReduceLROnPlateau:
           - Monitor: val_loss
           - Patience: 7 epoch tanpa perbaikan -> kurangi LR
           - Factor: 0.5 (LR baru = LR lama x 0.5)
           - Min LR: 1e-6

        3. ModelCheckpoint:
           - Simpan model terbaik berdasarkan val_loss

    Args:
        model: Model Keras yang sudah di-compile
        data: Dictionary berisi data train dan validation
        epochs: Jumlah epoch maksimum
        batch_size: Ukuran batch
        model_dir: Direktori untuk menyimpan model

    Returns:
        History object berisi riwayat training
    """
    print("\n[3/6] Training model 1D-CNN...")

    os.makedirs(model_dir, exist_ok=True)

    # One-hot encode labels
    y_train = to_categorical(data['y_train'], N_CLASSES)
    y_val   = to_categorical(data['y_val'], N_CLASSES)

    print(f"      X_train shape : {data['X_train'].shape}")
    print(f"      y_train shape : {y_train.shape}")
    print(f"      X_val shape   : {data['X_val'].shape}")
    print(f"      y_val shape   : {y_val.shape}")
    print(f"      Epochs        : {epochs} (max)")
    print(f"      Batch size    : {batch_size}")
    print(f"      Learning rate : {LEARNING_RATE}")

    # Definisikan callbacks
    callbacks = [
        EarlyStopping(
            monitor='val_loss',
            patience=PATIENCE_ES,
            restore_best_weights=True,
            verbose=1
        ),
        ReduceLROnPlateau(
            monitor='val_loss',
            factor=0.5,
            patience=PATIENCE_LR,
            min_lr=1e-6,
            verbose=1
        ),
        ModelCheckpoint(
            filepath=os.path.join(model_dir, "best_model.keras"),
            monitor='val_loss',
            save_best_only=True,
            verbose=1
        )
    ]

    print(f"\n      Memulai training...\n")

    # Training
    history = model.fit(
        data['X_train'], y_train,
        validation_data=(data['X_val'], y_val),
        epochs=epochs,
        batch_size=batch_size,
        callbacks=callbacks,
        verbose=1
    )

    # Simpan model akhir
    final_model_path = os.path.join(model_dir, "final_model.keras")
    model.save(final_model_path)
    print(f"\n      [OK] Model akhir disimpan ke: {final_model_path}")
    print(f"      [OK] Model terbaik disimpan ke: {os.path.join(model_dir, 'best_model.keras')}")

    # Simpan history
    history_dict = {
        key: [float(v) for v in values]
        for key, values in history.history.items()
    }
    history_path = os.path.join(model_dir, "training_history.json")
    with open(history_path, 'w') as f:
        json.dump(history_dict, f, indent=2)
    print(f"      [OK] Training history disimpan ke: {history_path}")

    return history


# ============================================================================
# LANGKAH 4: PLOT TRAINING HISTORY
# ============================================================================

def plot_training_history(history: keras.callbacks.History, plot_dir: str):
    """
    Membuat plot riwayat training (Loss & Accuracy).

    Plot 1: Training vs Validation Loss
        - Menunjukkan konvergensi model
        - Gap besar = overfitting

    Plot 2: Training vs Validation Accuracy
        - Menunjukkan performa klasifikasi
        - Stabilnya val_accuracy = model sudah konvergen

    Args:
        history: History object dari model.fit()
        plot_dir: Direktori output untuk menyimpan plot
    """
    print("\n[4/6] Membuat plot training history...")

    os.makedirs(plot_dir, exist_ok=True)

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # Plot 1: Loss
    axes[0].plot(history.history['loss'], label='Train Loss', linewidth=2)
    axes[0].plot(history.history['val_loss'], label='Val Loss', linewidth=2)
    axes[0].set_title('Training vs Validation Loss', fontsize=14, fontweight='bold')
    axes[0].set_xlabel('Epoch', fontsize=12)
    axes[0].set_ylabel('Loss (Categorical Crossentropy)', fontsize=12)
    axes[0].legend(fontsize=11)
    axes[0].grid(True, alpha=0.3)

    # Plot 2: Accuracy
    axes[1].plot(history.history['accuracy'], label='Train Accuracy', linewidth=2)
    axes[1].plot(history.history['val_accuracy'], label='Val Accuracy', linewidth=2)
    axes[1].set_title('Training vs Validation Accuracy', fontsize=14, fontweight='bold')
    axes[1].set_xlabel('Epoch', fontsize=12)
    axes[1].set_ylabel('Accuracy', fontsize=12)
    axes[1].legend(fontsize=11)
    axes[1].grid(True, alpha=0.3)

    plt.tight_layout()
    plot_path = os.path.join(plot_dir, "training_history.png")
    plt.savefig(plot_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"      [OK] Plot disimpan ke: {plot_path}")


# ============================================================================
# LANGKAH 5: EVALUASI MODEL (CONFUSION MATRIX & CLASSIFICATION REPORT)
# ============================================================================

def evaluate_model(model: keras.Model, data: dict, plot_dir: str):
    """
    Evaluasi model pada test set menggunakan:
        1. Confusion Matrix (heatmap visual)
        2. Classification Report (Precision, Recall, F1-Score)
        3. Overall Accuracy

    Penjelasan Metrik:
        - Precision : Dari semua prediksi kelas X, berapa yang benar?
                      TP / (TP + FP)
        - Recall    : Dari semua data kelas X, berapa yang terdeteksi?
                      TP / (TP + FN)
        - F1-Score  : Harmonic mean dari Precision dan Recall
                      2 * (P * R) / (P + R)
        - Support   : Jumlah sampel aktual per kelas

    Confusion Matrix:
        Baris    = Kelas aktual (ground truth)
        Kolom    = Kelas prediksi (output model)
        Diagonal = Prediksi benar

    Args:
        model: Model Keras terlatih
        data: Dictionary berisi X_test dan y_test
        plot_dir: Direktori output plot
    """
    print("\n[5/6] Evaluasi model pada Test Set...")

    X_test = data['X_test']
    y_test = data['y_test']

    # Prediksi
    y_pred_proba = model.predict(X_test, verbose=0)
    y_pred = np.argmax(y_pred_proba, axis=1)

    # Accuracy
    acc = accuracy_score(y_test, y_pred)
    print(f"\n      ====================================")
    print(f"      TEST ACCURACY: {acc:.4f} ({acc*100:.2f}%)")
    print(f"      ====================================")

    # Classification Report
    print(f"\n      CLASSIFICATION REPORT:")
    print(f"      {'='*60}")
    report = classification_report(
        y_test, y_pred,
        target_names=CLASS_NAMES,
        digits=4
    )
    print(report)

    # Simpan classification report ke file
    os.makedirs(plot_dir, exist_ok=True)
    report_path = os.path.join(plot_dir, "classification_report.txt")
    with open(report_path, 'w') as f:
        f.write(f"Test Accuracy: {acc:.4f} ({acc*100:.2f}%)\n\n")
        f.write("Classification Report:\n")
        f.write("=" * 60 + "\n")
        f.write(report)
    print(f"      [OK] Report disimpan ke: {report_path}")

    # Confusion Matrix
    cm = confusion_matrix(y_test, y_pred)
    print(f"\n      CONFUSION MATRIX (raw):")
    print(f"      {cm}")

    # Plot Confusion Matrix (heatmap)
    fig, axes = plt.subplots(1, 2, figsize=(16, 6))

    # CM - Angka absolut
    sns.heatmap(
        cm, annot=True, fmt='d', cmap='Blues',
        xticklabels=CLASS_NAMES,
        yticklabels=CLASS_NAMES,
        ax=axes[0],
        annot_kws={'size': 14}
    )
    axes[0].set_title('Confusion Matrix (Absolut)', fontsize=14, fontweight='bold')
    axes[0].set_xlabel('Prediksi', fontsize=12)
    axes[0].set_ylabel('Aktual', fontsize=12)

    # CM - Persentase (normalized)
    cm_normalized = cm.astype('float') / cm.sum(axis=1)[:, np.newaxis]
    sns.heatmap(
        cm_normalized, annot=True, fmt='.2%', cmap='Blues',
        xticklabels=CLASS_NAMES,
        yticklabels=CLASS_NAMES,
        ax=axes[1],
        annot_kws={'size': 14}
    )
    axes[1].set_title('Confusion Matrix (Normalized %)', fontsize=14, fontweight='bold')
    axes[1].set_xlabel('Prediksi', fontsize=12)
    axes[1].set_ylabel('Aktual', fontsize=12)

    plt.tight_layout()
    cm_path = os.path.join(plot_dir, "confusion_matrix.png")
    plt.savefig(cm_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"      [OK] Confusion Matrix disimpan ke: {cm_path}")

    # Analisis per kelas
    print(f"\n      ANALISIS PER KELAS:")
    print(f"      {'='*60}")
    for i, name in enumerate(CLASS_NAMES):
        tp = cm[i][i]
        total_actual = cm[i].sum()
        total_pred = cm[:, i].sum()
        recall = tp / total_actual if total_actual > 0 else 0
        precision = tp / total_pred if total_pred > 0 else 0
        print(f"      {name}:")
        print(f"        - True Positive   : {tp}")
        print(f"        - Total Aktual    : {total_actual}")
        print(f"        - Total Diprediksi: {total_pred}")
        print(f"        - Recall          : {recall:.4f}")
        print(f"        - Precision       : {precision:.4f}")

    return acc, cm, report


# ============================================================================
# LANGKAH 6: RINGKASAN AKHIR
# ============================================================================

def print_final_summary(acc: float, model_dir: str, plot_dir: str):
    """Cetak ringkasan akhir Tahap 3."""
    print("\n" + "=" * 70)
    print("  RINGKASAN TAHAP 3 - TRAINING & EVALUASI 1D-CNN (RINGKAS)")
    print("=" * 70)

    print(f"""
    Arsitektur      : 1D-CNN Ringkas (Conv1D(32) -> BN -> GAP -> Dense(3))
    Input Shape     : (10 timesteps, 8 features)
    Output          : 3 kelas (Layak Minum, Peringatan, Tidak Layak)
    Optimizer       : Adam (lr={LEARNING_RATE})
    Loss Function   : Categorical Crossentropy
    Batch Size      : {BATCH_SIZE}
    ---------------------------------------------
    TEST ACCURACY   : {acc:.4f} ({acc*100:.2f}%)
    ---------------------------------------------

    File Output:
    - {model_dir}/best_model.keras     (model terbaik)
    - {model_dir}/final_model.keras    (model akhir)
    - {model_dir}/training_history.json
    - {plot_dir}/training_history.png
    - {plot_dir}/confusion_matrix.png
    - {plot_dir}/classification_report.txt
    """)


# ============================================================================
# MAIN
# ============================================================================

def main():
    print("=" * 70)
    print("  TAHAP 3 - TRAINING & EVALUASI MODEL 1D-CNN")
    print("  Sistem Deteksi Fouling Membran Reverse Osmosis")
    print("=" * 70)

    # 1. Muat data
    data = load_processed_data(DATA_DIR)

    # 2. Bangun arsitektur
    input_shape = tuple(data['config']['input_shape'])  # (10, 8)
    model = build_cnn_model(input_shape, N_CLASSES, LEARNING_RATE)

    # 3. Training
    history = train_model(model, data, EPOCHS, BATCH_SIZE, MODEL_DIR)

    # 4. Plot history
    plot_training_history(history, PLOT_DIR)

    # 5. Evaluasi
    acc, cm, report = evaluate_model(model, data, PLOT_DIR)

    # 6. Ringkasan
    print_final_summary(acc, MODEL_DIR, PLOT_DIR)

    print("[SELESAI] Tahap 3 selesai! Model siap untuk deployment via FastAPI (Tahap 4).")

    return model, history, acc


if __name__ == "__main__":
    model, history, acc = main()
