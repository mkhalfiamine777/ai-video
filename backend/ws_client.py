import asyncio
import json
import websockets
import os
import requests
from utils.logging_config import setup_logger

logger = setup_logger("CloudBridge")

class CloudBridge:
    """
    جسر الاتصال السحابي (Cloud Bridge) - النسخة المطورة v3.0
    يدعم الاستماع للأوامر (Full-Duplex) وإرسال التحديثات.
    """
    def __init__(self):
        self.uri = os.getenv("WS_URL") or "ws://localhost:3000/ws/machine"
        self.secret = os.getenv("MACHINE_SECRET")
        self.local_api = f"http://localhost:{os.getenv('ENGINE_PORT', 8000)}"
        self.active_websocket = None

    async def connect_and_listen(self):
        """الاتصال بالسحابة وبدء حلقة الاستماع الدائمة"""
        connector_uri = f"{self.uri}?secret={self.secret}"
        while True:
            try:
                async with websockets.connect(connector_uri) as ws:
                    self.active_websocket = ws
                    logger.info("✅ Connected to Cloud Hub. Listening for commands...")
                    async for message in ws:
                        await self._handle_command(message)
            except Exception as e:
                self.active_websocket = None
                logger.error(f"Cloud Bridge connection lost. Retrying in 5s... ({e})")
                await asyncio.sleep(5)

    async def _handle_command(self, message):
        """معالجة الأوامر القادمة من Go (مثل التوليد أو الإلغاء)"""
        try:
            data = json.loads(message)
            cmd = data.get("cmd")
            
            if cmd == "generate":
                job_id = data.get("job_id")
                payload = data.get("payload")
                logger.info(f"🚀 Received Cloud Command: Generate [Job ID: {job_id}]")
                
                # إرسال الطلب للمحرك المحلي (FastAPI)
                # ملاحظة: الـ payload قادم كـ JSON String من Go
                try:
                    actual_payload = json.loads(payload) if isinstance(payload, str) else payload
                    resp = requests.post(f"{self.local_api}/generate", json=actual_payload)
                    if resp.status_code == 202:
                        logger.info(f"✅ Job {job_id} effectively triggered locally.")
                    else:
                        logger.error(f"❌ Local engine rejected job: {resp.text}")
                except Exception as inner_e:
                    logger.error(f"Payload parsing failed for job {job_id}: {inner_e}")
            
            elif data.get("type") == "ping":
                await self._send({"type": "pong"})

        except Exception as e:
            logger.error(f"Error in command processor: {e}")

    async def _send(self, data: dict):
        """إرسال البيانات للسحابة (يجب أن يكون الاتصال نشطاً)"""
        if self.active_websocket:
            try:
                await self.active_websocket.send(json.dumps(data))
            except Exception as e:
                logger.error(f"Failed to send packet to cloud: {e}")

    async def send_progress(self, job_id, pct, msg):
        await self._send({"type": "progress", "job_id": job_id, "pct": pct, "msg": msg})

    async def send_done(self, job_id, output):
        await self._send({"type": "done", "job_id": job_id, "output": output})

    async def send_error(self, job_id, err):
        await self._send({"type": "error", "job_id": job_id, "msg": err})
