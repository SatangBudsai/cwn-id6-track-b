// แปลงวิดีโอของแต่ละ Test Case เป็น hw/evidence/gif/<รหัส TC>.gif ด้วย ffmpeg-static
// กติกา: 10 fps · กว้าง 960 px · ≤ 3 MB · ≤ 20 วินาที · รวมทุกไฟล์ ≤ 60 MB
// ช่วงรอบจุดตัดสิน (marks.json ที่ test บันทึกด้วย mark()/verdict()) เล่นความเร็วจริง
// ช่วงรอระหว่างจุดเร่งให้เร็วขึ้นจนรวมไม่เกิน 19.5 วินาที
// ใช้: node scripts/make-gifs.mjs [results.json] [TC-ID ...]
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import ffmpeg from 'ffmpeg-static';

const here = path.dirname(fileURLToPath(import.meta.url));
const e2e = path.resolve(here, '..');
const outDir = path.resolve(e2e, '../../evidence/gif');
const resultsFile = process.argv[2] && process.argv[2].endsWith('.json') ? process.argv[2] : path.join(e2e, 'test-results/results.json');
const only = process.argv.slice(2).filter((a) => a.startsWith('TC-'));
const MAX_BYTES = 3 * 1024 * 1024;
const MAX_SEC = 19.5;
const SOFT_BYTES = Number(process.env.GIF_SOFT_BYTES ?? 950 * 1024);
const KEEP_BEFORE = 1.0; // วินาทีก่อนจุดตัดสิน
const KEEP_AFTER = 1.8;  // วินาทีหลังจุดตัดสิน

fs.mkdirSync(outDir, { recursive: true });

function walk(suite, out = []) {
  for (const s of suite.suites ?? []) walk(s, out);
  for (const sp of suite.specs ?? []) for (const t of sp.tests ?? []) out.push({ title: sp.title, results: t.results });
  return out;
}

function videoDuration(file) {
  try {
    execFileSync(ffmpeg, ['-hide_banner', '-i', file], { stdio: ['ignore', 'pipe', 'pipe'] });
  } catch (e) {
    const m = String(e.stderr).match(/Duration: (\d+):(\d+):([\d.]+)/);
    if (m) return Number(m[1]) * 3600 + Number(m[2]) * 60 + Number(m[3]);
  }
  return null;
}

function plan(duration, marks) {
  // ช่วงเก็บความเร็วจริง: รอบทุก mark และ 1 วินาทีสุดท้าย
  let keep = marks.map((m) => [Math.max(0, m.t - KEEP_BEFORE), Math.min(duration, m.t + KEEP_AFTER)]);
  keep.push([Math.max(0, duration - 1.0), duration]);
  keep.sort((a, b) => a[0] - b[0]);
  const merged = [];
  for (const k of keep) {
    const last = merged[merged.length - 1];
    if (last && k[0] <= last[1] + 0.3) last[1] = Math.max(last[1], k[1]); else merged.push([...k]);
  }
  let keepLen = merged.reduce((s, k) => s + (k[1] - k[0]), 0);
  // ถ้าช่วงจุดตัดสินรวมกันยาวเกิน 15 วินาที ให้เร่งช่วงเหล่านั้นด้วย (เร่งเท่ากันทุกช่วง)
  const keepSpeed = keepLen > 15 ? keepLen / 15 : 1;
  keepLen /= keepSpeed;
  const segs = [];
  let cur = 0;
  for (const k of merged) {
    if (k[0] > cur + 0.05) segs.push({ a: cur, b: k[0], kind: 'gap' });
    segs.push({ a: k[0], b: k[1], kind: 'keep' });
    cur = k[1];
  }
  if (duration > cur + 0.05) segs.push({ a: cur, b: duration, kind: 'gap' });
  const gapLen = segs.filter((s) => s.kind === 'gap').reduce((s, g) => s + (g.b - g.a), 0);
  const budget = Math.max(0.5, MAX_SEC - keepLen);
  const gapSpeed = gapLen > budget ? gapLen / budget : 1;
  for (const s of segs) s.speed = s.kind === 'gap' ? gapSpeed : keepSpeed;
  return segs.filter((s) => s.b - s.a >= 0.05);
}

function render(video, segs, out, colors, dither) {
  const parts = segs.map((s, i) => `[0:v]trim=start=${s.a.toFixed(3)}:end=${s.b.toFixed(3)},setpts=(PTS-STARTPTS)/${s.speed.toFixed(4)}[s${i}]`);
  const concat = `${segs.map((_, i) => `[s${i}]`).join('')}concat=n=${segs.length}:v=1:a=0[cat]`;
  const tail = `[cat]fps=10,scale=960:540:force_original_aspect_ratio=decrease:flags=lanczos,pad=960:540:(ow-iw)/2:(oh-ih)/2:color=white,split[x][y];[x]palettegen=max_colors=${colors}:stats_mode=diff[p];[y][p]paletteuse=dither=${dither}:diff_mode=rectangle`;
  const filter = [...parts, concat, tail].join(';');
  execFileSync(ffmpeg, ['-hide_banner', '-loglevel', 'error', '-y', '-i', video, '-filter_complex', filter, '-t', '20', '-loop', '0', out], { stdio: ['ignore', 'pipe', 'pipe'] });
}

const results = JSON.parse(fs.readFileSync(resultsFile, 'utf8'));
const tests = walk(results);
const summary = [];
for (const t of tests) {
  const tc = (t.title.match(/^(TC-[A-Z0-9]+-\d+)/) || [])[1];
  if (!tc || (only.length && !only.includes(tc))) continue;
  const r = t.results[t.results.length - 1];
  if (!r) continue;
  const video = r.attachments.find((a) => a.name === 'video')?.path;
  const marksFile = r.attachments.find((a) => a.name === 'marks')?.path;
  if (!video || !fs.existsSync(video)) { summary.push({ tc, error: 'ไม่มีวิดีโอ' }); continue; }
  const m = marksFile && fs.existsSync(marksFile) ? JSON.parse(fs.readFileSync(marksFile, 'utf8')) : { marks: [], t0: 0, end: 0 };
  const duration = videoDuration(video) ?? (m.end - m.t0) / 1000;
  const segs = plan(duration, m.marks);
  const out = path.join(outDir, `${tc}.gif`);
  // ลองจากสีมากไปน้อย · พอใจเมื่อ ≤ SOFT_BYTES (คุมยอดรวม ≤ 60 MB) · ต้อง ≤ 3 MB เสมอ
  let ok = false;
  for (const colors of [48, 32, 24, 16]) {
    render(video, segs, out, colors, 'none');
    const size = fs.statSync(out).size;
    ok = size <= MAX_BYTES;
    if (size <= SOFT_BYTES) break;
  }
  const gifSec = segs.reduce((s, g) => s + (g.b - g.a) / g.speed, 0);
  summary.push({ tc, video_sec: +duration.toFixed(1), gif_sec: +Math.min(20, gifSec).toFixed(1), max_speed: +Math.max(...segs.map((s) => s.speed)).toFixed(1), bytes: fs.statSync(out).size, ok });
  console.log(`${tc}: วิดีโอ ${duration.toFixed(1)} s → GIF ${gifSec.toFixed(1)} s · เร่งสูงสุด ×${Math.max(...segs.map((s) => s.speed)).toFixed(1)} · ${(fs.statSync(out).size / 1024).toFixed(0)} KB${ok ? '' : ' · เกิน 3 MB!'}`);
}
fs.writeFileSync(path.join(e2e, 'test-results/gif-summary.json'), JSON.stringify(summary, null, 1));
const total = fs.readdirSync(outDir).filter((f) => f.endsWith('.gif')).reduce((s, f) => s + fs.statSync(path.join(outDir, f)).size, 0);
console.log(`รวม ${fs.readdirSync(outDir).filter((f) => f.endsWith('.gif')).length} ไฟล์ · ${(total / 1024 / 1024).toFixed(1)} MB`);
