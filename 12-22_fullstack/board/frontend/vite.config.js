import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// 개발할 때는 화면(5173)과 백엔드(8100)가 따로 돈다.
// 아래 주소로 온 요청은 Vite가 백엔드로 넘겨서, 브라우저에게는 한 사이트처럼 보인다(CORS 설정 불필요).
const backend = process.env.BOARD_API_URL ?? 'http://127.0.0.1:8100'

export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    proxy: Object.fromEntries(
      ['/api', '/media', '/llms.txt', '/agent-prompt.txt'].map((path) => [path, backend]),
    ),
  },
})
