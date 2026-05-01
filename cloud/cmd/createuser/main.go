package main

import (
    "flag"
    "fmt"
    "log"
    "os"

    "ai-video-cloud/db"

    "github.com/google/uuid"
    "github.com/joho/godotenv"
    "golang.org/x/crypto/bcrypt"
)

func main() {
    _ = godotenv.Load()

    email := flag.String("email", "", "User email")
    password := flag.String("password", "", "User password (min 8 chars)")
    flag.Parse()

    if *email == "" || *password == "" {
        log.Fatal("Usage: createuser -email user@example.com -password mypassword")
    }
    if len(*password) < 8 {
        log.Fatal("Password must be at least 8 characters")
    }

    dbURL := os.Getenv("DATABASE_URL")
    if dbURL == "" {
        log.Fatal("DATABASE_URL environment variable is required")
    }

    database := db.Connect(dbURL)
    defer database.Close()

    hash, err := bcrypt.GenerateFromPassword([]byte(*password), bcrypt.DefaultCost)
    if err != nil {
        log.Fatalf("Failed to hash password: %v", err)
    }

    userID := uuid.New().String()
    if err := database.CreateUser(userID, *email, string(hash)); err != nil {
        log.Fatalf("Failed to create user: %v", err)
    }

    fmt.Printf("✅ User created: %s (id: %s)\n", *email, userID)
}
