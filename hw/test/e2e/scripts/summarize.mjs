// สรุปผลจาก test-results/results.json + gif-summary.json เป็นแถวตาราง markdown (ใช้ประกอบ TEST-REPORT.md)
// ใช้: node scripts/summarize.mjs > test-results/summary.md
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const e2e = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const res = JSON.parse(fs.readFileSync(path.join(e2e, 'test-results/results.json'), 'utf8'));
const gifs = Object.fromEntries(JSON.parse(fs.readFileSync(path.join(e2e, 'test-results/gif-summary.json'), 'utf8')).map((g) => [g.tc, g]));
const plan = fs.readFileSync(path.resolve(e2e, '../TEST-PLAN.md'), 'utf8');
const order = [...plan.matchAll(/^\| (TC-[A-Z0-9]+-\d+) \| ([^|]+) \|/gm)].map((m) => [m[1], m[2].trim()]);

const rows = {};
(function walk(s) {
  for (const x of s.suites ?? []) walk(x);
  for (const sp of s.specs ?? []) {
    const tc = (sp.title.match(/^(TC-[A-Z0-9]+-\d+)/) || [])[1];
    const r = sp.tests?.[0]?.results?.at(-1);
    if (tc && r) rows[tc] = { status: r.status, ms: r.duration, err: (r.error?.message ?? '').replace(/\u001b\[[0-9;]*m/g, '') };
  }
})(res);

let pass = 0;
const out = [];
for (const [tc, title] of order) {
  const r = rows[tc];
  const g = gifs[tc];
  if (r?.status === 'passed') pass++;
  const bad = (r?.err.match(/^\s*\+\s+"(.*)",?$/gm) ?? []).map((l) => l.replace(/^\s*\+\s+"|",?$/g, '').replace(/\\"/g, '"')).join(' · ');
  out.push(`| ${tc} | ${title} | ${r ? (r.status === 'passed' ? 'ผ่าน' : '**ไม่ผ่าน**') : 'ไม่ได้รัน'} | ${r ? (r.ms / 1000).toFixed(1) : '—'} | [GIF](../evidence/gif/${tc}.gif) ${g ? `${(g.bytes / 1024).toFixed(0)} KB · ${g.gif_sec} s` : '(ไม่มี)'} | ${bad || ''} |`);
}
console.log(`ผ่าน ${pass} / ${order.length} · รันเมื่อ ${res.stats?.startTime} · ใช้เวลา ${((res.stats?.duration ?? 0) / 1000).toFixed(0)} วินาที`);
console.log(out.join('\n'));
