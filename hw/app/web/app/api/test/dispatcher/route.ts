// POST /api/test/dispatcher · body {"paused": true|false} · หยุดหรือเปิด Dispatcher
// เปิดเมื่อ ENABLE_TEST_API=1 และ X-Test-Key ตรง (ปิด → 404 · key ผิด → 403) · body ผิด → 422
// Dispatcher อ่าน dispatcher_state.paused ทุกครั้งที่หยิบ (DESIGN 6.3) รายการที่กำลังส่งทำจนจบ
import { emitControl } from '../../../../lib/bus';
import { fail, json, readBody, testApiGuard } from '../../../../lib/api/http';
import { q } from '../../../../lib/api/db';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

export async function POST(req: Request): Promise<Response> {
  const deny = testApiGuard(req);
  if (deny) return deny;
  const b = await readBody(req);
  if (!b || typeof b.paused !== 'boolean') return fail(422, 'body ต้องเป็น {"paused": true} หรือ {"paused": false}');
  const rows = await q<{ paused: boolean }>(
    `INSERT INTO dispatcher_state (id, paused) VALUES (1, $1)
     ON CONFLICT (id) DO UPDATE SET paused = EXCLUDED.paused RETURNING paused`, [b.paused]);
  emitControl({ type: b.paused ? 'paused' : 'resumed' });
  return json({ ok: true, paused: rows[0].paused });
}
