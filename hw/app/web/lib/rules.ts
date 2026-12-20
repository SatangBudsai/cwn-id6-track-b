// SupportTriage · กติกาธุรกิจทั้งหมด (R1–R4 · G1–G12) เป็นฟังก์ชันบริสุทธิ์
//
// - ไฟล์เดียวที่รู้จัก BUG_MODE (DESIGN 6.6): เปลี่ยนเฉพาะค่าคงที่ 3 ตัวของ R1 · R4 · G6
// - ทุกค่าทศนิยม/ร้อยละคิดด้วยจำนวนเต็ม (อัตรา 60.0 = 600 หน่วยของ 0.1)
// - นับตัวอักษรเป็น Unicode code point หลังตัดช่องว่างหัวท้าย
// - ไม่มี I/O ไม่อ่านเวลาเอง (ส่ง Date เข้ามา) · ใช้เฉพาะ syntax ที่ Node strip-types รันได้ตรง ๆ
//
// ทดสอบ: cd web && node --test lib/rules.test.ts

/* ------------------------------------------------------------------ */
/* ค่าคงที่                                                            */
/* ------------------------------------------------------------------ */

const BUG = process.env.BUG_MODE === '1' ? 1 : 0;

/** R1: หมวดเรื่องเงิน conf_pct >= 75 → ALERT (BUG-01: > 75) */
export const MONEY_ALERT_MIN = 75 + BUG;
/** R4: L < 5 → INVALID (BUG-02: L < 4) */
export const MIN_MESSAGE_LEN = 5 - BUG;
/** G6: ชุดปกติรับเมื่อ P + n <= 200 (BUG-03: P + n < 200) */
export const QUEUE_MAX = 200 - BUG;

/** R2: หมวดอื่น conf_pct < 60 → WARN */
export const CONF_OK_MIN = 60;
/** R3: reply_len < 20 → อย่างน้อย WARN */
export const REPLY_MIN_LEN = 20;

/** G1 */
export const BATCH_MIN = 1;
export const BATCH_MAX = 30;
/** G2 */
export const ITEM_MIN_LEN = 1;
export const ITEM_MAX_LEN = 500;
/** G3 */
export const URGENT_BATCH_MAX = 5;
/** G4: ด่วนติดกันได้ไม่เกิน 4 เมื่อมีปกติรอ */
export const URGENT_STREAK_MAX = 4;
/** G5: ส่งรวมไม่เกิน 3 ครั้ง · เกิน 60 วินาที = ไม่สำเร็จ · รอ 300 ms ก่อนส่งใหม่ */
export const MAX_ATTEMPTS = 3;
export const ATTEMPT_TIMEOUT_MS = 60_000;
export const RETRY_DELAY_MS = 300;
/** G6: ฐานของสูตร Retry-After (ไม่ขึ้นกับ BUG_MODE) */
export const QUEUE_CAPACITY = 200;
export const RETRY_AFTER_MIN_SEC = 60;
export const RETRY_AFTER_DRAIN_PER_MIN = 8;
/** G8 */
export const OVERRIDE_REASON_MIN_LEN = 10;
/** G10: อัตราปกติต่ำกว่า 60.0 (600 หน่วยของ 0.1) → แดง */
export const RED_BELOW_PERMILLE = 600;
/** G9: วันตาม Asia/Bangkok (UTC+7 ไม่มี DST) */
export const BANGKOK_OFFSET_MS = 7 * 60 * 60 * 1000;
export const DAY_MS = 24 * 60 * 60 * 1000;

/** 11 หมวด */
export const CATEGORIES = [
  'ACCOUNT', 'ORDER', 'REFUND', 'CONTACT', 'INVOICE', 'PAYMENT',
  'FEEDBACK', 'DELIVERY', 'SHIPPING', 'SUBSCRIPTION', 'CANCEL',
] as const;
export type Category = (typeof CATEGORIES)[number];
/** หมวดเรื่องเงิน (R1) */
export const MONEY_CATEGORIES: readonly Category[] = ['CANCEL', 'REFUND', 'PAYMENT'];

export const UNITS = ['U1', 'U2'] as const;
export type Unit = (typeof UNITS)[number];

export const FINAL_STATUSES = ['OK', 'WARN', 'ALERT', 'INVALID', 'ERROR'] as const;
export const ITEM_STATUSES = ['QUEUED', 'PROCESSING', ...FINAL_STATUSES] as const;
export type ItemStatus = (typeof ITEM_STATUSES)[number];
/** สถานะที่ได้จาก R1–R4 */
export type RuleStatus = 'OK' | 'WARN' | 'ALERT' | 'INVALID';
/** สถานะที่ผู้ตรวจทานเลือกได้ (FR-08) */
export const OVERRIDE_STATUSES: readonly RuleStatus[] = ['OK', 'WARN', 'ALERT', 'INVALID'];
/** G7: ลำดับความสำคัญ INVALID > ALERT > WARN > OK */
export const STATUS_PRIORITY: Readonly<Record<RuleStatus, number>> = {
  OK: 0, WARN: 1, ALERT: 2, INVALID: 3,
};

export type AiMode = 'mock' | 'gpu';

/* ------------------------------------------------------------------ */
/* การนับตัวอักษรและส่วนนำของโหมดจำลอง (DESIGN 6.7)                     */
/* ------------------------------------------------------------------ */

/** จำนวน Unicode code point หลังตัดช่องว่างหัวท้าย */
export function charCount(s: string): number {
  return [...s.trim()].length;
}

const MOCK_PREFIX_RE = /^\s*\[\[[^\[\]\n]*\]\][ \t]*/;
const MOCK_DIRECTIVE_RE = /^\s*\[\[([^:\[\]\n]*):(\d+):(\d+)\]\]/;

/** ตัดส่วนนำ `[[…]]` และช่องว่างที่ตามมา (ใช้เฉพาะโหมดจำลอง) */
export function stripMockPrefix(message: string): string {
  return message.replace(MOCK_PREFIX_RE, '');
}

/**
 * L ของ R4 และความยาวของ G2: โหมดจำลองตัดส่วนนำก่อน · โหมด GPU ไม่ตัด
 */
export function messageLength(message: string, mode: AiMode = 'mock'): number {
  return charCount(mode === 'mock' ? stripMockPrefix(message) : message);
}

export interface MockDirective {
  category: string;
  conf_pct: number;
  reply_len: number;
}

/** อ่าน `[[CAT:conf:len]]` · ไม่มีส่วนนำ = ORDER · 90 · 120 (เหมือน mock-ai) */
export function parseMockDirective(message: string): MockDirective {
  const m = MOCK_DIRECTIVE_RE.exec(message);
  if (!m) return { category: 'ORDER', conf_pct: 90, reply_len: 120 };
  return { category: m[1], conf_pct: Number(m[2]), reply_len: Number(m[3]) };
}

/* ------------------------------------------------------------------ */
/* R1–R4 · G7                                                          */
/* ------------------------------------------------------------------ */

export function isCategory(c: unknown): c is Category {
  return typeof c === 'string' && (CATEGORIES as readonly string[]).includes(c);
}

/**
 * PROBLEM หัวข้อ 4 (schema ของ answer): category = ค่าที่โมเดลตอบ "ตัวพิมพ์ใหญ่ ตัดช่องว่างหัวท้าย"
 * ต้องแปลงก่อนตัดสิน R1–R4 (TC-R4-5: ' refund ' → REFUND) · ไม่ใช่ string → null · ค่านอก 11 หมวดคงไว้ (เข้า R4)
 */
export function normalizeCategory(c: unknown): string | null {
  return typeof c === 'string' ? c.trim().toUpperCase() : null;
}

export function isMoneyCategory(c: unknown): boolean {
  return isCategory(c) && MONEY_CATEGORIES.includes(c);
}

/** G7: สถานะที่สำคัญที่สุด */
export function worstStatus(...statuses: RuleStatus[]): RuleStatus {
  let worst: RuleStatus = 'OK';
  for (const s of statuses) if (STATUS_PRIORITY[s] > STATUS_PRIORITY[worst]) worst = s;
  return worst;
}

export interface StatusInput {
  /** ค่าของช่อง category จากโมเดล (อาจไม่อยู่ใน 11 หมวด หรือไม่มี) · ตัดช่องว่างหัวท้ายและแปลงเป็นตัวพิมพ์ใหญ่ก่อนตัดสิน */
  category: string | null | undefined;
  /** จำนวนเต็ม 0–100 จาก logprobs (confPctFromLogprob) */
  conf_pct: number;
  /** จำนวนตัวอักษรของคำตอบร่าง */
  reply_len: number;
  /** L = messageLength(message, mode) */
  length: number;
}

/** สถานะของแต่ละกติกา (ใช้แสดง/ดีบัก) และผลรวมตาม G7 */
export function evaluateRules(input: StatusInput): { status: RuleStatus; hits: Partial<Record<'R1' | 'R2' | 'R3' | 'R4', RuleStatus>> } {
  const hits: Partial<Record<'R1' | 'R2' | 'R3' | 'R4', RuleStatus>> = {};
  const { conf_pct, reply_len, length } = input;
  const category = normalizeCategory(input.category);

  // R4
  if (length < MIN_MESSAGE_LEN || !isCategory(category)) hits.R4 = 'INVALID';

  if (isCategory(category)) {
    if (isMoneyCategory(category)) {
      // R1
      hits.R1 = conf_pct >= MONEY_ALERT_MIN ? 'ALERT' : 'WARN';
    } else {
      // R2
      hits.R2 = conf_pct >= CONF_OK_MIN ? 'OK' : 'WARN';
    }
  }
  // R3
  if (reply_len < REPLY_MIN_LEN) hits.R3 = 'WARN';

  return { status: worstStatus(...(Object.values(hits) as RuleStatus[])), hits };
}

/** FR-05: แปลง category · conf_pct · reply_len · L เป็นสถานะ (R1–R4 + G7) */
export function computeStatus(input: StatusInput): RuleStatus {
  return evaluateRules(input).status;
}

/** conf_pct = ⌊exp(ผลรวม logprob ของ token ในค่า category) × 100⌋ (DESIGN 5.2) */
export function confPctFromLogprob(sumLogprob: number): number {
  if (!Number.isFinite(sumLogprob)) return 0;
  const v = Math.floor(Math.exp(Math.min(0, sumLogprob)) * 100 + 1e-9);
  return Math.max(0, Math.min(100, v));
}

/** reply_len = จำนวน code point ของคำตอบร่างหลังตัดช่องว่างหัวท้าย */
export function replyLength(reply: string | null | undefined): number {
  return charCount(reply ?? '');
}

/* ------------------------------------------------------------------ */
/* G1 · G2 · G3 · การตรวจชุดก่อนบันทึก                                  */
/* ------------------------------------------------------------------ */

/**
 * แยกบรรทัด: \r\n → \n แล้วแยกด้วย \n · ทุกบรรทัดรวมบรรทัดสุดท้ายนับเป็น 1 รายการ
 * textarea ว่าง (หรือมีแต่ช่องว่าง) = 0 รายการ
 */
export function splitBatchLines(text: string): string[] {
  const t = (text ?? '').replace(/\r\n?/g, '\n');
  if (t.trim() === '') return [];
  return t.split('\n');
}

export type BatchError = {
  ok: false;
  rule: 'G1' | 'G2' | 'G3';
  /** ลำดับบรรทัด (เริ่มที่ 1) ที่ผิด สำหรับ G2 */
  line?: number;
  message: string;
};
export type BatchOk = { ok: true; lines: string[] };

/** G1 ขนาดชุด 1–30 */
export function checkBatchSize(count: number): boolean {
  return count >= BATCH_MIN && count <= BATCH_MAX;
}

/** G2 ขนาดรายการ 1–500 */
export function checkItemLength(message: string, mode: AiMode = 'mock'): boolean {
  const n = messageLength(message, mode);
  return n >= ITEM_MIN_LEN && n <= ITEM_MAX_LEN;
}

/** G3 ชุดด่วนไม่เกิน 5 รายการ */
export function checkUrgentSize(count: number, urgent: boolean): boolean {
  return !urgent || count <= URGENT_BATCH_MAX;
}

/** FR-02: ตรวจ G1 → G2 → G3 ในหน่วยความจำ ผิดข้อใดปฏิเสธทั้งชุด */
export function validateBatch(text: string, urgent: boolean, mode: AiMode = 'mock'): BatchOk | BatchError {
  const lines = splitBatchLines(text);
  if (!checkBatchSize(lines.length)) {
    return {
      ok: false, rule: 'G1',
      message: lines.length === 0
        ? 'กรุณาใส่ข้อความอย่างน้อย 1 บรรทัด'
        : `ส่งได้ชุดละ ${BATCH_MIN}–${BATCH_MAX} ข้อความ (ชุดนี้มี ${lines.length})`,
    };
  }
  for (let i = 0; i < lines.length; i++) {
    if (!checkItemLength(lines[i], mode)) {
      const n = messageLength(lines[i], mode);
      return {
        ok: false, rule: 'G2', line: i + 1,
        message: n === 0
          ? `บรรทัดที่ ${i + 1} ว่าง ทั้งชุดถูกปฏิเสธ`
          : `บรรทัดที่ ${i + 1} ยาว ${n} ตัวอักษร เกิน ${ITEM_MAX_LEN} ทั้งชุดถูกปฏิเสธ`,
      };
    }
  }
  if (!checkUrgentSize(lines.length, urgent)) {
    return {
      ok: false, rule: 'G3',
      message: `ชุดด่วนส่งได้ไม่เกิน ${URGENT_BATCH_MAX} ข้อความ (ชุดนี้มี ${lines.length})`,
    };
  }
  return { ok: true, lines };
}

/* ------------------------------------------------------------------ */
/* G4 · ลำดับ 4 : 1                                                    */
/* ------------------------------------------------------------------ */

export type Group = 'urgent' | 'normal';

/**
 * เลือกกลุ่มที่จะหยิบ: ไม่มีด่วนรอ → ปกติ · ไม่มีปกติรอ → ด่วน ·
 * มีทั้งคู่ → urgent_streak < 4 ? ด่วน : ปกติ · ไม่มีอะไรรอ → null
 */
export function chooseGroup(urgentWaiting: number, normalWaiting: number, urgentStreak: number): Group | null {
  if (urgentWaiting <= 0 && normalWaiting <= 0) return null;
  if (urgentWaiting <= 0) return 'normal';
  if (normalWaiting <= 0) return 'urgent';
  return urgentStreak < URGENT_STREAK_MAX ? 'urgent' : 'normal';
}

/** หยิบด่วน → streak + 1 · หยิบปกติ → 0 */
export function nextUrgentStreak(urgentStreak: number, picked: Group): number {
  return picked === 'urgent' ? urgentStreak + 1 : 0;
}

/** จำลองลำดับการหยิบทั้งหมด (ใช้ทดสอบ G4) */
export function simulatePickOrder(urgent: number, normal: number, urgentStreak = 0): Group[] {
  const out: Group[] = [];
  let u = urgent, n = normal, s = urgentStreak;
  for (;;) {
    const g = chooseGroup(u, n, s);
    if (!g) return out;
    out.push(g);
    if (g === 'urgent') u--; else n--;
    s = nextUrgentStreak(s, g);
  }
}

/* ------------------------------------------------------------------ */
/* G5 · ลองซ้ำ                                                         */
/* ------------------------------------------------------------------ */

/** หลังครั้งที่ `attempts` (นับรวมครั้งนี้) ไม่สำเร็จ: ลองใหม่ หรือเป็น ERROR */
export function afterFailure(attempts: number): 'retry' | 'ERROR' {
  return attempts < MAX_ATTEMPTS ? 'retry' : 'ERROR';
}

/** ส่งครั้งถัดไปได้หรือไม่ (ใช้ตอนเปิด process ใหม่กับรายการ PROCESSING) */
export function canAttempt(attemptsSoFar: number): boolean {
  return attemptsSoFar < MAX_ATTEMPTS;
}

/* ------------------------------------------------------------------ */
/* G6 · เพดานคิว 200 และ Retry-After                                    */
/* ------------------------------------------------------------------ */

/** Retry-After = max(60, ⌈(P + n − 200) ÷ 8⌉ × 60) วินาที */
export function retryAfterSeconds(p: number, n: number): number {
  const over = p + n - QUEUE_CAPACITY;
  const minutes = Math.ceil(over / RETRY_AFTER_DRAIN_PER_MIN); // over เป็นจำนวนเต็ม
  return Math.max(RETRY_AFTER_MIN_SEC, minutes * 60);
}

export type QueueDecision =
  | { ok: true }
  | { ok: false; status: 429; retryAfter: number; retryMinutes: number; message: string };

/**
 * P = จำนวนรายการปกติที่ QUEUED + PROCESSING · ชุดปกติรับเมื่อ P + n <= 200 ·
 * ชุดด่วนไม่ถูกปฏิเสธด้วยกติกานี้
 */
export function checkQueueCapacity(p: number, n: number, urgent: boolean): QueueDecision {
  if (urgent) return { ok: true };
  if (p + n <= QUEUE_MAX) return { ok: true };
  const retryAfter = retryAfterSeconds(p, n);
  const retryMinutes = retryAfter / 60;
  return {
    ok: false, status: 429, retryAfter, retryMinutes,
    message: `คิวงานปกติเต็ม (ค้าง ${p} + ชุดนี้ ${n} เกิน ${QUEUE_CAPACITY}) กรุณาลองใหม่ในอีก ${retryMinutes} นาที`,
  };
}

/* ------------------------------------------------------------------ */
/* G8 · การแก้ผล                                                       */
/* ------------------------------------------------------------------ */

export function checkOverrideReason(reason: string | null | undefined): boolean {
  return charCount(reason ?? '') >= OVERRIDE_REASON_MIN_LEN;
}

export function isOverrideStatus(s: unknown): s is RuleStatus {
  return typeof s === 'string' && (OVERRIDE_STATUSES as readonly string[]).includes(s);
}

export type OverrideCheck = { ok: true; reason: string; toStatus: RuleStatus } | { ok: false; code: 403 | 422; message: string };

/** ผู้ตรวจทานเท่านั้น · สถานะปลายทาง OK/WARN/ALERT/INVALID · เหตุผล ≥ 10 ตัวอักษร */
export function validateOverride(role: Role | null | undefined, toStatus: unknown, reason: string | null | undefined): OverrideCheck {
  if (!can(role, 'override')) return { ok: false, code: 403, message: 'เฉพาะผู้ตรวจทานเท่านั้นที่แก้ผลได้' };
  if (!isOverrideStatus(toStatus)) return { ok: false, code: 422, message: 'สถานะต้องเป็น OK WARN ALERT หรือ INVALID' };
  if (!checkOverrideReason(reason)) {
    return { ok: false, code: 422, message: `เหตุผลต้องยาวอย่างน้อย ${OVERRIDE_REASON_MIN_LEN} ตัวอักษร` };
  }
  return { ok: true, reason: (reason ?? '').trim(), toStatus };
}

/* ------------------------------------------------------------------ */
/* G9 · G10 · อัตราปกติรายวัน (จำนวนเต็ม)                               */
/* ------------------------------------------------------------------ */

/**
 * อัตราปกติเป็นหน่วย 0.1% (0–1000) ปัดครึ่งขึ้น · ตัวหาร 0 → null (แสดง NA)
 * round(ok × 1000 ÷ d) = ⌊(2 × ok × 1000 + d) ÷ (2d)⌋
 */
export function okRatePermille(ok: number, warn: number, alert: number): number | null {
  const d = ok + warn + alert;
  if (d <= 0) return null;
  return Math.floor((2 * ok * 1000 + d) / (2 * d));
}

/** 600 → "60.0" · null → "NA" */
export function formatOkRate(permille: number | null): string {
  if (permille === null) return 'NA';
  return `${Math.floor(permille / 10)}.${permille % 10}`;
}

/** G10: ต่ำกว่า 60.0 → red · NA → none */
export function okRateAlert(permille: number | null): 'red' | 'none' {
  return permille !== null && permille < RED_BELOW_PERMILLE ? 'red' : 'none';
}

/* ------------------------------------------------------------------ */
/* วันตาม Asia/Bangkok                                                  */
/* ------------------------------------------------------------------ */

/** วันที่ (YYYY-MM-DD) ตามเวลา Asia/Bangkok ของเวลาที่ส่ง */
export function bangkokDate(t: Date | string | number): string {
  const ms = new Date(t).getTime();
  return new Date(ms + BANGKOK_OFFSET_MS).toISOString().slice(0, 10);
}

export function isValidDateString(s: unknown): s is string {
  if (typeof s !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(s)) return false;
  const d = new Date(`${s}T00:00:00Z`);
  return !Number.isNaN(d.getTime()) && d.toISOString().slice(0, 10) === s;
}

/** ช่วงเวลา [start, end) แบบ UTC ของวันที่ตามเวลา Asia/Bangkok (ใช้ใน SQL: submitted_at >= start AND < end) */
export function bangkokDayRange(date: string): { start: Date; end: Date } {
  if (!isValidDateString(date)) throw new Error(`invalid date: ${date}`);
  const start = Date.parse(`${date}T00:00:00Z`) - BANGKOK_OFFSET_MS;
  return { start: new Date(start), end: new Date(start + DAY_MS) };
}

/* ------------------------------------------------------------------ */
/* รายงานรายวันและ CSV (G9 · G10 · G11)                                 */
/* ------------------------------------------------------------------ */

export interface StatusCounts {
  ok: number; warn: number; alert: number; invalid: number; error: number;
}

export interface ReportRow extends StatusCounts {
  date: string;
  unit: string;
  /** OK + WARN + ALERT + INVALID + ERROR */
  total: number;
  /** "90.0" หรือ "NA" */
  ok_rate: string;
  ok_rate_permille: number | null;
  /** data-alert */
  alert_flag: 'red' | 'none';
}

/** นับสถานะปัจจุบัน (หลังแก้ผล) · ไม่นับรายการที่ยังไม่ได้สถานะสุดท้าย */
export function countStatuses(statuses: Iterable<string>): StatusCounts {
  const c: StatusCounts = { ok: 0, warn: 0, alert: 0, invalid: 0, error: 0 };
  for (const s of statuses) {
    switch (s) {
      case 'OK': c.ok++; break;
      case 'WARN': c.warn++; break;
      case 'ALERT': c.alert++; break;
      case 'INVALID': c.invalid++; break;
      case 'ERROR': c.error++; break;
      default: break;
    }
  }
  return c;
}

export function buildReportRow(date: string, unit: string, counts: Partial<StatusCounts>): ReportRow {
  const ok = counts.ok ?? 0, warn = counts.warn ?? 0, alert = counts.alert ?? 0;
  const invalid = counts.invalid ?? 0, error = counts.error ?? 0;
  const permille = okRatePermille(ok, warn, alert);
  return {
    date, unit, ok, warn, alert, invalid, error,
    total: ok + warn + alert + invalid + error,
    ok_rate: formatOkRate(permille),
    ok_rate_permille: permille,
    alert_flag: okRateAlert(permille),
  };
}

/** รายงานของวันเดียว: มี U1 U2 เสมอแม้ไม่มีรายการ */
export function buildDailyReport(date: string, countsByUnit: Partial<Record<string, Partial<StatusCounts>>>): ReportRow[] {
  return UNITS.map((u) => buildReportRow(date, u, countsByUnit[u] ?? {}));
}

export const CSV_COLUMNS = ['date', 'unit', 'total', 'ok', 'warn', 'alert', 'invalid', 'error', 'ok_rate'] as const;
export const CSV_HEADER = CSV_COLUMNS.join(',');

function csvCell(v: string | number): string {
  const s = String(v);
  return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

/** G11: คอลัมน์ date,unit,total,ok,warn,alert,invalid,error,ok_rate · ตัวเลขเดียวกับ report-row */
export function reportToCsv(rows: readonly ReportRow[]): string {
  const lines = [CSV_HEADER];
  for (const r of rows) lines.push(CSV_COLUMNS.map((k) => csvCell(r[k])).join(','));
  return lines.join('\n') + '\n';
}

/* ------------------------------------------------------------------ */
/* G12 · สิทธิ์ตามบทบาท                                                 */
/* ------------------------------------------------------------------ */

export type Role = 'submitter' | 'reviewer' | 'admin';
export const ROLES: readonly Role[] = ['submitter', 'reviewer', 'admin'];

export type Action =
  | 'submit'          // ส่งชุด (POST /api/submit)
  | 'resend'          // ส่งรายการ ERROR ใหม่
  | 'view_results'    // /results · /results/<id> · SSE
  | 'override'        // แก้ผล
  | 'view_report'     // /report · CSV
  | 'view_telemetry'; // /telemetry

/** ตารางสิทธิ์ G12 */
export const PERMISSIONS: Readonly<Record<Role, readonly Action[]>> = {
  submitter: ['submit', 'resend', 'view_results'],
  reviewer: ['view_results', 'override', 'view_report'],
  admin: ['view_telemetry'],
};

export function isRole(r: unknown): r is Role {
  return typeof r === 'string' && (ROLES as readonly string[]).includes(r);
}

export function can(role: Role | null | undefined, action: Action): boolean {
  return isRole(role) && PERMISSIONS[role].includes(action);
}

export interface Principal {
  role: Role;
  unit: string | null;
}

/**
 * ขอบเขตหน่วยงานที่เห็นได้ (ใช้ใน SQL: WHERE unit = $1)
 * - { all: true } ผู้ตรวจทาน
 * - { all: false, unit } ผู้ส่งงาน
 * - null ไม่มีสิทธิ์ดูผล
 */
export function resultsScope(user: Principal | null | undefined): { all: true } | { all: false; unit: string } | null {
  if (!user || !can(user.role, 'view_results')) return null;
  if (user.role === 'reviewer') return { all: true };
  if (!user.unit) return null;
  return { all: false, unit: user.unit };
}

/** ดูรายการ (หน้า · API · SSE) ของหน่วยงาน itemUnit ได้หรือไม่ */
export function canViewItem(user: Principal | null | undefined, itemUnit: string): boolean {
  const scope = resultsScope(user);
  if (!scope) return false;
  return scope.all || scope.unit === itemUnit;
}

/** ส่งรายการ ERROR ใหม่: ผู้ส่งงานของหน่วยงานเดียวกัน */
export function canResendItem(user: Principal | null | undefined, itemUnit: string, itemStatus: string): boolean {
  return !!user && can(user.role, 'resend') && !!user.unit && user.unit === itemUnit && itemStatus === 'ERROR';
}

/** หน้าแรกหลังล็อกอิน */
export const LANDING_PAGE: Readonly<Record<Role, string>> = {
  submitter: '/submit',
  reviewer: '/results',
  admin: '/telemetry',
};

/** หน้าที่ต้องใช้สิทธิ์ใด (null = ไม่ต้องล็อกอิน) */
export function pageAction(pathname: string): Action | null | 'unknown' {
  const p = pathname.replace(/\/+$/, '') || '/';
  if (p === '/login') return null;
  if (p === '/submit') return 'submit';
  if (p === '/results' || p.startsWith('/results/')) return 'view_results';
  if (p === '/report') return 'view_report';
  if (p === '/telemetry') return 'view_telemetry';
  return 'unknown';
}

/**
 * ตัดสินการเข้าหน้า: 'allow' หรือ 'login' (ถูกพากลับ /login)
 * หน้าอื่นที่ไม่อยู่ในตาราง (เช่น /) ล็อกอินแล้วผ่าน
 */
export function pageAccess(role: Role | null | undefined, pathname: string): 'allow' | 'login' {
  const a = pageAction(pathname);
  if (a === null) return 'allow';
  if (!isRole(role)) return 'login';
  if (a === 'unknown') return 'allow';
  return can(role, a) ? 'allow' : 'login';
}

/** API: 401 ยังไม่ล็อกอิน · 403 ไม่มีสิทธิ์ · 200 ผ่าน */
export function apiAccess(role: Role | null | undefined, action: Action): 200 | 401 | 403 {
  if (!isRole(role)) return 401;
  return can(role, action) ? 200 : 403;
}
