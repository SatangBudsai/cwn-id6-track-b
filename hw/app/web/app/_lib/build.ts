// ข้อมูลของ build-stamp (DESIGN 6.9 · 7 ส่วนที่ 4)
// STUDENT_TAG · AI_MODE · รหัส commit แบบสั้น (อ่านจาก .git ที่ mount ไว้ที่ GIT_DIR) · เวลา UTC ของเซิร์ฟเวอร์
// โหมด GPU เพิ่ม instance id · อ่าน commit ไม่ได้แสดง `unknown`
import { readFileSync } from 'node:fs';
import { hostname } from 'node:os';
import { join } from 'node:path';

let cachedCommit: string | null = null;

function readText(p: string): string | null {
  try {
    return readFileSync(p, 'utf8').trim();
  } catch {
    return null;
  }
}

function resolveCommit(gitDir: string): string {
  const head = readText(join(gitDir, 'HEAD'));
  if (!head) return 'unknown';
  if (/^[0-9a-f]{40,64}$/i.test(head)) return head;
  const m = /^ref:\s*(\S+)$/.exec(head);
  if (!m) return 'unknown';
  const ref = m[1];
  const loose = readText(join(gitDir, ref));
  if (loose && /^[0-9a-f]{40,64}$/i.test(loose)) return loose;
  const packed = readText(join(gitDir, 'packed-refs'));
  if (packed) {
    for (const line of packed.split('\n')) {
      const [sha, name] = line.trim().split(/\s+/);
      if (name === ref && sha && /^[0-9a-f]{40,64}$/i.test(sha)) return sha;
    }
  }
  return 'unknown';
}

/** commit แบบสั้น 7 ตัว · อ่านครั้งเดียวตอนเริ่ม (cache ไว้) */
export function shortCommit(): string {
  if (cachedCommit !== null) return cachedCommit;
  let full = 'unknown';
  for (const dir of [process.env.GIT_DIR, '/repo-git'].filter(Boolean) as string[]) {
    full = resolveCommit(dir);
    if (full !== 'unknown') break;
  }
  cachedCommit = full === 'unknown' ? 'unknown' : full.slice(0, 7).toLowerCase();
  return cachedCommit;
}

export interface BuildInfo {
  tag: string;
  mode: 'mock' | 'gpu';
  commit: string;
  utc: string;
  instance: string | null;
}

export function buildInfo(now = new Date()): BuildInfo {
  const mode = process.env.AI_MODE === 'gpu' ? 'gpu' : 'mock';
  return {
    tag: process.env.STUDENT_TAG || 'hw-6b-lraogo',
    mode,
    commit: shortCommit(),
    utc: now.toISOString().replace(/\.\d{3}Z$/, 'Z'),
    instance: mode === 'gpu' ? process.env.INSTANCE_ID || process.env.GPU_INSTANCE_ID || hostname() : null,
  };
}
