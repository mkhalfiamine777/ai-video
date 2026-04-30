package auth

import (
	"testing"
)

func TestGenerateAndValidateToken(t *testing.T) {
	JWTSecret = []byte("test-secret-key-for-testing-only")
	email := "test@example.com"
	userID := "user-123"

	token, err := GenerateToken(userID, email)
	if err != nil {
		t.Fatalf("Failed to generate token: %v", err)
	}

	claims, err := ValidateToken(token)
	if err != nil {
		t.Fatalf("Failed to validate token: %v", err)
	}

	if claims.Email != email {
		t.Errorf("Expected email %s, got %s", email, claims.Email)
	}
}
