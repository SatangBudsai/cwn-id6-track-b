// อัดฉาก GPU 3 ไฟล์ (README_hw ขั้นที่ 6) ด้วย Playwright (ไม่ผ่าน test runner) → hw/evidence/gif/
// กติกา GIF เดียวกับ scripts/make-gifs.mjs: 10 fps · กว้าง 960 · ≤ 3 MB · ≤ 20 วินาที (ใช้ ffmpeg-static)
// build-stamp ถูกตรึงไว้ขอบล่างของจอด้วย CSS ตอนอัด เพื่อให้เห็นทุกเฟรม (ไม่แก้แอป) · ไม่ใช้ API ทดสอบ (ENABLE_TEST_API)
//
// วิธีใช้ (Git Bash บน Windows · รันจากโฟลเดอร์ hw/test/e2e หลัง npm ci และ npx playwright install chromium)
//   export SEED_PASSWORD='<รหัสผ่านที่ใช้ seed ใน hw/app/.env>'   # ถ้าไม่ตั้ง จะอ่าน SEED_PASSWORD จาก hw/app/.env
//   # (ทางเลือก) STAFF_PASSWORD / ADMIN_PASSWORD ถ้ารหัสของ staff1 / admin1 ต่างจาก SEED_PASSWORD
//   BASE=http://127.0.0.1:3430
//   # ขั้น serve (C1): c1_items.txt ที่ session.sh serve สร้าง (1 บรรทัด = 1 ข้อความ) · c1_ids.txt ข้างกันใช้เป็นคอลัมน์ id รายการ
//   node scripts/gpu-scenes.mjs e2e --base $BASE --items ~/Downloads/c1_items.txt --out-md ../../results/deploy/E2E.md
//   # ขั้น load (แบบที่ 3) ขณะยิงโหลด
//   node scripts/gpu-scenes.mjs load --base $BASE --seconds 18
//   # ขั้น failover: เริ่มตอนวินาทีที่ ~24 ของ failover
//   node scripts/gpu-scenes.mjs failover --base $BASE --seconds 20
// ตัวเลือกอื่น: --ids <c1_ids.txt> (ค่าเริ่มต้น = c1_ids.txt ในโฟลเดอร์เดียวกับ --items) · --out-dir <โฟลเดอร์ GIF> · --headed
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import ffmpeg from 'ffmpeg-static';

if (!process.env.PLAYWRIGHT_BROWSERS_PATH && fs.existsSync('/ms-playwright')) process.env.PLAYWRIGHT_BROWSERS_PATH = '/ms-playwright';
const { chromium } = await import('@playwright/test');

const here = path.dirname(fileURLToPath(import.meta.url));
const HW = path.resolve(here, '../../..');
const MAX_BYTES = 3 * 1024 * 1024;
const MAX_SEC = 19.5;
const FINAL = ['OK', 'WARN', 'ALERT', 'INVALID', 'ERROR'];
const VIEW = { width: 1280, height: 720 };

// ---------------------------------------------------------------- อาร์กิวเมนต์ · รหัสผ่าน
const [cmd, ...rest] = process.argv.slice(2);
const opt = {};
for (let i = 0; i < rest.length; i++) {
  const a = rest[i];
  if (!a.startsWith('--')) continue;
  const k = a.slice(2);
  if (rest[i + 1] === undefined || rest[i + 1].startsWith('--')) opt[k] = true; else opt[k] = rest[++i];
}
function die(msg) { console.error(`[gpu-scenes] ${msg}`); process.exit(2); }
if (!['e2e', 'load', 'failover'].includes(cmd)) die('ใช้: gpu-scenes.mjs e2e|load|failover --base <url> ... (ดูหัวไฟล์)');
if (!opt.base) die('ต้องระบุ --base <url ของเว็บ>');
const BASE = String(opt.base).replace(/\/+$/, '');
const OUT_DIR = path.resolve(opt['out-dir'] ?? path.join(HW, 'evidence/gif'));

function envFile(file) {
  const o = {};
  if (!fs.existsSync(file)) return o;
  for (const line of fs.readFileSync(file, 'utf8').split(/\r?\n/)) {
    const m = line.match(/^([A-Z0-9_]+)=(.*)$/);
    if (m) o[m[1]] = m[2].trim().replace(/^(['"])(.*)\1$/, '$2');
  }
  return o;
}
const seed = process.env.SEED_PASSWORD || envFile(path.join(HW, 'app/.env')).SEED_PASSWORD || '';
const PW = { staff1: process.env.STAFF_PASSWORD || seed, admin1: process.env.ADMIN_PASSWORD || seed };
if (!PW.staff1 || !PW.admin1) die('ไม่พบรหัสผ่าน: export SEED_PASSWORD=... (หรือใส่ SEED_PASSWORD ใน hw/app/.env)');

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const log = (...a) => console.log(`[${new Date().toISOString().slice(11, 19)}Z]`, ...a);

// ---------------------------------------------------------------- เบราว์เซอร์ · หน้าเว็บ
const PIN_CSS = `
  .build-stamp { position: fixed !important; left: 0; right: 0; bottom: 0; margin: 0 !important; z-index: 99999;
    background: #fffbe6 !important; color: #222 !important; font-size: 15px !important; font-weight: 600;
    padding: 6px 10px !important; border-top: 2px solid #c90 !important; }
  body { padding-bottom: 64px !important; }
  #gs-caption { position: fixed; top: 8px; right: 8px; z-index: 99999; background: #123; color: #fff;
    font: 600 15px/1.35 ui-monospace, Consolas, monospace; padding: 6px 10px; border-radius: 6px; max-width: 60%; }`;

async function openRecorder(tmp) {
  const browser = await chromium.launch({ headless: !opt.headed });
  const context = await browser.newContext({
    baseURL: BASE, viewport: VIEW, locale: 'th-TH', timezoneId: 'UTC',
    recordVideo: { dir: tmp, size: VIEW },
  });
  await context.addInitScript((css) => {
    const add = () => { const s = document.createElement('style'); s.textContent = css; document.head.appendChild(s); };
    if (document.head) add(); else document.addEventListener('DOMContentLoaded', add);
  }, PIN_CSS);
  const page = await context.newPage();
  page.setDefaultTimeout(30_000);
  return { browser, context, page };
}

async function caption(page, text) {
  await page.evaluate((t) => {
    let el = document.getElementById('gs-caption');
    if (!el) { el = document.createElement('div'); el.id = 'gs-caption'; document.body.appendChild(el); }
    el.textContent = t;
  }, text).catch(() => {});
}

async function login(page, user) {
  await page.context().clearCookies();
  await page.goto('/login');
  await page.getByTestId('login-username').fill(user);
  await page.getByTestId('login-password').fill(PW[user]);
  await page.getByTestId('login-submit').click();
  await page.waitForURL((u) => !u.pathname.startsWith('/login'), { timeout: 15_000 })
    .catch(() => die(`ล็อกอิน ${user} ไม่สำเร็จ (ตรวจ SEED_PASSWORD / ${user === 'staff1' ? 'STAFF' : 'ADMIN'}_PASSWORD)`));
}

async function stamp(page) {
  const s = page.getByTestId('build-stamp');
  await s.waitFor({ state: 'visible', timeout: 10_000 });
  return s.evaluate((el) => ({ ...el.dataset }));
}

async function upstreams(page) {
  return page.locator('[data-testid=upstream-row]').evaluateAll((els) => els.map((e) => ({
    upstream: e.dataset.upstream, state: e.dataset.state, count: Number(e.dataset.count),
  })));
}

// เปิด /telemetry แล้วอยู่ตลอด seconds วินาที (หน้าเองดึงข้อมูลทุก 1 วินาที) · reload ทุก reloadSec ให้ build-stamp UTC เดิน
async function watchTelemetry(page, seconds, reloadSec, label) {
  await page.goto('/telemetry');
  await page.locator('[data-testid=upstream-row]').first().waitFor({ timeout: 15_000 }).catch(() => {});
  const first = await upstreams(page);
  const t0 = Date.now();
  let lastReload = Date.now();
  let cur = first;
  while (Date.now() - t0 < seconds * 1000) {
    if (reloadSec && Date.now() - lastReload >= reloadSec * 1000) {
      await page.reload();
      await page.locator('[data-testid=upstream-row]').first().waitFor({ timeout: 10_000 }).catch(() => {});
      lastReload = Date.now();
    }
    cur = await upstreams(page);
    const el = ((Date.now() - t0) / 1000).toFixed(0);
    await caption(page, `${label} · +${el}s · ` + cur.map((u) => `${u.upstream} ${u.state} ${u.count}`).join(' | '));
    await sleep(500);
  }
  return { first, last: cur, stamp: await stamp(page) };
}

// ---------------------------------------------------------------- GIF
function videoDuration(file) {
  try { execFileSync(ffmpeg, ['-hide_banner', '-i', file], { stdio: ['ignore', 'pipe', 'pipe'] }); } catch (e) {
    const m = String(e.stderr).match(/Duration: (\d+):(\d+):([\d.]+)/);
    if (m) return Number(m[1]) * 3600 + Number(m[2]) * 60 + Number(m[3]);
  }
  return null;
}

// skip = วินาทีต้นวิดีโอที่ตัดทิ้ง (หน้าว่างก่อนโหลดหน้าแรก) · ส่วนที่เหลือเร่งเท่ากันให้ ≤ 19.5 วินาที
function toGif(video, out, skip = 0) {
  const dur = videoDuration(video);
  if (!dur) throw new Error(`อ่านความยาววิดีโอไม่ได้: ${video}`);
  const start = Math.min(skip, Math.max(0, dur - 1));
  const len = dur - start;
  const speed = len > MAX_SEC ? len / MAX_SEC : 1;
  fs.mkdirSync(path.dirname(out), { recursive: true });
  let size = 0;
  for (const colors of [64, 48, 32, 24, 16]) {
    const vf = `trim=start=${start.toFixed(3)},setpts=(PTS-STARTPTS)/${speed.toFixed(4)},fps=10,` +
      `scale=960:-2:flags=lanczos,split[x][y];[x]palettegen=max_colors=${colors}:stats_mode=diff[p];[y][p]paletteuse=dither=none:diff_mode=rectangle`;
    execFileSync(ffmpeg, ['-hide_banner', '-loglevel', 'error', '-y', '-i', video, '-filter_complex', vf, '-t', String(MAX_SEC), '-loop', '0', out],
      { stdio: ['ignore', 'pipe', 'pipe'] });
    size = fs.statSync(out).size;
    if (size <= MAX_BYTES) break;
  }
  const gifSec = Math.min(MAX_SEC, len / speed);
  const ok = size <= MAX_BYTES;
  log(`${path.basename(out)}: วิดีโอ ${dur.toFixed(1)} s → GIF ${gifSec.toFixed(1)} s · ×${speed.toFixed(2)} · ${(size / 1024).toFixed(0)} KB${ok ? '' : ' · เกิน 3 MB!'}`);
  if (!ok) process.exitCode = 1;
}

async function finish(rec, out, skip) {
  const video = rec.page.video();
  await rec.context.close();
  await rec.browser.close();
  const file = await video.path();
  toGif(file, out, skip);
  fs.rmSync(path.dirname(file), { recursive: true, force: true });
}

// ---------------------------------------------------------------- คำสั่งย่อย
async function cmdE2E() {
  if (!opt.items || !opt['out-md']) die('e2e ต้องมี --items <c1_items.txt> และ --out-md <E2E.md>');
  const lines = fs.readFileSync(opt.items, 'utf8').split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
  if (lines.length !== 10) die(`--items ต้องมี 10 บรรทัด (พบ ${lines.length})`);
  const idsFile = opt.ids ?? path.join(path.dirname(opt.items), 'c1_ids.txt');
  const orderIds = fs.existsSync(idsFile) ? fs.readFileSync(idsFile, 'utf8').split(/\r?\n/).map((s) => s.trim()).filter(Boolean) : [];
  if (orderIds.length && orderIds.length !== 10) die(`${idsFile} ต้องมี 10 บรรทัด (พบ ${orderIds.length})`);
  if (!orderIds.length) log(`ไม่พบ ${idsFile} · คอลัมน์ id รายการจะใช้ id ของรายการในเว็บแทน`);
  if (orderIds.some((i) => /^[0-9a-f]{32}$/.test(i))) log('คำเตือน: id รายการเป็น hex 32 ตัวเหมือน request_id · check_evidence (K7) อาจนับผิด');

  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'gpu-e2e-'));
  const rec = await openRecorder(tmp);
  const { page } = rec;
  const tStart = Date.now();
  await login(page, 'staff1');
  const skip = (Date.now() - tStart) / 1000 - 1.5;
  await page.goto('/submit');
  const st0 = await stamp(page);
  await caption(page, `ฉาก gpu-e2e · staff1 ส่ง 10 รายการแรกของ ORDER (C1) · AI_MODE=${st0.aiMode}`);
  await page.getByTestId('submit-text').fill(lines.join('\n'));
  await sleep(1200);
  const [resp] = await Promise.all([
    page.waitForResponse((r) => r.url().endsWith('/api/submit') && r.request().method() === 'POST'),
    page.getByTestId('submit-send').click(),
  ]);
  const body = await resp.json().catch(() => ({}));
  if (resp.status() !== 201) die(`ส่งงานได้ HTTP ${resp.status()} ${JSON.stringify(body)}`);
  const webIds = (body.items ?? []).map((x) => Number(x.id));
  if (webIds.length !== 10) die(`ส่งงานได้ ${webIds.length} รายการ (ต้อง 10)`);
  log(`ส่งแล้ว id ในเว็บ ${webIds.join(',')}`);
  await page.getByTestId('submit-ok').waitFor({ timeout: 10_000 }).catch(() => {});
  await sleep(1500);

  await page.goto('/results');
  await caption(page, 'รอทั้ง 10 รายการได้สถานะ…');
  const sel = webIds.map((id) => `[data-testid=result-row][data-id="${id}"]`).join(', ');
  const deadline = Date.now() + Number(opt.timeout ?? 300) * 1000;
  let rows = [];
  for (;;) {
    rows = await page.locator(sel).evaluateAll((els) => els.map((e) => ({ ...e.dataset })));
    const done = rows.filter((r) => ['OK', 'WARN', 'ALERT', 'INVALID', 'ERROR'].includes(r.status)).length;
    await caption(page, `รอสถานะ ${done}/10 รายการ`);
    if (rows.length === 10 && done === 10) break;
    if (Date.now() > deadline) die(`รอสถานะเกินเวลา (ได้ ${done}/10)`);
    await sleep(1000);
  }
  // เวลา UTC = finished_at ของรายการ (อ่านจาก /api/items ด้วย session เดียวกัน)
  const api = await page.request.get('/api/items');
  const items = api.ok() ? (await api.json()).items ?? [] : [];
  const fin = Object.fromEntries(items.map((x) => [Number(x.id), x.finished_at]));
  await page.locator(sel).evaluateAll((els) => els.forEach((e) => { e.style.outline = '3px solid #0a6'; }));
  const byId = Object.fromEntries(rows.map((r) => [Number(r.id), r]));
  const table = webIds.map((id, i) => {
    const r = byId[id];
    return { n: i + 1, id: orderIds[i] ?? String(id), web: id, rid: r.requestId || '', up: r.upstream || '', status: r.status, utc: fin[id] ?? '' };
  });
  await caption(page, `/results · ได้สถานะครบ 10/10 · upstream: ${[...new Set(table.map((t) => t.up))].join(' | ')}`);
  await page.locator(sel).first().scrollIntoViewIfNeeded();
  await sleep(2500);
  await page.mouse.wheel(0, 2500);
  await sleep(2000);
  const st1 = await stamp(page);

  await login(page, 'admin1');
  const tel = await watchTelemetry(page, 5, 0, 'ฉาก gpu-e2e · admin1 /telemetry');
  await caption(page, 'admin1 /telemetry · ' + tel.last.map((u) => `${u.upstream} ${u.state}`).join(' | '));
  await sleep(1500);
  await finish(rec, path.join(OUT_DIR, 'gpu-e2e.gif'), Math.max(0, skip));

  const md = [
    '# E2E · ขั้น C1 (ส่ง 10 รายการแรกของ ORDER ผ่านเว็บ)', '',
    `- เว็บ: ${BASE} · ผู้ส่ง staff1 ผ่านหน้า /submit · อ่านผลจากหน้า /results (data-request-id · data-upstream · data-status)`,
    `- build-stamp: ${st1.studentTag} · AI_MODE=${st1.aiMode} · commit ${st1.commit}${st1.instance ? ` · instance ${st1.instance}` : ''} · ${st1.utc} (UTC)`,
    `- อัดเมื่อ ${new Date(tStart).toISOString()} · GIF: evidence/gif/gpu-e2e.gif`,
    `- เวลา UTC = finished_at ของรายการ · id ในเว็บ: ${webIds.join(', ')}`, '',
    '| ลำดับ | id รายการ | request_id | x_upstream | สถานะ | เวลา UTC |',
    '|---|---|---|---|---|---|',
    ...table.map((t) => `| ${t.n} | ${t.id} | ${t.rid} | ${t.up} | ${t.status} | ${t.utc} |`), '',
    '## /telemetry (admin1)', '',
    '| upstream | สถานะ | คำตอบตั้งแต่ reset |', '|---|---|---|',
    ...tel.last.map((u) => `| ${u.upstream} | ${u.state} | ${u.count} |`), '',
  ].join('\n');
  fs.mkdirSync(path.dirname(path.resolve(opt['out-md'])), { recursive: true });
  fs.writeFileSync(opt['out-md'], md);
  log(`เขียน ${opt['out-md']} · upstream ${[...new Set(table.map((t) => t.up))].join(' | ')} · telemetry ${tel.last.map((u) => `${u.upstream}=${u.state}`).join(' ')}`);
  const missRid = table.filter((t) => !/^[0-9a-f]{32}$/.test(t.rid)).length;
  if (missRid) log(`คำเตือน: ${missRid} รายการไม่มี request_id แบบ hex 32 ตัว`);
  if (tel.last.filter((u) => u.state === 'up').length < 2) log('คำเตือน: /telemetry เห็น upstream สถานะ up น้อยกว่า 2 กลุ่ม');
}

async function cmdTelemetry(name, label) {
  const seconds = Number(opt.seconds ?? (name === 'gpu-load' ? 18 : 20));
  if (!(seconds > 0 && seconds <= 60)) die('--seconds ต้องอยู่ในช่วง 1–60');
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), `${name}-`));
  const rec = await openRecorder(tmp);
  const tStart = Date.now();
  await login(rec.page, 'admin1');
  const skip = (Date.now() - tStart) / 1000;
  const r = await watchTelemetry(rec.page, seconds, Number(opt.reload ?? 4), label);
  await finish(rec, path.join(OUT_DIR, `${name}.gif`), Math.max(0, skip));
  for (const u of r.last) {
    const f = r.first.find((x) => x.upstream === u.upstream);
    log(`${u.upstream}: ${f ? `${f.state} ${f.count}` : '(ใหม่)'} → ${u.state} ${u.count}`);
  }
}

if (cmd === 'e2e') await cmdE2E();
else if (cmd === 'load') await cmdTelemetry('gpu-load', 'ฉาก gpu-load · /telemetry ขณะยิงโหลด');
else await cmdTelemetry('gpu-failover', 'ฉาก gpu-failover · /telemetry');
