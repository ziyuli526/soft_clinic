import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // 開發時 /api 轉給本機後端（backend/app.py 預設 port 5000），前後端同源、不需要 CORS
    proxy: { '/api': 'http://127.0.0.1:5000' },
  },
});
