import React, { useEffect, useRef, useState } from 'react'
import { Sparkles, Play, Download, Loader2, Video, RefreshCw } from 'lucide-react'
import { useStore } from './store/useStore'
import './App.css'

const BACKEND_URL = "/api" // يمر عبر Vite Proxy → لا يوجد CORS

function App() {
  const {
    prompt, setPrompt,
    quality, setQuality,
    isGenerating, progress, statusMsg, jobId, videoReady, errorMsg,
    startJob, updateProgress, jobDone, jobError, reset
  } = useStore()

  const pollInterval = useRef(null)
  const [videoSrc, setVideoSrc] = useState(null)
  const failCount = useRef(0)

  // وظيفة لمتابعة حالة التوليد (Polling) مع تحمل أخطاء localtunnel
  const pollStatus = async (id) => {
    try {
      const res = await fetch(`${BACKEND_URL}/status/${id}`, {
        headers: { "Bypass-Tunnel-Reminder": "true" }
      })
      if (!res.ok) throw new Error("السيرفر لا يستجيب")

      failCount.current = 0  // إعادة العداد عند النجاح
      const data = await res.json()
      updateProgress(data.progress, data.message)

      if (data.status === "done") {
        clearInterval(pollInterval.current)
        try {
          const videoRes = await fetch(`${BACKEND_URL}/download/${id}`, {
            headers: { "Bypass-Tunnel-Reminder": "true" }
          })
          if (videoRes.ok) {
            const blob = await videoRes.blob()
            setVideoSrc(URL.createObjectURL(blob))
          }
        } catch (e) {
          console.error("فشل جلب الفيديو:", e)
        }
        jobDone()
      } else if (data.status === "error") {
        clearInterval(pollInterval.current)
        jobError(data.message || "فشل التوليد لسبب غير معروف")
      }
    } catch (err) {
      failCount.current += 1
      console.warn(`[Poll] محاولة فاشلة ${failCount.current}/15 — سيتم إعادة المحاولة...`)
      // نسمح بـ 15 محاولة فاشلة متتالية قبل الاستسلام
      if (failCount.current >= 15) {
        clearInterval(pollInterval.current)
        jobError("انقطع الاتصال بالسيرفر. تحقق من Colab وأعد المحاولة.")
        console.error(err)
      }
      // لا نفعل شيء — ننتظر الـ interval التالي للمحاولة مرة أخرى
    }
  }

  const handleGenerate = async () => {
    if (!prompt.trim()) return

    // تنظيف الفيديو السابق
    if (videoSrc) {
      URL.revokeObjectURL(videoSrc)
      setVideoSrc(null)
    }

    // إظهار شريط التقدم فوراً لراحة المستخدم
    startJob("pending_id")
    updateProgress(0, "جاري تهيئة محرك GPU وفحص الحرارة...")

    try {
      const res = await fetch(`${BACKEND_URL}/generate`, {
        method: 'POST',
        headers: { 
          'Content-Type': 'application/json',
          'Bypass-Tunnel-Reminder': 'true'
        },
        body: JSON.stringify({
          prompt,
          vram_profile: quality
        })
      })

      const data = await res.json()

      if (!res.ok) {
        throw new Error(data.detail || "فشل السيرفر في قبول المهمة")
      }

      const { job_id } = data
      startJob(job_id)

      if (pollInterval.current) clearInterval(pollInterval.current)
      pollInterval.current = setInterval(() => pollStatus(job_id), 5000)
    } catch (err) {
      jobError(err.message)
    }
  }

  const handleDownload = () => {
    if (!videoSrc) return
    const a = document.createElement('a')
    a.href = videoSrc
    a.download = 'ai_video.mp4'
    a.click()
  }

  const handleReset = () => {
    if (videoSrc) {
      URL.revokeObjectURL(videoSrc)
      setVideoSrc(null)
    }
    reset()
  }

  useEffect(() => {
    return () => {
      clearInterval(pollInterval.current)
      if (videoSrc) URL.revokeObjectURL(videoSrc)
    }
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

        {errorMsg && (
          <section className="error-section glass-panel">
            <div className="error-header">
              <span>⚠️ خطأ في التوليد</span>
            </div>
            <p className="error-message">{errorMsg}</p>
            <button className="btn-retry" onClick={handleReset}>
              <RefreshCw size={18} />
              إعادة المحاولة
            </button>
          </section>
        )}

        {videoReady && videoSrc && (
          <section className="video-result">
            <video
              className="video-player"
              controls
              autoPlay
              src={videoSrc}
            />
            <div className="download-row">
              <button onClick={handleDownload} className="btn-download">
                <Download size={18} />
                تحميل الفيديو
              </button>
              <button className="btn-download" onClick={handleReset}>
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
