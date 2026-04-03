import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      }
    },
    watch: {
      // Use polling to avoid inotify instance exhaustion (EMFILE) on Linux
      // when many apps (Cursor, Chrome, etc.) have consumed all 128 inotify instances.
      usePolling: true,
      interval: 300,
    },
  },
})
