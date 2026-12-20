// G8–G12 · แก้ผล · รายงาน · CSV · สิทธิ์ (TEST-PLAN หัวข้อ 3.4)
import { test, expect } from '../lib/fixtures';
import {
  anon, apiAs, bangkokDate, highlight, listItems, login, mark, OK_SHORT, panel, psql, reportRows, resetAll, rowAttrs, rowById,
  setPaused, submitApi, submitMany, submitUI, verdict, waitFinalApi, WARN_SHORT, type Check,
} from '../lib/helpers';
import type { APIRequestContext, Page } from '@playwright/test';
import fs from 'node:fs';

async function overrideUI(page: Page, id: number, status: string, reason: string): Promise<string> {
  const row = rowById(page, id);
  await row.getByTestId('override-open').click();
  await page.getByTestId('override-status').selectOption(status);
  await page.getByTestId('override-reason').fill(reason);
  await page.getByTestId('override-submit').click();
  const err = page.getByTestId('override-error');
  const done = page.getByTestId('override-dialog');
  await Promise.race([err.waitFor({ timeout: 8000 }), done.waitFor({ state: 'detached', timeout: 8000 })]).catch(() => {});
  return (await err.count()) ? (await err.innerText()).trim() : '';
}

// ข้อมูลของ TC-G9-1: U1 OK 3 (a b c) + WARN 2 (d e) · U2 INVALID 2
async function seedG9(page: Page | null): Promise<{ u1: number[]; u2: number[] }> {
  const u1Text = ['a', 'b', 'c'].map((x) => `[[ORDER:90:120]] where is it ${x}`).concat(['d', 'e'].map((x) => `[[ORDER:50:120]] where is it ${x}`));
  const u2Text = ['help', 'help'];
  let u1: number[]; let u2: number[];
  if (page) {
    await login(page, 'staff1');
    u1 = (await submitUI(page, u1Text.join('\n'))).ids;
    await login(page, 'staff2');
    u2 = (await submitUI(page, u2Text.join('\n'))).ids;
  } else {
    const s1 = await apiAs('staff1'); const s2 = await apiAs('staff2');
    u1 = (await submitApi(s1, u1Text)).ids; u2 = (await submitApi(s2, u2Text)).ids;
    await s1.dispose(); await s2.dispose();
  }
  const rv = await apiAs('reviewer1');
  await waitFinalApi(rv, [...u1, ...u2]);
  await rv.dispose();
  return { u1, u2 };
}

async function openReport(page: Page, date?: string): Promise<Record<string, Record<string, string>>> {
  await page.goto(date ? `/report?date=${date}` : '/report');
  await page.locator('[data-testid=report-row]').first().waitFor();
  await page.waitForTimeout(2300); // ให้ตัวอัปเดตทุก 2 วินาทีดึงค่าล่าสุด
  await highlight(page.locator('table.data'));
  return reportRows(page);
}

async function downloadCsv(page: Page): Promise<string> {
  const [dl] = await Promise.all([page.waitForEvent('download'), page.getByTestId('report-export-csv').click()]);
  const p = await dl.path();
  return fs.readFileSync(p!, 'utf8').replace(/\r\n/g, '\n').trimEnd();
}

const rowCsv = (r: Record<string, string>) => [r.date, r.unit, r.total, r['n-ok'], r['n-warn'], r['n-alert'], r['n-invalid'], r['n-error'], r['ok-rate']].join(',');

async function status(ctx: APIRequestContext, method: 'get' | 'post', url: string, data?: unknown): Promise<number> {
  const r = method === 'get' ? await ctx.get(url, { timeout: 10_000 }) : await ctx.post(url, { data: data ?? {}, timeout: 10_000 });
  return r.status();
}

test('TC-G8-1 G8 ความยาวเหตุผล และเก็บประวัติ', async ({ page }) => {
  const s1 = await apiAs('staff1');
  const [id1, id2] = (await submitApi(s1, ['[[ORDER:50:120]] where is it', '[[ORDER:50:120]] where is it'])).ids;
  await waitFinalApi(s1, [id1, id2]);
  await s1.dispose();
  await login(page, 'reviewer1');
  await page.goto('/results');
  const row1 = rowById(page, id1);
  const row2 = rowById(page, id2);
  await expect(row1).toHaveAttribute('data-status', 'WARN');
  const e9 = await overrideUI(page, id1, 'OK', 'ผิดหมวดนะ');
  await highlight(page.getByTestId('override-error'));
  mark('เหตุผล 9 ตัว');
  await page.waitForTimeout(700);
  await page.getByTestId('override-reason').fill('  ผิดหมวดนะ  ');
  await page.getByTestId('override-submit').click();
  await page.waitForTimeout(800);
  const e9t = (await page.getByTestId('override-error').count()) ? (await page.getByTestId('override-error').innerText()).trim() : '';
  const st9 = await row1.getAttribute('data-status');
  mark('9 ตัวหลังตัดช่องว่าง');
  await page.getByTestId('override-reason').fill('ผิดหมวดนะ1');
  await page.getByTestId('override-submit').click();
  await page.getByTestId('override-dialog').waitFor({ state: 'detached', timeout: 8000 }).catch(() => {});
  await expect(row1).toHaveAttribute('data-status', 'OK', { timeout: 5000 }).catch(() => {});
  const e11 = await overrideUI(page, id2, 'OK', 'ผิดหมวดนะ12');
  await expect(row2).toHaveAttribute('data-status', 'OK', { timeout: 5000 }).catch(() => {});
  const a1 = await rowAttrs(row1); const a2 = await rowAttrs(row2);
  const ov = row1.getByTestId('row-override');
  const ovBy = await ov.getAttribute('data-by').catch(() => null);
  const ovText = (await ov.innerText().catch(() => '')).replace(/\s+/g, ' ');
  await highlight(row1);
  await verdict(page, 'เหตุผล 9 ถูกปฏิเสธ · 10 และ 11 รับ', [
    { label: '9 ตัว: override-error', expected: 'มีข้อความ', actual: e9 || '(ไม่มี)', ok: e9 !== '' },
    { label: '9 ตัวหลังตัดช่องว่าง: override-error', expected: 'มีข้อความ', actual: e9t || '(ไม่มี)', ok: e9t !== '' },
    { label: 'หลังถูกปฏิเสธ data-status', expected: 'WARN', actual: st9 },
    { label: '10 ตัว: แถว 1 data-status / original', expected: 'OK / WARN', actual: `${a1.status} / ${a1['original-status']}` },
    { label: '11 ตัว: แถว 2 data-status / original', expected: 'OK / WARN', actual: `${a2.status} / ${a2['original-status']}`, ok: a2.status === 'OK' && a2['original-status'] === 'WARN' && e11 === '' },
    { label: 'แถวแสดงผู้แก้ เวลา เหตุผล', expected: 'reviewer1 + ผิดหมวดนะ1', actual: ovText.slice(0, 120), ok: ovBy === 'reviewer1' && ovText.includes('ผิดหมวดนะ1') && /\d{1,2}:\d{2}/.test(ovText) },
  ], 1500, false);
  const eAgain = await overrideUI(page, id1, 'ALERT', 'แก้ครั้งที่สองนะครับ');
  await expect(row1).toHaveAttribute('data-status', 'ALERT', { timeout: 5000 }).catch(() => {});
  const b1 = await rowAttrs(row1);
  await page.goto(`/results/${id1}`);
  const hist = await page.locator('[data-testid=override-history] li').evaluateAll((els) => els.map((e) => `${e.getAttribute('data-from-status')}→${e.getAttribute('data-to-status')}:${e.getAttribute('data-by')}`));
  await highlight(page.getByTestId('override-history'));
  await verdict(page, 'แก้ซ้ำ · ประวัติ 2 ครั้ง', [
    { label: '9 ตัว และ 9 ตัวหลังตัด ถูกปฏิเสธ (สถานะคง WARN)', expected: 'ใช่', actual: e9 && e9t && st9 === 'WARN' ? 'ใช่' : 'ไม่' },
    { label: '10 ตัว / 11 ตัว รับ', expected: 'OK / OK', actual: `${a1.status} / ${a2.status}` },
    { label: 'ผู้แก้ในแถว', expected: 'reviewer1', actual: ovBy },
    { label: 'แก้ซ้ำ data-status', expected: 'ALERT', actual: b1.status, ok: b1.status === 'ALERT' && eAgain === '' },
    { label: 'แก้ซ้ำ data-original-status', expected: 'WARN', actual: b1['original-status'] },
    { label: 'override-history', expected: 'WARN→OK:reviewer1 · OK→ALERT:reviewer1', actual: hist.join(' · '), ok: hist.length === 2 && hist.includes('WARN→OK:reviewer1') && hist.includes('OK→ALERT:reviewer1') },
  ], 2000);
});

test('TC-G8-2 G8 ผู้ตรวจทานเท่านั้น และสถานะที่แก้ได้', async ({ page }) => {
  const s1 = await apiAs('staff1');
  const [idW, idE] = (await submitApi(s1, ['[[ORDER:50:120]] where is it', 'where is it poison'])).ids;
  await waitFinalApi(s1, [idW, idE]);
  await login(page, 'staff1');
  await page.goto('/results');
  await rowById(page, idW).waitFor();
  const staffBtn = await page.getByTestId('override-open').count();
  mark('staff1 ไม่เห็นปุ่มแก้ผล');
  await page.waitForTimeout(600);
  await login(page, 'admin1');
  await page.goto('/results');
  const adminPath = new URL(page.url()).pathname;
  const ad = await apiAs('admin1');
  const an = await anon();
  const body = { status: 'OK', reason: 'ผิดหมวดนะ12' };
  const sStaff = await status(s1, 'post', `/api/items/${idW}/override`, body);
  const sAdmin = await status(ad, 'post', `/api/items/${idW}/override`, body);
  const sAnon = await status(an, 'post', `/api/items/${idW}/override`, body);
  await ad.dispose(); await an.dispose();
  const rv = await apiAs('reviewer1');
  const stillW = (await listItems(rv)).find((x) => x.id === idW)?.status;
  const sErrTarget = await status(rv, 'post', `/api/items/${idW}/override`, { status: 'ERROR', reason: 'ผิดหมวดนะ12' });
  const sOnError = await status(rv, 'post', `/api/items/${idE}/override`, body);
  await setPaused(true);
  const [idQ] = (await submitApi(s1, ['where is it queued'])).ids;
  const sOnQueued = await status(rv, 'post', `/api/items/${idQ}/override`, body);
  await setPaused(false);
  await s1.dispose(); await rv.dispose();
  await login(page, 'reviewer1');
  await page.goto('/results');
  await rowById(page, idW).getByTestId('override-open').click();
  const opts = await page.getByTestId('override-status').locator('option').evaluateAll((os) => os.map((o) => (o as HTMLOptionElement).value));
  await highlight(page.getByTestId('override-status'));
  await verdict(page, 'สิทธิ์แก้ผลและสถานะที่แก้ได้', [
    { label: 'staff1 เห็นปุ่ม override-open', expected: '0', actual: staffBtn },
    { label: 'admin1 เปิด /results', expected: '/login', actual: adminPath },
    { label: 'API staff1 / admin1 / ไม่ล็อกอิน', expected: '403 / 403 / 401', actual: `${sStaff} / ${sAdmin} / ${sAnon}` },
    { label: 'สถานะหลังถูกปฏิเสธ', expected: 'WARN', actual: stillW },
    { label: 'override-status ตัวเลือก', expected: 'OK,WARN,ALERT,INVALID', actual: opts.join(',') },
    { label: 'reviewer1 แก้เป็น ERROR', expected: '422', actual: sErrTarget },
    { label: 'reviewer1 แก้รายการ ERROR', expected: '4xx', actual: sOnError, ok: sOnError >= 400 && sOnError < 500 },
    { label: 'reviewer1 แก้รายการ QUEUED', expected: '4xx', actual: sOnQueued, ok: sOnQueued >= 400 && sOnQueued < 500 },
  ], 2200);
});

test('TC-G9-1 G9 อัตราปกติ 60.0 ไม่นับ INVALID และตัวหาร 0', async ({ page }) => {
  await login(page, 'reviewer1');
  const before = await openReport(page);
  await verdict(page, 'ก่อนส่ง', [
    { label: 'report-row', expected: 'U1,U2', actual: Object.keys(before).sort().join(',') },
    { label: 'U1 total / rate', expected: '0 / NA', actual: `${before.U1?.total} / ${before.U1?.['ok-rate']}` },
    { label: 'U2 total / rate', expected: '0 / NA', actual: `${before.U2?.total} / ${before.U2?.['ok-rate']}` },
  ], 1300, false);
  await seedG9(page);
  await login(page, 'reviewer1');
  const r = await openReport(page);
  const date = await page.getByTestId('report-date').inputValue();
  await verdict(page, 'U1 60.0 · U2 NA', [
    { label: 'ก่อนส่ง: 2 แถว total 0 NA', expected: 'ใช่', actual: Object.keys(before).length === 2 && before.U1?.total === '0' && before.U2?.total === '0' && before.U1?.['ok-rate'] === 'NA' && before.U2?.['ok-rate'] === 'NA' ? 'ใช่' : 'ไม่' },
    { label: 'report-date (Asia/Bangkok)', expected: bangkokDate(0), actual: date },
    { label: 'U1 total/ok/warn', expected: '5/3/2', actual: `${r.U1.total}/${r.U1['n-ok']}/${r.U1['n-warn']}` },
    { label: 'U1 ok-rate / alert', expected: '60.0 / none', actual: `${r.U1['ok-rate']} / ${r.U1.alert}` },
    { label: 'U2 total / invalid', expected: '2 / 2', actual: `${r.U2.total} / ${r.U2['n-invalid']}` },
    { label: 'U2 ok-rate / alert', expected: 'NA / none', actual: `${r.U2['ok-rate']} / ${r.U2.alert}` },
  ], 2000);
});

test('TC-G9-2 G9 ใช้สถานะหลังแก้ผล และสีแดง', async ({ page }) => {
  const { u1 } = await seedG9(null);
  await login(page, 'reviewer1');
  await page.goto('/results');
  await rowById(page, u1[0]).waitFor();
  const reason = 'ทดสอบสีแดงของรายงาน';
  const e = [await overrideUI(page, u1[0], 'WARN', reason), await overrideUI(page, u1[1], 'WARN', reason), await overrideUI(page, u1[3], 'ALERT', reason)];
  mark('แก้ผล 3 รายการ');
  const r = await openReport(page);
  await verdict(page, 'U1 20.0 แดง', [
    { label: 'แก้ผล 3 ครั้งสำเร็จ', expected: 'ไม่มี error', actual: e.filter(Boolean).join(' | ') || 'ไม่มี error' },
    { label: 'U1 ok / warn / alert', expected: '1 / 3 / 1', actual: `${r.U1['n-ok']} / ${r.U1['n-warn']} / ${r.U1['n-alert']}` },
    { label: 'U1 ok-rate', expected: '20.0', actual: r.U1['ok-rate'] },
    { label: 'U1 data-alert', expected: 'red', actual: r.U1.alert },
    { label: 'คำกำกับในแถว', expected: 'มี "ต่ำกว่าเกณฑ์"', actual: r.U1['@text'], ok: r.U1['@text'].includes('ต่ำกว่าเกณฑ์') },
  ], 2000);
});

test('TC-G9-3 G9 การปัดครึ่งขึ้น ผ่านหน้าเว็บ', async ({ page }) => {
  let s1 = await apiAs('staff1'); const s2 = await apiAs('staff2');
  await submitApi(s1, [OK_SHORT, WARN_SHORT, WARN_SHORT]);
  await submitApi(s2, [OK_SHORT, OK_SHORT, WARN_SHORT]);
  const rv = await apiAs('reviewer1');
  await waitFinalApi(rv);
  await login(page, 'reviewer1');
  const a = await openReport(page);
  await verdict(page, 'รอบ ก: 1/3 และ 2/3', [
    { label: 'U1 (1/3)', expected: '33.3 red', actual: `${a.U1['ok-rate']} ${a.U1.alert}` },
    { label: 'U2 (2/3)', expected: '66.7 none', actual: `${a.U2['ok-rate']} ${a.U2.alert}` },
  ], 1600, false);
  await resetAll();
  await s1.dispose(); s1 = await apiAs('staff1');
  await submitApi(s1, [OK_SHORT, ...Array(15).fill(WARN_SHORT)]);
  await waitFinalApi(rv);
  await rv.dispose(); await s1.dispose(); await s2.dispose();
  const b = await openReport(page);
  await verdict(page, 'รอบ ข: 1/16 และ 0/0', [
    { label: 'รอบ ก U1 (1/3)', expected: '33.3 red', actual: `${a.U1['ok-rate']} ${a.U1.alert}` },
    { label: 'รอบ ก U2 (2/3)', expected: '66.7 none', actual: `${a.U2['ok-rate']} ${a.U2.alert}` },
    { label: 'รอบ ข U1 (1/16 = 6.25)', expected: '6.3 red', actual: `${b.U1['ok-rate']} ${b.U1.alert}` },
    { label: 'รอบ ข U2 (0/0)', expected: 'NA none', actual: `${b.U2['ok-rate']} ${b.U2.alert}` },
  ], 2000);
});

test('TC-G9-4 G9 เส้นวันตามเวลาไทย', async ({ page }) => {
  await login(page, 'staff1');
  const r = await submitUI(page, ['d1', 'd2', 'd3'].map((x) => `${OK_SHORT} ${x}`).join('\n'));
  const s1 = await apiAs('staff1');
  await waitFinalApi(s1, r.ids);
  await s1.dispose();
  const times = ['2026-12-01T16:59:59Z', '2026-12-01T17:00:00Z', '2026-12-01T17:00:01Z'];
  const sql = `UPDATE items SET submitted_at = CASE id ${r.ids.map((id, i) => `WHEN ${id} THEN '${times[i]}'::timestamptz`).join(' ')} END WHERE id IN (${r.ids.join(',')})`;
  const out = psql(sql).trim();
  await login(page, 'reviewer1');
  const d = await openReport(page, '2026-12-01');
  await panel(page, 'แก้ข้อมูลทดสอบด้วย psql (ไม่แตะโค้ด)', [sql.replace(/ WHEN/g, '\n  WHEN'), `→ ${out}`], 1200);
  await verdict(page, 'วัน D = 2026-12-01', [{ label: 'U1 total (16:59:59Z = 23:59:59 น.)', expected: '1', actual: d.U1.total }], 1300, false);
  await page.getByTestId('report-date').fill('2026-12-02');
  await page.waitForTimeout(2300);
  const d1 = await reportRows(page);
  const today = await openReport(page);
  await page.getByTestId('report-date').fill('2026-12-02');
  await page.waitForTimeout(2300);
  await verdict(page, 'เส้นวัน 00:00:00 น. เป็นวันใหม่', [
    { label: `psql`, expected: 'UPDATE 3', actual: out },
    { label: 'วัน D (2026-12-01) U1 total', expected: '1', actual: d.U1.total },
    { label: 'วัน D+1 (2026-12-02) U1 total', expected: '2', actual: d1.U1.total },
    { label: `วันนี้ (${bangkokDate(0)}) U1 total`, expected: '0', actual: today.U1.total },
  ], 2000);
});

test('TC-G9-5 G9 ไม่นับ ERROR และรายการที่ยังไม่จบ', async ({ page }) => {
  await login(page, 'staff1');
  const r = await submitUI(page, 'where is it poison\n[[ORDER:90:120]] where is it');
  const s1 = await apiAs('staff1');
  await waitFinalApi(s1, r.ids);
  await s1.dispose();
  await login(page, 'reviewer1');
  const a = await openReport(page);
  const csv = await downloadCsv(page);
  const u1csv = csv.split('\n').find((l) => l.split(',')[1] === 'U1') ?? '';
  await panel(page, 'CSV ที่ดาวน์โหลด', csv.split('\n'), 1200);
  await setPaused(true);
  const s2 = await apiAs('staff2');
  const q = await submitApi(s2, ['where is it']);
  await s2.dispose();
  const b = await openReport(page);
  await setPaused(false);
  await verdict(page, 'ERROR ไม่อยู่ในตัวหาร · QUEUED ไม่นับ', [
    { label: 'U1 n-error / n-ok / total', expected: '1 / 1 / 2', actual: `${a.U1['n-error']} / ${a.U1['n-ok']} / ${a.U1.total}` },
    { label: 'U1 ok-rate', expected: '100.0', actual: a.U1['ok-rate'] },
    { label: 'CSV แถว U1 ช่อง error', expected: '1', actual: u1csv.split(',')[7] ?? '(ไม่มี)' },
    { label: 'U2 ส่ง 1 รายการค้าง (HTTP)', expected: '201', actual: q.status },
    { label: 'U2 ขณะค้าง total / rate', expected: '0 / NA', actual: `${b.U2.total} / ${b.U2['ok-rate']}` },
  ], 2000);
});

test('TC-G10-1 G10 เส้น 59.9 และ 60.1 ผ่านหน้าเว็บ', async ({ page }) => {
  const s1 = await apiAs('staff1'); const s2 = await apiAs('staff2');
  await submitMany(s1, [...Array(82).fill(OK_SHORT), ...Array(55).fill(WARN_SHORT)]);
  await submitMany(s2, [...Array(83).fill(OK_SHORT), ...Array(55).fill(WARN_SHORT)]);
  const rv = await apiAs('reviewer1');
  await waitFinalApi(rv, undefined, 180_000);
  await rv.dispose(); await s1.dispose(); await s2.dispose();
  await login(page, 'reviewer1');
  mark('เปิดรายงาน');
  const r = await openReport(page);
  await verdict(page, '59.9 แดง · 60.1 ไม่แดง', [
    { label: 'U1 total / ok', expected: '137 / 82', actual: `${r.U1.total} / ${r.U1['n-ok']}` },
    { label: 'U1 ok-rate / alert', expected: '59.9 / red', actual: `${r.U1['ok-rate']} / ${r.U1.alert}` },
    { label: 'U2 total / ok', expected: '138 / 83', actual: `${r.U2.total} / ${r.U2['n-ok']}` },
    { label: 'U2 ok-rate / alert', expected: '60.1 / none', actual: `${r.U2['ok-rate']} / ${r.U2.alert}` },
  ], 2000);
});

test('TC-G11-1 G11 ไฟล์ CSV', async ({ page }) => {
  const { u1 } = await seedG9(null);
  await login(page, 'reviewer1');
  const r = await openReport(page);
  const csv1 = await downloadCsv(page);
  const today = bangkokDate(0);
  const l1 = csv1.split('\n');
  await panel(page, `CSV วันนี้ (${today})`, l1, 1300);
  const rv = await apiAs('reviewer1');
  const reason = 'ทดสอบสีแดงของรายงาน';
  const ov = [
    await status(rv, 'post', `/api/items/${u1[0]}/override`, { status: 'WARN', reason }),
    await status(rv, 'post', `/api/items/${u1[1]}/override`, { status: 'WARN', reason }),
    await status(rv, 'post', `/api/items/${u1[3]}/override`, { status: 'ALERT', reason }),
  ];
  await rv.dispose();
  const r2 = await openReport(page);
  const csv2 = await downloadCsv(page);
  await panel(page, 'CSV หลังแก้ผล', csv2.split('\n'), 1300);
  const yday = bangkokDate(-1);
  await page.getByTestId('report-date').fill(yday);
  await page.waitForTimeout(2300);
  const csv3 = await downloadCsv(page);
  await panel(page, `CSV เมื่อวาน (${yday})`, csv3.split('\n'), 1300);
  const checks: Check[] = [
    { label: 'บรรทัดแรก', expected: 'date,unit,total,ok,warn,alert,invalid,error,ok_rate', actual: l1[0] },
    { label: 'จำนวนบรรทัด', expected: '3', actual: l1.length },
    { label: 'U1', expected: `${today},U1,5,3,2,0,0,0,60.0`, actual: l1.find((l) => l.includes(',U1,')) },
    { label: 'U2', expected: `${today},U2,2,0,0,0,2,0,NA`, actual: l1.find((l) => l.includes(',U2,')) },
    { label: 'ตรงกับ report-row (U1 U2)', expected: 'ตรง', actual: l1.includes(rowCsv(r.U1)) && l1.includes(rowCsv(r.U2)) ? 'ตรง' : `${rowCsv(r.U1)} | ${rowCsv(r.U2)}` },
    { label: 'แก้ผล 3 ครั้ง HTTP', expected: '200,200,200', actual: ov.join(',') },
    { label: 'หลังแก้ U1', expected: `${today},U1,5,1,3,1,0,0,20.0`, actual: csv2.split('\n').find((l) => l.includes(',U1,')) },
    { label: 'หลังแก้ ตรงกับ report-row', expected: 'ตรง', actual: csv2.split('\n').includes(rowCsv(r2.U1)) ? 'ตรง' : rowCsv(r2.U1) },
    { label: 'เมื่อวาน U1', expected: `${yday},U1,0,0,0,0,0,0,NA`, actual: csv3.split('\n').find((l) => l.includes(',U1,')) },
    { label: 'เมื่อวาน U2', expected: `${yday},U2,0,0,0,0,0,0,NA`, actual: csv3.split('\n').find((l) => l.includes(',U2,')) },
  ];
  await verdict(page, 'CSV ตรงกับ report-row', checks, 2200);
});

test('TC-G12-1 G12 ผู้ส่งงานเห็นเฉพาะหน่วยงานตัวเอง', async ({ page }) => {
  await login(page, 'staff1');
  const r = await submitUI(page, 'where is it U1 only\nwhere is it poison U1');
  const s1 = await apiAs('staff1');
  await waitFinalApi(s1, r.ids);
  await s1.dispose();
  const [id, idErr] = r.ids;
  await login(page, 'staff2');
  await page.goto('/results');
  await page.locator('[data-testid=result-row], [data-testid=results-empty]').first().waitFor();
  const n2 = await page.locator('[data-testid=result-row]').count();
  mark('staff2 ไม่เห็นแถวของ U1');
  await page.waitForTimeout(600);
  const resp = await page.goto(`/results/${id}`);
  await page.waitForTimeout(1500);
  const detailPath = new URL(page.url()).pathname;
  const s2 = await apiAs('staff2');
  const g1 = await status(s2, 'get', `/api/items/${id}`);
  const g2 = await status(s2, 'get', `/api/items/${id}/stream`);
  const g3 = await status(s2, 'post', `/api/items/${idErr}/resubmit`);
  await s2.dispose();
  const an = await anon();
  const g4 = await status(an, 'get', `/api/items/${id}/stream`);
  await an.dispose();
  await login(page, 'reviewer1');
  await page.goto('/results');
  await page.locator('[data-testid=result-row]').first().waitFor();
  const rows = await page.locator('[data-testid=result-row]').evaluateAll((els) => els.map((e) => e.getAttribute('data-unit')));
  const deny = (s: number) => s === 403 || s === 404;
  await verdict(page, 'แยกหน่วยงาน', [
    { label: 'staff2 result-row', expected: '0', actual: n2 },
    { label: 'staff2 เปิด /results/<id>', expected: '/login หรือ 403', actual: `${detailPath} (HTTP ${resp?.status()})`, ok: detailPath === '/login' || resp?.status() === 403 },
    { label: 'staff2 GET /api/items/<id>', expected: '403 (หรือ 404)', actual: g1, ok: deny(g1) },
    { label: 'staff2 GET /api/items/<id>/stream', expected: '403 (หรือ 404)', actual: g2, ok: deny(g2) },
    { label: 'staff2 POST /api/items/<id>/resubmit', expected: '403 (หรือ 404)', actual: g3, ok: deny(g3) },
    { label: 'ไม่ล็อกอิน GET stream', expected: '401', actual: g4 },
    { label: 'reviewer1 เห็นแถว', expected: 'U1,U1', actual: rows.join(',') },
  ], 2000);
});

test('TC-G12-2 G12 ผู้ดูแลระบบดู telemetry อย่างเดียว', async ({ page }) => {
  await login(page, 'staff1');
  const r = await submitUI(page, 'where is it secret-T1');
  const s1 = await apiAs('staff1');
  await waitFinalApi(s1, r.ids);
  await setPaused(true);
  const q = await submitApi(s1, ['where is it secret-T2']);
  await s1.dispose();
  await login(page, 'admin1');
  const paths: string[] = [];
  for (const p of ['/submit', '/results', '/report']) {
    const resp = await page.goto(p);
    paths.push(`${p}→${new URL(page.url()).pathname}${resp?.status() === 403 ? '(403)' : ''}`);
  }
  mark('admin1 เปิด 3 หน้าไม่ได้');
  const ad = await apiAs('admin1');
  const api = [
    await status(ad, 'post', '/api/submit', { text: 'where is it', urgent: false }),
    await status(ad, 'get', '/api/items'),
    await status(ad, 'get', '/api/report'),
    await status(ad, 'get', '/api/report.csv'),
    await status(ad, 'post', `/api/items/${q.ids[0]}/resubmit`),
  ];
  const telJson = await (await ad.get('/api/telemetry')).text();
  await ad.dispose();
  await page.goto('/telemetry');
  await page.getByTestId('telemetry-pending').waitFor();
  await page.waitForTimeout(1200);
  const html = await page.content();
  await setPaused(false);
  const leak = (s: string) => ['secret-T1', 'secret-T2', 'where is it'].filter((w) => s.includes(w));
  await highlight(page.getByTestId('telemetry-pending'));
  await verdict(page, 'admin1 เห็นเฉพาะ telemetry', [
    { label: 'เปิด /submit /results /report', expected: 'ไป /login หรือ 403', actual: paths.join(' '), ok: paths.every((p) => p.endsWith('/login') || p.endsWith('(403)')) },
    { label: 'API submit / items / report / report.csv / resubmit', expected: '403×5', actual: api.join(' / '), ok: api.every((s) => s === 403) },
    { label: 'HTML ของ /telemetry มีข้อความลูกค้า', expected: '(ไม่มี)', actual: leak(html).join(',') || '(ไม่มี)' },
    { label: 'JSON ของ /api/telemetry มีข้อความลูกค้า', expected: '(ไม่มี)', actual: leak(telJson).join(',') || '(ไม่มี)' },
  ], 2000);
});

test('TC-G12-3 G12 หน้าที่ไม่ใช่สิทธิ์', async ({ page }) => {
  const s1 = await apiAs('staff1');
  const [idErr] = (await submitApi(s1, ['where is it poison'])).ids;
  await waitFinalApi(s1, [idErr]);
  const visit = async (p: string) => { const resp = await page.goto(p); return `${p}→${new URL(page.url()).pathname}${resp?.status() === 403 ? '(403)' : ''}`; };
  const okDeny = (v: string) => v.endsWith('/login') || v.endsWith('(403)');
  await login(page, 'staff1');
  const st = [await visit('/telemetry'), await visit('/report')];
  const stApi = [await status(s1, 'get', '/api/report'), await status(s1, 'get', '/api/report.csv'), await status(s1, 'get', '/api/telemetry')];
  await s1.dispose();
  mark('staff1');
  await login(page, 'reviewer1');
  const rvPages = [await visit('/submit'), await visit('/telemetry')];
  const rv = await apiAs('reviewer1');
  const rvResub = await status(rv, 'post', `/api/items/${idErr}/resubmit`);
  await rv.dispose();
  mark('reviewer1');
  await page.context().clearCookies();
  const anPage = await visit('/results');
  const an = await anon();
  const anItems = await status(an, 'get', '/api/items');
  await an.dispose();
  await verdict(page, 'หน้าที่ไม่ใช่สิทธิ์ถูกพาไป /login', [
    { label: 'staff1 เปิด', expected: '/login หรือ 403', actual: st.join(' '), ok: st.every(okDeny) },
    { label: 'staff1 API report / report.csv / telemetry', expected: '403 / 403 / 403', actual: stApi.join(' / ') },
    { label: 'reviewer1 เปิด', expected: '/login หรือ 403', actual: rvPages.join(' '), ok: rvPages.every(okDeny) },
    { label: 'reviewer1 ส่งใหม่', expected: '403', actual: rvResub },
    { label: 'ไม่ล็อกอินเปิด /results', expected: '/login', actual: anPage, ok: okDeny(anPage) },
    { label: 'ไม่ล็อกอิน GET /api/items', expected: '401', actual: anItems },
  ], 2000);
});

