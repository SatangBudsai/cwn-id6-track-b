'use client';
// กล่องโต้ตอบแก้ผล (G8 · FR-08) · override-status · override-reason · override-submit · override-error
// ไม่ตรวจความยาวเหตุผลฝั่งหน้าเว็บ ให้ server ตัดสิน (G8) แล้วแสดงข้อความที่ได้ใน override-error
import { useEffect, useRef, useState } from 'react';
import { OVERRIDE_TARGETS, STATUS_LABEL } from '../_lib/status';

export interface OverrideTarget {
  id: number;
  status: string;
  message: string;
}

export default function OverrideDialog({
  target, onClose, onDone,
}: { target: OverrideTarget; onClose: () => void; onDone: () => void }) {
  const initial = (OVERRIDE_TARGETS as readonly string[]).includes(target.status) ? target.status : 'OK';
  const [status, setStatus] = useState<string>(initial);
  const [reason, setReason] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const selectRef = useRef<HTMLSelectElement>(null);

  useEffect(() => {
    selectRef.current?.focus();
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      const res = await fetch(`/api/items/${target.id}/override`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status, reason }),
        cache: 'no-store',
      });
      if (res.status === 401) { window.location.href = '/login'; return; }
      const body = await res.json().catch(() => ({}));
      if (!res.ok) {
        setError(typeof body?.error === 'string' ? body.error : `แก้ผลไม่สำเร็จ (HTTP ${res.status})`);
        return;
      }
      onDone();
    } catch {
      setError('เชื่อมต่อเซิร์ฟเวอร์ไม่ได้ กรุณาลองใหม่');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="modal-backdrop" onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="modal" role="dialog" aria-modal="true" aria-labelledby="override-title" data-testid="override-dialog">
        <h2 id="override-title">แก้ผลรายการ #{target.id}</h2>
        <p className="muted">
          สถานะปัจจุบัน: {STATUS_LABEL[target.status] ?? target.status} ({target.status})
        </p>
        <p className="msg-preview">{target.message}</p>
        <form onSubmit={submit}>
          <label htmlFor="override-status">สถานะใหม่</label>
          <select id="override-status" ref={selectRef} data-testid="override-status"
            value={status} onChange={(e) => setStatus(e.target.value)}>
            {OVERRIDE_TARGETS.map((s) => (
              <option key={s} value={s}>{STATUS_LABEL[s]} ({s})</option>
            ))}
          </select>
          <label htmlFor="override-reason">เหตุผล (อย่างน้อย 10 ตัวอักษร)</label>
          <textarea id="override-reason" data-testid="override-reason" rows={3}
            value={reason} onChange={(e) => setReason(e.target.value)} />
          <div className="char-hint muted">{[...reason.trim()].length} ตัวอักษร</div>
          {error && <p className="error" role="alert" data-testid="override-error">{error}</p>}
          <div className="actions">
            <button type="button" className="btn ghost" onClick={onClose}>ยกเลิก</button>
            <button type="submit" className="btn primary" data-testid="override-submit" disabled={busy}>
              {busy ? 'กำลังบันทึก…' : 'บันทึกการแก้ผล'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
