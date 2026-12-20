// /telemetry · FR-10 · ผู้ดูแลระบบเท่านั้น (G12) · ไม่แสดงข้อความลูกค้า
// telemetry-pending (SQL เดียวกับ P ของ G6) · upstream-row: data-upstream · data-state · data-count
import { loadTelemetry } from '../../lib/api/report';
import { requirePage } from '../_lib/auth';
import TelemetryClient from './TelemetryClient';

export const dynamic = 'force-dynamic';

export default async function TelemetryPage() {
  await requirePage('/telemetry');
  const t = await loadTelemetry();
  return (
    <section>
      <h1>สถานะระบบ</h1>
      <TelemetryClient initial={t} />
    </section>
  );
}
