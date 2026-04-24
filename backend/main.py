"""
backend/main.py
FastAPI Server المحلي — النسخة النهائية
fps افتراضي: 8 (معيار CogVideoX-2B)
"""

from fastapi import FastAPI, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
import asyncio, uuid, os

from backend.engine.generator import VideoGenerator, VRAM_PROFILES
from backend.engine.encoder   import VideoEncoder
from backend.ws_client        import CloudBridge

# الاستيراد المرن للـ Upscaler لضمان عمل السيرفر حتى لو كانت مكتباته ناقصة
try:
    from backend.engine.upscaler import VideoUpscaler
    UPSCALER_AVAILABLE = True
except ImportError:
    UPSCALER_AVAILABLE = False
    print("      ⚠️  تنبيه: محرك Upscaler غير متوفر - سيتم الرفع بجودة عادية.")

app = FastAPI(title="AI Video Generator — Local Engine")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ══════════════════════════════════════════════════════
#  تهيئة المحركات — profile=safe لـ GTX 1050 Ti
# ══════════════════════════════════════════════════════
gen      = VideoGenerator(vram_profile="safe")
encoder  = VideoEncoder()
bridge   = CloudBridge()
upscaler = None

if UPSCALER_AVAILABLE:
    try:
        upscaler = VideoUpscaler(scale=4)
    except Exception:
        upscaler = None
        print("      ⚠️  تنبيه: فشل تهيئة محرك Upscaler.")

jobs: dict = {}


# ══════════════════════════════════════════════════════
#  نموذج الطلب
# ══════════════════════════════════════════════════════
class GenerateRequest(BaseModel):
    prompt: str
    negative_prompt: str = (
        "low quality, blurry, distorted, deformed, "
        "noisy, grainy, watermark, text, subtitle"
    )
    duration_seconds: int   = 3          # مدة الفيديو بالثواني
    quality_preset:   str   = "4K_30fps" # جودة الترميز النهائي
    fps:              int   = 8          # ← 8 معيار CogVideoX-2B (ليس 24)
    vram_profile:     str   = "safe"     # ultra_safe / safe / balanced
    seed:             int   = 42
    job_id:           str   = ""         # يُرسَل من Railway


# ══════════════════════════════════════════════════════
#  Endpoints
# ══════════════════════════════════════════════════════

@app.post("/generate")
async def generate(req: GenerateRequest, bg: BackgroundTasks):
    jid = req.job_id or str(uuid.uuid4())
    jobs[jid] = {
        "status":   "pending",
        "progress": 0,
        "message":  "في الانتظار...",
        "output":   None,
        "profile":  req.vram_profile,
    }
    gen.profile_key = req.vram_profile
    bg.add_task(_pipeline, jid, req)
    return {
        "job_id":  jid,
        "profile": VRAM_PROFILES[req.vram_profile]["label"],
    }


@app.get("/status/{job_id}")
def get_status(job_id: str):
    return jobs.get(job_id, {"status": "not_found"})


@app.get("/download/{job_id}")
def download(job_id: str):
    j = jobs.get(job_id)
    if j and j.get("output") and os.path.exists(j["output"]):
        return FileResponse(
            j["output"],
            media_type="video/mp4",
            filename="ai_video_4k.mp4",
        )
    return {"error": "الفيديو غير جاهز بعد"}


@app.get("/jobs")
def list_jobs():
    return [
        {"id": jid, **{k: v for k, v in j.items() if k != "output"}}
        for jid, j in jobs.items()
    ]


@app.get("/gpu-info")
def gpu_info():
    """معلومات GPU اللحظية — تُستخدم من Railway والـ Dashboard"""
    return gen.gpu_info()


@app.post("/clear-vram")
async def clear_vram():
    """مسح VRAM — يُستدعى من Railway عند ارتفاع الحرارة"""
    result = gen.clear_vram()
    return {"status": "cleared", **result}


@app.get("/profiles")
def list_profiles():
    """قائمة VRAM Profiles المتاحة"""
    return VRAM_PROFILES


@app.get("/health")
def health():
    info = gen.gpu_info()
    return {
        "status":      "online",
        "active_jobs": sum(1 for j in jobs.values() if j["status"] == "running"),
        "total_jobs":  len(jobs),
        **info,
    }


# ══════════════════════════════════════════════════════
#  Pipeline الرئيسي: توليد → رفع 4K → ترميز
# ══════════════════════════════════════════════════════
async def _pipeline(jid: str, req: GenerateRequest):

    def cb(pct: int, msg: str):
        jobs[jid].update({"progress": pct, "message": msg})
        asyncio.create_task(bridge.send_progress(jid, pct, msg))

    try:
        jobs[jid]["status"] = "running"
        num_frames = req.duration_seconds * req.fps

        # ── 1. توليد الفيديو الخام ──────────────────
        cb(2, f"بدء التوليد ({VRAM_PROFILES[req.vram_profile]['label']})...")
        raw_path = gen.generate(
            prompt            = req.prompt,
            negative_prompt   = req.negative_prompt,
            num_frames        = num_frames,
            fps               = req.fps,
            seed              = req.seed,
            output_path       = f"output/{jid}_raw.mp4",
            progress_callback = cb,
        )

        # ── 2. رفع الجودة إلى 4K ────────────────────
        up_path = raw_path
        if UPSCALER_AVAILABLE and upscaler:
            cb(82, "رفع الجودة إلى 4K بـ Real-ESRGAN...")
            try:
                up_path = upscaler.upscale_video(
                    raw_path,
                    f"output/{jid}_upscaled.mp4",
                    progress_callback=cb,
                )
            except Exception as e:
                print(f"      ⚠️  فشل الرفع (Upscale): {e}")
                up_path = raw_path
        else:
            cb(82, "تخطي الرفع (Upscaler غير متوفر)...")

        # ── 3. ترميز نهائي FFmpeg + NVENC ───────────
        cb(96, f"ترميز نهائي ({req.quality_preset})...")
        final_path = encoder.encode(
            up_path,
            f"output/{jid}_final.mp4",
            preset_name       = req.quality_preset,
            progress_callback = cb,
        )

        jobs[jid].update({
            "status":   "done",
            "progress": 100,
            "message":  "اكتمل ✓",
            "output":   final_path,
        })
        await bridge.send_done(jid, final_path)

        # تنظيف الملفات المؤقتة
        for f in [raw_path, up_path]:
            if os.path.exists(f) and f != final_path:
                os.remove(f)

        gen.clear_vram()

    except Exception as e:
        err = str(e)
        jobs[jid].update({"status": "error", "message": err})
        await bridge.send_error(jid, err)
        gen.clear_vram()
        print(f"[PIPELINE] ✗ {jid}: {err}")


# ══════════════════════════════════════════════════════
if __name__ == "__main__":
    import uvicorn
    # بدون reload — يمنع إعادة التحميل أثناء عمل النموذج
    uvicorn.run(app, host="127.0.0.1", port=8765, reload=False)
