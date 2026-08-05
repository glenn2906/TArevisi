import sys
import mysql.connector

print("1. Module imported ok", flush=True)
try:
    print("2. Connecting with use_pure=True...", flush=True)
    conn = mysql.connector.connect(host="127.0.0.1", port=3306, user="root", password="", use_pure=True)
    print("3. Connected SUCCESSFULLY using pure Python driver!", flush=True)
    conn.close()
except Exception as e:
    print(f"4. Connection error caught: {e}", flush=True)
