// /submit · FR-02 · ผู้ส่งงานเท่านั้น (G12) · submit-text · submit-urgent · submit-send · submit-error
import { requirePage } from '../_lib/auth';
import SubmitForm from './SubmitForm';

export default async function SubmitPage() {
  const user = await requirePage('/submit');
  return (
    <section className="card">
      <h1>ส่งข้อความลูกค้า</h1>
      <p className="muted">
        วางข้อความ 1 บรรทัดต่อ 1 ข้อความ ครั้งละ 1–30 ข้อความ แต่ละข้อความยาว 1–500 ตัวอักษร ·
        ชุดด่วนมีได้ไม่เกิน 5 ข้อความ · หน่วยงาน {user.unit ?? '—'}
      </p>
      <SubmitForm />
    </section>
  );
}
