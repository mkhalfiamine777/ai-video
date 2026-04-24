import React, { useEffect, useRef } from 'react'
import { Sparkles, Play, Download, Loader2, Video, RefreshCw } from 'lucide-react'
import { useStore } from './store/useStore'
import './App.css'

const BACKEND_URL = "https://ai-video-production-b398.up.railway.app"

function App() {
  const { 
    prompt, setPrompt, 
    quality, setQuality, 
    isGenerating, progress, statusMsg, jobId, videoReady,
    startJob, updateProgress, jobDone, jobError, reset 
  } = useStore()
  
  const pollInterval = useRef(null)

  // وظيفة لمتابعة حالة التوليد (Polling)
  const pollStatus = async (id) => {
    try {
      const res = await fetch(`${BACKEND_URL}/status/${id}`)
      if (!res.ok) throw new Error("فشل في جلب الحالة")
      
      const data = await res.json()
      updateProgress(data.progress, data.message)
      
      if (data.status === "done") {
        clearInterval(pollInterval.current)
        jobDone()
      } else if (data.status === "error") {
        clearInterval(pollInterval.current)
        jobError(data.message)
      }
    } catch (err) {
      console.error(err)
    }
  }

  const handleGenerate = async () => {
    if (!prompt.trim()) return
    
    // إظهار شريط التقدم فوراً لراحة المستخدم
    startJob("pending_id")
    updateProgress(0, "جاري تهيئة محرك GPU وفحص الحرارة...")

    try {
      const res = await fetch(`${BACKEND_URL}/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ 
          prompt, 
          vram_profile: quality // نرسل القيمة المختارة كبروفايل ذاكرة
        })
      })
      
      if (!res.ok) throw new Error("السيرفر لا يستجيب - تأكد من تشغيل start.bat")
      
      const { job_id } = await res.json()
      startJob(job_id)
      
      if (pollInterval.current) clearInterval(pollInterval.current)
      // بدء مراقبة الحالة كل ثانية
      pollInterval.current = setInterval(() => pollStatus(job_id), 1000)
    } catch (err) {
      jobError(err.message)
    }
  }

  useEffect(() => {
    return () => clearInterval(pollInterval.current)
  }, [])

  return (
    <div className="app-container">
      <div className="blob primary"></div>
      <div className="blob secondary"></div>
      
      <main className="dashboard-card glass-panel">
        <header className="header">
          <h1>محرك الفيديو AI</h1>
          <p>حول خيالك إلى مقاطع سينمائية بجودة احترافية</p>
        </header>

        <section className="input-section">
          <div className="textarea-wrapper">
            <textarea 
              className="glow-input"
              placeholder="صف المشهد الذي تتخيله (مثلاً: لقطة سينمائية لغابة في المستقبل مع أضواء نيون)..."
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              disabled={isGenerating}
            />
          </div>

          <div className="controls-row">
            <select 
              className="select-box"
              value={quality}
              onChange={(e) => setQuality(e.target.value)}
              disabled={isGenerating}
            >
              <option value="balanced">جودة عالية (1080p)</option>
              <option value="safe">جودة متوسطة (720p)</option>
              <option value="ultra_safe">معاينة فورية (Fast)</option>
            </select>

            <button 
              className="btn-generate"
              onClick={handleGenerate}
              disabled={isGenerating || !prompt.trim()}
            >
              {isGenerating ? (
                <Loader2 className="spinning" size={20} />
              ) : (
                <Sparkles size={20} />
              )}
              {isGenerating ? "جاري التوليد..." : "إنتاج الفيديو"}
            </button>
          </div>
        </section>

        {isGenerating && (
          <section className="progress-section glass-panel">
            <div className="progress-header">
              <span>{statusMsg}</span>
              <span className="progress-percent">{progress}%</span>
            </div>
            <div className="progress-bar-bg">
              <div 
                className="progress-bar-fill" 
                style={{ width: `${progress}%` }}
              ></div>
            </div>
          </section>
        )}

        {videoReady && jobId && (
          <section className="video-result">
            <video 
              className="video-player" 
              controls 
              autoPlay
              src={`${BACKEND_URL}/download/${jobId}`}
            />
            <div className="download-row">
              <a 
                href={`${BACKEND_URL}/download/${jobId}`} 
                download 
                className="btn-download"
              >
                <Download size={18} />
                تحميل الفيديو
              </a>
              <button className="btn-download" onClick={reset}>
                <RefreshCw size={18} />
                توليد جديد
              </button>
            </div>
          </section>
        )}
      </main>
    </div>
  )
}

export default App
