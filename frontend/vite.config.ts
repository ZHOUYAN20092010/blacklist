import { fileURLToPath, URL } from 'node:url'

import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

export default defineConfig({
  // 资源用相对路径，配合 index.html 里的 <base href="/">：
  // 同一份产物同时跑在根路径直连与 /api/hassio_ingress/<token>/ 下。
  base: './',
  plugins: [vue()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    host: true,
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8104',
        changeOrigin: true,
      },
      '/media': {
        target: 'http://127.0.0.1:8104',
        changeOrigin: true,
      },
    },
  },
})
