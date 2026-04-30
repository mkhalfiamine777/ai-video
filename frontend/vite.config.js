import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// رابط Colab الحالي — حدّثه عند كل جلسة جديدة
const COLAB_URL = "https://follow-commons-trip-robert.trycloudflare.com"

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': {
        target: COLAB_URL,
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
        secure: false,
      }
    }
  }
})
