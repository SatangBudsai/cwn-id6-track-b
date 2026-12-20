// /results/<id> · FR-07 · reply-draft (data-ttft-ms) แสดงค่าของ reply ผ่าน SSE ระหว่างที่โมเดลยังตอบ
// สิทธิ์ (G12): รายการของหน่วยงานอื่น หรือบทบาทที่ดูผลไม่ได้ → /login · ไม่พบ → 404
import { notFound, redirect } from 'next/navigation';
import { can, canViewItem } from '../../../lib/rules';
import { getItemRaw, listOverrides } from '../../../lib/api/items';
import { requirePage } from '../../_lib/auth';
import DetailClient from './DetailClient';

export const dynamic = 'force-dynamic';

export default async function ItemPage({ params }: { params: Promise<{ id: string }> }) {
  const { id: raw } = await params;
  const user = await requirePage(`/results/${raw}`);
  if (!/^\d{1,15}$/.test(raw) || Number(raw) <= 0) notFound();
  const id = Number(raw);
  const item = await getItemRaw(id);
  if (!item) notFound();
  if (!canViewItem(user, item.unit)) redirect('/login');
  const overrides = await listOverrides(id);
  return (
    <DetailClient
      initialItem={item}
      initialOverrides={overrides as DetailOverride[]}
      canOverride={can(user.role, 'override')}
      canResend={can(user.role, 'resend')}
    />
  );
}

type DetailOverride = { id: number; from_status: string; to_status: string; reason: string; by: string; at: string };
