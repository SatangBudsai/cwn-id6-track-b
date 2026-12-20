// POST /api/resubmit · body {"item_id": <id>} · เหมือน POST /api/items/<id>/resubmit
import { fail, readBody, requireAction } from '../../../lib/api/http';
import { resubmitItem } from '../../../lib/api/actions';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

export async function POST(req: Request): Promise<Response> {
  const auth = await requireAction(req, 'resend');
  if (auth.res) return auth.res;
  const b = await readBody(req.clone());
  const raw = b?.item_id ?? b?.id;
  const id = Number(raw);
  if (!Number.isInteger(id) || id <= 0) return fail(422, 'ต้องระบุ item_id');
  return resubmitItem(req, id);
}
