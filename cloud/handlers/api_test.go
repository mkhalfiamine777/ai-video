package handlers

import (
	"bytes"
	"encoding/json"
	"net/http/httptest"
	"testing"
	"ai-video-cloud/db"
	"github.com/gofiber/fiber/v2"
	"github.com/stretchr/testify/assert"
)

func TestGenerateHandler_NoMachine(t *testing.T) {
	app := fiber.New()
	database := &db.DB{} // Mock database (empty)
	hub := NewWSHub(database)
	
	app.Post("/generate", GenerateHandler(hub, database))

	reqBody, _ := json.Marshal(map[string]any{
		"prompt": "test prompt",
		"profile": "balanced",
	})

	req := httptest.NewRequest("POST", "/generate", bytes.NewBuffer(reqBody))
	req.Header.Set("Content-Type", "application/json")
	
	resp, _ := app.Test(req)

	// نتوقع فشل (503) لأن الماكينة غير متصلة
	assert.Equal(t, 503, resp.StatusCode)
}
