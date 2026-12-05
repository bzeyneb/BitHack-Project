import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  devtools: {
    // Remove this `apply` property to enable devtools for build as well
    apply: 'serve',
  },
  plugins: [react()],
  server: {
    // Les appels /api passent par le serveur Django : meme origine, donc
    // la session de l'organisateur et la protection CSRF fonctionnent.
    proxy: {
      '/api': 'http://127.0.0.1:8000',
    },
  },
})