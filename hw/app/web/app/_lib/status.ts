// คำกำกับสถานะภาษาไทย (NFR-07 · สถานะมีคำกำกับเสมอ ไม่ใช้สีอย่างเดียว)
// ใช้ได้ทั้ง server และ client component

export const STATUS_LABEL: Record<string, string> = {
  QUEUED: 'รอคิว',
  PROCESSING: 'กำลังประมวลผล',
  OK: 'ปกติ',
  WARN: 'ต้องตรวจ',
  ALERT: 'จัดการทันที',
  INVALID: 'ใช้ไม่ได้',
  ERROR: 'ผิดพลาด',
  OVERRIDDEN: 'แก้ผลแล้ว',
};

export const ROLE_LABEL: Record<string, string> = {
  submitter: 'ผู้ส่งงาน',
  reviewer: 'ผู้ตรวจทาน',
  admin: 'ผู้ดูแลระบบ',
};

/** สถานะที่ผู้ตรวจทานแก้ไปได้ (G8) */
export const OVERRIDE_TARGETS = ['OK', 'WARN', 'ALERT', 'INVALID'] as const;

export const isFinalStatus = (s: string | null | undefined) => !!s && s !== 'QUEUED' && s !== 'PROCESSING';

export function statusText(s: string | null | undefined): string {
  if (!s) return '—';
  return `${STATUS_LABEL[s] ?? s} (${s})`;
}

const TH_TIME = new Intl.DateTimeFormat('th-TH', {
  timeZone: 'Asia/Bangkok',
  year: 'numeric', month: 'short', day: 'numeric',
  hour: '2-digit', minute: '2-digit', second: '2-digit',
  hour12: false,
});

/** เวลาแบบไทย (Asia/Bangkok) */
export function fmtTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? String(iso) : TH_TIME.format(d);
}
