import tailwind from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const target = process.env.HIREPILOT_API_TARGET ?? 'http://127.0.0.1:8000'

export default defineConfig({
  base: '/app/',
  plugins: [react(), tailwind()],
  server: {
    host: '127.0.0.1',
    proxy: {
      '^/api/': { target, rewrite: (path) => path.replace(/^\/api/, '') },
      '^/(auth|session|interview|recruiter)(/|$)': { target },
      '^/(candidate[.]html|recruiter[.]html|candidate[.]js|recruiter[.]js|styles[.]css)([?]|$)': { target },
    },
  },
})
