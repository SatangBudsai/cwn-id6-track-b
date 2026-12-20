// POST /api/submit · FR-02 · FR-03 (G1 · G2 · G3 · G6 · G12)
//
// body: JSON {"text": "บรรทัดละ 1 ข้อความ", "urgent": true|false}
//       (รับ form-urlencoded ช่อง text/urgent และ {"messages": [...]} ได้ด้วย)
// ผล:  201 {batch_id, count, urgent, items:[{id, item}]}
//       401 ยังไม่ล็อกอิน · 403 ไม่ใช่ผู้ส่งงาน หรือไม่มีหน่วยงาน
//       422 {error, rule:'G1'|'G2'|'G3', line?} ผิดกติกา ไม่บันทึกแถวใด
//       429 {error, rule:'G6', retry_after, retry_minutes} + header Retry-After (วินาที)
// ลำดับ: ตรวจสิทธิ์ → ตรวจ G1 → G2 → G3 ในหน่วยความจำ → transaction + advisory lock → นับ P (G6) → INSERT
import { validateBatch, type AiMode } from '../../../lib/rules';
import { fail, forbidden, json, readBody, requireAction, truthy } from '../../../lib/api/http';
import { enqueueBatch } from '../../../lib/api/items';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

const aiMode = (): AiMode => (process.env.AI_MODE === 'gpu' ? 'gpu' : 'mock');

export async function POST(req: Request): Promise<Response> {
  const auth = await requireAction(req, 'submit');
  if (auth.res) return auth.res;
  const user = auth.user;
  if (!user.unit) return forbidden('บัญชีนี้ไม่มีหน่วยงาน ส่งงานไม่ได้');

  const body = await readBody(req);
  if (!body) return fail(422, 'รูปแบบคำขอไม่ถูกต้อง', { rule: 'G1' });

  let text: string;
  if (typeof body.text === 'string') text = body.text;
  else if (Array.isArray(body.messages) && body.messages.every((m) => typeof m === 'string')) text = (body.messages as string[]).join('\n');
  else text = '';
  const urgent = truthy(body.urgent);

  // G1 → G2 → G3 ก่อนเปิด transaction (DESIGN 6.1)
  const v = validateBatch(text, urgent, aiMode());
  if (!v.ok) {
    return fail(422, v.message, { rule: v.rule, ...(v.line !== undefined ? { line: v.line } : {}) });
  }

  try {
    const r = await enqueueBatch(user.id, user.unit, v.lines, urgent);
    if (!r.ok) {
      return fail(429, r.message,
        { rule: 'G6', retry_after: r.retryAfter, retry_minutes: r.retryMinutes },
        { 'Retry-After': String(r.retryAfter) });
    }
    return json({ batch_id: r.batch_id, count: r.items.length, urgent, items: r.items }, 201);
  } catch (e) {
    console.error('[submit] บันทึกชุดไม่สำเร็จ:', (e as Error).message); // ไม่บันทึกข้อความลูกค้า
    return fail(500, 'บันทึกไม่สำเร็จ กรุณาลองใหม่');
  }
}

export function GET(): Response {
  return fail(405, 'ใช้ POST', {}, { Allow: 'POST' });
}
