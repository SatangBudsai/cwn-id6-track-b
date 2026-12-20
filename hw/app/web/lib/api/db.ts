// ตัวช่วยฐานข้อมูลของ API · ทุกเส้นทางรอ migration ก่อนใช้ตาราง
import type { PoolClient } from 'pg';
import { getPool } from '../db';
import { ensureMigrated, isMigrated } from '../../db/migrate';

/** รอให้ migration และ seed เสร็จ (ครั้งแรกของ process เท่านั้นที่ต้องรอจริง) */
export async function ready(): Promise<void> {
  if (!isMigrated()) await ensureMigrated();
}

export async function q<T = any>(text: string, params?: unknown[]): Promise<T[]> {
  await ready();
  const r = await getPool().query(text, params as any[]);
  return r.rows as T[];
}

/** transaction เดียว · error ใด ๆ → ROLLBACK ทั้งหมด */
export async function tx<T>(fn: (c: PoolClient) => Promise<T>): Promise<T> {
  await ready();
  const c = await getPool().connect();
  try {
    await c.query('BEGIN');
    const out = await fn(c);
    await c.query('COMMIT');
    return out;
  } catch (e) {
    await c.query('ROLLBACK').catch(() => {});
    throw e;
  } finally {
    c.release();
  }
}

/** กุญแจ advisory lock ของการรับชุด (DESIGN 6.2) */
export const QUEUE_LOCK_KEY = 3430;

/** P ของ G6 = รายการปกติที่ QUEUED + PROCESSING ทั้งระบบ (ใช้ทั้ง submit และ telemetry-pending) */
export const PENDING_SQL =
  "SELECT count(*)::int AS p FROM items WHERE urgent = false AND status IN ('QUEUED','PROCESSING')";

export async function pendingCount(c?: PoolClient): Promise<number> {
  const rows = c ? (await c.query(PENDING_SQL)).rows : await q(PENDING_SQL);
  return Number(rows[0]?.p ?? 0);
}
