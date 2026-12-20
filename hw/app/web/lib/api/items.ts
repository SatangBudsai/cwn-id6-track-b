// งานฐานข้อมูลของ API: รับชุด (G3 · G6) · อ่านรายการตามสิทธิ์ (G12) · แก้ผล (G8)
import {
  checkQueueCapacity, normalizeCategory, OVERRIDE_STATUSES, resultsScope,
  type Principal, type RuleStatus,
} from '../rules';
import { emitControl } from '../bus';
import { pendingCount, q, QUEUE_LOCK_KEY, tx } from './db';

export type EnqueueResult =
  | { ok: true; batch_id: number; items: { id: number; item: number }[] }
  | { ok: false; status: 429; retryAfter: number; retryMinutes: number; message: string; pending: number };

/**
 * บันทึก batches 1 แถว + items n แถว (QUEUED) ใน transaction เดียว (DESIGN 6.1 · 6.2)
 * ล็อก pg_advisory_xact_lock แล้วนับ P · ชุดปกติที่ P + n เกินเพดาน → ROLLBACK และคืน 429
 * ผู้เรียกต้องตรวจ G1 G2 G3 ในหน่วยความจำก่อน
 */
export async function enqueueBatch(userId: number, unit: string, messages: string[], urgent: boolean): Promise<EnqueueResult> {
  const n = messages.length;
  const out = await tx<EnqueueResult>(async (c) => {
    await c.query('SELECT pg_advisory_xact_lock($1)', [QUEUE_LOCK_KEY]);
    const p = await pendingCount(c);
    const d = checkQueueCapacity(p, n, urgent);
    if (!d.ok) {
      return { ok: false, status: 429, retryAfter: d.retryAfter, retryMinutes: d.retryMinutes, message: d.message, pending: p };
    }
    const b = await c.query<{ id: string }>(
      'INSERT INTO batches (submitted_by, unit, urgent, item_count) VALUES ($1,$2,$3,$4) RETURNING id',
      [userId, unit, urgent, n]);
    const batchId = Number(b.rows[0].id);
    const names = messages.map((_, i) => String(i + 1));
    const ins = await c.query<{ id: string; item_name: string }>(
      `INSERT INTO items (batch_id, item_name, unit, urgent, message, status)
       SELECT $1, t.name, $2, $3, t.msg, 'QUEUED'
         FROM unnest($4::text[], $5::text[]) WITH ORDINALITY AS t(name, msg, ord)
        ORDER BY t.ord
       RETURNING id, item_name`,
      [batchId, unit, urgent, names, messages]);
    const items = ins.rows
      .map((r) => ({ id: Number(r.id), item: Number(r.item_name) }))
      .sort((a, b2) => a.item - b2.item);
    return { ok: true, batch_id: batchId, items };
  });
  if (out.ok) emitControl({ type: 'enqueued', count: n, urgent });
  return out;
}

/* ------------------------------------------------------------------ */
/* อ่านรายการ                                                           */
/* ------------------------------------------------------------------ */

const ITEM_COLUMNS = `
  i.id, i.batch_id, i.item_name, i.unit, i.urgent, i.message, i.status, i.original_status,
  i.seq, i.attempts, i.upstream, i.request_id, i.ttft_ms, i.error,
  i.submitted_at, i.picked_at, i.finished_at,
  COALESCE(i.answer->>'category', i.raw->>'category')  AS category,
  COALESCE(i.answer->>'intent',   i.raw->>'intent')    AS intent,
  COALESCE(i.answer->>'conf_pct', i.raw->>'conf_pct')  AS conf_pct,
  COALESCE(i.answer->>'reply_len', i.raw->>'reply_len') AS reply_len,
  lo.from_status AS override_from, lo.to_status AS override_to, lo.reason AS override_reason,
  lo.created_at AS overridden_at, lo.username AS overridden_by`;

const LAST_OVERRIDE = `
  LEFT JOIN LATERAL (
    SELECT o.from_status, o.to_status, o.reason, o.created_at, u.username
      FROM overrides o JOIN users u ON u.id = o.reviewer_id
     WHERE o.item_id = i.id
     ORDER BY o.created_at DESC, o.id DESC LIMIT 1
  ) lo ON true`;

const intOrNull = (v: unknown) => (v === null || v === undefined || v === '' || !Number.isFinite(Number(v)) ? null : Math.trunc(Number(v)));
const iso = (v: unknown) => (v instanceof Date ? v.toISOString() : v ?? null);

export interface ItemRow {
  id: number; batch_id: number; item: number; unit: string; urgent: boolean; message: string;
  status: string; original_status: string | null; seq: number | null; attempts: number;
  upstream: string | null; request_id: string | null; ttft_ms: number | null; error: string | null;
  category: string | null; intent: string | null; conf_pct: number | null; reply_len: number | null;
  submitted_at: string; picked_at: string | null; finished_at: string | null;
  override: null | { from_status: string; to_status: string; reason: string; by: string; at: string };
}

function mapItem(r: any): ItemRow {
  return {
    id: Number(r.id), batch_id: Number(r.batch_id), item: intOrNull(r.item_name) ?? 0,
    unit: r.unit, urgent: !!r.urgent, message: r.message,
    status: r.status, original_status: r.original_status ?? null,
    seq: intOrNull(r.seq), attempts: Number(r.attempts ?? 0),
    upstream: r.upstream ?? null, request_id: r.request_id ?? null,
    ttft_ms: intOrNull(r.ttft_ms), error: r.error ?? null,
    category: normalizeCategory(r.category), intent: r.intent ?? null,
    conf_pct: intOrNull(r.conf_pct), reply_len: intOrNull(r.reply_len),
    submitted_at: iso(r.submitted_at) as string, picked_at: iso(r.picked_at) as string | null,
    finished_at: iso(r.finished_at) as string | null,
    override: r.override_to
      ? { from_status: r.override_from, to_status: r.override_to, reason: r.override_reason, by: r.overridden_by, at: iso(r.overridden_at) as string }
      : null,
  };
}

const LIST_LIMIT = 5000;

/**
 * รายการที่ผู้ใช้มีสิทธิ์เห็น รายการใหม่อยู่บน · ตรวจสิทธิ์ใน SQL (WHERE i.unit = $1) ตาม G12
 * null = ไม่มีสิทธิ์ดูผล
 */
export async function listItems(user: Principal): Promise<ItemRow[] | null> {
  const scope = resultsScope(user);
  if (!scope) return null;
  const rows = scope.all
    ? await q(`SELECT ${ITEM_COLUMNS} FROM items i ${LAST_OVERRIDE} ORDER BY i.id DESC LIMIT ${LIST_LIMIT}`)
    : await q(`SELECT ${ITEM_COLUMNS} FROM items i ${LAST_OVERRIDE} WHERE i.unit = $1 ORDER BY i.id DESC LIMIT ${LIST_LIMIT}`, [scope.unit]);
  return rows.map(mapItem);
}

/** อ่านรายการเดียวโดยไม่กรองสิทธิ์ (ผู้เรียกต้องตรวจ canViewItem เอง) */
export async function getItemRaw(id: number): Promise<(ItemRow & { draft: string }) | null> {
  const rows = await q(`SELECT ${ITEM_COLUMNS}, i.draft FROM items i ${LAST_OVERRIDE} WHERE i.id = $1`, [id]);
  if (!rows[0]) return null;
  return { ...mapItem(rows[0]), draft: rows[0].draft ?? '' };
}

/** ประวัติการแก้ผลทั้งหมดของรายการ (เก่า → ใหม่) */
export async function listOverrides(id: number) {
  const rows = await q(
    `SELECT o.id, o.from_status, o.to_status, o.reason, o.created_at, u.username
       FROM overrides o JOIN users u ON u.id = o.reviewer_id
      WHERE o.item_id = $1 ORDER BY o.created_at, o.id`, [id]);
  return rows.map((r: any) => ({
    id: Number(r.id), from_status: r.from_status, to_status: r.to_status,
    reason: r.reason, by: r.username, at: iso(r.created_at),
  }));
}

/* ------------------------------------------------------------------ */
/* G8 · แก้ผล                                                           */
/* ------------------------------------------------------------------ */

export type OverrideResult =
  | { ok: true; id: number; from_status: string; to_status: RuleStatus; original_status: string }
  | { ok: false; code: 404 | 422; message: string };

/** บันทึกการแก้ผล: เก็บสถานะเดิม ผู้แก้ เวลา · original_status ไม่เปลี่ยนแม้แก้หลายครั้ง */
export async function applyOverride(itemId: number, reviewerId: number, toStatus: RuleStatus, reason: string): Promise<OverrideResult> {
  return tx<OverrideResult>(async (c) => {
    const r = await c.query<{ status: string; original_status: string | null }>(
      'SELECT status, original_status FROM items WHERE id = $1 FOR UPDATE', [itemId]);
    const it = r.rows[0];
    if (!it) return { ok: false, code: 404, message: 'ไม่พบรายการ' };
    if (!(OVERRIDE_STATUSES as readonly string[]).includes(it.status)) {
      return { ok: false, code: 422, message: `แก้ผลได้เฉพาะรายการที่มีผลแล้ว (สถานะปัจจุบัน ${it.status})` };
    }
    await c.query(
      'INSERT INTO overrides (item_id, reviewer_id, from_status, to_status, reason) VALUES ($1,$2,$3,$4,$5)',
      [itemId, reviewerId, it.status, toStatus, reason]);
    const u = await c.query<{ original_status: string }>(
      `UPDATE items SET original_status = COALESCE(original_status, status), status = $2
        WHERE id = $1 RETURNING original_status`, [itemId, toStatus]);
    return { ok: true, id: itemId, from_status: it.status, to_status: toStatus, original_status: u.rows[0].original_status };
  });
}
