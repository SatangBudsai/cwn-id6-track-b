'use client';
// ฟอร์มล็อกอิน · ส่งแบบ JSON แล้วไปหน้าของบทบาท · ถ้า JS ยังไม่โหลด form ธรรมดาก็ใช้ได้ (API ตอบ 303)
import { useState } from 'react';

export default function LoginForm({ initialError }: { initialError: string | null }) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(initialError);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      const res = await fetch('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password }),
        cache: 'no-store',
      });
      const body = await res.json().catch(() => ({}));
      if (res.ok && typeof body?.redirect === 'string') {
        window.location.assign(body.redirect);
        return;
      }
      // ไม่บอกว่าชื่อหรือรหัสที่ผิด (FR-01)
      setError(res.status === 401 ? 'ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง' : (body?.error ?? `เข้าสู่ระบบไม่สำเร็จ (HTTP ${res.status})`));
    } catch {
      setError('เชื่อมต่อเซิร์ฟเวอร์ไม่ได้ กรุณาลองใหม่');
    }
    setBusy(false);
  }

  return (
    <form method="post" action="/api/auth/login" onSubmit={onSubmit}>
      <label htmlFor="login-username">ชื่อผู้ใช้</label>
      <input id="login-username" name="username" type="text" autoComplete="username" autoCapitalize="none"
        data-testid="login-username" value={username} onChange={(e) => setUsername(e.target.value)} />
      <label htmlFor="login-password">รหัสผ่าน</label>
      <input id="login-password" name="password" type="password" autoComplete="current-password"
        data-testid="login-password" value={password} onChange={(e) => setPassword(e.target.value)} />
      {error && <p className="error" role="alert" data-testid="login-error">{error}</p>}
      <div className="actions">
        <button type="submit" className="btn primary" data-testid="login-submit" disabled={busy}>
          {busy ? 'กำลังเข้าสู่ระบบ…' : 'เข้าสู่ระบบ'}
        </button>
      </div>
    </form>
  );
}
