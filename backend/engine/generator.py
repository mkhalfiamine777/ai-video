"""
CogVideoX-2B — Surgical Generator (v3.0)
========================================
Optimised for Google Colab Free (T4 / 12.6GB RAM).

This version implements the "Surgical Loading" strategy:
1. Load T5 Text Encoder -> Quantize 8-bit -> Move to GPU -> Encode -> DELETE from RAM.
2. Load VAE -> Move to GPU.
3. Load UNet -> Stream from safetensors directly to GPU (bypassing RAM buffer).
"""

from __future__ import annotations

import gc
import os
import logging
import threading
from typing import Optional, Callable

import numpy as np

from utils.logging_config import setup_logger

# MOCK_MODEL=1 → never import torch/diffusers; generate() returns a tiny placeholder clip.
# Read once at import time. Default (unset) keeps the real model path unchanged.
MOCK_MODEL = os.getenv("MOCK_MODEL", "").strip().lower() in ("1", "true", "yes")

if MOCK_MODEL:
    torch = None
else:
    import torch

MOCK_SIZE = 64  # px, multiple of 16 so the MP4 encoder doesn't need to resize

os.environ.setdefault(
    "PYTORCH_CUDA_ALLOC_CONF",
    "expandable_segments:True,max_split_size_mb:128"
)

logger = setup_logger("SurgicalEngine")

MODEL_ID = "THUDM/CogVideoX-2b"

VRAM_PROFILES = {
    "ultra_safe": {
        "width": 512, "height": 320, "num_frames": 9,
        "num_inference_steps": 30, "guidance_scale": 6.0, "fps": 8,
        "label": "Rocket Mode | 320p | 9 Frames",
    },
    "balanced": {
        "width": 512, "height": 480, "num_frames": 17,
        "num_inference_steps": 30, "guidance_scale": 6.0, "fps": 8,
        "label": "Balanced | 480p | 17 Frames",
    },
}
DEFAULT_PROFILE = "ultra_safe"


# -----------------------------------------------------------------------------
# Utils
# -----------------------------------------------------------------------------

def _ram_gb() -> float:
    import psutil
    return psutil.Process(os.getpid()).memory_info().rss / 1e9


def _vram_gb() -> float:
    if torch is None or not torch.cuda.is_available():
        return 0.0
    return torch.cuda.memory_allocated() / 1e9


def _snap(label: str) -> None:
    logger.info("📊 %-35s RAM: %.2f GB | VRAM: %.2f GB", label, _ram_gb(), _vram_gb())


def _purge(label: str = "") -> None:
    gc.collect()
    if torch is not None and torch.cuda.is_available():
        torch.cuda.empty_cache()
    if label:
        _snap(f"After Purge [{label}]")


# -----------------------------------------------------------------------------
# Surgical Stages
# -----------------------------------------------------------------------------

class _TextEncoderStage:
    def __init__(self, model_id: str):
        self.model_id = model_id

    def encode(
        self,
        prompts: list[str],
        negative_prompts: list[str],
        max_length: int = 226,
    ) -> tuple[torch.Tensor, torch.Tensor]:
        from transformers import T5EncoderModel, AutoTokenizer
        from optimum.quanto import quantize, qint8

        _snap("Before Text Encoder Load")

        tokenizer = AutoTokenizer.from_pretrained(
            self.model_id, subfolder="tokenizer"
        )

        logger.info("⏳ Loading T5 EncoderModel …")
        encoder = T5EncoderModel.from_pretrained(
            self.model_id,
            subfolder="text_encoder",
            torch_dtype=torch.float16,
            low_cpu_mem_usage=True,
        )
        
        logger.info("⚙️  Quantising T5 to 8-bit …")
        quantize(encoder, weights=qint8)
        encoder.eval()
        
        encoder = encoder.to("cuda")

        def _tokenize(texts: list[str]) -> dict:
            return tokenizer(
                texts,
                max_length=max_length,
                padding="max_length",
                truncation=True,
                return_tensors="pt",
            ).to("cuda")

        logger.info("✏️  Encoding prompts …")
        with torch.no_grad():
            pos_ids = _tokenize(prompts)
            prompt_embeds = encoder(**pos_ids).last_hidden_state.to(
                dtype=torch.float16, device="cuda"
            )

            neg_ids = _tokenize(negative_prompts)
            prev_neg_embeds = encoder(**neg_ids).last_hidden_state.to(
                dtype=torch.float16, device="cuda"
            )

        del encoder, tokenizer, pos_ids, neg_ids
        _purge("Text Encoder Evicted")

        return prompt_embeds, prev_neg_embeds


class VideoGenerator:
    def __init__(self, model_id: str = MODEL_ID):
        self.model_id = model_id
        self.pipe: Optional[object] = None
        self._lock = threading.Lock()
        self._encoder_stage = _TextEncoderStage(model_id)

    def load_model(self) -> None:
        if MOCK_MODEL:
            self.pipe = "mock"
            logger.warning("🧪 MOCK_MODEL=1 — skipping torch/diffusers, placeholder video only.")
            return

        from diffusers import AutoencoderKLCogVideoX, CogVideoXTransformer3DModel, CogVideoXDPMScheduler, CogVideoXPipeline

        _purge("Pre-load Initialization")

        # 1. Load VAE
        logger.info("⏳ Loading VAE …")
        vae = AutoencoderKLCogVideoX.from_pretrained(
            self.model_id, subfolder="vae", torch_dtype=torch.float16, low_cpu_mem_usage=True
        ).to("cuda")
        vae.enable_slicing()
        vae.enable_tiling()
        vae.eval()
        _purge("VAE Loaded")

        # 2. Load UNet (Surgical Safetensors Stream)
        logger.info("⏳ Loading UNet (Safetensors -> CUDA Stream) …")
        unet = CogVideoXTransformer3DModel.from_pretrained(
            self.model_id,
            subfolder="transformer",
            torch_dtype=torch.float16,
            low_cpu_mem_usage=True,
            device_map="cuda:0"  # Stream weights directly to GPU
        )
        unet.eval()
        _purge("UNet Loaded")

        # 3. Scheduler
        scheduler = CogVideoXDPMScheduler.from_pretrained(self.model_id, subfolder="scheduler")

        # 4. Assemble
        self.pipe = CogVideoXPipeline(
            tokenizer=None,
            text_encoder=None,
            vae=vae,
            transformer=unet,
            scheduler=scheduler,
        )
        self.pipe.safety_checker = None
        
        logger.info("✅ Surgical Engine Ready.")
        _snap("Final Loaded State")

    def generate(
        self,
        prompt: str,
        negative_prompt: str = "low quality, blurry, distorted",
        profile: str = DEFAULT_PROFILE,
        seed: Optional[int] = 42,
        on_progress: Optional[Callable[[int, int], None]] = None,
    ) -> np.ndarray:
        if self.pipe is None:
            raise RuntimeError("Run load_model() first.")

        cfg = VRAM_PROFILES[profile]
        total_steps = cfg["num_inference_steps"]

        if MOCK_MODEL:
            return self._mock_frames(cfg["num_frames"], total_steps, on_progress)

        # Stage A: Pre-encoding (Temporary T5)
        logger.info("📝 Encoding prompted state …")
        prompt_embeds, negative_embeds = self._encoder_stage.encode(
            prompts=[prompt],
            negative_prompts=[negative_prompt],
        )

        # Stage B: Generating
        logger.info("🎬 Denoising starting — profile: %s", profile)
        generator = torch.Generator(device="cuda").manual_seed(seed) if seed is not None else None

        def _progress_cb(pipe, step, timestep, kwargs):
            if on_progress:
                on_progress(step + 1, total_steps)
            return kwargs

        with self._lock:
            _purge()
            try:
                output = self.pipe(
                    prompt_embeds=prompt_embeds,
                    negative_prompt_embeds=negative_embeds,
                    num_frames=cfg["num_frames"],
                    height=cfg["height"],
                    width=cfg["width"],
                    num_inference_steps=total_steps,
                    guidance_scale=cfg["guidance_scale"],
                    generator=generator,
                    callback_on_step_end=_progress_cb,
                    callback_on_step_end_tensor_inputs=["latents"],
                )
            finally:
                _purge()

        frames = output.frames[0]
        processed = []
        for f in frames:
            arr = np.array(f) if not isinstance(f, np.ndarray) else f
            if arr.max() <= 1.0:
                arr = (arr * 255).clip(0, 255).astype(np.uint8)
            else:
                arr = arr.clip(0, 255).astype(np.uint8)
            processed.append(arr)

        return np.stack(processed)

    @staticmethod
    def _mock_frames(
        num_frames: int,
        total_steps: int,
        on_progress: Optional[Callable[[int, int], None]] = None,
    ) -> np.ndarray:
        """Black 64x64 frames with a white bar sliding left→right (uint8, N×H×W×3)."""
        if on_progress:
            for step in range(1, total_steps + 1):
                on_progress(step, total_steps)
        frames = np.zeros((num_frames, MOCK_SIZE, MOCK_SIZE, 3), dtype=np.uint8)
        for i in range(num_frames):
            x = (i * MOCK_SIZE) // max(num_frames, 1)
            frames[i, :, x : x + 4, :] = 255
        return frames

    def health(self) -> dict:
        has_cuda = torch is not None and torch.cuda.is_available()
        return {
            "model_loaded": self.pipe is not None,
            "mock": MOCK_MODEL,
            "ram_used_gb": round(_ram_gb(), 2),
            "vram_used_gb": round(_vram_gb(), 2),
            "vram_peak_gb": round(torch.cuda.max_memory_allocated() / 1e9, 2) if has_cuda else 0,
            "profiles": {k: v["label"] for k, v in VRAM_PROFILES.items()},
        }
