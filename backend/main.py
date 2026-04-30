import os
import uvicorn
import asyncio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from engine.generator import VideoGenerator
from api.routes import router as api_router, init_routes, cleanup_task
from utils.logging_config import setup_logger
from ws_client import CloudBridge

# 1. إعداد الـ Logger
logger = setup_logger("CogVideoMain")

# 2. إعداد التطبيق
app = FastAPI(
    title="CogVideoX Engine v3.0",
    description="Surgical Video Generation Engine",
    version="3.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# 3. إعداد الحالة المشتركة (State)
generator = VideoGenerator()
jobs = {}

# 4. الربط وتضمين المسارات
app.include_router(api_router)

# 5. أحداث البدء
@app.on_event("startup")
async def startup_event():
    logger.info("🚀 Starting CogVideoX Surgical Engine …")
    try:
        generator.load_model()
        logger.info("✅ Model loaded and ready for surgery.")
    except Exception as exc:
        logger.error("❌ Critical: Model load failed: %s", exc)

    # 6. تشغيل جسر الاتصال (الربط السحابي)
    try:
        bridge = CloudBridge()
        init_routes(generator, jobs, bridge)
        # تشغيل حلقة الاستماع في الخلفية (دون تعطيل السيرفر)
        asyncio.create_task(bridge.connect_and_listen())
        # تشغيل مهمة تنظيف الذاكرة دورياً
        asyncio.create_task(cleanup_task())
        logger.info("📡 Cloud Bridge and Cleanup tasks started.")
    except Exception as e:
        init_routes(generator, jobs, None)
        logger.warning(f"Could not initialize Cloud Bridge: {e}")

if __name__ == "__main__":
    port = int(os.getenv("ENGINE_PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
