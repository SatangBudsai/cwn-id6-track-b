// ป้ายสถานะ: มีคำกำกับภาษาไทยและรหัสสถานะเสมอ (สีเป็นแค่ส่วนเสริม)
import { STATUS_LABEL } from '../_lib/status';

export default function StatusBadge({ status, testId }: { status: string | null | undefined; testId?: string }) {
  const s = status || '';
  return (
    <span className={`badge st-${s.toLowerCase() || 'none'}`} data-testid={testId} data-value={s}>
      {s ? (
        <>
          {STATUS_LABEL[s] ?? s} <small>({s})</small>
        </>
      ) : (
        '—'
      )}
    </span>
  );
}
