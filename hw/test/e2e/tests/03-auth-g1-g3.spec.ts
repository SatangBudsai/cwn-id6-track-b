// ล็อกอิน · G1 G2 G3 (TEST-PLAN หัวข้อ 3.2 TC-AUTH-1 · 3.3 TC-G1-1 – TC-G3-2)
import { test } from "../lib/fixtures";
import {
  allRows, apiAs, highlight, login, mark, PASS, submitApi, submitUI, verdict, waitFinalApi, waitRowFinal,
  rowAttrs, type Check,
} from '../lib/helpers';

async function resultCount(page: import('@playwright/test').Page): Promise<number> {
  await page.goto('/results');
  await page.locator('[data-testid=result-row], [data-testid=results-empty]').first().waitFor();
  return page.locator('[data-testid=result-row]').count();
}

async function errText(page: import('@playwright/test').Page): Promise<string> {
  const e = page.getByTestId('submit-error');
  return (await e.count()) ? ((await e.innerText()).trim()) : '';
}

test('TC-AUTH-1 ล็อกอินและ cookie', async ({ page }) => {
  const tryLogin = async (u: string, p: string) => {
    await page.goto('/login');
    await page.getByTestId('login-username').fill(u);
    await page.getByTestId('login-password').fill(p);
    const [resp] = await Promise.all([
      page.waitForResponse((r) => r.url().endsWith('/api/auth/login')),
      page.getByTestId('login-submit').click(),
    ]);
    await page.getByTestId('login-error').waitFor({ timeout: 5000 }).catch(() => {});
    const err = (await page.getByTestId('login-error').count()) ? (await page.getByTestId('login-error').innerText()).trim() : '';
    return { status: resp.status(), err, path: new URL(page.url()).pathname };
  };
  const a = await tryLogin('staff1', 'wrong-pass');
  await highlight(page.getByTestId('login-error'));
  mark('รหัสผิด');
  await page.waitForTimeout(800);
  const b = await tryLogin('nosuchuser', 'wrong-pass');
  await highlight(page.getByTestId('login-error'));
  await verdict(page, 'รหัสผิด / ไม่มีผู้ใช้', [
    { label: 'staff1 + รหัสผิด: API', expected: '401', actual: a.status },
    { label: 'staff1 + รหัสผิด: ยังอยู่ /login', expected: '/login', actual: a.path },
    { label: 'nosuchuser: API', expected: '401', actual: b.status },
    { label: 'nosuchuser: ยังอยู่ /login', expected: '/login', actual: b.path },
    { label: 'login-error ข้อความเดียวกัน', expected: a.err || '(มีข้อความ)', actual: b.err, ok: a.err !== '' && a.err === b.err },
  ], 1500, false);
  const expectPath: Record<string, string> = { staff1: '/submit', staff2: '/submit', reviewer1: '/results', admin1: '/telemetry' };
  const checks: Check[] = [
    { label: 'รหัสผิด 2 กรณี API 401 และข้อความเดียวกัน', expected: 'ใช่', actual: a.status === 401 && b.status === 401 && a.err !== '' && a.err === b.err && a.path === '/login' && b.path === '/login' ? 'ใช่' : `ไม่ (${a.status}/${b.status} "${a.err}" vs "${b.err}")` },
  ];
  for (const u of Object.keys(expectPath)) {
    await page.context().clearCookies();
    await page.goto('/login');
    await page.getByTestId('login-username').fill(u);
    await page.getByTestId('login-password').fill(PASS);
    await page.getByTestId('login-submit').click();
    await page.waitForURL((x) => !x.pathname.startsWith('/login'), { timeout: 10_000 }).catch(() => {});
    const cookies = await page.context().cookies();
    const flags = cookies.map((c) => `${c.name}:${c.httpOnly ? 'HttpOnly' : '-'}/${c.sameSite}`).join(' ');
    checks.push({ label: `${u} → หน้า`, expected: expectPath[u], actual: new URL(page.url()).pathname });
    checks.push({ label: `${u} cookie`, expected: 'HttpOnly + SameSite=Lax', actual: flags || '(ไม่มี cookie)', ok: cookies.length > 0 && cookies.every((c) => c.httpOnly && c.sameSite === 'Lax') });
    mark(`ล็อกอิน ${u}`);
  }
  await verdict(page, 'ล็อกอิน 4 บัญชี', checks, 2000);
});

test('TC-G1-1 G1 เส้นล่าง 0', async ({ page }) => {
  await login(page, 'staff1');
  const r1 = await submitUI(page, '');
  const e1 = await errText(page);
  await highlight(page.getByTestId('submit-error'));
  mark('textarea ว่าง');
  await page.waitForTimeout(800);
  const r2 = await submitUI(page, '   ');
  const e2 = await errText(page);
  await highlight(page.getByTestId('submit-error'));
  mark('ช่องว่างล้วน');
  await page.waitForTimeout(800);
  const n = await resultCount(page);
  await verdict(page, 'ชุดว่างถูกปฏิเสธ', [
    { label: 'textarea ว่าง: HTTP', expected: '422', actual: r1.status },
    { label: 'textarea ว่าง: submit-error', expected: 'มีข้อความ', actual: e1 || '(ไม่มี)', ok: e1 !== '' },
    { label: 'ช่องว่างล้วน: HTTP', expected: '422', actual: r2.status },
    { label: 'ช่องว่างล้วน: submit-error', expected: 'มีข้อความ', actual: e2 || '(ไม่มี)', ok: e2 !== '' },
    { label: '/results จำนวนแถว', expected: '0', actual: n },
  ]);
});

test('TC-G1-2 G1 รับ 1 · 29 · 30', async ({ page }) => {
  await login(page, 'staff1');
  let k = 0;
  const mk = (n: number) => Array.from({ length: n }, () => `where is it ${++k}`).join('\n');
  const r1 = await submitUI(page, mk(1));
  const r29 = await submitUI(page, mk(29));
  const t30 = Date.now();
  const r30 = await submitUI(page, mk(30));
  mark('ส่งชุด 30');
  await page.goto('/results');
  const s1 = await apiAs('staff1');
  await waitFinalApi(s1, r30.ids, 90_000).catch(() => {});
  const elapsed = (Date.now() - t30) / 1000;
  const all = await waitFinalApi(s1, undefined, 60_000).catch(() => []);
  await s1.dispose();
  await page.waitForTimeout(1500);
  const rows = await allRows(page);
  const finals = rows.filter((r) => /^(OK|WARN|ALERT|INVALID|ERROR)$/.test(r.status)).length;
  await verdict(page, 'รับ 1 · 29 · 30', [
    { label: 'ชุด 1 HTTP', expected: '201', actual: r1.status },
    { label: 'ชุด 29 HTTP', expected: '201', actual: r29.status },
    { label: 'ชุด 30 HTTP', expected: '201', actual: r30.status },
    { label: '/results จำนวนแถว', expected: '60', actual: rows.length },
    { label: 'แถวที่ได้สถานะสุดท้าย', expected: '60', actual: finals },
    { label: 'ชุด 30 จบครบ (วินาที)', expected: '≤ 60', actual: elapsed.toFixed(1), ok: elapsed <= 60 && all.length === 60 },
  ]);
});

test('TC-G1-3 G1 เส้นบน 31', async ({ page }) => {
  await login(page, 'staff1');
  const r = await submitUI(page, Array.from({ length: 31 }, (_, i) => `where is it ${i + 1}`).join('\n'));
  const e = await errText(page);
  await highlight(page.getByTestId('submit-error'));
  mark('ส่ง 31');
  await page.waitForTimeout(800);
  const n = await resultCount(page);
  await verdict(page, '31 บรรทัดถูกปฏิเสธทั้งชุด', [
    { label: 'HTTP', expected: '422', actual: r.status },
    { label: 'submit-error บอกเพดาน 30', expected: 'มี "30"', actual: e || '(ไม่มี)', ok: e.includes('30') },
    { label: '/results จำนวนแถว', expected: '0', actual: n },
  ]);
});

test('TC-G2-1 G2 เส้นบน 499 · 500 · 501', async ({ page }) => {
  await login(page, 'staff1');
  const r1 = await submitUI(page, 'a'.repeat(499));
  const r2 = await submitUI(page, 'a'.repeat(500));
  const r3 = await submitUI(page, `where is it\n${'a'.repeat(501)}`);
  const e3 = await errText(page);
  await highlight(page.getByTestId('submit-error'));
  mark('ชุด 3 ถูกปฏิเสธ');
  await page.waitForTimeout(800);
  const n = await resultCount(page);
  await verdict(page, 'เส้นบน 500 ตัวอักษร', [
    { label: 'a×499 HTTP', expected: '201', actual: r1.status },
    { label: 'a×500 HTTP', expected: '201', actual: r2.status },
    { label: 'where is it ⏎ a×501 HTTP', expected: '422', actual: r3.status },
    { label: 'submit-error ระบุบรรทัดที่ 2', expected: 'บรรทัดที่ 2', actual: e3 || '(ไม่มี)', ok: e3.includes('บรรทัดที่ 2') || r3.body?.line === 2 },
    { label: '/results จำนวนแถว', expected: '2', actual: n },
  ]);
});

test('TC-G2-2 G2 เส้นล่าง บรรทัดว่าง 1 ตัวอักษร และ CRLF', async ({ page }) => {
  await login(page, 'staff1');
  const r1 = await submitUI(page, 'where is it\n\nwhere is it');
  const e1 = await errText(page);
  const r2 = await submitUI(page, 'where is it\n');
  const e2 = await errText(page);
  await highlight(page.getByTestId('submit-error'));
  mark('ขึ้นบรรทัดท้าย');
  const r3 = await submitUI(page, 'a');
  const s1 = await apiAs('staff1');
  const r4 = await submitApi(s1, 'where is it\r\nwhere is it');
  const r5 = await submitApi(s1, 'where is it\n   \nwhere is it');
  await s1.dispose();
  await page.goto('/results');
  const row = await waitRowFinal(page, r3.ids[0]);
  const a = await rowAttrs(row);
  await highlight(row);
  const n = await page.locator('[data-testid=result-row]').count();
  await verdict(page, 'บรรทัดว่างและ CRLF', [
    { label: 'ชุด 1 (บรรทัดว่างกลาง) HTTP', expected: '422', actual: r1.status },
    { label: 'ชุด 1 submit-error', expected: 'บรรทัดที่ 2', actual: e1, ok: e1.includes('บรรทัดที่ 2') },
    { label: 'ชุด 2 (ขึ้นบรรทัดท้าย) HTTP', expected: '422', actual: r2.status },
    { label: 'ชุด 2 submit-error', expected: 'บรรทัดที่ 2', actual: e2, ok: e2.includes('บรรทัดที่ 2') },
    { label: 'ชุด 3 "a" HTTP', expected: '201', actual: r3.status },
    { label: 'ชุด 3 "a" สถานะ (R4)', expected: 'INVALID', actual: a.status },
    { label: 'API ชุด 4 \\r\\n HTTP / จำนวน', expected: '201 / 2', actual: `${r4.status} / ${r4.body?.count}` },
    { label: 'API ชุด 5 ช่องว่างล้วนกลางชุด', expected: '422 บรรทัด 2', actual: `${r5.status} บรรทัด ${r5.body?.line ?? '?'}`, ok: r5.status === 422 && (r5.body?.line === 2 || JSON.stringify(r5.body).includes('บรรทัดที่ 2')) },
    { label: '/results จำนวนแถว', expected: '3', actual: n },
  ]);
});

test('TC-G2-3 G2 ส่วนนำไม่นับ และนับ code point', async ({ page }) => {
  await login(page, 'staff1');
  const thai500 = 'กี่'.repeat(166) + 'กก';
  const data: [string, string, number][] = [
    ['[[ORDER:90:120]] + a×500', `[[ORDER:90:120]] ${'a'.repeat(500)}`, 201],
    ['ก×500', 'ก'.repeat(500), 201],
    ['ก×501', 'ก'.repeat(501), 422],
    ['😀×500', '😀'.repeat(500), 201],
    ['😀×501', '😀'.repeat(501), 422],
    ['กี่×166+กก (500 code point)', thai500, 201],
    ['กี่×166+กก+ก (501)', thai500 + 'ก', 422],
    ['[[ORDER:90:120]] + a×501', `[[ORDER:90:120]] ${'a'.repeat(501)}`, 422],
  ];
  const checks: Check[] = [];
  const ids: number[] = [];
  for (const [label, text, want] of data) {
    const r = await submitUI(page, text);
    checks.push({ label: `${label} HTTP`, expected: want, actual: r.status });
    ids.push(...r.ids);
  }
  mark('ส่ง 8 ชุดแล้ว');
  await page.goto('/results');
  for (const id of ids) {
    const row = await waitRowFinal(page, id).catch(() => null);
    checks.push({ label: `แถว #${id} สถานะ`, expected: 'OK', actual: row ? (await rowAttrs(row)).status : '(ไม่มีแถว)' });
  }
  checks.push({ label: '/results จำนวนแถว', expected: '4', actual: await page.locator('[data-testid=result-row]').count() });
  await verdict(page, 'นับ code point', checks, 2000);
});

test('TC-G3-1 G3 ด่วน 4 · 5 และชุดปกติเทียบ', async ({ page }) => {
  await login(page, 'staff1');
  const r4 = await submitUI(page, Array.from({ length: 4 }, (_, i) => `where is it u${i + 1}`).join('\n'), true);
  const r5 = await submitUI(page, Array.from({ length: 5 }, (_, i) => `where is it u${i + 5}`).join('\n'), true);
  const rn = await submitUI(page, 'where is it n1', false);
  mark('ส่ง 3 ชุด');
  await page.goto('/results');
  const s1 = await apiAs('staff1');
  await waitFinalApi(s1).catch(() => {});
  await s1.dispose();
  await page.waitForTimeout(1200);
  const rows = await allRows(page);
  const urgentRows = rows.filter((r) => r.urgent === 'true');
  const normalRows = rows.filter((r) => r.urgent === 'false');
  await verdict(page, 'ชุดด่วน 4 และ 5 ถูกรับ', [
    { label: 'ด่วน 4 HTTP', expected: '201', actual: r4.status },
    { label: 'ด่วน 5 HTTP', expected: '201', actual: r5.status },
    { label: 'ปกติ 1 HTTP', expected: '201', actual: rn.status },
    { label: '/results จำนวนแถว', expected: '10', actual: rows.length },
    { label: 'data-urgent="true"', expected: '9', actual: urgentRows.length },
    { label: 'data-urgent="false"', expected: '1 (n1)', actual: `${normalRows.length} (${normalRows.map((r) => r['@message'].replace('where is it ', '')).join(',')})`, ok: normalRows.length === 1 && normalRows[0]['@message'] === 'where is it n1' },
  ]);
});

test('TC-G3-2 G3 ด่วน 6', async ({ page }) => {
  await login(page, 'staff1');
  const r = await submitUI(page, Array.from({ length: 6 }, (_, i) => `where is it u${i + 1}`).join('\n'), true);
  const e = await errText(page);
  await highlight(page.getByTestId('submit-error'));
  mark('ด่วน 6 ถูกปฏิเสธ');
  await page.waitForTimeout(800);
  const n = await resultCount(page);
  await verdict(page, 'ชุดด่วน 6 ถูกปฏิเสธ', [
    { label: 'HTTP', expected: '422', actual: r.status },
    { label: 'submit-error บอกเพดาน 5', expected: 'มี "5"', actual: e || '(ไม่มี)', ok: e.includes('5') },
    { label: '/results จำนวนแถว', expected: '0', actual: n },
  ]);
});

