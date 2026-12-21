import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

const api = process.env.ATTENDANCE_API_TARGET || 'http://127.0.0.1:8000'
// https://vite.dev/config/
export default defineConfig({
  cacheDir: process.env.ATTENDANCE_VITE_CACHE || 'node_modules/.vite',
  plugins: [
    react(),
    tailwindcss(),
  ],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: api,
        changeOrigin: true,
      },
      '/data': {
        target: api,
        changeOrigin: true,
      }
    }
  }
})
