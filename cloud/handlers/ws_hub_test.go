package handlers

import (
	"encoding/json"
	"sync"
	"testing"

	"ai-video-cloud/db"

	"github.com/stretchr/testify/assert"
)

func TestWSHub_NewHub(t *testing.T) {
	hub := NewWSHub(&db.DB{})
	assert.NotNil(t, hub)
	assert.Equal(t, false, hub.MachineConnected())
	assert.Equal(t, 0, hub.ActiveJobs())
}

func TestWSHub_DispatchJobWithoutMachine(t *testing.T) {
	hub := NewWSHub(&db.DB{})
	err := hub.DispatchJob("test-job-id", map[string]string{"prompt": "video test"})
	assert.Error(t, err)
	// مترجم من الخطة: "الجهاز المحلي غير متصل"
}

func TestWSHub_ActiveJobsThreadSafe(t *testing.T) {
	hub := NewWSHub(&db.DB{})
	var wg sync.WaitGroup

	// 100 goroutines يزيدون activeJobs بالتوازي
	for i := 0; i < 100; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			hub.mu.Lock()
			hub.activeJobs++
			hub.mu.Unlock()
		}()
	}
	wg.Wait()
	assert.Equal(t, 100, hub.ActiveJobs())

	// 100 goroutines ينقصون activeJobs بالتوازي
	for i := 0; i < 100; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			hub.mu.Lock()
			if hub.activeJobs > 0 {
				hub.activeJobs--
			}
			hub.mu.Unlock()
		}()
	}
	wg.Wait()
	assert.Equal(t, 0, hub.ActiveJobs())
}

func TestWSHub_MessageParsing(t *testing.T) {
	msgStr := `{"type":"progress", "job_id":"123", "pct":50, "msg":"Generating..."}`
	var msg WSMessage
	err := json.Unmarshal([]byte(msgStr), &msg)
	assert.NoError(t, err)
	assert.Equal(t, "progress", msg.Type)
	assert.Equal(t, "123", msg.JobID)
	assert.Equal(t, 50, msg.Pct)
}
