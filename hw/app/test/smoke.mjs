#!/usr/bin/env node
// smoke test ของ SupportTriage · ไล่ V1–V17 ตาม DESIGN หัวข้อ 7 ส่วนที่ 5 (โหมดจำลอง)
//
// รัน: node test/smoke.mjs [--base http://127.0.0.1:3430] [--only V1,V9] [--compose "test/compose.sh"]
//   --base     URL ของเว็บ (ค่าเริ่มต้น $SMOKE_BASE หรือ http://127.0.0.1:3430)
//   --compose  คำสั่ง docker compose ของ project ที่ทดสอบ ใช้กับ V1 (health ทุก service),
//              V16 (หยุด mock-ai-0 กลางคัน) และ V17 (เปิดเว็บใหม่ด้วย BUG_MODE=1) · ไม่ใส่ = ข้ามส่วนนั้น (SKIP)
//   --only     รันเฉพาะรหัสที่ระบุ
// ผล: พิมพ์ PASS/FAIL/SKIP ทีละข้อ และ JSON สรุปบรรทัดสุดท้าย · exit 1 ถ้ามี FAIL
import { execSync } from 'node:child_process';
import { readFileSync, existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const argv = process.argv.slice(2);
const arg = (k, d) => { const i = argv.indexOf(k); return i >= 0 ? argv[i + 1] : d; };
const BASE = (arg('--base', process.env.SMOKE_BASE || 'http://127.0.0.1:3430')).replace(/\/$/, '');
const COMPOSE = arg('--compose', process.env.SMOKE_COMPOSE || '');
const ONLY = (arg('--only', '') || '').split(',').filter(Boolean);
const TEST_KEY = process.env.TEST_KEY || 'hw-test-key';
const PASSWORD = process.env.SEED_PASSWORD || 'Hw-test-pass';
const APP = join(dirname(fileURLToPath(import.meta.url)), '..');
const FINAL = ['OK', 'WARN', 'ALERT', 'INVALID', 'ERROR'];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// ---------- HTTP ----------
async function http(method, path, { body, cookie, headers = {}, raw = false } = {}) {
  const h = { ...headers };
  if (cookie) h.cookie = cookie;
  if (body !== undefined) h['content-type'] = 'application/json';
  const res = await fetch(BASE + path, { method, headers: h, body: body === undefined ? undefined : JSON.stringify(body), redirect: 'manual' });
  const text = await res.text();
  let json = null;
  if (!raw) { try { json = JSON.parse(text); } catch { /* ไม่ใช่ JSON */ } }
  return { status: res.status, headers: res.headers, text, json };
}
const sessions = {};
async function login(user) {
  if (sessions[user]) return sessions[user];
  const r = await http('POST', '/api/auth/login', { body: { username: user, password: PASSWORD } });
  if (r.status !== 200) throw new Error(`login ${user} → ${r.status}`);
  const sc = r.headers.get('set-cookie') || '';
  return (sessions[user] = sc.split(';')[0]);
}
const testApi = (path, body) => http('POST', path, { body, headers: { 'X-Test-Key': TEST_KEY } });
async function reset() {
  const r = await testApi('/api/test/reset', {});
  if (r.status !== 200) throw new Error(`reset → ${r.status} ${r.text.slice(0, 120)}`);
}
const pause = async (p) => {
  const r = await testApi('/api/test/dispatcher', { paused: p });
  if (r.status !== 200) throw new Error(`dispatcher paused=${p} → ${r.status}`);
};
async function submit(user, lines, urgent = false) {
  const text = Array.isArray(lines) ? lines.join('\n') : lines;
  return http('POST', '/api/submit', { body: { text, urgent }, cookie: await login(user) });
}
async function items(user = 'reviewer1') {
  const r = await http('GET', '/api/items', { cookie: await login(user) });
  if (r.status !== 200) throw new Error(`items → ${r.status}`);
  return r.json.items;
}
async function waitFinal(ids, timeoutMs = 60_000) {
  const want = new Set(ids);
  const t0 = Date.now();
  for (;;) {
    const all = (await items()).filter((i) => want.has(i.id));
    if (all.length === want.size && all.every((i) => FINAL.includes(i.status))) {
      return new Map(all.map((i) => [i.id, i]));
    }
    if (Date.now() - t0 > timeoutMs) {
      const pend = all.filter((i) => !FINAL.includes(i.status)).map((i) => `${i.id}:${i.status}`);
      throw new Error(`ไม่ได้สถานะสุดท้ายใน ${timeoutMs} ms · ค้าง ${pend.join(',')}`);
    }
    await sleep(300);
  }
}
const idsOf = (r) => (r.json?.items ?? []).map((x) => x.id);
const compose = (args) => execSync(`${COMPOSE} ${args}`, { cwd: APP, stdio: ['ignore', 'pipe', 'pipe'], encoding: 'utf8' });
async function waitHealth(timeoutMs = 180_000) {
  const t0 = Date.now();
  for (;;) {
    try { const r = await http('GET', '/api/health'); if (r.status === 200 && r.json?.status === 'ok') return Date.now() - t0; } catch { /* ยังไม่ขึ้น */ }
    if (Date.now() - t0 > timeoutMs) throw new Error('health ไม่ ok');
    await sleep(1000);
  }
}

// ---------- ตัวเก็บผล ----------
const results = [];
function eq(a, b, msg) { if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error(`${msg}: ได้ ${JSON.stringify(a)} คาดว่า ${JSON.stringify(b)}`); }
function ok(c, msg) { if (!c) throw new Error(msg); }
class Skip extends Error {}
async function V(id, title, fn) {
  if (ONLY.length && !ONLY.includes(id)) return;
  const t0 = Date.now();
  try {
    const info = await fn();
    results.push({ id, title, result: 'PASS', info: info ?? '', ms: Date.now() - t0 });
    console.log(`PASS ${id} ${title}${info ? ' · ' + info : ''}`);
  } catch (e) {
    const skip = e instanceof Skip;
    results.push({ id, title, result: skip ? 'SKIP' : 'FAIL', info: e.message, ms: Date.now() - t0 });
    console.log(`${skip ? 'SKIP' : 'FAIL'} ${id} ${title} · ${e.message}`);
    try { await pause(false); } catch { /* ignore */ }
  }
}

// ส่งชุดข้อความแล้วเทียบสถานะ (ใช้กับ V2–V6 และ V17)
async function expectStatuses(cases, user = 'staff1') {
  await reset();
  const r = await submit(user, cases.map((c) => c[0]));
  eq(r.status, 201, 'submit');
  const ids = idsOf(r);
  const m = await waitFinal(ids);
  const got = ids.map((id) => m.get(id).status);
  const bad = cases.map((c, i) => (got[i] === c[1] ? null : `"${c[0]}" ได้ ${got[i]} คาด ${c[1]}`)).filter(Boolean);
  if (bad.length) throw new Error(bad.join(' · '));
  return `${cases.length} ข้อความตรงตาม TEST-DATA`;
}

// ===================== V1–V17 =====================
await V('V1', 'health ทุก service · seed 4 บัญชี · login-error', async () => {
  await waitHealth(600_000);
  const notes = [];
  if (COMPOSE) {
    const ps = compose('ps --format json');
    const rows = ps.trim().startsWith('[') ? JSON.parse(ps) : ps.trim().split('\n').map((l) => JSON.parse(l));
    const want = ['web', 'db', 'nginx', 'mock-ai-0', 'mock-ai-1'];
    for (const s of want) {
      const row = rows.find((x) => x.Service === s);
      ok(row && /healthy/.test(row.Health || row.Status || ''), `service ${s} ไม่ healthy (${row?.Health ?? row?.Status ?? 'ไม่มี'})`);
    }
    notes.push('5 service healthy');
  } else notes.push('ไม่ได้ตรวจ docker ps (ไม่มี --compose)');
  const land = { staff1: '/submit', staff2: '/submit', reviewer1: '/results', admin1: '/telemetry' };
  for (const [u, path] of Object.entries(land)) {
    const r = await http('POST', '/api/auth/login', { body: { username: u, password: PASSWORD } });
    eq(r.status, 200, `login ${u}`);
    eq(r.json.redirect, path, `redirect ${u}`);
  }
  const bad = await http('POST', '/api/auth/login', { body: { username: 'staff1', password: 'wrong-pass' } });
  eq(bad.status, 401, 'รหัสผิด');
  const page = await http('GET', '/login?error=1', { raw: true });
  ok(page.text.includes('data-testid="login-username"'), 'หน้า login ไม่มี login-username');
  ok(page.text.includes('data-testid="login-error"'), 'หน้า /login?error=1 ไม่มี login-error');
  const stamp = await http('GET', '/login', { raw: true });
  ok(stamp.text.includes('data-testid="build-stamp"') && stamp.text.includes('hw-6b-lraogo'), 'build-stamp ไม่มี STUDENT_TAG');
  notes.push('4 บัญชีล็อกอินได้และไปหน้าถูก · รหัสผิด 401 + login-error');
  return notes.join(' · ');
});

await V('V2', 'R1 หมวดเรื่องเงิน conf ≥ 75 → ALERT', () => expectStatuses([
  ['[[REFUND:74:120]] refund please', 'WARN'], ['[[REFUND:75:120]] refund please', 'ALERT'],
  ['[[REFUND:76:120]] refund please', 'ALERT'], ['[[CANCEL:75:120]] cancellation fee', 'ALERT'],
  ['[[PAYMENT:75:120]] card declined', 'ALERT'],
]));
await V('V3', 'R2 conf < 60 → WARN', () => expectStatuses([
  ['[[ORDER:59:120]] where is it', 'WARN'], ['[[ORDER:60:120]] where is it', 'OK'], ['[[ORDER:61:120]] where is it', 'OK'],
]));
await V('V4', 'R3 reply_len < 20 → WARN', () => expectStatuses([
  ['[[ORDER:90:19]] where is it', 'WARN'], ['[[ORDER:90:20]] where is it', 'OK'], ['[[ORDER:90:21]] where is it', 'OK'],
]));
await V('V5', 'R4 L < 5 หรือหมวดนอกรายการ → INVALID', () => expectStatuses([
  ['help', 'INVALID'], ['helps', 'OK'], ['help!!', 'OK'], ['[[BILLING:90:120]] refund please', 'INVALID'],
]));
await V('V6', 'G7 เลือกสถานะที่แย่ที่สุด', () => expectStatuses([
  ['[[PAYMENT:90:10]] card declined', 'ALERT'], ['[[REFUND:90:120]] hi', 'INVALID'],
]));

await V('V7', 'G1 · G2 ตรวจทั้งชุดก่อนบันทึก', async () => {
  await reset();
  await pause(true);
  const n = (k) => Array.from({ length: k }, (_, i) => `message number ${i + 1}`);
  const cases = [
    ['1 บรรทัด', n(1), 201], ['29 บรรทัด', n(29), 201], ['30 บรรทัด', n(30), 201], ['31 บรรทัด', n(31), 422], ['ว่าง', '', 422],
    ['a×499', ['a'.repeat(499)], 201], ['a×500', ['a'.repeat(500)], 201], ['a×501', ['ok line', 'a'.repeat(501)], 422],
    ['บรรทัดว่างคั่น', ['hello there', '', 'hello again'], 422], ['a 1 ตัว', ['a'], 201],
    ['ส่วนนำ + a×500', ['[[ORDER:90:120]] ' + 'a'.repeat(500)], 201], ['ก×500', ['ก'.repeat(500)], 201],
  ];
  let expectedRows = 0;
  const bad = [];
  for (const [name, lines, want] of cases) {
    const r = await submit('staff1', lines);
    if (r.status !== want) bad.push(`${name} ได้ ${r.status} คาด ${want}`);
    if (want === 201) expectedRows += Array.isArray(lines) ? lines.length : 1;
  }
  const all = await items();
  await pause(false);
  if (all.length !== expectedRows) bad.push(`จำนวนแถว ${all.length} คาด ${expectedRows} (ชุดที่ถูกปฏิเสธต้องไม่บันทึก)`);
  if (bad.length) throw new Error(bad.join(' · '));
  return `${cases.length} กรณีตรง · แถวในระบบ ${all.length}`;
});

await V('V8', 'G3 ชุดด่วน > 5 → 422 ทั้งชุด', async () => {
  await reset();
  await pause(true);
  const n = (k) => Array.from({ length: k }, (_, i) => `urgent message ${i + 1}`);
  const got = [];
  for (const k of [4, 5, 6]) got.push((await submit('staff1', n(k), true)).status);
  const all = await items();
  await pause(false);
  eq(got, [201, 201, 422], 'ด่วน 4·5·6');
  eq(all.length, 9, 'จำนวนแถว');
  ok(all.every((i) => i.urgent === true), 'ทุกแถวต้อง urgent');
  return 'ด่วน 4 · 5 รับ · 6 ปฏิเสธ (ไม่บันทึก)';
});

await V('V9', 'G4 ลำดับ 4 : 1 และ data-seq', async () => {
  await reset();
  await pause(true);
  const rn = await submit('staff1', Array.from({ length: 10 }, (_, i) => `normal message ${i + 1}`));
  const ru1 = await submit('staff1', Array.from({ length: 5 }, (_, i) => `urgent message ${i + 1}`), true);
  const ru2 = await submit('staff1', Array.from({ length: 5 }, (_, i) => `urgent message ${i + 6}`), true);
  eq([rn.status, ru1.status, ru2.status], [201, 201, 201], 'submit');
  await pause(false);
  const ids = [...idsOf(rn), ...idsOf(ru1), ...idsOf(ru2)];
  const m = await waitFinal(ids);
  const bySeq = [...m.values()].sort((a, b) => a.seq - b.seq);
  eq(bySeq.map((i) => i.seq), Array.from({ length: 20 }, (_, i) => i + 1), 'seq 1..20');
  const pattern = bySeq.map((i) => (i.urgent ? 'U' : 'N')).join('');
  let expected = 'UUUUNUUUUNUUNNNNNNNN';
  const ex = join(APP, 'web/dispatcher/expected.json');
  if (existsSync(ex)) {
    const c = JSON.parse(readFileSync(ex, 'utf8')).cases.find((x) => x.id === 'B13-1-G4-mixed');
    if (c?.expected?.pattern_compact) expected = c.expected.pattern_compact;
  }
  eq(pattern, expected, 'ลำดับการหยิบ');
  // ภายในกลุ่มเดียวกันเรียงตามเวลาส่ง
  const order = (u) => bySeq.filter((i) => i.urgent === u).map((i) => i.id);
  eq(order(true), [...idsOf(ru1), ...idsOf(ru2)], 'ลำดับด่วน');
  eq(order(false), idsOf(rn), 'ลำดับปกติ');
  return `pattern ${pattern} (ด4 ป1 ด4 ป1 ด2 ป8)`;
});

await V('V10', 'G5 ส่งรวมไม่เกิน 3 ครั้ง', async () => {
  await reset();
  const r = await submit('staff1', ['where is it fail2', 'where is it poison', 'where is it']);
  eq(r.status, 201, 'submit');
  const ids = idsOf(r);
  const m = await waitFinal(ids);
  const got = ids.map((id) => [m.get(id).status, m.get(id).attempts]);
  eq(got, [['OK', 3], ['ERROR', 3], ['OK', 1]], 'สถานะ/attempts');
  const seqStable = ids.every((id) => m.get(id).seq !== null);
  ok(seqStable, 'seq ต้องมีค่า');
  // ส่งใหม่รายการ ERROR → รายการใหม่ เก็บของเดิม
  const rs = await http('POST', `/api/items/${ids[1]}/resubmit`, { cookie: await login('staff1') });
  ok([200, 201].includes(rs.status), `resubmit → ${rs.status}`);
  const after = await items();
  ok(after.some((i) => i.id === ids[1] && i.status === 'ERROR'), 'รายการเดิมต้องยังอยู่');
  ok(after.length === 4, `หลังส่งใหม่ควรมี 4 รายการ ได้ ${after.length}`);
  return 'fail2 OK/3 · poison ERROR/3 · ปกติ OK/1 · ส่งใหม่สร้างรายการใหม่';
});

await V('V11', 'G6 เพดาน 200 + 429 Retry-After', async () => {
  await reset();
  await pause(true);
  const lines = (k, p) => Array.from({ length: k }, (_, i) => `${p} message ${i + 1}`);
  const st = [];
  for (let b = 0; b < 6; b++) st.push((await submit('staff1', lines(30, `b${b}`))).status);
  st.push((await submit('staff1', lines(19, 'b6'))).status);
  ok(st.every((s) => s === 201), `ชุดแรก 199 รายการ: ${st}`);
  const r200 = await submit('staff1', lines(1, 'x200'));
  eq(r200.status, 201, 'P+n = 200');
  const r201 = await submit('staff2', lines(1, 'x201'));
  eq(r201.status, 429, 'P+n = 201');
  eq(r201.headers.get('retry-after'), '60', 'Retry-After ที่ 201');
  const ru = await submit('staff1', lines(5, 'urgent'), true);
  eq(ru.status, 201, 'ด่วน 5 ข้ามเพดาน');
  const r8 = await submit('staff1', lines(8, 'eight'));
  const r9 = await submit('staff1', lines(9, 'nine'));
  eq([r8.status, r8.headers.get('retry-after'), r9.status, r9.headers.get('retry-after')], [429, '60', 429, '120'], 'สูตร Retry-After');
  const tel = await http('GET', '/api/telemetry', { cookie: await login('admin1') });
  eq(tel.json?.pending, 200, 'telemetry-pending');
  await reset();
  return '199 รับ · 200 รับ · 201 → 429 (60) · ด่วนรับ · P=200 +8 → 60 · +9 → 120 · pending 200';
});

await V('V12', 'G8 แก้ผลโดยผู้ตรวจทาน เหตุผล ≥ 10 ตัว', async () => {
  await reset();
  const r = await submit('staff1', ['[[ORDER:59:120]] where is it']);
  const [id] = idsOf(r);
  await waitFinal([id]);
  const rv = await login('reviewer1');
  const ov = (reason, cookie = rv) => http('POST', `/api/items/${id}/override`, { body: { status: 'OK', reason }, cookie });
  const s9 = (await ov('ผิดหมวดนะ')).status;
  const sStaff = (await ov('ผิดหมวดนะ12', await login('staff1'))).status;
  const sAdmin = (await ov('ผิดหมวดนะ12', await login('admin1'))).status;
  const sAnon = (await http('POST', `/api/items/${id}/override`, { body: { status: 'OK', reason: 'ผิดหมวดนะ12' } })).status;
  const s10 = (await ov('ผิดหมวดนะ1')).status;
  const s11 = (await ov('ผิดหมวดนะ12')).status;
  eq([s9, sStaff, sAdmin, sAnon], [422, 403, 403, 401], 'ปฏิเสธ (9 ตัว · staff · admin · ไม่ล็อกอิน)');
  ok([200, 201].includes(s10) && [200, 201].includes(s11), `เหตุผล 10/11 ตัวต้องรับ ได้ ${s10}/${s11}`);
  const it = (await items()).find((i) => i.id === id);
  eq([it.status, it.original_status], ['OK', 'WARN'], 'status/original_status');
  return 'reason 9 → 422 · 10 · 11 รับ · staff/admin 403 · ไม่ล็อกอิน 401 · original_status คงค่า WARN';
});

await V('V13', 'G9 · G10 · G11 รายงานรายวัน + CSV', async () => {
  await reset();
  const rv = await login('reviewer1');
  const r = await submit('staff1', ['where is it', 'where is it ok', 'where is it fine', '[[ORDER:50:120]] where is it', '[[ORDER:50:120]] where is it again']);
  await waitFinal(idsOf(r));
  const r2 = await submit('staff2', ['help', 'hi']);
  await waitFinal(idsOf(r2));
  const rep = await http('GET', '/api/report', { cookie: rv });
  eq(rep.status, 200, 'report');
  const rows = Object.fromEntries(rep.json.rows.map((x) => [x.unit, x]));
  eq(Object.keys(rows).sort(), ['U1', 'U2'], '2 แถวเสมอ');
  eq([rows.U1.ok_rate, rows.U1.alert_flag, rows.U1.total, rows.U1.ok, rows.U1.warn], ['60.0', 'none', 5, 3, 2], 'U1 OK 3 จาก 5');
  eq([rows.U2.ok_rate, rows.U2.alert_flag, rows.U2.total, rows.U2.invalid], ['NA', 'none', 2, 2], 'U2 มีแต่ INVALID');
  const csv = await http('GET', `/api/report.csv?date=${rep.json.date}`, { cookie: rv, raw: true });
  eq(csv.status, 200, 'csv');
  ok(csv.text.includes('60.0') && csv.text.includes('NA'), 'CSV ต้องมีค่าเดียวกับหน้าเว็บ');
  const page = await http('GET', '/report', { cookie: rv, raw: true });
  ok(/data-testid="report-row"[^>]*data-unit="U1"|data-unit="U1"[^>]*data-testid="report-row"/.test(page.text), 'หน้า /report ไม่มี report-row ของ U1');
  ok(page.text.includes('data-ok-rate="60.0"') && page.text.includes('data-ok-rate="NA"'), 'หน้า /report data-ok-rate ไม่ตรง');
  return 'U1 60.0 ไม่แดง · U2 NA · CSV และหน้าเว็บตรงกัน (59.9/60.1 ตรวจใน unit test)';
});

await V('V14', 'G12 แยกหน่วยงาน', async () => {
  await reset();
  const r1 = await submit('staff1', ['where is it u1']);
  const r2 = await submit('staff2', ['where is it u2']);
  const [id1] = idsOf(r1), [id2] = idsOf(r2);
  await waitFinal([id1, id2]);
  const s1 = await items('staff1'), s2 = await items('staff2'), rv = await items('reviewer1');
  eq(s1.map((i) => i.unit), ['U1'], 'staff1 เห็นเฉพาะ U1');
  eq(s2.map((i) => i.unit), ['U2'], 'staff2 เห็นเฉพาะ U2');
  eq(rv.length, 2, 'reviewer เห็นทุกหน่วยงาน');
  const c2 = await login('staff2');
  const d = await http('GET', `/api/items/${id1}`, { cookie: c2 });
  const st = await http('GET', `/api/items/${id1}/stream`, { cookie: c2, raw: true });
  const rs = await http('POST', `/api/items/${id1}/resubmit`, { cookie: c2 });
  ok([403, 404].includes(d.status) && [403, 404].includes(st.status) && [403, 404].includes(rs.status),
    `staff2 อ่าน/ส่งใหม่รายการ U1 ได้: detail ${d.status} stream ${st.status} resubmit ${rs.status}`);
  const anon = await http('GET', '/api/items');
  eq(anon.status, 401, 'ไม่ล็อกอิน');
  const tel = await http('GET', '/api/telemetry', { cookie: c2 });
  eq(tel.status, 403, 'staff เปิด telemetry');
  return `staff2 → รายการ U1: ${d.status}/${st.status}/${rs.status} · ไม่ล็อกอิน 401`;
});

await V('V15', 'least_conn 2 upstream · upstream_stats · ชุด 30 รายการใน 60 วินาที · SSE', async () => {
  await reset();
  const t0 = Date.now();
  const r = await submit('staff1', Array.from({ length: 30 }, (_, i) => `where is my order ${i + 1}`));
  const ids = idsOf(r);
  // TC-SSE-1: อ่าน SSE ของรายการแรกพร้อมกัน
  const ssePromise = (async () => {
    const res = await fetch(`${BASE}/api/items/${ids[0]}/stream`, { headers: { cookie: await login('staff1') } });
    const reader = res.body.getReader();
    const dec = new TextDecoder();
    let buf = '', drafts = 0, ttft = null, done = null;
    const tEnd = Date.now() + 60_000;
    while (!done && Date.now() < tEnd) {
      const { value, done: eof } = await reader.read();
      if (eof) break;
      buf += dec.decode(value, { stream: true });
      let k;
      while ((k = buf.indexOf('\n\n')) >= 0) {
        const block = buf.slice(0, k); buf = buf.slice(k + 2);
        const ev = /^event: (.*)$/m.exec(block)?.[1];
        const data = /^data: (.*)$/m.exec(block)?.[1];
        let d = null; try { d = JSON.parse(data); } catch { /* comment */ }
        if (ev === 'draft' || (ev === 'snapshot' && d?.draft)) drafts++;
        if (d?.ttft_ms != null) ttft = d.ttft_ms;
        if (ev === 'done') done = d;
      }
    }
    reader.cancel().catch(() => {});
    return { drafts, ttft, done };
  })();
  const m = await waitFinal(ids, 60_000);
  const took = Date.now() - t0;
  const sse = await ssePromise;
  ok(sse.drafts >= 3, `reply-draft ยาวขึ้น ${sse.drafts} ครั้ง (ต้อง ≥ 3)`);
  ok(Number.isInteger(sse.ttft) && sse.ttft > 0, `ttft_ms = ${sse.ttft}`);
  const ups = new Set([...m.values()].map((i) => (i.upstream || '').split(',').pop().trim()));
  ok(ups.size >= 2, `ใช้ upstream ${[...ups]} (ต้อง 2 ตัว)`);
  const tel = await http('GET', '/api/telemetry', { cookie: await login('admin1') });
  const rows = tel.json.upstreams ?? tel.json.rows ?? [];
  ok(rows.length === 2 && rows.every((u) => u.state === 'up'), `upstream-row ${JSON.stringify(rows)}`);
  eq(rows.reduce((s, u) => s + u.count, 0), 30, 'ผลรวม data-count');
  const log = join(APP, 'logs/nginx_access.log');
  let logInfo = '';
  if (existsSync(log)) {
    const reqIds = new Set([...m.values()].map((i) => i.request_id));
    const hit = readFileSync(log, 'utf8').split('\n').filter((l) => reqIds.has(l.split('|')[0]));
    logInfo = ` · nginx log ตรง request_id ${hit.length}/30`;
    ok(hit.length >= 30, `nginx_access.log พบ request_id ${hit.length}/30`);
  }
  return `30 รายการเสร็จใน ${took} ms · upstream ${rows.map((u) => `${u.upstream}=${u.count}`).join(' ')} · SSE draft ${sse.drafts} ครั้ง ttft ${sse.ttft} ms${logInfo}`;
});

await V('V16', 'Failover: หยุด mock-ai-0 กลางคันแล้วรายการยังสำเร็จ', async () => {
  const conf = readFileSync(join(APP, 'nginx/nginx.conf'), 'utf8');
  ok(/proxy_next_upstream\s+error\s+timeout\s+non_idempotent/.test(conf), 'ไม่มี proxy_next_upstream error timeout non_idempotent');
  ok(/proxy_connect_timeout\s+2s/.test(conf), 'ไม่มี proxy_connect_timeout 2s');
  if (!COMPOSE) throw new Skip('ตรวจ config ผ่าน แต่ไม่ได้หยุด container (ไม่มี --compose)');
  await reset();
  compose('kill mock-ai-0'); // ปิดทันที ไม่รอ graceful · nginx จะต่อไม่ได้แล้วย้ายไป mock-ai-1
  const r = await submit('staff1', Array.from({ length: 20 }, (_, i) => `where is my parcel ${i + 1}`));
  try {
    const m = await waitFinal(idsOf(r), 90_000);
    const st = [...m.values()].map((i) => i.status);
    const errs = st.filter((s) => s !== 'OK').length;
    eq(errs, 0, 'รายการที่ไม่ OK หลังหยุด mock-ai-0');
    const tel = await http('GET', '/api/telemetry', { cookie: await login('admin1') });
    const rows = tel.json.upstreams ?? [];
    const down = rows.filter((u) => u.state === 'down').length;
    const multi = [...m.values()].filter((i) => (i.upstream || '').includes(',')).length;
    ok(multi >= 1, 'ไม่มีรายการใดที่ X-Upstream มีหลายค่า (nginx ไม่ได้ย้าย upstream)');
    ok(down >= 1, 'หน้า telemetry ไม่แสดง upstream ที่ล้มเป็น down');
    return `20/20 OK หลัง kill mock-ai-0 · X-Upstream หลายค่า ${multi} รายการ · upstream down ${down}`;
  } finally {
    compose('start mock-ai-0');
    await sleep(3000);
  }
});

await V('V17', 'BUG_MODE=1 เปลี่ยนค่าขอบ 3 ข้อตาม BUGS-SECRET', async () => {
  if (!COMPOSE) throw new Skip('ไม่มี --compose จึงเปิดเว็บใหม่ด้วย BUG_MODE=1 ไม่ได้');
  const restart = async (mode) => {
    execSync(`BUG_MODE=${mode} ${COMPOSE} up -d --no-deps --force-recreate web`, { cwd: APP, stdio: 'pipe' });
    for (const k of Object.keys(sessions)) delete sessions[k];
    await sleep(2000);
    await waitHealth(180_000);
  };
  await restart(1);
  try {
    const bugStatuses = await (async () => {
      await reset();
      const r = await submit('staff1', ['[[REFUND:75:120]] refund please', 'help', '[[REFUND:76:120]] refund please', 'helps']);
      const ids = idsOf(r);
      const m = await waitFinal(ids);
      return ids.map((id) => m.get(id).status);
    })();
    eq(bugStatuses, ['WARN', 'OK', 'ALERT', 'OK'], 'BUG-01/02 (75 → WARN · help → OK · ค่าอื่นยังถูก)');
    await reset();
    await pause(true);
    const lines = (k, p) => Array.from({ length: k }, (_, i) => `${p} message ${i + 1}`);
    for (let b = 0; b < 6; b++) await submit('staff1', lines(30, `b${b}`));
    const r199 = await submit('staff1', lines(19, 'b6'));
    const r200 = await submit('staff1', lines(1, 'x200'));
    await reset();
    eq([r199.status, r200.status], [201, 429], 'BUG-03 P+n = 200 → 429');
    return 'BUG-01 75 → WARN · BUG-02 help → OK · BUG-03 P+n=200 → 429 · กรณีทั่วไปยังถูก';
  } finally {
    await restart(0);
  }
});

const sum = { pass: 0, fail: 0, skip: 0 };
for (const r of results) sum[r.result.toLowerCase()]++;
console.log(JSON.stringify({ base: BASE, ...sum, results }));
process.exit(sum.fail ? 1 : 0);
