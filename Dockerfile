# Dockerfile لـ Railway
FROM nvidia/cuda:12.1.0-base-ubuntu22.04

# تثبيت متطلبات النظام
RUN apt-get update && apt-get install -y \
    python3-pip \
    python3-dev \
    git \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# تثبيت PyTorch أولاً لضمان دعم CUDA
RUN pip3 install --no-cache-dir torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121

# تثبيت متطلبات الـ backend (المصدر الوحيد للحقيقة)
COPY backend/requirements.txt .
RUN pip3 install --no-cache-dir -r requirements.txt

# نسخ كود المشروع
COPY . .

# لا نحتاج لنسخ الموديلات الضخمة محلياً، سيعتمد السيرفر على التحميل السحابي
ENV HF_HUB_ENABLE_HF_TRANSFER=1
ENV VRAM_PROFILE=balanced

# المنفذ الخاص بـ Hugging Face
EXPOSE 7860

# تشغيل السيرفر على منفذ 7860
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "7860"]
