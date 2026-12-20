import { readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { randomBytes, scryptSync } from 'node:crypto';
import type { Pool } from 'pg';
import { getPool } from '../lib/db';

/** รูปแบบ hash: scrypt$<saltHex>$<hashHex> (ใช้ node:crypto ไม่ต้องพึ่งแพ็กเกจเพิ่ม) */
export function hashPassword(pw: string): string {
  const salt = randomBytes(16);
  return `scrypt$${salt.toString('hex')}$${scryptSync(pw, salt, 64).toString('hex')}`;
}

const TEST_PASSWORD = 'Hw-test-pass';
const SEED_USERS: [string, string, string | null][] = [
  ['staff1', 'submitter', 'U1'],
  ['staff2', 'submitter', 'U2'],
  ['reviewer1', 'reviewer', null],
  ['admin1', 'admin', null],
];

function findSchema(): string {
  const cands = [
    join(process.cwd(), 'db', 'schema.sql'),
    join(process.cwd(), 'web', 'db', 'schema.sql'),
    join(process.cwd(), '..', 'db', 'schema.sql'),
  ];
  const f = cands.find((p) => existsSync(p));
  if (!f) throw new Error('schema.sql not found: ' + cands.join(', '));
  return readFileSync(f, 'utf8');
}

export async function runMigrations(pool: Pool = getPool()): Promise<void> {
  const c = await pool.connect();
  try {
    await c.query('SELECT pg_advisory_lock(3431)'); // กันหลาย instance รันพร้อมกัน
    await c.query(findSchema());
    // seed เฉพาะโหมดจำลอง (โหมด GPU: seed ต่อเมื่อตั้ง SEED_PASSWORD ใน .env)
    const pw = process.env.AI_MODE === 'mock' ? TEST_PASSWORD : process.env.SEED_PASSWORD || '';
    if (pw) {
      for (const [u, role, unit] of SEED_USERS) {
        await c.query(
          'INSERT INTO users (username, password_hash, role, unit) VALUES ($1,$2,$3,$4) ON CONFLICT (username) DO NOTHING',
          [u, hashPassword(pw), role, unit],
        );
      }
    }
  } finally {
    await c.query('SELECT pg_advisory_unlock(3431)').catch(() => {});
    c.release();
  }
}

const g = globalThis as unknown as { __triageMigrated?: Promise<void>; __triageMigratedOk?: boolean };

/** เรียกตอนเริ่มเว็บ (instrumentation.ts) · /api/health ใช้ isMigrated() */
export function ensureMigrated(): Promise<void> {
  return (g.__triageMigrated ??= (async () => {
    for (let i = 0; ; i++) {
      try {
        await runMigrations();
        g.__triageMigratedOk = true;
        return;
      } catch (e) {
        if (i >= 60) throw e;
        await new Promise((r) => setTimeout(r, 1000));
      }
    }
  })());
}
export const isMigrated = () => g.__triageMigratedOk === true;
