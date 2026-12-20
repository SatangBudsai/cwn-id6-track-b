// POST /api/auth/logout · ลบ session cookie · GET ใช้กับลิงก์ธรรมดาแล้วพาไป /login
import { json } from '../../../../lib/api/http';
import { clearCookieHeader } from '../../../../lib/api/session';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

export function POST(): Response {
  return json({ ok: true, redirect: '/login' }, 200, { 'Set-Cookie': clearCookieHeader() });
}

export function GET(): Response {
  return new Response(null, { status: 303, headers: { Location: '/login', 'Set-Cookie': clearCookieHeader() } });
}
