import uuid
import time
import io
import base64
import asyncio
import imageio
import numpy as np
from fastapi import APIRouter, BackgroundTasks, HTTPException, Response

from api.models import GenerateRequest, JobResponse, JobStatus
from engine.generator import VRAM_PROFILES
from utils.logging_config import setup_logger

logger = setup_logger("API-Routes")

router = APIRouter()

# Shared State
generator = None
jobs = {}
bridge = None

def init_routes(gen_instance, jobs_instance, bridge_instance):
    global generator, jobs, bridge
    generator = gen_instance
    jobs = jobs_instance
    bridge = bridge_instance

async def cleanup_task():
    """تنظيف المهام القديمة كل ساعة لمنع تضخم الذاكرة"""
    while True:
        await asyncio.sleep(3600)
        now = time.time()
        # حذف المهام التي اكتملت ومر عليها أكثر من ساعتين
        expired = [jid for jid, j in jobs.items() 
                   if j.get("status") in [JobStatus.done, JobStatus.failed]
                   and (now - j.get("updated_at", 0)) > 7200]
        for jid in expired:
            del jobs[jid]
        if expired:
            logger.info("Memory Cleanup: Removed %d old jobs.", len(expired))

@router.post("/generate", response_model=JobResponse, status_code=202)
async def generate(req: GenerateRequest, background_tasks: BackgroundTasks):
    if req.profile not in VRAM_PROFILES:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid profile '{req.profile}'. Valid: {list(VRAM_PROFILES.keys())}",
        )

    job_id = str(uuid.uuid4())
    jobs[job_id] = {
        "status": JobStatus.queued,
        "progress": 0,
        "current_step": 0,
        "total_steps": VRAM_PROFILES[req.profile]["num_inference_steps"],
        "elapsed_sec": 0,
        "error": None,
        "video_b64": None,
        "started_at": time.time(),
        "updated_at": time.time(),
    }

    background_tasks.add_task(_run_job_wrapper, job_id, req)
    logger.info("Job %s queued — profile: %s", job_id, req.profile)

    job_data = {k: v for k, v in jobs[job_id].items() if k != "video_b64"}
    return JobResponse(job_id=job_id, **job_data)

@router.get("/status/{job_id}", response_model=JobResponse)
async def status(job_id: str):
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    job_data = {k: v for k, v in jobs[job_id].items() if k != "video_b64"}
    return JobResponse(job_id=job_id, **job_data)

@router.get("/download/{job_id}")
async def download(job_id: str):
    """تحميل الفيديو المُولَّد كملف MP4 (streaming)."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    job = jobs[job_id]
    if job["status"] != JobStatus.done:
        raise HTTPException(status_code=409, detail="Video not ready yet")

    if not job.get("video_b64"):
        raise HTTPException(status_code=404, detail="Video data missing")

    video_bytes = base64.b64decode(job["video_b64"])
    return Response(
        content=video_bytes,
        media_type="video/mp4",
        headers={
            "Content-Disposition": f'attachment; filename="{job_id}.mp4"',
            "Cache-Control": "private, max-age=3600",
        },
    )

@router.get("/health")
async def health():
    if generator:
        return generator.health()
    return {"status": "error", "msg": "Generator not initialized"}

async def _run_job_wrapper(job_id: str, req: GenerateRequest):
    job = jobs[job_id]
    job["status"] = JobStatus.running
    job["started_at"] = time.time()
    loop = asyncio.get_running_loop()

    cfg = VRAM_PROFILES[req.profile]
    job["total_steps"] = cfg["num_inference_steps"]

    # دالة وسيطة لإرسال التقدم للسحابة من داخل الـ Thread
    def on_progress(current: int, total: int):
        job["current_step"] = current
        pct = int(current / total * 100)
        job["progress"] = pct
        if bridge:
            # جدولة مهمة الإرسال في الـ loop الرئيسي
            loop.call_soon_threadsafe(
                lambda: asyncio.create_task(bridge.send_progress(job_id, pct, f"Denoising step {current}/{total}"))
            )

    try:
        # تشغيل التوليد (المهمة الثقيلة) في خيط منفصل (Thread)
        frames: np.ndarray = await loop.run_in_executor(
            None, 
            lambda: generator.generate(
                prompt=req.prompt,
                negative_prompt=req.negative_prompt,
                profile=req.profile,
                seed=req.seed,
                on_progress=on_progress,
            )
        )

        buf = io.BytesIO()
        imageio.mimsave(buf, frames, format="mp4", fps=req.fps)
        buf.seek(0)
        job["video_b64"] = base64.b64encode(buf.read()).decode()
        job["status"] = JobStatus.done
        job["video_available"] = True
        job["progress"] = 100
        
        if bridge:
            await bridge.send_done(job_id, "Memory-Buffer")

    except Exception as exc:
        logger.exception("Job %s failed: %s", job_id, exc)
        job["status"] = JobStatus.failed
        job["error"] = str(exc)
        if bridge:
            await bridge.send_error(job_id, str(exc))
    finally:
        job["elapsed_sec"] = round(time.time() - job["started_at"], 1)
        job["updated_at"] = time.time()
