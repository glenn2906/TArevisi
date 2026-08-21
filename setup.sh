#!/bin/bash
# =============================================================================
# AquaGuard EWS — Auto Setup Script untuk Ubuntu VPS (IDCloudHost)
# Jalankan sebagai root: bash setup.sh
# =============================================================================

set -e  # Exit jika ada error

echo "=============================================="
echo " AquaGuard EWS - VPS Setup Script"
echo " Ubuntu 22.04 LTS"
echo "=============================================="

# --- 1. Update sistem ---
echo "[1/8] Update sistem..."
apt-get update -y && apt-get upgrade -y

# --- 2. Install dependencies ---
echo "[2/8] Install dependensi..."
apt-get install -y \
    git curl wget unzip \
    python3 python3-pip python3-venv \
    nginx certbot python3-certbot-nginx \
    mysql-client \
    supervisor

# --- 3. Clone repo dari GitHub ---
echo "[3/8] Clone repository..."
cd /opt
if [ -d "TArevisi" ]; then
    cd TArevisi && git pull origin main
else
    git clone https://github.com/glenn2906/TArevisi.git
    cd TArevisi
fi

# --- 4. Setup Python virtual environment ---
echo "[4/8] Setup Python environment..."
python3 -m venv .venv
source .venv/bin/activate

# Install tensorflow-cpu (lebih ringan)
pip install --upgrade pip
pip install -r requirements.txt

# --- 5. Buat file .env ---
echo "[5/8] Setup environment variables..."
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo ""
    echo "⚠️  PENTING: Edit file /opt/TArevisi/.env dengan kredensial asli!"
    echo "    Jalankan: nano /opt/TArevisi/.env"
    echo ""
fi

# --- 6. Setup Supervisor (agar backend auto-restart) ---
echo "[6/8] Setup Supervisor..."
cat > /etc/supervisor/conf.d/aquaguard.conf << 'EOF'
[program:aquaguard-backend]
command=/opt/TArevisi/.venv/bin/uvicorn api.main:app --host 0.0.0.0 --port 8000 --workers 1
directory=/opt/TArevisi
user=root
autostart=true
autorestart=true
stderr_logfile=/var/log/aquaguard-backend.err.log
stdout_logfile=/var/log/aquaguard-backend.out.log
environment=HOME="/root",USER="root"
EOF

supervisorctl reread
supervisorctl update

# --- 7. Setup Nginx sebagai reverse proxy ---
echo "[7/8] Setup Nginx reverse proxy..."
cat > /etc/nginx/sites-available/aquaguard << 'EOF'
server {
    listen 80;
    server_name _;

    # Backend API
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 86400;
    }
}
EOF

ln -sf /etc/nginx/sites-available/aquaguard /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl restart nginx
systemctl enable nginx

# --- 8. Start backend ---
echo "[8/8] Start backend service..."
supervisorctl start aquaguard-backend || true

echo ""
echo "=============================================="
echo " ✅ Setup Selesai!"
echo "=============================================="
echo ""
echo " Backend API berjalan di: http://$(hostname -I | awk '{print $1}'):80"
echo " Docs API: http://$(hostname -I | awk '{print $1}')/docs"
echo ""
echo " LANGKAH BERIKUTNYA:"
echo " 1. Edit .env: nano /opt/TArevisi/.env"
echo " 2. Restart backend: supervisorctl restart aquaguard-backend"
echo " 3. Cek status: supervisorctl status"
echo " 4. Lihat log: tail -f /var/log/aquaguard-backend.err.log"
echo ""
