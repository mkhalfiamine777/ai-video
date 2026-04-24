import os
import gc
import torch
from diffusers import LTXPipeline
from diffusers.utils import export_to_video

class VideoGenerator:
    def __init__(self, model_id="Lightricks/LTX-Video", is_4gb=True):
        self.model_id = model_id
        self.is_4gb = is_4gb
        self.pipe = None

    def load_model(self):
        if self.pipe is None:
            print(f"[{self.model_id}] جاري تحميل النموذج للذاكرة...")
            self.pipe = LTXPipeline.from_pretrained(
                self.model_id,
                torch_dtype=torch.bfloat16
            )
            
            # --- حماية ثلاثية الأبعاد للذاكرة الضعيفة (4GB VRAM) ---
            if self.is_4gb:
                print("🛡️ تفعيل وضع الحماية القصوى لكرت الـ 4GB VRAM")
                self.pipe.enable_model_cpu_offload() # نقل الطبقات غير النشطة للرام العادي
                if hasattr(self.pipe, 'vae') and self.pipe.vae is not None:
                    self.pipe.vae.enable_slicing()   # معالجة الصور شرائح
                    self.pipe.vae.enable_tiling()    # تقسيم المعالجة لمربعات صغيرة
            else:
                self.pipe.to("cuda")

    def generate(self, prompt, negative_prompt="", num_inference_steps=30, progress_callback=None):
        self.load_model()
        print(f"\n🎬 بدء التصوير للمشهد: {prompt[:50]}...")
        
        # تحديث لوحة التحكم أثناء التوليد
        def callback(pipe, step_index, timestep, callback_kwargs):
            if progress_callback:
                progress_callback(step_index, num_inference_steps)
            return callback_kwargs

        with torch.no_grad():
            video = self.pipe(
                prompt=prompt,
                negative_prompt=negative_prompt,
                num_frames=49, # 2 ثانية بمعدل 24 إطار في الثانية
                width=512,
                height=320,
                num_inference_steps=num_inference_steps,
                callback_on_step_end=callback
            ).frames[0]
            
        os.makedirs("output", exist_ok=True)
        raw_output_path = "output/raw_generated.mp4"
        export_to_video(video, raw_output_path, fps=24)
        
        # تنظيف مساحة الكارت فوراً لمنع الانهيار للثواني القادمة
        gc.collect()
        torch.cuda.empty_cache()
        return raw_output_path
