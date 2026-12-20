// โครงทุกหน้า: แถบหัว (โลโก้ · เมนูตามบทบาท · ผู้ใช้) และ build-stamp ท้ายทุกหน้า
import './globals.css';
import type { Metadata, Viewport } from 'next';
import Logo from './_components/Logo';
import { buildInfo } from './_lib/build';
import { ROLE_LABEL } from './_lib/status';
import { can } from '../lib/rules';
import { currentUser, type SessionUser } from '../lib/api/session';

// ทุกหน้าอ่าน cookie และเวลาของเซิร์ฟเวอร์ตอนเปิด จึงไม่ prerender ตอน build
export const dynamic = 'force-dynamic';

export const metadata: Metadata = {
  title: 'SupportTriage · จัดหมวดข้อความลูกค้า',
  description: 'จัดหมวดข้อความลูกค้าและสตรีมคำตอบร่าง',
};

export const viewport: Viewport = { width: 'device-width', initialScale: 1 };

async function safeUser(): Promise<SessionUser | null> {
  try {
    return await currentUser();
  } catch {
    return null; // ฐานข้อมูลยังไม่พร้อม: แสดงหน้าได้โดยไม่มีเมนู
  }
}

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const user = await safeUser();
  const b = buildInfo();
  const links: { href: string; label: string }[] = [];
  if (user) {
    if (can(user.role, 'submit')) links.push({ href: '/submit', label: 'ส่งงาน' });
    if (can(user.role, 'view_results')) links.push({ href: '/results', label: 'ผล' });
    if (can(user.role, 'view_report')) links.push({ href: '/report', label: 'รายงานรายวัน' });
    if (can(user.role, 'view_telemetry')) links.push({ href: '/telemetry', label: 'สถานะระบบ' });
  }
  return (
    <html lang="th">
      <body>
        <header className="topbar">
          <Logo />
          {links.length > 0 && (
            <nav aria-label="เมนูหลัก">
              {links.map((l) => <a key={l.href} href={l.href}>{l.label}</a>)}
            </nav>
          )}
          <div className="who">
            {user ? (
              <>
                <span data-testid="current-user" data-role={user.role} data-unit={user.unit ?? ''}>
                  {user.username} · {ROLE_LABEL[user.role] ?? user.role}{user.unit ? ` · หน่วยงาน ${user.unit}` : ''}
                </span>
                <a href="/api/auth/logout" className="btn ghost small" data-testid="logout">ออกจากระบบ</a>
              </>
            ) : (
              <a href="/login">เข้าสู่ระบบ</a>
            )}
          </div>
        </header>
        <main className="container">{children}</main>
        <footer className="build-stamp" data-testid="build-stamp"
          data-student-tag={b.tag} data-ai-mode={b.mode} data-commit={b.commit} data-utc={b.utc}
          {...(b.instance ? { 'data-instance': b.instance } : {})}>
          <span>{b.tag}</span>
          <span>AI_MODE={b.mode}</span>
          <span>commit {b.commit}</span>
          <span>{b.utc} (UTC)</span>
          {b.instance && <span>instance {b.instance}</span>}
        </footer>
      </body>
    </html>
  );
}
