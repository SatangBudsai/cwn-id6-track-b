// Mock AI · API contract เดียวกับ vLLM (DESIGN §5, §7 ส่วนที่ 3)
const http = require('http');
const DELAY = parseInt(process.env.MOCK_DELAY_MS || '200', 10);
const PORT = parseInt(process.env.MOCK_PORT || '8000', 10);
const INSTANCE = process.env.MOCK_INSTANCE || '0';
const INTENT = {
  ACCOUNT: 'create_account', ORDER: 'cancel_order', REFUND: 'check_refund_policy',
  CONTACT: 'contact_customer_service', INVOICE: 'check_invoice', PAYMENT: 'check_payment_methods',
  FEEDBACK: 'complaint', DELIVERY: 'delivery_options', SHIPPING: 'change_shipping_address',
  SUBSCRIPTION: 'newsletter_subscription', CANCEL: 'check_cancellation_fee',
};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function parseUser(text) {
  const m = /^\s*\[\[([^:\]]*):(\d+):(\d+)\]\] ?/.exec(text);
  if (!m) return { cat: 'ORDER', conf: 90, len: 120 };
  return { cat: m[1], conf: Math.min(100, parseInt(m[2], 10)), len: parseInt(m[3], 10) };
}
// logprob ที่ floor(exp(lp)*100) = conf พอดี (ใช้กลางช่วง conf..conf+1 กันความคลาดเคลื่อน)
const lpFor = (conf) => (conf >= 100 ? 0 : Math.log((conf + 0.5) / 100));

function chunk(token, logprob) {
  return 'data: ' + JSON.stringify({ choices: [{ index: 0, delta: { content: token },
    logprobs: { content: [{ token, logprob, top_logprobs: [] }] }, finish_reason: null }] }) + '\n\n';
}

const server = http.createServer((req, res) => {
  const url = req.url.split('?')[0];
  if (req.method === 'GET' && url === '/health') { res.writeHead(200, { 'content-type': 'text/plain' }); return res.end('ok'); }
  if (req.method === 'GET' && url === '/v1/models') {
    res.writeHead(200, { 'content-type': 'application/json' });
    return res.end(JSON.stringify({ object: 'list', data: [{ id: 'triage' }, { id: 'base' }] }));
  }
  if (!(req.method === 'POST' && url === '/v1/chat/completions')) { res.writeHead(404); return res.end(); }
  let body = '';
  req.on('data', (d) => (body += d));
  req.on('end', async () => {
    let j; try { j = JSON.parse(body); } catch { res.writeHead(400); return res.end('bad json'); }
    const msgs = Array.isArray(j.messages) ? j.messages : [];
    const user = [...msgs].reverse().find((m) => m.role === 'user');
    const text = user ? (typeof user.content === 'string' ? user.content : JSON.stringify(user.content)) : '';
    const attempt = parseInt(req.headers['x-attempt'] || '1', 10);
    if (/poison/.test(text) || (/fail2/.test(text) && attempt < 3)) {
      res.writeHead(500, { 'content-type': 'application/json' });
      return res.end(JSON.stringify({ error: 'mock failure' }));
    }
    const { cat, conf, len } = parseUser(text);
    res.writeHead(200, { 'content-type': 'text/event-stream', 'cache-control': 'no-cache',
      'x-accel-buffering': 'no', 'x-mock-instance': INSTANCE });
    let closed = false; res.on('close', () => { closed = true; });
    const w = (s) => !closed && res.write(s);
    await sleep(DELAY);
    const intent = INTENT[cat] || 'unknown';
    w(chunk('{"category": "', 0));
    w(chunk(cat, lpFor(conf)));
    w(chunk(`", "intent": "${intent}", "reply": "`, 0));
    let sent = 0;
    while (sent < len && !closed) {
      const n = Math.min(10, len - sent);
      w(chunk('x'.repeat(n), 0)); sent += n;
      if (sent < len) await sleep(100);
    }
    w(chunk('"}', 0));
    w('data: ' + JSON.stringify({ choices: [], usage: { completion_tokens: 6 + Math.ceil(len / 10) } }) + '\n\n');
    w('data: [DONE]\n\n');
    res.end();
  });
});
server.listen(PORT, '0.0.0.0', () => console.log(`mock-ai-${INSTANCE} :${PORT} delay=${DELAY}ms`));
