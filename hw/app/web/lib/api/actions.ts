// การกระทำต่อรายการเดียว ใช้ร่วมกันระหว่าง /api/items/<id>/... กับ /api/resubmit · /api/override
import { canResendItem, canViewItem, validateOverride } from '../rules';
import { fail, forbidden, json, notFound, readBody, requireAction } from './http';
import { applyOverride, enqueueBatch, getItemRaw } from './items';

/** ผู้ส่งงานส่งรายการ ERROR ของหน่วยงานตัวเองใหม่ เป็นรายการใหม่ (นับ G6 ตามปกติ) · รายการเดิมคงไว้ */
export async function resubmitItem(req: Request, id: number | null): Promise<Response> {
  const auth = await requireAction(req, 'resend');
  if (auth.res) return auth.res;
  const user = auth.user;
  if (id === null) return notFound();
  const it = await getItemRaw(id);
  if (!it) return notFound();
  if (!canViewItem(user, it.unit)) return forbidden();
  if (!canResendItem(user, it.unit, it.status)) {
    return fail(422, `ส่งใหม่ได้เฉพาะรายการที่เป็น ERROR (สถานะปัจจุบัน ${it.status})`);
  }
  const r = await enqueueBatch(user.id, it.unit, [it.message], it.urgent);
  if (!r.ok) {
    return fail(429, r.message,
      { rule: 'G6', retry_after: r.retryAfter, retry_minutes: r.retryMinutes },
      { 'Retry-After': String(r.retryAfter) });
  }
  return json({ resubmitted_from: id, batch_id: r.batch_id, id: r.items[0].id, items: r.items }, 201);
}

/** ผู้ตรวจทานแก้ผล (G8) · body {"status"|"to_status", "reason"} */
export async function overrideItem(req: Request, id: number | null, body?: Record<string, unknown> | null): Promise<Response> {
  const auth = await requireAction(req, 'override');
  if (auth.res) return auth.res;
  const user = auth.user;
  const b = body === undefined ? await readBody(req) : body;
  if (!b) return fail(422, 'รูปแบบคำขอไม่ถูกต้อง');
  if (id === null) return notFound();
  const toStatus = b.status ?? b.to_status;
  const reason = typeof b.reason === 'string' ? b.reason : '';
  const v = validateOverride(user.role, toStatus, reason);
  if (!v.ok) return fail(v.code, v.message);
  const r = await applyOverride(id, user.id, v.toStatus, v.reason);
  if (!r.ok) return fail(r.code, r.message);
  return json({ ...r, by: user.username });
}
