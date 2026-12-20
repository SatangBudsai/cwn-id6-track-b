# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: 06-tel-sec-trn.spec.ts >> TC-TRN-1 split จาก SEED คำนวณซ้ำได้
- Location: tests/06-tel-sec-trn.spec.ts:160:1

# Error details

```
Error: TC-TRN-1 · split.json เทียบกับ SEED

expect(received).toEqual(expected) // deep equality

- Expected  - 1
+ Received  + 4

- Array []
+ Array [
+   "NONCE (env NONCE หรือ hw/NONCE): ได้ \"ไม่มี\" คาด \"มี\"",
+   "hw/results/train/split.json: ได้ \"ไม่มี\" คาด \"มี\"",
+ ]
```

# Page snapshot

```yaml
- generic [active] [ref=e1]:
  - banner [ref=e2]:
    - link "SupportTriage หน้าแรก" [ref=e3] [cursor=pointer]:
      - /url: /
      - generic [ref=e4]: SupportTriage
    - link "เข้าสู่ระบบ" [ref=e6] [cursor=pointer]:
      - /url: /login
  - main [ref=e7]:
    - generic [ref=e8]:
      - heading "เข้าสู่ระบบ" [level=1] [ref=e9]
      - paragraph [ref=e10]: ระบบจัดหมวดข้อความลูกค้าและคำตอบร่าง
      - generic [ref=e11]:
        - generic [ref=e12]: ชื่อผู้ใช้
        - textbox "ชื่อผู้ใช้" [ref=e13]
        - generic [ref=e14]: รหัสผ่าน
        - textbox "รหัสผ่าน" [ref=e15]
        - button "เข้าสู่ระบบ" [ref=e17] [cursor=pointer]
  - contentinfo [ref=e18]:
    - generic [ref=e19]: hw-6b-lraogo
    - generic [ref=e20]: AI_MODE=mock
    - generic [ref=e21]: commit b8f7bb1
    - generic [ref=e22]: 2026-12-20T21:17:18Z (UTC)
  - alert [ref=e23]
  - generic: "TC-TRN-1 ตรวจ split จาก SEED (Static) NONCE: ไม่มี (ไม่มี env NONCE และไม่มีไฟล์ hw/NONCE) split.json: ไม่มีไฟล์ hw/results/train/split.json ls hw/results: answers quality ผลระยะ M ยังไม่มี → ข้อนี้ไม่ผ่าน (จัดเป็น \"แผนผิด\" ตาม TEST-PLAN)"
  - generic:
    - generic: TC-TRN-1 · split.json เทียบกับ SEED · ไม่ผ่าน ✗
    - generic: "✗ NONCE (env NONCE หรือ hw/NONCE): ได้ ไม่มี · คาด มี"
    - generic: "✗ hw/results/train/split.json: ได้ ไม่มี · คาด มี"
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
      |                                     ^ Error: TC-TRN-1 · split.json เทียบกับ SEED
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