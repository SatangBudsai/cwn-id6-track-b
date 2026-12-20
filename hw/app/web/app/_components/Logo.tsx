'use client';
// โลโก้ที่ /logo.svg (B02 วางไฟล์ให้) · ถ้ายังไม่มีไฟล์ ซ่อนรูปแล้วแสดงแค่ชื่อระบบ หน้าไม่พัง
import { useState } from 'react';

export default function Logo() {
  const [ok, setOk] = useState(true);
  return (
    <a href="/" className="brand" aria-label="SupportTriage หน้าแรก">
      {ok && (
        // eslint-disable-next-line @next/next/no-img-element
        <img src="/logo.svg" alt="" width={28} height={28} onError={() => setOk(false)} />
      )}
      <span>SupportTriage</span>
    </a>
  );
}
