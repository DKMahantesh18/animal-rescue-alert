import { readFileSync } from 'node:fs'
import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

// https://vitejs.dev/config/
export default defineConfig(({ mode }) => {
  const { RESCUE_HTTPS_CERT, RESCUE_HTTPS_KEY } = loadEnv(mode, process.cwd(), 'RESCUE_HTTPS_')
  if (Boolean(RESCUE_HTTPS_CERT) !== Boolean(RESCUE_HTTPS_KEY)) {
    throw new Error('Set both RESCUE_HTTPS_CERT and RESCUE_HTTPS_KEY to enable local HTTPS.')
  }

  return {
    plugins: [react()],
    server: {
      host: true, // Listen on the local network for phone access.
      port: 5173,
      https: RESCUE_HTTPS_CERT ? {
        cert: readFileSync(RESCUE_HTTPS_CERT),
        key: readFileSync(RESCUE_HTTPS_KEY),
      } : undefined,
      proxy: {
        '/api': {
          target: 'http://127.0.0.1:8000',
          changeOrigin: true,
          secure: false,
        },
        '/uploads': {
          target: 'http://127.0.0.1:8000',
          changeOrigin: true,
          secure: false,
        },
        '/ws': {
          target: 'ws://127.0.0.1:8000',
          ws: true,
          changeOrigin: true,
        },
      },
    },
  }
})
