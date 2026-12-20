// /results · FR-06 · ทุกรายการที่ผู้ใช้มีสิทธิ์เห็นในหน้าเดียว (ไม่แบ่งหน้า · อย่างน้อย 300 แถว) รายการใหม่อยู่บน
// ปรับข้อมูลเองทุก 1 วินาที (ResultsClient อ่าน GET /api/items)
// result-row: data-item · data-unit · data-urgent · data-status · data-original-status · data-seq
//             data-attempts · data-upstream · data-request-id · override-open เฉพาะผู้ตรวจทาน
// สิทธิ์ (G12): ผู้ส่งงานเห็นเฉพาะหน่วยงานตัวเอง (กรองใน SQL) · ผู้ตรวจทานเห็นทุกหน่วยงาน · ผู้ดูแลระบบ → /login
import { can } from '../../lib/rules';
import { listItems } from '../../lib/api/items';
import { requirePage } from '../_lib/auth';
import { ROLE_LABEL } from '../_lib/status';
import ResultsClient from './ResultsClient';

export const dynamic = 'force-dynamic';

export default async function ResultsPage() {
  const user = await requirePage('/results');
  // แสดงแถวตั้งแต่ HTML แรก แล้วให้ client อัปเดตต่อทุก 1 วินาที
  const items = (await listItems(user)) ?? [];
  const scope = user.role === 'reviewer' ? 'ทุกหน่วยงาน' : `หน่วยงาน ${user.unit ?? '—'}`;
  return (
    <section>
      <h1>ผลการจัดหมวด</h1>
      <p className="muted">
        {ROLE_LABEL[user.role] ?? user.role} · แสดง{scope} · รายการใหม่อยู่บน · อัปเดตเองทุก 1 วินาที
      </p>
      <ResultsClient
        initialItems={items}
        canOverride={can(user.role, 'override')}
        canResend={can(user.role, 'resend')}
      />
    </section>
  );
}
