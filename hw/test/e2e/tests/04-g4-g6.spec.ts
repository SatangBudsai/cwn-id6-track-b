// G4 G5 G6 · Dispatcher และเพดานคิว (TEST-PLAN หัวข้อ 3.3)
import { test, expect } from '../lib/fixtures';
import {
  allRows, apiAs, highlight, listItems, login, logOffset, mark, newLogLines, rowAttrs, rowById, setPaused,
  sleep, submitApi, submitUI, telemetryApi, verdict, waitFinalApi,
} from '../lib/helpers';
import type { APIRequestContext, Page } from '@playwright/test';

const lines = (prefix: string, from: number, n: number) => Array.from({ length: n }, (_, i) => `where is it ${prefix}${from + i}`);

// เติมคิวปกติด้วย API ขณะ Dispatcher หยุด · คืนสถานะ HTTP ทุกชุด
async function fill(ctx: APIRequestContext, sizes: number[], prefix = 'q'): Promise<number[]> {
  const st: number[] = [];
  let k = 1;
  for (const n of sizes) { st.push((await submitApi(ctx, lines(prefix, k, n))).status); k += n; }
  return st;
}

async function showTelemetry(page: Page): Promise<string> {
  await login(page, 'admin1');
  const p = page.getByTestId('telemetry-pending');
  await p.waitFor();
  await page.waitForTimeout(2500); // หน้า telemetry อัปเดตเอง ให้ได้ค่าล่าสุด
  await highlight(p);
  return (await p.getAttribute('data-value')) ?? (await p.innerText());
}

test('TC-G4-1 G4 ด่วนติดกันไม่เกิน 4 ขณะมีปกติรอ', async ({ page }) => {
  await setPaused(true);
  await login(page, 'staff1');
  expect((await submitUI(page, lines('n', 1, 10).join('\n'))).status).toBe(201);
  expect((await submitUI(page, lines('ua', 1, 5).join('\n'), true)).status).toBe(201);
  await login(page, 'staff2');
  expect((await submitUI(page, lines('ub', 1, 5).join('\n'), true)).status).toBe(201);
  mark('ส่งครบ 20 แล้วเปิด Dispatcher');
  await setPaused(false);
  await login(page, 'reviewer1');
  await page.goto('/results');
  const rv = await apiAs('reviewer1');
  await waitFinalApi(rv);
  await rv.dispose();
  await page.waitForTimeout(1500);
  const rows = (await allRows(page)).sort((a, b) => Number(a.seq) - Number(b.seq));
  const pattern = rows.map((r) => (r.urgent === 'true' ? 'ด' : 'ป')).join(' ');
  const urg = rows.filter((r) => r.urgent === 'true');
  const nor = rows.filter((r) => r.urgent === 'false');
  const seqs = rows.map((r) => Number(r.seq));
  await verdict(page, 'ลำดับตาม data-seq', [
    { label: 'ลำดับ seq 1–20', expected: 'ด ด ด ด ป ด ด ด ด ป ด ด ป ป ป ป ป ป ป ป', actual: pattern },
    { label: 'seq ของด่วนทุกตัว < ปกติตัวที่ 3', expected: `< ${nor[2]?.seq}`, actual: `ด่วนสูงสุด ${Math.max(...urg.map((r) => Number(r.seq)))}`, ok: Math.max(...urg.map((r) => Number(r.seq))) < Number(nor[2]?.seq) },
    { label: 'ด่วนเรียงตามเวลารับ', expected: 'ua1…ua5 ub1…ub5', actual: urg.map((r) => r['@message'].replace('where is it ', '')).join(' '), ok: urg.map((r) => r['@message']).join() === [...lines('ua', 1, 5), ...lines('ub', 1, 5)].join() },
    { label: 'ปกติเรียงตามเวลารับ', expected: 'n1…n10', actual: nor.map((r) => r['@message'].replace('where is it ', '')).join(' '), ok: nor.map((r) => r['@message']).join() === lines('n', 1, 10).join() },
    { label: 'seq ไม่ซ้ำ 1–20', expected: '1..20', actual: seqs.join(','), ok: seqs.join() === Array.from({ length: 20 }, (_, i) => i + 1).join() },
  ], 2200);
});

test('TC-G4-2 G4 ไม่มีปกติรอ', async ({ page }) => {
  await setPaused(true);
  await login(page, 'staff1');
  expect((await submitUI(page, lines('ua', 1, 5).join('\n'), true)).status).toBe(201);
  await login(page, 'staff2');
  expect((await submitUI(page, lines('ub', 1, 5).join('\n'), true)).status).toBe(201);
  mark('เปิด Dispatcher');
  await setPaused(false);
  await login(page, 'reviewer1');
  await page.goto('/results');
  const rv = await apiAs('reviewer1');
  await waitFinalApi(rv);
  await rv.dispose();
  await page.waitForTimeout(1500);
  const rows = (await allRows(page)).sort((a, b) => Number(a.seq) - Number(b.seq));
  await verdict(page, 'ด่วน 10 ติดกัน', [
    { label: 'ลำดับ seq 1–10', expected: 'ด ด ด ด ด ด ด ด ด ด', actual: rows.map((r) => (r.urgent === 'true' ? 'ด' : 'ป')).join(' ') },
    { label: 'seq', expected: '1..10', actual: rows.map((r) => r.seq).join(','), ok: rows.map((r) => r.seq).join() === '1,2,3,4,5,6,7,8,9,10' },
  ]);
});

test('TC-G5-1 G5 ลองซ้ำ 3 ครั้ง', async ({ page }) => {
  await login(page, 'staff1');
  const off = logOffset();
  const r = await submitUI(page, 'where is it fail2\nwhere is it poison\nwhere is it');
  expect(r.status).toBe(201);
  await page.goto('/results');
  const rows = [];
  for (const id of r.ids) rows.push(await rowAttrs(await waitRowFinal(page, id)));
  mark('poison เป็น ERROR · รออีก 3 วินาที');
  await sleep(3000);
  const nl = newLogLines(off);
  const n500 = nl.filter((l) => l.status === 500).length;
  const n200 = nl.filter((l) => l.status === 200).length;
  await highlight(page.locator('[data-testid=result-list]'));
  await verdict(page, 'ลองซ้ำไม่เกิน 3 ครั้ง', [
    { label: 'fail2: สถานะ / attempts', expected: 'OK / 3', actual: `${rows[0].status} / ${rows[0].attempts}` },
    { label: 'poison: สถานะ / attempts', expected: 'ERROR / 3', actual: `${rows[1].status} / ${rows[1].attempts}` },
    { label: 'บรรทัด 3: สถานะ / attempts', expected: 'OK / 1', actual: `${rows[2].status} / ${rows[2].attempts}` },
    { label: 'log บรรทัดใหม่ HTTP 500', expected: '5', actual: n500 },
    { label: 'log บรรทัดใหม่ HTTP 200', expected: '2', actual: n200 },
    { label: 'log บรรทัดใหม่ทั้งหมด', expected: '7', actual: nl.length },
  ], 2000);
});

async function waitRowFinal(page: Page, id: number) {
  const row = rowById(page, id);
  await expect(row).toHaveAttribute('data-status', /^(OK|WARN|ALERT|INVALID|ERROR)$/, { timeout: 60_000 });
  return row;
}

test('TC-G5-2 G5 ส่งรายการ ERROR ใหม่', async ({ page }) => {
  await login(page, 'staff1');
  const r = await submitUI(page, 'where is it poison\nwhere is it ok');
  expect(r.status).toBe(201);
  await page.goto('/results');
  const oldRow = await waitRowFinal(page, r.ids[0]);
  await waitRowFinal(page, r.ids[1]);
  const buttons = await page.getByTestId('resend').count();
  const inErrorRow = await oldRow.getByTestId('resend').count();
  const off = logOffset();
  await highlight(oldRow.getByTestId('resend'));
  mark('กดส่งใหม่');
  await oldRow.getByTestId('resend').click();
  await expect(page.locator('[data-testid=result-row]')).toHaveCount(3, { timeout: 10_000 });
  const rows = await allRows(page);
  const fresh = rows.find((x) => !r.ids.includes(Number(x.id)))!;
  const newRow = await waitRowFinal(page, Number(fresh.id));
  const n = await rowAttrs(newRow);
  const o = await rowAttrs(oldRow);
  await sleep(1500);
  const n500 = newLogLines(off).filter((l) => l.status === 500).length;
  await highlight(newRow);
  await verdict(page, 'ส่งใหม่เป็นรายการใหม่', [
    { label: 'ปุ่ม resend ทั้งหน้า / ในแถว ERROR', expected: '1 / 1', actual: `${buttons} / ${inErrorRow}` },
    { label: 'แถวใหม่ data-id ใหม่', expected: `≠ ${r.ids.join(',')}`, actual: n.id, ok: !r.ids.includes(Number(n.id)) },
    { label: 'แถวใหม่ ข้อความเดิม', expected: 'where is it poison', actual: n['@message'] },
    { label: 'แถวใหม่ สถานะ / attempts / unit', expected: 'ERROR / 3 / U1', actual: `${n.status} / ${n.attempts} / ${n.unit}` },
    { label: 'แถวเดิมยังเป็น ERROR', expected: 'ERROR', actual: o.status },
    { label: '/results จำนวนแถว', expected: '3', actual: rows.length },
    { label: 'log บรรทัดใหม่ HTTP 500', expected: '3', actual: n500 },
  ], 2000);
});

test('TC-G6-1 G6 เพดาน 200 และด่วนไม่ถูกกัน', async ({ page }) => {
  await setPaused(true);
  const s1 = await apiAs('staff1');
  const s2 = await apiAs('staff2');
  const st180 = await fill(s1, [30, 30, 30, 30, 30, 30]);
  const r199 = await submitApi(s2, lines('q', 181, 19));
  const r200 = await submitApi(s2, lines('q', 200, 1));
  await login(page, 'staff1');
  mark('ส่งรายการที่ 201');
  const r201 = await submitUI(page, 'where is it q201');
  const err = (await page.getByTestId('submit-error').innerText().catch(() => '')).trim();
  await highlight(page.getByTestId('submit-error'));
  await verdict(page, 'รายการที่ 201 ถูกปฏิเสธ', [
    { label: 'ปกติ 30×6 (P 180)', expected: '201×6', actual: st180.join(','), ok: st180.every((s) => s === 201) },
    { label: 'P + n = 199', expected: '201', actual: r199.status },
    { label: 'P + n = 200', expected: '201', actual: r200.status },
    { label: 'P + n = 201 HTTP', expected: '429', actual: r201.status },
    { label: 'Retry-After', expected: '60', actual: r201.retryAfter },
    { label: 'submit-error บอก 1 นาที', expected: 'มี "1 นาที"', actual: err, ok: err.includes('1 นาที') },
  ], 1500, false);
  const ru = await submitUI(page, lines('u', 1, 5).join('\n'), true);
  const pending = await showTelemetry(page);
  const rv = await apiAs('reviewer1');
  const total = (await listItems(rv)).length;
  await rv.dispose(); await s1.dispose(); await s2.dispose();
  await verdict(page, 'ด่วนไม่ถูกกัน · P = 200', [
    { label: 'ปกติ 30×6 + 19 + 1', expected: '201 ทุกชุด', actual: [...st180, r199.status, r200.status].join(','), ok: [...st180, r199.status, r200.status].every((s) => s === 201) },
    { label: 'รายการที่ 201: HTTP / Retry-After', expected: '429 / 60', actual: `${r201.status} / ${r201.retryAfter}` },
    { label: 'submit-error บอก 1 นาที', expected: 'มี "1 นาที"', actual: err, ok: err.includes('1 นาที') },
    { label: 'ด่วน 5 HTTP', expected: '201', actual: ru.status },
    { label: 'telemetry-pending', expected: '200', actual: pending },
    { label: 'รายการทั้งหมด (reviewer)', expected: '205', actual: total },
  ], 2000);
});

test('TC-G6-2 G6 สูตร Retry-After', async ({ page }) => {
  await setPaused(true);
  const s1 = await apiAs('staff1');
  const st = await fill(s1, [30, 30, 30, 30, 30, 30, 20]);
  const r8 = await submitApi(s1, lines('x', 1, 8));
  await s1.dispose();
  await login(page, 'staff1');
  mark('ส่ง 9 ที่หน้าเว็บ');
  const r9 = await submitUI(page, lines('y', 1, 9).join('\n'));
  const err = (await page.getByTestId('submit-error').innerText().catch(() => '')).trim();
  await highlight(page.getByTestId('submit-error'));
  const rv = await apiAs('reviewer1');
  const total = (await listItems(rv)).length;
  await rv.dispose();
  await verdict(page, 'Retry-After = max(60, ⌈เกิน÷8⌉×60)', [
    { label: 'เติม P = 200', expected: '201 ทุกชุด', actual: st.join(','), ok: st.every((s) => s === 201) },
    { label: 'ปกติ 8: HTTP / Retry-After', expected: '429 / 60', actual: `${r8.status} / ${r8.retryAfter}` },
    { label: 'ปกติ 9: HTTP / Retry-After', expected: '429 / 120', actual: `${r9.status} / ${r9.retryAfter}` },
    { label: 'submit-error บอก 2 นาที', expected: 'มี "2 นาที"', actual: err, ok: err.includes('2 นาที') },
    { label: 'รายการทั้งหมด', expected: '200', actual: total },
  ], 2000);
});

test('TC-G6-3 G6 นับ PROCESSING ใน P และด่วนที่ค้างไม่ถูกนับ', async ({ page }) => {
  const s1 = await apiAs('staff1');
  const s2 = await apiAs('staff2');
  const slow = await submitApi(s1, Array.from({ length: 16 }, (_, i) => `[[ORDER:90:2000]] slow p${i + 1}`));
  expect(slow.status).toBe(201);
  // รอจนทั้ง 16 รายการเป็น PROCESSING
  await expect.poll(async () => (await listItems(s1)).filter((x) => x.status === 'PROCESSING').length, { timeout: 15_000, intervals: [100] }).toBe(16);
  await setPaused(true);
  const ru = await submitApi(s2, lines('u', 1, 5), true);
  const st = await fill(s1, [30, 30, 30, 30, 30, 30]);
  const r4 = await submitApi(s1, lines('z', 1, 4));
  const processing = (await listItems(s1)).filter((x) => x.status === 'PROCESSING').length;
  await login(page, 'staff1');
  mark('ส่ง 1 ที่หน้าเว็บ (P + n = 201)');
  const r1 = await submitUI(page, 'where is it z5');
  const err = (await page.getByTestId('submit-error').innerText().catch(() => '')).trim();
  await highlight(page.getByTestId('submit-error'));
  const tel = await telemetryApi();
  await verdict(page, 'P นับ PROCESSING', [
    { label: 'PROCESSING ตอนตัดสิน', expected: '16', actual: processing },
    { label: 'ด่วน 5 (ค้าง) HTTP', expected: '201', actual: ru.status },
    { label: 'ปกติ 30×6', expected: '201×6', actual: st.join(','), ok: st.every((s) => s === 201) },
    { label: 'ปกติ 4 (P + n = 200)', expected: '201', actual: r4.status },
    { label: 'ปกติ 1 (P + n = 201) HTTP / Retry-After', expected: '429 / 60', actual: `${r1.status} / ${r1.retryAfter}` },
    { label: 'telemetry pending (API)', expected: '200', actual: tel.pending },
  ], 1500, false);
  const pending = await showTelemetry(page);
  await verdict(page, 'telemetry-pending = 16 PROCESSING + 184 QUEUED', [
    { label: 'PROCESSING ตอนตัดสิน', expected: '16', actual: processing },
    { label: 'ด่วน 5 (ค้าง) HTTP', expected: '201', actual: ru.status },
    { label: 'ปกติ 4 (P + n = 200)', expected: '201', actual: r4.status },
    { label: 'ปกติ 1 (P + n = 201) HTTP / Retry-After', expected: '429 / 60', actual: `${r1.status} / ${r1.retryAfter}` },
    { label: 'submit-error', expected: 'มีข้อความ', actual: err, ok: err !== '' },
    { label: 'telemetry-pending', expected: '200', actual: pending },
  ], 2000);
  // รอให้ 16 รายการที่กำลังสตรีมจบ เพื่อไม่ให้ตัวส่งไม่ว่างในข้อถัดไป
  await expect.poll(async () => (await listItems(s1)).filter((x) => x.status === 'PROCESSING').length, { timeout: 45_000, intervals: [500] }).toBe(0);
  await s1.dispose(); await s2.dispose();
});

test('TC-G6-4 G6 ส่ง 2 ชุดพร้อมกัน', async ({ page }) => {
  await setPaused(true);
  const s1 = await apiAs('staff1');
  const s2 = await apiAs('staff2');
  const st = await fill(s1, [30, 30, 30, 30, 30, 30]);
  mark('ส่ง 2 ชุดพร้อมกัน');
  const [a, b] = await Promise.all([submitApi(s1, lines('c', 1, 20)), submitApi(s2, lines('d', 1, 20))]);
  await s1.dispose(); await s2.dispose();
  const codes = [a.status, b.status].sort();
  await login(page, 'reviewer1');
  await page.goto('/results');
  await expect(page.locator('[data-testid=result-row]')).toHaveCount(200, { timeout: 15_000 }).catch(() => {});
  const rows = await page.locator('[data-testid=result-row]').count();
  await highlight(page.getByTestId('result-count'));
  await verdict(page, 'รับได้ชุดเดียว', [
    { label: 'เติม P = 180', expected: '201×6', actual: st.join(','), ok: st.every((s) => s === 201) },
    { label: 'staff1 20 / staff2 20 พร้อมกัน', expected: '201 + 429', actual: `${a.status} / ${b.status}`, ok: codes.join() === '201,429' },
    { label: 'result-row', expected: '200', actual: rows },
  ], 1500, false);
  const pending = await showTelemetry(page);
  await verdict(page, 'ล็อกกันรับเกิน 200', [
    { label: 'staff1 20 / staff2 20 พร้อมกัน', expected: '201 + 429', actual: `${a.status} / ${b.status}`, ok: codes.join() === '201,429' },
    { label: 'result-row (reviewer1)', expected: '200', actual: rows },
    { label: 'telemetry-pending', expected: '200', actual: pending },
  ], 2000);
});

