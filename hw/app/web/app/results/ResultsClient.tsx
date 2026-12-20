'use client';
// รายการผล · อ่าน GET /api/items ทุก 1 วินาที · 1 result-row ต่อ 1 รายการ (ไม่แบ่งหน้า)
import { memo, useCallback, useEffect, useRef, useState } from 'react';
import type { ItemRow } from '../../lib/api/items';
import OverrideDialog, { type OverrideTarget } from '../_components/OverrideDialog';
import StatusBadge from '../_components/StatusBadge';
import { fmtTime, isFinalStatus, statusText } from '../_lib/status';

const REFRESH_MS = 1000;

interface RowProps {
  it: ItemRow;
  sig: string;
  canOverride: boolean;
  canResend: boolean;
  onOverride: (t: OverrideTarget) => void;
  onResend: (id: number) => void;
  resendState?: string;
}

const Row = memo(function Row({ it, canOverride, canResend, onOverride, onResend, resendState }: RowProps) {
  const original = it.original_status ?? (isFinalStatus(it.status) ? it.status : '');
  const ov = it.override;
  return (
    <li
      className={`result-row s-${it.status.toLowerCase()}`}
      data-testid="result-row"
      data-id={it.id}
      data-batch={it.batch_id}
      data-item={it.item}
      data-unit={it.unit}
      data-urgent={it.urgent ? 'true' : 'false'}
      data-status={it.status}
      data-original-status={original}
      data-seq={it.seq ?? ''}
      data-attempts={it.attempts}
      data-upstream={it.upstream ?? ''}
      data-request-id={it.request_id ?? ''}
      data-category={it.category ?? ''}
      data-intent={it.intent ?? ''}
      data-conf-pct={it.conf_pct ?? ''}
    >
      <div className="row-head">
        <a className="id" href={`/results/${it.id}`}>#{it.id}</a>
        <span className="muted small">ชุด {it.batch_id} · ข้อที่ {it.item}</span>
        <span className="tag" title="หน่วยงาน">{it.unit}</span>
        {it.urgent ? <span className="tag urgent">ด่วน</span> : <span className="tag">ปกติ</span>}
        <span>สถานะ: <StatusBadge status={it.status} testId="row-status" /></span>
      </div>

      <p className="row-msg" data-testid="row-message">{it.message}</p>

      <dl className="row-fields">
        <div><dt>หมวด</dt><dd data-testid="row-category">{it.category ?? '—'}</dd></div>
        <div><dt>เจตนา</dt><dd data-testid="row-intent">{it.intent ?? '—'}</dd></div>
        <div><dt>ความมั่นใจ</dt><dd data-testid="row-conf">{it.conf_pct === null ? '—' : `${it.conf_pct}%`}</dd></div>
        <div><dt>ความยาวคำตอบร่าง</dt><dd>{it.reply_len === null ? '—' : `${it.reply_len} ตัวอักษร`}</dd></div>
      </dl>

      {ov && (
        <div className="row-override" data-testid="row-override"
          data-from-status={ov.from_status} data-to-status={ov.to_status} data-by={ov.by} data-at={ov.at}>
          <div>
            แก้ผลแล้ว: <strong>{statusText(ov.from_status)}</strong> → <strong>{statusText(ov.to_status)}</strong>
          </div>
          <div>สถานะเดิมจากระบบ: <strong>{statusText(original)}</strong></div>
          <div>ผู้แก้: <strong>{ov.by}</strong> · เวลา: {fmtTime(ov.at)}</div>
          <div>เหตุผล: {ov.reason}</div>
        </div>
      )}

      {it.status === 'ERROR' && it.error && (
        <div className="muted small">สาเหตุ: {it.error}</div>
      )}

      <div className="row-tech">
        <span>ลำดับหยิบ (seq): {it.seq ?? '—'}</span>
        <span>ส่งไป AI: {it.attempts}/3 ครั้ง</span>
        <span>upstream: {it.upstream || '—'}</span>
        <span>request id: {it.request_id || '—'}</span>
        <span>ส่งเมื่อ: {fmtTime(it.submitted_at)}</span>
      </div>

      <div className="row-actions">
        <a className="btn small ghost" href={`/results/${it.id}`}>ดูคำตอบร่าง</a>
        {canOverride && (
          <button type="button" className="btn small" data-testid="override-open"
            onClick={() => onOverride({ id: it.id, status: it.status, message: it.message })}>
            แก้ผล
          </button>
        )}
        {canResend && it.status === 'ERROR' && (
          <button type="button" className="btn small" data-testid="resend"
            disabled={resendState === 'busy'} onClick={() => onResend(it.id)}>
            {resendState === 'busy' ? 'กำลังส่ง…' : 'ส่งใหม่'}
          </button>
        )}
        {resendState && resendState !== 'busy' && (
          <span className="small" role="status" data-testid="resend-result">{resendState}</span>
        )}
      </div>
    </li>
  );
}, (a, b) => a.sig === b.sig && a.canOverride === b.canOverride && a.canResend === b.canResend
  && a.resendState === b.resendState && a.onOverride === b.onOverride && a.onResend === b.onResend);

export default function ResultsClient({
  initialItems, canOverride, canResend,
}: { initialItems: ItemRow[]; canOverride: boolean; canResend: boolean }) {
  const [items, setItems] = useState<ItemRow[]>(initialItems);
  const [updatedAt, setUpdatedAt] = useState<Date | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [target, setTarget] = useState<OverrideTarget | null>(null);
  const [flash, setFlash] = useState<string | null>(null);
  const [resend, setResend] = useState<Record<number, string>>({});
  const inFlight = useRef(false);

  const refresh = useCallback(async () => {
    if (inFlight.current) return;
    inFlight.current = true;
    try {
      const res = await fetch('/api/items', { cache: 'no-store' });
      if (res.status === 401 || res.status === 403) { window.location.href = '/login'; return; }
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const body = await res.json();
      if (Array.isArray(body?.items)) setItems(body.items as ItemRow[]);
      setUpdatedAt(new Date());
      setLoadError(null);
    } catch (e) {
      setLoadError(`อัปเดตไม่สำเร็จ (${(e as Error).message}) · จะลองใหม่อัตโนมัติ`);
    } finally {
      inFlight.current = false;
    }
  }, []);

  useEffect(() => {
    let stop = false;
    let timer: ReturnType<typeof setTimeout>;
    const loop = async () => {
      await refresh();
      if (!stop) timer = setTimeout(loop, REFRESH_MS);
    };
    timer = setTimeout(loop, REFRESH_MS);
    return () => { stop = true; clearTimeout(timer); };
  }, [refresh]);

  const openOverride = useCallback((t: OverrideTarget) => { setFlash(null); setTarget(t); }, []);
  const closeOverride = useCallback(() => setTarget(null), []);
  const overrideDone = () => {
    if (target) setFlash(`บันทึกการแก้ผลรายการ #${target.id} แล้ว`);
    setTarget(null);
    void refresh();
  };

  const doResend = useCallback(async (id: number) => {
    setResend((m) => ({ ...m, [id]: 'busy' }));
    let msg: string;
    try {
      const res = await fetch(`/api/items/${id}/resubmit`, { method: 'POST', cache: 'no-store' });
      if (res.status === 401) { window.location.href = '/login'; return; }
      const body = await res.json().catch(() => ({}));
      if (res.status === 201) msg = `ส่งใหม่แล้วเป็นรายการ #${body?.id ?? '—'}`;
      else {
        msg = typeof body?.error === 'string' ? body.error : `ส่งใหม่ไม่สำเร็จ (HTTP ${res.status})`;
        if (res.status === 429 && body?.retry_minutes && !msg.includes(String(body.retry_minutes))) msg += ` · ลองใหม่ในอีก ${body.retry_minutes} นาที`;
      }
    } catch {
      msg = 'เชื่อมต่อเซิร์ฟเวอร์ไม่ได้';
    }
    setResend((m) => ({ ...m, [id]: msg }));
    void refresh();
  }, [refresh]);

  const counts: Record<string, number> = {};
  for (const it of items) counts[it.status] = (counts[it.status] ?? 0) + 1;

  return (
    <>
      <div className="toolbar">
        <span data-testid="result-count" data-count={items.length}>ทั้งหมด {items.length} รายการ</span>
        <span className="muted small">
          {Object.entries(counts).map(([s, n]) => `${statusText(s)} ${n}`).join(' · ')}
        </span>
        <span className="spacer" />
        <span className="muted small" role="status">
          {updatedAt ? `อัปเดตล่าสุด ${updatedAt.toLocaleTimeString('th-TH', { hour12: false })}` : 'กำลังเชื่อมต่อ…'}
        </span>
      </div>
      {loadError && <p className="error" role="alert">{loadError}</p>}
      {flash && <p className="success" role="status" data-testid="override-ok">{flash}</p>}

      {items.length === 0 ? (
        <p className="card muted" data-testid="results-empty">ยังไม่มีรายการ</p>
      ) : (
        <ul className="result-list" data-testid="result-list">
          {items.map((it) => (
            <Row key={it.id} it={it} sig={JSON.stringify(it)}
              canOverride={canOverride} canResend={canResend}
              onOverride={openOverride} onResend={doResend} resendState={resend[it.id]} />
          ))}
        </ul>
      )}

      {target && <OverrideDialog target={target} onClose={closeOverride} onDone={overrideDone} />}
    </>
  );
}
