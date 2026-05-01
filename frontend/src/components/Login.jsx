import React, { useState } from 'react'
import { LogIn, Loader2 } from 'lucide-react'

const API_URL = "/api/v1"

export default function Login({ onLoginSuccess }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleLogin = async (e) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const res = await fetch(`${API_URL}/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      })
      const data = await res.json()
      if (!res.ok) {
        throw new Error(data.message || 'فشل تسجيل الدخول')
      }
      // حفظ التوكن في sessionStorage (أكثر أماناً من localStorage)
      sessionStorage.setItem('token', data.token)
      sessionStorage.setItem('user', JSON.stringify(data.user))
      onLoginSuccess(data.token, data.user)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="login-container glass-panel">
      <div className="login-header">
        <LogIn size={32} className="login-icon" />
        <h2>تسجيل الدخول</h2>
        <p>ادخل بياناتك للوصول إلى محرك الفيديو</p>
      </div>
      
      <form onSubmit={handleLogin} className="login-form">
        <div className="input-group">
          <input
            type="email"
            placeholder="البريد الإلكتروني"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            disabled={loading}
            className="glow-input"
          />
        </div>
        <div className="input-group">
          <input
            type="password"
            placeholder="كلمة المرور"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            minLength={8}
            disabled={loading}
            className="glow-input"
          />
        </div>
        {error && <div className="error-banner">{error}</div>}
        <button type="submit" className="btn-generate" disabled={loading}>
          {loading ? <Loader2 className="spinning" size={20} /> : <LogIn size={20} />}
          {loading ? 'جاري الدخول...' : 'دخول'}
        </button>
      </form>
    </div>
  )
}
