// GET /api/report?date=YYYY-MM-DD · รายงานรายวัน (G9 · G10) · ผู้ตรวจทานเท่านั้น
// ไม่ระบุ date = วันนี้ตามเวลา Asia/Bangkok · มีแถว U1 U2 เสมอ
// 200 {date, rows:[{unit,total,ok,warn,alert,invalid,error,ok_rate,alert_flag}]} · 401 · 403 · 422 วันที่ผิด
import { fail, json, requireAction } from '../../../lib/api/http';
import { loadDailyReport, reportDate } from '../../../lib/api/report';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

export async function GET(req: Request): Promise<Response> {
  const auth = await requireAction(req, 'view_report');
  if (auth.res) return auth.res;
  const date = reportDate(new URL(req.url).searchParams.get('date'));
  if (!date) return fail(422, 'วันที่ต้องอยู่ในรูปแบบ YYYY-MM-DD');
  return json({ date, rows: await loadDailyReport(date) });
}
