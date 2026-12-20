// POST /api/override · body {"item_id", "status", "reason"} · เหมือน POST /api/items/<id>/override
import { fail, readBody, requireAction } from '../../../lib/api/http';
import { overrideItem } from '../../../lib/api/actions';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

export async function POST(req: Request): Promise<Response> {
  const auth = await requireAction(req, 'override');
  if (auth.res) return auth.res;
  const b = await readBody(req);
  if (!b) return fail(422, 'รูปแบบคำขอไม่ถูกต้อง');
  const id = Number(b.item_id ?? b.id);
  if (!Number.isInteger(id) || id <= 0) return fail(422, 'ต้องระบุ item_id');
  return overrideItem(req, id, b);
}
