// Playwright ของ SupportTriage · ระยะ D4
// BASE_URL (ค่าเริ่มต้น http://127.0.0.1:3472) · COMPOSE_PROJECT_NAME (ค่าเริ่มต้น cwn6b-qa)
// worker เดียว · reset ก่อนทุกข้อ (ใน fixture ของ lib/fixtures.ts) · อัดวิดีโอทุกข้อเพื่อทำ GIF
import { defineConfig } from '@playwright/test';

// ใช้ Chromium ที่ติดตั้งไว้ใน /ms-playwright ถ้ามี (ตรงกับ @playwright/test 1.65.1 = chromium-1255)
process.env.PLAYWRIGHT_BROWSERS_PATH ??= '/ms-playwright';

export const BASE_URL = process.env.BASE_URL ?? 'http://127.0.0.1:3472';

export default defineConfig({
  testDir: './tests',
  outputDir: './test-results/out',
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 240_000,
  expect: { timeout: 15_000 },
  reporter: [
    ['list'],
    ['json', { outputFile: './test-results/results.json' }],
  ],
  use: {
    baseURL: BASE_URL,
    browserName: 'chromium',
    headless: true,
    locale: 'th-TH',
    timezoneId: 'Asia/Bangkok',
    viewport: { width: 1280, height: 720 },
    video: { mode: 'on', size: { width: 1280, height: 720 } },
    acceptDownloads: true,
    actionTimeout: 15_000,
    navigationTimeout: 30_000,
  },
});
