// GET /api/report.csv?date=YYYY-MM-DD · ไฟล์ CSV (G11) ตัวเลขเดียวกับ /api/report และ report-row
// คอลัมน์ date,unit,total,ok,warn,alert,invalid,error,ok_rate · ผู้ตรวจทานเท่านั้น
import { reportToCsv } from '../../../lib/rules';
import { fail, requireAction } from '../../../lib/api/http';
import { loadDailyReport, reportDate } from '../../../lib/api/report';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

export async function GET(req: Request): Promise<Response> {
  const auth = await requireAction(req, 'view_report');
  if (auth.res) return auth.res;
  const date = reportDate(new URL(req.url).searchParams.get('date'));
  if (!date) return fail(422, 'วันที่ต้องอยู่ในรูปแบบ YYYY-MM-DD');
  const csv = reportToCsv(await loadDailyReport(date));
  return new Response(csv, {
    status: 200,
    headers: {
      'Content-Type': 'text/csv; charset=utf-8',
      'Content-Disposition': `attachment; filename="report-${date}.csv"`,
      'Cache-Control': 'no-store',
    },
  });
}
