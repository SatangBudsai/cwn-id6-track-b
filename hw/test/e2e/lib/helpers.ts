// เครื่องมือร่วมของชุดทดสอบ: API ทดสอบ · ล็อกอิน · ส่งงาน · รอสถานะ · log ของ NGINX · docker · แถบผลตรวจสำหรับ GIF
import { expect, request, type APIRequestContext, type Locator, type Page, test } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

export const BASE = process.env.BASE_URL ?? 'http://127.0.0.1:3472';
export const PROJECT = process.env.COMPOSE_PROJECT_NAME ?? 'cwn6b-qa';
export const TEST_KEY = process.env.TEST_KEY ?? 'hw-test-key';
export const PASS = 'Hw-test-pass';
export const REPO = path.resolve(__dirname, '../../../..');
export const APP_DIR = path.join(REPO, 'hw/app');
export const NGINX_LOG = path.join(APP_DIR, 'logs/nginx_access.log');
export const FINAL = ['OK', 'WARN', 'ALERT', 'INVALID', 'ERROR'];
export const FINAL_RE = /^(OK|WARN|ALERT|INVALID|ERROR)$/;
export const OK_SHORT = '[[ORDER:90:20]] where is it';
export const WARN_SHORT = '[[ORDER:50:20]] where is it';

export type User = 'staff1' | 'staff2' | 'reviewer1' | 'admin1';

// ---------- ค่าใน .env (อ่านอย่างเดียว · ใช้ชื่อ user ของฐานข้อมูลและค่าลับที่ต้องค้นหา) ----------
export function readEnv(file = path.join(APP_DIR, '.env')): Record<string, string> {
  const out: Record<string, string> = {};
  if (!fs.existsSync(file)) return out;
  for (const line of fs.readFileSync(file, 'utf8').split('\n')) {
    const m = line.match(/^([A-Z0-9_]+)=(.*)$/);
    if (m) out[m[1]] = m[2].trim();
  }
  return out;
}

// ---------- API ทดสอบ ----------
export async function anon(): Promise<APIRequestContext> {
  return request.newContext({ baseURL: BASE });
}

export async function apiAs(user: User): Promise<APIRequestContext> {
  const ctx = await request.newContext({ baseURL: BASE });
  const r = await ctx.post('/api/auth/login', { data: { username: user, password: PASS } });
  if (r.status() !== 200) throw new Error(`login ${user} ได้ HTTP ${r.status()}`);
  return ctx;
}

export async function resetAll(): Promise<void> {
  const ctx = await anon();
  try {
    const r = await ctx.post('/api/test/reset', { headers: { 'X-Test-Key': TEST_KEY } });
    if (r.status() !== 200) throw new Error(`reset ได้ HTTP ${r.status()}: ${await r.text()}`);
  } finally {
    await ctx.dispose();
  }
}

export async function setPaused(paused: boolean): Promise<void> {
  const ctx = await anon();
  try {
    const r = await ctx.post('/api/test/dispatcher', { headers: { 'X-Test-Key': TEST_KEY }, data: { paused } });
    if (r.status() !== 200) throw new Error(`dispatcher ได้ HTTP ${r.status()}`);
  } finally {
    await ctx.dispose();
  }
}

export interface SubmitResult { status: number; body: any; retryAfter: string | null; ids: number[] }

export async function submitApi(ctx: APIRequestContext, lines: string[] | string, urgent = false): Promise<SubmitResult> {
  const text = Array.isArray(lines) ? lines.join('\n') : lines;
  const r = await ctx.post('/api/submit', { data: { text, urgent } });
  const body = await r.json().catch(() => ({}));
  return {
    status: r.status(), body, retryAfter: r.headers()['retry-after'] ?? null,
    ids: Array.isArray(body?.items) ? body.items.map((x: any) => Number(x.id)) : [],
  };
}

// ส่งชุดใหญ่ทีละ ≤ 30 ขณะ Dispatcher ทำงาน · ได้ 429 ให้รอแล้วส่งซ้ำ (ใช้เตรียมข้อมูล)
export async function submitMany(ctx: APIRequestContext, lines: string[], chunk = 30): Promise<number[]> {
  const ids: number[] = [];
  for (let i = 0; i < lines.length; i += chunk) {
    const part = lines.slice(i, i + chunk);
    for (let tries = 0; ; tries++) {
      const r = await submitApi(ctx, part);
      if (r.status === 201) { ids.push(...r.ids); break; }
      if (r.status === 429 && tries < 60) { await sleep(2000); continue; }
      throw new Error(`submitMany ได้ HTTP ${r.status} ${JSON.stringify(r.body)}`);
    }
  }
  return ids;
}

export async function listItems(ctx: APIRequestContext): Promise<any[]> {
  const r = await ctx.get('/api/items');
  if (r.status() !== 200) throw new Error(`GET /api/items ได้ ${r.status()}`);
  return (await r.json()).items as any[];
}

// รอจนทุกรายการ (หรือรายการตาม ids) ได้สถานะสุดท้าย
export async function waitFinalApi(ctx: APIRequestContext, ids?: number[], timeoutMs = 90_000): Promise<any[]> {
  const t0 = Date.now();
  for (;;) {
    const all = await listItems(ctx);
    const mine = ids ? all.filter((x) => ids.includes(Number(x.id))) : all;
    if (mine.length > 0 && mine.every((x) => FINAL.includes(x.status)) && (!ids || mine.length === ids.length)) return mine;
    if (Date.now() - t0 > timeoutMs) throw new Error(`รอสถานะสุดท้ายเกิน ${timeoutMs} ms`);
    await sleep(500);
  }
}

export async function telemetryApi(): Promise<any> {
  const ctx = await apiAs('admin1');
  try {
    const r = await ctx.get('/api/telemetry');
    return await r.json();
  } finally {
    await ctx.dispose();
  }
}

export function sleep(ms: number) { return new Promise((r) => setTimeout(r, ms)); }

// ---------- หน้าเว็บ ----------
export async function login(page: Page, user: User): Promise<void> {
  await page.context().clearCookies();
  await page.goto('/login');
  await page.getByTestId('login-username').fill(user);
  await page.getByTestId('login-password').fill(PASS);
  await page.getByTestId('login-submit').click();
  await page.waitForURL((u) => !u.pathname.startsWith('/login'));
}

export interface UiSubmit { status: number; body: any; retryAfter: string | null; ids: number[] }

export async function submitUI(page: Page, text: string, urgent = false): Promise<UiSubmit> {
  if (!new URL(page.url()).pathname.startsWith('/submit')) await page.goto('/submit');
  await page.getByTestId('submit-text').fill(text);
  const cb = page.getByTestId('submit-urgent');
  await cb.setChecked(urgent);
  expect(await cb.isChecked()).toBe(urgent);
  const [resp] = await Promise.all([
    page.waitForResponse((r) => r.url().endsWith('/api/submit') && r.request().method() === 'POST'),
    page.getByTestId('submit-send').click(),
  ]);
  const body = await resp.json().catch(() => ({}));
  // รอให้หน้าเว็บแสดงผลของการส่ง (submit-ok หรือ submit-error)
  await page.locator('[data-testid=submit-ok], [data-testid=submit-error]').first().waitFor({ timeout: 10_000 }).catch(() => {});
  return {
    status: resp.status(), body, retryAfter: resp.headers()['retry-after'] ?? null,
    ids: Array.isArray(body?.items) ? body.items.map((x: any) => Number(x.id)) : [],
  };
}

export function rowById(page: Page, id: number): Locator {
  return page.locator(`[data-testid=result-row][data-id="${id}"]`);
}

export async function waitRowFinal(page: Page, id: number, timeout = 60_000): Promise<Locator> {
  const row = rowById(page, id);
  await expect(row).toHaveAttribute('data-status', FINAL_RE, { timeout });
  return row;
}

export async function rowAttrs(row: Locator): Promise<Record<string, string>> {
  return row.evaluate((el) => {
    const o: Record<string, string> = {};
    for (const a of Array.from(el.attributes)) if (a.name.startsWith('data-')) o[a.name.slice(5)] = a.value;
    const q = (t: string) => (el.querySelector(`[data-testid=${t}]`) as HTMLElement | null)?.innerText?.trim() ?? '';
    o['@category'] = q('row-category'); o['@intent'] = q('row-intent'); o['@conf'] = q('row-conf');
    o['@status-text'] = q('row-status'); o['@message'] = q('row-message');
    return o;
  });
}

export async function allRows(page: Page): Promise<Record<string, string>[]> {
  return page.locator('[data-testid=result-row]').evaluateAll((els) => els.map((el) => {
    const o: Record<string, string> = {};
    for (const a of Array.from(el.attributes)) if (a.name.startsWith('data-')) o[a.name.slice(5)] = a.value;
    o['@message'] = (el.querySelector('[data-testid=row-message]') as HTMLElement | null)?.innerText?.trim() ?? '';
    return o;
  }));
}

export async function reportRows(page: Page): Promise<Record<string, Record<string, string>>> {
  const rows = await page.locator('[data-testid=report-row]').evaluateAll((els) => els.map((el) => {
    const o: Record<string, string> = {};
    for (const a of Array.from(el.attributes)) if (a.name.startsWith('data-')) o[a.name.slice(5)] = a.value;
    o['@text'] = (el as HTMLElement).innerText.replace(/\s+/g, ' ').trim();
    return o;
  }));
  return Object.fromEntries(rows.map((r) => [r.unit, r]));
}

export async function highlight(loc: Locator, color = '#d00'): Promise<void> {
  await loc.first().evaluate((el, c) => {
    (el as HTMLElement).style.outline = `4px solid ${c}`;
    (el as HTMLElement).style.outlineOffset = '2px';
    el.scrollIntoView({ block: 'center' });
  }, color).catch(() => {});
}

// ---------- วันที่ตามเวลาไทย ----------
export function bangkokDate(offsetDays = 0): string {
  return new Date(Date.now() + 7 * 3600_000 + offsetDays * 86400_000).toISOString().slice(0, 10);
}

// ---------- log ของ NGINX (นับเฉพาะบรรทัดใหม่หลัง offset) ----------
export interface LogLine { rid: string; msec: number; upstream: string; status: number; method: string; uri: string }

export function logOffset(): number {
  if (!fs.existsSync(NGINX_LOG)) return 0;
  return fs.readFileSync(NGINX_LOG, 'utf8').split('\n').filter(Boolean).length;
}

export function newLogLines(offset: number, uri = '/v1/chat/completions'): LogLine[] {
  const lines = fs.readFileSync(NGINX_LOG, 'utf8').split('\n').filter(Boolean).slice(offset);
  return lines.map((l) => {
    const f = l.split('|');
    return { rid: f[0], msec: Number(f[1]), upstream: f[2], status: Number(f[5]), method: f[6], uri: f[7] };
  }).filter((x) => !uri || x.uri === uri);
}

// ---------- docker (ระบุ project เสมอ) ----------
export function compose(args: string[], project = PROJECT, env: Record<string, string> = {}, timeout = 900_000): string {
  return execFileSync('docker', ['compose', '--project-directory', APP_DIR, '-f', path.join(APP_DIR, 'docker-compose.yml'), '-p', project, ...args], {
    encoding: 'utf8', env: { ...process.env, COMPOSE_PROJECT_NAME: project, ...env }, timeout, stdio: ['ignore', 'pipe', 'pipe'],
  });
}

export function containerId(service: string, project = PROJECT): string {
  const id = compose(['ps', '-q', service], project).trim().split('\n')[0];
  if (!id) throw new Error(`ไม่พบ container ของ ${service} ใน project ${project}`);
  return id;
}

export function containerIp(service: string, project = PROJECT): string {
  return execFileSync('docker', ['inspect', '-f', '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}', containerId(service, project)], { encoding: 'utf8' }).trim();
}

export function psql(sql: string): string {
  const env = readEnv();
  return execFileSync('docker', ['exec', containerId('db'), 'psql', '-U', env.POSTGRES_USER || 'triage', '-d', env.POSTGRES_DB || 'triage', '-At', '-c', sql], { encoding: 'utf8' });
}

// ---------- หลักฐาน: จุดตัดสิน (mark) และแถบผลตรวจบนหน้าเว็บ ----------
interface EvState { t0: number; marks: { t: number; label: string }[] }
const ev: EvState = { t0: Date.now(), marks: [] };
export function evStart() { ev.t0 = Date.now(); ev.marks = []; }
export function evDump() { return { t0: ev.t0, end: Date.now(), marks: ev.marks }; }
export function mark(label: string) { ev.marks.push({ t: (Date.now() - ev.t0) / 1000, label }); }

export interface Check { label: string; expected: string | number; actual: string | number | undefined | null; ok?: boolean }

function isOk(c: Check) { return c.ok ?? String(c.actual) === String(c.expected); }

// แสดงแถบผลตรวจบนหน้าเว็บ ค้างไว้ hold ms แล้วตรวจผล (ไม่ผ่าน = test ล้มพร้อมรายการที่ไม่ตรง)
export async function verdict(page: Page, title: string, checks: Check[], hold = 1600, assert = true): Promise<void> {
  const tc = test.info().title.split(' ')[0];
  const rows = checks.map((c) => ({ label: c.label, expected: String(c.expected), actual: String(c.actual ?? '—'), ok: isOk(c) }));
  mark(title);
  await page.evaluate(({ tc, title, rows }) => {
    document.getElementById('e2e-verdict')?.remove();
    const box = document.createElement('div');
    box.id = 'e2e-verdict';
    box.setAttribute('style', [
      'position:fixed', 'top:8px', 'right:8px', 'z-index:2147483647', 'pointer-events:none',
      'max-width:min(620px, calc(100vw - 16px))', 'max-height:calc(100vh - 16px)', 'overflow:hidden',
      'background:rgba(255,255,255,.97)', 'border:3px solid #333', 'border-radius:8px', 'padding:8px 10px',
      'font:13px/1.35 system-ui, sans-serif', 'color:#111', 'box-shadow:0 4px 18px rgba(0,0,0,.35)',
    ].join(';'));
    const allOk = rows.every((r) => r.ok);
    box.style.borderColor = allOk ? '#0a7d2c' : '#c00';
    const h = document.createElement('div');
    h.style.cssText = 'font-weight:700;font-size:14px;margin-bottom:4px';
    h.textContent = `${tc} · ${title} · ${allOk ? 'ผ่าน ✓' : 'ไม่ผ่าน ✗'}`;
    box.appendChild(h);
    for (const r of rows) {
      const d = document.createElement('div');
      d.style.cssText = `color:${r.ok ? '#0a5d22' : '#b00'};word-break:break-all`;
      d.textContent = `${r.ok ? '✓' : '✗'} ${r.label}: ได้ ${r.actual}${r.ok ? '' : ` · คาด ${r.expected}`}`;
      box.appendChild(d);
    }
    document.body.appendChild(box);
  }, { tc, title, rows }).catch(() => {});
  await page.waitForTimeout(hold);
  if (assert) {
    const bad = rows.filter((r) => !r.ok).map((r) => `${r.label}: ได้ "${r.actual}" คาด "${r.expected}"`);
    expect(bad, `${tc} · ${title}`).toEqual([]);
  }
}

// หน้าแสดงผลสำหรับข้อ API/Static: เปิดหน้าเว็บจริงก่อน แล้ววางแผงผลการตรวจทับ
export async function panel(page: Page, title: string, lines: string[], hold = 1500): Promise<void> {
  mark(title);
  await page.evaluate(({ title, lines }) => {
    document.getElementById('e2e-panel')?.remove();
    const box = document.createElement('div');
    box.id = 'e2e-panel';
    box.setAttribute('style', 'position:fixed;left:8px;bottom:8px;z-index:2147483646;pointer-events:none;max-width:calc(100vw - 16px);max-height:70vh;overflow:hidden;background:#111;color:#e8ffe8;border-radius:8px;padding:8px 10px;font:12px/1.35 ui-monospace,monospace;white-space:pre-wrap;word-break:break-all;opacity:.95');
    box.textContent = `${title}\n${lines.join('\n')}`;
    document.body.appendChild(box);
  }, { title, lines }).catch(() => {});
  await page.waitForTimeout(hold);
}
