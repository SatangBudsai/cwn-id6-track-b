// จอ 390 px (TEST-PLAN หัวข้อ 3.5 TC-UI-3) · แยกไฟล์เพราะต้องตั้ง viewport และขนาดวิดีโอระดับไฟล์
import { test } from '../lib/fixtures';
import { apiAs, login, submitMany, verdict, waitFinalApi, type Check } from '../lib/helpers';

test.use({ viewport: { width: 390, height: 844 }, video: { mode: 'on', size: { width: 390, height: 844 } } });

test('TC-UI-3 จอ 390 px', async ({ page }) => {
  const s1 = await apiAs('staff1');
  const ids = (await submitMany(s1, [
    '[[REFUND:90:120]] refund please',
    '[[ORDER:50:120]] where is it',
    `where is it ${'very-long-message '.repeat(11).trim()}`.slice(0, 200),
  ]));
  await waitFinalApi(s1, ids);
  await s1.dispose();
  const results: Check[] = [];
  const sw = async () => page.evaluate(() => document.documentElement.scrollWidth);
  const inView = async (testId: string) => {
    const loc = page.getByTestId(testId).first();
    await loc.scrollIntoViewIfNeeded();
    const b = await loc.boundingBox();
    const enabled = await loc.isEnabled().catch(() => false);
    return !!b && b.x >= 0 && b.x + b.width <= 390 && b.y >= 0 && b.y + b.height <= 844 && enabled;
  };
  const check = async (name: string, button?: string) => {
    const w = await sw();
    const stamp = await page.getByTestId('build-stamp').count();
    const c: Check[] = [
      { label: `${name} scrollWidth`, expected: '≤ 390', actual: w, ok: w <= 390 },
      { label: `${name} build-stamp`, expected: '1', actual: stamp },
    ];
    if (button) { const ok = await inView(button); c.push({ label: `${name} ${button} อยู่ในจอและกดได้`, expected: 'ใช่', actual: ok ? 'ใช่' : 'ไม่', ok }); }
    results.push(...c);
    await verdict(page, name, c, 1000, false);
  };
  await page.goto('/login');
  await check('/login', 'login-submit');
  await login(page, 'staff1');
  await check('/submit', 'submit-send');
  await page.goto('/results');
  await page.locator('[data-testid=result-row]').first().waitFor();
  await check('/results (staff1)');
  await page.goto(`/results/${ids[0]}`);
  await page.getByTestId('reply-draft').waitFor();
  await check('/results/<id>');
  await login(page, 'reviewer1');
  await page.goto('/results');
  await page.locator('[data-testid=result-row]').first().waitFor();
  await check('/results (reviewer1)', 'override-open');
  await page.getByTestId('override-open').first().click();
  await page.getByTestId('override-submit').waitFor();
  await check('กล่องแก้ผล', 'override-submit');
  await page.keyboard.press('Escape');
  await page.goto('/report');
  await page.locator('[data-testid=report-row]').first().waitFor();
  await check('/report', 'report-export-csv');
  // เลื่อนตารางในกล่องจนเห็นอัตราปกติและคำกำกับ
  const rateVisible = await page.locator('[data-testid=report-row]').first().evaluate((tr) => {
    const wrap = tr.closest('.table-wrap') as HTMLElement | null;
    if (wrap) wrap.scrollLeft = wrap.scrollWidth;
    const cell = tr.lastElementChild as HTMLElement;
    cell.scrollIntoView({ block: 'center', inline: 'end' });
    const b = cell.getBoundingClientRect();
    return { ok: b.left >= 0 && b.right <= window.innerWidth + 1, text: cell.innerText.replace(/\s+/g, ' '), tableWider: wrap ? wrap.scrollWidth > wrap.clientWidth : false };
  });
  const rc: Check[] = [
    { label: '/report อัตราปกติและคำกำกับอยู่ในจอหลังเลื่อน', expected: 'ใช่', actual: `${rateVisible.ok ? 'ใช่' : 'ไม่'} (${rateVisible.text})`, ok: rateVisible.ok },
    { label: 'ข้อสังเกต EX-3: ตารางกว้างกว่าจอ (เลื่อนในกล่อง)', expected: 'บันทึก', actual: rateVisible.tableWider ? 'ใช่' : 'ไม่', ok: true },
  ];
  results.push(...rc);
  await verdict(page, '/report เลื่อนตาราง', rc, 1200, false);
  await login(page, 'admin1');
  await page.getByTestId('telemetry-pending').waitFor();
  await check('/telemetry');
  await verdict(page, 'สรุป 390 px', results, 2000);
});
