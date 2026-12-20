// /login · FR-01 · login-username · login-password · login-submit · login-error
import LoginForm from './LoginForm';

export default async function LoginPage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const sp = await searchParams;
  const failed = sp.error !== undefined;
  return (
    <section className="card login-card">
      <h1>เข้าสู่ระบบ</h1>
      <p className="muted">ระบบจัดหมวดข้อความลูกค้าและคำตอบร่าง</p>
      <LoginForm initialError={failed ? 'ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง' : null} />
    </section>
  );
}
