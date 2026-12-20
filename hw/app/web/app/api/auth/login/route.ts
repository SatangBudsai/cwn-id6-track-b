// POST /api/auth/login · FR-01
// body: JSON {"username","password"} หรือ form-urlencoded
// ผล:  200 {ok, user:{username, role, unit}, redirect} + Set-Cookie (HttpOnly · SameSite=Lax)
//       401 {error} รหัสผิด โดยไม่บอกว่าชื่อหรือรหัสที่ผิด
//       form ที่ส่งจาก <form> ธรรมดา (ไม่ใช่ JSON) → 303 ไปหน้าแรกของบทบาท หรือ /login?error=1
import { LANDING_PAGE } from '../../../../lib/rules';
import { fail, json, readBody } from '../../../../lib/api/http';
import { authenticate, makeSessionValue, sessionCookieHeader } from '../../../../lib/api/session';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

const LOGIN_ERROR = 'ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง';

export async function POST(req: Request): Promise<Response> {
  const ct = (req.headers.get('content-type') ?? '').toLowerCase();
  const isForm = ct.includes('application/x-www-form-urlencoded') || ct.includes('multipart/form-data');
  const body = await readBody(req);
  const username = typeof body?.username === 'string' ? body.username.trim() : '';
  const password = typeof body?.password === 'string' ? body.password : '';

  const user = username && password ? await authenticate(username, password) : null;
  if (!user) {
    if (isForm) return new Response(null, { status: 303, headers: { Location: '/login?error=1' } });
    return fail(401, LOGIN_ERROR);
  }
  const redirect = LANDING_PAGE[user.role];
  const cookie = sessionCookieHeader(makeSessionValue(user.id));
  if (isForm) return new Response(null, { status: 303, headers: { Location: redirect, 'Set-Cookie': cookie } });
  return json({ ok: true, user: { username: user.username, role: user.role, unit: user.unit }, redirect }, 200, { 'Set-Cookie': cookie });
}
