import process from 'node:process'
import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')

  return {
    devtools: {
      apply: 'serve',
    },

    plugins: [react()],

    server: {
      port: Number(env.VITE_DEV_PORT || 5173),
      strictPort: true,

      proxy: {
        '/api': {
          target:
            env.VITE_PROXY_TARGET ||
            'http://127.0.0.1:8000',

          changeOrigin: true,
        },
      },
    },
  }
})