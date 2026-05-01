from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field

from engine.generator import VRAM_PROFILES, DEFAULT_PROFILE

class JobStatus(str, Enum):
    queued = "queued"
    running = "running"
    done = "done"
    failed = "failed"

class GenerateRequest(BaseModel):
    prompt: str = Field(..., min_length=3, max_length=500, description="Video description")
    negative_prompt: str = Field(
        default="low quality, blurry, distorted, watermark",
        description="What to avoid",
    )
    profile: str = Field(
        default=DEFAULT_PROFILE,
        description=f"VRAM profile: {list(VRAM_PROFILES.keys())}",
    )
    seed: Optional[int] = Field(default=42, description="Random seed (null = random)")
    fps: int = Field(default=8, ge=4, le=24, description="Output FPS")

class JobResponse(BaseModel):
    job_id: str
    status: JobStatus
    progress: int = 0          # 0-100
    current_step: int = 0
    total_steps: int = 0
    elapsed_sec: float = 0
    error: Optional[str] = None
    # ⚠️ video_b64 محذوف عن قصد. استعمل GET /download/{job_id} لجلب الفيديو.
    video_available: bool = False
