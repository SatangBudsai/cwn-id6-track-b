// POST /api/items/<id>/override · body {"status":"OK|WARN|ALERT|INVALID","reason":"≥ 10 ตัวอักษร"} (G8)
// 200 {from_status, to_status, original_status, by} · 401 · 403 ไม่ใช่ผู้ตรวจทาน · 404 · 422 ผิดกติกา
import { parseId } from '../../../../../lib/api/http';
import { overrideItem } from '../../../../../lib/api/actions';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

export async function POST(req: Request, { params }: { params: Promise<{ id: string }> }): Promise<Response> {
  return overrideItem(req, parseId((await params).id));
}
