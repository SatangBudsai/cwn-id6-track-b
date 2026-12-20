// GET /api/items/<id>/stream · SSE คำตอบร่าง (DESIGN 5.3 · 6.8 · FR-07)
//
// ตรวจสิทธิ์ตาม G12 ก่อนเปิดสตรีม: 401 ยังไม่ล็อกอิน · 403 บทบาทผิด/หน่วยงานอื่น · 404 ไม่พบ
// event:
//   snapshot  {"draft","ttft_ms","status","attempts"} ตอนเปิด และเมื่อคำตอบร่างถูกล้าง (ลองใหม่ตาม G5) → ให้แทนที่ข้อความเดิม
//   draft     {"delta","ttft_ms"} ส่วนที่เพิ่มของ reply → ต่อท้าย
//   done      {"status","ttft_ms","attempts"} สถานะสุดท้าย ส่งหลัง draft ตัวสุดท้ายเสมอ แล้วปิดสตรีม
// แหล่งข้อมูล: EventEmitter ใน globalThis (lib/bus.ts) + อ่าน items.draft/status จาก DB ทุก 300 ms เผื่อพลาด event
// ส่ง comment ทุก 15 วินาทีกันการเชื่อมต่อหลุด
import { canViewItem } from '../../../../../lib/rules';
import { onItem, type ItemEvent } from '../../../../../lib/bus';
import { forbidden, notFound, parseId, requireAction } from '../../../../../lib/api/http';
import { q } from '../../../../../lib/api/db';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

const POLL_MS = 300;
const HEARTBEAT_MS = 15_000;
const isFinal = (s: string) => s !== 'QUEUED' && s !== 'PROCESSING';

interface Row { unit: string; draft: string; ttft_ms: number | null; status: string; attempts: number }

async function readRow(id: number): Promise<Row | null> {
  const rows = await q<Row>('SELECT unit, draft, ttft_ms, status, attempts FROM items WHERE id = $1', [id]);
  return rows[0] ?? null;
}

export async function GET(req: Request, { params }: { params: Promise<{ id: string }> }): Promise<Response> {
  const auth = await requireAction(req, 'view_results');
  if (auth.res) return auth.res;
  const id = parseId((await params).id);
  if (id === null) return notFound();
  const first = await readRow(id);
  if (!first) return notFound();
  if (!canViewItem(auth.user, first.unit)) return forbidden();

  const enc = new TextEncoder();
  let closed = false;
  const cleanups: (() => void)[] = [];
  const close = () => {
    if (closed) return;
    closed = true;
    for (const f of cleanups.splice(0)) { try { f(); } catch { /* ignore */ } }
  };

  const stream = new ReadableStream<Uint8Array>({
    start(ctrl) {
      const write = (s: string) => {
        if (closed) return;
        try { ctrl.enqueue(enc.encode(s)); } catch { close(); }
      };
      const send = (event: string, data: unknown) => write(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`);
      const finish = () => {
        if (closed) return;
        close();
        try { ctrl.close(); } catch { /* ignore */ }
      };

      let sent = first.draft ?? '';     // ข้อความร่างที่ client มีแล้ว
      let ttft: number | null = first.ttft_ms;
      let ending = false;
      let busActive = false;            // ได้ event จาก Dispatcher แล้วหรือไม่
      let seenAttempts = first.attempts;

      /** ทำให้ client มี `text` · ต่อท้ายได้ → draft · ไม่ต่อกัน (ถูกล้าง) → snapshot ใหม่ */
      const syncTo = (text: string, status: string, attempts: number) => {
        if (text === sent) return;
        if (text.startsWith(sent)) {
          send('draft', { delta: text.slice(sent.length), ttft_ms: ttft });
        } else {
          send('snapshot', { draft: text, ttft_ms: ttft, status, attempts });
        }
        sent = text;
      };

      /** อ่าน DB ครั้งสุดท้ายเพื่อส่ง draft ที่เหลือ แล้วส่ง done */
      const end = async () => {
        if (ending || closed) return;
        ending = true;
        try {
          const r = await readRow(id);
          if (r) {
            if (r.ttft_ms !== null) ttft = r.ttft_ms;
            syncTo(r.draft ?? '', r.status, r.attempts);
            send('done', { status: r.status, ttft_ms: ttft, attempts: r.attempts });
          }
        } finally {
          finish();
        }
      };

      send('snapshot', { draft: sent, ttft_ms: ttft, status: first.status, attempts: first.attempts });
      if (isFinal(first.status)) { send('done', { status: first.status, ttft_ms: ttft, attempts: first.attempts }); finish(); return; }

      cleanups.push(onItem(id, (ev: ItemEvent) => {
        if (closed || ending) return;
        busActive = true;
        if (ev.type === 'draft') {
          if (typeof ev.ttft_ms === 'number') ttft = ev.ttft_ms;
          syncTo(typeof ev.text === 'string' ? ev.text : sent + (ev.delta ?? ''), 'PROCESSING', 0);
        } else if (ev.type === 'reset') {
          if (sent !== '') { sent = ''; send('snapshot', { draft: '', ttft_ms: ttft, status: 'PROCESSING', attempts: null }); }
        } else if (ev.type === 'done') {
          void end();
        }
      }));

      let polling = false;
      const poll = setInterval(async () => {
        if (closed || ending || polling) return;
        polling = true;
        try {
          const r = await readRow(id);
          if (!r) { finish(); return; }           // ถูกล้างด้วย /api/test/reset
          if (r.ttft_ms !== null) ttft = r.ttft_ms;
          if (isFinal(r.status)) { void end(); return; }
          // DB บันทึกทุก 250 ms จึงอาจตามหลัง event · ส่งเฉพาะเมื่อ DB นำหน้าหรือถูกล้าง
          const d = r.draft ?? '';
          if (r.attempts !== seenAttempts) {
            seenAttempts = r.attempts;
            // ไม่มี event: เริ่มครั้งใหม่แล้วคำตอบร่างสั้นลง = ถูกล้าง → snapshot ใหม่
            if (!busActive && d.length < sent.length) { sent = d; send('snapshot', { draft: d, ttft_ms: ttft, status: r.status, attempts: r.attempts }); return; }
          }
          if (d.length > sent.length || !sent.startsWith(d)) syncTo(d, r.status, r.attempts);
        } catch {
          /* ลองใหม่รอบถัดไป */
        } finally {
          polling = false;
        }
      }, POLL_MS);
      cleanups.push(() => clearInterval(poll));

      const hb = setInterval(() => write(': keep-alive\n\n'), HEARTBEAT_MS);
      cleanups.push(() => clearInterval(hb));

      req.signal?.addEventListener('abort', finish, { once: true });
    },
    cancel() {
      close();
    },
  });

  return new Response(stream, {
    status: 200,
    headers: {
      'Content-Type': 'text/event-stream; charset=utf-8',
      'Cache-Control': 'no-cache, no-transform',
      'X-Accel-Buffering': 'no',
      Connection: 'keep-alive',
    },
  });
}
