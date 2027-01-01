import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'
import pkg from './package.json' with { type: 'json' }

const csp = "default-src 'self'; connect-src 'self'; img-src 'self' blob: data:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; form-action 'none'"

export default defineConfig(({ mode }) => ({
  base: mode === 'web' ? './' : '/app/',
  plugins: [
    react(),
    mode === 'web'
      ? { name: 'web-entry', transformIndexHtml: { order: 'pre', handler: html => html.replace('/src/main.tsx', '/src/web.tsx') } }
      : { name: 'csp', apply: 'build', transformIndexHtml: () => [{ tag: 'meta', attrs: { 'http-equiv': 'Content-Security-Policy', content: csp }, injectTo: 'head-prepend' }] },
  ],
  define: { 'import.meta.env.VITE_APP_VERSION': JSON.stringify(pkg.version) },
  build: { target: 'es2023', manifest: true },
  test: { include: ['tests/ui/*.test.ts'], environment: 'node' },
}))
