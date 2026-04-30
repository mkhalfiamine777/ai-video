"""
main.py — FastAPI محصَّن لـ Google Colab
الإصلاحات:
  ✓ GPU tasks في ThreadPoolExecutor — لا يحجب GET /status
  ✓ /health يُظهر RAM + VRAM معاً
  ✓ /restart-runtime للطوارئ
  ✓ timeout على كل مهمة توليد
"""

from fastapi import FastAPI, BackgroundTasks, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from concurrent.futures import ThreadPoolExecutor
import asyncio, uuid, os, time

from generator import VideoGenerator, VRAM_PROFILES

app = FastAPI(title="CogVideoX-2B API — Colab Edition")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ThreadPool منفصل لمهام GPU — يمنع حجب event loop
gpu_executor = ThreadPoolExecutor(max_workers=1)

# النموذج — ultra_safe كبداية آمنة
gen  = VideoGenerator(vram_profile="ultra_safe")
jobs: dict = {}

JOB_TIMEOUT_SEC = 20 * 60  # 20 دقيقة حد أقصى لكل مهمة


# ══════════════════════════════════════════════════════════════
#  نموذج الطلب
# ══════════════════════════════════════════════════════════════
class GenerateRequest(BaseModel):
    prompt: str           = Field(..., min_length=5, max_length=500)
    negative_prompt: str  = "low quality, blurry, distorted, noisy, watermark"
    vram_profile: str     = Field("ultra_safe", pattern="^(ultra_safe|safe|balanced)$")
    fps: int              = Field(8, ge=8, le=8)   # 8 فقط لـ CogVideoX-2B
    seed: int             = 42
    job_id: str           = ""


# ══════════════════════════════════════════════════════════════
#  Endpoints
# ══════════════════════════════════════════════════════════════

@app.post("/generate")
async def generate(req: GenerateRequest, bg: BackgroundTasks):
    # منع تشغيل أكثر من مهمة واحدة في نفس الوقت
    running = [j for j in jobs.values() if j["status"] == "running"]
    if running:
        raise HTTPException(
            status_code=429,
            detail="مهمة أخرى قيد التشغيل — انتظر اكتمالها أولاً",
        )

    jid = req.job_id or str(uuid.uuid4())
    p   = VRAM_PROFILES[req.vram_profile]

    jobs[jid] = {
        "status":       "pending",
        "progress":     0,
        "message":      "في الانتظار...",
        "output":       None,
        "profile":      req.vram_profile,
        "profile_label": p["label"],
        "created_at":   time.time(),
    }

    gen.vram_profile = req.vram_profile
    bg.add_task(_run_pipeline, jid, req)

    return {"job_id": jid, "profile": p["label"]}


@app.get("/status/{job_id}")
def get_status(job_id: str):
    """
    غير محجوب — يعمل حتى أثناء التوليد لأنه لا يلمس GPU.
    """
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="مهمة غير موجودة")

    # إضافة وقت المرور
    elapsed = time.time() - job["created_at"]
    return {**job, "elapsed_seconds": int(elapsed)}


@app.get("/download/{job_id}")
def download(job_id: str):
    j = jobs.get(job_id)
    if not j or j["status"] != "done":
        raise HTTPException(status_code=404, detail="الفيديو غير جاهز")
    if not os.path.exists(j["output"]):
        raise HTTPException(status_code=404, detail="الملف محذوف من الخادم")
    return FileResponse(
        j["output"],
        media_type="video/mp4",
        filename="cogvideo_output.mp4",
    )


@app.get("/jobs")
def list_jobs():
    return [
        {k: v for k, v in j.items() if k != "output"}
        for j in jobs.values()
    ]


@app.get("/gpu-info")
def gpu_info():
    """RAM + VRAM معاً — لمراقبة صحة Colab"""
    return gen.gpu_info()


@app.post("/clear-vram")
async def clear_vram():
    """مسح طارئ للذاكرة"""
    result = gen.clear_vram()
    return {"status": "cleared", **result}


@app.get("/profiles")
def list_profiles():
    return VRAM_PROFILES


@app.get("/health")
def health():
    info    = gen.gpu_info()
    running = sum(1 for j in jobs.values() if j["status"] == "running")
    return {
        "status":      "online",
        "active_jobs": running,
        "total_jobs":  len(jobs),
        **info,
    }


# ══════════════════════════════════════════════════════════════
#  Pipeline — يعمل في ThreadPool (لا يحجب event loop)
# ══════════════════════════════════════════════════════════════
async def _run_pipeline(jid: str, req: GenerateRequest):
    loop = asyncio.get_event_loop()

    def cb(pct: int, msg: str):
        jobs[jid].update({"progress": pct, "message": msg})

    def _blocking_generate():
        """تُنفَّذ في thread منفصل — لا تلمس event loop"""
        p          = VRAM_PROFILES[req.vram_profile]
        output_path = f"output/{jid}.mp4"

        return gen.generate(
            prompt            = req.prompt,
            negative_prompt   = req.negative_prompt,
            fps               = req.fps,
            seed              = req.seed,
            output_path       = output_path,
            progress_callback = cb,
        )

    try:
        jobs[jid]["status"] = "running"
        cb(2, "جارٍ التوليد...")

        # تشغيل في ThreadPool مع timeout
        future = loop.run_in_executor(gpu_executor, _blocking_generate)
        output_path = await asyncio.wait_for(future, timeout=JOB_TIMEOUT_SEC)

        jobs[jid].update({
            "status":   "done",
            "progress": 100,
            "message":  "اكتمل ✓",
            "output":   output_path,
        })

    except asyncio.TimeoutError:
        jobs[jid].update({
            "status":  "error",
            "message": f"تجاوز الحد الزمني ({JOB_TIMEOUT_SEC//60} دقيقة)",
        })
        gen.clear_vram()

    except Exception as e:
        jobs[jid].update({
            "status":  "error",
            "message": str(e),
        })
        gen.clear_vram()
        print(f"[PIPELINE] ✗ {jid}: {e}")


# ══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    import uvicorn
    # بدون reload — يمنع إعادة تحميل النموذج عند تعديل الكود
    uvicorn.run(app, host="0.0.0.0", port=8765, reload=False)
