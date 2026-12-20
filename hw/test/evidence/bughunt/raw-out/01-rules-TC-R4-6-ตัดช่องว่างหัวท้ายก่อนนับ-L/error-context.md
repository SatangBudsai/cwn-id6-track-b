# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: 01-rules.spec.ts >> TC-R4-6 ตัดช่องว่างหัวท้ายก่อนนับ L
- Location: tests/01-rules.spec.ts:52:1

# Error details

```
Error: TC-R4-6 · ตัดช่องว่างหัวท้ายก่อนนับ L

expect(received).toEqual(expected) // deep equality

- Expected  - 1
+ Received  + 4

- Array []
+ Array [
+   "บรรทัด 2 \"␣␣help␣␣\": ได้ \"OK\" คาด \"INVALID\"",
+   "บรรทัด 3 \"[[ORDER:90:120]]␣␣␣help␣␣\": ได้ \"OK\" คาด \"INVALID\"",
+ ]
```

# Page snapshot

```yaml
- generic [active] [ref=f2e1]:
  - banner [ref=f2e2]:
    - link "SupportTriage หน้าแรก" [ref=f2e3] [cursor=pointer]:
      - /url: /
      - generic [ref=f2e4]: SupportTriage
    - navigation "เมนูหลัก" [ref=f2e5]:
      - link "ส่งงาน" [ref=f2e6] [cursor=pointer]:
        - /url: /submit
      - link "ผล" [ref=f2e7] [cursor=pointer]:
        - /url: /results
    - generic [ref=f2e8]:
      - generic [ref=f2e9]: staff1 · ผู้ส่งงาน · หน่วยงาน U1
      - link "ออกจากระบบ" [ref=f2e10] [cursor=pointer]:
        - /url: /api/auth/logout
  - main [ref=f2e11]:
    - generic [ref=f2e12]:
      - heading "ผลการจัดหมวด" [level=1] [ref=f2e13]
      - paragraph [ref=f2e14]: ผู้ส่งงาน · แสดงหน่วยงาน U1 · รายการใหม่อยู่บน · อัปเดตเองทุก 1 วินาที
      - generic [ref=f2e15]:
        - generic [ref=f2e16]: ทั้งหมด 3 รายการ
        - generic [ref=f2e17]: ปกติ (OK) 3
        - status [ref=f2e18]: อัปเดตล่าสุด 04:10:46
      - list [ref=f2e19]:
        - listitem [ref=f2e20]:
          - generic [ref=f2e21]:
            - link "#10750" [ref=f2e22] [cursor=pointer]:
              - /url: /results/10750
            - generic [ref=f2e23]: ชุด 774 · ข้อที่ 3
            - generic "หน่วยงาน" [ref=f2e24]: U1
            - generic [ref=f2e25]: ปกติ
            - generic [ref=f2e26]:
              - text: "สถานะ:"
              - generic [ref=f2e27]:
                - text: ปกติ
                - generic [ref=f2e28]: (OK)
          - paragraph [ref=f2e29]: "[[ORDER:90:120]] help"
          - generic [ref=f2e30]:
            - generic [ref=f2e31]:
              - term [ref=f2e32]: หมวด
              - definition [ref=f2e33]: ORDER
            - generic [ref=f2e34]:
              - term [ref=f2e35]: เจตนา
              - definition [ref=f2e36]: cancel_order
            - generic [ref=f2e37]:
              - term [ref=f2e38]: ความมั่นใจ
              - definition [ref=f2e39]: 90%
            - generic [ref=f2e40]:
              - term [ref=f2e41]: ความยาวคำตอบร่าง
              - definition [ref=f2e42]: 120 ตัวอักษร
          - generic [ref=f2e43]:
            - generic [ref=f2e44]: "ลำดับหยิบ (seq): 3"
            - generic [ref=f2e45]: "ส่งไป AI: 1/3 ครั้ง"
            - generic [ref=f2e46]: "upstream: 172.20.0.4:8000"
            - generic [ref=f2e47]: "request id: 452746d2067caa32df889b947cb9e4de"
            - generic [ref=f2e48]: "ส่งเมื่อ: 21 ธ.ค. 2569 04:10:43"
          - link "ดูคำตอบร่าง" [ref=f2e50] [cursor=pointer]:
            - /url: /results/10750
        - listitem [ref=f2e51]:
          - generic [ref=f2e52]:
            - link "#10749" [ref=f2e53] [cursor=pointer]:
              - /url: /results/10749
            - generic [ref=f2e54]: ชุด 774 · ข้อที่ 2
            - generic "หน่วยงาน" [ref=f2e55]: U1
            - generic [ref=f2e56]: ปกติ
            - generic [ref=f2e57]:
              - text: "สถานะ:"
              - generic [ref=f2e58]:
                - text: ปกติ
                - generic [ref=f2e59]: (OK)
          - paragraph [ref=f2e60]: help
          - generic [ref=f2e61]:
            - generic [ref=f2e62]:
              - term [ref=f2e63]: หมวด
              - definition [ref=f2e64]: ORDER
            - generic [ref=f2e65]:
              - term [ref=f2e66]: เจตนา
              - definition [ref=f2e67]: cancel_order
            - generic [ref=f2e68]:
              - term [ref=f2e69]: ความมั่นใจ
              - definition [ref=f2e70]: 90%
            - generic [ref=f2e71]:
              - term [ref=f2e72]: ความยาวคำตอบร่าง
              - definition [ref=f2e73]: 120 ตัวอักษร
          - generic [ref=f2e74]:
            - generic [ref=f2e75]: "ลำดับหยิบ (seq): 2"
            - generic [ref=f2e76]: "ส่งไป AI: 1/3 ครั้ง"
            - generic [ref=f2e77]: "upstream: 172.20.0.3:8000"
            - generic [ref=f2e78]: "request id: 4fe130d2e83f7129de98b5745c0942c6"
            - generic [ref=f2e79]: "ส่งเมื่อ: 21 ธ.ค. 2569 04:10:43"
          - link "ดูคำตอบร่าง" [ref=f2e81] [cursor=pointer]:
            - /url: /results/10749
        - listitem [ref=f2e82]:
          - generic [ref=f2e83]:
            - link "#10748" [ref=f2e84] [cursor=pointer]:
              - /url: /results/10748
            - generic [ref=f2e85]: ชุด 774 · ข้อที่ 1
            - generic "หน่วยงาน" [ref=f2e86]: U1
            - generic [ref=f2e87]: ปกติ
            - generic [ref=f2e88]:
              - text: "สถานะ:"
              - generic [ref=f2e89]:
                - text: ปกติ
                - generic [ref=f2e90]: (OK)
          - paragraph [ref=f2e91]: helps
          - generic [ref=f2e92]:
            - generic [ref=f2e93]:
              - term [ref=f2e94]: หมวด
              - definition [ref=f2e95]: ORDER
            - generic [ref=f2e96]:
              - term [ref=f2e97]: เจตนา
              - definition [ref=f2e98]: cancel_order
            - generic [ref=f2e99]:
              - term [ref=f2e100]: ความมั่นใจ
              - definition [ref=f2e101]: 90%
            - generic [ref=f2e102]:
              - term [ref=f2e103]: ความยาวคำตอบร่าง
              - definition [ref=f2e104]: 120 ตัวอักษร
          - generic [ref=f2e105]:
            - generic [ref=f2e106]: "ลำดับหยิบ (seq): 1"
            - generic [ref=f2e107]: "ส่งไป AI: 1/3 ครั้ง"
            - generic [ref=f2e108]: "upstream: 172.20.0.4:8000"
            - generic [ref=f2e109]: "request id: 0f5383744252b092f9ba3a1f29099466"
            - generic [ref=f2e110]: "ส่งเมื่อ: 21 ธ.ค. 2569 04:10:43"
          - link "ดูคำตอบร่าง" [ref=f2e112] [cursor=pointer]:
            - /url: /results/10748
  - contentinfo [ref=f2e113]:
    - generic [ref=f2e114]: hw-6b-lraogo
    - generic [ref=f2e115]: AI_MODE=mock
    - generic [ref=f2e116]: commit b8f7bb1
    - generic [ref=f2e117]: 2026-12-20T21:10:43Z (UTC)
  - alert [ref=f2e118]
  - generic:
    - generic: TC-R4-6 · ตัดช่องว่างหัวท้ายก่อนนับ L · ไม่ผ่าน ✗
    - generic: "✓ บรรทัด 1 \"␣␣helps␣␣\": ได้ OK"
    - generic: "✗ บรรทัด 2 \"␣␣help␣␣\": ได้ OK · คาด INVALID"
    - generic: "✗ บรรทัด 3 \"[[ORDER:90:120]]␣␣␣help␣␣\": ได้ OK · คาด INVALID"
```

# Test source

```ts
  186 |     o['@text'] = (el as HTMLElement).innerText.replace(/\s+/g, ' ').trim();
  187 |     return o;
  188 |   }));
  189 |   return Object.fromEntries(rows.map((r) => [r.unit, r]));
  190 | }
  191 | 
  192 | export async function highlight(loc: Locator, color = '#d00'): Promise<void> {
  193 |   await loc.first().evaluate((el, c) => {
  194 |     (el as HTMLElement).style.outline = `4px solid ${c}`;
  195 |     (el as HTMLElement).style.outlineOffset = '2px';
  196 |     el.scrollIntoView({ block: 'center' });
  197 |   }, color).catch(() => {});
  198 | }
  199 | 
  200 | // ---------- วันที่ตามเวลาไทย ----------
  201 | export function bangkokDate(offsetDays = 0): string {
  202 |   return new Date(Date.now() + 7 * 3600_000 + offsetDays * 86400_000).toISOString().slice(0, 10);
  203 | }
  204 | 
  205 | // ---------- log ของ NGINX (นับเฉพาะบรรทัดใหม่หลัง offset) ----------
  206 | export interface LogLine { rid: string; msec: number; upstream: string; status: number; method: string; uri: string }
  207 | 
  208 | export function logOffset(): number {
  209 |   if (!fs.existsSync(NGINX_LOG)) return 0;
  210 |   return fs.readFileSync(NGINX_LOG, 'utf8').split('\n').filter(Boolean).length;
  211 | }
  212 | 
  213 | export function newLogLines(offset: number, uri = '/v1/chat/completions'): LogLine[] {
  214 |   const lines = fs.readFileSync(NGINX_LOG, 'utf8').split('\n').filter(Boolean).slice(offset);
  215 |   return lines.map((l) => {
  216 |     const f = l.split('|');
  217 |     return { rid: f[0], msec: Number(f[1]), upstream: f[2], status: Number(f[5]), method: f[6], uri: f[7] };
  218 |   }).filter((x) => !uri || x.uri === uri);
  219 | }
  220 | 
  221 | // ---------- docker (ระบุ project เสมอ) ----------
  222 | export function compose(args: string[], project = PROJECT, env: Record<string, string> = {}, timeout = 900_000): string {
  223 |   return execFileSync('docker', ['compose', '--project-directory', APP_DIR, '-f', path.join(APP_DIR, 'docker-compose.yml'), '-p', project, ...args], {
  224 |     encoding: 'utf8', env: { ...process.env, COMPOSE_PROJECT_NAME: project, ...env }, timeout, stdio: ['ignore', 'pipe', 'pipe'],
  225 |   });
  226 | }
  227 | 
  228 | export function containerId(service: string, project = PROJECT): string {
  229 |   const id = compose(['ps', '-q', service], project).trim().split('\n')[0];
  230 |   if (!id) throw new Error(`ไม่พบ container ของ ${service} ใน project ${project}`);
  231 |   return id;
  232 | }
  233 | 
  234 | export function containerIp(service: string, project = PROJECT): string {
  235 |   return execFileSync('docker', ['inspect', '-f', '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}', containerId(service, project)], { encoding: 'utf8' }).trim();
  236 | }
  237 | 
  238 | export function psql(sql: string): string {
  239 |   const env = readEnv();
  240 |   return execFileSync('docker', ['exec', containerId('db'), 'psql', '-U', env.POSTGRES_USER || 'triage', '-d', env.POSTGRES_DB || 'triage', '-At', '-c', sql], { encoding: 'utf8' });
  241 | }
  242 | 
  243 | // ---------- หลักฐาน: จุดตัดสิน (mark) และแถบผลตรวจบนหน้าเว็บ ----------
  244 | interface EvState { t0: number; marks: { t: number; label: string }[] }
  245 | const ev: EvState = { t0: Date.now(), marks: [] };
  246 | export function evStart() { ev.t0 = Date.now(); ev.marks = []; }
  247 | export function evDump() { return { t0: ev.t0, end: Date.now(), marks: ev.marks }; }
  248 | export function mark(label: string) { ev.marks.push({ t: (Date.now() - ev.t0) / 1000, label }); }
  249 | 
  250 | export interface Check { label: string; expected: string | number; actual: string | number | undefined | null; ok?: boolean }
  251 | 
  252 | function isOk(c: Check) { return c.ok ?? String(c.actual) === String(c.expected); }
  253 | 
  254 | // แสดงแถบผลตรวจบนหน้าเว็บ ค้างไว้ hold ms แล้วตรวจผล (ไม่ผ่าน = test ล้มพร้อมรายการที่ไม่ตรง)
  255 | export async function verdict(page: Page, title: string, checks: Check[], hold = 1600, assert = true): Promise<void> {
  256 |   const tc = test.info().title.split(' ')[0];
  257 |   const rows = checks.map((c) => ({ label: c.label, expected: String(c.expected), actual: String(c.actual ?? '—'), ok: isOk(c) }));
  258 |   mark(title);
  259 |   await page.evaluate(({ tc, title, rows }) => {
  260 |     document.getElementById('e2e-verdict')?.remove();
  261 |     const box = document.createElement('div');
  262 |     box.id = 'e2e-verdict';
  263 |     box.setAttribute('style', [
  264 |       'position:fixed', 'top:8px', 'right:8px', 'z-index:2147483647', 'pointer-events:none',
  265 |       'max-width:min(620px, calc(100vw - 16px))', 'max-height:calc(100vh - 16px)', 'overflow:hidden',
  266 |       'background:rgba(255,255,255,.97)', 'border:3px solid #333', 'border-radius:8px', 'padding:8px 10px',
  267 |       'font:13px/1.35 system-ui, sans-serif', 'color:#111', 'box-shadow:0 4px 18px rgba(0,0,0,.35)',
  268 |     ].join(';'));
  269 |     const allOk = rows.every((r) => r.ok);
  270 |     box.style.borderColor = allOk ? '#0a7d2c' : '#c00';
  271 |     const h = document.createElement('div');
  272 |     h.style.cssText = 'font-weight:700;font-size:14px;margin-bottom:4px';
  273 |     h.textContent = `${tc} · ${title} · ${allOk ? 'ผ่าน ✓' : 'ไม่ผ่าน ✗'}`;
  274 |     box.appendChild(h);
  275 |     for (const r of rows) {
  276 |       const d = document.createElement('div');
  277 |       d.style.cssText = `color:${r.ok ? '#0a5d22' : '#b00'};word-break:break-all`;
  278 |       d.textContent = `${r.ok ? '✓' : '✗'} ${r.label}: ได้ ${r.actual}${r.ok ? '' : ` · คาด ${r.expected}`}`;
  279 |       box.appendChild(d);
  280 |     }
  281 |     document.body.appendChild(box);
  282 |   }, { tc, title, rows }).catch(() => {});
  283 |   await page.waitForTimeout(hold);
  284 |   if (assert) {
  285 |     const bad = rows.filter((r) => !r.ok).map((r) => `${r.label}: ได้ "${r.actual}" คาด "${r.expected}"`);
> 286 |     expect(bad, `${tc} · ${title}`).toEqual([]);
      |                                     ^ Error: TC-R4-6 · ตัดช่องว่างหัวท้ายก่อนนับ L
  287 |   }
  288 | }
  289 | 
  290 | // หน้าแสดงผลสำหรับข้อ API/Static: เปิดหน้าเว็บจริงก่อน แล้ววางแผงผลการตรวจทับ
  291 | export async function panel(page: Page, title: string, lines: string[], hold = 1500): Promise<void> {
  292 |   mark(title);
  293 |   await page.evaluate(({ title, lines }) => {
  294 |     document.getElementById('e2e-panel')?.remove();
  295 |     const box = document.createElement('div');
  296 |     box.id = 'e2e-panel';
  297 |     box.setAttribute('style', 'position:fixed;left:8px;bottom:8px;z-index:2147483646;pointer-events:none;max-width:calc(100vw - 16px);max-height:70vh;overflow:hidden;background:#111;color:#e8ffe8;border-radius:8px;padding:8px 10px;font:12px/1.35 ui-monospace,monospace;white-space:pre-wrap;word-break:break-all;opacity:.95');
  298 |     box.textContent = `${title}\n${lines.join('\n')}`;
  299 |     document.body.appendChild(box);
  300 |   }, { title, lines }).catch(() => {});
  301 |   await page.waitForTimeout(hold);
  302 | }
  303 | 
```