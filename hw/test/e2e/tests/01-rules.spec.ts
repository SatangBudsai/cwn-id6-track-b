// R1–R4 · G7 · ค่าขอบเสริม (TEST-PLAN หัวข้อ 3.1 · 3.2)
import { test } from '../lib/fixtures';
import { highlight, login, rowAttrs, submitUI, verdict, waitRowFinal, mark, type Check } from '../lib/helpers';

// ขั้นตอนร่วม: S0 → staff1 ส่ง 1 บรรทัด → รอจบ → อ่านแถวที่ /results
const SINGLE: { id: string; title: string; text: string; status: string; category?: string; conf?: string }[] = [
  { id: 'TC-R1-1', title: 'R1 ต่ำกว่าเส้น 75', text: '[[REFUND:74:120]] refund please', status: 'WARN', category: 'REFUND', conf: '74' },
  { id: 'TC-R1-2', title: 'R1 เท่ากับเส้น 75', text: '[[REFUND:75:120]] refund please', status: 'ALERT' },
  { id: 'TC-R1-3', title: 'R1 สูงกว่าเส้น 75', text: '[[REFUND:76:120]] refund please', status: 'ALERT' },
  { id: 'TC-R1-4', title: 'R1 หมวด CANCEL', text: '[[CANCEL:75:120]] cancellation fee', status: 'ALERT' },
  { id: 'TC-R1-5', title: 'R1 หมวด PAYMENT', text: '[[PAYMENT:75:120]] card declined', status: 'ALERT' },
  { id: 'TC-R2-1', title: 'R2 ต่ำกว่าเส้น 60', text: '[[ORDER:59:120]] where is it', status: 'WARN' },
  { id: 'TC-R2-2', title: 'R2 เท่ากับเส้น 60', text: '[[ORDER:60:120]] where is it', status: 'OK' },
  { id: 'TC-R2-3', title: 'R2 สูงกว่าเส้น 60', text: '[[ORDER:61:120]] where is it', status: 'OK' },
  { id: 'TC-R3-1', title: 'R3 ต่ำกว่าเส้น 20', text: '[[ORDER:90:19]] where is it', status: 'WARN' },
  { id: 'TC-R3-2', title: 'R3 เท่ากับเส้น 20', text: '[[ORDER:90:20]] where is it', status: 'OK' },
  { id: 'TC-R3-3', title: 'R3 สูงกว่าเส้น 20', text: '[[ORDER:90:21]] where is it', status: 'OK' },
  { id: 'TC-R4-1', title: 'R4 L = 4', text: 'help', status: 'INVALID' },
  { id: 'TC-R4-2', title: 'R4 L = 5', text: 'helps', status: 'OK' },
  { id: 'TC-R4-3', title: 'R4 L = 6', text: 'help!!', status: 'OK' },
  { id: 'TC-R4-4', title: 'R4 หมวดนอกรายการ', text: '[[BILLING:90:120]] refund please', status: 'INVALID', category: 'BILLING' },
  { id: 'TC-PRI-1', title: 'G7 R1 ชนกับ R3', text: '[[PAYMENT:90:10]] card declined', status: 'ALERT' },
  { id: 'TC-PRI-2', title: 'G7 R1 ชนกับ R4', text: '[[REFUND:90:120]] hi', status: 'INVALID' },
  { id: 'TC-R4-5', title: 'หมวดตัวพิมพ์เล็ก', text: '[[refund:90:120]] refund please', status: 'ALERT', category: 'REFUND' },
];

for (const c of SINGLE) {
  test(`${c.id} ${c.title}`, async ({ page }) => {
    await login(page, 'staff1');
    mark('ส่งข้อความ');
    const r = await submitUI(page, c.text);
    if (r.status !== 201) throw new Error(`ส่งไม่ได้ HTTP ${r.status}`);
    await page.goto('/results');
    const row = await waitRowFinal(page, r.ids[0]);
    const a = await rowAttrs(row);
    await highlight(row);
    const checks: Check[] = [
      { label: 'ข้อความ', expected: c.text, actual: a['@message'] },
      { label: 'data-status', expected: c.status, actual: a.status },
      { label: 'data-original-status', expected: c.status, actual: a['original-status'] },
      { label: 'คำกำกับสถานะ (row-status)', expected: 'มีคำ', actual: a['@status-text'] || '(ว่าง)', ok: a['@status-text'].length > 0 },
    ];
    if (c.category) checks.push({ label: 'row-category', expected: c.category, actual: a['@category'] });
    if (c.conf) {
      checks.push({ label: 'row-conf', expected: `${c.conf}%`, actual: a['@conf'] });
      checks.push({ label: 'row-intent', expected: 'ไม่ว่าง', actual: a['@intent'], ok: a['@intent'] !== '' && a['@intent'] !== '—' });
    }
    await verdict(page, `${c.text} → ${c.status}`, checks);
  });
}

test('TC-R4-6 ตัดช่องว่างหัวท้ายก่อนนับ L', async ({ page }) => {
  await login(page, 'staff1');
  const lines = ['  helps  ', '  help  ', '[[ORDER:90:120]]   help  '];
  const expected = ['OK', 'INVALID', 'INVALID'];
  mark('ส่ง 3 บรรทัด');
  const r = await submitUI(page, lines.join('\n'));
  if (r.status !== 201) throw new Error(`ส่งไม่ได้ HTTP ${r.status}`);
  await page.goto('/results');
  const checks: Check[] = [];
  for (let i = 0; i < 3; i++) {
    const row = await waitRowFinal(page, r.ids[i]);
    const a = await rowAttrs(row);
    checks.push({ label: `บรรทัด ${i + 1} "${lines[i].replace(/ /g, '␣')}"`, expected: expected[i], actual: a.status });
  }
  await highlight(page.locator('[data-testid=result-list]'));
  await verdict(page, 'ตัดช่องว่างหัวท้ายก่อนนับ L', checks);
});

test('TC-RX-1 ค่าขอบเสริมของ R1–R3', async ({ page }) => {
  await login(page, 'staff1');
  const data: [string, string][] = [
    ['[[CANCEL:74:120]] cancellation fee', 'WARN'],
    ['[[PAYMENT:74:120]] card declined', 'WARN'],
    ['[[ACCOUNT:59:120]] reset my password', 'WARN'],
    ['[[REFUND:74:19]] refund please', 'WARN'],
    ['[[ORDER:90:0]] where is it', 'WARN'],
    ['[[ORDER:0:120]] where is it', 'WARN'],
    ['[[ORDER:100:120]] where is it', 'OK'],
  ];
  mark('ส่ง 7 บรรทัด');
  const r = await submitUI(page, data.map((d) => d[0]).join('\n'));
  if (r.status !== 201) throw new Error(`ส่งไม่ได้ HTTP ${r.status}`);
  await page.goto('/results');
  const checks: Check[] = [];
  for (let i = 0; i < data.length; i++) {
    const row = await waitRowFinal(page, r.ids[i]);
    const a = await rowAttrs(row);
    checks.push({ label: `${a.item}. ${data[i][0]}`, expected: data[i][1], actual: a.status });
  }
  await page.locator('[data-testid=result-list]').evaluate((el) => el.scrollIntoView());
  await verdict(page, 'ค่าขอบเสริม R1 R2 R3', checks);
});

