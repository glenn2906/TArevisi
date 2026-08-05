-- ================================================================
-- Smart Water EWS — Database Schema (True OLAP Star Schema & Dual Node)
-- Import via phpMyAdmin / setup_db.py
-- ================================================================

CREATE DATABASE IF NOT EXISTS smartwater_ews
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE smartwater_ews;

-- ================================================================
-- TABEL AUTH & METADATA
-- ================================================================

CREATE TABLE IF NOT EXISTS users (
  id            INT AUTO_INCREMENT PRIMARY KEY,
  username      VARCHAR(50) UNIQUE NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  role          ENUM('admin') DEFAULT 'admin',
  last_login    TIMESTAMP NULL,
  created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS access_logs (
  id          BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id     INT NULL,
  username    VARCHAR(50),
  action      VARCHAR(100),
  endpoint    VARCHAR(200),
  ip_address  VARCHAR(45),
  status_code INT,
  created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ================================================================
-- TABEL OLTP (Operasional Real-Time & Node Status Tracking)
-- ================================================================

-- Tracker status kesehatan tiap Node Sensor (Inlet & Outlet)
CREATE TABLE IF NOT EXISTS nodes (
  node_id     VARCHAR(50) PRIMARY KEY, -- 'node1' / 'node2'
  node_name   VARCHAR(100) NOT NULL,    -- 'Node Sensor 1 (Inlet)' / 'Node Sensor 2 (Outlet)'
  topic       VARCHAR(150) NOT NULL,    -- 'aquaguard/sensor/node1' / 'aquaguard/sensor/node2'
  node_type   ENUM('INLET', 'OUTLET') NOT NULL,
  last_seen   TIMESTAMP NULL,
  status      ENUM('ONLINE', 'OFFLINE', 'TIMEOUT') DEFAULT 'OFFLINE',
  created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Setiap prediksi yang masuk (dari MQTT Node 1/2 atau input manual) disimpan di sini
CREATE TABLE IF NOT EXISTS sensor_readings (
  id               BIGINT AUTO_INCREMENT PRIMARY KEY,
  source           ENUM('mqtt', 'manual') DEFAULT 'mqtt',
  last_node_id     VARCHAR(50) DEFAULT 'node1',

  -- Data Inlet (Node 1 / Pre-Filtration)
  turbidity_in     FLOAT NOT NULL,
  ph_in            FLOAT NOT NULL,
  tds_in           FLOAT NOT NULL,
  temp_in          FLOAT NOT NULL,

  -- Data Outlet (Node 2 / Post-Filtration)
  turbidity_out    FLOAT NOT NULL,
  ph_out           FLOAT NOT NULL,
  tds_out          FLOAT NOT NULL,
  temp_out         FLOAT NOT NULL,

  -- Parameter kimia & biologi
  mangan           FLOAT DEFAULT 0,
  besi             FLOAT DEFAULT 0,
  nitrat           FLOAT DEFAULT 0,
  ecoli            FLOAT DEFAULT 0,
  coliform         FLOAT DEFAULT 0,

  -- Hasil prediksi CNN + Rule-Based
  status_code      TINYINT NOT NULL,       -- 0=Layak, 1=Peringatan, 2=Tidak Layak
  status_name      VARCHAR(50),
  confidence       FLOAT,                   -- kepercayaan CNN (0.0–1.0)
  method           VARCHAR(30),             -- RULE_BASED / CNN / BUFFER_INSUFFICIENT
  rejection_rate   FLOAT,                   -- % rejection rate membran RO
  fuzzy_score      FLOAT NULL,             -- skor dari Fuzzy Logic (0–100)
  pesan_diagnosa   TEXT,                    -- pesan diagnosa tekstual

  -- Metadata
  server_timestamp DOUBLE,                  -- _server_ts dari MQTT payload
  created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

  INDEX idx_status_created (status_code, created_at),
  INDEX idx_source_created (source, created_at),
  INDEX idx_created (created_at)
);

-- Log individual telemetry per Node Sensor (Node 1 & Node 2 terpisah)
CREATE TABLE IF NOT EXISTS node_readings (
  id           BIGINT AUTO_INCREMENT PRIMARY KEY,
  node_id      VARCHAR(50) NOT NULL, -- 'node1' / 'node2'
  turbidity    FLOAT NOT NULL,
  ph           FLOAT NOT NULL,
  tds          FLOAT NOT NULL,
  temp         FLOAT NOT NULL,
  mangan       FLOAT DEFAULT 0,
  besi         FLOAT DEFAULT 0,
  nitrat       FLOAT DEFAULT 0,
  ecoli        FLOAT DEFAULT 0,
  coliform     FLOAT DEFAULT 0,
  created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_node_created (node_id, created_at),
  FOREIGN KEY (node_id) REFERENCES nodes(node_id) ON DELETE CASCADE
);


-- ================================================================
-- TABEL TRUE OLAP DATA WAREHOUSE (Star Schema)
-- ================================================================

-- 1. Dimensi Node Sensor
CREATE TABLE IF NOT EXISTS dim_node (
  node_sk        INT AUTO_INCREMENT PRIMARY KEY,
  node_id        VARCHAR(50) UNIQUE NOT NULL,
  node_name      VARCHAR(100) NOT NULL,
  node_type      ENUM('INLET', 'OUTLET') NOT NULL,
  topic          VARCHAR(150) NOT NULL,
  location_desc  VARCHAR(255)
);

-- 2. Dimensi Waktu
CREATE TABLE IF NOT EXISTS dim_time (
  time_id       INT AUTO_INCREMENT PRIMARY KEY,
  full_datetime DATETIME UNIQUE NOT NULL,
  hour_of_day   TINYINT,
  day_of_month  TINYINT,
  day_name      VARCHAR(15),
  week_of_year  TINYINT,
  month_num     TINYINT,
  month_name    VARCHAR(15),
  quarter       TINYINT,
  year_num      SMALLINT,
  is_weekend    BOOLEAN
);

-- 3. Dimensi Standar Kualitas Air
CREATE TABLE IF NOT EXISTS dim_water_quality (
  quality_sk         INT AUTO_INCREMENT PRIMARY KEY,
  status_code        TINYINT UNIQUE NOT NULL,
  status_name        VARCHAR(50) NOT NULL,
  severity_level     ENUM('NORMAL', 'WARNING', 'DANGER') NOT NULL,
  permenkes_standard VARCHAR(255)
);

-- 4. Tabel Fakta Agregasi Per Jam Gabungan Sistem (Star Schema Fact)
CREATE TABLE IF NOT EXISTS fact_hourly_summary (
  fact_id               BIGINT AUTO_INCREMENT PRIMARY KEY,
  time_id               INT NOT NULL,

  -- Agregasi inlet (Node 1)
  avg_turbidity_in      FLOAT,
  avg_ph_in             FLOAT,
  avg_tds_in            FLOAT,
  avg_temp_in           FLOAT,

  -- Agregasi outlet (Node 2)
  avg_turbidity_out     FLOAT,
  min_turbidity_out     FLOAT,
  max_turbidity_out     FLOAT,
  avg_ph_out            FLOAT,
  min_ph_out            FLOAT,
  max_ph_out            FLOAT,
  avg_tds_out           FLOAT,
  avg_temp_out          FLOAT,

  -- Efektivitas filtrasi
  avg_rejection_rate    FLOAT,
  tds_reduction_pct     FLOAT,
  turbidity_reduction_pct FLOAT,

  -- Distribusi status
  count_layak           INT DEFAULT 0,
  count_peringatan      INT DEFAULT 0,
  count_tidak_layak     INT DEFAULT 0,
  total_readings        INT DEFAULT 0,

  -- Rata-rata fuzzy score & confidence
  avg_fuzzy_score       FLOAT NULL,
  avg_confidence        FLOAT,

  created_at            TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

  FOREIGN KEY (time_id) REFERENCES dim_time(time_id) ON DELETE CASCADE,
  INDEX idx_fact_time (time_id)
);

-- 5. Tabel Fakta Agregasi Per Jam Per Node (Granular Node Fact Table)
CREATE TABLE IF NOT EXISTS fact_hourly_node_summary (
  fact_node_id     BIGINT AUTO_INCREMENT PRIMARY KEY,
  time_id          INT NOT NULL,
  node_sk          INT NOT NULL,

  avg_turbidity    FLOAT,
  min_turbidity    FLOAT,
  max_turbidity    FLOAT,
  avg_ph           FLOAT,
  min_ph           FLOAT,
  max_ph           FLOAT,
  avg_tds          FLOAT,
  min_tds          FLOAT,
  max_tds          FLOAT,
  avg_temp         FLOAT,
  total_readings   INT DEFAULT 0,

  created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

  FOREIGN KEY (time_id) REFERENCES dim_time(time_id) ON DELETE CASCADE,
  FOREIGN KEY (node_sk) REFERENCES dim_node(node_sk) ON DELETE CASCADE,
  UNIQUE KEY uk_time_node (time_id, node_sk)
);


-- ================================================================
-- TABEL LOG PERFORMANSA QUERY
-- ================================================================

CREATE TABLE IF NOT EXISTS performance_logs (
  id           BIGINT AUTO_INCREMENT PRIMARY KEY,
  metric_type  VARCHAR(30),     -- 'oltp_query' atau 'olap_query'
  query_label  VARCHAR(100),
  duration_ms  FLOAT,
  row_count    INT NULL,
  created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_perf (metric_type, created_at)
);
