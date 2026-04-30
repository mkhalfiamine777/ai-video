package utils

import (
	"log"
	"os"
	"os/signal"
	"syscall"
	"ai-video-cloud/db"
	"github.com/gofiber/fiber/v2"
)

// WaitForShutdown يراقب إشارات النظام ويغلق الموارد بهدوء
func WaitForShutdown(app *fiber.App, database *db.DB) {
	sigChan := make(chan os.Signal, 1)
	signal.Notify(sigChan, os.Interrupt, syscall.SIGTERM)

	<-sigChan // الانتظار حتى استلام الإشارة
	
	log.Println("\n🛑 Shutdown sequence initiated...")
	
	// 1. إيقاف استقبال طلبات جديدة
	if err := app.Shutdown(); err != nil {
		log.Printf("Error shutting down Fiber: %v", err)
	}

	// 2. إغلاق قاعدة البيانات
	database.Close()
	log.Println("🗄️ Database connection closed.")

	log.Println("👋 System stopped safely.")
}
