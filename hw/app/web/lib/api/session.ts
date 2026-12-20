// session cookie แบบลงลายมือชื่อ HMAC (HttpOnly · SameSite=Lax) · FR-01
//
// cookie เก็บแค่ uid และเวลาหมดอายุ ทุกคำขออ่านบทบาทและหน่วยงานจากตาราง users ใหม่
// ใช้ได้ทั้งใน route handler (getUser(req)) และ server component (currentUser())
import { createHash, createHmac, scryptSync, timingSafeEqual } from 'node:crypto';
import { isRole, type Principal, type Role } from '../rules';
import { q } from './db';

export const SESSION_COOKIE = 'triage_session';
const MAX_AGE_SEC = 12 * 60 * 60;

export interface SessionUser extends Principal {
  id: number;
  username: string;
  role: Role;
  unit: string | null;
}

function secret(): Buffer {
  const s = process.env.SESSION_SECRET;
  if (s) return Buffer.from(s);
  // ไม่ได้ตั้ง SESSION_SECRET: ใช้ค่าที่ได้จาก DATABASE_URL (มีรหัสผ่านฐานข้อมูล) ให้คงที่ข้ามการ restart
  return createHash('sha256').update('triage-session|' + (process.env.DATABASE_URL ?? '')).digest();
}

const b64 = (b: Buffer | string) => Buffer.from(b).toString('base64url');
const sign = (payload: string) => createHmac('sha256', secret()).update(payload).digest('base64url');

export function makeSessionValue(uid: number, now = Date.now()): string {
  const payload = b64(JSON.stringify({ uid, exp: Math.floor(now / 1000) + MAX_AGE_SEC }));
  return `${payload}.${sign(payload)}`;
}

/** คืน uid เมื่อลายมือชื่อถูกและยังไม่หมดอายุ */
export function readSessionValue(v: string | null | undefined): number | null {
  if (!v) return null;
  const [payload, sig] = v.split('.');
  if (!payload || !sig) return null;
  const want = Buffer.from(sign(payload));
  const got = Buffer.from(sig);
  if (want.length !== got.length || !timingSafeEqual(want, got)) return null;
  try {
    const { uid, exp } = JSON.parse(Buffer.from(payload, 'base64url').toString('utf8'));
    if (!Number.isInteger(uid) || typeof exp !== 'number' || exp * 1000 < Date.now()) return null;
    return uid;
  } catch {
    return null;
  }
}

export function sessionCookieHeader(value: string): string {
  return `${SESSION_COOKIE}=${value}; Path=/; HttpOnly; SameSite=Lax; Max-Age=${MAX_AGE_SEC}`;
}
export function clearCookieHeader(): string {
  return `${SESSION_COOKIE}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0`;
}

export function cookieFromHeader(header: string | null | undefined, name = SESSION_COOKIE): string | null {
  if (!header) return null;
  for (const part of header.split(';')) {
    const i = part.indexOf('=');
    if (i < 0) continue;
    if (part.slice(0, i).trim() === name) return decodeURIComponent(part.slice(i + 1).trim());
  }
  return null;
}

async function loadUser(uid: number): Promise<SessionUser | null> {
  const rows = await q<{ id: number; username: string; role: string; unit: string | null }>(
    'SELECT id, username, role, unit FROM users WHERE id = $1', [uid]);
  const u = rows[0];
  if (!u || !isRole(u.role)) return null;
  return { id: u.id, username: u.username, role: u.role, unit: u.unit };
}

export async function userFromSessionValue(v: string | null | undefined): Promise<SessionUser | null> {
  const uid = readSessionValue(v);
  return uid === null ? null : loadUser(uid);
}

/** ผู้ใช้ของคำขอนี้ (route handler) */
export async function getUser(req: Request): Promise<SessionUser | null> {
  return userFromSessionValue(cookieFromHeader(req.headers.get('cookie')));
}

/** ผู้ใช้ปัจจุบันใน server component / layout */
export async function currentUser(): Promise<SessionUser | null> {
  const { cookies } = await import('next/headers');
  const jar = await cookies();
  return userFromSessionValue(jar.get(SESSION_COOKIE)?.value);
}

/* ------------------------------------------------------------------ */
/* รหัสผ่าน: scrypt$<saltHex>$<hashHex> (รูปแบบของ db/migrate.ts)        */
/* ------------------------------------------------------------------ */

const DUMMY_HASH = `scrypt$${'00'.repeat(16)}$${'00'.repeat(64)}`;

export function verifyPassword(pw: string, stored: string): boolean {
  const [alg, saltHex, hashHex] = stored.split('$');
  if (alg !== 'scrypt' || !saltHex || !hashHex) return false;
  const want = Buffer.from(hashHex, 'hex');
  const got = scryptSync(pw, Buffer.from(saltHex, 'hex'), want.length || 64);
  return want.length === got.length && timingSafeEqual(want, got);
}

/** ตรวจชื่อผู้ใช้และรหัสผ่าน · ใช้เวลาใกล้กันไม่ว่าจะผิดที่ชื่อหรือรหัส */
export async function authenticate(username: string, password: string): Promise<SessionUser | null> {
  const rows = await q<{ id: number; username: string; role: string; unit: string | null; password_hash: string }>(
    'SELECT id, username, role, unit, password_hash FROM users WHERE username = $1', [username]);
  const u = rows[0];
  const ok = verifyPassword(password, u?.password_hash ?? DUMMY_HASH);
  if (!u || !ok || !isRole(u.role)) return null;
  return { id: u.id, username: u.username, role: u.role, unit: u.unit };
}
