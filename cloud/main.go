package main

import (
    "crypto/rand"
    "encoding/base64"
    "log"
    "os"
    "time"

    "ai-video-cloud/auth"
    "ai-video-cloud/db"
    "ai-video-cloud/handlers"
    "ai-video-cloud/middleware"
    "ai-video-cloud/utils"

    "github.com/gofiber/fiber/v2"
    "github.com/gofiber/fiber/v2/middleware/cors"
    "github.com/gofiber/fiber/v2/middleware/limiter"
    "github.com/gofiber/fiber/v2/middleware/logger"
    "github.com/gofiber/websocket/v2"
    "github.com/joho/godotenv"
)

func main() {
    _ = godotenv.Load()
    utils.SetupLogger()

    database := db.Connect(os.Getenv("DATABASE_URL"))
    defer database.Close()
    db.Migrate(database)

    app := fiber.New(fiber.Config{
        AppName:      "AI Video Cloud v1.0",
        ReadTimeout:  60 * time.Second,
        WriteTimeout: 60 * time.Second,
        IdleTimeout:  120 * time.Second,
    })
    
    // --- حماية الهجمات (Attack Protection) ---
    
    // 1. تقييد الـ CORS
    origins := os.Getenv("ALLOWED_ORIGINS")
    if origins == "" {
        origins = "*" // افتراضي لسهولة التطوير، يجب تغييره في الإنتاج
    }
    app.Use(cors.New(cors.Config{
        AllowOrigins: origins,
        AllowHeaders: "Origin, Content-Type, Authorization, X-Machine-Secret",
    }))

    // 2. تحديد معدل الطلبات (Global Rate Limiter)
    app.Use(limiter.New(limiter.Config{
        Max:        60,               // 60 طلب في الدقيقة كحد أقصى لكل IP
        Expiration: 1 * time.Minute,
        KeyGenerator: func(c *fiber.Ctx) string {
            return c.IP()
        },
    }))

    app.Use(logger.New())

    hub := handlers.NewWSHub(database)
    go hub.Run()

    // --- نظام الحماية (Surgical Security) ---
    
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

    // مسار تسجيل الدخول (مفتوح مع تقييد صارم)
    api.Post("/login", loginLimiter, handlers.LoginHandler(database))

    // المسارات المحمية (Protected Routes)
    protected := api.Group("")
    protected.Use(middleware.JWTMiddleware)
    
    protected.Post("/generate", handlers.GenerateHandler(hub, database))
    protected.Get("/jobs/:id", handlers.JobStatusHandler(database))
    protected.Get("/jobs", handlers.ListJobsHandler(database))
    protected.Delete("/jobs/:id", handlers.CancelJobHandler(hub, database))

    // نقاط الاتصال الحية (WebSockets) مع رفع حدود الذاكرة للملفات الكبيرة
    wsConfig := websocket.Config{
        ReadBufferSize:  1024 * 1024 * 10, // 10 MB
        WriteBufferSize: 1024 * 1024 * 10, // 10 MB
    }
    app.Get("/ws/machine", websocket.New(handlers.MachineWSHandler(hub), wsConfig))
    app.Get("/ws/dashboard", websocket.New(handlers.DashboardWSHandler(hub), wsConfig))

    app.Get("/health", func(c *fiber.Ctx) error {
        return c.JSON(fiber.Map{
            "status":         "ok",
            "machine_online": hub.MachineConnected(),
            "active_jobs":    hub.ActiveJobs(),
        })
    })

    // --- تشغيل السيرفر مع دعم الإغلاق الآمن ---
    go func() {
        port := os.Getenv("PORT")
        if port == "" { port = "3000" }
        log.Printf("🚀 AI Video Cloud — port %s", port)
        if err := app.Listen(":" + port); err != nil {
            log.Printf("Server error: %v", err)
        }
    }()

    // استماع لإشارات الإغلاق من نظام التشغيل (Ctrl+C أو Terminal Stop)
    utils.WaitForShutdown(app, database)
}
