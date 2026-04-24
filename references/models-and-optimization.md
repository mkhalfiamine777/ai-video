# دليل النماذج والتحسين — AI Video Generator

## مقارنة شاملة لنماذج توليد الفيديو (2025-2026)

### النماذج المفتوحة المصدر

| النموذج | الحجم | VRAM المطلوبة | الجودة | الترخيص |
|---|---|---|---|---|
| HunyuanVideo | 13B | 16GB+ | ⭐⭐⭐⭐⭐ | Apache 2.0 |
| Wan 2.1 | 14B | 10–12GB | ⭐⭐⭐⭐⭐ | Apache 2.0 |
| CogVideoX-5B | 5B | 6–8GB | ⭐⭐⭐⭐ | Apache 2.0 |
| LTX-Video | 2B | 4–6GB | ⭐⭐⭐ | Apache 2.0 |
| Mochi 1 | 10B | 12GB+ | ⭐⭐⭐⭐ | Apache 2.0 |
| AnimateDiff v3 | 1.5B | 4GB | ⭐⭐⭐ | OpenRAIL |

---

## تحميل النماذج من HuggingFace

```python
from huggingface_hub import snapshot_download

# LTX-Video (موصى به لـ 4GB VRAM)
snapshot_download(
    repo_id="Lightricks/LTX-Video",
    local_dir="models/ltx-video",
    ignore_patterns=["*.msgpack", "*.h5"]
)

# CogVideoX-5B
snapshot_download(
    repo_id="THUDM/CogVideoX-5b",
    local_dir="models/cogvideox-5b",
    ignore_patterns=["*.msgpack"]
)
```

---

## تحسين VRAM لـ GTX 1050 Ti (4GB)

### INT8 Quantization لـ CogVideoX
```python
from diffusers import CogVideoXPipeline
import torch

pipe = CogVideoXPipeline.from_pretrained(
    "THUDM/CogVideoX-5b",
    torch_dtype=torch.float16,
)
# تفعيل كل تقنيات توفير VRAM
pipe.enable_model_cpu_offload()
pipe.enable_vae_slicing()
pipe.enable_vae_tiling()
pipe.vae.enable_slicing()
```

### استخدام xFormers
```python
pipe.enable_xformers_memory_efficient_attention()
```

---

## إعدادات FFmpeg الموصى بها

### H.265 NVENC (أفضل جودة + ضغط)
```bash
ffmpeg -i input.mp4 \
  -vf scale=3840:2160:flags=lanczos \
  -c:v hevc_nvenc \
  -preset p7 \
  -rc vbr \
  -cq 19 \
  -b:v 20M \
  -maxrate 40M \
  -bufsize 80M \
  -pix_fmt yuv420p10le \
  -color_primaries bt2020 \
  -color_trc smpte2084 \
  -colorspace bt2020nc \
  -movflags +faststart \
  output_4k_hdr.mp4
```

### AV1 (جيل جديد — أفضل ضغط)
```bash
ffmpeg -i input.mp4 \
  -c:v av1_nvenc \
  -preset p7 \
  -cq 24 \
  -b:v 8M \
  output_av1.mp4
```

---

## Real-ESRGAN — نماذج الرفع

| النموذج | المعامل | الاستخدام الأمثل |
|---|---|---|
| RealESRGAN_x4plus | x4 | صور عامة، مشاهد طبيعية |
| RealESRGAN_x4plus_anime | x4 | رسوم متحركة، أنيمي |
| RealESRNet_x4plus | x4 | أسرع، جودة أقل قليلاً |
| RealESRGAN_x2plus | x2 | من 2K إلى 4K |

---

## قراءة حرارة GPU في الوقت الحقيقي

```python
import pynvml
import threading

def monitor_gpu(interval=5):
    pynvml.nvmlInit()
    handle = pynvml.nvmlDeviceGetHandleByIndex(0)
    while True:
        temp = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)
        util = pynvml.nvmlDeviceGetUtilizationRates(handle)
        mem  = pynvml.nvmlDeviceGetMemoryInfo(handle)
        print(f"GPU: {temp}°C | استخدام: {util.gpu}% | VRAM: {mem.used//1e6:.0f}/{mem.total//1e6:.0f}MB")
        
        if temp > 90:
            print("[WARNING] حرارة مرتفعة جداً! يُنصح بإيقاف الجلسة الحالية.")
        
        import time; time.sleep(interval)

# تشغيل في الخلفية
t = threading.Thread(target=monitor_gpu, daemon=True)
t.start()
```