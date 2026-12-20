// GET /api/telemetry · ผู้ดูแลระบบเท่านั้น (G12) · ไม่มีข้อความลูกค้า (FR-10)
// 200 {pending, paused, last_seq, upstreams:[{upstream, state:'up'|'down', count}], server_time}
// pending ใช้ SQL เดียวกับ P ของ G6
import { json, requireAction } from '../../../lib/api/http';
import { loadTelemetry } from '../../../lib/api/report';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

export async function GET(req: Request): Promise<Response> {
  const auth = await requireAction(req, 'view_telemetry');
  if (auth.res) return auth.res;
  return json(await loadTelemetry());
}
