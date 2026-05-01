package handlers

import (
    "crypto/subtle"
	"encoding/json"
	"fmt"
	"log"
	"os"
	"sync"
	"time"

	"ai-video-cloud/auth"
	"ai-video-cloud/db"

	"github.com/gofiber/websocket/v2"
)

type WSMessage struct {
    Type    string          `json:"type"`
    JobID   string          `json:"job_id,omitempty"`
    Pct     int             `json:"pct,omitempty"`
    Msg     string          `json:"msg,omitempty"`
    Cmd     string          `json:"cmd,omitempty"`
    Payload json.RawMessage `json:"payload,omitempty"`
}

type WSHub struct {
    machine    *websocket.Conn
    dashboards map[*websocket.Conn]bool
    mu         sync.RWMutex
    writeMu    sync.Mutex      // قفل أمان لمنع التداخل عند الكتابة
    db         *db.DB
    activeJobs int
}

func NewWSHub(database *db.DB) *WSHub {
    return &WSHub{
        dashboards: make(map[*websocket.Conn]bool),
        db:         database,
    }
}

func (h *WSHub) Run() {
    ticker := time.NewTicker(30 * time.Second)
    for range ticker.C {
        h.mu.RLock()
        if h.machine != nil {
            _ = h.sendToMachine(WSMessage{Type: "ping"})
        }
        h.mu.RUnlock()
    }
}

func (h *WSHub) MachineConnected() bool {
    h.mu.RLock()
    defer h.mu.RUnlock()
    return h.machine != nil
}

func (h *WSHub) ActiveJobs() int {
    h.mu.RLock()
    defer h.mu.RUnlock()
    return h.activeJobs
}

func (h *WSHub) DispatchJob(jobID string, payload any) error {
    h.mu.RLock()
    defer h.mu.RUnlock()
    if h.machine == nil {
        return fmt.Errorf("الجهاز المحلي غير متصل")
    }
    data, _ := json.Marshal(payload)
    return h.sendToMachine(WSMessage{Cmd: "generate", JobID: jobID, Payload: data})
}

func (h *WSHub) BroadcastProgress(msg WSMessage) {
    h.mu.RLock()
    defer h.mu.RUnlock()
    data, _ := json.Marshal(msg)
    for conn := range h.dashboards {
        h.writeMu.Lock()
        _ = conn.WriteMessage(1, data)
        h.writeMu.Unlock()
    }
}

func (h *WSHub) sendToMachine(msg WSMessage) error {
    data, _ := json.Marshal(msg)
    h.writeMu.Lock()
    defer h.writeMu.Unlock()
    if h.machine == nil { return fmt.Errorf("machine disconnected") }
    return h.machine.WriteMessage(1, data)
}

func MachineWSHandler(hub *WSHub) func(*websocket.Conn) {
    return func(c *websocket.Conn) {
        // التحقق من الأمان عبر التوكن أو السر
        token := c.Query("token")
        if token != "" {
            _, err := auth.ValidateToken(token)
            if err != nil {
                log.Println("[WS] رفض اتصال الآلة: توكن غير صحيح")
                _ = c.Close()
                return
            }
        } else {
            // X-Machine-Secret في header فقط (لا query string)
            secret := c.Headers("X-Machine-Secret")
            expected := os.Getenv("MACHINE_SECRET")

            if expected == "" {
                log.Println("[WS] ❌ MACHINE_SECRET not configured on server, rejecting connection")
                _ = c.Close()
                return
            }
            if subtle.ConstantTimeCompare([]byte(secret), []byte(expected)) != 1 {
                log.Println("[WS] رفض اتصال الآلة: سر غير صحيح")
                _ = c.Close()
                return
            }
        }
        hub.mu.Lock()
        hub.machine = c
        hub.mu.Unlock()
        
        log.Println("[WS] الجهاز المحلي (GPU) متصل بنجاح ✓")
        
        for {
            _, msg, err := c.ReadMessage()
            if err != nil {
                break
            }
            var data WSMessage
            if err := json.Unmarshal(msg, &data); err != nil {
                continue
            }
            
            switch data.Type {
            case "progress":
                hub.db.UpdateJobProgress(data.JobID, data.Pct, data.Msg)
                hub.BroadcastProgress(data)
            case "done":
                hub.db.UpdateJobDone(data.JobID)
                hub.BroadcastProgress(data)
                hub.mu.Lock()
                if hub.activeJobs > 0 { hub.activeJobs-- }
                hub.mu.Unlock()
            case "error":
                hub.db.UpdateJobError(data.JobID, data.Msg)
                hub.BroadcastProgress(data)
                hub.mu.Lock()
                if hub.activeJobs > 0 { hub.activeJobs-- }
                hub.mu.Unlock()
            }
        }
        
        hub.mu.Lock()
        hub.machine = nil
        hub.mu.Unlock()
        log.Println("[WS] الجهاز المحلي انقطع ⚠️")
    }
}

func DashboardWSHandler(hub *WSHub) func(*websocket.Conn) {
    return func(c *websocket.Conn) {
        token := c.Query("token")
        if token == "" {
            log.Println("[WS] رفض اتصال لوحة التحكم: توكن مفقود")
            _ = c.Close()
            return
        }

        _, err := auth.ValidateToken(token)
        if err != nil {
            log.Println("[WS] رفض اتصال لوحة التحكم: توكن غير صحيح")
            _ = c.Close()
            return
        }

        hub.mu.Lock()
        hub.dashboards[c] = true
        hub.mu.Unlock()
        
        defer func() {
            hub.mu.Lock()
            delete(hub.dashboards, c)
            hub.mu.Unlock()
        }()
        
        for {
            if _, _, err := c.ReadMessage(); err != nil {
                break
            }
        }
    }
}
