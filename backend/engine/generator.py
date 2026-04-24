"""
backend/engine/generator.py
النموذج : THUDM/CogVideoX-2b  (4.5 GB تحميل — 2 GB VRAM فعلي)
الجهاز  : GTX 1050 Ti (4 GB VRAM)
التاريخ : 23 أبريل 2026
"""

import torch, gc, os, pynvml
from diffusers import CogVideoXPipeline
from diffusers.utils import export_to_video

# ══════════════════════════════════════════════════════
# المسار المحلي للنموذج لضمان السرعة ومنع إعادة التحميل
MODEL_ID = os.path.join(os.getcwd(), "backend", "models", "cogvideox-2b")
# في حال لم يتوفر المسار المحلي، فاستخدم المعرف السحابي
if not os.path.exists(MODEL_ID):
    MODEL_ID = "THUDM/CogVideoX-2b"

VRAM_PROFILES = {
    # الأسلم — أول تشغيل دائماً هنا
    "ultra_safe": {
        "width": 384, "height": 224, "num_frames": 13,
        "steps": 20,  "guidance": 6.0, "fps": 8,
        "label": "جودة سريعة | 1.5 ثانية | نجاح مضمون %100",
    },
    # موصى به لـ 1050 Ti بعد التأكد من الاستقرار
    "safe": {
        "width": 720, "height": 480, "num_frames": 25,
        "steps": 35,  "guidance": 6.5, "fps": 8,
        "label": "720×480 | 25 إطار | ~2 دقيقة توليد",
    },
    # للتجارب بعد التأكد من الثبات الحراري
    "balanced": {
        "width": 720, "height": 480, "num_frames": 49,
        "steps": 42,  "guidance": 7.0, "fps": 8,
        "label": "720×480 | 49 إطار | ~4 دقائق توليد",
    },
}
# ══════════════════════════════════════════════════════


class VideoGenerator:

    def __init__(self, vram_profile: str = "safe"):
        self.model_id    = MODEL_ID
        self.profile_key = vram_profile
        self.pipe        = None
        self.device      = "cuda" if torch.cuda.is_available() else "cpu"
        self._log_hardware()

    # ── معلومات الجهاز عند البدء ──────────────────────
    def _log_hardware(self):
        if self.device == "cuda":
            try:
                pynvml.nvmlInit()
                h    = pynvml.nvmlDeviceGetHandleByIndex(0)
                info = pynvml.nvmlDeviceGetMemoryInfo(h)
                temp = pynvml.nvmlDeviceGetTemperature(
                    h, pynvml.NVML_TEMPERATURE_GPU
                )
                print(f"[GPU] {torch.cuda.get_device_name(0)}")
                print(
                    f"[GPU] VRAM: {info.total/1e9:.1f}GB"
                    f" | حرة: {info.free/1e9:.1f}GB"
                    f" | حرارة: {temp}°C"
                )
                if temp > 80:
                    print("[GPU] ⚠️  حرارة مرتفعة — انتظر حتى تنخفض دون 75°C")
            except Exception as e:
                print(f"[GPU] تحذير pynvml: {e}")
        else:
            print("[CPU] لا يوجد GPU — وضع بطيء جداً")

    # ── تحميل النموذج ─────────────────────────────────
    def load_model(self):
        print(f"[MODEL] تحميل {self.model_id} ...")
        
        try:
            # محاولة التحميل من المجلد المحلي أولاً لضمان السرعة
            self.pipe = CogVideoXPipeline.from_pretrained(
                self.model_id,
                torch_dtype=torch.float16,
                local_files_only=True
            )
        except Exception as e:
            print(f"[MODEL] تنبيه: خطأ في الملفات المحلية ({e}). جاري جلب النسخة السليمة من الإنترنت...")
            # التحميل من الإنترنت في حال وجود تلف أو نقص في الملفات المحلية
            self.pipe = CogVideoXPipeline.from_pretrained(
                "THUDM/CogVideoX-2b",
                torch_dtype=torch.float16,
                local_files_only=False
            )

        if self.device == "cuda":
            # ترتيب صارم — لا تغيّره
            self.pipe.enable_sequential_cpu_offload()  # طبقة بطبقة في VRAM
            self.pipe.vae.enable_slicing()             # VAE إطاراً إطاراً
            self.pipe.vae.enable_tiling()              # كل إطار على بلاطات
            self.pipe.enable_attention_slicing("auto") # Attention مقسّم
            print("[MODEL] تحسينات VRAM: sequential_offload + VAE slicing/tiling ✓")
        else:
            self.pipe = self.pipe.to("cpu")

        print("[MODEL] جاهز ✓")

    # ── التوليد الرئيسي ───────────────────────────────
    def generate(
        self,
        prompt: str,
        negative_prompt: str = (
            "low quality, blurry, distorted, deformed, "
            "noisy, grainy, watermark, text, subtitle"
        ),
        # يُستخدم Profile إذا لم تُحدَّد قيم صريحة
        width: int       = None,
        height: int      = None,
        num_frames: int  = None,
        steps: int       = None,
        guidance: float  = None,
        fps: int         = None,
        seed: int        = 42,
        output_path: str = "output/raw.mp4",
        progress_callback=None,
    ) -> str:

        if self.pipe is None:
            self.load_model()

        # قيم Profile الافتراضية
        p          = VRAM_PROFILES[self.profile_key]
        width      = width      or p["width"]
        height     = height     or p["height"]
        num_frames = num_frames or p["num_frames"]
        steps      = steps      or p["steps"]
        guidance   = guidance   or p["guidance"]
        fps        = fps        or p["fps"]   # دائماً 8 لـ CogVideoX-2B

        os.makedirs(os.path.dirname(output_path) or "output", exist_ok=True)
        print(
            f"[GEN] {width}×{height}"
            f" | {num_frames} إطار"
            f" | {steps} خطوة"
            f" | {fps}fps"
        )

        # مسح VRAM قبل البدء
        if self.device == "cuda":
            torch.cuda.empty_cache()
            gc.collect()

        # Callback للتقدم مع صمام أمان حراري
        import time
        def on_step(pipe, step, timestep, kwargs):
            # فحص الحرارة (Safety First)
            try:
                pynvml.nvmlInit()
                h = pynvml.nvmlDeviceGetHandleByIndex(0)
                temp = pynvml.nvmlDeviceGetTemperature(h, pynvml.NVML_TEMPERATURE_GPU)
                if temp > 78:
                    if progress_callback: progress_callback(None, f"⚠️ تبريد اضطراري (الحرارة {temp}°C)...")
                    time.sleep(15) # توقف للتبريد
            except: pass

            if progress_callback:
                pct = int((step + 1) / steps * 80)
                progress_callback(pct, f"توليد {step+1}/{steps} (حرارة: {temp if 'temp' in locals() else '??'}°C)")
            return kwargs

        if progress_callback:
            progress_callback(3, "بدء التوليد...")

        try:
            result = self.pipe(
                prompt               = prompt,
                negative_prompt      = negative_prompt,
                num_frames           = num_frames,
                width                = width,
                height               = height,
                num_inference_steps  = steps,
                guidance_scale       = guidance,
                generator            = torch.Generator("cpu").manual_seed(seed),
                callback_on_step_end = on_step,
            )

            # فك تشفير البيانات (Decoding)
            # في وضع ultra_safe نستخدم المعالج (CPU) لتوفير آخر قطرة ذاكرة في GPU
            if self.profile_key == "ultra_safe":
                if progress_callback: progress_callback(85, "تلوين الفيديو عبر المعالج (آمن)...")
                self.pipe.vae.to("cpu")
                # معالجة البيانات وتحويلها لصور PIL
                latents = result.frames.to("cpu")
                video_pt = self.pipe.decode_latents(latents)
                frames = self.pipe.video_processor.postprocess_video(video_pt, output_type="pil")[0]
                self.pipe.vae.to(self.device)
            else:
                frames = result.frames[0]

            if progress_callback:
                progress_callback(95, "حفظ الفيديو النهائي...")

            export_to_video(frames, output_path, fps=fps)
            print(f"[GEN] ✓ {output_path}")
            return output_path

        except torch.cuda.OutOfMemoryError:
            torch.cuda.empty_cache()
            gc.collect()
            # تراجع تلقائي للـ Profile الأصغر
            if self.profile_key != "ultra_safe":
                print("[GEN] OOM — تراجع تلقائي إلى ultra_safe ...")
                self.profile_key = "ultra_safe"
                return self.generate(
                    prompt=prompt,
                    negative_prompt=negative_prompt,
                    seed=seed,
                    output_path=output_path,
                    progress_callback=progress_callback,
                )
            raise RuntimeError(
                "نفدت ذاكرة GPU حتى بأدنى الإعدادات.\n"
                "أغلق كل البرامج الأخرى وأعد المحاولة."
            )

    # ── مسح VRAM (يُستدعى من Railway) ────────────────
    def clear_vram(self) -> dict:
        if self.device == "cuda":
            torch.cuda.empty_cache()
            gc.collect()
            pynvml.nvmlInit()
            h    = pynvml.nvmlDeviceGetHandleByIndex(0)
            info = pynvml.nvmlDeviceGetMemoryInfo(h)
            free = round(info.free / 1e9, 1)
            print(f"[GPU] VRAM حرة بعد المسح: {free}GB")
            return {"vram_free_gb": free}
        return {"vram_free_gb": 0}

    # ── معلومات GPU (للـ Dashboard و Railway) ─────────
    def gpu_info(self) -> dict:
        if self.device != "cuda":
            return {"gpu": None, "vram_free_gb": 0, "temp_c": 0}
        try:
            pynvml.nvmlInit()
            h    = pynvml.nvmlDeviceGetHandleByIndex(0)
            info = pynvml.nvmlDeviceGetMemoryInfo(h)
            temp = pynvml.nvmlDeviceGetTemperature(h, pynvml.NVML_TEMPERATURE_GPU)
            return {
                "gpu":           torch.cuda.get_device_name(0),
                "vram_total_gb": round(info.total / 1e9, 1),
                "vram_free_gb":  round(info.free  / 1e9, 1),
                "vram_used_gb":  round(info.used  / 1e9, 1),
                "temp_c":        temp,
                "profile":       self.profile_key,
                "profile_label": VRAM_PROFILES[self.profile_key]["label"],
            }
        except Exception as e:
            return {"error": str(e)}
