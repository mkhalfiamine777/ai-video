# 🛠️ خطة الإصلاح الجراحية — AI Video Generator
**Engineering Remediation Plan — Surgical Execution Guide**

| | |
|---|---|
| **الإصدار** | 1.0 |
| **التاريخ** | 1 مايو 2026 |
| **المرجع** | `AI_Video_Comprehensive_Review_2026-05-01.md` |
| **الجمهور** | المهندس المسؤول عن التنفيذ |
| **المدة الإجمالية** | 21 يوم عمل (3 أسابيع كاملة) |
| **النتيجة المتوقعة** | نظام production-ready مع CI/CD، اختبارات، أمان |

---

## 📖 كيف تستعمل هذه الوثيقة

1. **اقرأ المرحلة الحالية فقط** — كل مرحلة مستقلة. لا تقفز للأمام.
2. **لكل مهمة:** افتح الملف المذكور، طبّق التغيير، شغّل أمر التحقق.
3. **لا تنتقل للمهمة التالية حتى ينجح أمر التحقق.**
4. **في نهاية كل مرحلة:** نفّذ Exit Criteria بالكامل قبل الانتقال للمرحلة التالية.
5. **Commit بعد كل مهمة** برسالة `[المرحلة.المهمة] الوصف` (مثال: `[1.3] Unify profiles across all layers`).

### رموز الأولوية
- 🔴 **قاتل (Blocker):** بدونه النظام لا يعمل
- 🟠 **حرج (Critical):** ثغرة أمنية أو خطأ خطير
- 🟡 **مهم (Important):** يحسّن الجودة أو الصيانة
- 🟢 **تحسين (Nice-to-have):** قيمة مضافة

### تقدير الوقت
الأوقات المذكورة لمهندس متوسط الخبرة. اضرب في 1.5 لو الفريق غير معتاد على الـ stack.

---

## 🗺️ خارطة المراحل

| المرحلة | الهدف | المدة | الحالة |
|---|---|---|---|
| **المرحلة 1** | إصلاح الـ Show-stoppers — النظام يعمل end-to-end | 1 يوم | ⬜ |
| **المرحلة 2** | تأمين Authentication & Secrets | 3 أيام | ⬜ |
| **المرحلة 3** | تنظيف الكود + CI/CD | 1 يوم | ⬜ |
| **المرحلة 4** | اختبارات حقيقية (60%+ coverage) | 3 أيام | ⬜ |
| **المرحلة 5** | الأداء والاعتمادية (S3, Queue) | 5 أيام | ⬜ |
| **المرحلة 6** | تحصين الإنتاج (Observability, Security Headers) | 5 أيام | ⬜ |
| **المرحلة 7** | التوثيق والإطلاق | 3 أيام | ⬜ |

---

# 🚨 المرحلة 1 — إصلاح الـ Show-stoppers

> **الهدف:** يصل المستخدم إلى video مولَّد بعد click واحد، عبر النظام الكامل (Frontend → Cloud → Engine).
> **المدة:** 1 يوم عمل (~6-8 ساعات)
> **حرج:** بدون هذه المرحلة، أي عرض للمستثمر/العميل مستحيل.

## مهمة 1.1 🔴 — إصلاح endpoint الـ download المفقود

**الموقع:** `backend/api/routes.py`
**الوقت:** 30 دقيقة
**السبب:** الـ frontend يستدعي `GET /download/{id}` وهو غير موجود → الفيديو لا يظهر أبداً.

### قبل
```python
# في backend/api/routes.py - بعد @router.get("/health")
# لا يوجد endpoint للـ download
```

### بعد
أضف هذه الـ imports في أعلى الملف (بعد الـ imports الموجودة):
```python
from fastapi import Response
```

ثم أضف هذا الـ endpoint بعد دالة `health()` مباشرة:
```python
@router.get("/download/{job_id}")
async def download(job_id: str):
    """تحميل الفيديو المُولَّد كملف MP4 (streaming)."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    job = jobs[job_id]
    if job["status"] != JobStatus.done:
        raise HTTPException(status_code=409, detail="Video not ready yet")

    if not job.get("video_b64"):
        raise HTTPException(status_code=404, detail="Video data missing")

    video_bytes = base64.b64decode(job["video_b64"])
    return Response(
        content=video_bytes,
        media_type="video/mp4",
        headers={
            "Content-Disposition": f'attachment; filename="{job_id}.mp4"',
            "Cache-Control": "private, max-age=3600",
        },
    )
```

### إضافة لاحقة في نفس المهمة — تخفيف status response
الـ `/status` يجب ألّا يعيد `video_b64` (50 MB في كل polling). عدّل `JobResponse` في `backend/api/models.py`:

**قبل:**
```python
class JobResponse(BaseModel):
    job_id: str
    status: JobStatus
    progress: int = 0
    current_step: int = 0
    total_steps: int = 0
    elapsed_sec: float = 0
    error: Optional[str] = None
    video_b64: Optional[str] = None   # base64 MP4
```

**بعد:**
```python
class JobResponse(BaseModel):
    job_id: str
    status: JobStatus
    progress: int = 0
    current_step: int = 0
    total_steps: int = 0
    elapsed_sec: float = 0
    error: Optional[str] = None
    # ⚠️ video_b64 محذوف عن قصد. استعمل GET /download/{job_id} لجلب الفيديو.
    video_available: bool = False
```

ثم في `routes.py`، تعديل `_run_job_wrapper` لتعيين `video_available`:
**ابحث عن:**
```python
job["video_b64"] = base64.b64encode(buf.read()).decode()
job["status"] = JobStatus.done
```
**استبدلها بـ:**
```python
job["video_b64"] = base64.b64encode(buf.read()).decode()
job["status"] = JobStatus.done
job["video_available"] = True
```

وفي `status` و `generate` endpoints، احذف `video_b64` من الـ response عبر إضافة:
```python
@router.get("/status/{job_id}", response_model=JobResponse)
async def status(job_id: str):
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    job_data = {k: v for k, v in jobs[job_id].items() if k != "video_b64"}
    return JobResponse(job_id=job_id, **job_data)
```

### أمر التحقق
```bash
cd backend
uvicorn main:app --port 8000 &
sleep 5
curl -X POST http://localhost:8000/generate \
  -H "Content-Type: application/json" \
  -d '{"prompt":"test cat","profile":"ultra_safe"}'
# نسخ job_id من الرد
curl http://localhost:8000/status/<JOB_ID>
# يجب ألا يحوي video_b64 في الرد
curl -I http://localhost:8000/download/<JOB_ID>
# يجب أن يرجع 404 إذا الوظيفة غير منتهية، أو 200 + Content-Type: video/mp4
```

### ✅ معيار النجاح
- `GET /status/{id}` لا يحوي `video_b64` في JSON
- `GET /download/{id}` يرجع `video/mp4` عند `status=done`
- `GET /download/{id}` يرجع 409 عند `status=running`

---

## مهمة 1.2 🔴 — توحيد اسم حقل الـ profile

**الموقع:** `frontend/src/App.jsx` (سطر 78)
**الوقت:** 15 دقيقة
**السبب:** Frontend يرسل `vram_profile` لكن Backend يتوقع `profile`. Pydantic يتجاهل الحقل ويستخدم default، فاختيار المستخدم لا يُحترم.

### قبل
```javascript
body: JSON.stringify({
  prompt,
  vram_profile: quality
})
```

### بعد
```javascript
body: JSON.stringify({
  prompt,
  profile: quality  // ✅ يطابق Pydantic GenerateRequest.profile
})
```

### أمر التحقق
```bash
# شغّل backend
cd backend && uvicorn main:app --port 8000 &

# شغّل frontend
cd frontend && npm run dev &

# افتح المتصفح، DevTools → Network
# اضغط زر التوليد، تحقق من الـ POST request body
# يجب أن يحوي "profile": "balanced" وليس "vram_profile"
```

### ✅ معيار النجاح
- في DevTools → Network → POST /generate → Request Payload يحوي `profile` فقط
- اختيار المستخدم في الـ select ينعكس على الـ payload المرسل

---

## مهمة 1.3 🔴 — توحيد قائمة الـ profiles بين الطبقات الثلاث

**الموقع:** ثلاثة ملفات
**الوقت:** 45 دقيقة
**السبب:** Frontend, Go, Python كلها تحوي قوائم مختلفة. `4K_30fps` في Go وParthon لا يحويها → 422 error مضمون.

### القرار: المرحلة الحالية تدعم فقط `ultra_safe` و `balanced`. أي شيء آخر مؤجَّل.

### الموقع 1: `frontend/src/App.jsx`

**قبل:**
```javascript
<select className="select-box" value={quality} ...>
  <option value="balanced">جودة عالية (1080p)</option>
  <option value="safe">جودة متوسطة (720p)</option>
  <option value="ultra_safe">معاينة فورية (Fast)</option>
</select>
```

**بعد:**
```javascript
<select className="select-box" value={quality} ...>
  <option value="balanced">جودة عالية (480p · 17 إطار)</option>
  <option value="ultra_safe">معاينة سريعة (320p · 9 إطارات)</option>
</select>
```

### الموقع 2: `frontend/src/store/useStore.js`

**قبل:**
```javascript
quality: 'safe',
```

**بعد:**
```javascript
quality: 'ultra_safe',
```

### الموقع 3: `cloud/handlers/api.go`

**قبل:**
```go
type GenerateRequest struct {
    Prompt          string `json:"prompt" validate:"required,min=3,max=500"`
    NegativePrompt  string `json:"negative_prompt" validate:"max=500"`
    Profile         string `json:"profile" validate:"required,oneof=4K_30fps ultra_safe balanced"`
    Seed            int    `json:"seed"`
    FPS             int    `json:"fps" validate:"min=4,max=60"`
}
```

**بعد:**
```go
type GenerateRequest struct {
    Prompt          string `json:"prompt" validate:"required,min=3,max=500"`
    NegativePrompt  string `json:"negative_prompt" validate:"max=500"`
    Profile         string `json:"profile" validate:"required,oneof=ultra_safe balanced"`
    Seed            int    `json:"seed"`
    FPS             int    `json:"fps" validate:"min=4,max=24"`  // يطابق Python (4-24)
}
```

**ابحث في نفس الملف عن:**
```go
if req.Profile == "" {
    req.Profile = "4K_30fps"
}
if req.FPS == 0 {
    req.FPS = 24
}
```

**استبدلها بـ:**
```go
if req.Profile == "" {
    req.Profile = "ultra_safe"  // الافتراضي الآمن
}
if req.FPS == 0 {
    req.FPS = 8  // يطابق DEFAULT للـ ultra_safe في Python
}
```

### أمر التحقق
```bash
# Go
cd cloud && go build ./... && go vet ./...

# Python
cd backend && python -c "from api.models import GenerateRequest; \
  GenerateRequest(prompt='test', profile='ultra_safe'); \
  GenerateRequest(prompt='test', profile='balanced'); \
  print('OK')"

# Frontend
cd frontend && npm run lint
```

### ✅ معيار النجاح
- جميع الأوامر أعلاه تنجح بدون أخطاء
- `grep -r "4K_30fps" .` لا يرجع نتائج (إلا في الوثائق)
- `grep -r "\"safe\"" frontend/src/` لا يرجع نتائج

---

## مهمة 1.4 🔴 — استبدال requests بـ httpx async

**الموقع:** `backend/ws_client.py` و `backend/requirements.txt`
**الوقت:** 30 دقيقة
**السبب:** `requests.post` تزامني داخل `_handle_command` async يحجب event loop ويوقف ping/pong مع Cloud Hub، فتقطع السحابة الاتصال خلال 30 ثانية.

### الخطوة 1: إضافة httpx للـ requirements

**`backend/requirements.txt`** — أضف سطراً:
```
httpx>=0.27.0
```

ثم:
```bash
cd backend && pip install -r requirements.txt
```

### الخطوة 2: تعديل `ws_client.py`

**قبل:**
```python
import asyncio
import json
import websockets
import os
import requests
from utils.logging_config import setup_logger

logger = setup_logger("CloudBridge")

class CloudBridge:
    def __init__(self):
        self.uri = os.getenv("WS_URL") or "ws://localhost:3000/ws/machine"
        self.secret = os.getenv("MACHINE_SECRET")
        self.local_api = f"http://localhost:{os.getenv('ENGINE_PORT', 8000)}"
        self.active_websocket = None
```

**بعد:**
```python
import asyncio
import json
import websockets
import os
import httpx
from utils.logging_config import setup_logger

logger = setup_logger("CloudBridge")

class CloudBridge:
    def __init__(self):
        self.uri = os.getenv("WS_URL") or "ws://localhost:3000/ws/machine"
        self.secret = os.getenv("MACHINE_SECRET")
        self.local_api = f"http://localhost:{os.getenv('ENGINE_PORT', 8000)}"
        self.active_websocket = None
        # ✅ AsyncClient مشترك يدير connection pooling
        self.http = httpx.AsyncClient(timeout=10.0)

    async def close(self):
        """Cleanup on shutdown."""
        await self.http.aclose()
```

### الخطوة 3: تعديل `_handle_command`

**ابحث في `_handle_command` عن:**
```python
try:
    actual_payload = json.loads(payload) if isinstance(payload, str) else payload
    resp = requests.post(f"{self.local_api}/generate", json=actual_payload)
    if resp.status_code == 202:
        logger.info(f"✅ Job {job_id} effectively triggered locally.")
    else:
        logger.error(f"❌ Local engine rejected job: {resp.text}")
except Exception as inner_e:
    logger.error(f"Payload parsing failed for job {job_id}: {inner_e}")
```

**استبدلها بـ:**
```python
try:
    actual_payload = json.loads(payload) if isinstance(payload, str) else payload
    resp = await self.http.post(
        f"{self.local_api}/generate",
        json=actual_payload,
    )
    if resp.status_code == 202:
        logger.info(f"✅ Job {job_id} effectively triggered locally.")
    else:
        logger.error(f"❌ Local engine rejected job ({resp.status_code}): {resp.text}")
except httpx.RequestError as inner_e:
    logger.error(f"HTTP error dispatching job {job_id}: {inner_e}")
except Exception as inner_e:
    logger.error(f"Payload parsing failed for job {job_id}: {inner_e}")
```

### الخطوة 4: تنظيف عند shutdown في `main.py`

**ابحث في `backend/main.py` عن:**
```python
@app.on_event("startup")
async def startup_event():
```

**أضف بعد دالة startup كاملة:**
```python
@app.on_event("shutdown")
async def shutdown_event():
    logger.info("🛑 Shutdown sequence initiated...")
    # سيتم تحديث هذا في المرحلة 3 لاستخدام lifespan
```

> **ملاحظة:** `@app.on_event` deprecated في FastAPI 0.110+. سيُستبدل بـ `lifespan` في المرحلة 3.

### أمر التحقق
```bash
cd backend
python -c "from ws_client import CloudBridge; b = CloudBridge(); print('imports OK')"
# يجب ألا يكون هناك ImportError لـ httpx

# تشغيل وحدة:
python -c "
import asyncio
from ws_client import CloudBridge
b = CloudBridge()
print('http client:', type(b.http).__name__)
asyncio.run(b.http.aclose())
print('OK')
"
```

### ✅ معيار النجاح
- `import requests` لم يعد موجوداً في `ws_client.py`
- الكود يستعمل `await self.http.post(...)`
- لا warnings عن `RuntimeWarning: coroutine was never awaited`

---

## مهمة 1.5 🔴 — إصلاح dependencies الجذر (Dockerfile)

**الموقع:** `requirements.txt` (الجذر)
**الوقت:** 10 دقائق
**السبب:** Dockerfile ينسخ `requirements.txt` الجذر ويبني `backend/`. لكن الجذر يفتقد `psutil` و `optimum-quanto` المستعملان في `engine/generator.py`.

### الحل المُختار: حذف requirements.txt الجذر، تعديل Dockerfile ليستعمل backend/requirements.txt

**في `Dockerfile`** — استبدل:
```dockerfile
# تثبيت بقية المتطلبات
COPY requirements.txt .
RUN pip3 install --no-cache-dir -r requirements.txt
```

**بـ:**
```dockerfile
# تثبيت متطلبات الـ backend (المصدر الوحيد للحقيقة)
COPY backend/requirements.txt .
RUN pip3 install --no-cache-dir -r requirements.txt
```

### ثم احذف `requirements.txt` الجذر:
```bash
rm requirements.txt
```

### تأكد من `backend/requirements.txt` كامل
افتح `backend/requirements.txt` وتأكد من احتوائه:
```
diffusers>=0.27
transformers
accelerate
imageio
imageio-ffmpeg
fastapi
uvicorn[standard]
psutil
pydantic>=2
optimum-quanto
safetensors
torch>=2.2
sentencepiece
httpx>=0.27.0
websockets>=13.0
numpy
```

### أمر التحقق
```bash
# اختبار محلي بدون Docker
cd backend
pip install -r requirements.txt --dry-run
echo "Exit code: $?"  # يجب أن يكون 0

# اختبار Docker (لو متاح)
cd ..
docker build -t ai-video-test .
# يجب أن ينجح حتى المرحلة COPY . . على الأقل
```

### ✅ معيار النجاح
- لا يوجد `requirements.txt` في الجذر
- `Dockerfile` يستعمل `backend/requirements.txt`
- `pip install -r backend/requirements.txt` ينجح في environment نظيف

---

## مهمة 1.6 🔴 — إصلاح اختبارات الـ Generator المكسورة

**الموقع:** `backend/tests/test_generator.py` و `test_models.py`
**الوقت:** 20 دقيقة
**السبب:** الاختبارات تفحص `4K_30fps` و `status="initializing"` — كلاهما لا يطابق الكود الفعلي. أي CI سيفشل.

### استبدل محتوى `backend/tests/test_generator.py` بالكامل بـ:
```python
import pytest
from engine.generator import VideoGenerator, VRAM_PROFILES, DEFAULT_PROFILE


def test_generator_initialization():
    """المولد يبدأ بدون تحميل النموذج."""
    gen = VideoGenerator()
    assert gen.model_id == "THUDM/CogVideoX-2b"
    assert gen.pipe is None  # لم يُحمَّل بعد


def test_vram_profiles_structure():
    """التأكد من وجود البروفايلات المدعومة وصحة بنيتها."""
    expected_profiles = {"ultra_safe", "balanced"}
    assert set(VRAM_PROFILES.keys()) == expected_profiles

    for name, cfg in VRAM_PROFILES.items():
        assert "width" in cfg
        assert "height" in cfg
        assert "num_frames" in cfg
        assert "num_inference_steps" in cfg
        assert "guidance_scale" in cfg
        assert "fps" in cfg
        assert cfg["num_inference_steps"] > 0
        assert cfg["fps"] in range(4, 25)


def test_default_profile_is_valid():
    """البروفايل الافتراضي يجب أن يكون موجوداً."""
    assert DEFAULT_PROFILE in VRAM_PROFILES


def test_health_check_unloaded():
    """فحص الصحة قبل تحميل النموذج يرجع mocked_loaded=False."""
    gen = VideoGenerator()
    health = gen.health()
    assert health["model_loaded"] is False
    assert "ram_used_gb" in health
    assert "vram_used_gb" in health
    assert "profiles" in health
    # كل profile موجود في الـ health response
    assert set(health["profiles"].keys()) == set(VRAM_PROFILES.keys())
```

### استبدل محتوى `backend/tests/test_models.py` بـ:
```python
import pytest
from pydantic import ValidationError
from api.models import GenerateRequest, JobStatus, JobResponse


def test_generate_request_minimal():
    """طلب صحيح بأقل المعطيات."""
    req = GenerateRequest(prompt="A beautiful sunset")
    assert req.prompt == "A beautiful sunset"
    assert req.profile == "ultra_safe"  # الافتراضي
    assert req.fps == 8
    assert req.seed == 42


def test_generate_request_full():
    """طلب كامل بكل المعطيات."""
    req = GenerateRequest(
        prompt="A cat surfing",
        negative_prompt="blurry",
        profile="balanced",
        seed=123,
        fps=12,
    )
    assert req.profile == "balanced"
    assert req.fps == 12
    assert req.seed == 123


def test_generate_request_short_prompt_rejected():
    """prompt أقل من 3 محارف مرفوض."""
    with pytest.raises(ValidationError):
        GenerateRequest(prompt="hi")


def test_generate_request_long_prompt_rejected():
    """prompt أكثر من 500 محرف مرفوض."""
    with pytest.raises(ValidationError):
        GenerateRequest(prompt="x" * 501)


def test_generate_request_fps_bounds():
    """fps خارج المجال [4, 24] مرفوض."""
    with pytest.raises(ValidationError):
        GenerateRequest(prompt="test", fps=3)
    with pytest.raises(ValidationError):
        GenerateRequest(prompt="test", fps=25)


def test_job_status_enum_values():
    """التأكد من قيم JobStatus."""
    assert JobStatus.queued.value == "queued"
    assert JobStatus.running.value == "running"
    assert JobStatus.done.value == "done"
    assert JobStatus.failed.value == "failed"


def test_job_response_no_video_b64():
    """JobResponse لا يحوي video_b64 (تم حذفه في مهمة 1.1)."""
    fields = JobResponse.model_fields.keys()
    assert "video_b64" not in fields
    assert "video_available" in fields
```

### حذف الاختبار الفارغ
```bash
rm backend/tests/test_bridge.py
```
سنُعيد كتابته في المرحلة 4 بشكل حقيقي.

### أمر التحقق
```bash
cd backend
pytest tests/ -v
# يجب أن تنجح جميع الاختبارات
```

### ✅ معيار النجاح
- `pytest backend/tests/` يخرج بـ "X passed, 0 failed"
- لا اختبار يحوي `pass` فارغ أو `assert True` تافهاً
- الاختبارات تطابق الـ API الحقيقي

---

## مهمة 1.7 🔴 — تصحيح frontend ليستخدم /download

**الموقع:** `frontend/src/App.jsx`
**الوقت:** 20 دقيقة
**السبب:** بعد مهمة 1.1، الـ status لم يعد يحوي `video_b64`. الـ frontend يحتاج تحديث ليتبع المنطق الجديد.

### الكود في `App.jsx` (دالة `pollStatus`)

**ابحث عن:**
```javascript
if (data.status === "done") {
  clearInterval(pollInterval.current)
  try {
    const videoRes = await fetch(`${BACKEND_URL}/download/${id}`, {
      headers: { "Bypass-Tunnel-Reminder": "true" }
    })
    if (videoRes.ok) {
      const blob = await videoRes.blob()
      setVideoSrc(URL.createObjectURL(blob))
    }
  } catch (e) {
    console.error("فشل جلب الفيديو:", e)
  }
  jobDone()
}
```

هذا الكود **سليم بالفعل** بعد مهمة 1.1! `download` endpoint موجود الآن. لكن نضيف معالجة أفضل للأخطاء:

**استبدله بـ:**
```javascript
if (data.status === "done") {
  clearInterval(pollInterval.current)
  if (!data.video_available) {
    jobError("اكتمل التوليد لكن الفيديو غير متاح. أعد المحاولة.")
    return
  }
  try {
    const videoRes = await fetch(`${BACKEND_URL}/download/${id}`, {
      headers: { "Bypass-Tunnel-Reminder": "true" }
    })
    if (!videoRes.ok) {
      throw new Error(`فشل تحميل الفيديو (${videoRes.status})`)
    }
    const blob = await videoRes.blob()
    setVideoSrc(URL.createObjectURL(blob))
    jobDone()
  } catch (e) {
    console.error("فشل جلب الفيديو:", e)
    jobError(`فشل تحميل الفيديو: ${e.message}`)
  }
}
```

أيضاً غيّر التعامل مع `data.status === "error"` ليطابق Python (الـ status هو `failed` وليس `error`):

**ابحث عن:**
```javascript
} else if (data.status === "error") {
  clearInterval(pollInterval.current)
  jobError(data.message || "فشل التوليد لسبب غير معروف")
}
```

**استبدله بـ:**
```javascript
} else if (data.status === "failed") {
  clearInterval(pollInterval.current)
  jobError(data.error || data.message || "فشل التوليد لسبب غير معروف")
}
```

> ملاحظة: في Python `JobStatus.failed = "failed"` لكن في Go `status='error'`. هذا تباين آخر يجب توحيده. للحاسم، سنستعمل `failed` في الجانبين. أنظر مهمة 1.8.

### أمر التحقق
```bash
cd frontend && npm run lint
# لا أخطاء
```

### ✅ معيار النجاح
- `App.jsx` يستعمل `data.status === "failed"` (وليس `"error"`)
- `App.jsx` يفحص `data.video_available` قبل محاولة التحميل

---

## مهمة 1.8 🟠 — توحيد قيم JobStatus بين Go و Python

**الموقع:** `cloud/db/postgres.go`
**الوقت:** 15 دقيقة
**السبب:** Python يستعمل `failed` لكن Go يستعمل `error`. الـ frontend سيتلقى قيمتين مختلفتين حسب المسار.

### في `cloud/db/postgres.go`

**ابحث عن:**
```go
func (d *DB) UpdateJobError(id, errMsg string) {
    if d.pool == nil { return }
    d.pool.Exec(context.Background(),
        `UPDATE jobs SET status='error',message=$1,updated_at=NOW() WHERE id=$2`, errMsg, id)
}
```

**استبدلها بـ:**
```go
func (d *DB) UpdateJobError(id, errMsg string) {
    if d.pool == nil { return }
    d.pool.Exec(context.Background(),
        `UPDATE jobs SET status='failed',message=$1,updated_at=NOW() WHERE id=$2`, errMsg, id)
}
```

### في `cloud/handlers/ws_hub.go`

**ابحث عن:**
```go
case "error":
    hub.db.UpdateJobError(data.JobID, data.Msg)
```

اتركه كما هو — الـ type المستلم من Python هو "error" في الـ WSMessage، لكن نخزّنه كـ "failed" في DB.

### أمر التحقق
```bash
cd cloud
grep -rn "status='error'" .
# يجب ألا يرجع نتائج
grep -rn "'failed'" .
# يجب أن يرجع UpdateJobError
```

### ✅ معيار النجاح
- DB لا يحوي قيم `'error'` لـ status
- جميع المسارات (Go + Python) تستعمل `failed`

---

## ✅ Exit Criteria للمرحلة 1

قبل الانتقال للمرحلة 2، يجب أن **كل** البنود التالية صحيحة:

- [ ] `pytest backend/tests/` ينجح بـ 0 failures
- [ ] `cd cloud && go build ./...` ينجح
- [ ] `cd cloud && go test ./... -race` ينجح
- [ ] `cd frontend && npm run build` ينجح
- [ ] **اختبار end-to-end يدوي:**
  1. شغّل Python: `cd backend && uvicorn main:app --port 8000`
  2. شغّل Frontend: `cd frontend && npm run dev`
  3. اذهب لـ `http://localhost:5173`
  4. اكتب prompt: "a cat playing piano"
  5. اختر "معاينة سريعة"
  6. اضغط "إنتاج الفيديو"
  7. **يجب أن يظهر الفيديو في `<video>` element ويُمكن تشغيله**
- [ ] Commit كل التغييرات بـ:
  ```bash
  git add -A
  git commit -m "[Phase 1] Fix show-stoppers: download endpoint, profile mismatch, async http, broken tests"
  ```

🎉 **بنهاية المرحلة 1، النظام يعمل end-to-end لأول مرة.**

---

# 🔐 المرحلة 2 — تأمين Authentication & Secrets

> **الهدف:** استبدال hardcoded credentials بنظام مستخدمين حقيقي مع bcrypt + JWT secret حقيقي + WebSocket secrets آمنة.
> **المدة:** 3 أيام عمل
> **حرج:** بدون هذه المرحلة، أي deployment للإنتاج خرق أمني فاضح.

## مهمة 2.1 🟠 — إضافة عمود password_hash لجدول users

**الموقع:** `cloud/db/postgres.go`
**الوقت:** 30 دقيقة

### في `cloud/db/postgres.go` — استبدل دالة `Migrate` بالكامل:

```go
func Migrate(d *DB) {
    if d.pool == nil { return }
    ctx := context.Background()

    // ENUM للـ status (آمن من القيم العشوائية)
    d.pool.Exec(ctx, `
        DO $$ BEGIN
            CREATE TYPE job_status AS ENUM ('queued','running','done','failed','cancelled');
        EXCEPTION WHEN duplicate_object THEN null; END $$;
    `)

    d.pool.Exec(ctx, `
        CREATE TABLE IF NOT EXISTS users (
            id              TEXT PRIMARY KEY,
            email           TEXT UNIQUE NOT NULL,
            password_hash   TEXT NOT NULL DEFAULT '',
            plan            TEXT DEFAULT 'free',
            is_active       BOOLEAN DEFAULT true,
            last_login_at   TIMESTAMPTZ,
            created_at      TIMESTAMPTZ DEFAULT NOW(),
            updated_at      TIMESTAMPTZ DEFAULT NOW()
        );

        CREATE TABLE IF NOT EXISTS jobs (
            id             TEXT PRIMARY KEY,
            user_id        TEXT REFERENCES users(id) ON DELETE CASCADE,
            prompt         TEXT NOT NULL,
            quality_preset TEXT DEFAULT 'ultra_safe',
            status         TEXT DEFAULT 'queued',
            progress       INT  DEFAULT 0 CHECK (progress BETWEEN 0 AND 100),
            message        TEXT DEFAULT '',
            output_path    TEXT DEFAULT '',
            error_code     TEXT,
            created_at     TIMESTAMPTZ DEFAULT NOW(),
            updated_at     TIMESTAMPTZ DEFAULT NOW(),
            completed_at   TIMESTAMPTZ
        );

        -- فهارس محسَّنة
        CREATE INDEX IF NOT EXISTS idx_jobs_user_created
            ON jobs(user_id, created_at DESC);
        CREATE INDEX IF NOT EXISTS idx_jobs_active
            ON jobs(status) WHERE status IN ('queued','running');
        CREATE INDEX IF NOT EXISTS idx_users_email_lower
            ON users(LOWER(email));
    `)
}
```

### أضف دوال User CRUD في نفس الملف (في النهاية قبل `Close()`):

```go
type User struct {
    ID           string
    Email        string
    PasswordHash string
    Plan         string
    IsActive     bool
}

func (d *DB) GetUserByEmail(email string) (*User, error) {
    if d.pool == nil { return nil, fmt.Errorf("db unavailable") }
    row := d.pool.QueryRow(context.Background(),
        `SELECT id, email, password_hash, plan, is_active
         FROM users WHERE LOWER(email)=LOWER($1)`, email)
    var u User
    err := row.Scan(&u.ID, &u.Email, &u.PasswordHash, &u.Plan, &u.IsActive)
    if err != nil {
        return nil, err
    }
    return &u, nil
}

func (d *DB) CreateUser(id, email, passwordHash string) error {
    if d.pool == nil { return fmt.Errorf("db unavailable") }
    _, err := d.pool.Exec(context.Background(),
        `INSERT INTO users(id, email, password_hash) VALUES($1, $2, $3)`,
        id, email, passwordHash)
    return err
}

func (d *DB) UpdateLastLogin(userID string) {
    if d.pool == nil { return }
    d.pool.Exec(context.Background(),
        `UPDATE users SET last_login_at=NOW() WHERE id=$1`, userID)
}
```

### أمر التحقق
```bash
cd cloud
go build ./...
go vet ./...
# لا أخطاء
```

### ✅ معيار النجاح
- `Migrate` ينشئ عمود `password_hash`
- وجود `GetUserByEmail`, `CreateUser`, `UpdateLastLogin`

---

## مهمة 2.2 🟠 — استبدال LoginHandler بـ bcrypt + DB

**الموقع:** `cloud/handlers/api.go`
**الوقت:** 1 ساعة

### الخطوة 1: إضافة bcrypt للـ go.mod

```bash
cd cloud
go get golang.org/x/crypto/bcrypt
go get github.com/google/uuid  # إذا لم يكن مضافاً
```

### الخطوة 2: استبدال LoginHandler

**في `cloud/handlers/api.go`، ابحث عن:**
```go
type LoginRequest struct {
    Email    string `json:"email"`
    Password string `json:"password"`
}

func LoginHandler() fiber.Handler {
    return func(c *fiber.Ctx) error {
        var req LoginRequest
        if err := c.BodyParser(&req); err != nil {
            return c.Status(400).JSON(fiber.Map{"error": "Invalid request body"})
        }

        // TODO: Implement actual database user validation
        // For now, we use a simple hardcoded check as per the implementation plan
        if req.Email != "user@example.com" || req.Password != "password123" {
            return c.Status(401).JSON(fiber.Map{"error": "Invalid email or password"})
        }

        token, err := auth.GenerateToken(req.Email, req.Email)
        if err != nil {
            return c.Status(500).JSON(fiber.Map{"error": "Failed to generate token"})
        }

        return c.JSON(fiber.Map{
            "token":   token,
            "expires": "24h",
        })
    }
}
```

**استبدلها بـ:**
```go
type LoginRequest struct {
    Email    string `json:"email" validate:"required,email"`
    Password string `json:"password" validate:"required,min=8,max=128"`
}

func LoginHandler(database *db.DB) fiber.Handler {
    validate := validator.New()
    return func(c *fiber.Ctx) error {
        var req LoginRequest
        if err := c.BodyParser(&req); err != nil {
            return c.Status(400).JSON(fiber.Map{
                "error_code": "INVALID_BODY",
                "message":    "Invalid request body",
            })
        }
        if err := validate.Struct(req); err != nil {
            return c.Status(400).JSON(fiber.Map{
                "error_code": "VALIDATION_FAILED",
                "message":    "Email and password (min 8 chars) are required",
            })
        }

        user, err := database.GetUserByEmail(req.Email)
        if err != nil {
            // ⚠️ ردّ موحَّد لتجنّب user enumeration
            time.Sleep(100 * time.Millisecond)  // مقاومة timing attacks
            return c.Status(401).JSON(fiber.Map{
                "error_code": "INVALID_CREDENTIALS",
                "message":    "Invalid email or password",
            })
        }

        if !user.IsActive {
            return c.Status(403).JSON(fiber.Map{
                "error_code": "ACCOUNT_DISABLED",
                "message":    "Account is disabled",
            })
        }

        if err := bcrypt.CompareHashAndPassword(
            []byte(user.PasswordHash),
            []byte(req.Password),
        ); err != nil {
            return c.Status(401).JSON(fiber.Map{
                "error_code": "INVALID_CREDENTIALS",
                "message":    "Invalid email or password",
            })
        }

        token, err := auth.GenerateToken(user.ID, user.Email)
        if err != nil {
            return c.Status(500).JSON(fiber.Map{
                "error_code": "TOKEN_GENERATION_FAILED",
                "message":    "Could not generate authentication token",
            })
        }

        // تحديث آخر تسجيل دخول (async، لا نحجب الـ response)
        go database.UpdateLastLogin(user.ID)

        return c.JSON(fiber.Map{
            "token":      token,
            "expires_in": 86400, // 24h in seconds
            "user": fiber.Map{
                "id":    user.ID,
                "email": user.Email,
                "plan":  user.Plan,
            },
        })
    }
}
```

**أضف الـ imports المطلوبة في أعلى الملف:**
```go
import (
    "fmt"
    "time"
    "ai-video-cloud/auth"
    "ai-video-cloud/db"
    "github.com/gofiber/fiber/v2"
    "github.com/google/uuid"
    "github.com/go-playground/validator/v10"
    "golang.org/x/crypto/bcrypt"
)
```

### الخطوة 3: تعديل `main.go` لتمرير database

**في `cloud/main.go`، ابحث عن:**
```go
api.Post("/login", handlers.LoginHandler())
```

**استبدلها بـ:**
```go
api.Post("/login", handlers.LoginHandler(database))
```

### أمر التحقق
```bash
cd cloud
go build ./...
go vet ./...
```

### ✅ معيار النجاح
- لا hardcoded credentials في الكود
- `LoginHandler` يأخذ `*db.DB` كمعامل
- bcrypt في `go.sum`

---

## مهمة 2.3 🟠 — إنشاء سكربت لإضافة مستخدمين

**الموقع:** ملف جديد `cloud/cmd/createuser/main.go`
**الوقت:** 30 دقيقة
**السبب:** نحتاج طريقة إنشاء مستخدمين للاختبار والإنتاج بدون SQL يدوي.

### إنشاء `cloud/cmd/createuser/main.go`:

```go
package main

import (
    "flag"
    "fmt"
    "log"
    "os"

    "ai-video-cloud/db"

    "github.com/google/uuid"
    "github.com/joho/godotenv"
    "golang.org/x/crypto/bcrypt"
)

func main() {
    _ = godotenv.Load()

    email := flag.String("email", "", "User email")
    password := flag.String("password", "", "User password (min 8 chars)")
    flag.Parse()

    if *email == "" || *password == "" {
        log.Fatal("Usage: createuser -email user@example.com -password mypassword")
    }
    if len(*password) < 8 {
        log.Fatal("Password must be at least 8 characters")
    }

    dbURL := os.Getenv("DATABASE_URL")
    if dbURL == "" {
        log.Fatal("DATABASE_URL environment variable is required")
    }

    database := db.Connect(dbURL)
    defer database.Close()

    hash, err := bcrypt.GenerateFromPassword([]byte(*password), bcrypt.DefaultCost)
    if err != nil {
        log.Fatalf("Failed to hash password: %v", err)
    }

    userID := uuid.New().String()
    if err := database.CreateUser(userID, *email, string(hash)); err != nil {
        log.Fatalf("Failed to create user: %v", err)
    }

    fmt.Printf("✅ User created: %s (id: %s)\n", *email, userID)
}
```

### أمر التحقق
```bash
cd cloud
go build -o ../bin/createuser ./cmd/createuser/
# تشغيل (يحتاج DATABASE_URL)
DATABASE_URL=postgresql://localhost/ai_video ./bin/createuser \
  -email test@example.com -password testpass123
```

### ✅ معيار النجاح
- الـ binary يُبنى بدون أخطاء
- لو DB متاح، إنشاء المستخدم ينجح والـ password_hash يُحفَظ كـ bcrypt

---

## مهمة 2.4 🟠 — تحصين JWT secret

**الموقع:** `cloud/main.go` و `cloud/auth/jwt.go`
**الوقت:** 20 دقيقة
**السبب:** الـ default secret في الكود `change-me-in-production-...` يُستعمل كـ fallback صامت في prod.

### في `cloud/auth/jwt.go`

**قبل:**
```go
var JWTSecret = []byte("change-me-in-production-1234567890")
```

**بعد:**
```go
// JWTSecret يجب أن يُهيّأ من main.go قبل أي استخدام.
// قيمة فارغة تعني "غير مُهيَّأ" وستُسبب فشلاً صريحاً عند الاستخدام.
var JWTSecret []byte

// SetJWTSecret يهيّئ السر مع تحقق من الحد الأدنى للأمان.
func SetJWTSecret(secret string) error {
    if len(secret) < 32 {
        return fmt.Errorf("JWT secret must be at least 32 characters (got %d)", len(secret))
    }
    JWTSecret = []byte(secret)
    return nil
}
```

أضف الـ import:
```go
import (
    "fmt"
    "time"
    "github.com/golang-jwt/jwt/v5"
)
```

### في `cloud/main.go`

**ابحث عن:**
```go
// 1. فرض المتغيرات السرية
jwtSecret := os.Getenv("JWT_SECRET")
if jwtSecret == "" {
    log.Println("⚠️  Warning: JWT_SECRET not set, using default for development only")
} else {
    auth.JWTSecret = []byte(jwtSecret)
}
```

**استبدلها بـ:**
```go
// 1. فرض السر السري للتوقيع — لا fallback في الإنتاج
jwtSecret := os.Getenv("JWT_SECRET")
env := os.Getenv("ENVIRONMENT")

if jwtSecret == "" {
    if env == "production" {
        log.Fatal("❌ JWT_SECRET is mandatory in production environment")
    }
    log.Println("⚠️  JWT_SECRET not set — using ephemeral secret (DEV ONLY)")
    // توليد سر مؤقت لجلسة التطوير فقط
    randomBytes := make([]byte, 32)
    _, _ = rand.Read(randomBytes)
    jwtSecret = base64.URLEncoding.EncodeToString(randomBytes)
}

if err := auth.SetJWTSecret(jwtSecret); err != nil {
    log.Fatalf("❌ Invalid JWT_SECRET: %v", err)
}
```

أضف الـ imports في أعلى `main.go`:
```go
import (
    "crypto/rand"
    "encoding/base64"
    // ... الباقي
)
```

### أمر التحقق
```bash
cd cloud

# اختبار 1: prod بدون secret يفشل
ENVIRONMENT=production go run main.go
# يجب أن يخرج بـ "JWT_SECRET is mandatory"

# اختبار 2: dev بدون secret ينجح مع warning
ENVIRONMENT=development go run main.go
# يجب أن يطبع "using ephemeral secret"
# Ctrl+C للإيقاف

# اختبار 3: secret قصير يفشل
JWT_SECRET=short go run main.go
# يجب أن يخرج بـ "must be at least 32 characters"
```

### ✅ معيار النجاح
- `JWTSecret` ليس له default value في الكود
- Production refuses to start without `JWT_SECRET`
- يجب أن يكون السر 32+ محرفاً

---

## مهمة 2.5 🟠 — نقل MACHINE_SECRET من URL إلى Header

**الموقع:** `backend/ws_client.py` و `cloud/handlers/ws_hub.go`
**الوقت:** 30 دقيقة
**السبب:** أسرار في query strings تظهر في access logs (Cloudflare, Railway, nginx).

### في `backend/ws_client.py`

**ابحث عن:**
```python
async def connect_and_listen(self):
    """الاتصال بالسحابة وبدء حلقة الاستماع الدائمة"""
    connector_uri = f"{self.uri}?secret={self.secret}"
    while True:
        try:
            async with websockets.connect(connector_uri) as ws:
```

**استبدلها بـ:**
```python
async def connect_and_listen(self):
    """الاتصال بالسحابة وبدء حلقة الاستماع الدائمة"""
    if not self.secret:
        logger.warning("⚠️  MACHINE_SECRET not set — connection will be rejected by Cloud")

    extra_headers = {"X-Machine-Secret": self.secret} if self.secret else {}

    while True:
        try:
            async with websockets.connect(
                self.uri,
                extra_headers=extra_headers,
                ping_interval=20,  # ping كل 20 ثانية
                ping_timeout=10,   # 10 ثوانٍ للرد قبل اعتبار الاتصال مقطوعاً
            ) as ws:
```

### في `cloud/handlers/ws_hub.go`

**ابحث عن:**
```go
} else {
    // الاستمرار في دعم X-Machine-Secret للتوافق مع المحركات القديمة حالياً
    secret := c.Headers("X-Machine-Secret")
    if secret == "" {
        secret = c.Query("secret")
    }
    if secret != os.Getenv("MACHINE_SECRET") && os.Getenv("MACHINE_SECRET") != "" {
        log.Println("[WS] رفض اتصال الآلة: سر غير صحيح")
        _ = c.Close()
        return
    }
}
```

**استبدلها بـ:**
```go
} else {
    // X-Machine-Secret في header فقط (لا query string)
    secret := c.Headers("X-Machine-Secret")
    expected := os.Getenv("MACHINE_SECRET")

    if expected == "" {
        log.Println("[WS] ❌ MACHINE_SECRET not configured on server, rejecting connection")
        _ = c.Close()
        return
    }
    if subtle.ConstantTimeCompare([]byte(secret), []byte(expected)) != 1 {
        log.Println("[WS] رفض اتصال الآلة: سر غير صحيح")
        _ = c.Close()
        return
    }
}
```

أضف الـ import في أعلى `ws_hub.go`:
```go
import (
    "crypto/subtle"
    // ... الباقي
)
```

> **لماذا `subtle.ConstantTimeCompare`؟** يحمي من timing attacks — مقارنة `==` العادية تتسرّب بسرعتها معلومات عن المحارف الصحيحة.

### أمر التحقق
```bash
# Python — بدون MACHINE_SECRET
cd backend
unset MACHINE_SECRET
python -c "from ws_client import CloudBridge; b = CloudBridge(); print('secret:', b.secret)"
# يجب أن يطبع "secret: None"

# Go
cd cloud && go build ./...
```

### ✅ معيار النجاح
- لا `?secret=` في WebSocket URL
- Header `X-Machine-Secret` يُستعمل في Python
- Go يستخدم `ConstantTimeCompare` للمقارنة

---

## مهمة 2.6 🟠 — إضافة Login UI للـ Frontend

**الموقع:** ملفات جديدة في `frontend/src/`
**الوقت:** 2 ساعات
**السبب:** بدون login UI، لا يمكن استعمال نظام JWT الجديد.

### الخطوة 1: إنشاء `frontend/src/components/Login.jsx`

```jsx
import React, { useState } from 'react'
import { LogIn, Loader2 } from 'lucide-react'

const API_URL = import.meta.env.VITE_API_URL || '/api/v1'

export default function Login({ onLoginSuccess }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleLogin = async (e) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const res = await fetch(`${API_URL}/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      })
      const data = await res.json()
      if (!res.ok) {
        throw new Error(data.message || 'فشل تسجيل الدخول')
      }
      // حفظ التوكن في sessionStorage (أكثر أماناً من localStorage)
      sessionStorage.setItem('token', data.token)
      sessionStorage.setItem('user', JSON.stringify(data.user))
      onLoginSuccess(data.token, data.user)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="login-container glass-panel">
      <h2>تسجيل الدخول</h2>
      <form onSubmit={handleLogin}>
        <input
          type="email"
          placeholder="البريد الإلكتروني"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
          disabled={loading}
        />
        <input
          type="password"
          placeholder="كلمة المرور"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
          minLength={8}
          disabled={loading}
        />
        {error && <div className="error-message">{error}</div>}
        <button type="submit" disabled={loading}>
          {loading ? <Loader2 className="spinning" size={20} /> : <LogIn size={20} />}
          {loading ? 'جاري الدخول...' : 'دخول'}
        </button>
      </form>
    </div>
  )
}
```

### الخطوة 2: تعديل `frontend/src/App.jsx`

**في أعلى الملف**، أضف:
```jsx
import Login from './components/Login'
```

**في بداية دالة `App`**، أضف state جديدة:
```jsx
function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem('token'))
  const [user, setUser] = useState(() => {
    const u = sessionStorage.getItem('user')
    return u ? JSON.parse(u) : null
  })

  // إذا لم يُسجّل الدخول، اعرض Login
  if (!token) {
    return (
      <div className="app-container">
        <Login onLoginSuccess={(t, u) => { setToken(t); setUser(u) }} />
      </div>
    )
  }

  // ... باقي الكود الحالي
```

**في دالة `handleGenerate`**، أضف Authorization header:
```jsx
const res = await fetch(`${BACKEND_URL}/generate`, {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${token}`,  // ✅ JWT
    'Bypass-Tunnel-Reminder': 'true'
  },
  body: JSON.stringify({ prompt, profile: quality })
})
```

**في دالة `pollStatus`**:
```jsx
const res = await fetch(`${BACKEND_URL}/status/${id}`, {
  headers: {
    'Authorization': `Bearer ${token}`,
    'Bypass-Tunnel-Reminder': 'true'
  }
})

// عند 401:
if (res.status === 401) {
  sessionStorage.clear()
  setToken(null)
  return
}
```

### الخطوة 3: تعديل `frontend/.env.example`

أنشئ `frontend/.env.example`:
```
VITE_API_URL=/api/v1
```

### الخطوة 4: زر تسجيل الخروج

في `App.jsx`، أضف في الـ header:
```jsx
<header className="header">
  <h1>محرك الفيديو AI</h1>
  <div className="user-info">
    <span>{user?.email}</span>
    <button className="btn-logout" onClick={() => {
      sessionStorage.clear()
      setToken(null)
      setUser(null)
    }}>
      تسجيل الخروج
    </button>
  </div>
</header>
```

### أمر التحقق
```bash
cd frontend
npm run lint
npm run build
# يجب أن ينجح بدون أخطاء
```

### ✅ معيار النجاح
- صفحة Login تظهر عند فتح التطبيق
- بعد login ناجح، الفيديو ينتجل ك مع `Authorization: Bearer ...`
- 401 يعيد المستخدم لصفحة Login

---

## مهمة 2.7 🟠 — Rate limiting للـ Login

**الموقع:** `cloud/main.go`
**الوقت:** 20 دقيقة
**السبب:** Brute force على كلمات المرور ممكن (60 محاولة/دقيقة لكل IP في الـ global limiter كافية للهجوم).

### في `cloud/main.go`

**ابحث عن:**
```go
api := app.Group("/api/v1")

// مسار تسجيل الدخول (مفتوح)
api.Post("/login", handlers.LoginHandler(database))
```

**استبدلها بـ:**
```go
api := app.Group("/api/v1")

// Rate limiter صارم لـ /login: 5 محاولات لكل (IP + email) كل 15 دقيقة
loginLimiter := limiter.New(limiter.Config{
    Max:        5,
    Expiration: 15 * time.Minute,
    KeyGenerator: func(c *fiber.Ctx) string {
        // مفتاح مركّب من IP + email المرسل
        var body struct{ Email string `json:"email"` }
        _ = c.BodyParser(&body)
        return "login:" + c.IP() + ":" + body.Email
    },
    LimitReached: func(c *fiber.Ctx) error {
        return c.Status(429).JSON(fiber.Map{
            "error_code": "TOO_MANY_ATTEMPTS",
            "message":    "Too many login attempts. Try again in 15 minutes.",
        })
    },
})
api.Post("/login", loginLimiter, handlers.LoginHandler(database))
```

### أمر التحقق
```bash
cd cloud && go build ./...

# اختبار يدوي بعد التشغيل:
for i in {1..7}; do
  curl -X POST http://localhost:3000/api/v1/login \
    -H "Content-Type: application/json" \
    -d '{"email":"x@y.z","password":"wrongpass"}' \
    -w "%{http_code}\n" -o /dev/null -s
done
# يجب أن ترى 401, 401, 401, 401, 401, 429, 429
```

### ✅ معيار النجاح
- المحاولة السادسة لـ login تُرجع 429
- بعد 15 دقيقة، يُسمح بمحاولات جديدة

---

## ✅ Exit Criteria للمرحلة 2

- [ ] `cd cloud && go build ./...` ينجح
- [ ] لا hardcoded credentials (`grep -r "user@example.com" cloud/` بدون نتائج)
- [ ] لا default JWT secret في الكود
- [ ] `MACHINE_SECRET` في header فقط، لا في URL
- [ ] إنشاء مستخدم اختباري عبر `createuser` ينجح
- [ ] Login من الـ frontend ينجح ويعطي JWT
- [ ] Login بكلمة مرور خاطئة يُرفض بـ 401
- [ ] 6 محاولات login فاشلة تُرفض بـ 429
- [ ] Commit:
  ```bash
  git commit -m "[Phase 2] Real auth: bcrypt + JWT validation + WS secret in header + login UI"
  ```

---

# 🧹 المرحلة 3 — تنظيف الكود + CI/CD

> **الهدف:** حذف الكود الميت، إعداد GitHub Actions، استبدال APIs المهجورة (deprecated).
> **المدة:** 1 يوم عمل

## مهمة 3.1 🟡 — حذف الكود الميت

**الوقت:** 30 دقيقة

```bash
cd /path/to/ai-video

# نسخة احتياطية قبل الحذف
git tag pre-cleanup-2026-05-01

# حذف
rm -rf hardened_backend/
rm -rf backup_old_code/
rm -rf temp_update/
rm -f cogvideox_final_surgical.zip
rm -f desktop.ini
rm -f gpu_check_logic.py  # إذا غير مستعمل
rm -f test_gpu.py          # إذا غير مستعمل

git add -A
git commit -m "[Phase 3.1] Remove dead code and stale duplicates"
```

### تحديث `.gitignore`

أضف للـ `.gitignore`:
```
# نظام التشغيل
desktop.ini
Thumbs.db
.DS_Store

# IDE
.vscode/*
!.vscode/settings.json
!.vscode/extensions.json
.idea/

# Frontend
frontend/dist/
frontend/node_modules/

# Python
*.zip
*.tar.gz
.pytest_cache/
.coverage
htmlcov/

# Models (لا يجب أن تُلتزم في الـ repo أبداً)
*.safetensors
*.ckpt
*.pth
*.bin
```

---

## مهمة 3.2 🟡 — استبدال `@app.on_event` بـ `lifespan`

**الموقع:** `backend/main.py`
**الوقت:** 20 دقيقة
**السبب:** `@app.on_event` deprecated في FastAPI 0.110+. سيُحذف في إصدار قادم.

### استبدل المحتوى الحالي بالكامل بـ:

```python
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
bridge = None
background_tasks = []


@asynccontextmanager
async def lifespan(app: FastAPI):
    """دورة حياة التطبيق: startup + shutdown."""
    global bridge

    logger.info("🚀 Starting CogVideoX Surgical Engine …")

    # 1. تحميل النموذج
    try:
        generator.load_model()
        logger.info("✅ Model loaded and ready.")
    except Exception as exc:
        logger.error("❌ Critical: Model load failed: %s", exc)

    # 2. الـ Cloud Bridge
    try:
        bridge = CloudBridge()
        init_routes(generator, jobs, bridge)
        background_tasks.append(asyncio.create_task(bridge.connect_and_listen()))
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
    await asyncio.gather(*background_tasks, return_exceptions=True)

    # إغلاق httpx client في bridge
    if bridge:
        await bridge.close()

    logger.info("👋 Engine stopped safely.")


app = FastAPI(
    title="CogVideoX Engine v3.0",
    description="Surgical Video Generation Engine",
    version="3.0.0",
    lifespan=lifespan,
)

# CORS — سنُحصره في المرحلة 6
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
```

### أمر التحقق
```bash
cd backend
uvicorn main:app --port 8000 &
sleep 5
curl http://localhost:8000/health
# يجب أن يرجع JSON
kill %1
```

### ✅ معيار النجاح
- لا warnings عن `@app.on_event` deprecated
- Shutdown نظيف (Ctrl+C يطبع "Engine stopped safely")

---

## مهمة 3.3 🟡 — إنشاء GitHub Actions CI

**الوقت:** 45 دقيقة

### إنشاء `.github/workflows/ci.yml`:

```yaml
name: CI

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main, develop]

jobs:
  python-lint-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
          cache: pip

      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -r backend/requirements.txt
          pip install ruff pytest pytest-asyncio pytest-cov

      - name: Lint with ruff
        run: ruff check backend/

      - name: Run tests
        working-directory: ./backend
        run: pytest tests/ -v --cov=. --cov-report=xml --cov-fail-under=40

      - uses: codecov/codecov-action@v4
        if: always()
        with:
          files: ./backend/coverage.xml
          flags: python

  go-lint-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-go@v5
        with:
          go-version: '1.25'
          cache-dependency-path: cloud/go.sum

      - name: Vet
        working-directory: ./cloud
        run: go vet ./...

      - name: Build
        working-directory: ./cloud
        run: go build ./...

      - name: Test (with race detector)
        working-directory: ./cloud
        run: go test ./... -race -coverprofile=coverage.out

      - uses: codecov/codecov-action@v4
        if: always()
        with:
          files: ./cloud/coverage.out
          flags: go

  frontend-lint-build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-node@v4
        with:
          node-version: '20'
          cache: 'npm'
          cache-dependency-path: frontend/package-lock.json

      - name: Install
        working-directory: ./frontend
        run: npm ci

      - name: Lint
        working-directory: ./frontend
        run: npm run lint

      - name: Build
        working-directory: ./frontend
        run: npm run build

  security-audit:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'

      - name: Python audit
        run: |
          pip install pip-audit
          pip-audit -r backend/requirements.txt --desc

      - uses: actions/setup-node@v4
        with:
          node-version: '20'

      - name: NPM audit
        working-directory: ./frontend
        run: npm audit --production --audit-level=high
        continue-on-error: true  # warning only لأول مرة
```

### إنشاء `.github/dependabot.yml`:

```yaml
version: 2
updates:
  - package-ecosystem: "pip"
    directory: "/backend"
    schedule:
      interval: "weekly"

  - package-ecosystem: "gomod"
    directory: "/cloud"
    schedule:
      interval: "weekly"

  - package-ecosystem: "npm"
    directory: "/frontend"
    schedule:
      interval: "weekly"

  - package-ecosystem: "github-actions"
    directory: "/"
    schedule:
      interval: "weekly"
```

### أمر التحقق
```bash
# اختبار محلي قبل الـ push
cd backend && pytest tests/ -v
cd ../cloud && go test ./... -race
cd ../frontend && npm run lint && npm run build

# Push ومراقبة Actions tab في GitHub
git add .github/
git commit -m "[Phase 3.3] Add GitHub Actions CI + Dependabot"
git push
```

### ✅ معيار النجاح
- جميع الـ 4 jobs تنجح في GitHub Actions
- Pull request requires green checks قبل الـ merge

---

## مهمة 3.4 🟡 — إنشاء `ruff.toml` و pre-commit

**الوقت:** 20 دقيقة

### `ruff.toml` في الجذر:

```toml
line-length = 100
target-version = "py312"

[lint]
select = [
    "E",    # pycodestyle errors
    "W",    # pycodestyle warnings
    "F",    # pyflakes
    "I",    # isort
    "B",    # flake8-bugbear
    "C4",   # flake8-comprehensions
    "UP",   # pyupgrade
    "S",    # flake8-bandit (security)
]
ignore = [
    "S101",  # assert في الاختبارات OK
    "E501",  # سطور طويلة (نتركها لـ formatter)
]

[lint.per-file-ignores]
"backend/tests/*" = ["S101", "S105", "S106"]  # اختبارات فيها passwords mock
```

### `.pre-commit-config.yaml`:

```yaml
repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.6.9
    hooks:
      - id: ruff
        args: [--fix]
      - id: ruff-format

  - repo: https://github.com/dnephin/pre-commit-golang
    rev: v0.5.1
    hooks:
      - id: go-fmt
      - id: go-vet
      - id: go-mod-tidy

  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v4.6.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
      - id: check-added-large-files
        args: [--maxkb=500]
      - id: detect-private-key
```

### تثبيت:
```bash
pip install pre-commit
pre-commit install
pre-commit run --all-files
```

### ✅ معيار النجاح
- `pre-commit run --all-files` يعمل على كل الملفات
- أي commit يفشل لو فيه trailing whitespace أو unformatted code

---

## ✅ Exit Criteria للمرحلة 3

- [ ] `hardened_backend/`, `backup_old_code/`, `temp_update/` محذوفة
- [ ] `.gitignore` محدَّث
- [ ] `lifespan` يستخدم في `backend/main.py` (لا `@app.on_event`)
- [ ] `.github/workflows/ci.yml` يعمل بنجاح
- [ ] Pre-commit hooks مُفعَّلة
- [ ] Commit:
  ```bash
  git commit -m "[Phase 3] Cleanup, lifespan migration, CI/CD setup"
  ```

---

# 🧪 المرحلة 4 — اختبارات حقيقية

> **الهدف:** الوصول لتغطية ≥ 60% للكود الحرج، بدلاً من 3% الحالية.
> **المدة:** 3 أيام عمل

## مهمة 4.1 🟡 — اختبارات Routes في FastAPI

**الموقع:** `backend/tests/test_routes.py` (جديد)
**الوقت:** 2 ساعة

### المحتوى الكامل:

```python
"""Integration tests for FastAPI routes using TestClient."""
import pytest
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient

# ⚠️ نحتاج mock الـ generator قبل import التطبيق
import sys
sys.modules['engine.generator'] = MagicMock()
sys.modules['engine.generator'].VRAM_PROFILES = {
    "ultra_safe": {"num_inference_steps": 30, "fps": 8, "label": "Test"},
    "balanced": {"num_inference_steps": 30, "fps": 8, "label": "Test"},
}
sys.modules['engine.generator'].DEFAULT_PROFILE = "ultra_safe"


@pytest.fixture
def client():
    from main import app
    from api.routes import init_routes
    mock_gen = MagicMock()
    mock_gen.health.return_value = {
        "model_loaded": True,
        "ram_used_gb": 1.0,
        "vram_used_gb": 0.5,
        "profiles": {"ultra_safe": "Test", "balanced": "Test"},
    }
    init_routes(mock_gen, {}, None)
    return TestClient(app)


class TestGenerateEndpoint:
    def test_valid_request_returns_202(self, client):
        r = client.post("/generate", json={
            "prompt": "A beautiful cat",
            "profile": "ultra_safe",
        })
        assert r.status_code == 202
        body = r.json()
        assert "job_id" in body
        assert body["status"] == "queued"

    def test_short_prompt_returns_422(self, client):
        r = client.post("/generate", json={"prompt": "x"})
        assert r.status_code == 422

    def test_invalid_profile_returns_422(self, client):
        r = client.post("/generate", json={
            "prompt": "test prompt",
            "profile": "non_existent",
        })
        assert r.status_code == 422

    def test_fps_out_of_range_rejected(self, client):
        r = client.post("/generate", json={
            "prompt": "test prompt",
            "fps": 100,
        })
        assert r.status_code == 422


class TestStatusEndpoint:
    def test_unknown_job_returns_404(self, client):
        r = client.get("/status/non-existent-uuid")
        assert r.status_code == 404

    def test_status_does_not_leak_video_b64(self, client):
        # إنشاء job
        r = client.post("/generate", json={"prompt": "test"})
        job_id = r.json()["job_id"]
        # فحص status
        r = client.get(f"/status/{job_id}")
        assert "video_b64" not in r.json()


class TestDownloadEndpoint:
    def test_unknown_job_returns_404(self, client):
        r = client.get("/download/non-existent-uuid")
        assert r.status_code == 404

    def test_pending_job_returns_409(self, client):
        r = client.post("/generate", json={"prompt": "test"})
        job_id = r.json()["job_id"]
        r = client.get(f"/download/{job_id}")
        assert r.status_code == 409


class TestHealthEndpoint:
    def test_returns_health_dict(self, client):
        r = client.get("/health")
        assert r.status_code == 200
        body = r.json()
        assert "model_loaded" in body
        assert "profiles" in body
```

### أمر التحقق
```bash
cd backend
pytest tests/test_routes.py -v
```

### ✅ معيار النجاح
- جميع الاختبارات تنجح
- تغطية `routes.py` ≥ 60% (`pytest --cov=api`)

---

## مهمة 4.2 🟡 — اختبارات Go API Handlers

**الموقع:** `cloud/handlers/api_test.go` (توسيع)
**الوقت:** 2 ساعة

### استبدل المحتوى الحالي بالكامل بـ:

```go
package handlers

import (
    "bytes"
    "encoding/json"
    "io"
    "net/http/httptest"
    "testing"

    "ai-video-cloud/auth"
    "ai-video-cloud/db"

    "github.com/gofiber/fiber/v2"
    "github.com/stretchr/testify/assert"
    "github.com/stretchr/testify/require"
    "golang.org/x/crypto/bcrypt"
)

func init() {
    // إعداد JWT للاختبارات
    _ = auth.SetJWTSecret("test-secret-32-characters-long-xxxxxx")
}

// helper لإنشاء app اختبار
func setupTestApp() (*fiber.App, *db.DB, *WSHub) {
    database := &db.DB{} // empty (no real DB)
    hub := NewWSHub(database)
    app := fiber.New()
    return app, database, hub
}

func TestGenerateHandler_NoMachine(t *testing.T) {
    app, database, hub := setupTestApp()
    app.Post("/generate", GenerateHandler(hub, database))

    body, _ := json.Marshal(map[string]any{
        "prompt":  "valid test prompt",
        "profile": "ultra_safe",
    })
    req := httptest.NewRequest("POST", "/generate", bytes.NewBuffer(body))
    req.Header.Set("Content-Type", "application/json")

    resp, err := app.Test(req)
    require.NoError(t, err)
    assert.Equal(t, 503, resp.StatusCode)
}

func TestGenerateHandler_ShortPrompt(t *testing.T) {
    app, database, hub := setupTestApp()
    app.Post("/generate", GenerateHandler(hub, database))

    body, _ := json.Marshal(map[string]any{
        "prompt":  "x",  // قصير جداً
        "profile": "ultra_safe",
    })
    req := httptest.NewRequest("POST", "/generate", bytes.NewBuffer(body))
    req.Header.Set("Content-Type", "application/json")

    resp, err := app.Test(req)
    require.NoError(t, err)
    assert.Equal(t, 400, resp.StatusCode)
}

func TestGenerateHandler_InvalidProfile(t *testing.T) {
    app, database, hub := setupTestApp()
    app.Post("/generate", GenerateHandler(hub, database))

    body, _ := json.Marshal(map[string]any{
        "prompt":  "valid prompt",
        "profile": "non_existent",
    })
    req := httptest.NewRequest("POST", "/generate", bytes.NewBuffer(body))
    req.Header.Set("Content-Type", "application/json")

    resp, err := app.Test(req)
    require.NoError(t, err)
    assert.Equal(t, 400, resp.StatusCode)
}

func TestGenerateHandler_InvalidJSON(t *testing.T) {
    app, database, hub := setupTestApp()
    app.Post("/generate", GenerateHandler(hub, database))

    req := httptest.NewRequest("POST", "/generate",
        bytes.NewBuffer([]byte("{not valid json")))
    req.Header.Set("Content-Type", "application/json")

    resp, err := app.Test(req)
    require.NoError(t, err)
    assert.Equal(t, 400, resp.StatusCode)
}

// helper: hash password for tests
func hashPassword(t *testing.T, password string) string {
    h, err := bcrypt.GenerateFromPassword([]byte(password), bcrypt.MinCost)
    require.NoError(t, err)
    return string(h)
}

func TestLoginHandler_MalformedJSON(t *testing.T) {
    _, database, _ := setupTestApp()
    app := fiber.New()
    app.Post("/login", LoginHandler(database))

    req := httptest.NewRequest("POST", "/login",
        bytes.NewBuffer([]byte("not json")))
    req.Header.Set("Content-Type", "application/json")

    resp, err := app.Test(req)
    require.NoError(t, err)
    assert.Equal(t, 400, resp.StatusCode)
}

func TestLoginHandler_MissingFields(t *testing.T) {
    _, database, _ := setupTestApp()
    app := fiber.New()
    app.Post("/login", LoginHandler(database))

    body, _ := json.Marshal(map[string]any{"email": ""})
    req := httptest.NewRequest("POST", "/login", bytes.NewBuffer(body))
    req.Header.Set("Content-Type", "application/json")

    resp, err := app.Test(req)
    require.NoError(t, err)
    assert.Equal(t, 400, resp.StatusCode)
}

func TestJobStatusHandler_NotFound(t *testing.T) {
    _, database, _ := setupTestApp()
    app := fiber.New()
    app.Get("/jobs/:id", JobStatusHandler(database))

    req := httptest.NewRequest("GET", "/jobs/non-existent", nil)
    resp, err := app.Test(req)
    require.NoError(t, err)
    assert.Equal(t, 404, resp.StatusCode)
}

// helper to read body
func readBody(t *testing.T, r io.Reader) map[string]any {
    bytes, _ := io.ReadAll(r)
    var m map[string]any
    _ = json.Unmarshal(bytes, &m)
    return m
}
```

### أمر التحقق
```bash
cd cloud
go test ./handlers/ -v -race -cover
# يجب أن تنجح جميع الاختبارات
```

---

## مهمة 4.3 🟡 — اختبارات Go WSHub

**الموقع:** `cloud/handlers/ws_hub_test.go` (جديد)
**الوقت:** 1 ساعة

### المحتوى:

```go
package handlers

import (
    "encoding/json"
    "sync"
    "testing"
    "time"

    "ai-video-cloud/db"

    "github.com/stretchr/testify/assert"
)

func TestWSHub_NewHub(t *testing.T) {
    hub := NewWSHub(&db.DB{})
    assert.NotNil(t, hub)
    assert.Equal(t, false, hub.MachineConnected())
    assert.Equal(t, 0, hub.ActiveJobs())
}

func TestWSHub_DispatchJobWithoutMachine(t *testing.T) {
    hub := NewWSHub(&db.DB{})
    err := hub.DispatchJob("test-job-id", map[string]string{"prompt": "x"})
    assert.Error(t, err)
    assert.Contains(t, err.Error(), "غير متصل")
}

func TestWSHub_ActiveJobsThreadSafe(t *testing.T) {
    hub := NewWSHub(&db.DB{})
    var wg sync.WaitGroup

    // 100 goroutines يزيدون activeJobs بالتوازي
    for i := 0; i < 100; i++ {
        wg.Add(1)
        go func() {
            defer wg.Done()
            hub.mu.Lock()
            hub.activeJobs++
            hub.mu.Unlock()
        }()
    }
    wg.Wait()

    assert.Equal(t, 100, hub.ActiveJobs())
}

func TestWSMessage_JSONRoundTrip(t *testing.T) {
    msg := WSMessage{
        Type:  "progress",
        JobID: "abc-123",
        Pct:   50,
        Msg:   "Halfway",
    }
    data, err := json.Marshal(msg)
    assert.NoError(t, err)

    var decoded WSMessage
    err = json.Unmarshal(data, &decoded)
    assert.NoError(t, err)
    assert.Equal(t, msg.Type, decoded.Type)
    assert.Equal(t, msg.JobID, decoded.JobID)
}

func TestWSHub_DoesNotPanicOnTickerEvenWithoutMachine(t *testing.T) {
    hub := NewWSHub(&db.DB{})

    done := make(chan struct{})
    go func() {
        // محاكاة تشغيل قصير
        ticker := time.NewTicker(10 * time.Millisecond)
        defer ticker.Stop()
        for i := 0; i < 3; i++ {
            <-ticker.C
            hub.mu.RLock()
            _ = hub.machine
            hub.mu.RUnlock()
        }
        close(done)
    }()

    select {
    case <-done:
        // OK
    case <-time.After(1 * time.Second):
        t.Fatal("hub run timed out")
    }
}
```

---

## مهمة 4.4 🟡 — إعداد Vitest للـ Frontend

**الموقع:** `frontend/`
**الوقت:** 2 ساعة

### تثبيت:
```bash
cd frontend
npm install -D vitest @vitest/ui @testing-library/react @testing-library/jest-dom @testing-library/user-event jsdom msw
```

### تحديث `package.json`:

```json
{
  "scripts": {
    "test": "vitest",
    "test:ui": "vitest --ui",
    "test:coverage": "vitest run --coverage"
  }
}
```

### `frontend/vitest.config.js`:

```javascript
import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    setupFiles: './src/test/setup.js',
    globals: true,
    coverage: {
      reporter: ['text', 'html', 'lcov'],
      thresholds: {
        lines: 50,
        functions: 50,
        branches: 50,
        statements: 50,
      },
    },
  },
})
```

### `frontend/src/test/setup.js`:

```javascript
import '@testing-library/jest-dom'
```

### `frontend/src/store/useStore.test.js`:

```javascript
import { describe, it, expect, beforeEach } from 'vitest'
import { useStore } from './useStore'

describe('useStore', () => {
  beforeEach(() => {
    useStore.getState().reset()
  })

  it('initializes with default values', () => {
    const state = useStore.getState()
    expect(state.prompt).toBe('')
    expect(state.isGenerating).toBe(false)
    expect(state.progress).toBe(0)
  })

  it('startJob sets isGenerating to true', () => {
    useStore.getState().startJob('job-123')
    const state = useStore.getState()
    expect(state.isGenerating).toBe(true)
    expect(state.jobId).toBe('job-123')
    expect(state.progress).toBe(0)
  })

  it('jobDone sets progress to 100 and videoReady to true', () => {
    useStore.getState().startJob('job-123')
    useStore.getState().jobDone()
    const state = useStore.getState()
    expect(state.isGenerating).toBe(false)
    expect(state.progress).toBe(100)
    expect(state.videoReady).toBe(true)
  })

  it('jobError clears generating state and sets errorMsg', () => {
    useStore.getState().startJob('job-123')
    useStore.getState().jobError('Something failed')
    const state = useStore.getState()
    expect(state.isGenerating).toBe(false)
    expect(state.errorMsg).toBe('Something failed')
  })

  it('updateProgress updates pct and message', () => {
    useStore.getState().updateProgress(42, 'Almost there')
    const state = useStore.getState()
    expect(state.progress).toBe(42)
    expect(state.statusMsg).toBe('Almost there')
  })
})
```

### أمر التحقق
```bash
cd frontend && npm test
```

---

## ✅ Exit Criteria للمرحلة 4

- [ ] `cd backend && pytest tests/ --cov=. --cov-fail-under=60` ينجح
- [ ] `cd cloud && go test ./... -race -cover` ≥ 60%
- [ ] `cd frontend && npm run test:coverage` ≥ 50%
- [ ] CI workflow يفرض الحدود الدنيا
- [ ] Commit:
  ```bash
  git commit -m "[Phase 4] Real test coverage: Python 60%+, Go 60%+, Frontend 50%+"
  ```

---

# ⚡ المرحلة 5 — الأداء والاعتمادية

> **الهدف:** إخراج video_b64 من الذاكرة، إضافة Job Queue، دعم multi-machine.
> **المدة:** 5 أيام عمل
> **ملاحظة:** هذه المرحلة كبيرة. يُنصح بتقسيمها على sprint منفصل.

## مهمة 5.1 — إضافة Object Storage (S3/R2)

**الوقت:** 1.5 يوم

### المتطلبات
- حساب على Cloudflare R2 (مجاني حتى 10 GB) أو AWS S3
- AWS credentials أو R2 Access Key

### إضافة boto3 للـ requirements
```bash
echo "boto3>=1.34.0" >> backend/requirements.txt
pip install boto3
```

### `backend/utils/storage.py` (جديد):

```python
"""Object Storage abstraction (works with S3 + R2 + MinIO)."""
import os
from typing import Optional
import boto3
from botocore.config import Config


class VideoStorage:
    def __init__(self):
        self.bucket = os.getenv("STORAGE_BUCKET")
        endpoint = os.getenv("STORAGE_ENDPOINT")  # مثل R2
        self.public_base = os.getenv("STORAGE_PUBLIC_BASE", "")

        config = Config(
            signature_version="s3v4",
            retries={"max_attempts": 3, "mode": "adaptive"},
        )
        self.client = boto3.client(
            "s3",
            endpoint_url=endpoint,
            aws_access_key_id=os.getenv("STORAGE_ACCESS_KEY"),
            aws_secret_access_key=os.getenv("STORAGE_SECRET_KEY"),
            config=config,
        )

    def upload_video(self, key: str, video_bytes: bytes) -> str:
        """رفع الفيديو وإرجاع الـ URL."""
        self.client.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=video_bytes,
            ContentType="video/mp4",
            CacheControl="public, max-age=86400",
        )
        if self.public_base:
            return f"{self.public_base}/{key}"
        return self.presigned_url(key, expires_in=3600)

    def presigned_url(self, key: str, expires_in: int = 3600) -> str:
        return self.client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket, "Key": key},
            ExpiresIn=expires_in,
        )

    def delete(self, key: str):
        self.client.delete_object(Bucket=self.bucket, Key=key)
```

### تعديل `routes.py` — استبدال video_b64

**في `_run_job_wrapper`، استبدل:**
```python
buf = io.BytesIO()
imageio.mimsave(buf, frames, format="mp4", fps=req.fps)
buf.seek(0)
job["video_b64"] = base64.b64encode(buf.read()).decode()
```

**بـ:**
```python
buf = io.BytesIO()
imageio.mimsave(buf, frames, format="mp4", fps=req.fps)
buf.seek(0)

if storage:
    key = f"videos/{job_id}.mp4"
    job["video_url"] = storage.upload_video(key, buf.read())
    job["video_key"] = key
else:
    # fallback للذاكرة (للتطوير المحلي بدون S3)
    job["video_b64"] = base64.b64encode(buf.read()).decode()
```

### إضافة `.env.example`

```
# Storage (Cloudflare R2 example)
STORAGE_BUCKET=ai-videos
STORAGE_ENDPOINT=https://<account-id>.r2.cloudflarestorage.com
STORAGE_ACCESS_KEY=...
STORAGE_SECRET_KEY=...
STORAGE_PUBLIC_BASE=https://videos.your-domain.com
```

---

## مهمة 5.2 — Job Queue باستخدام Redis Streams

**الوقت:** 1.5 يوم

### إضافة Redis للـ Go go.mod
```bash
cd cloud
go get github.com/redis/go-redis/v9
```

### `cloud/queue/redis_queue.go` (جديد):

```go
package queue

import (
    "context"
    "encoding/json"
    "github.com/redis/go-redis/v9"
)

const StreamName = "video_jobs"
const ConsumerGroup = "workers"

type Queue struct {
    rdb *redis.Client
}

func NewQueue(redisURL string) *Queue {
    opt, _ := redis.ParseURL(redisURL)
    return &Queue{rdb: redis.NewClient(opt)}
}

func (q *Queue) Init(ctx context.Context) error {
    // إنشاء consumer group لو لم يكن موجوداً
    _ = q.rdb.XGroupCreateMkStream(ctx, StreamName, ConsumerGroup, "0").Err()
    return nil
}

func (q *Queue) Enqueue(ctx context.Context, jobID string, payload any) error {
    data, _ := json.Marshal(payload)
    return q.rdb.XAdd(ctx, &redis.XAddArgs{
        Stream: StreamName,
        Values: map[string]any{"job_id": jobID, "payload": string(data)},
    }).Err()
}
```

ثم تعديل `WSHub.DispatchJob` ليستعمل `Queue.Enqueue` بدل WebSocket مباشرة، والـ Python worker يقرأ من Redis.

> **هذه المهمة طويلة. التفاصيل الكاملة في وثيقة منفصلة عند البدء بالتنفيذ.**

---

## مهمة 5.3 — تحسين BroadcastProgress (لا يحجب Hub)

**الموقع:** `cloud/handlers/ws_hub.go`
**الوقت:** 30 دقيقة

**استبدل:**
```go
func (h *WSHub) BroadcastProgress(msg WSMessage) {
    h.mu.RLock()
    defer h.mu.RUnlock()
    data, _ := json.Marshal(msg)
    for conn := range h.dashboards {
        h.writeMu.Lock()
        _ = conn.WriteMessage(1, data)
        h.writeMu.Unlock()
    }
}
```

**بـ:**
```go
func (h *WSHub) BroadcastProgress(msg WSMessage) {
    // 1. نسخ المفاتيح بسرعة، تحرير القفل
    h.mu.RLock()
    conns := make([]*websocket.Conn, 0, len(h.dashboards))
    for c := range h.dashboards {
        conns = append(conns, c)
    }
    h.mu.RUnlock()

    // 2. البث خارج القفل
    data, _ := json.Marshal(msg)
    var dead []*websocket.Conn

    for _, c := range conns {
        _ = c.SetWriteDeadline(time.Now().Add(5 * time.Second))
        if err := c.WriteMessage(websocket.TextMessage, data); err != nil {
            dead = append(dead, c)
        }
    }

    // 3. إزالة الاتصالات الميتة
    if len(dead) > 0 {
        h.mu.Lock()
        for _, c := range dead {
            delete(h.dashboards, c)
            _ = c.Close()
        }
        h.mu.Unlock()
    }
}
```

أضف `import "time"` إن لم يكن موجوداً.

---

## ✅ Exit Criteria للمرحلة 5

- [ ] الفيديوهات تُحفَظ في R2/S3
- [ ] `video_b64` لا يظهر في أي response
- [ ] `BroadcastProgress` لا يحجب لو dashboard بطيء
- [ ] (اختياري للنسخة الأولى) Job Queue يعمل
- [ ] Commit واضح بكل تغيير

---

# 🛡️ المرحلة 6 — تحصين الإنتاج

> **الهدف:** Security headers، logging هيكلي، monitoring، graceful errors.
> **المدة:** 5 أيام عمل

## مهمة 6.1 🟠 — Security Headers Middleware

**الموقع:** `cloud/middleware/security.go` (جديد)
**الوقت:** 30 دقيقة

```go
package middleware

import "github.com/gofiber/fiber/v2"

func SecurityHeaders(c *fiber.Ctx) error {
    c.Set("X-Frame-Options", "DENY")
    c.Set("X-Content-Type-Options", "nosniff")
    c.Set("Referrer-Policy", "strict-origin-when-cross-origin")
    c.Set("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
    c.Set("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    c.Set("Content-Security-Policy",
        "default-src 'self'; "+
        "img-src 'self' blob: data: https:; "+
        "media-src 'self' blob: https:; "+
        "connect-src 'self' wss: https:; "+
        "script-src 'self' 'unsafe-inline'; "+
        "style-src 'self' 'unsafe-inline'")
    return c.Next()
}
```

في `main.go`:
```go
app.Use(middleware.SecurityHeaders)
```

---

## مهمة 6.2 — Structured Logging مع Correlation IDs

**الوقت:** 2 ساعات

كل request يحصل على `request_id` وكل log يحويه. يساعد في debugging الـ distributed system.

تفاصيل التنفيذ تشمل:
- middleware في Go يضيف `X-Request-ID`
- تمرير الـ request_id في WebSocket messages
- Python يحوي الـ ID في كل log entry

---

## مهمة 6.3 — Prometheus Metrics

**الوقت:** 2 ساعات

في Go: `github.com/ansrivas/fiberprometheus/v2`
في Python: `prometheus-client` + endpoint `/metrics`

Metrics مهمة:
- `http_requests_total{endpoint,status}`
- `job_duration_seconds{profile,status}`
- `active_jobs_count`
- `model_load_time_seconds`
- `gpu_memory_used_bytes`

---

## مهمة 6.4 — Sentry Error Tracking

**الوقت:** 1 ساعة

Free tier كافٍ للمراحل الأولى.

```bash
pip install sentry-sdk[fastapi]
go get github.com/getsentry/sentry-go/fiber
```

---

## مهمة 6.5 — Refresh Tokens

**الوقت:** 1 يوم

- Access token: 15 دقيقة
- Refresh token: 7 أيام في httpOnly cookie
- جدول `revoked_tokens` للإبطال
- Endpoint `/auth/refresh`

---

## ✅ Exit Criteria للمرحلة 6

- [ ] Security headers مطبَّقة
- [ ] كل log فيه `request_id`
- [ ] Prometheus metrics متاحة
- [ ] Sentry يستقبل الأخطاء
- [ ] Refresh token flow يعمل

---

# 📚 المرحلة 7 — التوثيق والإطلاق

> **المدة:** 3 أيام

## مهمة 7.1 — OpenAPI Spec كامل

استخدام `swag init` في Go، و FastAPI يولّد الـ spec تلقائياً.

نشر الـ docs على `https://api.your-domain.com/docs`.

## مهمة 7.2 — Runbook للعمليات

`docs/RUNBOOK.md`:
- كيف نُنشئ مستخدماً جديداً؟
- كيف نُشغّل GPU machine؟
- كيف نشاهد logs الإنتاج؟
- كيف نُعيد تشغيل Cloud server بدون فقدان جلسات؟
- ماذا نفعل إذا ارتفع الـ active jobs > 100؟

## مهمة 7.3 — User Documentation

`docs/USER_GUIDE.md`:
- إنشاء حساب
- إرسال طلب فيديو
- أنواع الجودة
- حدود الخطط

## مهمة 7.4 — Deployment Checklist

`docs/DEPLOY.md`:
- متغيرات البيئة المطلوبة
- خطوات Railway deployment
- إعداد DNS
- إعداد Cloudflare
- اختبار smoke

---

# 🎯 الملخص النهائي

| المرحلة | المدة | الإجراءات | النتيجة |
|---|---|---|---|
| **1** | 1 يوم | إصلاح 8 bugs قاتلة | **النظام يعمل end-to-end** |
| **2** | 3 أيام | Auth حقيقي + JWT secret + Login UI | **آمن للعرض على شركاء** |
| **3** | 1 يوم | تنظيف + CI/CD + lifespan | **CI أخضر دائماً** |
| **4** | 3 أيام | اختبارات 60%+ | **Regressions تُكتشف فوراً** |
| **5** | 5 أيام | S3 + Queue + Performance | **يدعم 100+ مستخدم متزامن** |
| **6** | 5 أيام | Security headers + Observability | **Production-grade** |
| **7** | 3 أيام | Documentation + Runbook | **قابل للنشر بدون مهندسه** |
| **المجموع** | **21 يوم** | | **MVP → Production** |

---

# 📋 Checklist إجمالي

اطبع هذا واتركه على المكتب. اشطب كل بند عند انتهائه.

## المرحلة 1 (يوم 1)
- [ ] 1.1 إصلاح `/download` endpoint
- [ ] 1.2 توحيد `vram_profile` → `profile`
- [ ] 1.3 توحيد قائمة الـ profiles
- [ ] 1.4 استبدال requests بـ httpx async
- [ ] 1.5 إصلاح requirements.txt
- [ ] 1.6 إصلاح اختبارات Generator
- [ ] 1.7 تحديث Frontend لاستخدام /download
- [ ] 1.8 توحيد JobStatus values
- [ ] **E2E manual test** ينجح
- [ ] Commit `[Phase 1]`

## المرحلة 2 (أيام 2-4)
- [ ] 2.1 password_hash column
- [ ] 2.2 LoginHandler bcrypt
- [ ] 2.3 createuser CLI
- [ ] 2.4 JWT secret hardening
- [ ] 2.5 MACHINE_SECRET في headers
- [ ] 2.6 Login UI في React
- [ ] 2.7 Login rate limiting
- [ ] Commit `[Phase 2]`

## المرحلة 3 (يوم 5)
- [ ] 3.1 حذف الكود الميت
- [ ] 3.2 lifespan migration
- [ ] 3.3 GitHub Actions CI
- [ ] 3.4 ruff + pre-commit
- [ ] Commit `[Phase 3]`

## المرحلة 4 (أيام 6-8)
- [ ] 4.1 Python routes tests
- [ ] 4.2 Go API handlers tests
- [ ] 4.3 Go WSHub tests
- [ ] 4.4 Vitest setup + store tests
- [ ] Coverage thresholds في CI
- [ ] Commit `[Phase 4]`

## المرحلة 5 (أسبوع 2)
- [ ] 5.1 S3/R2 integration
- [ ] 5.2 Job Queue (Redis)
- [ ] 5.3 BroadcastProgress fix
- [ ] Commit `[Phase 5]`

## المرحلة 6 (أسبوع 3)
- [ ] 6.1 Security headers
- [ ] 6.2 Structured logging
- [ ] 6.3 Prometheus metrics
- [ ] 6.4 Sentry
- [ ] 6.5 Refresh tokens
- [ ] Commit `[Phase 6]`

## المرحلة 7 (أيام 19-21)
- [ ] 7.1 OpenAPI docs
- [ ] 7.2 RUNBOOK
- [ ] 7.3 USER_GUIDE
- [ ] 7.4 DEPLOY
- [ ] First production deployment
- [ ] Commit `[Phase 7] Production launch`

---

**نهاية الخطة الجراحية**

عند الشك أو ظهور مشكلة لم تُذكر هنا، **توقّف وطلب مراجعة**. هذه الخطة تغطي 95% مما هو متوقع، لكن الإنتاج يكشف دائماً 5% من المفاجآت.

*نسأل الله التوفيق.*
