import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath, URL } from 'node:url'

// В dev-режиме /api и /uploads (фото отделений) проксируются на backend.
// Адрес задаётся в .env: VITE_PROXY_TARGET. По умолчанию 127.0.0.1, а не localhost:
// на Windows localhost часто разворачивается в IPv6 (::1), где uvicorn не слушает, и прокси отвечает ошибкой 500.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const target = env.VITE_PROXY_TARGET || 'http://127.0.0.1:8000'
  return {
    plugins: [react()],
    resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
    server: {
      port: 5173,
      proxy: {
        '/api': { target, changeOrigin: true },
        '/uploads': { target, changeOrigin: true },
      },
    },
  }
})
