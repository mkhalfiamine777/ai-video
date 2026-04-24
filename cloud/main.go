package main

import (
    "log"
    "os"

    "ai-video-cloud/db"
    "ai-video-cloud/handlers"

    "github.com/gofiber/fiber/v2"
    "github.com/gofiber/fiber/v2/middleware/cors"
    "github.com/gofiber/fiber/v2/middleware/logger"
    "github.com/joho/godotenv"
)

func main() {
    _ = godotenv.Load()

    database := db.Connect(os.Getenv("DATABASE_URL"))
    defer database.Close()
    db.Migrate(database)

    app := fiber.New(fiber.Config{AppName: "AI Video Cloud v1.0"})
    app.Use(logger.New(), cors.New(cors.Config{
        AllowOrigins: "*",
        AllowHeaders: "Origin, Content-Type, Authorization, X-Machine-Secret",
    }))

    hub := handlers.NewWSHub(database)
    go hub.Run()

    api := app.Group("/api/v1")
    api.Post("/generate", handlers.GenerateHandler(hub, database))
    api.Get("/jobs/:id", handlers.JobStatusHandler(database))
    api.Get("/jobs", handlers.ListJobsHandler(database))
    api.Delete("/jobs/:id", handlers.CancelJobHandler(hub, database))

    // نقاط الاتصال الحية (WebSockets)
    app.Get("/ws/machine", handlers.MachineWSHandler(hub))
    app.Get("/ws/dashboard", handlers.DashboardWSHandler(hub))

    app.Get("/health", func(c *fiber.Ctx) error {
        return c.JSON(fiber.Map{
            "status":         "ok",
            "machine_online": hub.MachineConnected(),
            "active_jobs":    hub.ActiveJobs(),
        })
    })

    port := os.Getenv("PORT")
    if port == "" {
        port = "3000"
    }
    log.Printf("🚀 AI Video Cloud — port %s", port)
    log.Fatal(app.Listen(":" + port))
}
