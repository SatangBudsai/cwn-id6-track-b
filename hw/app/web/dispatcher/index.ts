// Outbox และ Dispatcher · DESIGN หัวข้อ 5 และ 6 (G3 · G4 · G5 · G6)
//
// - ตาราง items คือ Outbox · Dispatcher รันใน process ของเว็บ (เรียก startDispatcher() ครั้งเดียวจาก instrumentation)
// - ตัวส่งพร้อมกัน DISPATCH_CONCURRENCY = 16 ตัว · การหยิบ 1 ครั้ง = 1 transaction สั้น ๆ ที่ล็อก dispatcher_state FOR UPDATE (6.3)
// - ส่งรวมไม่เกิน 3 ครั้ง · timeout 60 วินาทีต่อครั้ง · รอ 300 ms แล้วส่งใหม่โดยตัวส่งเดิม seq ไม่เปลี่ยน (6.4)
// - ตอนเปิด process ใหม่: PROCESSING ที่ attempts < 3 ส่งต่อ · ครบ 3 แล้ว → ERROR (6.4)
// - X-Upstream อาจมีหลายที่อยู่ ตัวท้ายคือตัวที่ตอบ ตัวก่อนหน้านับเป็นล้มเหลว (6.5)
// - อ่านสตรีม SSE · แยกค่า reply ทีละ chunk · conf_pct จาก logprobs ของค่า category (5.2)
// - chunk ของ reply ส่งผ่าน EventEmitter ใน globalThis (lib/bus.ts) และบันทึก items.draft ทุก 250 ms (6.8)
// - การรับชุด (6.1 · 6.2: transaction + pg_advisory_xact_lock(3430) + นับ P) อยู่ที่ lib/api/items.ts enqueueBatch
//   ไฟล์นี้ export ต่อเป็น acceptBatch เพื่อให้มีที่เดียว
// ไม่บันทึกข้อความลูกค้าลงล็อก
import { readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import type { PoolClient } from 'pg';
import {
  ATTEMPT_TIMEOUT_MS, MAX_ATTEMPTS, RETRY_DELAY_MS,
  chooseGroup, computeStatus, confPctFromLogprob, messageLength, nextUrgentStreak, normalizeCategory, replyLength,
  type AiMode, type Group,
} from '../lib/rules';
import { emitItem, getBus, onControl } from '../lib/bus';
import { q, tx, ready } from '../lib/api/db';

export { enqueueBatch as acceptBatch } from '../lib/api/items';

/* ------------------------------------------------------------------ */
/* ค่าตั้ง                                                               */
/* ------------------------------------------------------------------ */

export const DISPATCH_CONCURRENCY = Number(process.env.DISPATCH_CONCURRENCY) > 0 ? Math.trunc(Number(process.env.DISPATCH_CONCURRENCY)) : 16;
export const DRAFT_SAVE_MS = 250;
const IDLE_POLL_MS = 1000;
const ERROR_BACKOFF_MS = 1000;

const aiMode = (): AiMode => (process.env.AI_MODE === 'gpu' ? 'gpu' : 'mock');
const baseUrl = () => (process.env.AI_BASE_URL || 'http://nginx:8080').replace(/\/+$/, '');
const apiKey = () => process.env.AI_API_KEY || (aiMode() === 'mock' ? 'mock-ai-key' : '');
const modelName = () => process.env.AI_MODEL || 'triage';

const sleep = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));

/* ------------------------------------------------------------------ */
/* system prompt (ชุดเดียวกับ Baseline · โมเดลที่เทรน · loadgen)          */
/* ------------------------------------------------------------------ */

const EMBEDDED_SYSTEM_PROMPT = "You are SupportTriage, a customer-support triage assistant.\nRead the customer's message and classify it into exactly one category and one intent from the list below, then write a short draft reply.\n\nCategories and their intents (use these exact names):\n- ACCOUNT: create_account, delete_account, edit_account, recover_password, registration_problems, switch_account\n- ORDER: cancel_order, change_order, place_order, track_order\n- REFUND: check_refund_policy, get_refund, track_refund\n- CONTACT: contact_customer_service, contact_human_agent\n- INVOICE: check_invoice, get_invoice\n- PAYMENT: check_payment_methods, payment_issue\n- FEEDBACK: complaint, review\n- DELIVERY: delivery_options, delivery_period\n- SHIPPING: change_shipping_address, set_up_shipping_address\n- SUBSCRIPTION: newsletter_subscription\n- CANCEL: check_cancellation_fee\n\nOutput rules:\n- Answer with one JSON object on a single line and nothing else (no markdown, no code fence).\n- Keys in this order: \"category\", \"intent\", \"reply\".\n- \"category\" is one of the 11 category names above in UPPERCASE.\n- \"intent\" is one of the intents listed under that category, in lowercase.\n- \"reply\" is a polite draft answer to the customer in English, at most 300 characters. Keep placeholders such as {{Order Number}} exactly as written.\n\nExample:\n{\"category\": \"REFUND\", \"intent\": \"get_refund\", \"reply\": \"I'm sorry to hear that you want your money back. I'll help you request a refund for order {{Order Number}} right away.\"}";

let cachedPrompt: string | null = null;
export function systemPrompt(): string {
  if (cachedPrompt !== null) return cachedPrompt;
  const cands = [
    process.env.SYSTEM_PROMPT_FILE,
    join(process.cwd(), 'system_prompt.txt'),
    join(process.cwd(), '..', 'ai', 'train', 'system_prompt.txt'),
  ].filter((p): p is string => !!p);
  for (const f of cands) {
    try {
      if (existsSync(f)) {
        const t = readFileSync(f, 'utf8').trim();
        if (t) return (cachedPrompt = t);
      }
    } catch { /* ใช้ค่าในไฟล์นี้แทน */ }
  }
  return (cachedPrompt = EMBEDDED_SYSTEM_PROMPT);
}

/* ------------------------------------------------------------------ */
/* ตัวอ่าน JSON ทีละ chunk · ถอดค่า reply (DESIGN 5.2)                    */
/* ------------------------------------------------------------------ */

/**
 * อ่าน JSON object ชั้นบนสุดทีละตัวอักษร แล้วคืนส่วนที่เพิ่มของค่า string ของคีย์ที่ต้องการ (ถอด escape แล้ว)
 * รองรับ escape ที่ถูกตัดข้าม chunk (\\uXXXX และ surrogate pair) และค่าซ้อน (object/array) ของคีย์อื่น
 */
export class ReplyStreamParser {
  private state:
    | 'pre' | 'key-or-end' | 'key' | 'colon' | 'value' | 'string-value' | 'skip-value' | 'after-value' | 'done' = 'pre';
  private key = '';
  private esc: string | null = null;      // escape ที่ยังอ่านไม่ครบ เช่น "\\" หรือ "\\u00"
  private highSurrogate: number | null = null;
  private skipDepth = 0;
  private skipInString = false;
  private skipEsc = false;
  private skipPrimitive = false;
  private strBuf = '';
  value = '';
  constructor(private readonly target = 'reply') {}

  /** ป้อนข้อความต่อท้าย · คืนส่วนที่เพิ่มของค่า target */
  push(chunk: string): string {
    let delta = '';
    for (const ch of chunk) {
      switch (this.state) {
        case 'pre':
          if (ch === '{') this.state = 'key-or-end';
          break;
        case 'key-or-end':
          if (ch === '"') { this.state = 'key'; this.strBuf = ''; }
          else if (ch === '}') this.state = 'done';
          break;
        case 'key': {
          const out = this.readStringChar(ch);
          if (out === null) { this.key = this.strBuf; this.state = 'colon'; }
          else this.strBuf += out;
          break;
        }
        case 'colon':
          if (ch === ':') this.state = 'value';
          break;
        case 'value':
          if (/\s/.test(ch)) break;
          if (ch === '"') {
            this.state = 'string-value'; this.strBuf = '';
          } else {
            this.state = 'skip-value';
            this.skipDepth = ch === '{' || ch === '[' ? 1 : 0;
            this.skipPrimitive = this.skipDepth === 0;
            this.skipInString = false; this.skipEsc = false;
          }
          break;
        case 'string-value': {
          const out = this.readStringChar(ch);
          if (out === null) { this.state = 'after-value'; break; }
          if (this.key === this.target) { this.value += out; delta += out; }
          break;
        }
        case 'skip-value':
          if (this.skipPrimitive) {
            if (ch === ',') this.state = 'key-or-end';
            else if (ch === '}') this.state = 'done';
            break;
          }
          if (this.skipInString) {
            if (this.skipEsc) this.skipEsc = false;
            else if (ch === '\\') this.skipEsc = true;
            else if (ch === '"') this.skipInString = false;
          } else if (ch === '"') this.skipInString = true;
          else if (ch === '{' || ch === '[') this.skipDepth++;
          else if (ch === '}' || ch === ']') { if (--this.skipDepth === 0) this.state = 'after-value'; }
          break;
        case 'after-value':
          if (ch === ',') this.state = 'key-or-end';
          else if (ch === '}') this.state = 'done';
          break;
        case 'done':
          break;
      }
    }
    return delta;
  }

  /** null = จบ string · '' = ยังอ่าน escape ไม่ครบ */
  private readStringChar(ch: string): string | null {
    if (this.esc !== null) {
      this.esc += ch;
      if (this.esc.length === 2 && this.esc[1] !== 'u') {
        const m: Record<string, string> = { '"': '"', '\\': '\\', '/': '/', b: '\b', f: '\f', n: '\n', r: '\r', t: '\t' };
        const c = m[this.esc[1]] ?? this.esc[1];
        this.esc = null;
        return this.flushSurrogate() + c;
      }
      if (this.esc.length === 6) {
        const code = parseInt(this.esc.slice(2), 16);
        this.esc = null;
        if (Number.isNaN(code)) return this.flushSurrogate();
        if (code >= 0xd800 && code <= 0xdbff) {
          const pre = this.flushSurrogate();
          this.highSurrogate = code;
          return pre;
        }
        if (code >= 0xdc00 && code <= 0xdfff && this.highSurrogate !== null) {
          const s = String.fromCharCode(this.highSurrogate, code);
          this.highSurrogate = null;
          return s;
        }
        return this.flushSurrogate() + String.fromCharCode(code);
      }
      return '';
    }
    if (ch === '\\') { this.esc = '\\'; return ''; }
    if (ch === '"') {
      // ปิด string · surrogate ที่ค้าง (ผิดรูป) ทิ้งไป
      this.highSurrogate = null;
      return null;
    }
    return this.flushSurrogate() + ch;
  }

  private flushSurrogate(): string {
    if (this.highSurrogate === null) return '';
    const s = String.fromCharCode(this.highSurrogate);
    this.highSurrogate = null;
    return s;
  }
}

/* ------------------------------------------------------------------ */
/* conf_pct จาก logprobs ของค่า category (DESIGN 5.2)                    */
/* ------------------------------------------------------------------ */

export interface TokenSpan { start: number; end: number; logprob: number }

/** ตำแหน่งตัวอักษรของค่า category ใน raw.text (ไม่รวมเครื่องหมายคำพูด) · ไม่พบ → null */
export function categoryValueRange(rawText: string): { start: number; end: number } | null {
  const m = /"category"\s*:\s*"/.exec(rawText);
  if (!m) return null;
  const start = m.index + m[0].length;
  let i = start;
  while (i < rawText.length) {
    if (rawText[i] === '\\') { i += 2; continue; }
    if (rawText[i] === '"') return { start, end: i };
    i++;
  }
  return null;
}

/**
 * conf_pct = ⌊exp(ผลรวม logprob ของ token ที่ทับช่วงตัวอักษรของค่า category) × 100⌋
 * ไม่มี logprobs ของช่วงนั้นเลย → 0 (ไม่ยืนยันความมั่นใจ)
 */
export function confPctFromTokens(rawText: string, tokens: readonly TokenSpan[]): number {
  const r = categoryValueRange(rawText);
  if (!r || r.end <= r.start) return 0;
  let sum = 0;
  let hit = 0;
  for (const t of tokens) {
    if (t.end > r.start && t.start < r.end) { sum += t.logprob; hit++; }
  }
  if (hit === 0) return 0;
  return confPctFromLogprob(sum);
}

/* ------------------------------------------------------------------ */
/* X-Upstream และ upstream_stats (DESIGN 6.5)                            */
/* ------------------------------------------------------------------ */

/** แยก X-Upstream: "a, b : c" → ['a','b','c'] (nginx ใช้ ", " ระหว่างตัวที่ลอง และ " : " ระหว่างกลุ่ม) */
export function parseUpstreams(header: string | null | undefined): string[] {
  if (!header) return [];
  return header.split(/\s*[,:]\s+|\s+:\s*/).map((s) => s.trim()).filter((s) => s && s !== '-');
}

/**
 * บันทึกผลต่อ upstream: ตัวก่อนหน้าตัวท้าย = ล้มเหลว (NGINX ย้ายคำขอออกมา)
 * ตัวท้าย: answered → answer_count+1 · last_ok_at · transportFail (502/504/สตรีมขาด/timeout) → last_fail_at
 * HTTP 4xx/500 ที่ upstream ตอบกลับมาเองไม่นับว่า upstream ล่ม (ตรงกับ NGINX ที่ไม่นับ http_500 เป็น fail)
 */
export async function recordUpstream(header: string | null | undefined, outcome: 'answered' | 'transport-fail' | 'http-error'): Promise<void> {
  const list = parseUpstreams(header);
  if (list.length === 0) return;
  const last = list[list.length - 1];
  const failed = list.slice(0, -1);
  if (outcome === 'transport-fail') failed.push(last);
  for (const u of failed) {
    await q(
      `INSERT INTO upstream_stats (upstream, answer_count, last_fail_at) VALUES ($1, 0, now())
       ON CONFLICT (upstream) DO UPDATE SET last_fail_at = now()`, [u]);
  }
  if (outcome === 'answered') {
    await q(
      `INSERT INTO upstream_stats (upstream, answer_count, last_ok_at) VALUES ($1, 1, now())
       ON CONFLICT (upstream) DO UPDATE SET answer_count = upstream_stats.answer_count + 1, last_ok_at = now()`, [last]);
  } else if (outcome === 'http-error') {
    // ให้ upstream ปรากฏในหน้า /telemetry แต่ไม่แตะสถานะ
    await q(`INSERT INTO upstream_stats (upstream) VALUES ($1) ON CONFLICT (upstream) DO NOTHING`, [last]);
  }
}

/* ------------------------------------------------------------------ */
/* G4 · หยิบงาน (DESIGN 6.3)                                             */
/* ------------------------------------------------------------------ */

export interface PickedItem {
  id: number; seq: number; urgent: boolean; message: string; attempts: number; group: Group;
}

/** หยิบ 1 รายการใน transaction เดียว · paused หรือไม่มีงาน → null */
export async function pickNext(): Promise<PickedItem | null> {
  return tx(async (c: PoolClient) => {
    const st = await c.query<{ paused: boolean; last_seq: number; urgent_streak: number }>(
      'SELECT paused, last_seq, urgent_streak FROM dispatcher_state WHERE id = 1 FOR UPDATE');
    const s = st.rows[0];
    if (!s || s.paused) return null;
    const w = await c.query<{ u: boolean; n: boolean }>(
      `SELECT EXISTS (SELECT 1 FROM items WHERE status = 'QUEUED' AND urgent = true)  AS u,
              EXISTS (SELECT 1 FROM items WHERE status = 'QUEUED' AND urgent = false) AS n`);
    let group = chooseGroup(w.rows[0].u ? 1 : 0, w.rows[0].n ? 1 : 0, s.urgent_streak);
    if (!group) return null;
    let it = await selectQueued(c, group === 'urgent');
    if (!it) {
      // แถวของกลุ่มนั้นถูกล็อกอยู่ (SKIP LOCKED) → ลองอีกกลุ่ม
      group = group === 'urgent' ? 'normal' : 'urgent';
      it = await selectQueued(c, group === 'urgent');
      if (!it) return null;
    }
    const seq = Number(s.last_seq) + 1;
    const streak = nextUrgentStreak(Number(s.urgent_streak), group);
    await c.query(`UPDATE items SET status = 'PROCESSING', seq = $2, picked_at = now() WHERE id = $1`, [it.id, seq]);
    await c.query('UPDATE dispatcher_state SET last_seq = $1, urgent_streak = $2 WHERE id = 1', [seq, streak]);
    return { id: Number(it.id), seq, urgent: group === 'urgent', message: it.message, attempts: Number(it.attempts), group };
  });
}

async function selectQueued(c: PoolClient, urgent: boolean) {
  const r = await c.query<{ id: string; message: string; attempts: number }>(
    `SELECT id, message, attempts FROM items WHERE status = 'QUEUED' AND urgent = $1
      ORDER BY submitted_at, id LIMIT 1 FOR UPDATE SKIP LOCKED`, [urgent]);
  return r.rows[0] ?? null;
}

/* ------------------------------------------------------------------ */
/* ส่ง 1 ครั้ง · อ่านสตรีม (DESIGN 5)                                     */
/* ------------------------------------------------------------------ */

export interface AttemptResult {
  ok: boolean;
  httpStatus: number | null;
  upstream: string | null;
  requestId: string | null;
  rawText: string;
  tokens: TokenSpan[];
  reply: string;
  completionTokens: number | null;
  ttftMs: number | null;
  error?: string;
  /** สำหรับ upstream_stats */
  outcome: 'answered' | 'transport-fail' | 'http-error' | 'none';
}

export interface AttemptHooks {
  onReply?: (delta: string, text: string, ttftMs: number | null) => void;
  signal?: AbortSignal;
}

/** POST /v1/chat/completions แบบสตรีม 1 ครั้ง · ไม่ throw */
export async function sendAttempt(message: string, attempt: number, hooks: AttemptHooks = {}): Promise<AttemptResult> {
  const res: AttemptResult = {
    ok: false, httpStatus: null, upstream: null, requestId: null, rawText: '', tokens: [],
    reply: '', completionTokens: null, ttftMs: null, outcome: 'none',
  };
  const ac = new AbortController();
  let timedOut = false;
  const timer = setTimeout(() => { timedOut = true; ac.abort(); }, ATTEMPT_TIMEOUT_MS);
  const onOuterAbort = () => ac.abort();
  hooks.signal?.addEventListener('abort', onOuterAbort);
  const t0 = Date.now();
  try {
    const r = await fetch(`${baseUrl()}/v1/chat/completions`, {
      method: 'POST',
      signal: ac.signal,
      headers: {
        'Content-Type': 'application/json',
        Accept: 'text/event-stream',
        Authorization: `Bearer ${apiKey()}`,
        'X-Attempt': String(attempt),
      },
      body: JSON.stringify({
        model: modelName(), stream: true, stream_options: { include_usage: true },
        temperature: 0, max_tokens: 256, logprobs: true, top_logprobs: 1,
        messages: [{ role: 'system', content: systemPrompt() }, { role: 'user', content: message }],
      }),
    });
    res.httpStatus = r.status;
    res.upstream = r.headers.get('x-upstream');
    res.requestId = r.headers.get('x-request-id');
    if (r.status !== 200 || !r.body) {
      await r.body?.cancel().catch(() => {});
      res.error = `HTTP ${r.status}`;
      // 502/504 = NGINX ต่อ upstream ไม่ได้ · ที่อื่น upstream ตอบมาเอง
      res.outcome = r.status === 502 || r.status === 504 ? 'transport-fail' : 'http-error';
      return res;
    }

    const parser = new ReplyStreamParser('reply');
    const decoder = new TextDecoder();
    let buf = '';
    let gotDone = false;
    const reader = r.body.getReader();
    const handleData = (data: string) => {
      if (data === '[DONE]') { gotDone = true; return; }
      let j: any;
      try { j = JSON.parse(data); } catch { return; }
      if (j?.usage && typeof j.usage.completion_tokens === 'number') res.completionTokens = j.usage.completion_tokens;
      const ch = Array.isArray(j?.choices) ? j.choices[0] : undefined;
      const content: string = typeof ch?.delta?.content === 'string' ? ch.delta.content : '';
      if (!content) return;
      if (res.ttftMs === null) res.ttftMs = Date.now() - t0;
      const base = res.rawText.length;
      res.rawText += content;
      // ตำแหน่ง token ภายใน chunk นี้ (ถ้าความยาวรวมไม่ตรง ให้ token ทุกตัวครอบทั้ง chunk)
      const lp: any[] = Array.isArray(ch?.logprobs?.content) ? ch.logprobs.content : [];
      const totalLen = lp.reduce((a, t) => a + (typeof t?.token === 'string' ? t.token.length : 0), 0);
      let off = base;
      for (const t of lp) {
        const logprob = Number(t?.logprob);
        if (!Number.isFinite(logprob)) continue;
        if (totalLen === content.length) {
          const len = typeof t?.token === 'string' ? t.token.length : 0;
          res.tokens.push({ start: off, end: off + len, logprob });
          off += len;
        } else {
          res.tokens.push({ start: base, end: base + content.length, logprob });
        }
      }
      const delta = parser.push(content);
      if (delta) {
        res.reply = parser.value;
        hooks.onReply?.(delta, parser.value, res.ttftMs);
      }
    };
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += decoder.decode(value, { stream: true });
      let idx: number;
      while ((idx = buf.search(/\r?\n/)) >= 0) {
        const line = buf.slice(0, idx);
        buf = buf.slice(idx + (buf[idx] === '\r' ? 2 : 1));
        if (line.startsWith('data:')) handleData(line.slice(5).trim());
      }
      if (gotDone) { await reader.cancel().catch(() => {}); break; }
    }
    buf += decoder.decode();
    if (!gotDone && buf.startsWith('data:')) handleData(buf.slice(5).trim());
    if (!gotDone) {
      res.error = 'สตรีมขาดก่อน [DONE]';
      res.outcome = 'transport-fail';
      return res;
    }
    res.outcome = 'answered';
    res.ok = true;
    return res;
  } catch (e) {
    res.error = timedOut ? `เกิน ${ATTEMPT_TIMEOUT_MS / 1000} วินาที` : `เชื่อมต่อไม่ได้: ${(e as Error).name}`;
    // เชื่อมต่อ NGINX ไม่ได้เลย (ยังไม่มี header) ไม่ใช่ความผิดของ upstream ตัวใด
    res.outcome = res.httpStatus === null ? 'none' : 'transport-fail';
    return res;
  } finally {
    clearTimeout(timer);
    hooks.signal?.removeEventListener('abort', onOuterAbort);
  }
}

/** แปลง raw.text เป็นผล · JSON แปลงไม่ได้ → null (นับเป็นไม่สำเร็จ) */
export function parseAnswer(rawText: string, tokens: readonly TokenSpan[]) {
  let j: any;
  try { j = JSON.parse(rawText.trim()); } catch { return null; }
  if (!j || typeof j !== 'object' || Array.isArray(j)) return null;
  // PROBLEM หัวข้อ 4: เก็บค่าที่แปลงแล้ว (ตัวพิมพ์ใหญ่ ตัดช่องว่างหัวท้าย) · ค่านอก 11 หมวดเก็บตามจริงหลังแปลง
  const category = normalizeCategory(j.category);
  const intent = typeof j.intent === 'string' ? j.intent : null;
  const reply = typeof j.reply === 'string' ? j.reply : '';
  const conf_pct = confPctFromTokens(rawText, tokens);
  return { category, intent, conf_pct, reply_len: replyLength(reply), reply };
}

/* ------------------------------------------------------------------ */
/* G5 · ประมวลผล 1 รายการ (DESIGN 6.4)                                   */
/* ------------------------------------------------------------------ */

const inflight = new Map<number, AbortController>();

/** ส่งจนสำเร็จหรือครบ 3 ครั้ง · attempts ที่ทำไปแล้ว (กรณีกู้หลังเปิดใหม่) นับรวม */
export async function processItem(item: { id: number; message: string; attempts: number }): Promise<string | null> {
  const ac = new AbortController();
  inflight.set(item.id, ac);
  try {
    let attempts = item.attempts;
    let lastErr = 'ไม่ได้ส่ง';
    while (attempts < MAX_ATTEMPTS) {
      if (ac.signal.aborted) return null;
      // attempts + 1 บันทึกก่อนส่ง · รายการหายไป (reset) → เลิก
      const up = await q<{ attempts: number }>(
        `UPDATE items SET attempts = attempts + 1, draft = '', ttft_ms = NULL
          WHERE id = $1 AND status = 'PROCESSING' RETURNING attempts`, [item.id]);
      if (!up[0]) return null;
      attempts = Number(up[0].attempts);
      if (attempts > 1) emitItem({ type: 'reset', id: item.id });

      let lastSave = 0;
      let saving: Promise<unknown> | null = null;
      let pendingText: string | null = null;
      let ttft: number | null = null;
      const saveDraft = (force = false) => {
        if (pendingText === null || saving) return;
        if (!force && Date.now() - lastSave < DRAFT_SAVE_MS) return;
        const text = pendingText; pendingText = null; lastSave = Date.now();
        saving = q(`UPDATE items SET draft = $2, ttft_ms = $3 WHERE id = $1 AND status = 'PROCESSING' AND attempts = $4`,
          [item.id, text, ttft, attempts]).catch(() => {}).finally(() => { saving = null; });
      };
      const flushTimer = setInterval(() => saveDraft(), DRAFT_SAVE_MS);

      const r = await sendAttempt(item.message, attempts, {
        signal: ac.signal,
        onReply: (delta, text, ttftMs) => {
          ttft = ttftMs;
          emitItem({ type: 'draft', id: item.id, delta, text, ttft_ms: ttftMs });
          pendingText = text;
          saveDraft();
        },
      });
      clearInterval(flushTimer);
      if (saving) await saving;

      await recordUpstream(r.upstream, r.outcome === 'none' ? 'http-error' : r.outcome).catch((e) =>
        console.error('[dispatcher] upstream_stats:', (e as Error).message));

      const ans = r.ok ? parseAnswer(r.rawText, r.tokens) : null;
      if (ans) {
        const status = computeStatus({
          category: ans.category, conf_pct: ans.conf_pct, reply_len: ans.reply_len,
          length: messageLength(item.message, aiMode()),
        });
        const raw = {
          text: r.rawText, category: ans.category, intent: ans.intent, conf_pct: ans.conf_pct,
          reply_len: ans.reply_len, completion_tokens: r.completionTokens, http_status: r.httpStatus,
        };
        const done = await q(
          `UPDATE items SET status = $2, original_status = COALESCE(original_status, $2), draft = $3, ttft_ms = $4,
                  upstream = $5, request_id = $6, raw = $7::jsonb, answer = $8::jsonb, error = NULL, finished_at = now()
            WHERE id = $1 AND status = 'PROCESSING' RETURNING id`,
          [item.id, status, ans.reply, r.ttftMs, r.upstream, r.requestId, JSON.stringify(raw), JSON.stringify(ans)]);
        if (done[0]) emitItem({ type: 'done', id: item.id, status });
        return status;
      }

      lastErr = r.ok ? 'JSON แปลงไม่ได้' : (r.error ?? 'ไม่สำเร็จ');
      await q(`UPDATE items SET upstream = COALESCE($2, upstream), request_id = COALESCE($3, request_id), error = $4
                WHERE id = $1 AND status = 'PROCESSING'`, [item.id, r.upstream, r.requestId, `ครั้งที่ ${attempts}: ${lastErr}`]);
      if (attempts < MAX_ATTEMPTS) await sleep(RETRY_DELAY_MS);
    }
    return await markError(item.id, lastErr, attempts);
  } finally {
    inflight.delete(item.id);
  }
}

async function markError(id: number, why: string, attempts: number): Promise<string | null> {
  const r = await q(
    `UPDATE items SET status = 'ERROR', original_status = COALESCE(original_status, 'ERROR'), draft = '',
            error = $2, finished_at = now()
      WHERE id = $1 AND status = 'PROCESSING' RETURNING id`, [id, `ส่งครบ ${attempts} ครั้งไม่สำเร็จ: ${why}`]);
  if (!r[0]) return null;
  emitItem({ type: 'done', id, status: 'ERROR' });
  return 'ERROR';
}

/* ------------------------------------------------------------------ */
/* ตอนเปิดใหม่ (DESIGN 6.4)                                              */
/* ------------------------------------------------------------------ */

/** PROCESSING ที่ครบ 3 ครั้ง → ERROR · ที่เหลือคืนรายการให้ส่งต่อ (seq เดิม) */
export async function recoverProcessing(): Promise<{ id: number; message: string; attempts: number }[]> {
  const errs = await q<{ id: string }>(
    `UPDATE items SET status = 'ERROR', original_status = COALESCE(original_status, 'ERROR'), draft = '',
            error = COALESCE(error, '') || ' · process ถูกปิดกลางคันหลังส่งครบ 3 ครั้ง', finished_at = now()
      WHERE status = 'PROCESSING' AND attempts >= $1 RETURNING id`, [MAX_ATTEMPTS]);
  for (const e of errs) emitItem({ type: 'done', id: Number(e.id), status: 'ERROR' });
  const rows = await q<{ id: string; message: string; attempts: number }>(
    `SELECT id, message, attempts FROM items WHERE status = 'PROCESSING' AND attempts < $1 ORDER BY seq NULLS LAST, id`,
    [MAX_ATTEMPTS]);
  return rows.map((r) => ({ id: Number(r.id), message: r.message, attempts: Number(r.attempts) }));
}

/* ------------------------------------------------------------------ */
/* ตัวส่ง 16 ตัว · pause / resume / reset                                */
/* ------------------------------------------------------------------ */

interface DispatcherRuntime {
  running: boolean;
  workers: Promise<void>[];
  recovered: { id: number; message: string; attempts: number }[];
  waiters: Set<() => void>;
  offControl: (() => void) | null;
  generation: number;
}

const g = globalThis as unknown as { __triageDispatcher?: DispatcherRuntime };

function rt(): DispatcherRuntime {
  return (g.__triageDispatcher ??= {
    running: false, workers: [], recovered: [], waiters: new Set(), offControl: null, generation: 0,
  });
}

/** ปลุกตัวส่งที่รออยู่ทั้งหมด */
export function wake(): void {
  const r = rt();
  const ws = [...r.waiters];
  r.waiters.clear();
  for (const w of ws) w();
}

function waitForWork(ms: number): Promise<void> {
  const r = rt();
  return new Promise((resolve) => {
    let done = false;
    const fin = () => { if (!done) { done = true; clearTimeout(t); r.waiters.delete(fin); resolve(); } };
    const t = setTimeout(fin, ms);
    r.waiters.add(fin);
  });
}

async function workerLoop(n: number, gen: number): Promise<void> {
  const r = rt();
  while (r.running && r.generation === gen) {
    try {
      const rec = r.recovered.shift();
      if (rec) { await processItem(rec); continue; }
      const it = await pickNext();
      if (!it) { await waitForWork(IDLE_POLL_MS); continue; }
      wake(); // อาจมีงานเหลือให้ตัวส่งอื่น
      await processItem(it);
    } catch (e) {
      console.error(`[dispatcher] worker ${n}:`, (e as Error).message);
      await sleep(ERROR_BACKOFF_MS);
    }
  }
}

/** เริ่ม Dispatcher (เรียกซ้ำได้ ทำงานครั้งเดียวต่อ process) */
export async function startDispatcher(): Promise<void> {
  const r = rt();
  if (r.running) return;
  r.running = true;
  const gen = ++r.generation;
  try {
    await ready();
    r.recovered = await recoverProcessing();
  } catch (e) {
    console.error('[dispatcher] กู้รายการ PROCESSING ไม่สำเร็จ:', (e as Error).message);
  }
  if (!r.offControl) {
    r.offControl = onControl((ev) => {
      if (ev.type === 'reset') {
        // รายการถูกล้างแล้ว → ยกเลิกคำขอที่ค้าง ตัวส่งจะเลิกเองเมื่อ UPDATE ไม่เจอแถว
        for (const ac of inflight.values()) ac.abort();
        rt().recovered = [];
      }
      if (ev.type !== 'paused') wake();
    });
  }
  getBus(); // สร้าง bus ใน globalThis ไว้ก่อน
  r.workers = Array.from({ length: DISPATCH_CONCURRENCY }, (_, i) => workerLoop(i + 1, gen));
  console.log(`[dispatcher] เริ่มแล้ว ${DISPATCH_CONCURRENCY} ตัวส่ง · กู้ ${r.recovered.length} รายการ · AI ${baseUrl()}`);
}

/** หยุดตัวส่ง (ใช้ในการทดสอบ/ปิด process) · รอรายการที่กำลังส่งจนจบ */
export async function stopDispatcher(): Promise<void> {
  const r = rt();
  if (!r.running) return;
  r.running = false;
  wake();
  await Promise.allSettled(r.workers);
  r.workers = [];
  r.offControl?.();
  r.offControl = null;
}

/** paused = true → ไม่หยิบรายการใหม่ รายการที่กำลังส่งทำจนจบ */
export async function setPaused(paused: boolean): Promise<void> {
  await q(`INSERT INTO dispatcher_state (id, paused) VALUES (1, $1)
           ON CONFLICT (id) DO UPDATE SET paused = EXCLUDED.paused`, [paused]);
  if (!paused) wake();
}
export const pauseDispatcher = () => setPaused(true);
export const resumeDispatcher = () => setPaused(false);

/** ตั้ง Dispatcher เป็นทำงาน · seq กลับเป็น 0 · ล้างตัวนับ upstream (ไม่ลบรายการ) */
export async function resetDispatcher(): Promise<void> {
  await tx(async (c) => {
    await c.query('SELECT 1 FROM dispatcher_state WHERE id = 1 FOR UPDATE');
    await c.query('DELETE FROM upstream_stats');
    await c.query(`INSERT INTO dispatcher_state (id, paused, last_seq, urgent_streak) VALUES (1, false, 0, 0)
                   ON CONFLICT (id) DO UPDATE SET paused = false, last_seq = 0, urgent_streak = 0`);
  });
  wake();
}

export async function dispatcherStatus() {
  const s = await q<{ paused: boolean; last_seq: number; urgent_streak: number }>(
    'SELECT paused, last_seq, urgent_streak FROM dispatcher_state WHERE id = 1');
  return { running: rt().running, inflight: inflight.size, concurrency: DISPATCH_CONCURRENCY, ...(s[0] ?? {}) };
}
