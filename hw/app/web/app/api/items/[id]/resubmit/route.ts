// POST /api/items/<id>/resubmit · ส่งรายการ ERROR ใหม่เป็นรายการใหม่ (G5 · G6 · G12)
// 201 {id, batch_id, resubmitted_from} · 401 · 403 · 404 · 422 ไม่ใช่ ERROR · 429 + Retry-After
import { parseId } from '../../../../../lib/api/http';
import { resubmitItem } from '../../../../../lib/api/actions';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

export async function POST(req: Request, { params }: { params: Promise<{ id: string }> }): Promise<Response> {
  return resubmitItem(req, parseId((await params).id));
}
