// สตรีม SSE และหน้าผล (TEST-PLAN หัวข้อ 3.1 TC-SSE-1 · 3.5 TC-UI-1–3 · TC-SSE-2)
import { test, expect } from '../lib/fixtures';
import {
  allRows, apiAs, FINAL, highlight, login, mark, rowAttrs, rowById, setPaused, sleep, submitMany, submitUI,
  verdict, waitFinalApi, type Check,
} from '../lib/helpers';

// นับ event ของ EventSource ในหน้า (snapshot · draft · done) ตามลำดับที่ได้รับ
const SSE_SPY = () => {
  const w = window as any;
  w.__sse = [];
  const ES = w.EventSource;
  function Spy(this: any, url: string, opts?: any) {
    const es = new ES(url, opts);
    for (const t of ['snapshot', 'draft', 'done']) es.addEventListener(t, () => w.__sse.push(t));
    return es;
  }
  Spy.prototype = ES.prototype;
  Object.assign(Spy, { CONNECTING: 0, OPEN: 1, CLOSED: 2 });
  w.EventSource = Spy;
};

// อ่าน data-length และ data-status ของ reply-draft ทุก 20 ms จนได้สถานะสุดท้าย
const SAMPLER = (final: string[]) => new Promise<{ len: number; st: string; t: number }[]>((resolve) => {
  const out: { len: number; st: string; t: number }[] = [];
  let last = '';
  const t0 = performance.now();
  const iv = setInterval(() => {
    const el = document.querySelector('[data-testid=reply-draft]') as HTMLElement | null;
    if (!el) return;
    const len = Number(el.dataset.length ?? 0);
    const st = el.dataset.status ?? '';
    const key = `${len}|${st}`;
    if (key !== last) { out.push({ len, st, t: Math.round(performance.now() - t0) }); last = key; }
    if (final.includes(st) || performance.now() - t0 > 30_000) { clearInterval(iv); resolve(out); }
  }, 20);
});

test('TC-SSE-1 สตรีมคำตอบร่าง', async ({ page }) => {
  await page.addInitScript(SSE_SPY);
  await setPaused(true);
  await login(page, 'staff1');
  const r = await submitUI(page, '[[ORDER:90:120]] where is it');
  expect(r.status).toBe(201);
  const id = r.ids[0];
  const streamResp = page.waitForResponse((res) => res.url().includes(`/api/items/${id}/stream`));
  await page.goto(`/results/${id}`);
  const ct = (await streamResp).headers()['content-type'] ?? '';
  await expect(page.getByTestId('reply-draft')).toBeAttached();
  const sampling = page.evaluate(SAMPLER, FINAL);
  mark('เปิด Dispatcher');
  await setPaused(false);
  const samples = await sampling;
  let increases = 0;
  for (let i = 1; i < samples.length; i++) if (samples[i].len > samples[i - 1].len && !FINAL.includes(samples[i].st)) increases++;
  const draft = page.getByTestId('reply-draft');
  await expect(draft).toHaveAttribute('data-length', '120', { timeout: 5000 }).catch(() => {});
  const ttft = (await draft.getAttribute('data-ttft-ms')) ?? '';
  const sse: string[] = await page.evaluate(() => (window as any).__sse);
  const firstDone = sse.indexOf('done');
  const draftsBeforeDone = (firstDone < 0 ? sse : sse.slice(0, firstDone)).filter((t) => t === 'draft').length;
  await highlight(draft);
  const checks: Check[] = [
    { label: 'ครั้งที่ data-length เพิ่มก่อนสถานะสุดท้าย', expected: '≥ 3', actual: increases, ok: increases >= 3 },
    { label: 'ลำดับความยาวที่เห็น', expected: '—', actual: samples.map((s) => s.len).filter((v, i, a) => a.indexOf(v) === i).join(','), ok: true },
    { label: 'สถานะสุดท้าย (data-status)', expected: 'OK', actual: await draft.getAttribute('data-status') },
    { label: 'ความยาวสุดท้าย (data-length)', expected: '120', actual: await draft.getAttribute('data-length') },
    { label: 'data-ttft-ms', expected: 'จำนวนเต็ม > 0', actual: ttft, ok: /^[1-9][0-9]*$/.test(ttft) },
    { label: 'content-type ของ /stream', expected: 'text/event-stream', actual: ct, ok: ct.includes('text/event-stream') },
    { label: 'event draft ก่อน done', expected: '≥ 3', actual: `${draftsBeforeDone} (done ${firstDone >= 0 ? 'มี' : 'ไม่มี'})`, ok: draftsBeforeDone >= 3 && firstDone >= 0 },
  ];
  await verdict(page, 'reply-draft ยาวขึ้นระหว่างสตรีม', checks, 2000);
});

test('TC-SSE-2 เปิดหน้ารายละเอียดกลางคัน', async ({ page }) => {
  await setPaused(true);
  await login(page, 'staff1');
  const r = await submitUI(page, '[[ORDER:90:600]] long draft please');
  expect(r.status).toBe(201);
  const id = r.ids[0];
  await setPaused(false);
  await sleep(1500);
  mark('เปิดหน้ารายละเอียดกลางคัน');
  await page.goto(`/results/${id}`);
  const draft = page.getByTestId('reply-draft');
  await expect.poll(async () => Number(await draft.getAttribute('data-length')), { timeout: 2000, intervals: [50] }).toBeGreaterThan(0).catch(() => {});
  const len1 = Number(await draft.getAttribute('data-length'));
  await sleep(1000);
  const len2 = Number(await draft.getAttribute('data-length'));
  mark('1 วินาทีต่อมา');
  await expect(draft).toHaveAttribute('data-status', /^(OK|WARN|ALERT|INVALID|ERROR)$/, { timeout: 30_000 });
  await expect(draft).toHaveAttribute('data-length', '600', { timeout: 3000 }).catch(() => {});
  const text = (await draft.textContent()) ?? '';
  const ttft = (await draft.getAttribute('data-ttft-ms')) ?? '';
  await highlight(draft);
  await verdict(page, 'เปิดกลางคันได้ส่วนที่มาแล้ว', [
    { label: 'ความยาวทันทีที่เปิด', expected: '> 0', actual: len1, ok: len1 > 0 },
    { label: 'ความยาวอีก 1 วินาที', expected: `> ${len1}`, actual: len2, ok: len2 > len1 },
    { label: 'ความยาวสุดท้าย', expected: '600', actual: await draft.getAttribute('data-length') },
    { label: 'ข้อความเป็น x ล้วน', expected: 'x×600', actual: /^x+$/.test(text) ? `x×${text.length}` : text.slice(0, 40), ok: /^x{600}$/.test(text) },
    { label: 'data-ttft-ms', expected: 'จำนวนเต็ม > 0', actual: ttft, ok: /^[1-9][0-9]*$/.test(ttft) },
    { label: 'สถานะสุดท้าย', expected: 'OK', actual: await draft.getAttribute('data-status') },
  ], 2000);
});

test('TC-UI-1 แถวผลครบและอัปเดตเอง', async ({ page }) => {
  await setPaused(true);
  await login(page, 'staff1');
  const r = await submitUI(page, '[[REFUND:90:120]] refund please');
  expect(r.status).toBe(201);
  const id = r.ids[0];
  await page.goto('/results');
  await page.evaluate(() => { (window as any).__noReload = 'same-page'; });
  const row = rowById(page, id);
  await expect(row).toBeVisible();
  const q = await rowAttrs(row);
  await highlight(row, '#e90');
  await verdict(page, 'ขณะค้างในคิว', [
    { label: 'data-status', expected: 'QUEUED', actual: q.status },
    { label: 'data-seq', expected: '(ว่าง)', actual: q.seq === '' ? '(ว่าง)' : q.seq },
    { label: 'data-attempts', expected: '0', actual: q.attempts },
  ], 1500);
  await setPaused(false);
  await expect(row).toHaveAttribute('data-status', 'ALERT', { timeout: 10_000 });
  const a = await rowAttrs(row);
  const same = await page.evaluate(() => (window as any).__noReload);
  await highlight(row);
  await verdict(page, 'เปลี่ยนเป็น ALERT โดยไม่รีโหลด', [
    { label: 'ไม่รีโหลดหน้า', expected: 'same-page', actual: same },
    { label: 'data-status', expected: 'ALERT', actual: a.status },
    { label: 'ข้อความต้นฉบับ', expected: '[[REFUND:90:120]] refund please', actual: a['@message'] },
    { label: 'row-category', expected: 'REFUND', actual: a['@category'] },
    { label: 'row-intent', expected: 'ไม่ว่าง', actual: a['@intent'], ok: !!a['@intent'] && a['@intent'] !== '—' },
    { label: 'row-conf', expected: '90%', actual: a['@conf'] },
    { label: 'สถานะเป็นคำ (row-status)', expected: 'มีคำ', actual: a['@status-text'], ok: a['@status-text'].length > 0 },
    { label: 'data-item', expected: '1', actual: a.item },
    { label: 'data-unit', expected: 'U1', actual: a.unit },
    { label: 'data-urgent', expected: 'false', actual: a.urgent },
    { label: 'data-original-status', expected: 'ALERT', actual: a['original-status'] },
    { label: 'data-seq', expected: '1', actual: a.seq },
    { label: 'data-attempts', expected: '1', actual: a.attempts },
    { label: 'data-upstream', expected: 'ไม่ว่าง', actual: a.upstream, ok: a.upstream !== '' },
    { label: 'data-request-id', expected: 'ไม่ว่าง', actual: a['request-id'], ok: a['request-id'] !== '' },
  ], 2000);
});

test('TC-UI-2 300 แถวในหน้าเดียว', async ({ page }) => {
  const s1 = await apiAs('staff1');
  const lines = Array.from({ length: 300 }, (_, i) => `where is it r${i + 1}`);
  await submitMany(s1, lines, 30);
  await s1.dispose();
  await login(page, 'staff1');
  mark('เปิด /results');
  const t0 = Date.now();
  await page.goto('/results');
  await page.locator('[data-testid=result-row]').first().waitFor();
  const loadMs = Date.now() - t0;
  await expect(page.locator('[data-testid=result-row]')).toHaveCount(300, { timeout: 10_000 }).catch(() => {});
  const rows = await allRows(page);
  const pager = await page.locator('nav[aria-label*="page" i], .pagination, [data-testid*=page]').count();
  await highlight(page.locator('[data-testid=result-row]').first());
  await verdict(page, 'แถวแรก', [
    { label: 'จำนวน result-row', expected: '300', actual: rows.length },
    { label: 'แถวแรก', expected: 'where is it r300', actual: rows[0]?.['@message'] },
    { label: 'เวลาโหลดถึงแถวแรก (ms)', expected: '≤ 5000', actual: loadMs, ok: loadMs <= 5000 },
    { label: 'ตัวแบ่งหน้า', expected: '0', actual: pager },
  ], 1500, false);
  await page.locator('[data-testid=result-row]').last().scrollIntoViewIfNeeded();
  await highlight(page.locator('[data-testid=result-row]').last());
  await verdict(page, 'เลื่อนถึงแถวสุดท้าย', [
    { label: 'จำนวน result-row', expected: '300', actual: rows.length },
    { label: 'แถวแรก', expected: 'where is it r300', actual: rows[0]?.['@message'] },
    { label: 'แถวสุดท้าย', expected: 'where is it r1', actual: rows[rows.length - 1]?.['@message'] },
    { label: 'เวลาโหลดถึงแถวแรก (ms)', expected: '≤ 5000', actual: loadMs, ok: loadMs <= 5000 },
    { label: 'ตัวแบ่งหน้า', expected: '0', actual: pager },
  ], 1800);
});
