import os
import uuid
import gc
import torch
from fastapi import FastAPI, BackgroundTasks, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from backend.engine.generator import VideoGenerator
from backend.engine.encoder import VideoEncoder
from contextlib import asynccontextmanager

# محاولة تحميل مكتبة الكشف عن ذاكرة كارت الشاشة
try:
    import pynvml
    pynvml.nvmlInit()
    HAS_NVML = True
except Exception:
    HAS_NVML = False

@asynccontextmanager
async def lifespan(app: FastAPI):
    os.makedirs("output", exist_ok=True)
    yield
    if HAS_NVML:
        pynvml.nvmlShutdown()

app = FastAPI(title="AI Video Engine - Local Master", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# تحميل مُولد الفيديو بوضعية الـ 4GB VRAM
generator = VideoGenerator(is_4gb=True)

# قاعدة بيانات محلية مؤقتة للمهام
jobs = {}

class GenerateRequest(BaseModel):
    prompt: str
    negative_prompt: str = ""
    quality_preset: str = "1080p_30fps"
    num_inference_steps: int = 30

def process_job(job_id: str, req: GenerateRequest):
    try:
        def prog_cb(step, total):
            jobs[job_id]["progress"] = int((step / total) * 80)
            jobs[job_id]["message"] = f"جاري توليد المشهد... {step}/{total}"
            
        # 1. توليد الخام (Raw Generation)
        raw_vid = generator.generate(
            req.prompt, 
            req.negative_prompt, 
            req.num_inference_steps, 
            prog_cb
        )
        
        # 2. الترميز (Encoding)
        jobs[job_id]["progress"] = 90
        jobs[job_id]["message"] = "جاري تجميع وترميز الفيديو..."
        
        final_out = f"output/{job_id}.mp4"
        success = VideoEncoder.encode(raw_vid, final_out, req.quality_preset)
        
        if success:
            jobs[job_id]["progress"] = 100
            jobs[job_id]["status"] = "done"
            jobs[job_id]["message"] = "اكتمل بنجاح"
            jobs[job_id]["file_path"] = final_out
        else:
            raise Exception("فشل في تحزيم الفيديو")
            
        # 3. تنظيف الملفات المؤقتة
        if os.path.exists(raw_vid):
            os.remove(raw_vid)
            
    except Exception as e:
        jobs[job_id]["status"] = "error"
        jobs[job_id]["message"] = str(e)
    finally:
        # فرض تدمير الذاكرة بشكل قطعي بعد كل مهمة!
        gc.collect()
        torch.cuda.empty_cache()

@app.post("/generate")
async def generate_video(req: GenerateRequest, background_tasks: BackgroundTasks):
    job_id = str(uuid.uuid4())
    jobs[job_id] = {
        "status": "processing",
        "progress": 0,
        "message": "بدء تدفئة الكارت...",
        "prompt": req.prompt
    }
    # إرسال المهمة للعمل في الخلفية لكي لا يتعطل السيرفر
    background_tasks.add_task(process_job, job_id, req)
    return {"job_id": job_id, "status": "queued"}

@app.get("/status/{job_id}")
async def get_status(job_id: str):
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="المهمة غير موجودة")
    return jobs[job_id]

@app.get("/download/{job_id}")
async def download_video(job_id: str):
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="المهمة غير موجودة")
    if jobs[job_id]["status"] != "done":
        raise HTTPException(status_code=400, detail="الفيديو ليس جاهزاً بعد")
    return FileResponse(jobs[job_id]["file_path"], media_type="video/mp4", filename=f"aivideo_{job_id}.mp4")

@app.get("/health")
async def get_health():
    vram_percent = 0
    if HAS_NVML:
        try:
            handle = pynvml.nvmlDeviceGetHandleByIndex(0)
            info = pynvml.nvmlDeviceGetMemoryInfo(handle)
            vram_percent = int((info.used / info.total) * 100)
        except Exception:
            pass
            
    return {
        "status": "ok",
        "vram_usage_percent": vram_percent,
        "active_jobs": len([j for j in jobs.values() if j["status"] == "processing"])
    }
