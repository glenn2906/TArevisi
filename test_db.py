import mysql.connector

try:
    print("Testing connection to 127.0.0.1:3306...")
    conn = mysql.connector.connect(host="127.0.0.1", port=3306, user="root", password="")
    print("✅ MySQL Connection SUCCESSFUL!")
    conn.close()
except Exception as e:
    print(f"❌ MySQL Connection FAILED: {e}")
