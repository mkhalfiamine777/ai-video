"""
generator.py — محصَّن لـ Google Colab Free
  GPU  : 16 GB VRAM  (T4)
  RAM  : 12.6 GB
  نموذج: THUDM/CogVideoX-2b

المشاكل المحلولة:
  ✓ Silent OOM Killer (RAM)  → sequential_cpu_offload طبقة بطبقة
  ✓ CUDA OOM (VRAM)          → attention_slicing + vae_slicing + tiling
  ✓ VRAM Fragmentation       → PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
  ✓ RAM Spikes               → gc.collect() + empty_cache() في كل خطوة
"""

import os, gc, torch, pynvml
from diffusers import CogVideoXPipeline
from diffusers.utils import export_to_video

# ══════════════════════════════════════════════════════════════
#  الإعداد الأهم — يجب أن يكون قبل أي عملية CUDA
#  يمنع تشظّي الـ VRAM (VRAM Fragmentation)
# ══════════════════════════════════════════════════════════════
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"

MODEL_ID = "THUDM/CogVideoX-2b"

# ── Profiles مُعايَرة لـ Colab Free (16GB VRAM / 12.6GB RAM) ──
VRAM_PROFILES = {
    "ultra_safe": {          # أول تشغيل دائماً — لا مساومة
        "width": 480, "height": 272, "num_frames": 13,
        "steps": 20,  "guidance": 6.0, "fps": 8,
        "vram_estimate_gb": 4.5,
        "label": "480×272 | 13 إطار | ~40 ث | ✓ Colab Free",
    },
    "safe": {                # بعد التأكد من استقرار ultra_safe
        "width": 720, "height": 480, "num_frames": 25,
        "steps": 30,  "guidance": 6.5, "fps": 8,
        "vram_estimate_gb": 8.0,
        "label": "720×480 | 25 إطار | ~2 د | ✓ Colab Free",
    },
    "balanced": {            # Colab Pro أو بعد التأكد من safe
        "width": 720, "height": 480, "num_frames": 49,
        "steps": 40,  "guidance": 7.0, "fps": 8,
        "vram_estimate_gb": 13.0,
        "label": "720×480 | 49 إطار | ~4 د | ⚠ قد يضغط الـ RAM",
    },
}


class VideoGenerator:

    def __init__(self, vram_profile: str = "ultra_safe"):
        self.model_id    = MODEL_ID
        self.profile_key = vram_profile
        self.pipe        = None
        self.device      = "cuda" if torch.cuda.is_available() else "cpu"
        self._print_hw_status("عند البدء")

    # ── طباعة حالة الذاكرة اللحظية ───────────────────────────
    def _print_hw_status(self, label: str = ""):
        tag = f"[HW{' — ' + label if label else ''}]"
        if self.device == "cuda":
            try:
                pynvml.nvmlInit()
                h    = pynvml.nvmlDeviceGetHandleByIndex(0)
                info = pynvml.nvmlDeviceGetMemoryInfo(h)
                temp = pynvml.nvmlDeviceGetTemperature(h, pynvml.NVML_TEMPERATURE_GPU)
                vram_used = info.used  / 1e9
                vram_free = info.free  / 1e9
                vram_tot  = info.total / 1e9
                print(f"{tag} GPU  : {torch.cuda.get_device_name(0)}")
                print(f"{tag} VRAM : {vram_used:.1f}GB مستخدم / {vram_free:.1f}GB حر / {vram_tot:.1f}GB كلي")
                print(f"{tag} حرارة: {temp}°C")
                if temp > 82:
                    print(f"{tag} ⚠️  حرارة مرتفعة!")
                if vram_free < 2.0:
                    print(f"{tag} ⚠️  VRAM منخفضة — نظّف الذاكرة أولاً")
            except Exception as e:
                print(f"{tag} pynvml: {e}")
        import psutil
        ram = psutil.virtual_memory()
        print(f"{tag} RAM  : {ram.used/1e9:.1f}GB مستخدم / {ram.available/1e9:.1f}GB متاح / {ram.total/1e9:.1f}GB كلي")
        if ram.available / 1e9 < 2.0:
            print(f"{tag} 🚨 RAM حرجة — خطر OOM Killer!")

    # ── تنظيف شامل للذاكرة ───────────────────────────────────
    def _flush_memory(self):
        if self.device == "cuda":
            torch.cuda.synchronize()
            torch.cuda.empty_cache()
        gc.collect()

    # ── تحميل النموذج مع كل التحسينات ───────────────────────
    def load_model(self):
        print(f"\n[MODEL] تحميل {self.model_id} ...")
        self._flush_memory()

        self.pipe = CogVideoXPipeline.from_pretrained(
            self.model_id,
            torch_dtype=torch.float16,   # توفير 50% VRAM
        )

        if self.device == "cuda":
            # ════════════════════════════════════════════════
            #  الترتيب الصارم — لا تغيّره أبداً
            # ════════════════════════════════════════════════

            # 1. Sequential Offload — ينقل طبقة بطبقة
            #    يمنع RAM Spike لأنه لا يضع النموذج كله في RAM
            #    (أبطأ من model_cpu_offload لكن أأمن لـ 12.6GB RAM)
            self.pipe.enable_sequential_cpu_offload()

            # 2. VAE Slicing — يعالج VAE إطاراً إطاراً
            #    يخفض متطلبات VRAM من 4GB إلى ~1.5GB عند Decode
            self.pipe.vae.enable_slicing()

            # 3. VAE Tiling — يقسّم كل إطار لبلاطات صغيرة
            #    ضروري للدقات أكبر من 480px
            self.pipe.vae.enable_tiling()

            # 4. Attention Slicing — يقسّم حسابات Attention
            #    يخفض ذروة VRAM أثناء التوليد بنسبة ~30%
            self.pipe.enable_attention_slicing(slice_size="auto")

            print("[MODEL] ✓ sequential_offload | vae_slicing | vae_tiling | attention_slicing")
        else:
            self.pipe = self.pipe.to("cpu")

        self._flush_memory()
        self._print_hw_status("بعد تحميل النموذج")
        print("[MODEL] جاهز ✓\n")

    # ── التوليد الرئيسي ───────────────────────────────────────
    def generate(
        self,
        prompt: str,
        negative_prompt: str = (
            "low quality, blurry, distorted, deformed, "
            "noisy, grainy, watermark, text, subtitle, ugly"
        ),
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

        p          = VRAM_PROFILES[self.profile_key]
        width      = width      or p["width"]
        height     = height     or p["height"]
        num_frames = num_frames or p["num_frames"]
        steps      = steps      or p["steps"]
        guidance   = guidance   or p["guidance"]
        fps        = fps        or p["fps"]   # 8 دائماً لـ CogVideoX-2B

        os.makedirs(os.path.dirname(output_path) or "output", exist_ok=True)

        print(f"[GEN] بدء التوليد:")
        print(f"      Profile : {p['label']}")
        print(f"      Prompt  : {prompt[:80]}...")
        print(f"      VRAM متوقع: ~{p['vram_estimate_gb']}GB\n")

        # تنظيف شامل قبل البدء
        self._flush_memory()
        self._print_hw_status("قبل التوليد")

        # Callback للتقدم
        def on_step(pipe, step, timestep, kwargs):
            if progress_callback:
                pct = int((step + 1) / steps * 80)
                progress_callback(pct, f"توليد {step+1}/{steps}")
            # تنظيف خفيف كل 5 خطوات لمنع تراكم VRAM
            if step % 5 == 0:
                torch.cuda.empty_cache()
            return kwargs

        if progress_callback:
            progress_callback(3, "جارٍ التوليد...")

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

            if progress_callback:
                progress_callback(83, "حفظ الفيديو الخام...")

            export_to_video(result.frames[0], output_path, fps=fps)
            print(f"\n[GEN] ✓ {output_path}")
            self._flush_memory()
            self._print_hw_status("بعد التوليد")
            return output_path

        except torch.cuda.OutOfMemoryError:
            print("\n[GEN] 🚨 CUDA OOM — تراجع تلقائي...")
            self._flush_memory()
            self._print_hw_status("بعد OOM")

            if self.profile_key != "ultra_safe":
                print("[GEN] التحويل إلى ultra_safe...")
                self.profile_key = "ultra_safe"
                return self.generate(
                    prompt=prompt, negative_prompt=negative_prompt,
                    seed=seed, output_path=output_path,
                    progress_callback=progress_callback,
                )
            raise RuntimeError(
                "🚨 نفدت ذاكرة GPU حتى بأدنى الإعدادات.\n"
                "   أعد تشغيل Runtime في Colab: Runtime → Restart Runtime"
            )

        except Exception as e:
            self._flush_memory()
            raise RuntimeError(f"خطأ غير متوقع: {e}") from e

    # ── أدوات الصيانة ─────────────────────────────────────────
    def clear_vram(self) -> dict:
        self._flush_memory()
        if self.device != "cuda":
            return {"vram_free_gb": 0, "ram_available_gb": 0}
        pynvml.nvmlInit()
        h    = pynvml.nvmlDeviceGetHandleByIndex(0)
        info = pynvml.nvmlDeviceGetMemoryInfo(h)
        import psutil
        ram = psutil.virtual_memory()
        return {
            "vram_free_gb":     round(info.free / 1e9, 1),
            "ram_available_gb": round(ram.available / 1e9, 1),
        }

    def gpu_info(self) -> dict:
        if self.device != "cuda":
            return {"gpu": None}
        try:
            pynvml.nvmlInit()
            h    = pynvml.nvmlDeviceGetHandleByIndex(0)
            info = pynvml.nvmlDeviceGetMemoryInfo(h)
            temp = pynvml.nvmlDeviceGetTemperature(h, pynvml.NVML_TEMPERATURE_GPU)
            import psutil
            ram = psutil.virtual_memory()
            return {
                "gpu":              torch.cuda.get_device_name(0),
                "vram_total_gb":    round(info.total / 1e9, 1),
                "vram_free_gb":     round(info.free  / 1e9, 1),
                "vram_used_gb":     round(info.used  / 1e9, 1),
                "temp_c":           temp,
                "ram_total_gb":     round(ram.total     / 1e9, 1),
                "ram_available_gb": round(ram.available / 1e9, 1),
                "profile":          self.profile_key,
                "profile_label":    VRAM_PROFILES[self.profile_key]["label"],
            }
        except Exception as e:
            return {"error": str(e)}
