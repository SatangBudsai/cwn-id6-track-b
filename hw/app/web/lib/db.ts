import { Pool } from 'pg';

const g = globalThis as unknown as { __triagePool?: Pool };

/** pool เดียวต่อ process (เก็บใน globalThis กัน Next.js โหลดโมดูลซ้ำ) */
export function getPool(): Pool {
  return (g.__triagePool ??= new Pool({
    connectionString: process.env.DATABASE_URL,
    max: 20,
    connectionTimeoutMillis: 5000,
  }));
}

export async function query<T = any>(text: string, params?: any[]): Promise<T[]> {
  const r = await getPool().query(text, params);
  return r.rows as T[];
}
