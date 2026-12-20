// fixture ร่วม: reset ก่อนทุกข้อ (S0) · เริ่มนับเวลาของวิดีโอ · บันทึกจุดตัดสิน (marks.json) ไว้ทำ GIF
import { test as base } from '@playwright/test';
import fs from 'node:fs';
import { evDump, evStart, resetAll } from './helpers';

export const test = base.extend<{ skipReset: boolean }>({
  skipReset: [false, { option: true }],
  page: async ({ page, skipReset }, use, testInfo) => {
    evStart();
    if (!skipReset) await resetAll();
    await use(page);
    const file = testInfo.outputPath('marks.json');
    fs.writeFileSync(file, JSON.stringify(evDump()));
    await testInfo.attach('marks', { path: file, contentType: 'application/json' });
  },
});

export { expect } from '@playwright/test';
