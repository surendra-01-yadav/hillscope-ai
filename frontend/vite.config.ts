/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'

export default defineConfig(({ mode }) => ({
  // `vite build --mode snapshot` builds the static GitHub Pages site (served under /hillscope-ai/).
  base: mode === 'snapshot' ? '/hillscope-ai/' : '/',
  plugins: [react(), tailwindcss()],
  // MapLibre resolves its module worker relative to import.meta.url; pre-bundling breaks that path.
  optimizeDeps: { exclude: ['maplibre-gl'] },
  worker: { format: 'es' },
  server: {
    port: 5173,
    proxy: { '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true } },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test/setup.ts'],
    css: false,
  },
}))
