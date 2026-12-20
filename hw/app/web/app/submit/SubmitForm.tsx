'use client';
// ฟอร์มส่งชุด · ตรวจ G1 G2 G3 G6 ที่ server · ถูกปฏิเสธแสดงเหตุผลใน submit-error (ไม่บันทึกรายการใด)
import { useState } from 'react';

function lineCount(text: string): number {
  if (text === '') return 0;
  return text.replace(/\r\n/g, '\n').split('\n').length;
}

export default function SubmitForm() {
  const [text, setText] = useState('');
  const [urgent, setUrgent] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [okMsg, setOkMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError(null);
    setOkMsg(null);
    try {
      const res = await fetch('/api/submit', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text, urgent }),
        cache: 'no-store',
      });
      if (res.status === 401) { window.location.href = '/login'; return; }
      const body = await res.json().catch(() => ({}));
      if (res.status === 201) {
        const n = Number(body?.count ?? 0);
        setOkMsg(`รับแล้ว ${n} ข้อความ${urgent ? ' (ด่วน)' : ''} · ชุดที่ ${body?.batch_id ?? '—'}`);
        setText('');
        return;
      }
      let msg = typeof body?.error === 'string' ? body.error : `ส่งไม่สำเร็จ (HTTP ${res.status})`;
      if (res.status === 429) {
        const header = Number(res.headers.get('Retry-After'));
        const minutes = Number(body?.retry_minutes) || (Number.isFinite(header) && header > 0 ? Math.ceil(header / 60) : 1);
        if (!msg.includes(String(minutes))) msg += ` · กรุณาลองใหม่ในอีก ${minutes} นาที`;
      }
      if (body?.rule) msg += ` [${body.rule}${body?.line ? ` บรรทัดที่ ${body.line}` : ''}]`;
      setError(msg);
    } catch {
      setError('เชื่อมต่อเซิร์ฟเวอร์ไม่ได้ กรุณาลองใหม่');
    } finally {
      setBusy(false);
    }
  }

  const n = lineCount(text);
  return (
    <form onSubmit={onSubmit}>
      <label htmlFor="submit-text">ข้อความ (บรรทัดละ 1 ข้อความ)</label>
      <textarea id="submit-text" data-testid="submit-text" rows={12} spellCheck={false}
        value={text} onChange={(e) => setText(e.target.value)}
        placeholder={'เช่น\nI want my money back\nwhere is my order'} />
      <div className="char-hint muted">{n} บรรทัด (สูงสุด 30)</div>
      <label className="check" htmlFor="submit-urgent">
        <input id="submit-urgent" type="checkbox" data-testid="submit-urgent"
          checked={urgent} onChange={(e) => setUrgent(e.target.checked)} />
        ด่วน (ลูกค้ารอสายอยู่ · ไม่เกิน 5 ข้อความ)
      </label>
      {error && <p className="error" role="alert" data-testid="submit-error">{error}</p>}
      {okMsg && (
        <p className="success" role="status" data-testid="submit-ok">
          {okMsg} · <a href="/results">ดูผล</a>
        </p>
      )}
      <div className="actions">
        <button type="submit" className="btn primary" data-testid="submit-send" disabled={busy}>
          {busy ? 'กำลังส่ง…' : 'ส่งข้อความ'}
        </button>
      </div>
    </form>
  );
}
