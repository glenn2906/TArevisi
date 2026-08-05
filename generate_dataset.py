"""
=============================================================================
TAHAP 1: GENERATOR DATASET SINTETIS
Sistem Deteksi Fouling Membran Reverse Osmosis (RO)
=============================================================================

Skripsi: IMPLEMENTASI LOGIKA KONTROL DAN OTOMASI SISTEM PENGELOLAAN
         DEPOT AIR MINUM MENGGUNAKAN METODE CNN

Deskripsi:
    Skrip ini menghasilkan dataset sintetis kualitas air yang mensimulasikan
    pembacaan sensor SEBELUM filtrasi (Inlet) dan SESUDAH filtrasi (Outlet)
    pada sistem Reverse Osmosis. Dataset mencakup 3 kondisi:
        - Kelas 0 (Normal)    : Membran RO berfungsi optimal
        - Kelas 1 (Peringatan): Indikasi fouling, rejection rate menurun
        - Kelas 2 (Bahaya)    : Pelanggaran mutu PERMENKES 2023

Aturan Rule-Based (PERMENKES 2023):
    - pH_Out di luar 6.5 - 8.5    → Otomatis Kelas 2 (Bahaya)
    - Turbidity_Out > 3.0 NTU     → Otomatis Kelas 2 (Bahaya)

Logika Fouling:
    - Rejection Rate = (TDS_In - TDS_Out) / TDS_In
    - Membran baru/normal : RR ~ 93-98%
    - Fouling awal (kelas 1) : RR ~ 75-88%
    - Fouling parah (kelas 2): RR < 70%

Referensi Distribusi Statistik:
    - Turbidity air baku (tanah/PDAM): 1-15 NTU (normal), bisa >20 saat hujan
    - pH air tanah Indonesia: 6.0 - 8.5 (umumnya 6.5-7.5)
    - TDS air tanah: 100-500 ppm (tergantung lokasi)
    - Temperatur air tropis: 25-32°C
    - Standar Turbidity air minum (PERMENKES): max 3 NTU (batas aman <1.5 NTU)
    - Standar pH air minum (PERMENKES): 6.5 - 8.5

Author : [Nama Mahasiswa]
Tanggal: 2026
=============================================================================
"""

import numpy as np
import pandas as pd
import os
from datetime import datetime, timedelta

# ============================================================================
# KONFIGURASI
# ============================================================================
SEED = 42
np.random.seed(SEED)

# Jumlah sampel per kelas
N_NORMAL   = 6000   # Kelas 0 - Kondisi normal (~60%)
N_WARNING  = 2500   # Kelas 1 - Indikasi fouling (~25%)
N_DANGER   = 1500   # Kelas 2 - Pelanggaran mutu (~15%)
TOTAL      = N_NORMAL + N_WARNING + N_DANGER  # 10.000 sampel

# Direktori output
OUTPUT_DIR  = "data"
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "dataset_kualitas_air.csv")


# ============================================================================
# FUNGSI UTILITAS
# ============================================================================
def clip_and_round(arr: np.ndarray, low: float, high: float, decimals: int = 2) -> np.ndarray:
    """Clip nilai ke rentang [low, high] dan bulatkan."""
    return np.round(np.clip(arr, low, high), decimals)


def generate_timestamps(n_samples: int, start_time: str = "2025-01-01 00:00:00",
                        interval_seconds: int = 60) -> pd.Series:
    """
    Generate timestamp berurutan untuk simulasi data time-series.

    Args:
        n_samples: Jumlah sampel
        start_time: Waktu mulai
        interval_seconds: Interval antar pembacaan sensor (detik)

    Returns:
        Series berisi timestamp
    """
    start = datetime.strptime(start_time, "%Y-%m-%d %H:%M:%S")
    timestamps = [start + timedelta(seconds=i * interval_seconds)
                  for i in range(n_samples)]
    return pd.Series(timestamps)


# ============================================================================
# GENERATOR PER KELAS
# ============================================================================

def generate_normal(n: int) -> pd.DataFrame:
    """
    Generate data Kelas 0 (NORMAL).

    Karakteristik:
        - Membran RO berfungsi optimal
        - Rejection Rate tinggi: 93-98%
        - Semua parameter outlet dalam batas aman
        - Turbidity_Out rendah (<1.5 NTU, jauh di bawah batas 3 NTU)
        - pH_Out stabil dalam rentang 6.6-8.3
        - TDS_Out sangat rendah (efisiensi filtrasi tinggi)

    Distribusi Inlet (Air Baku):
        Turbidity_In : N(μ=5.0, σ=2.0),  range [1, 15]    NTU
        pH_In        : N(μ=7.0, σ=0.3),  range [6.0, 8.0]
        TDS_In       : N(μ=250, σ=50),   range [100, 500]  ppm
        Temp_In      : N(μ=28,  σ=1.5),  range [25, 32]    °C

    Distribusi Outlet (Air Bersih):
        Turbidity_Out: N(μ=0.5, σ=0.2),  range [0.1, 1.5]  NTU
        pH_Out       : N(μ=7.0, σ=0.2),  range [6.6, 8.3]
        TDS_Out      : TDS_In × (1 - RR) + noise
        Temp_Out     : Temp_In + N(0, 0.3)
    """
    # --- Parameter Inlet (Air Baku) ---
    turbidity_in = clip_and_round(np.random.normal(5.0, 2.0, n), 1.0, 15.0)
    ph_in        = clip_and_round(np.random.normal(7.0, 0.3, n), 6.0, 8.0)
    tds_in       = clip_and_round(np.random.normal(250, 50, n), 100, 500, 1)
    temp_in      = clip_and_round(np.random.normal(28, 1.5, n), 25, 32, 1)

    # --- Parameter Outlet (Air Bersih) ---
    # Rejection Rate tinggi → membran sehat
    rejection_rate = np.random.uniform(0.93, 0.98, n)

    turbidity_out = clip_and_round(np.random.normal(0.5, 0.2, n), 0.1, 1.5)
    ph_out        = clip_and_round(np.random.normal(7.0, 0.2, n), 6.6, 8.3)

    # TDS_Out dihitung dari rejection rate + noise kecil
    tds_out = clip_and_round(
        tds_in * (1 - rejection_rate) + np.random.normal(0, 1.5, n),
        1.0, 50.0, 1
    )
    # Temperatur outlet ≈ inlet dengan variasi kecil
    temp_out = clip_and_round(temp_in + np.random.normal(0, 0.3, n), 24, 33, 1)

    # Label kelas
    label = np.zeros(n, dtype=int)

    return pd.DataFrame({
        'Turbidity_In': turbidity_in,
        'pH_In': ph_in,
        'TDS_In': tds_in,
        'Temp_In': temp_in,
        'Turbidity_Out': turbidity_out,
        'pH_Out': ph_out,
        'TDS_Out': tds_out,
        'Temp_Out': temp_out,
        'Label': label
    })


def generate_warning(n: int) -> pd.DataFrame:
    """
    Generate data Kelas 1 (PERINGATAN / INDIKASI FOULING).

    Karakteristik:
        - Rejection Rate MENURUN: 75-88% (dari normal 93-98%)
        - TDS_Out merangkak naik meskipun TDS_In stabil
        - Turbidity_Out sedikit naik tapi MASIH di bawah 3 NTU
        - pH_Out MASIH dalam rentang aman 6.5-8.5
        - Pola ini mensimulasikan fouling bertahap pada membran

    Logika Penting:
        TIDAK melanggar rule-based PERMENKES, namun performa RO
        sudah terdeteksi menurun. Ini adalah zona "early warning".

    Distribusi Inlet:
        Turbidity_In : N(μ=8.0, σ=3.0),  range [2, 20]   NTU
        pH_In        : N(μ=7.2, σ=0.4),  range [6.0, 8.5]
        TDS_In       : N(μ=300, σ=60),   range [150, 500] ppm
        Temp_In      : N(μ=28,  σ=1.5),  range [25, 32]   °C

    Distribusi Outlet (degradasi mulai terlihat):
        Turbidity_Out: N(μ=1.8, σ=0.5),  range [1.0, 2.9] NTU (naik, tapi <3)
        pH_Out       : N(μ=7.0, σ=0.3),  range [6.5, 8.5] (masih aman)
        TDS_Out      : TDS_In × (1 - RR), RR=75-88%       (naik signifikan)
        Temp_Out     : Temp_In + N(0, 0.5)
    """
    # --- Parameter Inlet ---
    turbidity_in = clip_and_round(np.random.normal(8.0, 3.0, n), 2.0, 20.0)
    ph_in        = clip_and_round(np.random.normal(7.2, 0.4, n), 6.0, 8.5)
    tds_in       = clip_and_round(np.random.normal(300, 60, n), 150, 500, 1)
    temp_in      = clip_and_round(np.random.normal(28, 1.5, n), 25, 32, 1)

    # --- Parameter Outlet (mulai degradasi) ---
    # Rejection Rate menurun → indikasi fouling
    rejection_rate = np.random.uniform(0.75, 0.88, n)

    # Turbidity naik tapi masih di bawah batas bahaya (3 NTU)
    turbidity_out = clip_and_round(np.random.normal(1.8, 0.5, n), 1.0, 2.9)

    # pH masih dalam rentang aman PERMENKES
    ph_out = clip_and_round(np.random.normal(7.0, 0.3, n), 6.5, 8.5)

    # TDS_Out naik karena rejection rate menurun
    tds_out = clip_and_round(
        tds_in * (1 - rejection_rate) + np.random.normal(0, 3, n),
        20.0, 120.0, 1
    )

    temp_out = clip_and_round(temp_in + np.random.normal(0, 0.5, n), 24, 33, 1)

    label = np.ones(n, dtype=int)

    return pd.DataFrame({
        'Turbidity_In': turbidity_in,
        'pH_In': ph_in,
        'TDS_In': tds_in,
        'Temp_In': temp_in,
        'Turbidity_Out': turbidity_out,
        'pH_Out': ph_out,
        'TDS_Out': tds_out,
        'Temp_Out': temp_out,
        'Label': label
    })


def generate_danger(n: int) -> pd.DataFrame:
    """
    Generate data Kelas 2 (BAHAYA / PELANGGARAN MUTU).

    Karakteristik:
        Terdapat DUA sub-skenario yang dicampur:

        Skenario A (~60% data bahaya): Pelanggaran Rule-Based PERMENKES
            - Turbidity_Out > 3.0 NTU (air keruh melewati batas)
            - ATAU pH_Out di luar rentang 6.5-8.5
            - Ini langsung masuk Kelas 2 tanpa perlu inferensi CNN

        Skenario B (~40% data bahaya): Fouling Parah
            - Rejection Rate sangat rendah (<70%)
            - TDS_Out sangat tinggi
            - Disertai pelanggaran rule-based
            - Membran perlu segera diganti

    Distribusi Inlet:
        Turbidity_In : N(μ=12, σ=5),     range [3, 30]    NTU
        pH_In        : N(μ=7.0, σ=0.5),  range [5.5, 9.0]
        TDS_In       : N(μ=350, σ=80),   range [150, 600]  ppm
        Temp_In      : N(μ=29,  σ=2.0),  range [25, 34]    °C

    Distribusi Outlet (pelanggaran mutu):
        Turbidity_Out: N(μ=4.5, σ=1.5),  range [3.1, 10]   NTU (> batas 3)
        pH_Out       : <6.5 atau >8.5 (skenario A/B tergantung sub-skenario)
        TDS_Out      : TDS_In × (1 - RR), RR < 70%
        Temp_Out     : Temp_In + N(0, 0.8)
    """
    # Bagi menjadi 2 sub-skenario
    n_rule_violation = int(n * 0.6)   # Skenario A: pelanggaran rule
    n_severe_fouling = n - n_rule_violation  # Skenario B: fouling parah

    frames = []

    # ---- Skenario A: Pelanggaran Rule-Based PERMENKES ----
    n_a = n_rule_violation

    turbidity_in = clip_and_round(np.random.normal(12, 5, n_a), 3, 30)
    ph_in        = clip_and_round(np.random.normal(7.0, 0.5, n_a), 5.5, 9.0)
    tds_in       = clip_and_round(np.random.normal(350, 80, n_a), 150, 600, 1)
    temp_in      = clip_and_round(np.random.normal(29, 2.0, n_a), 25, 34, 1)

    # Sub-split: 50% turbidity violation, 50% pH violation
    n_turb_violation = n_a // 2
    n_ph_violation   = n_a - n_turb_violation

    # Turbidity_Out > 3 NTU (pelanggaran turbidity)
    turb_out_a1 = clip_and_round(
        np.random.normal(4.5, 1.5, n_turb_violation), 3.1, 10.0
    )
    ph_out_a1 = clip_and_round(
        np.random.normal(7.0, 0.3, n_turb_violation), 6.5, 8.5
    )

    # pH_Out di luar 6.5-8.5 (pelanggaran pH)
    turb_out_a2 = clip_and_round(
        np.random.normal(2.5, 0.8, n_ph_violation), 1.5, 5.0
    )
    # Campuran pH terlalu rendah dan terlalu tinggi
    n_low_ph  = n_ph_violation // 2
    n_high_ph = n_ph_violation - n_low_ph
    ph_out_low  = clip_and_round(np.random.normal(6.0, 0.3, n_low_ph), 5.0, 6.49)
    ph_out_high = clip_and_round(np.random.normal(9.0, 0.3, n_high_ph), 8.51, 9.5)
    ph_out_a2 = np.concatenate([ph_out_low, ph_out_high])

    turbidity_out = np.concatenate([turb_out_a1, turb_out_a2])
    ph_out        = np.concatenate([ph_out_a1, ph_out_a2])

    rejection_rate = np.random.uniform(0.55, 0.78, n_a)
    tds_out = clip_and_round(
        tds_in * (1 - rejection_rate) + np.random.normal(0, 5, n_a),
        30.0, 250.0, 1
    )
    temp_out = clip_and_round(temp_in + np.random.normal(0, 0.8, n_a), 24, 35, 1)

    df_a = pd.DataFrame({
        'Turbidity_In': turbidity_in,
        'pH_In': ph_in,
        'TDS_In': tds_in,
        'Temp_In': temp_in,
        'Turbidity_Out': turbidity_out,
        'pH_Out': ph_out,
        'TDS_Out': tds_out,
        'Temp_Out': temp_out,
        'Label': np.full(n_a, 2, dtype=int)
    })
    frames.append(df_a)

    # ---- Skenario B: Fouling Parah + Pelanggaran ----
    n_b = n_severe_fouling

    turbidity_in = clip_and_round(np.random.normal(15, 5, n_b), 5, 35)
    ph_in        = clip_and_round(np.random.normal(7.0, 0.5, n_b), 5.5, 9.0)
    tds_in       = clip_and_round(np.random.normal(400, 80, n_b), 200, 700, 1)
    temp_in      = clip_and_round(np.random.normal(29, 2.0, n_b), 25, 34, 1)

    # Rejection Rate sangat rendah → membran rusak parah
    rejection_rate = np.random.uniform(0.40, 0.65, n_b)

    # Turbidity tinggi + pH bisa keluar range
    turbidity_out = clip_and_round(np.random.normal(5.0, 2.0, n_b), 3.1, 12.0)
    ph_out = clip_and_round(np.random.normal(7.0, 0.8, n_b), 5.0, 9.5)

    tds_out = clip_and_round(
        tds_in * (1 - rejection_rate) + np.random.normal(0, 8, n_b),
        80.0, 400.0, 1
    )
    temp_out = clip_and_round(temp_in + np.random.normal(0, 1.0, n_b), 24, 35, 1)

    df_b = pd.DataFrame({
        'Turbidity_In': turbidity_in,
        'pH_In': ph_in,
        'TDS_In': tds_in,
        'Temp_In': temp_in,
        'Turbidity_Out': turbidity_out,
        'pH_Out': ph_out,
        'TDS_Out': tds_out,
        'Temp_Out': temp_out,
        'Label': np.full(n_b, 2, dtype=int)
    })
    frames.append(df_b)

    return pd.concat(frames, ignore_index=True)


# ============================================================================
# VALIDASI POST-GENERATION
# ============================================================================

def validate_labels(df: pd.DataFrame) -> pd.DataFrame:
    """
    Validasi dan koreksi label berdasarkan aturan PERMENKES 2023.

    Rules (diterapkan SETELAH generasi, sebagai safety net):
        1. Jika pH_Out < 6.5 atau pH_Out > 8.5 → Label = 2 (Bahaya)
        2. Jika Turbidity_Out > 3.0 → Label = 2 (Bahaya)
        3. Jika Label=1 tapi tidak ada pelanggaran rule DAN rejection rate
           terlihat normal → koreksi ke Label=0

    Ini memastikan KONSISTENSI antara data dan label.
    """
    df = df.copy()

    # Rule 1: pH di luar rentang → Bahaya
    mask_ph = (df['pH_Out'] < 6.5) | (df['pH_Out'] > 8.5)

    # Rule 2: Turbidity melebihi batas → Bahaya
    mask_turb = df['Turbidity_Out'] > 3.0

    # Terapkan rule-based override
    df.loc[mask_ph | mask_turb, 'Label'] = 2

    # Pastikan kelas 0 dan 1 TIDAK melanggar rule-based
    # (safety net untuk menghindari data inkonsisten)
    mask_normal_warning = df['Label'].isin([0, 1])
    mask_violation = mask_ph | mask_turb
    conflict = mask_normal_warning & mask_violation

    if conflict.sum() > 0:
        print(f"  [VALIDASI] Koreksi {conflict.sum()} sampel "
              f"Normal/Warning → Bahaya (pelanggaran rule-based)")
        df.loc[conflict, 'Label'] = 2

    return df


def compute_rejection_rate(df: pd.DataFrame) -> pd.Series:
    """Hitung Rejection Rate sebagai kolom tambahan untuk analisis."""
    return np.round((df['TDS_In'] - df['TDS_Out']) / df['TDS_In'] * 100, 2)


# ============================================================================
# MAIN: EKSEKUSI GENERATOR
# ============================================================================

def main():
    print("=" * 70)
    print("  GENERATOR DATASET SINTETIS - SISTEM DETEKSI FOULING MEMBRAN RO")
    print("=" * 70)
    print()

    # --- Step 1: Generate data per kelas ---
    print("[1/5] Generating data Kelas 0 (Normal)...")
    df_normal = generate_normal(N_NORMAL)
    print(f"      [OK] {len(df_normal)} sampel dihasilkan")

    print("[2/5] Generating data Kelas 1 (Peringatan/Fouling)...")
    df_warning = generate_warning(N_WARNING)
    print(f"      [OK] {len(df_warning)} sampel dihasilkan")

    print("[3/5] Generating data Kelas 2 (Bahaya/Pelanggaran Mutu)...")
    df_danger = generate_danger(N_DANGER)
    print(f"      [OK] {len(df_danger)} sampel dihasilkan")

    # --- Step 2: Gabungkan dan acak ---
    print("[4/5] Menggabungkan dan mengacak dataset...")
    df = pd.concat([df_normal, df_warning, df_danger], ignore_index=True)
    df = df.sample(frac=1, random_state=SEED).reset_index(drop=True)

    # Tambahkan timestamp
    df.insert(0, 'Timestamp', generate_timestamps(len(df)))

    # --- Step 3: Validasi konsistensi label ---
    print("[5/5] Validasi konsistensi label dengan rule-based PERMENKES...")
    df = validate_labels(df)

    # Tambahkan Rejection Rate sebagai kolom informasi
    df['Rejection_Rate'] = compute_rejection_rate(df)

    # --- Step 4: Simpan ke CSV ---
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    df.to_csv(OUTPUT_FILE, index=False)
    print(f"\n[OK] Dataset berhasil disimpan ke: {OUTPUT_FILE}")

    # --- Step 5: Laporan statistik ---
    print("\n" + "=" * 70)
    print("  LAPORAN STATISTIK DATASET")
    print("=" * 70)

    print(f"\n[INFO] Total Sampel: {len(df)}")
    print(f"\n[INFO] Distribusi Kelas:")
    class_names = {0: "Normal", 1: "Peringatan (Fouling)", 2: "Bahaya (Pelanggaran)"}
    for label_val in sorted(df['Label'].unique()):
        count = (df['Label'] == label_val).sum()
        pct = count / len(df) * 100
        print(f"   Kelas {label_val} ({class_names.get(label_val, '?')}): "
              f"{count:,} sampel ({pct:.1f}%)")

    print(f"\n[INFO] Statistik Deskriptif per Parameter:")
    feature_cols = ['Turbidity_In', 'pH_In', 'TDS_In', 'Temp_In',
                    'Turbidity_Out', 'pH_Out', 'TDS_Out', 'Temp_Out',
                    'Rejection_Rate']
    print(df[feature_cols].describe().round(2).to_string())

    print(f"\n[INFO] Statistik per Kelas (Mean):")
    for label_val in sorted(df['Label'].unique()):
        subset = df[df['Label'] == label_val]
        print(f"\n   --- Kelas {label_val} ({class_names.get(label_val, '?')}) ---")
        print(f"   Turbidity_In:  {subset['Turbidity_In'].mean():.2f} NTU")
        print(f"   pH_In:         {subset['pH_In'].mean():.2f}")
        print(f"   TDS_In:        {subset['TDS_In'].mean():.1f} ppm")
        print(f"   Temp_In:       {subset['Temp_In'].mean():.1f} °C")
        print(f"   Turbidity_Out: {subset['Turbidity_Out'].mean():.2f} NTU")
        print(f"   pH_Out:        {subset['pH_Out'].mean():.2f}")
        print(f"   TDS_Out:       {subset['TDS_Out'].mean():.1f} ppm")
        print(f"   Temp_Out:      {subset['Temp_Out'].mean():.1f} °C")
        print(f"   Rejection Rate:{subset['Rejection_Rate'].mean():.1f} %")

    # --- Validasi rule-based crosscheck ---
    print("\n" + "=" * 70)
    print("  VALIDASI RULE-BASED CROSSCHECK")
    print("=" * 70)

    # Cek: Semua data kelas 0 & 1 harus memenuhi rule PERMENKES
    for lbl in [0, 1]:
        subset = df[df['Label'] == lbl]
        ph_violation = ((subset['pH_Out'] < 6.5) | (subset['pH_Out'] > 8.5)).sum()
        turb_violation = (subset['Turbidity_Out'] > 3.0).sum()
        print(f"\n   Kelas {lbl} ({class_names[lbl]}):")
        print(f"   - Pelanggaran pH_Out:        {ph_violation} "
              f"{'[LULUS]' if ph_violation == 0 else '[GAGAL]'}")
        print(f"   - Pelanggaran Turbidity_Out: {turb_violation} "
              f"{'[LULUS]' if turb_violation == 0 else '[GAGAL]'}")

    # Cek: Data kelas 2 harus ada pelanggaran rule atau RR sangat rendah
    subset_danger = df[df['Label'] == 2]
    has_rule_violation = (
        (subset_danger['pH_Out'] < 6.5) |
        (subset_danger['pH_Out'] > 8.5) |
        (subset_danger['Turbidity_Out'] > 3.0)
    ).sum()
    print(f"\n   Kelas 2 ({class_names[2]}):")
    print(f"   - Sampel dengan pelanggaran rule: {has_rule_violation}/{len(subset_danger)}")
    print(f"   - Rejection Rate rata-rata:       {subset_danger['Rejection_Rate'].mean():.1f}%")

    # Preview data
    print("\n" + "=" * 70)
    print("  PREVIEW DATA (5 SAMPEL PERTAMA)")
    print("=" * 70)
    print(df.head().to_string())

    print(f"\n[SELESAI] Tahap 1 selesai! File tersimpan di: {OUTPUT_FILE}")
    print(f"   Shape: {df.shape}")
    print(f"   Kolom: {list(df.columns)}")

    return df


if __name__ == "__main__":
    df = main()
