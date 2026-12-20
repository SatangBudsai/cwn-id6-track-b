// ตัวช่วยของ route handler: ตอบ JSON · ตรวจสิทธิ์ G12 · อ่าน body · API ทดสอบ
import { timingSafeEqual } from 'node:crypto';
import { apiAccess, type Action } from '../rules';
import { getUser, type SessionUser } from './session';

const NO_STORE = { 'Cache-Control': 'no-store' };

export function json(body: unknown, status = 200, headers: Record<string, string> = {}): Response {
  return Response.json(body, { status, headers: { ...NO_STORE, ...headers } });
}

export function fail(status: number, error: string, extra: Record<string, unknown> = {}, headers: Record<string, string> = {}): Response {
  return json({ error, ...extra }, status, headers);
}

export const unauthorized = () => fail(401, 'กรุณาเข้าสู่ระบบ');
export const forbidden = (msg = 'ไม่มีสิทธิ์ทำรายการนี้') => fail(403, msg);
export const notFound = (msg = 'ไม่พบรายการ') => fail(404, msg);

/**
 * ตรวจสิทธิ์ที่ server ตามตาราง G12 (rules.apiAccess)
 * ยังไม่ล็อกอิน → 401 · บทบาทผิด → 403
 */
export async function requireAction(req: Request, action: Action): Promise<{ user: SessionUser; res?: undefined } | { user?: undefined; res: Response }> {
  const user = await getUser(req);
  const code = apiAccess(user?.role, action);
  if (code === 401 || !user) return { res: unauthorized() };
  if (code === 403) return { res: forbidden() };
  return { user };
}

/** อ่าน body เป็น object: รับ JSON · x-www-form-urlencoded · multipart · null เมื่ออ่านไม่ได้ */
export async function readBody(req: Request): Promise<Record<string, unknown> | null> {
  const ct = (req.headers.get('content-type') ?? '').toLowerCase();
  try {
    if (ct.includes('application/x-www-form-urlencoded') || ct.includes('multipart/form-data')) {
      const fd = await req.formData();
      const out: Record<string, unknown> = {};
      for (const [k, v] of fd.entries()) out[k] = typeof v === 'string' ? v : '';
      return out;
    }
    const text = await req.text();
    if (!text.trim()) return {};
    const v = JSON.parse(text);
    return v && typeof v === 'object' && !Array.isArray(v) ? (v as Record<string, unknown>) : null;
  } catch {
    return null;
  }
}

export function truthy(v: unknown): boolean {
  return v === true || v === 1 || (typeof v === 'string' && ['true', 'on', '1', 'yes'].includes(v.toLowerCase()));
}

/** รหัสรายการจาก path · ไม่ใช่จำนวนเต็มบวก → null */
export function parseId(raw: string | undefined): number | null {
  if (!raw || !/^\d{1,15}$/.test(raw)) return null;
  const n = Number(raw);
  return n > 0 ? n : null;
}

/**
 * API ทดสอบ (DESIGN 7 ส่วนที่ 3): ปิดอยู่ → 404 · X-Test-Key ผิด → 403 · ผ่าน → null
 */
export function testApiGuard(req: Request): Response | null {
  if (process.env.ENABLE_TEST_API !== '1') return fail(404, 'not found');
  const want = process.env.TEST_KEY ?? '';
  const got = req.headers.get('x-test-key') ?? '';
  const a = Buffer.from(want), b = Buffer.from(got);
  if (!want || a.length !== b.length || !timingSafeEqual(a, b)) return fail(403, 'X-Test-Key ไม่ถูกต้อง');
  return null;
}
