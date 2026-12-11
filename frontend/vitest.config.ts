import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vitest/config'
import { searchForWorkspaceRoot } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  // src/demoLetters.ts imports the demo letters from ../fixtures/demo, outside this folder.
  server: { fs: { allow: [searchForWorkspaceRoot(process.cwd()), fileURLToPath(new URL('../fixtures/demo', import.meta.url))] } },
  test: { include: ['src/**/*.test.{ts,tsx}'], environment: 'jsdom', setupFiles: './src/test/setup.ts', css: true, restoreMocks: true },
})
