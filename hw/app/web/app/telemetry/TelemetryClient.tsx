'use client';
// อ่าน GET /api/telemetry ทุก 1 วินาที
import { useEffect, useRef, useState } from 'react';
import type { Telemetry } from '../../lib/api/report';
import { fmtTime } from '../_lib/status';

const REFRESH_MS = 1000;

export default function TelemetryClient({ initial }: { initial: Telemetry }) {
  const [t, setT] = useState<Telemetry>(initial);
  const [error, setError] = useState<string | null>(null);
  const busy = useRef(false);

  useEffect(() => {
    let stop = false;
    let timer: ReturnType<typeof setTimeout>;
    const loop = async () => {
      if (!busy.current) {
        busy.current = true;
        try {
          const res = await fetch('/api/telemetry', { cache: 'no-store' });
          if (res.status === 401 || res.status === 403) { window.location.href = '/login'; return; }
          if (!res.ok) throw new Error(`HTTP ${res.status}`);
          setT(await res.json());
          setError(null);
        } catch (e) {
          setError(`อัปเดตไม่สำเร็จ (${(e as Error).message}) · จะลองใหม่อัตโนมัติ`);
        } finally {
          busy.current = false;
        }
      }
      if (!stop) timer = setTimeout(loop, REFRESH_MS);
    };
    timer = setTimeout(loop, REFRESH_MS);
    return () => { stop = true; clearTimeout(timer); };
  }, []);

  return (
    <div className="stack">
      {error && <p className="error" role="alert">{error}</p>}
      <div className="card">
        <h2>รายการปกติที่ค้างในคิว</h2>
        <div className="stat">
          <span className="num" data-testid="telemetry-pending" data-value={t.pending}>{t.pending}</span>
          <span className="muted">รายการ (รอคิว + กำลังประมวลผล · เพดาน 200)</span>
        </div>
        <p className="muted small" data-testid="dispatcher-state" data-paused={t.paused ? 'true' : 'false'}>
          Dispatcher: {t.paused ? 'หยุดชั่วคราว (paused)' : 'ทำงาน (running)'} · seq ล่าสุด {t.last_seq} ·
          อัปเดต {fmtTime(t.server_time)}
        </p>
      </div>
      <div className="card">
        <h2>เครื่องประมวลผล (upstream)</h2>
        <div className="table-wrap">
          <table className="data">
            <thead>
              <tr>
                <th scope="col">upstream</th>
                <th scope="col">สถานะ</th>
                <th scope="col">คำตอบตั้งแต่ reset</th>
                <th scope="col">ตอบสำเร็จล่าสุด</th>
                <th scope="col">ล้มเหลวล่าสุด</th>
              </tr>
            </thead>
            <tbody>
              {t.upstreams.length === 0 && (
                <tr><td colSpan={5} className="muted">ยังไม่มีคำตอบจาก upstream ใด</td></tr>
              )}
              {t.upstreams.map((u) => (
                <tr key={u.upstream} data-testid="upstream-row"
                  data-upstream={u.upstream} data-state={u.state} data-count={u.count}>
                  <td><code>{u.upstream}</code></td>
                  <td>
                    <span className={`badge ${u.state === 'up' ? 'st-ok' : 'st-alert'}`}>
                      {u.state === 'up' ? 'ทำงาน (up)' : 'ล่ม (down)'}
                    </span>
                  </td>
                  <td>{u.count}</td>
                  <td>{fmtTime(u.last_ok_at)}</td>
                  <td>{fmtTime(u.last_fail_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
