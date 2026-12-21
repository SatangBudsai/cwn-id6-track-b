// สถานะระบบ · Failover · ความลับ · split (TEST-PLAN หัวข้อ 3.5 TC-TEL-1 TC-TEL-2 TC-SEC-1 TC-TRN-1)
import { test, expect } from '../lib/fixtures';
import {
  apiAs, compose, containerId, containerIp, highlight, login, logOffset, mark, newLogLines, panel,
  readEnv, REPO, APP_DIR, sleep, submitUI, verdict, waitFinalApi, type Check,
} from '../lib/helpers';
import type { Page } from '@playwright/test';
import { execFileSync, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

async function upstreamRows(page: Page) {
  return page.locator('[data-testid=upstream-row]').evaluateAll((els) => els.map((e) => ({
    upstream: e.getAttribute('data-upstream') ?? '', state: e.getAttribute('data-state') ?? '', count: Number(e.getAttribute('data-count')),
  })));
}

test('TC-TEL-1 กระจายงาน 2 upstream และ telemetry', async ({ page }) => {
  await login(page, 'staff1');
  const off = logOffset();
  const t0 = Date.now();
  const r = await submitUI(page, Array.from({ length: 30 }, (_, i) => `where is it t${i + 1}`).join('\n'));
  expect(r.status).toBe(201);
  await page.goto('/results');
  const s1 = await apiAs('staff1');
  const items = await waitFinalApi(s1, r.ids, 90_000);
  const sec = (Date.now() - t0) / 1000;
  await s1.dispose();
  mark('ครบ 30 รายการ');
  await page.waitForTimeout(1200);
  await login(page, 'admin1');
  await page.getByTestId('telemetry-pending').waitFor();
  await page.waitForTimeout(2500);
  const ups = await upstreamRows(page);
  const pending = await page.getByTestId('telemetry-pending').getAttribute('data-value');
  await sleep(500);
  const nl = newLogLines(off);
  const rids = new Set(nl.map((l) => l.rid));
  const missing = items.filter((x) => !rids.has(x.request_id)).length;
  const addrs = new Set(nl.map((l) => l.upstream.split(',').pop()!.trim()));
  await highlight(page.locator('table.data'));
  await verdict(page, 'least_conn กระจาย 2 upstream', [
    { label: 'จบครบ 30 (วินาที)', expected: '≤ 60', actual: sec.toFixed(1), ok: sec <= 60 && items.length === 30 },
    { label: 'upstream-row', expected: '2 แถว up', actual: ups.map((u) => `${u.upstream}:${u.state}:${u.count}`).join(' · '), ok: ups.length === 2 && ups.every((u) => u.state === 'up' && u.count > 0) },
    { label: 'ผลรวม data-count', expected: '30', actual: ups.reduce((s, u) => s + u.count, 0) },
    { label: 'telemetry-pending', expected: '0', actual: pending },
    { label: 'request id ของ 30 แถวที่ไม่พบใน log', expected: '0', actual: missing },
    { label: 'upstream ใน log บรรทัดใหม่', expected: '2 ที่อยู่', actual: [...addrs].join(', '), ok: addrs.size === 2 },
  ], 2200);
});

test('TC-TEL-2 Failover เมื่อ upstream ดับ', async ({ page }) => {
  test.setTimeout(240_000);
  const ip0 = containerIp('mock-ai-0');
  const ip1 = containerIp('mock-ai-1');
  const off = logOffset();
  let checks: Check[] = [];
  compose(['stop', 'mock-ai-1']);
  try {
    await login(page, 'admin1');
    await page.getByTestId('telemetry-pending').waitFor();
    await panel(page, 'หยุด mock-ai-1', [`docker compose -p cwn6b-qa stop mock-ai-1`, `mock-ai-0 = ${ip0}:8000 · mock-ai-1 = ${ip1}:8000`, 'รอ 10 วินาที'], 800);
    await sleep(9000);
    await login(page, 'staff1');
    mark('ส่ง 20 รายการขณะ mock-ai-1 ดับ');
    const r = await submitUI(page, Array.from({ length: 20 }, (_, i) => `where is it f${i + 1}`).join('\n'));
    await page.goto('/results');
    const s1 = await apiAs('staff1');
    const items = await waitFinalApi(s1, r.ids, 120_000);
    await s1.dispose();
    await login(page, 'admin1');
    await page.getByTestId('telemetry-pending').waitFor();
    await page.waitForTimeout(2500);
    const ups = await upstreamRows(page);
    const nl = newLogLines(off);
    const lastAddr = nl.map((l) => l.upstream.split(',').pop()!.trim());
    const triedIp1 = nl.some((l) => l.upstream.includes(`${ip1}:`));
    const row0 = ups.find((u) => u.upstream === `${ip0}:8000`);
    const row1 = ups.find((u) => u.upstream === `${ip1}:8000`);
    await highlight(page.locator('table.data'));
    checks = [
      { label: 'สถานะสุดท้ายไม่ใช่ ERROR', expected: '20/20', actual: `${items.filter((x) => x.status !== 'ERROR').length}/${items.length}` },
      { label: `แถว mock-ai-0 (${ip0}:8000)`, expected: 'up · 20', actual: row0 ? `${row0.state} · ${row0.count}` : '(ไม่มีแถว)' },
      { label: 'log บรรทัดใหม่จบที่ mock-ai-0', expected: `${nl.length}/${nl.length}`, actual: `${lastAddr.filter((a) => a === `${ip0}:8000`).length}/${nl.length}`, ok: nl.length > 0 && lastAddr.every((a) => a === `${ip0}:8000`) },
      { label: `แถว mock-ai-1 (${ip1}:8000)`, expected: triedIp1 ? 'down (log มีการลองไป mock-ai-1)' : 'ไม่มีแถว หรือ down', actual: row1 ? row1.state : '(ไม่มีแถว)', ok: triedIp1 ? row1?.state === 'down' : (!row1 || row1.state === 'down') },
    ];
    await verdict(page, 'Failover ไป mock-ai-0', checks, 2200, false);
  } finally {
    compose(['start', 'mock-ai-1']);
    for (let i = 0; i < 60; i++) {
      const h = execFileSync('docker', ['inspect', '-f', '{{.State.Health.Status}}', containerId('mock-ai-1')], { encoding: 'utf8' }).trim();
      if (h === 'healthy') break;
      await sleep(1000);
    }
  }
  const bad = checks.filter((c) => (c.ok ?? String(c.actual) === String(c.expected)) === false).map((c) => `${c.label}: ได้ ${c.actual} คาด ${c.expected}`);
  expect(bad).toEqual([]);
});

test('TC-SEC-1 key ความลับ และ config ฝั่ง GPU', async ({ page }) => {
  const env = readEnv();
  // 1) ยิง NGINX จากใน container web โดยไม่มี key และ key ผิด
  const web = containerId('web');
  const js = (auth: string) => `fetch('http://nginx:8080/v1/chat/completions',{method:'POST',headers:Object.assign({'content-type':'application/json'},${auth}),body:'{"model":"triage","messages":[]}'}).then(r=>console.log(r.status)).catch(e=>console.log('ERR '+e.message))`;
  const noKey = execFileSync('docker', ['exec', web, 'node', '-e', js('{}')], { encoding: 'utf8' }).trim();
  const wrongKey = execFileSync('docker', ['exec', web, 'node', '-e', js(`{'Authorization':'Bearer wrong'}`)], { encoding: 'utf8' }).trim();
  // 2) ส่งข้อความลูกค้าแล้วค้นใน log ของ web
  await login(page, 'staff1');
  const r = await submitUI(page, 'where is it secret-S1\n[[REFUND:90:120]] refund please');
  const s1 = await apiAs('staff1');
  await waitFinalApi(s1, r.ids);
  await s1.dispose();
  const logs = spawnSync('docker', ['logs', web], { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 });
  const webLog = `${logs.stdout}\n${logs.stderr}`;
  const words = ['where is it', 'refund please', 'card declined', 'secret-S1', 'secret-T1', 'cancellation fee'];
  const logHits = webLog.split('\n').filter((l) => words.some((w) => l.includes(w)));
  // 3) สแกน repository
  const pattern = 'sk-[A-Za-z0-9]{20,}|hf_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{20,}|BEGIN [A-Z ]*PRIVATE KEY';
  const gg = spawnSync('git', ['-C', REPO, 'grep', '-nE', pattern], { encoding: 'utf8' });
  const keyHits = gg.stdout.split('\n').filter(Boolean);
  const envFiles = execFileSync('git', ['-C', REPO, 'ls-files'], { encoding: 'utf8' }).split('\n').filter((f) => /(^|\/)\.env$/.test(f));
  // 4) ค้นค่าลับในไฟล์ JS/CSS ที่เบราว์เซอร์โหลด
  const assets = new Map<string, string>();
  page.on('response', async (res) => {
    if (res.url().includes('/_next/static/')) { try { assets.set(res.url(), await res.text()); } catch { /* ไฟล์ที่อ่านไม่ได้ */ } }
  });
  for (const [u, p] of [['staff1', '/submit'], ['staff1', '/results'], ['reviewer1', '/report'], ['reviewer1', '/results'], ['admin1', '/telemetry']] as const) {
    await login(page, u);
    await page.goto(p);
    await page.waitForLoadState('networkidle').catch(() => {});
  }
  await page.goto('/login');
  await page.waitForLoadState('networkidle').catch(() => {});
  const secrets = { AI_API_KEY: env.AI_API_KEY, TEST_KEY: env.TEST_KEY, POSTGRES_PASSWORD: env.POSTGRES_PASSWORD };
  const assetHits = Object.entries(secrets).filter(([, v]) => v && [...assets.values()].some((t) => t.includes(v))).map(([k]) => k);
  // 5) config ฝั่ง GPU
  const conf = fs.readFileSync(path.join(APP_DIR, 'ai/serve/nginx.conf'), 'utf8');
  const confOk = { least_conn: /least_conn;/.test(conf), '8001': /:8001\b/.test(conf), '8002': /:8002\b/.test(conf), 'proxy_buffering off': /proxy_buffering\s+off;/.test(conf), 'return 401': /return 401;/.test(conf) };
  await login(page, 'admin1');
  await page.getByTestId('telemetry-pending').waitFor();
  await panel(page, 'TC-SEC-1 ผลการตรวจ', [
    `1) nginx ไม่มี key → ${noKey} · Bearer wrong → ${wrongKey}`,
    `2) docker logs web: บรรทัดที่มีข้อความลูกค้า ${logHits.length}`,
    `3) git grep -nE '${pattern}' → ${keyHits.length} · ไฟล์ .env ใน git ${envFiles.length}`,
    `4) ไฟล์ /_next/static ที่โหลด ${assets.size} ไฟล์ · พบค่าลับ: ${assetHits.join(',') || 'ไม่มี'}`,
    `5) ai/serve/nginx.conf: ${Object.entries(confOk).map(([k, v]) => `${k}=${v ? 'มี' : 'ไม่มี'}`).join(' · ')}`,
  ], 600);
  await verdict(page, 'ความลับและ key', [
    { label: 'NGINX ไม่มี key', expected: '401', actual: noKey },
    { label: 'NGINX Bearer wrong', expected: '401', actual: wrongKey },
    { label: 'log ของ web มีข้อความลูกค้า', expected: '0', actual: logHits.length },
    { label: 'pattern ของ key จริงใน git', expected: '0', actual: keyHits.length },
    { label: 'ไฟล์ .env ใน git', expected: '0', actual: envFiles.length },
    { label: 'ไฟล์ static ที่ตรวจ', expected: '> 0', actual: assets.size, ok: assets.size > 0 },
    { label: 'ค่าลับใน JS/CSS', expected: '(ไม่มี)', actual: assetHits.join(',') || '(ไม่มี)' },
    { label: 'nginx.conf ฝั่ง GPU (ครบ 5 ข้อ)', expected: '5/5', actual: `${Object.values(confOk).filter(Boolean).length}/5` },
  ], 2400);
});

test('TC-TRN-1 split จาก SEED คำนวณซ้ำได้', async ({ page }) => {
  const nonceFile = path.join(REPO, 'hw/NONCE');
  const splitFile = path.join(REPO, 'hw/results/train/split.json');
  const nonce = process.env.NONCE ?? (fs.existsSync(nonceFile) ? fs.readFileSync(nonceFile, 'utf8').trim() : '');
  const checks: Check[] = [
    { label: 'NONCE (env NONCE หรือ hw/NONCE)', expected: 'มี', actual: nonce ? 'มี' : 'ไม่มี' },
    { label: 'hw/results/train/split.json', expected: 'มี', actual: fs.existsSync(splitFile) ? 'มี' : 'ไม่มี' },
  ];
  if (nonce && fs.existsSync(splitFile)) {
    const py = `
import hashlib, json, random, sys
nonce = sys.argv[1]; split = json.load(open(sys.argv[2]))
seed = int(hashlib.sha256(nonce.encode()).hexdigest()[:8], 16)
pool_t = [i for i in range(26872) if i % 10 <= 7]; pool_v = [i for i in range(26872) if i % 10 == 8]
# PROBLEM: train = sorted(random.Random(SEED).sample(...)) · val = sorted(random.Random(SEED).sample(...)) · สุ่มใหม่แยกกัน
t = sorted(random.Random(seed).sample(pool_t, 8000)); v = sorted(random.Random(seed).sample(pool_v, 800))
ids = lambda xs: [int(x['id']) if isinstance(x, dict) else int(x) for x in xs]  # split.json เก็บ {id, sha256}
st, sv = ids(split.get('train', [])), ids(split.get('validation', split.get('val', [])))
print(json.dumps({'seed': seed, 'train_eq': st == t, 'val_eq': sv == v, 'n_train': len(st), 'n_val': len(sv),
  'mod9': sum(1 for i in st + sv if i % 10 == 9), 'overlap': len(set(st) & set(sv))}))`;
    const res = JSON.parse(execFileSync('python3', ['-I', '-c', py, nonce, splitFile], { encoding: 'utf8' }));
    checks.push(
      { label: 'train ตรงกับที่คำนวณซ้ำ', expected: 'true', actual: res.train_eq },
      { label: 'validation ตรงกับที่คำนวณซ้ำ', expected: 'true', actual: res.val_eq },
      { label: 'ขนาด train / validation', expected: '8000 / 800', actual: `${res.n_train} / ${res.n_val}` },
      { label: 'แถว i mod 10 = 9', expected: '0', actual: res.mod9 },
      { label: 'เลขแถวซ้ำระหว่างสองชุด', expected: '0', actual: res.overlap },
    );
  }
  await page.goto('/login');
  await page.getByTestId('build-stamp').waitFor();
  await panel(page, 'TC-TRN-1 ตรวจ split จาก SEED (Static)', [
    `NONCE: ${nonce ? 'มี' : 'ไม่มี (ไม่มี env NONCE และไม่มีไฟล์ hw/NONCE)'}`,
    `split.json: ${fs.existsSync(splitFile) ? splitFile : 'ไม่มีไฟล์ hw/results/train/split.json'}`,
    `ls hw/results: ${fs.readdirSync(path.join(REPO, 'hw/results')).join(' ')}`,
    'ผลระยะ M ยังไม่มี → ข้อนี้ไม่ผ่าน (จัดเป็น "แผนผิด" ตาม TEST-PLAN)',
  ], 600);
  await verdict(page, 'split.json เทียบกับ SEED', checks, 2400);
});

