import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react()],
  // Ant Design makes one large chunk; the app is used on a local network, so it is not split.
  build: { chunkSizeWarningLimit: 1600 },
  test: {
    environment: 'jsdom',
    setupFiles: ['./test/setup.ts'],
    // Longer than Testing Library's 5 s wait (test/setup.ts), so a missing element is reported as such.
    testTimeout: 15_000,
  },
})
