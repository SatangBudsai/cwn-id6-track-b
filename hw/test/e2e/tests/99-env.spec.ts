// เปิดระบบ 3 คำสั่งบน project แยก (TEST-PLAN หัวข้อ 3.5 TC-ENV-1) · รันเป็นข้อสุดท้าย
// ไม่แตะ stack หลัก: ใช้ project cwn6b-qa-env พอร์ต 3473 · ระบุ -p ทุกคำสั่ง · ลบเฉพาะ project นี้ตอนจบ
import { test, expect } from '../lib/fixtures';
import { APP_DIR, compose, mark, panel, PASS, REPO, sleep, TEST_KEY, verdict, type Check } from '../lib/helpers';
import { request, type Page } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

const ENV_PROJECT = process.env.ENV_PROJECT ?? 'cwn6b-qa-env';
const ENV_PORT = process.env.ENV_PORT ?? '3473';
const ENV_BASE = `http://127.0.0.1:${ENV_PORT}`;

async function waitHealth(timeoutMs: number): Promise<{ ok: boolean; body: string }> {
  const t0 = Date.now();
  const ctx = await request.newContext({ baseURL: ENV_BASE });
  try {
    while (Date.now() - t0 < timeoutMs) {
      try {
        const r = await ctx.get('/api/health', { timeout: 3000 });
        const body = await r.text();
        if (r.status() === 200 && body.includes('"status":"ok"')) return { ok: true, body };
      } catch { /* ยังไม่พร้อม */ }
      await sleep(1000);
    }
    return { ok: false, body: '' };
  } finally {
    await ctx.dispose();
  }
}

async function stamp(page: Page) {
  const s = page.getByTestId('build-stamp');
  await s.waitFor();
  return {
    tag: (await s.getAttribute('data-student-tag')) ?? '', mode: (await s.getAttribute('data-ai-mode')) ?? '',
    commit: (await s.getAttribute('data-commit')) ?? '', utc: (await s.getAttribute('data-utc')) ?? '', text: (await s.innerText()).trim(),
  };
}

async function loginAt(page: Page, user: string) {
  await page.context().clearCookies();
  await page.goto(`${ENV_BASE}/login`);
  await page.getByTestId('login-username').fill(user);
  await page.getByTestId('login-password').fill(PASS);
  await page.getByTestId('login-submit').click();
  await page.waitForURL((u) => !u.pathname.startsWith('/login'));
}

test('TC-ENV-1 เปิดระบบ 3 คำสั่ง และ build-stamp', async ({ page }) => {
  test.setTimeout(1_200_000);
  const env = { WEB_PORT: ENV_PORT };
  const checks: Check[] = [];
  // 1) cp -n .env.example .env และตรวจว่าเท่ากัน
  const envFile = path.join(APP_DIR, '.env');
  try { fs.copyFileSync(path.join(APP_DIR, '.env.example'), envFile, fs.constants.COPYFILE_EXCL); } catch { /* มีอยู่แล้ว ไม่เขียนทับ */ }
  const same = fs.readFileSync(envFile, 'utf8') === fs.readFileSync(path.join(APP_DIR, '.env.example'), 'utf8');
  checks.push({ label: '.env เท่ากับ .env.example (cp -n)', expected: 'เท่ากัน', actual: same ? 'เท่ากัน' : 'ต่างกัน' });
  try { compose(['down', '-v', '--remove-orphans'], ENV_PROJECT, env); } catch { /* ยังไม่มี project */ }
  const head = execFileSync('git', ['-C', REPO, 'rev-parse', '--short', 'HEAD'], { encoding: 'utf8' }).trim();
  try {
    // 2) docker compose up -d --build แล้วจับเวลาจน health 200
    await page.goto('about:blank');
    await page.setContent(`<pre style="font:16px monospace;padding:16px">cd hw/app\ncp -n .env.example .env\nWEB_PORT=${ENV_PORT} docker compose -p ${ENV_PROJECT} up -d --build\n\nกำลังสร้างระบบใหม่ (project แยก ${ENV_PROJECT})…</pre>`);
    mark('เริ่ม docker compose up -d --build');
    const t0 = Date.now();
    compose(['up', '-d', '--build'], ENV_PROJECT, env, 900_000);
    const h = await waitHealth(600_000 - (Date.now() - t0));
    const sec = (Date.now() - t0) / 1000;
    checks.push({ label: 'health 200 {"status":"ok"} (วินาที)', expected: '≤ 600', actual: `${sec.toFixed(1)} ${h.body}`, ok: h.ok && sec <= 600 });
    // 3) เปิดทุกหน้า ตรวจ build-stamp
    await page.goto(`${ENV_BASE}/login`);
    const stamps: Record<string, Awaited<ReturnType<typeof stamp>>> = { '/login': await stamp(page) };
    await loginAt(page, 'staff1');
    stamps['/submit'] = await stamp(page);
    await page.getByTestId('submit-text').fill('where is it env');
    const [resp] = await Promise.all([page.waitForResponse((r) => r.url().endsWith('/api/submit')), page.getByTestId('submit-send').click()]);
    const id = (await resp.json()).items?.[0]?.id;
    await page.goto(`${ENV_BASE}/results`);
    stamps['/results'] = await stamp(page);
    await page.goto(`${ENV_BASE}/results/${id}`);
    stamps['/results/<id>'] = await stamp(page);
    await loginAt(page, 'reviewer1');
    await page.goto(`${ENV_BASE}/report`);
    stamps['/report'] = await stamp(page);
    await loginAt(page, 'admin1');
    stamps['/telemetry'] = await stamp(page);
    for (const [p, s] of Object.entries(stamps)) {
      const ok = s.tag === 'hw-6b-lraogo' && s.mode === 'mock' && head.startsWith(s.commit.slice(0, 7)) && s.commit.length >= 7 && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}/.test(s.utc);
      checks.push({ label: `build-stamp ${p}`, expected: `hw-6b-lraogo · mock · ${head} · UTC`, actual: `${s.tag} · ${s.mode} · ${s.commit} · ${s.utc}`, ok });
    }
    await page.getByTestId('build-stamp').scrollIntoViewIfNeeded();
    await verdict(page, 'build-stamp ทุกหน้า', checks, 1500, false);
    // 4) API ทดสอบไม่มี key / key ผิด ต้องไม่ทำงาน และข้อมูลยังอยู่
    const an = await request.newContext({ baseURL: ENV_BASE });
    const noKey = (await an.post('/api/test/reset')).status();
    const badKey = (await an.post('/api/test/reset', { headers: { 'X-Test-Key': 'wrong-key' } })).status();
    await an.dispose();
    const rv = await request.newContext({ baseURL: ENV_BASE });
    await rv.post('/api/auth/login', { data: { username: 'reviewer1', password: PASS } });
    const still = ((await (await rv.get('/api/items')).json()).items ?? []).length;
    await rv.dispose();
    checks.push({ label: 'reset ไม่มี X-Test-Key', expected: '403', actual: noKey });
    checks.push({ label: 'reset key ผิด', expected: '403', actual: badKey });
    checks.push({ label: 'รายการยังอยู่หลังยิง reset', expected: '1', actual: still });
    // 5) ENABLE_TEST_API=0 → API ทดสอบตอบ 404
    compose(['up', '-d', '--no-deps', 'web'], ENV_PROJECT, { ...env, ENABLE_TEST_API: '0' }, 600_000);
    const h2 = await waitHealth(300_000);
    const off = await request.newContext({ baseURL: ENV_BASE });
    const disabled = h2.ok ? (await off.post('/api/test/reset', { headers: { 'X-Test-Key': TEST_KEY } })).status() : -1;
    await off.dispose();
    checks.push({ label: 'ENABLE_TEST_API=0 · reset ด้วย key ถูก', expected: '404', actual: disabled });
    await loginAt(page, 'admin1');
    await panel(page, `project แยก ${ENV_PROJECT} · ${ENV_BASE}`, [
      `เวลา up --build → health: ${sec.toFixed(1)} วินาที`,
      `git rev-parse --short HEAD = ${head}`,
      `reset ไม่มี key → ${noKey} · key ผิด → ${badKey} · รายการยังอยู่ ${still}`,
      `ENABLE_TEST_API=0 → reset ด้วย key ถูก → ${disabled}`,
    ], 600);
    await verdict(page, 'เปิดระบบใหม่ได้ภายใน 600 วินาที', checks, 2400, false);
  } finally {
    // ปิดหน้าก่อนลบ project แยก ให้วิดีโอจบที่ภาพผลตรวจ (ไม่ใช่ภาพเว็บที่กำลังถูกปิด)
    if (!page.isClosed()) await page.close();
    try { compose(['down', '-v', '--rmi', 'local', '--remove-orphans'], ENV_PROJECT, env, 600_000); } catch (e) { console.log('down ไม่สำเร็จ', (e as Error).message); }
  }
  const bad = checks.filter((c) => (c.ok ?? String(c.actual) === String(c.expected)) === false).map((c) => `${c.label}: ได้ ${c.actual} คาด ${c.expected}`);
  expect(bad).toEqual([]);
});
