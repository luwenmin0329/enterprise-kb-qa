import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { resolve } from 'path'

// 消费者端 Vite 配置
export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': resolve(__dirname, 'src')
    }
  },
  server: {
    port: 5173,
    // 开发阶段代理到后端 FastAPI（按 SDD 5.2 接口路径）
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        proxyTimeout: 300000,
        timeout: 300000,
        headers: {
          'X-Accel-Buffering': 'no',
          'Cache-Control': 'no-cache'
        }
      }
    }
  },
  build: {
    outDir: 'dist'
  }
})
