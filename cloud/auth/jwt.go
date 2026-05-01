package auth

import (
    "fmt"
    "time"
    "github.com/golang-jwt/jwt/v5"
)

// Claims defines the structure of our JWT payload
type Claims struct {
	UserID string `json:"user_id"`
	Email  string `json:"email"`
	jwt.RegisteredClaims
}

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

// GenerateToken creates a new JWT for a specific user
func GenerateToken(userID, email string) (string, error) {
	claims := Claims{
		UserID: userID,
		Email:  email,
		RegisteredClaims: jwt.RegisteredClaims{
			ExpiresAt: jwt.NewNumericDate(time.Now().Add(24 * time.Hour)),
			IssuedAt:  jwt.NewNumericDate(time.Now()),
		},
	}
	token := jwt.NewWithClaims(jwt.SigningMethodHS256, claims)
	return token.SignedString(JWTSecret)
}

// ValidateToken parses and validates a JWT string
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
