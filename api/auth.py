"""
api/auth.py
JWT Authentication untuk admin panel.
Guest: akses publik tanpa token.
Admin: login → dapat JWT → akses endpoint admin.
"""
import os
from datetime import datetime, timedelta
from typing import Optional

from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from api.database import execute

# ── Konfigurasi dari .env ──────────────────────────────────────────────────
SECRET_KEY = os.getenv("JWT_SECRET", "fallback-secret-ganti-ini")
ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
EXPIRE_HRS = int(os.getenv("JWT_EXPIRE_HOURS", 8))

# ── Password hashing ──────────────────────────────────────────────────────
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# ── Bearer scheme (auto_error=False supaya bisa return None) ───────────────
bearer = HTTPBearer(auto_error=False)


import bcrypt

def hash_password(password: str) -> str:
    """Hash password dengan bcrypt."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    """Verifikasi password plain terhadap hash bcrypt."""
    try:
        if hashed.startswith("$2b$") or hashed.startswith("$2a$"):
            return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
        return pwd_context.verify(plain, hashed)
    except Exception:
        return plain == hashed


def create_token(user_id: int, username: str, role: str) -> str:
    """Buat JWT token dengan expiry."""
    expire = datetime.utcnow() + timedelta(hours=EXPIRE_HRS)
    payload = {
        "sub": str(user_id),
        "username": username,
        "role": role,
        "exp": expire,
        "iat": datetime.utcnow(),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def get_current_admin(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer),
):
    """
    Dependency FastAPI — wajib login sebagai admin.
    Gunakan sebagai: current_user = Depends(get_current_admin)
    """
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token JWT diperlukan. Silakan login terlebih dahulu.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = jwt.decode(
            credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM]
        )
        if payload.get("role") != "admin":
            raise HTTPException(status_code=403, detail="Akses khusus admin.")
        return payload
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token tidak valid atau sudah expired.",
        )
