// /report · FR-09 · ผู้ตรวจทานเท่านั้น (G12)
// report-date (เปิดมาเป็นวันนี้ตามเวลา Asia/Bangkok) · report-row 1 แถวต่อหน่วยงาน (U1 U2 เสมอ) · report-export-csv
// ตัวเลขมาจาก loadDailyReport() ตัวเดียวกับ CSV (G11)
import { loadDailyReport, reportDate } from '../../lib/api/report';
import { requirePage } from '../_lib/auth';
import ReportClient from './ReportClient';

export const dynamic = 'force-dynamic';

export default async function ReportPage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  await requirePage('/report');
  const sp = await searchParams;
  const asked = typeof sp.date === 'string' ? sp.date : null;
  const date = reportDate(asked) ?? reportDate(null)!;
  const today = reportDate(null)!;
  const rows = await loadDailyReport(date);
  return (
    <section>
      <h1>รายงานรายวัน</h1>
      <p className="muted">
        นับตามวันที่ส่ง (เวลา Asia/Bangkok) · ใช้สถานะหลังการแก้ผล · อัตราปกติ = ปกติ ÷ (ปกติ + ต้องตรวจ + จัดการทันที) ·
        ต่ำกว่า 60.0% ถือว่าต่ำกว่าเกณฑ์
      </p>
      <ReportClient initialDate={date} today={today} initialRows={rows} />
    </section>
  );
}
