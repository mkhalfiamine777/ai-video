package handlers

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

type GenerateRequest struct {
    Prompt          string `json:"prompt" validate:"required,min=3,max=500"`
    NegativePrompt  string `json:"negative_prompt" validate:"max=500"`
    Profile         string `json:"profile" validate:"required,oneof=ultra_safe balanced"`
    Seed            int    `json:"seed"`
    FPS             int    `json:"fps" validate:"omitempty,min=4,max=24"`
}

func GenerateHandler(hub *WSHub, database *db.DB) fiber.Handler {
    validate := validator.New()

    return func(c *fiber.Ctx) error {
        var req GenerateRequest
        if err := c.BodyParser(&req); err != nil {
            return c.Status(400).JSON(fiber.Map{"error": "Invalid request body format"})
        }
        
        // التحقق من الحقول
        if err := validate.Struct(req); err != nil {
            return c.Status(400).JSON(fiber.Map{
                "error": fmt.Sprintf("Validation failed: %v", err),
            })
        }
        
        if !hub.MachineConnected() {
            return c.Status(503).JSON(fiber.Map{"error": "الجهاز المحلي (مُولد الذكاء الاصطناعي) غير متصل بالسحابة حالياً"})
        }

        if req.Profile == "" {
            req.Profile = "ultra_safe"
        }
        if req.FPS == 0 {
            req.FPS = 8
        }
        
        jobID := uuid.New().String()
        
        // استخراج آمن لهوية المستخدم لمنع الـ Panic
        userID, ok := c.Locals("userID").(string)
        if !ok || userID == "" {
            userID = "anonymous" 
        }
        
        database.CreateJob(jobID, userID, req.Prompt, req.Profile)
        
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
        userID, _ := c.Locals("userID").(string)
        job := database.GetJob(c.Params("id"), userID)
        if job == nil {
            return c.Status(404).JSON(fiber.Map{"error": "المهمة غير موجودة أو غير مصرح لك بمشاهدتها"})
        }
        return c.JSON(job)
    }
}

func ListJobsHandler(database *db.DB) fiber.Handler {
    return func(c *fiber.Ctx) error {
        userID, _ := c.Locals("userID").(string)
        return c.JSON(database.ListJobs(userID))
    }
}

func CancelJobHandler(hub *WSHub, database *db.DB) fiber.Handler {
    return func(c *fiber.Ctx) error {
        jid := c.Params("id")
        userID, _ := c.Locals("userID").(string)
        
        // التحقق من الملكية قبل أي إجراء
        if err := database.CancelJob(jid, userID); err != nil {
            return c.Status(403).JSON(fiber.Map{"error": "غير مصرح لك بإلغاء هذه المهمة أو أنها غير موجودة"})
        }
        
        // إشعار الجهاز المحلي لإلغاء المهمة فعلياً
        hub.sendToMachine(WSMessage{Cmd: "cancel", JobID: jid})
        
        hub.mu.Lock()
        if hub.activeJobs > 0 { hub.activeJobs-- }
        hub.mu.Unlock()
        
        return c.JSON(fiber.Map{"status": "cancelled", "message": "تم إيقاف المهمة بنجاح"})
    }
}

// LoginRequest defines the expected payload for the login endpoint
type LoginRequest struct {
    Email    string `json:"email" validate:"required,email"`
    Password string `json:"password" validate:"required,min=8,max=128"`
}

// LoginHandler authenticates the user and returns a JWT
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
