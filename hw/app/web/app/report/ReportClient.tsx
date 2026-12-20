'use client';
// เลือกวันที่แล้วอ่าน GET /api/report?date= · อัปเดตเองทุก 2 วินาที · ปุ่ม CSV ชี้ /api/report.csv?date=
import { useCallback, useEffect, useRef, useState } from 'react';
import type { ReportRow } from '../../lib/rules';

const REFRESH_MS = 2000;

export default function ReportClient({
  initialDate, today, initialRows,
}: { initialDate: string; today: string; initialRows: ReportRow[] }) {
  const [date, setDate] = useState(initialDate);
  const [rows, setRows] = useState<ReportRow[]>(initialRows);
  const [error, setError] = useState<string | null>(null);
  const dateRef = useRef(date);

  const load = useCallback(async (d: string) => {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(d)) return;
    try {
      const res = await fetch(`/api/report?date=${encodeURIComponent(d)}`, { cache: 'no-store' });
      if (res.status === 401 || res.status === 403) { window.location.href = '/login'; return; }
      const body = await res.json().catch(() => ({}));
      if (!res.ok) { setError(typeof body?.error === 'string' ? body.error : `โหลดรายงานไม่สำเร็จ (HTTP ${res.status})`); return; }
      if (dateRef.current !== d) return; // ผู้ใช้เปลี่ยนวันที่ระหว่างรอ
      if (Array.isArray(body?.rows)) setRows(body.rows);
      setError(null);
    } catch {
      setError('เชื่อมต่อเซิร์ฟเวอร์ไม่ได้ · จะลองใหม่อัตโนมัติ');
    }
  }, []);

  useEffect(() => {
    dateRef.current = date;
    void load(date);
    const t = setInterval(() => void load(dateRef.current), REFRESH_MS);
    // เก็บวันที่ไว้ใน URL ให้โหลดหน้าใหม่แล้วได้วันเดิม
    const url = new URL(window.location.href);
    if (date === today) url.searchParams.delete('date'); else url.searchParams.set('date', date);
    window.history.replaceState(null, '', url.toString());
    return () => clearInterval(t);
  }, [date, today, load]);

  return (
    <>
      <div className="toolbar">
        <label htmlFor="report-date" style={{ margin: 0 }}>วันที่</label>
        <input id="report-date" type="date" data-testid="report-date" style={{ maxWidth: '12rem' }}
          value={date} onChange={(e) => setDate(e.target.value)} />
        <span className="spacer" />
        <a className="btn" data-testid="report-export-csv" href={`/api/report.csv?date=${encodeURIComponent(date)}`}
          download={`report-${date}.csv`}>
          ดาวน์โหลด CSV
        </a>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="table-wrap">
        <table className="data">
          <thead>
            <tr>
              <th scope="col">หน่วยงาน</th>
              <th scope="col">ทั้งหมด</th>
              <th scope="col">ปกติ (OK)</th>
              <th scope="col">ต้องตรวจ (WARN)</th>
              <th scope="col">จัดการทันที (ALERT)</th>
              <th scope="col">ใช้ไม่ได้ (INVALID)</th>
              <th scope="col">ผิดพลาด (ERROR)</th>
              <th scope="col">อัตราปกติ</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.unit} data-testid="report-row" className={r.alert_flag === 'red' ? 'red' : ''}
                data-date={r.date} data-unit={r.unit} data-ok-rate={r.ok_rate} data-alert={r.alert_flag}
                data-total={r.total} data-n-ok={r.ok} data-n-warn={r.warn} data-n-alert={r.alert}
                data-n-invalid={r.invalid} data-n-error={r.error}>
                <td>{r.unit}</td>
                <td>{r.total}</td>
                <td>{r.ok}</td>
                <td>{r.warn}</td>
                <td>{r.alert}</td>
                <td>{r.invalid}</td>
                <td>{r.error}</td>
                <td>
                  <strong>{r.ok_rate === 'NA' ? 'NA' : `${r.ok_rate}%`}</strong>{' '}
                  {r.alert_flag === 'red'
                    ? <span className="badge st-alert">ต่ำกว่าเกณฑ์ 60%</span>
                    : <span className="muted small">{r.ok_rate === 'NA' ? 'ยังไม่มีข้อมูล' : 'ผ่านเกณฑ์'}</span>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
