FROM python:3.10-slim

WORKDIR /app

# Install system dependencies yang dibutuhkan TensorFlow/Keras
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies lebih dulu (agar Docker cache efisien)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code
COPY api/ api/
COPY model/ model/
COPY data/ data/

# Buat folder yang diperlukan jika belum ada
RUN mkdir -p data/processed

# Hugging Face Spaces menggunakan port 7860
EXPOSE 7860

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "7860", "--workers", "1"]
