import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

// The Python API (server/app.py) port is DASIM_SERVER_PORT / VITE_API_PORT (default: src/config.py SERVER.port).
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const port = env.VITE_API_PORT || env.DASIM_SERVER_PORT || '8765'
  return {
    plugins: [react()],
    server: { proxy: { '/api': `http://127.0.0.1:${port}` } },
    build: { chunkSizeWarningLimit: 900 },
  }
})
