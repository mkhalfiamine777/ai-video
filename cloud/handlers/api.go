package handlers

import (
    "ai-video-cloud/db"
    "github.com/gofiber/fiber/v2"
    "github.com/google/uuid"
)

type GenerateRequest struct {
    Prompt          string `json:"prompt"`
    NegativePrompt  string `json:"negative_prompt"`
    DurationSeconds int    `json:"duration_seconds"`
    QualityPreset   string `json:"quality_preset"`
    FPS             int    `json:"fps"`
}

func GenerateHandler(hub *WSHub, database *db.DB) fiber.Handler {
    return func(c *fiber.Ctx) error {
        var req GenerateRequest
        if err := c.BodyParser(&req); err != nil || req.Prompt == "" {
            return c.Status(400).JSON(fiber.Map{"error": "يجب توفير وصف (prompt) للمقطع"})
        }
        
        if !hub.MachineConnected() {
            return c.Status(503).JSON(fiber.Map{"error": "الجهاز المحلي (مُولد الذكاء الاصطناعي) غير متصل بالسحابة حالياً"})
        }

        if req.QualityPreset == "" {
            req.QualityPreset = "4K_30fps"
        }
        if req.DurationSeconds == 0 {
            req.DurationSeconds = 5
        }
        if req.FPS == 0 {
            req.FPS = 24
        }
        
        jobID := uuid.New().String()
        database.CreateJob(jobID, req.Prompt, req.QualityPreset)
        
        hub.mu.Lock()
        hub.activeJobs++
        hub.mu.Unlock()
        
        if err := hub.DispatchJob(jobID, req); err != nil {
            hub.mu.Lock()
            hub.activeJobs--
            hub.mu.Unlock()
            return c.Status(500).JSON(fiber.Map{"error": err.Error()})
        }
        
        return c.JSON(fiber.Map{
            "job_id": jobID, 
            "status": "queued",
            "message": "تم إرسال المهمة لجهازك بنجاح",
        })
    }
}

func JobStatusHandler(database *db.DB) fiber.Handler {
    return func(c *fiber.Ctx) error {
        job := database.GetJob(c.Params("id"))
        if job == nil {
            return c.Status(404).JSON(fiber.Map{"error": "المهمة غير موجودة"})
        }
        return c.JSON(job)
    }
}

func ListJobsHandler(database *db.DB) fiber.Handler {
    return func(c *fiber.Ctx) error {
        return c.JSON(database.ListJobs())
    }
}

func CancelJobHandler(hub *WSHub, database *db.DB) fiber.Handler {
    return func(c *fiber.Ctx) error {
        jid := c.Params("id")
        
        // إشعار الجهاز المحلي لإلغاء المهمة
        hub.sendToMachine(WSMessage{Cmd: "cancel", JobID: jid})
        database.CancelJob(jid)
        
        hub.mu.Lock()
        if hub.activeJobs > 0 { hub.activeJobs-- }
        hub.mu.Unlock()
        
        return c.JSON(fiber.Map{"status": "cancelled", "message": "تم إرسال أمر الإلغاء"})
    }
}
