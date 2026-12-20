#!/usr/bin/env bash
# รันใน container ทดสอบ (ดู docker-compose.test.yml) · ตรวจ nginx -t ทั้ง 3 ไฟล์ · cluster.sh ทุกคำสั่ง · contract · failover
set -euo pipefail
cd "$(dirname "$0")/.."
pass=0; fail=0
ok()  { echo "PASS  $*"; pass=$((pass + 1)); }
bad() { echo "FAIL  $*"; fail=$((fail + 1)); }
check() { local d="$1"; shift; if "$@"; then ok "$d"; else bad "$d"; fi; }

echo "== 1. bash -n"
check "bash -n cluster.sh" bash -n cluster.sh
check "bash -n vllm_replica.sh" bash -n vllm_replica.sh

echo "== 2. nginx -t ไฟล์ที่ commit ทั้ง 3 ไฟล์ (path จริงของเครื่องที่เช่า)"
mkdir -p /root/hw/results/serving /etc/nginx
sed 's/<AI_API_KEY>/test-key-0123456789abcdef/' api_key.conf.example > /etc/nginx/api_key.conf
for f in nginx.conf nginx_c1.conf nginx_c2.conf; do
  check "nginx -t -c $f" nginx -t -q -c "$PWD/$f"
done
check "ไม่มี key จริงใน nginx*.conf" bash -c '! grep -qiE "Bearer [A-Za-z0-9]{16}" nginx.conf nginx_c1.conf nginx_c2.conf'
rm -f /etc/nginx/api_key.conf

export AI_API_KEY="b10-test-$(head -c 12 /dev/urandom | od -An -tx1 | tr -d ' \n')"
LOG=/hw/results/serving/nginx_access.log
B=http://127.0.0.1:8080
req() {  # $1 model → พิมพ์ X-Upstream
  curl -s -D - -o /dev/null --max-time 30 -X POST "$B/v1/chat/completions" -H "Authorization: Bearer $AI_API_KEY" \
    -H 'Content-Type: application/json' \
    -d '{"model":"'"${1:-triage}"'","stream":true,"stream_options":{"include_usage":true},"max_tokens":256,"logprobs":true,"top_logprobs":1,"messages":[{"role":"user","content":"[[REFUND:75:120]] refund please"}]}' \
    | tr -d '\r' | awk -F': ' 'tolower($1)=="x-upstream"{print $2}'
}

echo "== 3. up-c1"
check "cluster.sh up-c1" ./cluster.sh up-c1
check "smoke c1" ./cluster.sh smoke
ups1="$(for i in 1 2 3 4; do req triage || true; done | sort -u)"
check "c1: ใช้แค่ 127.0.0.1:8001" [ "$ups1" = "127.0.0.1:8001" ]
check "c1: พอร์ต 8002 ปิด" bash -c '[[ $(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8002/v1/models) == 000 ]]'
check "c1: replica ใช้ max-num-seqs 1" grep -q 'seqs=1 ' /tmp/run/replica_0.cfg

echo "== 4. up-c2"
check "cluster.sh up-c2" ./cluster.sh up-c2
check "c2: replica ใช้ max-num-seqs 256" grep -q 'seqs=256 ' /tmp/run/replica_0.cfg
check "smoke c2" ./cluster.sh smoke

echo "== 5. up-c3"
check "cluster.sh up-c3" ./cluster.sh up-c3
check "smoke c3" ./cluster.sh smoke
ups="$(for i in $(seq 1 12); do req triage & done; wait)" || true
check "c3: least_conn กระจายทั้ง 8001 และ 8002" bash -c "grep -q 8001 <<<'$ups' && grep -q 8002 <<<'$ups'"
check "conf_pct ตามส่วนนำ [[REFUND:75:..]] = 75" bash -c '
  curl -sN -X POST '"$B"'/v1/chat/completions -H "Authorization: Bearer $AI_API_KEY" -d "{\"model\":\"triage\",\"stream\":true,\"logprobs\":true,\"top_logprobs\":1,\"messages\":[{\"role\":\"user\",\"content\":\"[[REFUND:75:120]] refund please\"}]}" |
  python3 -c "
import sys,json,math
t,l=\"\",[]
for line in sys.stdin:
    if line.startswith(\"data: {\"):
        for c in json.loads(line[6:])[\"choices\"]:
            t+=c[\"delta\"].get(\"content\") or \"\"; l+=(c.get(\"logprobs\") or {}).get(\"content\") or []
a=json.loads(t); i=t.index(a[\"category\"]); j=i+len(a[\"category\"]); p=s=0
for x in l:
    if p<j and p+len(x[\"token\"])>i: s+=x[\"logprob\"]
    p+=len(x[\"token\"])
assert a[\"category\"]==\"REFUND\" and math.floor(math.exp(s)*100)==75 and len(a[\"reply\"])==120, (a,s)
"'
check "model ไม่รู้จัก → 404" bash -c '[[ $(curl -s -o /dev/null -w "%{http_code}" -X POST '"$B"'/v1/chat/completions -H "Authorization: Bearer $AI_API_KEY" -d "{\"model\":\"nope\",\"messages\":[{\"role\":\"user\",\"content\":\"hi\"}]}") == 404 ]]'
check "non-stream ได้ chat.completion" bash -c 'curl -s -X POST '"$B"'/v1/chat/completions -H "Authorization: Bearer $AI_API_KEY" -d "{\"model\":\"base\",\"max_tokens\":256,\"messages\":[{\"role\":\"user\",\"content\":\"where is my invoice\"}]}" | python3 -c "import sys,json; o=json.load(sys.stdin); a=json.loads(o[\"choices\"][0][\"message\"][\"content\"]); assert a[\"category\"]==\"INVOICE\", a"'
check "max_tokens ตัด → finish_reason length" bash -c 'curl -s -X POST '"$B"'/v1/chat/completions -H "Authorization: Bearer $AI_API_KEY" -d "{\"model\":\"triage\",\"max_tokens\":5,\"messages\":[{\"role\":\"user\",\"content\":\"hi there\"}]}" | python3 -c "import sys,json; o=json.load(sys.stdin); assert o[\"choices\"][0][\"finish_reason\"]==\"length\" and o[\"usage\"][\"completion_tokens\"]==5"'

echo "== 6. stop-gpu1 ระหว่างมีโหลด (failover)"
python3 - "$AI_API_KEY" > /tmp/failover.txt <<'PY' &
import sys, time, json, threading, urllib.request
key = sys.argv[1]; t0 = time.time(); res = []; lock = threading.Lock()
def worker():
    while time.time() - t0 < 12:
        ts = time.time() - t0
        rq = urllib.request.Request("http://127.0.0.1:8080/v1/chat/completions", method="POST",
            headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
            data=json.dumps({"model": "triage", "stream": True, "max_tokens": 256,
                             "messages": [{"role": "user", "content": "track my order"}]}).encode())
        try:
            with urllib.request.urlopen(rq, timeout=60) as r:
                body = r.read().decode(); ok = r.status == 200 and body.rstrip().endswith("data: [DONE]")
                up = r.headers.get("X-Upstream")
        except Exception as e:
            ok, up = False, str(e)[:60]
        with lock: res.append((round(ts, 2), ok, up))
ths = [threading.Thread(target=worker) for _ in range(4)]
[t.start() for t in ths]; [t.join() for t in ths]
for r in res: print(*r)
PY
LOADPID=$!
sleep 4
./cluster.sh stop-gpu1 | tail -1
wait $LOADPID
late_err="$(awk '$1 >= 6 && $2 != "True"' /tmp/failover.txt | wc -l)"
late_8002="$(awk '$1 >= 6 && $NF ~ /8002/' /tmp/failover.txt | wc -l)"   # ตัวท้ายของ X-Upstream = upstream ที่ตอบจริง
retried="$(awk '$1 >= 4 && $3 ~ /8002,$/' /tmp/failover.txt | wc -l)"
echo "  failover: คำขอทั้งหมด $(wc -l < /tmp/failover.txt) · error ทั้งหมด $(awk '$2 != "True"' /tmp/failover.txt | wc -l) · error หลังวินาทีที่ 6 = $late_err · คำขอที่ NGINX ลอง 8002 แล้วส่งต่อ 8001 = $retried"
check "failover: ไม่มี error หลังหยุด GPU 1 (≥ 2 วินาทีหลังหยุด)" [ "$late_err" -eq 0 ]
check "failover: หลังหยุดไม่มีคำตอบที่มาจาก 8002" [ "$late_8002" -eq 0 ]
check "failover: nginx_error.log มีบรรทัดเชื่อม 8002 ไม่ได้" grep -q '127.0.0.1:8002' /hw/results/serving/nginx_error.log

echo "== 7. ล็อก NGINX"
check "access log 9 ช่อง · request_id 32 hex · ป้ายเครื่อง" bash -c "awk -F'|' 'NF!=9 || \$1 !~ /^[0-9a-f]{32}\$/ || \$9 != \"hw-6b-lraogo\" {bad=1} END{exit bad}' $LOG && [ -s $LOG ]"
check "ไม่มี key ในล็อกและสำเนา config" bash -c '! grep -rq "$AI_API_KEY" /hw/results/serving'
check "สำเนา nginx*.conf อยู่ใน results/serving" bash -c 'ls /hw/results/serving/nginx.conf /hw/results/serving/nginx_c1.conf /hw/results/serving/nginx_c2.conf >/dev/null'
lines_before=$(wc -l < $LOG)

echo "== 8. down"
check "cluster.sh down" ./cluster.sh down
check "down: 8001 8002 8080 ปิดหมด" bash -c 'for p in 8001 8002 8080; do [[ $(curl -s -o /dev/null -w "%{http_code}" --max-time 1 http://127.0.0.1:$p/) == 000 ]] || exit 1; done'
check "up-c3 ซ้ำหลัง down · ล็อกเขียนต่อไฟล์เดิม" bash -c "./cluster.sh up-c3 >/dev/null && ./cluster.sh smoke >/dev/null 2>&1 && [ \$(wc -l < $LOG) -gt $lines_before ] && ./cluster.sh down"

echo; echo "สรุป: PASS $pass · FAIL $fail"
[ "$fail" -eq 0 ]
