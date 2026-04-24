package handlers

import (
    "encoding/json"
    "fmt"
    "log"
    "os"
    "sync"
    "time"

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
        _ = conn.WriteMessage(1, data)
    }
}

func (h *WSHub) sendToMachine(msg WSMessage) error {
    data, _ := json.Marshal(msg)
    return h.machine.WriteMessage(1, data)
}

func MachineWSHandler(hub *WSHub) func(*websocket.Conn) {
    return func(c *websocket.Conn) {
        secret := c.Headers("X-Machine-Secret")
        if secret == "" {
            secret = c.Query("secret")
        }
        if secret != os.Getenv("MACHINE_SECRET") && os.Getenv("MACHINE_SECRET") != "" {
            _ = c.Close()
            return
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
