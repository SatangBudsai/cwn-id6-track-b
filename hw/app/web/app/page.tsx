// หน้าแรก: พาไปหน้าของบทบาท หรือ /login ถ้ายังไม่ล็อกอิน
import { redirect } from 'next/navigation';
import { LANDING_PAGE } from '../lib/rules';
import { currentUser } from '../lib/api/session';

export default async function Home() {
  const user = await currentUser().catch(() => null);
  redirect(user ? LANDING_PAGE[user.role] : '/login');
}
