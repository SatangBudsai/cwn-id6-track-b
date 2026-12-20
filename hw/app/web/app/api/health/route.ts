// GET /api/health · 200 {"status":"ok"} เมื่อ migration และ seed เสร็จและต่อฐานข้อมูลได้เท่านั้น (DESIGN 7 ส่วนที่ 1)
// เรียก ensureMigrated() ด้วย จึงเริ่ม migration ได้แม้ instrumentation ยังไม่ได้เรียก
import { getPool } from '../../../lib/db';
import { ensureMigrated, isMigrated } from '../../../db/migrate';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

export async function GET(): Promise<Response> {
  ensureMigrated().catch(() => {});
  try {
    await getPool().query('SELECT 1');
    if (!isMigrated()) return Response.json({ status: 'starting' }, { status: 503 });
    return Response.json({ status: 'ok' }, { headers: { 'Cache-Control': 'no-store' } });
  } catch {
    return Response.json({ status: 'error' }, { status: 503 });
  }
}
