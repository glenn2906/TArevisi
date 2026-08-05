"""
scripts/setup_db.py
Inisialisasi database MySQL + schema + akun admin
"""
import os
import sys
import mysql.connector
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def setup():
    host = os.getenv("DB_HOST", "localhost")
    port = int(os.getenv("DB_PORT", 3306))
    user = os.getenv("DB_USER", "root")
    password = os.getenv("DB_PASSWORD", "")
    db_name = os.getenv("DB_NAME", "smartwater_ews")

    print(f"1. Connecting to MySQL server {host}:{port} as {user}...", flush=True)
    conn = mysql.connector.connect(
        host=host, port=port, user=user, password=password, autocommit=True, use_pure=True
    )
    cursor = conn.cursor()

    schema_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), "database", "schema.sql")
    print(f"2. Reading schema from {schema_file}...", flush=True)
    with open(schema_file, encoding="utf-8") as f:
        sql_content = f.read()

    statements = [s.strip() for s in sql_content.split(";") if s.strip()]
    for stmt in statements:
        lines = [line for line in stmt.splitlines() if line.strip() and not line.strip().startswith("--")]
        clean_stmt = "\n".join(lines).strip()
        if not clean_stmt:
            continue
        try:
            cursor.execute(clean_stmt)
        except Exception as err:
            print(f"Statement notice: {err}", flush=True)

    print("[OK] Database & Schema successfully created!", flush=True)
    cursor.close()
    conn.close()

    print(f"3. Connecting to database '{db_name}' to setup admin user...", flush=True)
    conn = mysql.connector.connect(
        host=host, port=port, user=user, password=password, database=db_name, autocommit=True, use_pure=True
    )
    cursor = conn.cursor(dictionary=True)

    username = "admin"
    raw_password = "smartwater2025"
    hashed = hash_password(raw_password)

    cursor.execute("SELECT id FROM users WHERE username = %s", (username,))
    row = cursor.fetchone()
    if not row:
        cursor.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (%s, %s, 'admin')",
            (username, hashed)
        )
        print(f"[OK] Admin user '{username}' created successfully!", flush=True)
    else:
        cursor.execute(
            "UPDATE users SET password_hash = %s WHERE username = %s",
            (hashed, username)
        )
        print(f"[INFO] Admin user '{username}' password updated.", flush=True)

    # 4. Populate dim_node
    nodes_data = [
        ('node1', 'Node Sensor 1 (Inlet)', 'INLET', 'aquaguard/sensor/node1', 'Sensors Pre-Filtration (Air Baku)'),
        ('node2', 'Node Sensor 2 (Outlet)', 'OUTLET', 'aquaguard/sensor/node2', 'Sensors Post-Filtration (Air Bersih RO)')
    ]
    for n_id, n_name, n_type, topic, loc in nodes_data:
        cursor.execute(
            "INSERT INTO dim_node (node_id, node_name, node_type, topic, location_desc) VALUES (%s, %s, %s, %s, %s) ON DUPLICATE KEY UPDATE node_name=%s, topic=%s",
            (n_id, n_name, n_type, topic, loc, n_name, topic)
        )
        cursor.execute(
            "INSERT INTO nodes (node_id, node_name, topic, node_type, status) VALUES (%s, %s, %s, %s, 'OFFLINE') ON DUPLICATE KEY UPDATE node_name=%s, topic=%s",
            (n_id, n_name, topic, n_type, n_name, topic)
        )
    print("[OK] Dimensions 'dim_node' & 'nodes' populated!", flush=True)

    # 5. Populate dim_water_quality
    qualities = [
        (0, 'Layak Minum (Normal)', 'NORMAL', 'Bebas kontaminasi, sesuai Permenkes No. 2 Tahun 2023'),
        (1, 'Air Bersih (Peringatan)', 'WARNING', 'Mendekati ambang batas, perhatikan filter RO'),
        (2, 'Tidak Layak Minum (Bahaya)', 'DANGER', 'Melebihi batas Permenkes No. 2 Tahun 2023 / Veto Mutlak')
    ]
    for code, name, sev, std in qualities:
        cursor.execute(
            "INSERT INTO dim_water_quality (status_code, status_name, severity_level, permenkes_standard) VALUES (%s, %s, %s, %s) ON DUPLICATE KEY UPDATE status_name=%s, severity_level=%s",
            (code, name, sev, std, name, sev)
        )
    print("[OK] Dimension 'dim_water_quality' populated!", flush=True)

    cursor.close()
    conn.close()
    print("\n--- DATABASE SETUP COMPLETE ---", flush=True)


if __name__ == "__main__":
    setup()
