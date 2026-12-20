// GET /api/items/<id> · รายละเอียดรายการพร้อมคำตอบร่างและประวัติการแก้ผล
// 401 ยังไม่ล็อกอิน · 403 บทบาทผิดหรือรายการของหน่วยงานอื่น · 404 ไม่พบ
import { canViewItem } from '../../../../lib/rules';
import { forbidden, json, notFound, parseId, requireAction } from '../../../../lib/api/http';
import { getItemRaw, listOverrides } from '../../../../lib/api/items';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

export async function GET(req: Request, { params }: { params: Promise<{ id: string }> }): Promise<Response> {
  const auth = await requireAction(req, 'view_results');
  if (auth.res) return auth.res;
  const id = parseId((await params).id);
  if (id === null) return notFound();
  const it = await getItemRaw(id);
  if (!it) return notFound();
  if (!canViewItem(auth.user, it.unit)) return forbidden();
  return json({ item: it, overrides: await listOverrides(id) });
}
