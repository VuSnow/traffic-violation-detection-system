import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react()],
  // Ant Design makes one large chunk; the app is used on a local network, so it is not split.
  build: { chunkSizeWarningLimit: 1600 },
  // In development the review API is reached through this proxy, so the browser sees one origin as behind nginx.
  // From a laptop: ssh -L 8051:127.0.0.1:8051 20.0.14.182, with the API started on the server.
  server: { proxy: { '/api': process.env.REVIEW_API_PROXY ?? 'http://127.0.0.1:8051' } },
  test: {
    environment: 'jsdom',
    setupFiles: ['./test/setup.ts'],
    // Longer than Testing Library's 5 s wait (test/setup.ts), so a missing element is reported as such.
    testTimeout: 15_000,
  },
})
