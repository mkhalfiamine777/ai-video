import subprocess
import shutil
import os
import imageio_ffmpeg

class VideoEncoder:
    """ترميز الفيديو النهائي بأعلى جودة باستخدام NVENC أو CPU fallback"""
    
    PRESETS = {
        "4K_60fps":    {"resolution": "3840:2160", "fps": 60,  "bitrate": "35M", "codec": "hevc_nvenc"},
        "4K_30fps":    {"resolution": "3840:2160", "fps": 30,  "bitrate": "20M", "codec": "hevc_nvenc"},
        "2K_60fps":    {"resolution": "2560:1440", "fps": 60,  "bitrate": "16M", "codec": "hevc_nvenc"},
        "1080p_60fps": {"resolution": "1920:1080", "fps": 60,  "bitrate": "10M", "codec": "hevc_nvenc"},
        "1080p_30fps": {"resolution": "1920:1080", "fps": 30,  "bitrate": "6M",  "codec": "h264_nvenc"},
    }
    
    def __init__(self):
        self.ffmpeg_path = self._get_ffmpeg_path()
        self.has_nvenc = self._check_nvenc()
        
    def _get_ffmpeg_path(self) -> str:
        """جلب مسار FFmpeg الحقيقي من بيئة بايثون أو النظام"""
        path = shutil.which("ffmpeg")
        if not path:
            try:
                path = imageio_ffmpeg.get_ffmpeg_exe()
            except ImportError:
                path = "ffmpeg"
        return path

    def _check_nvenc(self) -> bool:
        try:
            result = subprocess.run(
                [self.ffmpeg_path, "-encoders"], capture_output=True, text=True
            )
            return "hevc_nvenc" in result.stdout
        except Exception:
            return False
    
    def encode(
        self,
        input_path: str,
        output_path: str,
        preset_name: str = "4K_30fps",
        audio_path: str = None,
        progress_callback=None,
    ) -> str:
        preset = self.PRESETS.get(preset_name, self.PRESETS["1080p_30fps"])
        
        # fallback إلى CPU إن لم يتوفر NVENC
        codec = preset["codec"] if self.has_nvenc else preset["codec"].replace("_nvenc", "").replace("hevc", "libx265").replace("h264", "libx264")
        
        cmd = [
            self.ffmpeg_path, "-y",
            "-i", input_path,
        ]
        
        if audio_path:
            cmd += ["-i", audio_path]
        
        cmd += [
            "-vf", f"scale={preset['resolution']}:flags=lanczos",
            "-c:v", codec,
            "-b:v", preset["bitrate"],
            "-r", str(preset["fps"]),
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
        ]
        
        if self.has_nvenc:
            cmd += ["-preset", "p7", "-rc", "vbr", "-cq", "19"]
        else:
            cmd += ["-preset", "slow", "-crf", "18"]
        
        if audio_path:
            cmd += ["-c:a", "aac", "-b:a", "192k"]
        
        cmd.append(output_path)
        
        print(f"[FFMPEG] {'NVENC' if self.has_nvenc else 'CPU'} | {preset_name}")
        subprocess.run(cmd, check=True)
        
        if progress_callback:
            progress_callback(100, "اكتمل الترميز!")
        
        return output_path

    def get_video_info(self, path: str) -> dict:
        """معلومات الفيديو (دقة، مدة، FPS)"""
        cmd = ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_streams", path]
        result = subprocess.run(cmd, capture_output=True, text=True)
        import json
        data = json.loads(result.stdout)
        vs = next((s for s in data["streams"] if s["codec_type"] == "video"), {})
        return {
            "width": vs.get("width", 0),
            "height": vs.get("height", 0),
            "fps": self._parse_fps(vs.get("r_frame_rate", "0/1")),
            "duration": float(vs.get("duration", 0)),
        }

    @staticmethod
    def _parse_fps(rate_str: str) -> float:
        """تحويل r_frame_rate (مثل '30/1') لرقم عشري بدون eval"""
        try:
            if "/" in rate_str:
                num, den = rate_str.split("/", 1)
                return float(num) / float(den) if float(den) != 0 else 0.0
            return float(rate_str)
        except (ValueError, ZeroDivisionError):
            return 0.0
