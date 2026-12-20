// POST /api/test/reset · เปิดเมื่อ ENABLE_TEST_API=1 และ X-Test-Key ตรง (ปิด → 404 · key ผิด → 403)
// ล้างรายการ ผล การแก้ผล ทั้งหมด คงบัญชีผู้ใช้ · Dispatcher ทำงาน · seq กลับเป็น 0 · ล้างตัวนับ upstream
// ไม่ RESTART IDENTITY: งานที่ Dispatcher ส่งค้างอยู่จะไม่เขียนทับรายการใหม่ที่ได้ id ซ้ำ
import { emitControl } from '../../../../lib/bus';
import { json, testApiGuard } from '../../../../lib/api/http';
import { QUEUE_LOCK_KEY, tx } from '../../../../lib/api/db';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

export async function POST(req: Request): Promise<Response> {
  const deny = testApiGuard(req);
  if (deny) return deny;
  await tx(async (c) => {
    await c.query('SELECT pg_advisory_xact_lock($1)', [QUEUE_LOCK_KEY]);
    await c.query('SELECT 1 FROM dispatcher_state WHERE id = 1 FOR UPDATE');
    await c.query('TRUNCATE overrides, items, batches');
    await c.query('DELETE FROM upstream_stats');
    await c.query(
      `INSERT INTO dispatcher_state (id, paused, last_seq, urgent_streak) VALUES (1, false, 0, 0)
       ON CONFLICT (id) DO UPDATE SET paused = false, last_seq = 0, urgent_streak = 0`);
  });
  emitControl({ type: 'reset' });
  return json({ ok: true, paused: false, last_seq: 0 });
}
