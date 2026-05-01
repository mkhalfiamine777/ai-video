package middleware

import (
	"strings"
	"ai-video-cloud/auth"
	"github.com/gofiber/fiber/v2"
)

// JWTMiddleware intercepts requests to verify the Authorization header
func JWTMiddleware(c *fiber.Ctx) error {
	authHeader := c.Get("Authorization")
	if authHeader == "" {
		return c.Status(401).JSON(fiber.Map{
			"error_code": "TOKEN_MISSING",
			"message":    "Authentication token is missing",
		})
	}

	// Format: Bearer <token>
	parts := strings.Split(authHeader, " ")
	if len(parts) != 2 || parts[0] != "Bearer" {
		return c.Status(401).JSON(fiber.Map{
			"error_code": "INVALID_AUTH_FORMAT",
			"message":    "Invalid authorization format (use: Bearer <token>)",
		})
	}

	claims, err := auth.ValidateToken(parts[1])
	if err != nil {
		return c.Status(401).JSON(fiber.Map{
			"error_code": "INVALID_TOKEN",
			"message":    "Invalid or expired token",
		})
	}

	// Store user info in context for handlers to use
	c.Locals("userID", claims.UserID)
	c.Locals("email", claims.Email)

	return c.Next()
}
