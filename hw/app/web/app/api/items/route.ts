// GET /api/items · รายการทั้งหมดที่ผู้ใช้มีสิทธิ์เห็น (G12 กรองใน SQL) รายการใหม่อยู่บน
// ผู้ส่งงานเห็นเฉพาะหน่วยงานตัวเอง · ผู้ตรวจทานเห็นทุกหน่วยงาน · ผู้ดูแลระบบ 403
import { forbidden, json, requireAction } from '../../../lib/api/http';
import { listItems } from '../../../lib/api/items';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

export async function GET(req: Request): Promise<Response> {
  const auth = await requireAction(req, 'view_results');
  if (auth.res) return auth.res;
  const items = await listItems(auth.user);
  if (!items) return forbidden();
  return json({ items, role: auth.user.role, unit: auth.user.unit });
}
