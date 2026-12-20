// ทดสอบ Dispatcher กับ PostgreSQL + nginx + mock-ai-0/1 จริง (ค่าคาดหวังจาก B13)
// รัน: npx tsx dispatcher/dispatcher.test.ts (ต้องมี DATABASE_URL · AI_BASE_URL · AI_MODE=mock · cwd = web/)
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
const LOG = process.env.NGINX_LOG || '/logs/nginx_access.log';
const logLines = () => (existsSync(LOG) ? readFileSync(LOG, 'utf8').split('\n').filter((l) => l.includes('/v1/chat/completions')) : []);
import { ensureMigrated } from '../db/migrate';
import { q, tx } from '../lib/api/db';
import { getPool } from '../lib/db';
import { emitControl, getBus, type ItemEvent } from '../lib/bus';
import {
  ReplyStreamParser, acceptBatch, confPctFromTokens, parseAnswer, parseUpstreams, startDispatcher, stopDispatcher,
  setPaused,
} from './index';

const results: { name: string; ok: boolean; info?: string }[] = [];
async function test(name: string, fn: () => Promise<string | void> | string | void) {
  const t = Date.now();
  try {
    const info = await fn();
    results.push({ name, ok: true, info: `${info ?? ''} (${Date.now() - t} ms)` });
    console.log(`PASS ${name} ${info ?? ''}`);
  } catch (e) {
    results.push({ name, ok: false, info: (e as Error).message });
    console.log(`FAIL ${name}: ${(e as Error).stack}`);
  }
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
let staffId = 0;

async function resetAll(paused: boolean, lastSeq = 0, streak = 0) {
  await tx(async (c) => {
    await c.query('SELECT pg_advisory_xact_lock(3430)');
    await c.query('TRUNCATE overrides, items, batches');
    await c.query('DELETE FROM upstream_stats');
    await c.query('UPDATE dispatcher_state SET paused = $1, last_seq = $2, urgent_streak = $3 WHERE id = 1', [paused, lastSeq, streak]);
  });
  emitControl({ type: 'reset' });
}

async function submit(lines: string[], urgent: boolean) {
  const r = await acceptBatch(staffId, 'U1', lines, urgent);
  assert.ok(r.ok, 'batch rejected');
  return r;
}

async function waitFinal(n: number, timeoutMs = 60_000) {
  const t = Date.now();
  for (;;) {
    const r = await q<{ c: number }>(`SELECT count(*)::int c FROM items WHERE status NOT IN ('QUEUED','PROCESSING')`);
    if (r[0].c >= n) return Date.now() - t;
    if (Date.now() - t > timeoutMs) throw new Error(`timeout: ${r[0].c}/${n} final`);
    await sleep(100);
  }
}

const bySeq = () => q<{ message: string; urgent: boolean; seq: number; status: string; attempts: number }>(
  'SELECT message, urgent, seq, status, attempts FROM items ORDER BY seq');

async function main() {
  await ensureMigrated();
  staffId = (await q<{ id: number }>(`SELECT id FROM users WHERE username = 'staff1'`))[0].id;

  /* ---------------- unit ---------------- */
  await test('ReplyStreamParser ถอด escape ข้าม chunk', () => {
    const full = '{"category": "REFUND", "intent": "get_refund", "meta": {"a": [1, "}"]}, "n": 3, "reply": "Hi \\"you\\"\\n\\u0e01\\ud83d\\ude00 ok\\\\"}';
    for (const size of [1, 2, 3, 7, 1000]) {
      const p = new ReplyStreamParser();
      let acc = '';
      for (let i = 0; i < full.length; i += size) acc += p.push(full.slice(i, i + size));
      assert.equal(acc, JSON.parse(full).reply, `size ${size}`);
      assert.equal(p.value, JSON.parse(full).reply);
    }
  });
  await test('conf_pct จาก logprobs ของค่า category', () => {
    const raw = '{"category": "REFUND", "intent": "x", "reply": "y"}';
    const s = raw.indexOf('REFUND');
    const toks = [
      { start: 0, end: s, logprob: -5 },                      // ส่วนนำ ไม่นับ
      { start: s, end: s + 3, logprob: Math.log(0.95) },       // REF
      { start: s + 3, end: s + 7, logprob: Math.log(0.9) },    // UND"  (ทับช่วงค่า → นับ)
      { start: s + 7, end: raw.length, logprob: -9 },
    ];
    assert.equal(confPctFromTokens(raw, toks), Math.floor(0.95 * 0.9 * 100));
    assert.equal(confPctFromTokens(raw, []), 0);
  });
  await test('TC-R4-5 parseAnswer เก็บ category ที่แปลงแล้ว (ตัวพิมพ์ใหญ่ ตัดช่องว่าง · นอก 11 หมวดเก็บตามจริง)', () => {
    const mk = (cat: unknown) => JSON.stringify({ category: cat, intent: 'x', reply: 'hello' });
    assert.equal(parseAnswer(mk('refund'), [])?.category, 'REFUND');
    assert.equal(parseAnswer(mk('  Order \n'), [])?.category, 'ORDER');
    assert.equal(parseAnswer(mk('REFUND'), [])?.category, 'REFUND');
    assert.equal(parseAnswer(mk(' billing '), [])?.category, 'BILLING');
    assert.equal(parseAnswer(mk('   '), [])?.category, '');
    assert.equal(parseAnswer(mk(42), [])?.category, null);
    assert.equal(parseAnswer('{"intent":"x","reply":"y"}', [])?.category, null);
    assert.equal(parseAnswer('not json', []), null);
  });
  await test('X-Upstream หลายที่อยู่', () => {
    assert.deepEqual(parseUpstreams('172.20.0.6:8000, 172.20.0.5:8000'), ['172.20.0.6:8000', '172.20.0.5:8000']);
    assert.deepEqual(parseUpstreams('127.0.0.1:8001'), ['127.0.0.1:8001']);
    assert.deepEqual(parseUpstreams(''), []);
  });

  /* ---------------- กู้รายการ PROCESSING ตอนเปิดใหม่ ---------------- */
  await test('กู้ PROCESSING ตอนเปิดใหม่ (attempts<3 ส่งต่อ · =3 → ERROR)', async () => {
    await resetAll(true);
    const b = await submit(['recover me please', 'recover dead one'], false);
    await q(`UPDATE items SET status='PROCESSING', seq=1, attempts=1 WHERE id=$1`, [b.items[0].id]);
    await q(`UPDATE items SET status='PROCESSING', seq=2, attempts=3 WHERE id=$1`, [b.items[1].id]);
    await startDispatcher();
    await waitFinal(2, 20_000);
    const r = await q(`SELECT id, status, attempts, seq FROM items ORDER BY id`);
    assert.deepEqual(r.map((x: any) => [x.status, x.attempts, x.seq]), [['OK', 2, 1], ['ERROR', 3, 2]]);
    return JSON.stringify(r.map((x: any) => [x.status, x.attempts]));
  });

  /* ---------------- B13-1 G4 ---------------- */
  await test('B13-1 G4 ด4 ป1 ด4 ป1 ด2 ป8', async () => {
    await resetAll(true);
    await submit(Array.from({ length: 10 }, (_, i) => `normal message N${i + 1}`), false);
    await submit(Array.from({ length: 5 }, (_, i) => `urgent message U${i + 1}`), true);
    await submit(Array.from({ length: 5 }, (_, i) => `urgent message U${i + 6}`), true);
    await setPaused(false);
    await waitFinal(20);
    const rows = await bySeq();
    const pattern = rows.map((r) => (r.urgent ? 'U' : 'N')).join('');
    assert.equal(pattern, 'UUUUNUUUUNUUNNNNNNNN');
    assert.deepEqual(rows.map((r) => r.seq), Array.from({ length: 20 }, (_, i) => i + 1));
    assert.deepEqual(rows.map((r) => r.message.split(' ').pop()),
      ['U1', 'U2', 'U3', 'U4', 'N1', 'U5', 'U6', 'U7', 'U8', 'N2', 'U9', 'U10', 'N3', 'N4', 'N5', 'N6', 'N7', 'N8', 'N9', 'N10']);
    const st = await q(`SELECT last_seq, urgent_streak FROM dispatcher_state`);
    assert.deepEqual([st[0].last_seq, st[0].urgent_streak], [20, 0]);
    return pattern;
  });

  /* ---------------- B13-2 ---------------- */
  await test('B13-2 ด่วนอย่างเดียว ด7', async () => {
    await resetAll(true);
    await submit(['urgent a1', 'urgent a2', 'urgent a3', 'urgent a4', 'urgent a5'], true);
    await submit(['urgent a6', 'urgent a7'], true);
    await setPaused(false);
    await waitFinal(7);
    const rows = await bySeq();
    assert.deepEqual(rows.map((r) => r.message), ['urgent a1', 'urgent a2', 'urgent a3', 'urgent a4', 'urgent a5', 'urgent a6', 'urgent a7']);
    const st = await q(`SELECT last_seq, urgent_streak FROM dispatcher_state`);
    assert.deepEqual([st[0].last_seq, st[0].urgent_streak], [7, 7]);
  });

  /* ---------------- B13-3 ---------------- */
  await test('B13-3 urgent_streak=4 ค้างจากรอบก่อน', async () => {
    await resetAll(true, 4, 4);
    await submit(['urgent U5 left'], true);
    await submit(['normal N1 here'], false);
    await setPaused(false);
    await waitFinal(2);
    const rows = await bySeq();
    assert.deepEqual(rows.map((r) => [r.seq, r.message]), [[5, 'normal N1 here'], [6, 'urgent U5 left']]);
    const st = await q(`SELECT last_seq, urgent_streak FROM dispatcher_state`);
    assert.deepEqual([st[0].last_seq, st[0].urgent_streak], [6, 1]);
  });

  /* ---------------- B13-4 G5 + สตรีม ---------------- */
  await test('B13-4 G5 fail2 → OK/3 · poison → ERROR/3 · ปกติ → OK/1 + สตรีม draft', async () => {
    await resetAll(true);
    const evs: ItemEvent[] = [];
    const on = (e: ItemEvent) => evs.push(e);
    getBus().on('item', on);
    const before = logLines().length;
    const b = await submit(['where is it fail2', 'where is it poison', 'where is it'], false);
    const seqBefore: number[] = [];
    await setPaused(false);
    await sleep(150);
    for (const it of b.items) seqBefore.push((await q(`SELECT seq FROM items WHERE id=$1`, [it.id]))[0].seq);
    await waitFinal(3, 30_000);
    getBus().off('item', on);
    await sleep(300);
    const reqs = logLines().slice(before);
    if (existsSync(LOG)) assert.equal(reqs.length, 7, 'คำขอไป upstream');
    const rows = await q(`SELECT id, message, status, original_status, attempts, seq, upstream, request_id, answer, draft, ttft_ms
                           FROM items ORDER BY id`);
    assert.deepEqual(rows.map((r: any) => [r.status, r.attempts]), [['OK', 3], ['ERROR', 3], ['OK', 1]]);
    assert.deepEqual(rows.map((r: any) => r.original_status), ['OK', 'ERROR', 'OK']);
    assert.deepEqual(rows.map((r: any) => r.seq), seqBefore, 'seq ไม่เปลี่ยนระหว่างลองซ้ำ');
    for (const r of [rows[0], rows[2]]) {
      assert.equal(r.answer.category, 'ORDER');
      assert.equal(r.answer.conf_pct, 90);
      assert.equal(r.answer.reply_len, 120);
      assert.equal(r.draft, 'x'.repeat(120));
      assert.match(r.request_id, /^[0-9a-f]{32}$/);
      assert.ok(r.upstream && /:8000$/.test(r.upstream), 'upstream ' + r.upstream);
      assert.ok(Number.isInteger(r.ttft_ms) && r.ttft_ms > 0);
      const mine = evs.filter((e) => e.id === Number(r.id));
      const drafts = mine.filter((e) => e.type === 'draft');
      assert.ok(drafts.length >= 10, 'draft events ' + drafts.length);
      assert.equal(mine[mine.length - 1].type, 'done');
      assert.equal((drafts[drafts.length - 1] as any).text, 'x'.repeat(120));
    }
    // fail2 ได้ reset ก่อนครั้งใหม่ (ไม่มี draft ในครั้งที่ล้มเพราะเป็น HTTP 500)
    const p = evs.filter((e) => e.id === Number(rows[1].id));
    assert.deepEqual(p.map((e) => e.type), ['reset', 'reset', 'done']);
    const ups = await q(`SELECT upstream, answer_count FROM upstream_stats ORDER BY upstream`);
    assert.equal(ups.reduce((a: number, u: any) => a + u.answer_count, 0), 2);
    return `requests ${reqs.length} · ` + JSON.stringify(ups);
  });

  /* ---------------- G6 พร้อมกันหลายชุด ---------------- */
  await test('G6 ส่งพร้อมกันหลายชุดแล้ว P ≤ 200', async () => {
    await resetAll(true);
    const sizes = Array.from({ length: 40 }, (_, i) => [30, 7, 19, 1, 13][i % 5]);
    const out = await Promise.all(sizes.map((n, i) =>
      acceptBatch(staffId, i % 2 ? 'U1' : 'U2', Array.from({ length: n }, (_, k) => `bulk ${i}-${k} msg`), false)));
    const accepted = out.filter((r) => r.ok).length;
    const p = (await q(`SELECT count(*)::int p FROM items WHERE urgent=false AND status IN ('QUEUED','PROCESSING')`))[0].p;
    const sumAccepted = sizes.filter((_, i) => out[i].ok).reduce((a, b) => a + b, 0);
    assert.equal(p, sumAccepted);
    assert.ok(p <= 200, `P = ${p}`);
    assert.ok(p >= 200 - 30, `P too low ${p}`);
    for (const r of out) if (!r.ok) assert.ok(r.retryAfter >= 60);
    // ชุดด่วนผ่านได้แม้ P เต็ม
    const u = await acceptBatch(staffId, 'U1', ['urgent while full'], true);
    assert.ok(u.ok);
    return `accepted ${accepted}/${sizes.length} batches · P = ${p}`;
  });

  await test('ชุด 30 รายการได้สถานะสุดท้ายภายใน 60 วินาที', async () => {
    await resetAll(true);
    await submit(Array.from({ length: 30 }, (_, i) => `[[REFUND:${60 + i}:40]] money back please ${i}`), false);
    await setPaused(false);
    const ms = await waitFinal(30, 60_000);
    const st = await q(`SELECT status, count(*)::int c FROM items GROUP BY status ORDER BY status`);
    return `${ms} ms · ${JSON.stringify(st)}`;
  });

  await test('pause: รายการที่กำลังส่งทำจนจบ ไม่หยิบใหม่', async () => {
    await resetAll(false);
    await submit(Array.from({ length: 20 }, (_, i) => `pause test ${i}`), false);
    await sleep(300);
    await setPaused(true);
    await sleep(200);
    const q1 = (await q(`SELECT count(*)::int c FROM items WHERE status='QUEUED'`))[0].c;
    await sleep(3000);
    const r = await q(`SELECT status, count(*)::int c FROM items GROUP BY status`);
    const m = Object.fromEntries(r.map((x: any) => [x.status, x.c]));
    assert.equal(m.PROCESSING ?? 0, 0, 'ยังมี PROCESSING ' + JSON.stringify(m));
    assert.ok(q1 > 0 && m.QUEUED === q1, `หยิบเพิ่มหลัง pause ${q1} → ${JSON.stringify(m)}`);
    await setPaused(false);
    await waitFinal(20);
    return JSON.stringify(m);
  });

  await stopDispatcher();
  await getPool().end();
  const failed = results.filter((r) => !r.ok);
  console.log(`\n${results.length - failed.length}/${results.length} passed`);
  process.exit(failed.length ? 1 : 0);
}

main().catch((e) => { console.error(e); process.exit(1); });
