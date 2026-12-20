// รายงานรายวัน (G9 · G10 · G11) และสถานะระบบ (/telemetry)
// หน้า /report กับ CSV เรียก loadDailyReport() ตัวเดียวกัน ตัวเลขจึงตรงกันเสมอ
import {
  bangkokDate, bangkokDayRange, buildDailyReport, countStatuses, isValidDateString,
  type ReportRow, type StatusCounts,
} from '../rules';
import { pendingCount, q } from './db';

/** วันที่ที่ขอ หรือวันนี้ตามเวลา Asia/Bangkok · รูปแบบผิด → null */
export function reportDate(raw: string | null | undefined): string | null {
  if (raw === null || raw === undefined || raw === '') return bangkokDate(new Date());
  return isValidDateString(raw) ? raw : null;
}

/** นับสถานะปัจจุบัน (หลังแก้ผล) ของรายการที่ส่งในวันนั้นตามเวลา Asia/Bangkok แยกหน่วยงาน */
export async function loadDailyReport(date: string): Promise<ReportRow[]> {
  const { start, end } = bangkokDayRange(date);
  const rows = await q<{ unit: string; status: string; n: number }>(
    `SELECT unit, status, count(*)::int AS n FROM items
      WHERE submitted_at >= $1 AND submitted_at < $2
      GROUP BY unit, status`, [start, end]);
  const byUnit: Record<string, StatusCounts> = {};
  for (const r of rows) {
    const one = countStatuses([r.status]); // การจับคู่สถานะ → ช่อง มาจาก rules.ts
    const acc = (byUnit[r.unit] ??= { ok: 0, warn: 0, alert: 0, invalid: 0, error: 0 });
    for (const k of Object.keys(acc) as (keyof StatusCounts)[]) acc[k] += one[k] * r.n;
  }
  return buildDailyReport(date, byUnit);
}

/* ------------------------------------------------------------------ */
/* /telemetry (DESIGN 6.5) · ไม่มีข้อความลูกค้า                          */
/* ------------------------------------------------------------------ */

/** ไม่มีคำตอบจาก upstream นี้ในช่วงนี้ ขณะที่ upstream อื่นมี → down */
const UPSTREAM_STALE_MS = 30_000;

export interface UpstreamRow {
  upstream: string;
  state: 'up' | 'down';
  count: number;
  last_ok_at: string | null;
  last_fail_at: string | null;
}

export interface Telemetry {
  pending: number;
  paused: boolean;
  last_seq: number;
  upstreams: UpstreamRow[];
  server_time: string;
}

export async function loadTelemetry(): Promise<Telemetry> {
  const [pending, st, ups, nowRow] = await Promise.all([
    pendingCount(),
    q<{ paused: boolean; last_seq: number }>('SELECT paused, last_seq FROM dispatcher_state WHERE id = 1'),
    q<{ upstream: string; answer_count: number; last_ok_at: Date | null; last_fail_at: Date | null }>(
      'SELECT upstream, answer_count, last_ok_at, last_fail_at FROM upstream_stats ORDER BY upstream'),
    q<{ now: Date }>('SELECT now() AS now'),
  ]);
  const now = nowRow[0].now.getTime();
  const recentOk = (u: (typeof ups)[number]) => !!u.last_ok_at && now - u.last_ok_at.getTime() <= UPSTREAM_STALE_MS;
  const upstreams = ups.map((u) => {
    const lastFailed = !!u.last_fail_at && (!u.last_ok_at || u.last_fail_at.getTime() > u.last_ok_at.getTime());
    const stale = !recentOk(u) && ups.some((o) => o !== u && recentOk(o));
    return {
      upstream: u.upstream,
      state: lastFailed || stale ? 'down' : 'up',
      count: Number(u.answer_count),
      last_ok_at: u.last_ok_at?.toISOString() ?? null,
      last_fail_at: u.last_fail_at?.toISOString() ?? null,
    } satisfies UpstreamRow;
  });
  return {
    pending,
    paused: !!st[0]?.paused,
    last_seq: Number(st[0]?.last_seq ?? 0),
    upstreams,
    server_time: new Date(now).toISOString(),
  };
}
