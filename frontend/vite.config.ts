import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Em desenvolvimento, `npm run dev` repassa /api para o backend (uv run hermes).
// Em uso normal, o FastAPI entrega o `dist/` compilado na porta 8790.
export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    proxy: {
      // Host e Origin seguem iguais: o backend recusa pedido com origem diferente do endereço (guarda_local).
      '/api': { target: 'http://127.0.0.1:8790', changeOrigin: false },
    },
  },
})
