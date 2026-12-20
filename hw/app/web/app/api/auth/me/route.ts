// GET /api/auth/me · ผู้ใช้ปัจจุบัน · 401 ถ้ายังไม่ล็อกอิน
import { LANDING_PAGE } from '../../../../lib/rules';
import { json, unauthorized } from '../../../../lib/api/http';
import { getUser } from '../../../../lib/api/session';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

export async function GET(req: Request): Promise<Response> {
  const u = await getUser(req);
  if (!u) return unauthorized();
  return json({ user: { username: u.username, role: u.role, unit: u.unit }, landing: LANDING_PAGE[u.role] });
}
