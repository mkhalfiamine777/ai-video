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
	// إعداد JWT للاختبارات (32 محرفاً كحد أدنى)
	_ = auth.SetJWTSecret("test-secret-32-characters-long-xxxxxx")
}

// helper لإنشاء app اختبار
func setupTestApp() (*fiber.App, *db.DB, *WSHub) {
	database := &db.DB{} // empty (no real DB connection)
	hub := NewWSHub(database)
	app := fiber.New()
	return app, database, hub
}

func TestGenerateHandler_NoMachine(t *testing.T) {
	app, database, hub := setupTestApp()
	app.Post("/generate", GenerateHandler(hub, database))

	body, _ := json.Marshal(map[string]any{
		"prompt":  "valid test prompt long enough",
		"profile": "ultra_safe",
	})
	req := httptest.NewRequest("POST", "/generate", bytes.NewBuffer(body))
	req.Header.Set("Content-Type", "application/json")

	resp, err := app.Test(req)
	require.NoError(t, err)
	// نتوقع 503 لأن الـ machine غير متصل بـ hub
	assert.Equal(t, 503, resp.StatusCode)
}

func TestGenerateHandler_ShortPrompt(t *testing.T) {
	app, database, hub := setupTestApp()
	app.Post("/generate", GenerateHandler(hub, database))

	body, _ := json.Marshal(map[string]any{
		"prompt":  "hi", // قصير جداً (< 3)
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
		"prompt":  "valid prompt long enough",
		"profile": "non_existent",
	})
	req := httptest.NewRequest("POST", "/generate", bytes.NewBuffer(body))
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
		bytes.NewBuffer([]byte("{not valid json")))
	req.Header.Set("Content-Type", "application/json")

	resp, err := app.Test(req)
	require.NoError(t, err)
	assert.Equal(t, 400, resp.StatusCode)
}

func TestJobStatusHandler_NotFound(t *testing.T) {
	_, database, _ := setupTestApp()
	app := fiber.New()
	app.Get("/jobs/:id", JobStatusHandler(database))

	req := httptest.NewRequest("GET", "/jobs/non-existent-id", nil)
	resp, err := app.Test(req)
	require.NoError(t, err)
	assert.Equal(t, 404, resp.StatusCode)
}

func readBody(t *testing.T, r io.Reader) map[string]any {
	bytes, _ := io.ReadAll(r)
	var m map[string]any
	_ = json.Unmarshal(bytes, &m)
	return m
}
