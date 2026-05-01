import os
import uvicorn
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from engine.generator import VideoGenerator
from api.routes import router as api_router, init_routes, cleanup_task
from utils.logging_config import setup_logger
from ws_client import CloudBridge

logger = setup_logger("CogVideoMain")

# State على مستوى التطبيق
generator = VideoGenerator()
jobs = {}
bridge_instance = None
background_tasks = []


@asynccontextmanager
async def lifespan(app: FastAPI):
    """دورة حياة التطبيق: startup + shutdown."""
    global bridge_instance

    logger.info("🚀 Starting CogVideoX Surgical Engine …")

    # 1. تحميل النموذج
    try:
        generator.load_model()
        logger.info("✅ Model loaded and ready.")
    except Exception as exc:
        logger.error("❌ Critical: Model load failed: %s", exc)

    # 2. الـ Cloud Bridge
    try:
        bridge_instance = CloudBridge()
        init_routes(generator, jobs, bridge_instance)
        # تشغيل المهام الخلفية
        background_tasks.append(asyncio.create_task(bridge_instance.connect_and_listen()))
        background_tasks.append(asyncio.create_task(cleanup_task()))
        logger.info("📡 Cloud Bridge and Cleanup tasks started.")
    except Exception as e:
        init_routes(generator, jobs, None)
        logger.warning(f"Could not initialize Cloud Bridge: {e}")

    yield  # ← التطبيق يعمل هنا

    # === Shutdown ===
    logger.info("🛑 Shutdown sequence initiated...")

    # إيقاف المهام الخلفية
    for task in background_tasks:
        task.cancel()
    if background_tasks:
        await asyncio.gather(*background_tasks, return_exceptions=True)

    # إغلاق httpx client في bridge
    if bridge_instance:
        await bridge_instance.close()

    logger.info("👋 Engine stopped safely.")


app = FastAPI(
    title="CogVideoX Engine v3.0",
    description="Surgical Video Generation Engine",
    version="3.0.0",
    lifespan=lifespan,
)

# CORS configuration
allowed_origins = os.getenv("ALLOWED_ORIGINS", "*").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

app.include_router(api_router)


if __name__ == "__main__":
    port = int(os.getenv("ENGINE_PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
