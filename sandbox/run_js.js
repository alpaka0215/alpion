// JavaScript 실행 검증기 — 생성된 코드를 격리된 vm 컨텍스트에서 시간 제한을 두고 실행한다.
// 이 프로세스는 `node --permission --allow-fs-read=<sandbox 폴더>` 로 띄워 파일 쓰기·프로세스 실행·네트워크 모듈 접근을 막는다.
// 입력(JSON 한 줄): {id, code, tests:[[표현식, 기대값], ...], mode:"check"|"run"}
// 출력(JSON 한 줄): {id, syntax_ok, run_ok, passed, total, error, fail:{expr, want, got}}
const vm = require('vm');
const readline = require('readline');

function norm(v) {
  return JSON.stringify(v, (k, x) => {
    if (typeof x === 'number') { if (Number.isNaN(x)) return 'NaN'; if (!Number.isFinite(x)) return String(x); return Math.round(x * 1e6) / 1e6; }
    if (x === undefined) return '__undefined__';
    if (typeof x === 'function') return '__function__';
    if (x instanceof Map) return { __map__: [...x.entries()] };
    if (x instanceof Set) return { __set__: [...x.values()] };
    return x;
  });
}
function syntaxCheck(code) {
  try { new vm.Script(code); return null; } catch (e1) {
    if (/\b(import|export)\b/.test(code)) {
      try { new vm.SourceTextModule(code); return null; } catch (e2) { return e2.name + ': ' + e2.message; }
    }
    return e1.name + ': ' + e1.message;
  }
}
function run(job) {
  const out = { id: job.id, syntax_ok: false, run_ok: false, passed: 0, total: (job.tests || []).length, error: null };
  const se = syntaxCheck(job.code);
  if (se) { out.error = se; return out; }
  out.syntax_ok = true;
  if (job.mode === 'check') { out.run_ok = true; return out; }
  const logs = [];
  const ctx = vm.createContext({ console: { log: (...a) => { if (logs.length < 20) logs.push(a.map(String).join(' ')); }, error() {}, warn() {}, info() {} } },
    { codeGeneration: { strings: false, wasm: false } });
  try { vm.runInContext(job.code, ctx, { timeout: 2000 }); out.run_ok = true; }
  catch (e) { out.error = (e && e.name ? e.name + ': ' : '') + (e && e.message || e); return out; }
  for (const [expr, want] of job.tests || []) {
    let got;
    try { got = norm(vm.runInContext(expr, ctx, { timeout: 2000 })); }
    catch (e) { got = 'ERROR ' + (e && e.name ? e.name + ': ' : '') + (e && e.message || e); }
    if (got === norm(want)) out.passed++;
    else if (!out.fail) out.fail = { expr, want: norm(want), got: String(got).slice(0, 120) };
  }
  out.logs = logs.slice(0, 5);
  return out;
}
const rl = readline.createInterface({ input: process.stdin });
rl.on('line', line => {
  line = line.trim(); if (!line) return;
  let res;
  try { res = run(JSON.parse(line)); } catch (e) { res = { id: null, error: 'harness: ' + e.message }; }
  process.stdout.write(JSON.stringify(res) + '\n');
});
