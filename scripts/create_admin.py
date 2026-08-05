"""
Jalankan sekali untuk membuat akun admin pertama.
Contoh: python scripts/create_admin.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from dotenv import load_dotenv

load_dotenv()

from api.auth import hash_password
from api.database import execute

USERNAME = "admin"       # Ganti jika perlu
PASSWORD = "admin123"    # GANTI dengan password yang aman

hashed = hash_password(PASSWORD)
try:
    execute(
        "INSERT INTO users (username, password_hash, role) VALUES (%s, %s, 'admin')",
        (USERNAME, hashed),
    )
    print(f"✅ Admin '{USERNAME}' berhasil dibuat.")
    print(f"   Login di: http://localhost:5173/login")
except Exception as e:
    print(f"❌ Gagal: {e}")
