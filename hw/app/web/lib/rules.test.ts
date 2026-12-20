// Unit test ของ lib/rules.ts ครบทุกแถวใน spec/TEST-DATA.md + ค่าขอบใน REQUIREMENTS 2.1–2.2
//
//   cd web && node --test lib/rules.test.ts               → ผ่านทั้งหมด (BUG_MODE=0)
//   cd web && BUG_MODE=1 node --test lib/rules.test.ts    → ผิดเฉพาะเคสของ BUG-01 · BUG-02 · BUG-03
//
// ชุด "BUG_MODE เทียบ 0 กับ 1" โหลด rules.ts ทั้งสองโหมดเองและยืนยันว่าต่างกันแค่ 3 จุดนั้น
// ไม่ขึ้นกับ env ภายนอก

import { test, describe, before } from 'node:test';
import assert from 'node:assert/strict';
import type * as RulesModule from './rules';

type Rules = typeof RulesModule;

const RULES_URL = new URL('./rules.ts', import.meta.url).href;

async function loadRules(bugMode: '0' | '1' | undefined, tag: string): Promise<Rules> {
  const prev = process.env.BUG_MODE;
  if (bugMode === undefined) delete process.env.BUG_MODE; else process.env.BUG_MODE = bugMode;
  try {
    return (await import(`${RULES_URL}?${tag}`)) as Rules;
  } finally {
    if (prev === undefined) delete process.env.BUG_MODE; else process.env.BUG_MODE = prev;
  }
}

/* ------------------------------------------------------------------ */
/* ข้อมูลทดสอบ (สำเนาจาก TEST-DATA.md)                                 */
/* ------------------------------------------------------------------ */

const R_CASES: ReadonlyArray<{ id: string; msg: string; expect: string }> = [
  { id: 'TC-R1-1', msg: '[[REFUND:74:120]] refund please', expect: 'WARN' },
  { id: 'TC-R1-2', msg: '[[REFUND:75:120]] refund please', expect: 'ALERT' },
  { id: 'TC-R1-3', msg: '[[REFUND:76:120]] refund please', expect: 'ALERT' },
  { id: 'TC-R1-4', msg: '[[CANCEL:75:120]] cancellation fee', expect: 'ALERT' },
  { id: 'TC-R1-5', msg: '[[PAYMENT:75:120]] card declined', expect: 'ALERT' },
  { id: 'TC-R2-1', msg: '[[ORDER:59:120]] where is it', expect: 'WARN' },
  { id: 'TC-R2-2', msg: '[[ORDER:60:120]] where is it', expect: 'OK' },
  { id: 'TC-R2-3', msg: '[[ORDER:61:120]] where is it', expect: 'OK' },
  { id: 'TC-R3-1', msg: '[[ORDER:90:19]] where is it', expect: 'WARN' },
  { id: 'TC-R3-2', msg: '[[ORDER:90:20]] where is it', expect: 'OK' },
  { id: 'TC-R3-3', msg: '[[ORDER:90:21]] where is it', expect: 'OK' },
  { id: 'TC-R4-1', msg: 'help', expect: 'INVALID' },
  { id: 'TC-R4-2', msg: 'helps', expect: 'OK' },
  { id: 'TC-R4-3', msg: 'help!!', expect: 'OK' },
  { id: 'TC-R4-4', msg: '[[BILLING:90:120]] refund please', expect: 'INVALID' },
  { id: 'TC-PRI-1', msg: '[[PAYMENT:90:10]] card declined', expect: 'ALERT' },
  { id: 'TC-PRI-2', msg: '[[REFUND:90:120]] hi', expect: 'INVALID' },
  // TC-SSE-1 ส่วนที่เป็นกติกา: ข้อความนี้ได้ OK (การสตรีมตรวจด้วย Playwright)
  { id: 'TC-SSE-1', msg: '[[ORDER:90:120]] where is it', expect: 'OK' },
];

/** ผลของ BUG_MODE=1 ที่ต่างจากปกติ (BUGS-SECRET.md) */
const BUG_EXPECTED_DIFF: Readonly<Record<string, string>> = {
  'TC-R1-2': 'WARN',    // BUG-01
  'TC-R1-4': 'WARN',    // BUG-01
  'TC-R1-5': 'WARN',    // BUG-01
  'TC-R4-1': 'OK',      // BUG-02
  'TC-G6-2': '429',     // BUG-03
};

function statusOfMockMessage(R: Rules, msg: string): string {
  const d = R.parseMockDirective(msg);
  return R.computeStatus({
    category: d.category, conf_pct: d.conf_pct, reply_len: d.reply_len,
    length: R.messageLength(msg, 'mock'),
  });
}

/** ลำดับ G6 ของ TEST-DATA: ปกติ 30 × 6 + 19 → +1 → +1 → ด่วน 5 · คืนผลของแต่ละชุด */
function runG6Sequence(R: Rules): Array<{ id: string; result: string; retryAfter?: number }> {
  let p = 0;
  const out: Array<{ id: string; result: string; retryAfter?: number }> = [];
  const send = (id: string, n: number, urgent: boolean) => {
    const d = R.checkQueueCapacity(p, n, urgent);
    if (d.ok) { if (!urgent) p += n; out.push({ id, result: 'accept' }); }
    else out.push({ id, result: String(d.status), retryAfter: d.retryAfter });
  };
  for (let i = 1; i <= 6; i++) send(`fill-30-${i}`, 30, false);
  send('TC-G6-1', 19, false); // P + n = 199
  send('TC-G6-2', 1, false);  // P + n = 200
  send('TC-G6-3', 1, false);  // P + n = 201
  send('TC-G6-4', 5, true);   // ด่วน 5
  return out;
}

/* ------------------------------------------------------------------ */

let R: Rules;
before(async () => { R = await loadRules(process.env.BUG_MODE === '1' ? '1' : '0', 'ambient'); });

describe('R1–R4 · G7 (TEST-DATA §1)', () => {
  for (const c of R_CASES) {
    test(`${c.id} ${c.msg} → ${c.expect}`, () => {
      assert.equal(statusOfMockMessage(R, c.msg), c.expect);
    });
  }

  test('L ของ TEST-DATA: help=4 helps=5 help!!=6 · hi=2 (ตัดส่วนนำ)', () => {
    assert.equal(R.messageLength('help'), 4);
    assert.equal(R.messageLength('helps'), 5);
    assert.equal(R.messageLength('help!!'), 6);
    assert.equal(R.messageLength('[[REFUND:90:120]] hi'), 2);
  });

  test('ไม่มีส่วนนำ = ORDER · 90 · 120', () => {
    assert.deepEqual(R.parseMockDirective('where is it'), { category: 'ORDER', conf_pct: 90, reply_len: 120 });
    assert.deepEqual(R.parseMockDirective('[[BILLING:90:120]] x'), { category: 'BILLING', conf_pct: 90, reply_len: 120 });
  });

  test('R1 ครบ 3 หมวดเรื่องเงิน ค่าขอบ 74 · 75 · 76', () => {
    for (const cat of ['CANCEL', 'REFUND', 'PAYMENT']) {
      const s = (conf: number) => R.computeStatus({ category: cat, conf_pct: conf, reply_len: 120, length: 10 });
      assert.equal(s(74), 'WARN', cat);
      assert.equal(s(75), 'ALERT', cat);
      assert.equal(s(76), 'ALERT', cat);
    }
  });

  test('R2 ครบ 8 หมวดอื่น ค่าขอบ 59 · 60 · 61', () => {
    const others = R.CATEGORIES.filter((c) => !R.MONEY_CATEGORIES.includes(c));
    assert.equal(others.length, 8);
    for (const cat of others) {
      const s = (conf: number) => R.computeStatus({ category: cat, conf_pct: conf, reply_len: 120, length: 10 });
      assert.equal(s(59), 'WARN', cat);
      assert.equal(s(60), 'OK', cat);
      assert.equal(s(61), 'OK', cat);
    }
  });

  test('R3 ใช้กับหมวดเงินด้วย: REFUND 74 + reply 19 → WARN · REFUND 90 + reply 19 → ALERT (G7)', () => {
    assert.equal(R.computeStatus({ category: 'REFUND', conf_pct: 74, reply_len: 19, length: 10 }), 'WARN');
    assert.equal(R.computeStatus({ category: 'REFUND', conf_pct: 90, reply_len: 19, length: 10 }), 'ALERT');
  });

  test('R4: หมวดว่าง/null/ช่องว่างล้วน/นอก 11 หมวด → INVALID', () => {
    for (const cat of [null, undefined, '', '   ', 'BILLING', ' billing ']) {
      assert.equal(R.computeStatus({ category: cat, conf_pct: 99, reply_len: 120, length: 10 }), 'INVALID', String(cat));
    }
  });

  // PROBLEM หัวข้อ 4: category = ค่าที่โมเดลตอบ (ตัวพิมพ์ใหญ่ ตัดช่องว่างหัวท้าย) → แปลงก่อนตัดสิน
  // (เดิมข้อบนคาดว่า 'order' → INVALID ซึ่งขัดกับโจทย์)
  test('TC-R4-5: category ตัวพิมพ์เล็ก/มีช่องว่างหัวท้าย แปลงก่อนตัดสิน (ไม่เป็น INVALID)', () => {
    assert.equal(R.normalizeCategory(' refund \n'), 'REFUND');
    assert.equal(R.normalizeCategory('Billing'), 'BILLING');
    assert.equal(R.normalizeCategory(null), null);
    assert.equal(R.normalizeCategory(42), null);
    assert.equal(R.computeStatus({ category: 'order', conf_pct: 99, reply_len: 120, length: 10 }), 'OK');
    assert.equal(R.computeStatus({ category: ' Order ', conf_pct: 59, reply_len: 120, length: 10 }), 'WARN');
    assert.equal(R.computeStatus({ category: ' refund ', conf_pct: 75, reply_len: 120, length: 10 }), 'ALERT');
    assert.equal(R.computeStatus({ category: 'payment\t', conf_pct: 74, reply_len: 120, length: 10 }), 'WARN');
    assert.equal(R.computeStatus({ category: '\tcancel', conf_pct: 90, reply_len: 10, length: 10 }), 'ALERT');
    assert.deepEqual(R.evaluateRules({ category: ' refund ', conf_pct: 90, reply_len: 120, length: 10 }).hits, { R1: 'ALERT' });
    // L < 5 ยังเป็น INVALID แม้หมวดถูก
    assert.equal(R.computeStatus({ category: ' refund ', conf_pct: 90, reply_len: 120, length: 2 }), 'INVALID');
  });

  test('G7 ลำดับ INVALID > ALERT > WARN > OK', () => {
    assert.equal(R.worstStatus(), 'OK');
    assert.equal(R.worstStatus('OK', 'WARN'), 'WARN');
    assert.equal(R.worstStatus('WARN', 'ALERT', 'OK'), 'ALERT');
    assert.equal(R.worstStatus('ALERT', 'INVALID', 'WARN'), 'INVALID');
    const ev = R.evaluateRules({ category: 'PAYMENT', conf_pct: 90, reply_len: 10, length: 13 });
    assert.deepEqual(ev.hits, { R1: 'ALERT', R3: 'WARN' });
    assert.equal(ev.status, 'ALERT');
  });

  test('ภาษาไทย/อีโมจิ นับ code point · ตัดช่องว่างหัวท้าย', () => {
    assert.equal(R.messageLength('  สวัสดี  '), 6);
    assert.equal(R.messageLength('😀😀😀😀'), 4);
    assert.equal(R.computeStatus({ category: 'ORDER', conf_pct: 90, reply_len: 120, length: R.messageLength('😀😀😀😀') }), 'INVALID');
    assert.equal(R.messageLength('[[ORDER:90:120]] abc', 'gpu'), [...'[[ORDER:90:120]] abc'].length);
  });

  test('conf_pct จาก logprob: ⌊exp(Σ) × 100⌋', () => {
    assert.equal(R.confPctFromLogprob(0), 100);
    assert.equal(R.confPctFromLogprob(Math.log(0.75)), 75);
    assert.equal(R.confPctFromLogprob(Math.log(0.7499)), 74);
    assert.equal(R.confPctFromLogprob(-0.09), 91);
    assert.equal(R.confPctFromLogprob(-Infinity), 0);
  });
});

describe('G1 ขนาดชุด', () => {
  const lines = (k: number) => Array.from({ length: k }, () => 'where is it').join('\n');
  for (const [k, ok] of [[1, true], [2, true], [29, true], [30, true], [31, false]] as const) {
    test(`${k} บรรทัด → ${ok ? 'รับ' : 'ปฏิเสธทั้งชุด'}`, () => {
      const r = R.validateBatch(lines(k), false);
      assert.equal(r.ok, ok);
      if (!r.ok) assert.equal(r.rule, 'G1');
    });
  }
  test('textarea ว่าง → ปฏิเสธ (G1)', () => {
    for (const t of ['', '   ']) {
      const r = R.validateBatch(t, false);
      assert.equal(r.ok, false);
      if (!r.ok) assert.equal(r.rule, 'G1');
    }
  });
  test('\\r\\n แยกบรรทัดเหมือน \\n', () => {
    assert.deepEqual(R.splitBatchLines('abcde\r\nfghij'), ['abcde', 'fghij']);
  });
});

describe('G2 ขนาดรายการ', () => {
  for (const [k, ok] of [[499, true], [500, true], [501, false]] as const) {
    test(`a × ${k} → ${ok ? 'รับ' : 'ปฏิเสธทั้งชุด'}`, () => {
      const r = R.validateBatch('a'.repeat(k), false);
      assert.equal(r.ok, ok);
      if (!r.ok) assert.equal(r.rule, 'G2');
    });
  }
  test('501 ตัวในบรรทัดที่ 2 ปฏิเสธทั้งชุด', () => {
    const r = R.validateBatch(`where is it\n${'a'.repeat(501)}\nwhere is it`, false);
    assert.equal(r.ok, false);
    if (!r.ok) { assert.equal(r.rule, 'G2'); assert.equal(r.line, 2); }
  });
  test('บรรทัดว่างคั่นกลาง → ปฏิเสธทั้งชุด', () => {
    const r = R.validateBatch('where is it\n\nwhere is it', false);
    assert.equal(r.ok, false);
    if (!r.ok) { assert.equal(r.rule, 'G2'); assert.equal(r.line, 2); }
    assert.equal(R.validateBatch('where is it\n   \nwhere is it', false).ok, false);
    assert.equal(R.validateBatch('where is it\n', false).ok, false); // บรรทัดสุดท้ายว่างก็นับ
  });
  test('a 1 ตัว → รับ แล้วได้ INVALID จาก R4', () => {
    const r = R.validateBatch('a', false);
    assert.equal(r.ok, true);
    assert.equal(statusOfMockMessage(R, 'a'), 'INVALID');
  });
  test('ส่วนนำ [[ORDER:90:120]] + a × 500 → รับ (ส่วนนำไม่นับ)', () => {
    assert.equal(R.validateBatch(`[[ORDER:90:120]] ${'a'.repeat(500)}`, false).ok, true);
    assert.equal(R.validateBatch(`[[ORDER:90:120]] ${'a'.repeat(501)}`, false).ok, false);
  });
  test('ส่วนนำอย่างเดียว → ความยาว 0 → ปฏิเสธ', () => {
    assert.equal(R.validateBatch('[[ORDER:90:120]] ', false).ok, false);
  });
  test('ก × 500 → รับ (นับ code point ไม่ใช่ไบต์)', () => {
    assert.equal(R.validateBatch('ก'.repeat(500), false).ok, true);
    assert.equal(R.validateBatch('ก'.repeat(501), false).ok, false);
  });
});

describe('G3 งานด่วน', () => {
  const lines = (k: number) => Array.from({ length: k }, () => 'where is it').join('\n');
  for (const [k, ok] of [[4, true], [5, true], [6, false]] as const) {
    test(`ด่วน ${k} บรรทัด → ${ok ? 'รับ' : 'ปฏิเสธทั้งชุด'}`, () => {
      const r = R.validateBatch(lines(k), true);
      assert.equal(r.ok, ok);
      if (!r.ok) assert.equal(r.rule, 'G3');
    });
  }
  test('ปกติ 6 บรรทัด → รับ', () => assert.equal(R.validateBatch(lines(6), false).ok, true));
  test('ลำดับตรวจ G1 → G2 → G3: ด่วน 31 บรรทัดได้ G1 · ด่วน 6 บรรทัดมีบรรทัดว่างได้ G2', () => {
    const a = R.validateBatch(lines(31), true);
    assert.ok(!a.ok && a.rule === 'G1');
    const b = R.validateBatch(`${lines(5)}\n`, true);
    assert.ok(!b.ok && b.rule === 'G2');
  });
});

describe('G4 ลำดับ 4 : 1', () => {
  const compress = (gs: string[]) => {
    const out: string[] = [];
    let i = 0;
    while (i < gs.length) {
      let j = i;
      while (j < gs.length && gs[j] === gs[i]) j++;
      out.push(`${gs[i] === 'urgent' ? 'ด' : 'ป'}${j - i}`);
      i = j;
    }
    return out.join(' ');
  };
  test('ปกติ 10 → ด่วน 5 + 5 → ด4 ป1 ด4 ป1 ด2 ป8', () => {
    assert.equal(compress(R.simulatePickOrder(10, 10)), 'ด4 ป1 ด4 ป1 ด2 ป8');
  });
  test('ด่วนติดกัน 3 → ด่วนได้ · 4 → ต้องปกติ (เมื่อมีปกติรอ)', () => {
    assert.equal(R.chooseGroup(5, 5, 3), 'urgent');
    assert.equal(R.chooseGroup(5, 5, 4), 'normal');
  });
  test('ไม่มีปกติรอ → ด่วนติดกันกี่รายการก็ได้', () => {
    assert.equal(R.chooseGroup(5, 0, 4), 'urgent');
    assert.equal(R.chooseGroup(5, 0, 50), 'urgent');
    assert.equal(compress(R.simulatePickOrder(7, 0)), 'ด7');
  });
  test('ไม่มีด่วนรอ → ปกติ · ไม่มีอะไรรอ → null', () => {
    assert.equal(R.chooseGroup(0, 3, 0), 'normal');
    assert.equal(R.chooseGroup(0, 0, 0), null);
  });
  test('urgent_streak: ด่วน +1 · ปกติ → 0', () => {
    assert.equal(R.nextUrgentStreak(3, 'urgent'), 4);
    assert.equal(R.nextUrgentStreak(4, 'normal'), 0);
  });
  test('ไม่มีช่วงด่วนเกิน 4 ขณะมีปกติรอ (สุ่มหลายแบบ)', () => {
    for (let u = 0; u <= 15; u++) for (let n = 0; n <= 15; n++) {
      const seq = R.simulatePickOrder(u, n);
      assert.equal(seq.length, u + n);
      let streak = 0, normalLeft = n;
      for (const g of seq) {
        if (g === 'urgent') { streak++; if (normalLeft > 0) assert.ok(streak <= 4, `u=${u} n=${n}`); }
        else { streak = 0; normalLeft--; }
      }
    }
  });
});

describe('G5 ลองซ้ำ 3 ครั้ง', () => {
  // จำลอง mock-ai: poison → 500 ทุกครั้ง · fail2 → 500 เมื่อ X-Attempt 1 หรือ 2
  const mockHttp = (msg: string, attempt: number) =>
    msg.includes('poison') ? 500 : msg.includes('fail2') && attempt <= 2 ? 500 : 200;
  const run = (msg: string) => {
    let attempts = 0;
    for (;;) {
      if (!R.canAttempt(attempts)) return { status: 'ERROR', attempts };
      attempts++;
      if (mockHttp(msg, attempts) === 200) return { status: 'OK', attempts };
      if (R.afterFailure(attempts) === 'ERROR') return { status: 'ERROR', attempts };
    }
  };
  test('where is it fail2 → OK attempts 3', () => assert.deepEqual(run('where is it fail2'), { status: 'OK', attempts: 3 }));
  test('where is it poison → ERROR attempts 3', () => assert.deepEqual(run('where is it poison'), { status: 'ERROR', attempts: 3 }));
  test('where is it → OK attempts 1', () => assert.deepEqual(run('where is it'), { status: 'OK', attempts: 1 }));
  test('ครั้งที่ 4 ต้องไม่เกิดขึ้น', () => {
    assert.equal(R.afterFailure(1), 'retry');
    assert.equal(R.afterFailure(2), 'retry');
    assert.equal(R.afterFailure(3), 'ERROR');
    assert.equal(R.canAttempt(2), true);
    assert.equal(R.canAttempt(3), false);
  });
});

describe('G6 เพดาน 429', () => {
  const expected: Record<string, { result: string; retryAfter?: number }> = {
    'TC-G6-1': { result: 'accept' },
    'TC-G6-2': { result: 'accept' },
    'TC-G6-3': { result: '429', retryAfter: 60 },
    'TC-G6-4': { result: 'accept' },
  };
  test('ปกติ 30 × 6 + 19 = 199 รับ', () => {
    const r = runG6Sequence(R);
    for (const x of r.filter((x) => x.id.startsWith('fill-'))) assert.equal(x.result, 'accept', x.id);
  });
  for (const id of Object.keys(expected)) {
    test(`${id} → ${expected[id].result}${expected[id].retryAfter ? ` Retry-After ${expected[id].retryAfter}` : ''}`, () => {
      const got = runG6Sequence(R).find((x) => x.id === id)!;
      assert.equal(got.result, expected[id].result);
      if (expected[id].retryAfter) assert.equal(got.retryAfter, expected[id].retryAfter);
    });
  }
  test('สูตร: P = 200 แล้วส่งปกติ 8 → 60 · 9 → 120', () => {
    const a = R.checkQueueCapacity(200, 8, false);
    const b = R.checkQueueCapacity(200, 9, false);
    assert.ok(!a.ok && a.status === 429 && a.retryAfter === 60 && a.retryMinutes === 1);
    assert.ok(!b.ok && b.status === 429 && b.retryAfter === 120 && b.retryMinutes === 2);
    assert.equal(R.retryAfterSeconds(200, 1), 60);
    assert.equal(R.retryAfterSeconds(200, 16), 120);
    assert.equal(R.retryAfterSeconds(200, 17), 180);
    assert.equal(R.retryAfterSeconds(195, 30), 240);
  });
  test('ชุดด่วนไม่ถูกปฏิเสธแม้ P เกิน', () => {
    assert.deepEqual(R.checkQueueCapacity(500, 5, true), { ok: true });
  });
});

describe('G8 การแก้ผล', () => {
  test('ผิดหมวดนะ (9) ปฏิเสธ · ผิดหมวดนะ1 (10) รับ · ผิดหมวดนะ12 (11) รับ', () => {
    assert.equal(R.charCount('ผิดหมวดนะ'), 9);
    assert.equal(R.checkOverrideReason('ผิดหมวดนะ'), false);
    assert.equal(R.checkOverrideReason('ผิดหมวดนะ1'), true);
    assert.equal(R.checkOverrideReason('ผิดหมวดนะ12'), true);
  });
  test('ช่องว่างหัวท้ายไม่นับ', () => {
    assert.equal(R.checkOverrideReason('   ผิดหมวดนะ   '), false);
    assert.equal(R.checkOverrideReason(''), false);
    assert.equal(R.checkOverrideReason(null), false);
  });
  test('validateOverride: ผู้ตรวจทานเท่านั้น · สถานะ 4 แบบ', () => {
    assert.deepEqual(R.validateOverride('reviewer', 'OK', ' ผิดหมวดนะ1 '), { ok: true, reason: 'ผิดหมวดนะ1', toStatus: 'OK' });
    const s = R.validateOverride('submitter', 'OK', 'ผิดหมวดนะ1');
    assert.ok(!s.ok && s.code === 403);
    const a = R.validateOverride('admin', 'OK', 'ผิดหมวดนะ1');
    assert.ok(!a.ok && a.code === 403);
    const e = R.validateOverride('reviewer', 'ERROR', 'ผิดหมวดนะ1');
    assert.ok(!e.ok && e.code === 422);
    const r = R.validateOverride('reviewer', 'ALERT', 'ผิดหมวดนะ');
    assert.ok(!r.ok && r.code === 422);
    for (const st of ['OK', 'WARN', 'ALERT', 'INVALID']) assert.equal(R.validateOverride('reviewer', st, 'ผิดหมวดนะ12').ok, true);
  });
});

describe('G9 · G10 อัตราปกติและสีแดง', () => {
  const row = (ok: number, total: number) => R.buildReportRow('2026-12-20', 'U1', { ok, warn: total - ok });
  test('OK 599/1000 → 59.9 แดง', () => {
    const r = row(599, 1000);
    assert.equal(r.ok_rate, '59.9'); assert.equal(r.alert_flag, 'red');
  });
  test('OK 600/1000 → 60.0 ไม่แดง', () => {
    const r = row(600, 1000);
    assert.equal(r.ok_rate, '60.0'); assert.equal(r.alert_flag, 'none');
  });
  test('OK 601/1000 → 60.1 ไม่แดง', () => {
    const r = row(601, 1000);
    assert.equal(r.ok_rate, '60.1'); assert.equal(r.alert_flag, 'none');
  });
  test('OK 3/5 → 60.0 ไม่แดง', () => {
    const r = row(3, 5);
    assert.equal(r.ok_rate, '60.0'); assert.equal(r.alert_flag, 'none');
  });
  test('จุดปัดครึ่งขึ้น: 1/3 → 33.3 · 1/16 → 6.3 · 2/3 → 66.7', () => {
    assert.equal(R.formatOkRate(R.okRatePermille(1, 2, 0)), '33.3');
    assert.equal(R.formatOkRate(R.okRatePermille(1, 15, 0)), '6.3');
    assert.equal(R.formatOkRate(R.okRatePermille(2, 0, 1)), '66.7');
    assert.equal(R.formatOkRate(R.okRatePermille(1, 0, 0)), '100.0');
    assert.equal(R.formatOkRate(R.okRatePermille(0, 1, 0)), '0.0');
    assert.equal(R.formatOkRate(R.okRatePermille(1, 1999, 0)), '0.1'); // 0.05 → 0.1
  });
  test('ตัวหาร 0: มีแต่ INVALID 2 รายการ → NA · none · total 2', () => {
    const r = R.buildReportRow('2026-12-20', 'U2', R.countStatuses(['INVALID', 'INVALID']));
    assert.equal(r.ok_rate, 'NA'); assert.equal(r.alert_flag, 'none'); assert.equal(r.total, 2);
    assert.equal(R.okRateAlert(null), 'none');
  });
  test('ไม่นับ INVALID ERROR ในตัวหาร · total นับเฉพาะสถานะสุดท้าย', () => {
    const c = R.countStatuses(['OK', 'OK', 'WARN', 'ALERT', 'INVALID', 'ERROR', 'QUEUED', 'PROCESSING']);
    assert.deepEqual(c, { ok: 2, warn: 1, alert: 1, invalid: 1, error: 1 });
    const r = R.buildReportRow('2026-12-20', 'U1', c);
    assert.equal(r.total, 6); assert.equal(r.ok_rate, '50.0'); assert.equal(r.alert_flag, 'red');
  });
  test('รายงานมี U1 U2 เสมอ', () => {
    const rows = R.buildDailyReport('2026-12-20', { U1: { ok: 1 } });
    assert.deepEqual(rows.map((r) => [r.unit, r.total, r.ok_rate]), [['U1', 1, '100.0'], ['U2', 0, 'NA']]);
  });
});

describe('G9 วันตาม Asia/Bangkok', () => {
  test('23:59:59 น. → วันเดิม · 00:00:00 น. → วันใหม่ · 00:00:01 น. → วันใหม่', () => {
    assert.equal(R.bangkokDate('2026-12-20T23:59:59+07:00'), '2026-12-20');
    assert.equal(R.bangkokDate('2026-12-21T00:00:00+07:00'), '2026-12-21');
    assert.equal(R.bangkokDate('2026-12-21T00:00:01+07:00'), '2026-12-21');
    assert.equal(R.bangkokDate(new Date('2026-12-20T16:59:59Z')), '2026-12-20');
    assert.equal(R.bangkokDate(new Date('2026-12-20T17:00:00Z')), '2026-12-21');
  });
  test('ช่วงของวันเป็น [00:00 ไทย, 00:00 ไทยวันถัดไป)', () => {
    const { start, end } = R.bangkokDayRange('2026-12-21');
    assert.equal(start.toISOString(), '2026-12-20T17:00:00.000Z');
    assert.equal(end.toISOString(), '2026-12-21T17:00:00.000Z');
    assert.throws(() => R.bangkokDayRange('2026-02-30'));
    assert.equal(R.isValidDateString('2026-12-31'), true);
    assert.equal(R.isValidDateString('20261231'), false);
  });
});

describe('G11 CSV', () => {
  test('หัวคอลัมน์และค่าเท่ากับ report-row', () => {
    const rows = R.buildDailyReport('2026-12-20', {
      U1: { ok: 3, warn: 1, alert: 1, invalid: 2, error: 1 },
      U2: { invalid: 2 },
    });
    const csv = R.reportToCsv(rows);
    assert.equal(csv,
      'date,unit,total,ok,warn,alert,invalid,error,ok_rate\n' +
      '2026-12-20,U1,8,3,1,1,2,1,60.0\n' +
      '2026-12-20,U2,2,0,0,0,2,0,NA\n');
    const [, line1] = csv.trim().split('\n');
    const cells = line1.split(',');
    assert.equal(cells[2], String(rows[0].total));
    assert.equal(cells[8], rows[0].ok_rate);
  });
});

describe('G12 สิทธิ์', () => {
  const staff1 = { role: 'submitter' as const, unit: 'U1' };
  const staff2 = { role: 'submitter' as const, unit: 'U2' };
  const reviewer1 = { role: 'reviewer' as const, unit: null };
  const admin1 = { role: 'admin' as const, unit: null };

  test('ตารางสิทธิ์', () => {
    const table: Record<string, Record<string, boolean>> = {
      submitter: { submit: true, resend: true, view_results: true, override: false, view_report: false, view_telemetry: false },
      reviewer: { submit: false, resend: false, view_results: true, override: true, view_report: true, view_telemetry: false },
      admin: { submit: false, resend: false, view_results: false, override: false, view_report: false, view_telemetry: true },
    };
    for (const role of R.ROLES) for (const [action, ok] of Object.entries(table[role])) {
      assert.equal(R.can(role, action as RulesModule.Action), ok, `${role} ${action}`);
    }
    assert.equal(R.can(null, 'view_results'), false);
  });
  test('ผู้ส่งงานเห็นเฉพาะหน่วยงานตัวเอง · ผู้ตรวจทานเห็นทุกหน่วยงาน · ผู้ดูแลไม่เห็นผล', () => {
    assert.equal(R.canViewItem(staff2, 'U1'), false);
    assert.equal(R.canViewItem(staff2, 'U2'), true);
    assert.equal(R.canViewItem(staff1, 'U1'), true);
    assert.equal(R.canViewItem(reviewer1, 'U1'), true);
    assert.equal(R.canViewItem(reviewer1, 'U2'), true);
    assert.equal(R.canViewItem(admin1, 'U1'), false);
    assert.equal(R.canViewItem(null, 'U1'), false);
    assert.deepEqual(R.resultsScope(staff1), { all: false, unit: 'U1' });
    assert.deepEqual(R.resultsScope(reviewer1), { all: true });
    assert.equal(R.resultsScope(admin1), null);
    assert.equal(R.resultsScope({ role: 'submitter', unit: null }), null);
  });
  test('ส่งใหม่: เฉพาะรายการ ERROR ของหน่วยงานตัวเอง', () => {
    assert.equal(R.canResendItem(staff1, 'U1', 'ERROR'), true);
    assert.equal(R.canResendItem(staff1, 'U1', 'OK'), false);
    assert.equal(R.canResendItem(staff2, 'U1', 'ERROR'), false);
    assert.equal(R.canResendItem(reviewer1, 'U1', 'ERROR'), false);
  });
  test('หน้า: ไม่มีสิทธิ์ถูกพากลับ /login', () => {
    assert.equal(R.pageAccess('admin', '/telemetry'), 'allow');
    assert.equal(R.pageAccess('admin', '/results'), 'login');
    assert.equal(R.pageAccess('admin', '/results/5'), 'login');
    assert.equal(R.pageAccess('submitter', '/submit'), 'allow');
    assert.equal(R.pageAccess('submitter', '/report'), 'login');
    assert.equal(R.pageAccess('submitter', '/telemetry'), 'login');
    assert.equal(R.pageAccess('reviewer', '/report'), 'allow');
    assert.equal(R.pageAccess('reviewer', '/submit'), 'login');
    assert.equal(R.pageAccess(null, '/results'), 'login');
    assert.equal(R.pageAccess(null, '/login'), 'allow');
  });
  test('API: 401 ยังไม่ล็อกอิน · 403 ไม่มีสิทธิ์', () => {
    assert.equal(R.apiAccess(null, 'view_results'), 401);
    assert.equal(R.apiAccess('admin', 'view_results'), 403);
    assert.equal(R.apiAccess('submitter', 'override'), 403);
    assert.equal(R.apiAccess('reviewer', 'override'), 200);
  });
  test('หน้าแรกหลังล็อกอิน', () => {
    assert.deepEqual(R.LANDING_PAGE, { submitter: '/submit', reviewer: '/results', admin: '/telemetry' });
  });
});

/* ------------------------------------------------------------------ */
/* BUG_MODE: ต่างกันเฉพาะ 3 จุดใน BUGS-SECRET.md                         */
/* ------------------------------------------------------------------ */

describe('BUG_MODE เทียบ 0 กับ 1', () => {
  let R0: Rules, R1: Rules;
  before(async () => {
    R0 = await loadRules('0', 'bug0');
    R1 = await loadRules('1', 'bug1');
  });

  test('ค่าคงที่ 3 ตัว', () => {
    assert.deepEqual([R0.MONEY_ALERT_MIN, R0.MIN_MESSAGE_LEN, R0.QUEUE_MAX], [75, 5, 200]);
    assert.deepEqual([R1.MONEY_ALERT_MIN, R1.MIN_MESSAGE_LEN, R1.QUEUE_MAX], [76, 4, 199]);
  });

  test('ไม่ตั้ง BUG_MODE = 0', async () => {
    const Ru = await loadRules(undefined, 'unset');
    assert.deepEqual([Ru.MONEY_ALERT_MIN, Ru.MIN_MESSAGE_LEN, Ru.QUEUE_MAX], [75, 5, 200]);
  });

  test('ทุกเคสของ TEST-DATA ต่างกันเฉพาะ BUG-01 · BUG-02 · BUG-03', () => {
    const outcomes = (M: Rules): Record<string, string> => {
      const o: Record<string, string> = {};
      for (const c of R_CASES) o[c.id] = statusOfMockMessage(M, c.msg);
      for (const x of runG6Sequence(M)) o[x.id] = x.retryAfter ? `${x.result}:${x.retryAfter}` : x.result;
      for (const n of [8, 9]) { const d = M.checkQueueCapacity(200, n, false); o[`G6-formula-${n}`] = d.ok ? 'accept' : String(d.retryAfter); }
      for (const k of [1, 29, 30, 31]) o[`G1-${k}`] = String(M.validateBatch(Array(k).fill('where is it').join('\n'), false).ok);
      o['G1-empty'] = String(M.validateBatch('', false).ok);
      for (const k of [499, 500, 501]) o[`G2-${k}`] = String(M.validateBatch('a'.repeat(k), false).ok);
      o['G2-prefix'] = String(M.validateBatch(`[[ORDER:90:120]] ${'a'.repeat(500)}`, false).ok);
      o['G2-thai'] = String(M.validateBatch('ก'.repeat(500), false).ok);
      o['G2-a'] = `${M.validateBatch('a', false).ok}:${statusOfMockMessage(M, 'a')}`;
      for (const k of [4, 5, 6]) o[`G3-${k}`] = String(M.validateBatch(Array(k).fill('where is it').join('\n'), true).ok);
      o['G4'] = M.simulatePickOrder(10, 10).join(',');
      for (const r of ['ผิดหมวดนะ', 'ผิดหมวดนะ1', 'ผิดหมวดนะ12']) o[`G8-${r}`] = String(M.checkOverrideReason(r));
      for (const ok of [599, 600, 601]) { const r = M.buildReportRow('d', 'U1', { ok, warn: 1000 - ok }); o[`G9-${ok}`] = `${r.ok_rate}:${r.alert_flag}`; }
      const z = M.buildReportRow('d', 'U1', { invalid: 2 }); o['G9-zero'] = `${z.ok_rate}:${z.alert_flag}`;
      return o;
    };
    const a = outcomes(R0), b = outcomes(R1);
    const diff: Record<string, string> = {};
    for (const k of Object.keys(a)) if (a[k] !== b[k]) diff[k] = b[k].replace(/:\d+$/, '');
    assert.deepEqual(diff, BUG_EXPECTED_DIFF);
    // ผลถูกของเคสเดียวกันเมื่อ BUG_MODE=0
    assert.equal(a['TC-R1-2'], 'ALERT');
    assert.equal(a['TC-R4-1'], 'INVALID');
    assert.equal(a['TC-G6-2'], 'accept');
  });
});
