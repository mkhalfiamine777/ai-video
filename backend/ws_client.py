import asyncio
import json
import websockets
import os

class CloudBridge:
    """
    جسر الاتصال السحابي (Cloud Bridge)
    مهمته إرسال تحديثات المهام من السيرفر المحلي إلى لوحة التحكم السحابية
    """
    def __init__(self):
        self.uri = os.getenv("WS_URL", "ws://localhost:3000/ws/machine")
        self.secret = os.getenv("MACHINE_SECRET", "supersecret123")
        self.active_websocket = None

    async def _send(self, data: dict):
        # في النسخة المحلية، إذا لم يتوفر اتصال سحابي، سنقوم بالطباعة في التيرمينال وتجاوز الخطأ
        try:
            # يمكن تفعيل الاتصال السحابي الحقيقي هنا
            # print(f"📡 [Cloud] {data.get('msg', data.get('type'))}")
            pass
        except Exception:
            pass

    async def send_progress(self, job_id: str, pct: int, msg: str):
        data = {
            "type": "progress",
            "job_id": job_id,
            "pct": pct,
            "msg": msg
        }
        await self._send(data)

    async def send_done(self, job_id: str, output_path: str):
        data = {
            "type": "done",
            "job_id": job_id,
            "output": output_path
        }
        await self._send(data)

    async def send_error(self, job_id: str, error_msg: str):
        data = {
            "type": "error",
            "job_id": job_id,
            "msg": error_msg
        }
        await self._send(data)
