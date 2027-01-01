import { defineConfig } from '@playwright/test'

/** 사파리(WebKit)와 파이어폭스 엔진은 GitHub에서 설치해 함께 돌린다. */
const ALL = process.env.ALL_BROWSERS === '1'
const phone = { viewport: { width: 402, height: 660 }, isMobile: true, hasTouch: true }
const tablet = { viewport: { width: 834, height: 1110 }, isMobile: true, hasTouch: true, colorScheme: 'dark' as const }
const desk = { viewport: { width: 1440, height: 900 } }
export default defineConfig({
  testDir: 'tests/ui/e2e',
  fullyParallel: true,
  workers: 4,
  forbidOnly: true,
  reporter: 'list',
  use: { baseURL: 'http://localhost:4173/app/', locale: 'ko-KR', trace: 'off' },
  webServer: { command: 'npm run preview', url: 'http://localhost:4173/app/', reuseExistingServer: !process.env.CI },
  projects: [
    { name: 'pc', use: desk },
    { name: 'iphone', use: phone },
    { name: 'ipad', use: tablet },
    ...(ALL ? [
      { name: 'iphone-safari', use: { ...phone, browserName: 'webkit' as const } },
      { name: 'ipad-safari', use: { ...tablet, browserName: 'webkit' as const } },
      { name: 'mac-safari', use: { ...desk, browserName: 'webkit' as const } },
      { name: 'pc-firefox', use: { ...desk, browserName: 'firefox' as const } },
    ] : []),
  ],
})
