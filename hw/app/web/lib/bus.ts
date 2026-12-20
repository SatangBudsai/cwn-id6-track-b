// ทางเดินของคำตอบร่างระหว่าง Dispatcher กับ SSE (DESIGN 6.8)
//
// EventEmitter ตัวเดียวต่อ process เก็บใน globalThis (Next.js อาจโหลดโมดูลซ้ำคนละชุด)
// - Dispatcher เรียก emitItem({type:'draft', id, delta, text, ttft_ms}) ทุก chunk ของ reply
//   (text = ค่า reply ทั้งหมดที่ได้แล้วในครั้งนั้น · delta = ส่วนที่เพิ่ม)
// - เริ่มครั้งใหม่หลังล้มเหลว (G5) → emitItem({type:'reset', id}) แล้วค่อยส่ง draft ใหม่
// - บันทึกสถานะสุดท้ายลง DB แล้ว → emitItem({type:'done', id, status})
// - API ส่ง emitControl({type:'enqueued'|'paused'|'resumed'|'reset'}) ให้ Dispatcher ตื่นหรือล้างสถานะในหน่วยความจำ
// SSE ยังอ่าน items.draft / items.status จาก DB เป็นระยะด้วย จึงทำงานได้แม้ไม่มี event
import { EventEmitter } from 'node:events';

export type ItemEvent =
  | { type: 'draft'; id: number; delta: string; text: string; ttft_ms?: number | null }
  | { type: 'reset'; id: number }
  | { type: 'done'; id: number; status: string };

export type ControlEvent =
  | { type: 'enqueued'; count: number; urgent: boolean }
  | { type: 'paused' }
  | { type: 'resumed' }
  | { type: 'reset' };

const g = globalThis as unknown as { __triageBus?: EventEmitter };

export function getBus(): EventEmitter {
  if (!g.__triageBus) {
    g.__triageBus = new EventEmitter();
    g.__triageBus.setMaxListeners(0);
  }
  return g.__triageBus;
}

export function emitItem(ev: ItemEvent): void {
  const bus = getBus();
  bus.emit(`item:${ev.id}`, ev);
  bus.emit('item', ev);
}

/** ฟังเหตุการณ์ของรายการเดียว · คืนฟังก์ชันเลิกฟัง */
export function onItem(id: number, fn: (ev: ItemEvent) => void): () => void {
  const bus = getBus();
  bus.on(`item:${id}`, fn);
  return () => bus.off(`item:${id}`, fn);
}

export function emitControl(ev: ControlEvent): void {
  getBus().emit('control', ev);
}

export function onControl(fn: (ev: ControlEvent) => void): () => void {
  const bus = getBus();
  bus.on('control', fn);
  return () => bus.off('control', fn);
}
