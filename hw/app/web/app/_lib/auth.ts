// ตรวจสิทธิ์ของหน้าเว็บ (G12 · FR-11) · ไม่มีสิทธิ์ → พากลับ /login
import { redirect } from 'next/navigation';
import { pageAccess } from '../../lib/rules';
import { currentUser, type SessionUser } from '../../lib/api/session';

export async function requirePage(pathname: string): Promise<SessionUser> {
  const user = await currentUser();
  if (!user || pageAccess(user.role, pathname) !== 'allow') redirect('/login');
  return user;
}
