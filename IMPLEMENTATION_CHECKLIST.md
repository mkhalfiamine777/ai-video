# 🔥 خطة تحصين مشروع AI Video Generator
**من MVP إلى Production-Ready**

**تاريخ الإنشاء:** 30 أبريل 2026  
**الحالة:** جاهز للتنفيذ  
**المرجع:** تقرير المراجعة الشاملة `2026-04-30_comprehensive_code_review.md`

---

## 📊 الملخص التنفيذي

هذه الخطة توضح **كيفية تحويل المشروع** من حالة MVP إلى نظام جاهز للإنتاج عبر 4 فئات رئيسية.

### المدة المقدرة:
- **الفئة 1 (الأمان):** 3-4 أيام - 🔴 **حرج**
- **الفئة 2 (الجودة):** 5-7 أيام - 🟠 **مهم**
- **الفئة 3 (المعمارية):** 5-7 أيام - 🟡 **تطويري**
- **الفئة 4 (الاختبارات):** 2-3 أسابيع - 🟢 **تحسينات**

**المجموع:** 4-5 أسابيع للوصول لـ Production-Ready

---

# 🔥 الفئة 1: الأمان والخصوصية (حرج جداً)

## المشكلة:
- ❌ **لا يوجد نظام authentication**
- ❌ **WebSocket بدون security**
- ❌ **CORS مفتوحة للكل**
- ❌ **Default secrets في الكود**
- ❌ **لا يوجد rate limiting**

---

## 🎯 المهمة 1.1: تأمين الـ API (JWT Authentication)

### الحالة الحالية:
```go
// cloud/main.go - بدون أي authentication
api.Post("/generate", handlers.GenerateHandler(hub, database))
api.Get("/jobs/:id", handlers.JobStatusHandler(database))
```

### الخطوات المطلوبة:

#### 1.1.1 إضافة JWT Dependencies في Go
```bash
# في cloud/
go get github.com/golang-jwt/jwt/v5
go get github.com/google/uuid
```

**ملف:** `cloud/go.mod`

#### 1.1.2 إنشاء Auth Package
**ملف جديد:** `cloud/auth/jwt.go`

```go
package auth

import (
	"time"
	"github.com/golang-jwt/jwt/v5"
)

type Claims struct {
	UserID string `json:"user_id"`
	Email  string `json:"email"`
	jwt.RegisteredClaims
}

var JWTSecret = []byte("your-secret-key-from-env")  // سيأتي من ENV

func GenerateToken(userID, email string) (string, error) {
	claims := Claims{
		UserID: userID,
		Email:  email,
		RegisteredClaims: jwt.RegisteredClaims{
			ExpiresAt: jwt.NewNumericDate(time.Now().Add(24 * time.Hour)),
		},
	}
	token := jwt.NewWithClaims(jwt.SigningMethodHS256, claims)
	return token.SignedString(JWTSecret)
}

func ValidateToken(tokenString string) (*Claims, error) {
	claims := &Claims{}
	token, err := jwt.ParseWithClaims(tokenString, claims, func(token *jwt.Token) (interface{}, error) {
		return JWTSecret, nil
	})
	if err != nil || !token.Valid {
		return nil, err
	}
	return claims, nil
}
```

**المدة:** 30 دقيقة

#### 1.1.3 إضافة Middleware للتحقق من التوكن
**ملف جديد:** `cloud/middleware/auth.go`

```go
package middleware

import (
	"strings"
	"ai-video-cloud/auth"
	"github.com/gofiber/fiber/v2"
)

func JWTMiddleware(c *fiber.Ctx) error {
	authHeader := c.Get("Authorization")
	if authHeader == "" {
		return c.Status(401).JSON(fiber.Map{
			"error": "التوكن مفقود",
		})
	}

	parts := strings.Split(authHeader, " ")
	if len(parts) != 2 || parts[0] != "Bearer" {
		return c.Status(401).JSON(fiber.Map{
			"error": "صيغة التوكن خاطئة (استخدم: Bearer <token>)",
		})
	}

	claims, err := auth.ValidateToken(parts[1])
	if err != nil {
		return c.Status(401).JSON(fiber.Map{
			"error": "التوكن غير صحيح أو منتهي الصلاحية",
		})
	}

	// حفظ البيانات للاستخدام لاحقاً
	c.Locals("userID", claims.UserID)
	c.Locals("email", claims.Email)

	return c.Next()
}
```

**المدة:** 20 دقيقة

#### 1.1.4 إضافة مسار Login بسيط
**تعديل:** `cloud/handlers/api.go`

```go
// أضف هذه الدالة الجديدة

type LoginRequest struct {
	Email    string `json:"email" validate:"required,email"`
	Password string `json:"password" validate:"required,min=8"`
}

func LoginHandler() fiber.Handler {
	return func(c *fiber.Ctx) error {
		var req LoginRequest
		if err := c.BodyParser(&req); err != nil {
			return c.Status(400).JSON(fiber.Map{
				"error": "صيغة الطلب خاطئة",
			})
		}

		// تحقق من المستخدم من DB (استخدم bcrypt للمقارنة)
		// للتطوير، استخدم قيم ثابتة:
		if req.Email != "user@example.com" || req.Password != "password123" {
			return c.Status(401).JSON(fiber.Map{
				"error": "بيانات المستخدم غير صحيحة",
			})
		}

		token, err := auth.GenerateToken(req.Email, req.Email)
		if err != nil {
			return c.Status(500).JSON(fiber.Map{
				"error": "فشل في إنشاء التوكن",
			})
		}

		return c.JSON(fiber.Map{
			"token":   token,
			"expires": "24h",
		})
	}
}
```

**المدة:** 30 دقيقة

#### 1.1.5 تطبيق Middleware على المسارات المحمية
**تعديل:** `cloud/main.go`

```go
// قبل:
api := app.Group("/api/v1")
api.Post("/generate", handlers.GenerateHandler(hub, database))

// بعد:
api := app.Group("/api/v1")
api.Post("/login", handlers.LoginHandler())  // بدون حماية

// تطبيق الـ middleware على المسارات المحمية
protected := api.Group("")
protected.Use(middleware.JWTMiddleware)
protected.Post("/generate", handlers.GenerateHandler(hub, database))
protected.Get("/jobs/:id", handlers.JobStatusHandler(database))
protected.Get("/jobs", handlers.ListJobsHandler(database))
protected.Delete("/jobs/:id", handlers.CancelJobHandler(hub, database))
```

**المدة:** 15 دقيقة

#### ✅ المؤشرات:
- [ ] `cloud/auth/jwt.go` مكتمل وخالي من الأخطاء
- [ ] `cloud/middleware/auth.go` مكتمل
- [ ] `cloud/handlers/api.go` محدث
- [ ] `cloud/main.go` محدث
- [ ] `go mod tidy` بدون أخطاء

**الوقت الإجمالي:** ~2 ساعة

---

## 🎯 المهمة 1.2: تأمين الـ WebSocket

### الحالة الحالية:
```go
// cloud/main.go - بدون authentication
app.Get("/ws/machine", handlers.MachineWSHandler(hub))
app.Get("/ws/dashboard", handlers.DashboardWSHandler(hub))
```

**المشكلة:** أي شخص يمكنه الاتصال!

### الخطوات المطلوبة:

#### 1.2.1 تحديث MachineWSHandler
**تعديل:** `cloud/handlers/ws_hub.go`

```go
func MachineWSHandler(hub *WSHub) fiber.Handler {
	return func(c *fiber.Ctx) error {
		// التحقق من التوكن من Query Parameter
		token := c.Query("token")
		if token == "" {
			return c.Status(401).SendString("توكن مفقود")
		}

		claims, err := auth.ValidateToken(token)
		if err != nil {
			return c.Status(401).SendString("توكن غير صحيح")
		}

		// تسجيل الآلة بـ ID فريد
		c.Locals("machineID", claims.UserID)

		// WebSocket Upgrade
		ws.IsWebSocketUpgrade(c)
		
		if err := ws.New(c, func(conn *ws.Conn) {
			hub.HandleMachine(conn, claims.UserID)
		})(c); err != nil {
			return err
		}
		return nil
	}
}
```

**المدة:** 20 دقيقة

#### 1.2.2 تحديث DashboardWSHandler
**تعديل:** `cloud/handlers/ws_hub.go` (نفس النمط)

```go
func DashboardWSHandler(hub *WSHub) fiber.Handler {
	return func(c *fiber.Ctx) error {
		token := c.Query("token")
		if token == "" {
			return c.Status(401).SendString("توكن مفقود")
		}

		claims, err := auth.ValidateToken(token)
		if err != nil {
			return c.Status(401).SendString("توكن غير صحيح")
		}

		c.Locals("userID", claims.UserID)

		ws.IsWebSocketUpgrade(c)
		
		if err := ws.New(c, func(conn *ws.Conn) {
			hub.HandleDashboard(conn, claims.UserID)
		})(c); err != nil {
			return err
		}
		return nil
	}
}
```

**المدة:** 20 دقيقة

#### 1.2.3 تحديث Frontend للإرسال مع التوكن
**تعديل:** `frontend/src/App.jsx`

```javascript
// أضف هذا في المتغيرات العامة:
const getWebSocketURL = () => {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const token = localStorage.getItem('token');  // احفظ التوكن هنا
    return `${protocol}//${window.location.host}/ws/dashboard?token=${token}`;
};

// استخدم عند الاتصال:
const ws = new WebSocket(getWebSocketURL());
```

**المدة:** 15 دقيقة

#### ✅ المؤشرات:
- [ ] WebSocket يتطلب توكن صحيح
- [ ] توكن غير صحيح ترفضه الخادم
- [ ] Frontend يرسل التوكن صحيح
- [ ] لا يوجد خطأ في الاتصال

**الوقت الإجمالي:** ~1 ساعة

---

## 🎯 المهمة 1.3: إدارة الأسرار (Secrets Management)

### الحالة الحالية - ❌ خطرة جداً:

**Python - `backend/ws_client.py`:**
```python
self.secret = os.getenv("MACHINE_SECRET", "supersecret123")  # ❌ Default خطر!
self.uri = os.getenv("WS_URL", "ws://localhost:3000/ws/machine")
```

**Go - `cloud/main.go`:**
```go
// JWTSecret مفترض من ENV لكن قد لا يكون محدد
```

### الخطوات المطلوبة:

#### 1.3.1 تحديث Python - إجبار المتغيرات البيئية
**تعديل:** `backend/ws_client.py`

```python
import os
import sys

class CloudBridge:
    def __init__(self):
        # ❌ قديم:
        # self.secret = os.getenv("MACHINE_SECRET", "supersecret123")
        
        # ✅ جديد - إجباري:
        self.secret = os.getenv("MACHINE_SECRET")
        if not self.secret:
            raise ValueError(
                "❌ خطأ حرج: متغير البيئة MACHINE_SECRET غير محدد!\n"
                "اجبر عليه قبل تشغيل البرنامج:\n"
                "  export MACHINE_SECRET='your-secret-key'\n"
                "  python backend/main.py"
            )
        
        self.uri = os.getenv("WS_URL")
        if not self.uri:
            raise ValueError(
                "❌ خطأ حرج: متغير البيئة WS_URL غير محدد!\n"
                "اجبر عليه قبل التشغيل:\n"
                "  export WS_URL='ws://your-server:3000/ws/machine'"
            )
```

**المدة:** 15 دقيقة

#### 1.3.2 تحديث Go - إجبار JWTSecret
**تعديل:** `cloud/main.go`

```go
import (
    "os"
    "log"
    "ai-video-cloud/auth"
)

func main() {
    // ✅ إجبار المتغيرات الحساسة
    jwtSecret := os.Getenv("JWT_SECRET")
    if jwtSecret == "" {
        log.Fatal("❌ خطأ حرج: JWT_SECRET غير محدد! اجبره قبل التشغيل")
    }
    
    auth.JWTSecret = []byte(jwtSecret)

    machineSecret := os.Getenv("MACHINE_SECRET")
    if machineSecret == "" {
        log.Fatal("❌ خطأ حرج: MACHINE_SECRET غير محدد! اجبره قبل التشغيل")
    }

    // البقية...
    database := db.Connect(os.Getenv("DATABASE_URL"))
    // ...
}
```

**المدة:** 15 دقيقة

#### 1.3.3 إنشاء `.env.example` (للتوثيق)
**ملف جديد:** `.env.example`

```bash
# === أمان ===
JWT_SECRET=your-super-secret-jwt-key-change-this-in-production
MACHINE_SECRET=your-machine-communication-secret-change-this
ENVIRONMENT=production  # أو development

# === Database ===
DATABASE_URL=postgresql://user:password@localhost:5432/ai_video
POSTGRES_PASSWORD=secure-password

# === Backend Python ===
WS_URL=wss://your-domain.com/ws/machine
VRAM_PROFILE=balanced

# === Frontend ===
REACT_APP_API_URL=https://your-domain.com/api/v1
REACT_APP_WS_URL=wss://your-domain.com/ws/dashboard

# === تطوير فقط ===
DEBUG=false
LOG_LEVEL=info
```

**تعليق مهم في README:**
```markdown
# 🔐 إعداد البيئة

**IMPORTANT:** قبل التشغيل:
1. انسخ `.env.example` إلى `.env`
2. غير جميع القيم الحساسة
3. لا تضع `.env` في Git (استخدم `.gitignore`)
```

**المدة:** 15 دقيقة

#### ✅ المؤشرات:
- [ ] جميع Default Secrets محذوفة
- [ ] المتغيرات البيئية إجبارية (يرفع الخطأ إذا لم توجد)
- [ ] `.env.example` موثقة
- [ ] `.gitignore` يحتوي على `.env`

**الوقت الإجمالي:** ~45 دقيقة

---

## 🎯 المهمة 1.4: الحماية من الهجمات

### المشكلة:
- ❌ CORS مفتوحة للكل
- ❌ No Rate Limiting
- ❌ No Input Validation

### الخطوات المطلوبة:

#### 1.4.1 تخصيص CORS
**تعديل:** `cloud/main.go`

```go
// قبل:
app.Use(cors.New(cors.Config{
    AllowOrigins: "*",  // ❌ خطر جداً!
}))

// بعد:
allowedOrigins := []string{
    "https://yourdomain.com",
    "https://app.yourdomain.com",
}

// للتطوير فقط:
if os.Getenv("ENVIRONMENT") == "development" {
    allowedOrigins = append(allowedOrigins, "http://localhost:3000", "http://localhost:5173")
}

app.Use(cors.New(cors.Config{
    AllowOrigins:     strings.Join(allowedOrigins, ","),
    AllowMethods:     "GET,POST,DELETE",
    AllowHeaders:     "Origin, Content-Type, Authorization",
    AllowCredentials: true,
}))
```

**المدة:** 20 دقيقة

#### 1.4.2 إضافة Rate Limiter
**تثبيت:**
```bash
go get github.com/gofiber/limiter/v2
```

**تعديل:** `cloud/main.go`

```go
import "github.com/gofiber/limiter/v2"

app := fiber.New()

// Rate Limiter: 10 طلبات في الدقيقة لكل IP
app.Use(limiter.New(limiter.Config{
    Max:        10,
    Expiration: 1 * time.Minute,
}))
```

**تطبيق Rate Limiting أكثر تشدداً على مسارات معينة:**

```go
// للـ generate endpoint (تطبيق يدوي)
api.Post("/generate", func(c *fiber.Ctx) error {
    // تحديد 2 طلب في 5 دقائق فقط
    limiter := limiter.New(limiter.Config{
        Max:        2,
        Expiration: 5 * time.Minute,
    })
    return limiter.Handler(handlers.GenerateHandler(hub, database))(c)
})
```

**المدة:** 25 دقيقة

#### 1.4.3 تفعيل Input Validation في Go
**تثبيت:**
```bash
go get github.com/go-playground/validator/v10
```

**تعديل:** `cloud/handlers/api.go`

```go
import "github.com/go-playground/validator/v10"

type GenerateRequest struct {
    Prompt          string `json:"prompt" validate:"required,min=3,max=500"`
    NegativePrompt  string `json:"negative_prompt" validate:"max=500"`
    DurationSeconds int    `json:"duration_seconds" validate:"min=1,max=600"`  // Max 10 دقائق
    QualityPreset   string `json:"quality_preset" validate:"required,oneof=ultra_safe balanced"`
    FPS             int    `json:"fps" validate:"min=4,max=60"`
}

func GenerateHandler(hub *WSHub, database *db.DB) fiber.Handler {
    validate := validator.New()
    
    return func(c *fiber.Ctx) error {
        var req GenerateRequest
        if err := c.BodyParser(&req); err != nil {
            return c.Status(400).JSON(fiber.Map{
                "error": "فشل في تحليل الطلب",
            })
        }

        // تفعيل Validation
        if err := validate.Struct(req); err != nil {
            return c.Status(400).JSON(fiber.Map{
                "error": fmt.Sprintf("بيانات غير صحيحة: %v", err),
            })
        }

        // البقية...
    }
}
```

**المدة:** 20 دقيقة

#### 1.4.4 تفعيل Input Validation في Python
**التحقق:** `backend/main.py` يستخدم بالفعل Pydantic ✅

لكن يجب تحسينه:

```python
# قبل:
class GenerateRequest(BaseModel):
    prompt: str = Field(..., min_length=3, max_length=500)

# بعد:
from pydantic import BaseModel, Field, validator
import re

class GenerateRequest(BaseModel):
    prompt: str = Field(..., min_length=3, max_length=500)
    negative_prompt: str = Field(default="", max_length=500)
    profile: str = Field(default=DEFAULT_PROFILE)
    seed: Optional[int] = Field(default=None, ge=0, le=2**32-1)
    fps: int = Field(default=8, ge=4, le=24)

    @validator('prompt')
    def prompt_no_injection(cls, v):
        # منع Prompt Injection attacks
        dangerous_patterns = [
            r'__import__',
            r'exec\(',
            r'eval\(',
            r'subprocess',
        ]
        for pattern in dangerous_patterns:
            if re.search(pattern, v, re.IGNORECASE):
                raise ValueError(f"منع نمط خطر: {pattern}")
        return v

    @validator('profile')
    def valid_profile(cls, v):
        if v not in VRAM_PROFILES:
            raise ValueError(f"Profile غير صحيح. الخيارات: {list(VRAM_PROFILES.keys())}")
        return v
```

**المدة:** 15 دقيقة

#### ✅ المؤشرات:
- [ ] CORS قيدت على النطاقات المسموحة
- [ ] Rate Limiting يعمل (اختبر مع curl)
- [ ] Input Validation في Go وPython
- [ ] الطلبات الخاطئة ترجع 400/422

**الوقت الإجمالي:** ~1.5 ساعة

---

## 📊 ملخص الفئة 1

| المهمة | المدة | الحالة |
|--------|-------|--------|
| 1.1 JWT Auth | ~2 ساعة | - [ ] |
| 1.2 WebSocket Security | ~1 ساعة | - [ ] |
| 1.3 Secrets Management | ~45 دقيقة | - [ ] |
| 1.4 Attack Protection | ~1.5 ساعة | - [ ] |
| **المجموع** | **~5 ساعات** | - [ ] |

### التحقق النهائي من الفئة 1:
```bash
# اختبر JWT:
curl -X POST http://localhost:3000/api/v1/login \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"password123"}'

# اختبر Rate Limiting:
for i in {1..15}; do curl http://localhost:3000/api/v1/jobs; done

# اختبر Input Validation:
curl -X POST http://localhost:3000/api/v1/generate \
  -H "Authorization: Bearer <token>" \
  -d '{"prompt":"a"}'  # يجب أن يرفع خطأ (min=3)
```

---

# 🛠️ الفئة 2: جودة الكود والموثوقية (مهم)

## المشكلة:
- ❌ Logging ضعيف (استخدام `print()`)
- ❌ Error Handling سيء (`pass` في except blocks)
- ❌ عدم وجود Input Validation شامل
- ❌ عدم وجود Timeouts

---

## 🎯 المهمة 2.1: نظام Logging الشامل

### 2.1.1 Python - استبدال print بـ logging
**تعديل:** `backend/main.py`

```python
# قبل:
import logging
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

# بعد - إعداد احترافي:
import logging
import sys
from logging.handlers import RotatingFileHandler

def setup_logger():
    logger = logging.getLogger(__name__)
    logger.setLevel(logging.DEBUG)
    
    # Handler للـ Console
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_format = logging.Formatter(
        '%(asctime)s [%(levelname)s] %(name)s — %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    console_handler.setFormatter(console_format)
    
    # Handler للـ File (Rotating)
    file_handler = RotatingFileHandler(
        'logs/backend.log',
        maxBytes=10485760,  # 10MB
        backupCount=5
    )
    file_handler.setLevel(logging.DEBUG)
    file_format = logging.Formatter(
        '%(asctime)s [%(levelname)s] %(name)s — %(funcName)s:%(lineno)d — %(message)s'
    )
    file_handler.setFormatter(file_format)
    
    logger.addHandler(console_handler)
    logger.addHandler(file_handler)
    
    return logger

logger = setup_logger()
```

**استخدام:**
```python
# استبدل جميع print بـ logger:
# قبل:
# print("Starting server...")

# بعد:
logger.info("Starting server...")
logger.debug(f"Configuration: {config}")
logger.warning("Low VRAM detected")
logger.error("Failed to load model", exc_info=True)
logger.critical("GPU not available!")
```

**المدة:** 30 دقيقة

### 2.1.2 Go - إضافة zerolog أو zap
**تثبيت:**
```bash
go get github.com/rs/zerolog
```

**إنشاء:** `cloud/logging/logger.go`

```go
package logging

import (
	"os"
	"github.com/rs/zerolog"
)

func NewLogger() zerolog.Logger {
	return zerolog.New(os.Stderr).
		With().
		Timestamp().
		Caller().
		Logger()
}
```

**استخدام في handlers:**
```go
import "ai-video-cloud/logging"

logger := logging.NewLogger()

logger.Info().
	Str("user_id", userID).
	Int("job_count", hub.ActiveJobs()).
	Msg("User generated new job")

logger.Error().
	Err(err).
	Str("job_id", jobID).
	Msg("Failed to dispatch job")
```

**المدة:** 25 دقيقة

### 2.1.3 تطبيق Logging على جميع الملفات
**الملفات المطلوبة تحديثها:**

**Python:**
- [ ] `backend/main.py` - استبدل print
- [ ] `backend/engine/generator.py` - لكل خطوة توليد
- [ ] `backend/ws_client.py` - لكل اتصال websocket

**Go:**
- [ ] `cloud/handlers/api.go` - لكل API call
- [ ] `cloud/handlers/ws_hub.go` - لكل حدث
- [ ] `cloud/db/postgres.go` - لكل DB operation

**المدة:** 45 دقيقة

#### ✅ المؤشرات:
- [ ] لا يوجد `print()` في Production code
- [ ] كل Exception موثقة بـ logger.error()
- [ ] Logs يكتب في `logs/` directory
- [ ] Log files rotate تلقائياً

**الوقت الإجمالي:** ~1.5 ساعة

---

## 🎯 المهمة 2.2: Error Handling الاحترافي

### 2.2.1 إزالة جميع `pass` و `except` الفارغة

**البحث:**
```bash
grep -r "except.*:\s*pass" backend/
grep -r "except.*:\s*$" backend/
```

**المثال:** `backend/ws_client.py`

```python
# قبل - ❌ خطر:
async def _send(self, data: dict):
    try:
        # يمكن أن يفشل الاتصال
        pass
    except Exception:
        pass  # ❌ الخطأ يُتجاهل تماماً!

# بعد - ✅ احترافي:
async def _send(self, data: dict):
    try:
        if self.active_websocket:
            await self.active_websocket.send(json.dumps(data))
    except websockets.exceptions.ConnectionClosed:
        logger.warning("WebSocket connection closed, will retry on next update")
        self.active_websocket = None
    except Exception as e:
        logger.error(f"Failed to send progress update: {e}", exc_info=True)
```

**المدة:** 45 دقيقة

### 2.2.2 توحيد Error Responses

**إنشاء:** `cloud/response/error.go`

```go
package response

import "github.com/gofiber/fiber/v2"

type ErrorResponse struct {
	Code    string `json:"code"`           // e.g., "INVALID_INPUT"
	Message string `json:"message"`       // رسالة بسيطة للمستخدم
	Details string `json:"details,omitempty"`  // تفاصيل تقنية (للـ debug)
}

func Error(c *fiber.Ctx, statusCode int, errorCode string, message string, details string) error {
	return c.Status(statusCode).JSON(ErrorResponse{
		Code:    errorCode,
		Message: message,
		Details: details,
	})
}

// الأخطاء الشائعة:
func ValidationError(c *fiber.Ctx, field string) error {
	return Error(c, fiber.StatusBadRequest, "VALIDATION_ERROR", 
		"البيانات غير صحيحة", field)
}

func AuthenticationError(c *fiber.Ctx) error {
	return Error(c, fiber.StatusUnauthorized, "UNAUTHORIZED",
		"توكن غير صحيح أو منتهي الصلاحية", "")
}

func ServerError(c *fiber.Ctx, err error) error {
	logger := logging.NewLogger()
	logger.Error().Err(err).Msg("Internal server error")
	
	return Error(c, fiber.StatusInternalServerError, "SERVER_ERROR",
		"حدث خطأ في السيرفر", "")
}
```

**الاستخدام:**
```go
if req.Prompt == "" {
	return response.ValidationError(c, "prompt field is empty")
}
```

**المدة:** 30 دقيقة

### 2.2.3 Database Error Handling

**تعديل:** `cloud/db/postgres.go`

```go
// قبل:
func (d *DB) CreateJob(id, prompt, quality string) {
    if d.pool == nil { return }
    d.pool.Exec(context.Background(),
        `INSERT INTO jobs(id,prompt,quality_preset) VALUES($1,$2,$3)`,
        id, prompt, quality)
    // ❌ الأخطاء يُتجاهلها!
}

// بعد:
func (d *DB) CreateJob(ctx context.Context, id, prompt, quality string) error {
    if d.pool == nil {
        return fmt.Errorf("database connection not available")
    }
    
    cmd, err := d.pool.Exec(ctx,
        `INSERT INTO jobs(id,prompt,quality_preset) VALUES($1,$2,$3)`,
        id, prompt, quality)
    
    if err != nil {
        logger.Error().
            Err(err).
            Str("job_id", id).
            Msg("Failed to create job in database")
        return fmt.Errorf("database insert failed: %w", err)
    }
    
    if cmd.RowsAffected() == 0 {
        return fmt.Errorf("job was not inserted (0 rows affected)")
    }
    
    return nil
}
```

**المدة:** 25 دقيقة

### 2.2.4 Python - Async Exception Handling

**تعديل:** `backend/engine/generator.py`

```python
# قبل:
def generate_video(...):
    try:
        # كود معقد
        pass
    except:
        pass  # ❌

# بعد:
async def generate_video(...) -> dict:
    job_id = None
    try:
        logger.info(f"Starting generation for prompt: {prompt[:50]}...")
        
        # كود التوليد
        result = await self._run_generation(prompt, ...)
        
        logger.info(f"Generation completed for job {job_id}")
        return {"status": "done", "path": result}
        
    except torch.cuda.OutOfMemoryError:
        logger.error(f"GPU Out of Memory for job {job_id}")
        return {"status": "error", "message": "GPU memory exhausted"}
        
    except Exception as e:
        logger.error(f"Unexpected error in generation: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}
```

**المدة:** 20 دقيقة

#### ✅ المؤشرات:
- [ ] لا يوجد `pass` في except blocks
- [ ] جميع الأخطاء موثقة بـ logger
- [ ] Error responses موحدة
- [ ] Database errors معالجة بشكل صحيح

**الوقت الإجمالي:** ~2 ساعات

---

## 🎯 المهمة 2.3: ضبط Timeouts

### 2.3.1 Python - FastAPI Timeouts

```python
# في backend/main.py
from fastapi import FastAPI

app = FastAPI()

# Timeout على جميع الطلبات
@app.middleware("http")
async def timeout_middleware(request: Request, call_next):
    try:
        return await asyncio.wait_for(call_next(request), timeout=300)  # 5 دقائق
    except asyncio.TimeoutError:
        logger.error(f"Request timeout: {request.url}")
        return JSONResponse(
            status_code=504,
            content={"error": "Request took too long"}
        )
```

### 2.3.2 Go - Request Timeouts

```go
// في cloud/main.go
app := fiber.New(fiber.Config{
    ReadTimeout:  15 * time.Second,
    WriteTimeout: 15 * time.Second,
    IdleTimeout:  60 * time.Second,
})
```

**المدة:** 15 دقيقة

#### ✅ المؤشرات:
- [ ] Requests لا تتعطل للأبد
- [ ] Timeout مناسب (300s للـ GPU tasks)

**الوقت الإجمالي:** ~15 دقيقة

---

## 📊 ملخص الفئة 2

| المهمة | المدة | الحالة |
|--------|-------|--------|
| 2.1 Logging System | ~1.5 ساعة | - [ ] |
| 2.2 Error Handling | ~2 ساعات | - [ ] |
| 2.3 Timeouts | ~15 دقيقة | - [ ] |
| **المجموع** | **~4 ساعات** | - [ ] |

---

# 🏗️ الفئة 3: المعمارية والهيكلة (تطويري)

## المشكلة:
- ❌ Backend Python monolith (main.py كبير جداً)
- ❌ عدم وجود auto-registration
- ❌ Duplicate code (backup_old_code, hardened_backend)

---

## 🎯 المهمة 3.1: تفكيك Backend Python

### الهيكل الحالي:
```
backend/
├── main.py (100+ سطر)
├── ws_client.py
├── engine/
│   ├── generator.py
│   └── encoder.py
└── requirements.txt
```

### الهيكل المطلوب:
```
backend/
├── main.py (50 سطر فقط - التشغيل)
├── models/
│   ├── request.py (GenerateRequest)
│   ├── response.py (JobResponse, etc.)
│   └── config.py (VRAM_PROFILES, etc.)
├── routes/
│   ├── generate.py (POST /generate)
│   ├── status.py (GET /status/{id})
│   └── health.py (GET /health)
├── network/
│   ├── ws_client.py (Cloud Bridge)
│   └── constants.py (URLs, etc.)
├── core/
│   ├── engine/
│   │   ├── generator.py
│   │   └── encoder.py
│   └── memory.py (VRAM management)
├── utils/
│   ├── logging.py
│   ├── errors.py
│   └── validators.py
└── requirements.txt
```

### الخطوات:

#### 3.1.1 إنشاء المجلدات والملفات
```bash
mkdir backend/models backend/routes backend/network backend/core backend/utils
```

#### 3.1.2 نقل Models

**ملف جديد:** `backend/models/request.py`
```python
from pydantic import BaseModel, Field, validator
from typing import Optional

class GenerateRequest(BaseModel):
    prompt: str = Field(..., min_length=3, max_length=500)
    negative_prompt: str = Field(default="...", max_length=500)
    profile: str = Field(default="ultra_safe")
    seed: Optional[int] = Field(default=42)
    fps: int = Field(default=8, ge=4, le=24)
```

**ملف جديد:** `backend/models/response.py`
```python
from enum import Enum
from pydantic import BaseModel

class JobStatus(str, Enum):
    queued = "queued"
    running = "running"
    done = "done"
    failed = "failed"

class JobResponse(BaseModel):
    job_id: str
    status: JobStatus
    progress: int
    current_step: int
    total_steps: int
    error: Optional[str] = None
```

#### 3.1.3 نقل Routes

**ملف جديد:** `backend/routes/generate.py`
```python
from fastapi import APIRouter, BackgroundTasks, HTTPException
from ..models.request import GenerateRequest
from ..models.response import JobResponse, JobStatus
from ..core.engine.generator import VideoGenerator

router = APIRouter()
generator = VideoGenerator()
jobs = {}

@router.post("/generate", response_model=JobResponse)
async def generate(req: GenerateRequest, bg_tasks: BackgroundTasks):
    job_id = generate_job_id()
    jobs[job_id] = {"status": JobStatus.queued, "progress": 0}
    
    bg_tasks.add_task(generator.generate, job_id, req)
    
    return JobResponse(job_id=job_id, status=JobStatus.queued, ...)
```

#### 3.1.4 تحديث main.py

**تعديل:** `backend/main.py` (بعد 50 سطر فقط)

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routes import generate, status, health
from utils.logging import setup_logger

logger = setup_logger()

app = FastAPI(
    title="CogVideoX API",
    version="2.0.0",
)

app.add_middleware(CORSMiddleware, allow_origins=["*"])

# ربط الـ Routes
app.include_router(generate.router, prefix="/api", tags=["generate"])
app.include_router(status.router, prefix="/api", tags=["status"])
app.include_router(health.router, prefix="/api", tags=["health"])

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting CogVideoX API server...")
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

**المدة:** 1.5 ساعة

---

## 🎯 المهمة 3.2: Auto-Registration

### المشكلة:
عندما يشتغل Python Engine، يجب يرسل الرابط تلقائياً للسيرفر Go.

### الحل:

**ملف جديد:** `backend/network/registry.py`

```python
import requests
import os
import logging

logger = logging.getLogger(__name__)

class EngineRegistry:
    def __init__(self, go_server_url: str, engine_id: str, tunnel_url: str):
        self.go_server_url = go_server_url
        self.engine_id = engine_id
        self.tunnel_url = tunnel_url

    def register(self) -> bool:
        """تسجيل المحرك في السيرفر الرئيسي"""
        try:
            response = requests.post(
                f"{self.go_server_url}/api/v1/register-engine",
                json={
                    "engine_id": self.engine_id,
                    "ws_url": self.tunnel_url + "/ws/machine",
                    "vram_profile": os.getenv("VRAM_PROFILE", "balanced")
                },
                timeout=10
            )
            response.raise_for_status()
            logger.info(f"✅ Engine registered successfully: {self.engine_id}")
            return True
        except Exception as e:
            logger.error(f"❌ Failed to register engine: {e}")
            return False

    def heartbeat(self):
        """إرسال نبض حياة دوري"""
        try:
            requests.post(
                f"{self.go_server_url}/api/v1/engine-heartbeat",
                json={"engine_id": self.engine_id},
                timeout=5
            )
        except:
            pass  # لا مشكلة إذا فشل heartbeat
```

**تعديل:** `backend/main.py`

```python
from network.registry import EngineRegistry
import os

# عند البدء
registry = EngineRegistry(
    go_server_url=os.getenv("GO_SERVER_URL", "http://localhost:3000"),
    engine_id=os.getenv("ENGINE_ID", "default-engine"),
    tunnel_url=os.getenv("TUNNEL_URL")  # سيأتي من Colab/railway
)

if __name__ == "__main__":
    # تسجيل نفسك أولاً
    if not registry.register():
        logger.warning("Failed to register, but starting anyway...")
    
    # شغل الـ server
    uvicorn.run(app, ...)
```

**المدة:** 45 دقيقة

---

## 🎯 المهمة 3.3: حذف الـ Backup Code

### التنظيف:

```bash
# احذف الـ backup المقدم:
rm -rf backup_old_code/

# أرشف hardened_backend بعيداً:
mkdir _archives
mv hardened_backend/ _archives/hardened_backend_backup_2026-04-30
```

**تحديث:** `.gitignore`

```
_archives/
*.bak
backup_*
old_*
```

**المدة:** 5 دقائق

---

## 📊 ملخص الفئة 3

| المهمة | المدة | الحالة |
|--------|-------|--------|
| 3.1 Refactor Backend | ~1.5 ساعة | - [ ] |
| 3.2 Auto-Registration | ~45 دقيقة | - [ ] |
| 3.3 Code Cleanup | ~5 دقائق | - [ ] |
| **المجموع** | **~2.25 ساعات** | - [ ] |

---

# 🧪 الفئة 4: الاختبارات والمراقبة (الجودة)

## المشكلة:
- ❌ لا توجد tests (0%)
- ❌ لا يوجد monitoring
- ❌ لا يوجد health checks متقدمة

---

## 🎯 المهمة 4.1: كتابة الاختبارات

### Python - pytest

**ملف جديد:** `backend/tests/test_generate.py`

```python
import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_generate_missing_prompt():
    """اختبر أن الطلب بدون prompt يفشل"""
    response = client.post("/api/generate", json={})
    assert response.status_code == 422  # Validation error

def test_generate_valid_request():
    """اختبر طلب صحيح"""
    response = client.post("/api/generate", json={
        "prompt": "A beautiful sunset over the ocean",
        "profile": "ultra_safe",
    })
    assert response.status_code == 200
    assert "job_id" in response.json()

def test_get_job_status():
    """اختبر استعلام حالة المهمة"""
    # أولاً أنشئ مهمة
    gen_resp = client.post("/api/generate", json={
        "prompt": "Test video"
    })
    job_id = gen_resp.json()["job_id"]
    
    # ثم استعلم عن حالتها
    status_resp = client.get(f"/api/status/{job_id}")
    assert status_resp.status_code == 200
```

### Go - testing

**ملف جديد:** `cloud/handlers/api_test.go`

```go
package handlers

import (
	"testing"
	"github.com/gofiber/fiber/v2"
)

func TestGenerateValidation(t *testing.T) {
	app := fiber.New()
	app.Post("/generate", GenerateHandler(nil, nil))
	
	// اختبر بدون Authentication
	req := app.Test(
		test.NewRequest(http.MethodPost, "/generate", nil),
	)
	if req.StatusCode != fiber.StatusUnauthorized {
		t.Fail()
	}
}
```

**المدة:** 2-3 ساعات

---

## 🎯 المهمة 4.2: Advanced Health Check

**تعديل:** `backend/routes/health.py`

```python
import psutil
import torch
import os

@router.get("/health")
async def health_check():
    try:
        # CPU و Memory
        cpu_percent = psutil.cpu_percent(interval=1)
        memory = psutil.virtual_memory()
        
        # GPU (if available)
        gpu_info = {}
        if torch.cuda.is_available():
            gpu_info = {
                "available": True,
                "device": torch.cuda.get_device_name(0),
                "vram_total_gb": torch.cuda.get_device_properties(0).total_memory / 1e9,
                "vram_used_gb": torch.cuda.memory_allocated(0) / 1e9,
            }
        
        return {
            "status": "healthy" if cpu_percent < 90 else "degraded",
            "timestamp": datetime.now().isoformat(),
            "cpu_percent": cpu_percent,
            "memory_gb": memory.used / 1e9,
            "gpu": gpu_info,
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return {"status": "unhealthy", "error": str(e)}
```

**المدة:** 30 دقيقة

---

## 🎯 المهمة 4.3: Monitoring

### خيار 1: Sentry (لـ Error Tracking)

```python
import sentry_sdk

sentry_sdk.init(
    os.getenv("SENTRY_DSN"),
    traces_sample_rate=0.1
)

# الأخطاء ستُرسل تلقائياً
```

### خيار 2: Prometheus (لـ Metrics)

```python
from prometheus_client import Counter, Histogram, start_http_server

# Metrics
generate_counter = Counter('generate_requests', 'Total generation requests')
generate_duration = Histogram('generate_duration_seconds', 'Generation duration')

@app.post("/generate")
async def generate(...):
    generate_counter.inc()
    # ...
```

**المدة:** 1.5 ساعة

---

## 📊 ملخص الفئة 4

| المهمة | المدة | الحالة |
|--------|-------|--------|
| 4.1 Tests (Python + Go) | ~2-3 ساعات | - [ ] |
| 4.2 Advanced Health Check | ~30 دقيقة | - [ ] |
| 4.3 Monitoring Setup | ~1.5 ساعة | - [ ] |
| **المجموع** | **~5 ساعات** | - [ ] |

---

# 📈 ملخص الخطة الكاملة

## Timeline الموصى به:

### الأسبوع 1 (الحرج):
- **أيام 1-2:** الفئة 1 (الأمان) - JWT, WebSocket, Secrets
- **أيام 3-4:** الفئة 1 (مكمل) - CORS, Rate Limiting, Validation

### الأسبوع 2-3 (مهم):
- **أيام 5-6:** الفئة 2 (جودة الكود) - Logging, Error Handling
- **أيام 7-8:** الفئة 3 (معمارية) - Refactor Backend, Auto-Registration

### الأسبوع 4-5 (تحسينات):
- **أيام 9-10:** الفئة 4 (اختبارات) - Tests, Health Check, Monitoring

---

## الحالة الحالية vs الهدف

| المعيار | الآن | الهدف |
|--------|------|-------|
| **Security Score** | 4/10 ⚠️ | 9/10 ✅ |
| **Code Quality** | 6/10 | 9/10 ✅ |
| **Test Coverage** | 0% ❌ | 80%+ ✅ |
| **Production Ready** | ❌ | ✅ |
| **Scalability** | ⚠️ | ✅ |

---

## 🎯 النقطة الحرجة

> **قبل نشر على الإنتاج، يجب إكمال الفئات 1-2 على الأقل.**

الفئات 3-4 يمكن أن تأتي بعد البدء في الإنتاج لكن **الأمان والموثوقية أولاً**.

---

**تاريخ الإنشاء:** 30 أبريل 2026  
**آخر تحديث:** 30 أبريل 2026
