import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  // react() React ko chalata hai, tailwindcss() styling classes ko
  plugins: [react(), tailwindcss()],
  // Backend ka CORS isi port (5173) ko allow karta hai
  server: { port: 5173 },
})