'use client';
// รายละเอียดรายการ · เปิด EventSource ที่ /api/items/<id>/stream
//   snapshot {draft, ttft_ms, status} → แทนข้อความเดิม · draft {delta, ttft_ms} → ต่อท้าย · done {status, ttft_ms} → สถานะสุดท้าย
// reply-draft มี data-ttft-ms เป็นจำนวนเต็ม (ว่างจนกว่าจะได้ chunk แรก)
import { useCallback, useEffect, useRef, useState } from 'react';
import type { ItemRow } from '../../../lib/api/items';
import OverrideDialog from '../../_components/OverrideDialog';
import StatusBadge from '../../_components/StatusBadge';
import { fmtTime, isFinalStatus, statusText } from '../../_lib/status';

type Item = ItemRow & { draft: string };
interface Override { id: number; from_status: string; to_status: string; reason: string; by: string; at: string }

const toInt = (v: unknown): number | null => {
  const n = Number(v);
  return v === null || v === undefined || v === '' || !Number.isFinite(n) ? null : Math.trunc(n);
};

export default function DetailClient({
  initialItem, initialOverrides, canOverride, canResend,
}: { initialItem: Item; initialOverrides: Override[]; canOverride: boolean; canResend: boolean }) {
  const id = initialItem.id;
  const [item, setItem] = useState<Item>(initialItem);
  const [overrides, setOverrides] = useState<Override[]>(initialOverrides);
  const [draft, setDraft] = useState<string>(initialItem.draft ?? '');
  const [ttft, setTtft] = useState<number | null>(initialItem.ttft_ms);
  const [streamStatus, setStreamStatus] = useState<string>(initialItem.status);
  const [conn, setConn] = useState<'connecting' | 'open' | 'done' | 'error'>(isFinalStatus(initialItem.status) ? 'done' : 'connecting');
  const [showOverride, setShowOverride] = useState(false);
  const [flash, setFlash] = useState<string | null>(null);
  const [resendMsg, setResendMsg] = useState<string | null>(null);
  const [resendBusy, setResendBusy] = useState(false);
  const draftRef = useRef(draft);

  const reload = useCallback(async () => {
    try {
      const res = await fetch(`/api/items/${id}`, { cache: 'no-store' });
      if (res.status === 401 || res.status === 403) { window.location.href = '/login'; return; }
      if (!res.ok) return;
      const body = await res.json();
      if (body?.item) setItem(body.item as Item);
      if (Array.isArray(body?.overrides)) setOverrides(body.overrides);
    } catch { /* ลองใหม่รอบถัดไป */ }
  }, [id]);

  // SSE คำตอบร่าง
  useEffect(() => {
    const es = new EventSource(`/api/items/${id}/stream`);
    const setText = (t: string) => { draftRef.current = t; setDraft(t); };
    es.onopen = () => setConn((c) => (c === 'done' ? c : 'open'));
    es.addEventListener('snapshot', (e) => {
      try {
        const d = JSON.parse((e as MessageEvent).data);
        setText(typeof d.draft === 'string' ? d.draft : '');
        if (toInt(d.ttft_ms) !== null) setTtft(toInt(d.ttft_ms));
        if (typeof d.status === 'string') setStreamStatus(d.status);
      } catch { /* ข้าม event ที่อ่านไม่ได้ */ }
    });
    es.addEventListener('draft', (e) => {
      try {
        const d = JSON.parse((e as MessageEvent).data);
        if (typeof d.delta === 'string' && d.delta) setText(draftRef.current + d.delta);
        if (toInt(d.ttft_ms) !== null) setTtft(toInt(d.ttft_ms));
        setStreamStatus((s) => (isFinalStatus(s) ? s : 'PROCESSING'));
      } catch { /* ข้าม */ }
    });
    es.addEventListener('done', (e) => {
      try {
        const d = JSON.parse((e as MessageEvent).data);
        if (toInt(d.ttft_ms) !== null) setTtft(toInt(d.ttft_ms));
        if (typeof d.status === 'string') setStreamStatus(d.status);
      } catch { /* ข้าม */ }
      setConn('done');
      es.close();
      void reload();
    });
    es.onerror = () => {
      // EventSource ต่อใหม่เอง (server ส่ง snapshot ให้ทุกครั้งที่ต่อ) · ถ้าปิดถาวรแสดงข้อความ
      if (es.readyState === EventSource.CLOSED) setConn((c) => (c === 'done' ? c : 'error'));
    };
    return () => es.close();
  }, [id, reload]);

  // ข้อมูลอื่นของรายการ (หมวด เจตนา seq attempts) ระหว่างที่ยังไม่จบ
  useEffect(() => {
    if (conn === 'done') return;
    const t = setInterval(reload, 1000);
    return () => clearInterval(t);
  }, [conn, reload]);

  async function doResend() {
    setResendBusy(true);
    setResendMsg(null);
    try {
      const res = await fetch(`/api/items/${id}/resubmit`, { method: 'POST', cache: 'no-store' });
      const body = await res.json().catch(() => ({}));
      if (res.status === 201) setResendMsg(`ส่งใหม่แล้วเป็นรายการ #${body?.id}`);
      else setResendMsg(typeof body?.error === 'string' ? body.error : `ส่งใหม่ไม่สำเร็จ (HTTP ${res.status})`);
    } catch {
      setResendMsg('เชื่อมต่อเซิร์ฟเวอร์ไม่ได้');
    } finally {
      setResendBusy(false);
    }
  }

  // สถานะสุดท้ายแสดงเมื่อได้ event done แล้วเท่านั้น (done มาหลัง draft ตัวสุดท้ายเสมอ)
  let status: string;
  if (conn === 'done' || conn === 'error') status = isFinalStatus(item.status) ? item.status : streamStatus;
  else if (!isFinalStatus(streamStatus)) status = streamStatus;
  else status = isFinalStatus(item.status) ? 'PROCESSING' : item.status;
  const original = item.original_status ?? (isFinalStatus(item.status) ? item.status : '');
  const connText = {
    connecting: 'กำลังเชื่อมต่อสตรีม…',
    open: 'กำลังรับคำตอบร่าง…',
    done: 'คำตอบร่างครบแล้ว',
    error: 'การเชื่อมต่อสตรีมหลุด · กรุณาโหลดหน้าใหม่',
  }[conn];

  return (
    <div className="stack">
      <div>
        <a href="/results">← กลับไปหน้าผล</a>
        <h1>รายการ #{item.id}</h1>
        <div className="row-head">
          <span>สถานะ: <StatusBadge status={status} testId="item-status" /></span>
          <span className="tag">{item.unit}</span>
          {item.urgent ? <span className="tag urgent">ด่วน</span> : <span className="tag">ปกติ</span>}
          <span className="muted small">ชุด {item.batch_id} · ข้อที่ {item.item}</span>
        </div>
      </div>

      <section className="card">
        <h2>ข้อความลูกค้า</h2>
        <p className="row-msg" data-testid="item-message">{item.message}</p>
      </section>

      <section className="card">
        <h2>คำตอบร่าง</h2>
        <p className="muted small" role="status" data-testid="stream-state" data-state={conn}>
          {connText}
          {ttft !== null && ` · คำแรกมาถึงใน ${ttft} ms`}
        </p>
        <pre className="reply-draft" data-testid="reply-draft" data-ttft-ms={ttft ?? ''}
          data-status={status} data-length={[...draft].length} aria-live="polite">{draft}</pre>
      </section>

      <section className="card">
        <h2>ผลการจัดหมวด</h2>
        <dl className="kv">
          <dt>หมวด</dt><dd data-testid="item-category">{item.category ?? '—'}</dd>
          <dt>เจตนา</dt><dd data-testid="item-intent">{item.intent ?? '—'}</dd>
          <dt>ความมั่นใจ</dt><dd data-testid="item-conf">{item.conf_pct === null ? '—' : `${item.conf_pct}%`}</dd>
          <dt>ความยาวคำตอบร่าง</dt><dd>{item.reply_len === null ? '—' : `${item.reply_len} ตัวอักษร`}</dd>
          <dt>สถานะเดิมจากระบบ</dt><dd>{statusText(original || null)}</dd>
          <dt>ลำดับหยิบ (seq)</dt><dd>{item.seq ?? '—'}</dd>
          <dt>ส่งไป AI</dt><dd>{item.attempts}/3 ครั้ง</dd>
          <dt>upstream</dt><dd>{item.upstream || '—'}</dd>
          <dt>request id</dt><dd>{item.request_id || '—'}</dd>
          <dt>ส่งเมื่อ</dt><dd>{fmtTime(item.submitted_at)}</dd>
          <dt>เสร็จเมื่อ</dt><dd>{fmtTime(item.finished_at)}</dd>
          {item.error && (<><dt>สาเหตุที่ผิดพลาด</dt><dd>{item.error}</dd></>)}
        </dl>
        {flash && <p className="success" role="status">{flash}</p>}
        <div className="actions">
          {canOverride && (
            <button type="button" className="btn" data-testid="override-open" onClick={() => { setFlash(null); setShowOverride(true); }}>
              แก้ผล
            </button>
          )}
          {canResend && item.status === 'ERROR' && (
            <button type="button" className="btn" data-testid="resend" disabled={resendBusy} onClick={doResend}>
              {resendBusy ? 'กำลังส่ง…' : 'ส่งใหม่'}
            </button>
          )}
        </div>
        {resendMsg && <p className="small" role="status" data-testid="resend-result">{resendMsg}</p>}
      </section>

      <section className="card">
        <h2>ประวัติการแก้ผล</h2>
        {overrides.length === 0 ? (
          <p className="muted">ยังไม่มีการแก้ผล</p>
        ) : (
          <ol className="history" data-testid="override-history">
            {overrides.map((o) => (
              <li key={o.id} data-from-status={o.from_status} data-to-status={o.to_status} data-by={o.by}>
                {statusText(o.from_status)} → {statusText(o.to_status)} · โดย <strong>{o.by}</strong> · {fmtTime(o.at)}
                <br />เหตุผล: {o.reason}
              </li>
            ))}
          </ol>
        )}
      </section>

      {showOverride && (
        <OverrideDialog
          target={{ id: item.id, status: item.status, message: item.message }}
          onClose={() => setShowOverride(false)}
          onDone={() => { setShowOverride(false); setFlash('บันทึกการแก้ผลแล้ว'); void reload(); }}
        />
      )}
    </div>
  );
}
