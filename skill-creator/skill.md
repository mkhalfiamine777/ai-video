---
name: ai-video-exe
description: |
  Skill شامل لبناء تطبيق .EXE مستقل لتوليد الفيديو بالذكاء الاصطناعي بجودة 4K باستخدام أحدث نماذج Diffusion المفتوحة المصدر.
  يغطي كامل دورة التطوير: إعداد البيئة، دمج نماذج AI، pipeline الرفع إلى 4K، الترميز بـ FFmpeg+NVENC، بناء واجهة Electron، وتعبئة .exe نهائي.

  استخدم هذه الـ skill في أي من الحالات التالية:
  - المستخدم يريد بناء برنامج لتوليد فيديو بالذكاء الاصطناعي
  - أي سؤال عن Text-to-Video محلي أو AI video generation EXE
  - إعداد PyTorch + CUDA + Diffusers لمشاريع الفيديو
  - دمج Real-ESRGAN أو Video2x للرفع إلى 4K
  - بناء Electron app يتواصل مع Python backend
  - تعبئة مشروع Python + Electron كملف .exe واحد
  - أي ذكر لـ HunyuanVideo أو Wan 2.1 أو CogVideoX أو LTX-Video
  - المستخدم يسأل عن FFmpeg NVENC H.265 AV1 للفيديو عالي الجودة
compatibility:
  python: ">=3.10"
  cuda: ">=11.8"
  os: "Windows 10/11 (64-bit)"
  gpu: "NVIDIA (4GB+ VRAM موصى به)"
---

# AI Video Generator EXE — Skill شامل

## نظرة عامة على المشروع

تطبيق .EXE مستقل يعمل محلياً بالكامل لتوليد مقاطع فيديو بالذكاء الاصطناعي بجودة تصل إلى 4K.

**المعمارية الأساسية:**
```
[Electron UI] ←→ [FastAPI Local Server] ←→ [Python AI Engine]
                                              ├── Video Generation (Diffusion Models)
                                              ├── 4K Upscaling (Real-ESRGAN)
                                              └── Video Encoding (FFmpeg + NVENC)
```

---

## المرحلة 1 — إعداد البيئة

### 1.1 هيكل المشروع
```
ai-video-generator/
├── backend/
│   ├── main.py              # FastAPI server
│   ├── engine/
│   │   ├── generator.py     # Video generation pipeline
│   │   ├── upscaler.py      # 4K upscaling
│   │   └── encoder.py       # FFmpeg wrapper
│   ├── models/              # AI model weights (تُحمَّل أول مرة)
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── components/
│   │   └── api.js           # IPC مع FastAPI
│   ├── package.json
│   └── electron-main.js
├── build/
│   └── (ملفات التعبئة النهائية)
└── setup.bat                # تثبيت تلقائي
```

### 1.2 requirements.txt
```
torch==2.5.1+cu124
torchvision==0.20.1+cu124
torchaudio==2.5.1+cu124
--extra-index-url https://download.pytorch.org/whl/cu124

diffusers==0.31.0
transformers==4.46.0
accelerate==1.1.1
xformers==0.0.28.post3

fastapi==0.115.0
uvicorn==0.32.0
python-multipart==0.0.12

opencv-python==4.10.0.84
moviepy==2.1.1
ffmpeg-python==0.2.0
imageio[ffmpeg]==2.36.0

real-esrgan==0.3.0
basicsr==1.4.2

pynvml==12.0.0
psutil==6.1.0
Pillow==11.0.0
numpy==1.26.4
huggingface-hub==0.26.2
safetensors==0.4.5
```

### 1.3 setup.bat (تثبيت تلقائي على Windows)
```batch
@echo off
echo ===== AI Video Generator Setup =====
echo.

REM التحقق من Python
python --version >nul 2>&1
if errorlevel 1 (echo [ERROR] Python غير مثبت. حمّل Python 3.12 من python.org & pause & exit)

REM التحقق من CUDA
nvidia-smi >nul 2>&1
if errorlevel 1 (echo [WARNING] لم يُعثر على GPU NVIDIA. سيعمل التطبيق بالـ CPU لكن بشكل أبطأ.)

REM إنشاء بيئة افتراضية
python -m venv venv
call venv\Scripts\activate

REM تثبيت المكتبات
pip install -r backend\requirements.txt

REM تثبيت Node.js dependencies
cd frontend
npm install
cd ..

echo.
echo ===== التثبيت اكتمل =====
echo شغّل: start.bat
pause
```

---

## المرحلة 2 — محرك توليد الفيديو

### 2.1 اختيار النموذج حسب VRAM

| VRAM المتاحة | النموذج الموصى به | الجودة | السرعة |
|---|---|---|---|
| 4 GB | LTX-Video (quantized) | جيدة | سريع |
| 6–8 GB | CogVideoX-5B (INT8) | عالية | متوسط |
| 10–12 GB | Wan 2.1 (14B) | ممتازة | بطيء |
| 16 GB+ | HunyuanVideo (13B) | سينمائية | بطيء جداً |

**للجهاز الحالي (GTX 1050 Ti / 4GB):** استخدم LTX-Video أو CogVideoX-5B مع quantization.

### 2.2 generator.py — Pipeline التوليد
```python
import torch
from diffusers import LTXPipeline, CogVideoXPipeline
from diffusers.utils import export_to_video
import os
import pynvml

class VideoGenerator:
    def __init__(self, model_id: str = "Lightricks/LTX-Video", device: str = "auto"):
        self.device = self._detect_device() if device == "auto" else device
        self.model_id = model_id
        self.pipe = None
        
    def _detect_device(self) -> str:
        if torch.cuda.is_available():
            pynvml.nvmlInit()
            handle = pynvml.nvmlDeviceGetHandleByIndex(0)
            info = pynvml.nvmlDeviceGetMemoryInfo(handle)
            vram_gb = info.total / 1e9
            print(f"[GPU] {torch.cuda.get_device_name(0)} | VRAM: {vram_gb:.1f} GB")
            return "cuda"
        print("[WARNING] لا يوجد GPU. سيُستخدم CPU.")
        return "cpu"

    def load_model(self):
        print(f"[MODEL] جارٍ تحميل {self.model_id}...")
        
        if "LTX" in self.model_id:
            self.pipe = LTXPipeline.from_pretrained(
                self.model_id,
                torch_dtype=torch.float16 if self.device == "cuda" else torch.float32,
            )
        elif "CogVideo" in self.model_id:
            self.pipe = CogVideoXPipeline.from_pretrained(
                self.model_id,
                torch_dtype=torch.float16 if self.device == "cuda" else torch.float32,
            )
        
        self.pipe = self.pipe.to(self.device)
        
        # تحسين استخدام VRAM
        if self.device == "cuda":
            self.pipe.enable_model_cpu_offload()
            self.pipe.enable_vae_slicing()
        
        print("[MODEL] تم التحميل بنجاح.")

    def generate(
        self,
        prompt: str,
        negative_prompt: str = "low quality, blurry, distorted",
        num_frames: int = 49,
        width: int = 704,
        height: int = 480,
        num_inference_steps: int = 50,
        guidance_scale: float = 7.5,
        fps: int = 24,
        output_path: str = "output/raw_video.mp4",
        progress_callback=None,
    ) -> str:
        if self.pipe is None:
            self.load_model()

        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        def on_step(step, timestep, latents):
            if progress_callback:
                pct = int((step / num_inference_steps) * 80)  # 80% للتوليد
                progress_callback(pct, f"توليد الإطار... {step}/{num_inference_steps}")

        output = self.pipe(
            prompt=prompt,
            negative_prompt=negative_prompt,
            num_frames=num_frames,
            width=width,
            height=height,
            num_inference_steps=num_inference_steps,
            guidance_scale=guidance_scale,
            callback=on_step,
            callback_steps=1,
            generator=torch.Generator(device=self.device).manual_seed(42),
        )

        frames = output.frames[0]
        export_to_video(frames, output_path, fps=fps)
        print(f"[GEN] الفيديو الخام: {output_path}")
        return output_path
```

---

## المرحلة 3 — رفع الجودة إلى 4K

### 3.1 upscaler.py — Real-ESRGAN Pipeline
```python
import cv2
import numpy as np
from basicsr.archs.rrdbnet_arch import RRDBNet
from realesrgan import RealESRGANer
import subprocess
import os

class VideoUpscaler:
    """يرفع الفيديو من 720p/1080p إلى 2K/4K باستخدام Real-ESRGAN"""
    
    MODELS = {
        "x2": ("RealESRGAN_x2plus.pth", 2, "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.1/RealESRGAN_x2plus.pth"),
        "x4": ("RealESRGAN_x4plus.pth", 4, "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth"),
    }
    
    def __init__(self, scale: int = 4, model_dir: str = "models/esrgan"):
        self.scale = scale
        self.model_dir = model_dir
        self.upsampler = None
        
    def _load_upsampler(self):
        key = f"x{self.scale}"
        model_name, scale, url = self.MODELS[key]
        model_path = os.path.join(self.model_dir, model_name)
        
        # تحميل النموذج تلقائياً إن لم يوجد
        if not os.path.exists(model_path):
            os.makedirs(self.model_dir, exist_ok=True)
            print(f"[ESRGAN] جارٍ تحميل نموذج الرفع...")
            import urllib.request
            urllib.request.urlretrieve(url, model_path)
        
        model = RRDBNet(num_in_ch=3, num_out_ch=3, num_feat=64,
                        num_block=23, num_grow_ch=32, scale=scale)
        
        self.upsampler = RealESRGANer(
            scale=scale,
            model_path=model_path,
            model=model,
            tile=256,        # تجزئة للتعامل مع VRAM المحدودة
            tile_pad=10,
            pre_pad=0,
            half=True,       # fp16 لتوفير VRAM
        )
        print(f"[ESRGAN] نموذج x{scale} جاهز.")

    def upscale_video(
        self,
        input_path: str,
        output_path: str,
        progress_callback=None,
    ) -> str:
        if self.upsampler is None:
            self._load_upsampler()

        cap = cv2.VideoCapture(input_path)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = cap.get(cv2.CAP_PROP_FPS)
        
        # تحديد دقة المخرجات
        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) * self.scale
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) * self.scale
        print(f"[ESRGAN] الرفع إلى {w}x{h} ({total_frames} إطار)")
        
        temp_output = output_path.replace(".mp4", "_temp.mp4")
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(temp_output, fourcc, fps, (w, h))
        
        frame_idx = 0
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            # رفع الإطار
            upscaled, _ = self.upsampler.enhance(frame, outscale=self.scale)
            out.write(upscaled)
            
            frame_idx += 1
            if progress_callback:
                pct = 80 + int((frame_idx / total_frames) * 15)  # 80-95%
                progress_callback(pct, f"رفع الجودة... {frame_idx}/{total_frames}")
        
        cap.release()
        out.release()
        return temp_output
```

---

## المرحلة 4 — ترميز الفيديو النهائي

### 4.1 encoder.py — FFmpeg + NVENC
```python
import subprocess
import shutil
import os

class VideoEncoder:
    """ترميز الفيديو النهائي بأعلى جودة باستخدام NVENC أو CPU fallback"""
    
    PRESETS = {
        "4K_60fps":    {"resolution": "3840:2160", "fps": 60,  "bitrate": "35M", "codec": "hevc_nvenc"},
        "4K_30fps":    {"resolution": "3840:2160", "fps": 30,  "bitrate": "20M", "codec": "hevc_nvenc"},
        "2K_60fps":    {"resolution": "2560:1440", "fps": 60,  "bitrate": "16M", "codec": "hevc_nvenc"},
        "1080p_60fps": {"resolution": "1920:1080", "fps": 60,  "bitrate": "10M", "codec": "hevc_nvenc"},
        "1080p_30fps": {"resolution": "1920:1080", "fps": 30,  "bitrate": "6M",  "codec": "h264_nvenc"},
    }
    
    def __init__(self):
        self.has_nvenc = self._check_nvenc()
        
    def _check_nvenc(self) -> bool:
        result = subprocess.run(
            ["ffmpeg", "-encoders"], capture_output=True, text=True
        )
        return "hevc_nvenc" in result.stdout
    
    def encode(
        self,
        input_path: str,
        output_path: str,
        preset_name: str = "4K_30fps",
        audio_path: str = None,
        progress_callback=None,
    ) -> str:
        preset = self.PRESETS.get(preset_name, self.PRESETS["1080p_30fps"])
        
        # fallback إلى CPU إن لم يتوفر NVENC
        codec = preset["codec"] if self.has_nvenc else preset["codec"].replace("_nvenc", "").replace("hevc", "libx265").replace("h264", "libx264")
        
        cmd = [
            "ffmpeg", "-y",
            "-i", input_path,
        ]
        
        if audio_path:
            cmd += ["-i", audio_path]
        
        cmd += [
            "-vf", f"scale={preset['resolution']}:flags=lanczos",
            "-c:v", codec,
            "-b:v", preset["bitrate"],
            "-r", str(preset["fps"]),
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
        ]
        
        if self.has_nvenc:
            cmd += ["-preset", "p7", "-rc", "vbr", "-cq", "19"]
        else:
            cmd += ["-preset", "slow", "-crf", "18"]
        
        if audio_path:
            cmd += ["-c:a", "aac", "-b:a", "192k"]
        
        cmd.append(output_path)
        
        print(f"[FFMPEG] {'NVENC' if self.has_nvenc else 'CPU'} | {preset_name}")
        subprocess.run(cmd, check=True)
        
        if progress_callback:
            progress_callback(100, "اكتمل الترميز!")
        
        return output_path

    def get_video_info(self, path: str) -> dict:
        """معلومات الفيديو (دقة، مدة، FPS)"""
        cmd = ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_streams", path]
        result = subprocess.run(cmd, capture_output=True, text=True)
        import json
        data = json.loads(result.stdout)
        vs = next((s for s in data["streams"] if s["codec_type"] == "video"), {})
        return {
            "width": vs.get("width", 0),
            "height": vs.get("height", 0),
            "fps": eval(vs.get("r_frame_rate", "0/1")),
            "duration": float(vs.get("duration", 0)),
        }
```

---

## المرحلة 5 — FastAPI Server (IPC)

### 5.1 main.py
```python
from fastapi import FastAPI, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import asyncio
import uuid
import os

from engine.generator import VideoGenerator
from engine.upscaler import VideoUpscaler
from engine.encoder import VideoEncoder

app = FastAPI(title="AI Video Generator API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

generator = VideoGenerator()
upscaler  = VideoUpscaler(scale=4)
encoder   = VideoEncoder()

jobs: dict = {}  # تتبع مهام التوليد

class GenerateRequest(BaseModel):
    prompt: str
    negative_prompt: str = "low quality, blurry"
    duration_seconds: int = 5
    quality_preset: str = "4K_30fps"
    fps: int = 24
    style: str = "cinematic"

@app.post("/generate")
async def generate_video(req: GenerateRequest, bg: BackgroundTasks):
    job_id = str(uuid.uuid4())
    jobs[job_id] = {"status": "pending", "progress": 0, "message": "في الانتظار...", "output": None}
    
    bg.add_task(_run_pipeline, job_id, req)
    return {"job_id": job_id}

@app.get("/status/{job_id}")
async def get_status(job_id: str):
    return jobs.get(job_id, {"status": "not_found"})

@app.get("/download/{job_id}")
async def download(job_id: str):
    from fastapi.responses import FileResponse
    job = jobs.get(job_id)
    if job and job["status"] == "done" and job["output"]:
        return FileResponse(job["output"], media_type="video/mp4", filename="ai_video_4k.mp4")
    return {"error": "الفيديو غير جاهز"}

@app.get("/gpu-info")
async def gpu_info():
    import pynvml, torch
    if not torch.cuda.is_available():
        return {"gpu": None, "vram_total": 0, "vram_free": 0}
    pynvml.nvmlInit()
    h = pynvml.nvmlDeviceGetHandleByIndex(0)
    info = pynvml.nvmlDeviceGetMemoryInfo(h)
    return {
        "gpu": torch.cuda.get_device_name(0),
        "vram_total_gb": round(info.total / 1e9, 1),
        "vram_free_gb":  round(info.free  / 1e9, 1),
        "temperature": pynvml.nvmlDeviceGetTemperature(h, pynvml.NVML_TEMPERATURE_GPU),
    }

async def _run_pipeline(job_id: str, req: GenerateRequest):
    def progress(pct, msg):
        jobs[job_id].update({"progress": pct, "message": msg})
    
    try:
        jobs[job_id]["status"] = "running"
        num_frames = req.duration_seconds * req.fps

        # خطوة 1: توليد الفيديو الخام
        raw = generator.generate(
            prompt=req.prompt,
            negative_prompt=req.negative_prompt,
            num_frames=num_frames,
            fps=req.fps,
            output_path=f"output/{job_id}_raw.mp4",
            progress_callback=progress,
        )
        
        # خطوة 2: رفع الجودة إلى 4K
        upscaled = upscaler.upscale_video(
            raw, f"output/{job_id}_upscaled.mp4",
            progress_callback=progress,
        )
        
        # خطوة 3: الترميز النهائي
        final = encoder.encode(
            upscaled,
            f"output/{job_id}_final.mp4",
            preset_name=req.quality_preset,
            progress_callback=progress,
        )
        
        jobs[job_id].update({"status": "done", "progress": 100, "output": final, "message": "اكتمل!"})
        
        # تنظيف الملفات المؤقتة
        for f in [raw, upscaled]:
            if os.path.exists(f) and f != final:
                os.remove(f)
                
    except Exception as e:
        jobs[job_id].update({"status": "error", "message": str(e)})

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8765)
```

---

## المرحلة 6 — واجهة Electron

### 6.1 package.json
```json
{
  "name": "ai-video-generator",
  "version": "1.0.0",
  "description": "AI Video Generator — 4K Local",
  "main": "electron-main.js",
  "scripts": {
    "dev":   "vite",
    "build": "vite build",
    "electron": "electron .",
    "package": "electron-builder --win --x64"
  },
  "dependencies": {
    "react": "^18.3.1",
    "react-dom": "^18.3.1",
    "axios": "^1.7.7"
  },
  "devDependencies": {
    "@vitejs/plugin-react": "^4.3.3",
    "electron": "^33.2.0",
    "electron-builder": "^25.1.8",
    "vite": "^5.4.10"
  },
  "build": {
    "appId": "com.aivideo.generator",
    "productName": "AI Video Generator",
    "win": {
      "target": "nsis",
      "icon": "assets/icon.ico"
    },
    "extraResources": [
      {"from": "../backend", "to": "backend", "filter": ["**/*"]},
      {"from": "../venv",    "to": "venv",    "filter": ["**/*"]}
    ]
  }
}
```

### 6.2 electron-main.js
```javascript
const { app, BrowserWindow, shell } = require('electron');
const { spawn } = require('child_process');
const path = require('path');

let mainWindow;
let pythonProcess;

function startPythonBackend() {
  const isPackaged = app.isPackaged;
  const pythonExe = isPackaged
    ? path.join(process.resourcesPath, 'venv', 'Scripts', 'python.exe')
    : 'python';
  const script = isPackaged
    ? path.join(process.resourcesPath, 'backend', 'main.py')
    : path.join(__dirname, '..', 'backend', 'main.py');

  pythonProcess = spawn(pythonExe, [script], { stdio: 'pipe' });
  pythonProcess.stdout.on('data', d => console.log('[PY]', d.toString()));
  pythonProcess.stderr.on('data', d => console.error('[PY-ERR]', d.toString()));
  console.log('[ELECTRON] Python backend شغّال على port 8765');
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1200, height: 820,
    minWidth: 900, minHeight: 650,
    webPreferences: { contextIsolation: true },
    titleBarStyle: 'hiddenInset',
    backgroundColor: '#0f0f0f',
  });

  const url = app.isPackaged
    ? `file://${path.join(__dirname, 'dist', 'index.html')}`
    : 'http://localhost:5173';

  mainWindow.loadURL(url);
  
  // فتح الروابط الخارجية في المتصفح
  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    shell.openExternal(url);
    return { action: 'deny' };
  });
}

app.whenReady().then(() => {
  startPythonBackend();
  // انتظار بدء تشغيل الـ backend
  setTimeout(createWindow, 3000);
});

app.on('window-all-closed', () => {
  if (pythonProcess) pythonProcess.kill();
  if (process.platform !== 'darwin') app.quit();
});
```

### 6.3 App.jsx — الواجهة الرئيسية
```jsx
import { useState, useEffect, useRef } from 'react';
import axios from 'axios';

const API = 'http://127.0.0.1:8765';

const QUALITY_PRESETS = [
  { id: '4K_30fps',    label: '4K — 30fps',    desc: 'جودة سينمائية' },
  { id: '4K_60fps',    label: '4K — 60fps',    desc: 'سلاسة قصوى' },
  { id: '2K_60fps',    label: '2K — 60fps',    desc: 'متوازن' },
  { id: '1080p_60fps', label: '1080p — 60fps', desc: 'سريع' },
];

export default function App() {
  const [prompt, setPrompt]       = useState('');
  const [negPrompt, setNegPrompt] = useState('low quality, blurry, distorted');
  const [duration, setDuration]   = useState(5);
  const [quality, setQuality]     = useState('4K_30fps');
  const [jobId, setJobId]         = useState(null);
  const [status, setStatus]       = useState(null);
  const [gpuInfo, setGpuInfo]     = useState(null);
  const pollRef = useRef(null);

  useEffect(() => {
    axios.get(`${API}/gpu-info`).then(r => setGpuInfo(r.data)).catch(() => {});
    return () => clearInterval(pollRef.current);
  }, []);

  async function generate() {
    if (!prompt.trim()) return;
    const r = await axios.post(`${API}/generate`, {
      prompt, negative_prompt: negPrompt,
      duration_seconds: duration, quality_preset: quality, fps: 24,
    });
    setJobId(r.data.job_id);
    setStatus({ status: 'pending', progress: 0, message: 'جارٍ البدء...' });
    
    pollRef.current = setInterval(async () => {
      const s = await axios.get(`${API}/status/${r.data.job_id}`);
      setStatus(s.data);
      if (s.data.status === 'done' || s.data.status === 'error') {
        clearInterval(pollRef.current);
      }
    }, 1500);
  }

  async function download() {
    window.open(`${API}/download/${jobId}`, '_blank');
  }

  const isRunning = status?.status === 'running' || status?.status === 'pending';

  return (
    <div style={styles.app}>
      <div style={styles.sidebar}>
        <h1 style={styles.logo}>AI VIDEO</h1>
        <p style={styles.logoSub}>مولّد الفيديو بالذكاء الاصطناعي</p>
        
        {gpuInfo?.gpu && (
          <div style={styles.gpuCard}>
            <div style={styles.gpuName}>{gpuInfo.gpu}</div>
            <div style={styles.gpuMeta}>VRAM: {gpuInfo.vram_free_gb}GB متاح / {gpuInfo.vram_total_gb}GB</div>
            <div style={styles.gpuMeta}>حرارة: {gpuInfo.temperature}°C</div>
          </div>
        )}
        
        <div style={styles.formGroup}>
          <label style={styles.label}>الجودة</label>
          {QUALITY_PRESETS.map(p => (
            <div key={p.id} onClick={() => setQuality(p.id)}
              style={{...styles.presetBtn, ...(quality === p.id ? styles.presetActive : {})}}>
              <div style={styles.presetLabel}>{p.label}</div>
              <div style={styles.presetDesc}>{p.desc}</div>
            </div>
          ))}
        </div>
        
        <div style={styles.formGroup}>
          <label style={styles.label}>المدة: {duration} ثانية</label>
          <input type="range" min="2" max="30" value={duration}
            onChange={e => setDuration(+e.target.value)} style={styles.slider}/>
        </div>
      </div>
      
      <div style={styles.main}>
        <div style={styles.promptArea}>
          <textarea
            placeholder="صف الفيديو الذي تريد إنشاءه... مثال: منظر شروق الشمس فوق الجبال مع ضباب خفيف، جودة سينمائية، 4K"
            value={prompt} onChange={e => setPrompt(e.target.value)}
            style={styles.textarea} disabled={isRunning}
          />
          <textarea
            placeholder="ما لا تريده (Negative Prompt)"
            value={negPrompt} onChange={e => setNegPrompt(e.target.value)}
            style={{...styles.textarea, minHeight: '60px', opacity: .7}}
            disabled={isRunning}
          />
          <button onClick={generate} disabled={isRunning || !prompt.trim()} style={styles.generateBtn}>
            {isRunning ? 'جارٍ التوليد...' : '⚡ توليد الفيديو'}
          </button>
        </div>
        
        {status && (
          <div style={styles.progressCard}>
            <div style={styles.progressInfo}>
              <span style={styles.progressMsg}>{status.message}</span>
              <span style={styles.progressPct}>{status.progress}%</span>
            </div>
            <div style={styles.progressBar}>
              <div style={{...styles.progressFill, width: `${status.progress}%`,
                background: status.status === 'error' ? '#E24B4A' : '#1D9E75'}}/>
            </div>
            {status.status === 'done' && (
              <button onClick={download} style={styles.downloadBtn}>⬇ تحميل الفيديو 4K</button>
            )}
            {status.status === 'error' && (
              <div style={styles.errorMsg}>خطأ: {status.message}</div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

const styles = {
  app:          { display:'flex', height:'100vh', background:'#0a0a0a', color:'#e0e0e0', fontFamily:'sans-serif', direction:'rtl' },
  sidebar:      { width:'280px', background:'#111', padding:'1.5rem', display:'flex', flexDirection:'column', gap:'1rem', borderLeft:'1px solid #222', overflowY:'auto' },
  logo:         { margin:0, fontSize:'22px', fontWeight:'700', color:'#fff', letterSpacing:'2px' },
  logoSub:      { margin:0, fontSize:'12px', color:'#666' },
  gpuCard:      { background:'#1a1a1a', border:'1px solid #222', borderRadius:'8px', padding:'.75rem' },
  gpuName:      { fontSize:'12px', fontWeight:'600', color:'#1D9E75', marginBottom:'4px' },
  gpuMeta:      { fontSize:'11px', color:'#555' },
  formGroup:    { display:'flex', flexDirection:'column', gap:'6px' },
  label:        { fontSize:'11px', color:'#888', fontWeight:'600', letterSpacing:'.05em' },
  presetBtn:    { padding:'.5rem .75rem', borderRadius:'6px', cursor:'pointer', border:'1px solid #222', background:'#1a1a1a', transition:'all .15s' },
  presetActive: { borderColor:'#1D9E75', background:'#0a2e24' },
  presetLabel:  { fontSize:'13px', fontWeight:'600', color:'#e0e0e0' },
  presetDesc:   { fontSize:'11px', color:'#666' },
  slider:       { width:'100%', accentColor:'#1D9E75' },
  main:         { flex:1, padding:'2rem', display:'flex', flexDirection:'column', gap:'1.5rem', overflowY:'auto' },
  promptArea:   { display:'flex', flexDirection:'column', gap:'10px' },
  textarea:     { background:'#111', border:'1px solid #222', borderRadius:'10px', color:'#e0e0e0', fontSize:'14px', lineHeight:'1.6', minHeight:'120px', padding:'1rem', resize:'vertical', outline:'none', fontFamily:'inherit' },
  generateBtn:  { padding:'.85rem', borderRadius:'10px', background:'#1D9E75', color:'#fff', border:'none', fontSize:'15px', fontWeight:'600', cursor:'pointer', letterSpacing:'.03em' },
  progressCard: { background:'#111', border:'1px solid #222', borderRadius:'10px', padding:'1.25rem', display:'flex', flexDirection:'column', gap:'10px' },
  progressInfo: { display:'flex', justifyContent:'space-between', alignItems:'center' },
  progressMsg:  { fontSize:'13px', color:'#aaa' },
  progressPct:  { fontSize:'13px', fontWeight:'600', color:'#1D9E75' },
  progressBar:  { height:'6px', background:'#1a1a1a', borderRadius:'99px', overflow:'hidden' },
  progressFill: { height:'100%', borderRadius:'99px', transition:'width .4s ease' },
  downloadBtn:  { padding:'.75rem', borderRadius:'8px', background:'#0F6E56', color:'#fff', border:'none', fontSize:'14px', fontWeight:'600', cursor:'pointer' },
  errorMsg:     { fontSize:'12px', color:'#E24B4A', padding:'.5rem', background:'#2a1010', borderRadius:'6px' },
};
```

---

## المرحلة 7 — التعبئة كـ .EXE

### 7.1 build.bat
```batch
@echo off
echo ===== Building AI Video Generator .EXE =====

REM 1. تجميع backend بـ PyInstaller
call venv\Scripts\activate
pip install pyinstaller

pyinstaller --onedir --noconsole ^
  --add-data "backend/models;models" ^
  --hidden-import=torch ^
  --hidden-import=diffusers ^
  --hidden-import=realesrgan ^
  --name "ai-video-backend" ^
  backend/main.py

REM 2. بناء الواجهة
cd frontend
call npm run build

REM 3. تعبئة Electron
call npm run package

echo.
echo ===== اكتمل البناء! =====
echo الملف في: frontend/dist-electron/
pause
```

---

## ملاحظات هامة للـ GTX 1050 Ti (4GB VRAM)

1. **استخدم LTX-Video أو CogVideoX-5B** مع `torch_dtype=torch.float16`
2. **فعّل دائماً** `enable_model_cpu_offload()` و `enable_vae_slicing()`
3. **لا تولّد أكثر من 49 إطاراً** في طلب واحد (~2 ثانية بـ 24fps)
4. **الاستراتيجية الذكية:** توليد 480p ← رفع x4 بـ ESRGAN ← 4K نهائي
5. **NVENC H.265** يوفر 70% من وقت الترميز مقارنة بالـ CPU

## مرجع سريع — الأوامر الأساسية

```bash
# تشغيل بيئة التطوير
cd backend && python main.py          # Backend
cd frontend && npm run dev             # Frontend

# اختبار التوليد مباشرة
python -c "
from engine.generator import VideoGenerator
g = VideoGenerator()
g.generate('a cat walking in the rain, cinematic', output_path='test.mp4')
print('Done!')
"

# اختبار الرفع
python -c "
from engine.upscaler import VideoUpscaler
u = VideoUpscaler(scale=4)
u.upscale_video('test.mp4', 'test_4k.mp4')
"
```

للمزيد من التفاصيل، راجع الملفات في مجلد `references/`.