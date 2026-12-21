// HTML 실행 검증기 — 생성된 페이지를 헤드리스 Chrome(네트워크 차단, 임시 프로필)에서 실제로 실행한다.
// 표준입력으로 JSON 한 줄씩 받고 {id, html, checks, frames} 결과를 JSON 한 줄씩 출력한다.
//   결과: {id, loaded, errors[], failed[], draws, alerts[], ms}
// 가상 시계를 써서 setTimeout/setInterval/requestAnimationFrame 을 즉시 진행시키므로 빠르고 결정적이다.
const fs = require('fs');
const os = require('os');
const path = require('path');
const readline = require('readline');
const puppeteer = require('puppeteer-core');

const CHROME = process.env.CHROME_PATH ||
  ['/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser',
   '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
   'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe'].find(p => fs.existsSync(p));
const CONCURRENCY = parseInt(process.env.ZC_CONCURRENCY || '3', 10);

// ---- 페이지 스크립트보다 먼저 실행되는 설치 코드 ----
function INSTALL() {
  const zc = window.__zc = { errors: [], draws: 0, now: 0, timers: [], rafs: [], id: 1, alerts: [],
                             fetchFail: false, fetchData: null, rst: window.setTimeout.bind(window) };
  const err = m => { if (zc.errors.length < 8) zc.errors.push(String(m).slice(0, 300)); };
  window.addEventListener('error', e => err(e.message || 'error'));
  window.addEventListener('unhandledrejection', e => err('UnhandledRejection: ' + (e.reason && e.reason.message || e.reason)));
  window.setTimeout = (fn, d) => { const id = zc.id++; zc.timers.push({ id, fn, at: zc.now + (+d || 0), every: 0 }); return id; };
  window.setInterval = (fn, d) => { const id = zc.id++; const ev = Math.max(1, +d || 0); zc.timers.push({ id, fn, at: zc.now + ev, every: ev }); return id; };
  window.clearTimeout = window.clearInterval = id => { zc.timers = zc.timers.filter(t => t.id !== id); };
  window.requestAnimationFrame = cb => { const id = zc.id++; zc.rafs.push({ id, cb }); return id; };
  window.cancelAnimationFrame = id => { zc.rafs = zc.rafs.filter(r => r.id !== id); };
  const RealDate = Date, base = RealDate.now();
  performance.now = () => zc.now;
  window.Date = class extends RealDate {
    constructor(...a) { if (a.length === 0) super(base + zc.now); else super(...a); }
    static now() { return base + zc.now; }
  };
  zc.advance = frames => {
    for (let f = 0; f < frames; f++) {
      zc.now += 16;
      let guard = 0;
      for (;;) {
        const due = zc.timers.filter(t => t.at <= zc.now).sort((a, b) => a.at - b.at)[0];
        if (!due || guard++ > 200) break;
        if (due.every) due.at += due.every; else zc.timers = zc.timers.filter(t => t !== due);
        try { typeof due.fn === 'function' ? due.fn() : (0, eval)(due.fn); } catch (e) { err(e && e.message || e); }
      }
      const rafs = zc.rafs; zc.rafs = [];
      for (const r of rafs) { try { r.cb(zc.now); } catch (e) { err(e && e.message || e); } }
    }
  };
  window.alert = m => { zc.alerts.push(String(m)); };
  window.confirm = () => true;
  window.prompt = () => '';
  window.fetch = () => zc.fetchFail ? Promise.reject(new Error('Network error'))
    : Promise.resolve({ ok: true, status: 200,
        json: async () => zc.fetchData || [1, 2, 3, 4, 5].map(i => ({ id: i, name: 'Item ' + i, title: 'Title ' + i, body: 'Body ' + i, email: 'u' + i + '@a.com', username: 'user' + i, completed: i % 2 === 0 })),
        text: async () => 'ok' });
  const count = (proto, names) => { if (!proto) return; for (const n of names) { const o = proto[n]; if (typeof o !== 'function') continue; proto[n] = function (...a) { zc.draws++; return o.apply(this, a); }; } };
  count(window.CanvasRenderingContext2D && CanvasRenderingContext2D.prototype,
    ['fillRect', 'strokeRect', 'fill', 'stroke', 'fillText', 'strokeText', 'drawImage', 'putImageData']);
  for (const C of [window.WebGLRenderingContext, window.WebGL2RenderingContext]) {
    if (!C) continue;
    count(C.prototype, ['drawArrays', 'drawElements']);
    const cs = C.prototype.compileShader, lp = C.prototype.linkProgram;
    C.prototype.compileShader = function (s) { cs.call(this, s); if (!this.getShaderParameter(s, this.COMPILE_STATUS)) err('GLSL compile error: ' + this.getShaderInfoLog(s)); };
    C.prototype.linkProgram = function (p) { lp.call(this, p); if (!this.getProgramParameter(p, this.LINK_STATUS)) err('GL link error: ' + this.getProgramInfoLog(p)); };
  }
}

// ---- 페이지 안에서 검사 절차를 수행하는 코드 ----
async function RUN(checks, frames) {
  const zc = window.__zc, failed = [];
  const flush = () => new Promise(r => zc.rst(r, 0));
  const find = s => {
    if (!s) return document.body;
    if (s.startsWith('text=')) {
      const t = s.slice(5);
      const all = [...document.querySelectorAll('button,a,input[type=button],input[type=submit],[role=button],label,li,summary,span,div,h1,h2,h3,p,td')];
      const hit = all.filter(e => ((e.value || '') + (e.textContent || '')).includes(t));
      return hit.find(e => e.matches('button,a,input,[role=button],summary')) || hit[hit.length - 1] || null;
    }
    try { return document.querySelector(s); } catch (e) { return null; }
  };
  const visible = el => { for (let e = el; e && e.nodeType === 1; e = e.parentElement) { if (e.hidden || getComputedStyle(e).display === 'none' || getComputedStyle(e).visibility === 'hidden') return false; } return true; };
  await flush(); zc.advance(frames || 0); await flush();
  for (let i = 0; i < (checks || []).length; i++) {
    const c = checks[i]; let ok = true, got;
    try {
      const el = c.s !== undefined ? find(c.s) : null;
      switch (c.t) {
        case 'sel': got = document.querySelectorAll(c.s).length; ok = got >= (c.min === undefined ? 1 : c.min) && (c.max === undefined || got <= c.max); break;
        case 'nonempty': got = el ? (el.textContent || el.value || '').trim() : null; ok = !!got; break;
        case 'text': got = el ? (el.textContent + ' ' + (el.value || '')) : null; ok = !!el && got.includes(c.has); break;
        case 'notext': got = el ? el.textContent : ''; ok = !got.includes(c.has); break;
        case 'eq': got = el ? (el.textContent || el.value || '').trim() : null; ok = got === String(c.v); break;
        case 'num': { const m = el && (el.textContent || el.value || '').replace(/,/g, '').match(/-?\d+(\.\d+)?/); got = m ? parseFloat(m[0]) : null; ok = got !== null && Math.abs(got - c.v) < 1e-6; break; }
        case 'src': ok = document.documentElement.outerHTML.toLowerCase().includes(String(c.has).toLowerCase()); break;
        case 'cls': got = el ? el.className : null; ok = !!el && el.classList.contains(c.c) === (c.on !== false); break;
        case 'vis': got = el ? visible(el) : null; ok = !!el && got === (c.on !== false); break;
        case 'click': if (!el) { ok = false; break; } for (let k = 0; k < (c.n || 1); k++) { el.click(); await flush(); } break;
        case 'input': if (!el) { ok = false; break; } el.value = c.v; el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); break;
        case 'key': for (let k = 0; k < (c.n || 1); k++) { for (const tp of ['keydown', 'keyup']) { const ev = new KeyboardEvent(tp, { key: c.k, code: c.code || c.k, bubbles: true }); (el || document.activeElement || document.body).dispatchEvent(ev); } zc.advance(1); } break;
        case 'keydown': (el || document.body).dispatchEvent(new KeyboardEvent('keydown', { key: c.k, code: c.code || c.k, bubbles: true })); break;
        case 'keyup': (el || document.body).dispatchEvent(new KeyboardEvent('keyup', { key: c.k, code: c.code || c.k, bubbles: true })); break;
        case 'mouse': { const cv = el || document.querySelector('canvas'); if (!cv) { ok = false; break; } const r = cv.getBoundingClientRect(); for (const tp of (c.ev || ['mousemove', 'mousedown', 'mouseup', 'click'])) cv.dispatchEvent(new MouseEvent(tp, { clientX: r.left + (c.x || 10), clientY: r.top + (c.y || 10), bubbles: true, buttons: 1 })); break; }
        case 'submit': if (!el) { ok = false; break; } el.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })); break;
        case 'tick': zc.advance(c.n || 1); break;
        case 'draw': got = zc.draws; ok = got >= (c.min === undefined ? 1 : c.min) && (c.max === undefined || got <= c.max); break;
        case 'alert': got = zc.alerts.join('|'); ok = got.includes(c.has || ''); break;
        case 'fetchfail': zc.fetchFail = true; break;
        case 'style': got = el ? getComputedStyle(el)[c.p] : null; ok = !!el && String(got).replace(/\s/g, '') === String(c.v).replace(/\s/g, ''); break;
        case 'ls': got = localStorage.getItem(c.k); ok = got !== null && (c.has === undefined || got.includes(c.has)); break;
        default: ok = false; got = 'unknown check';
      }
    } catch (e) { ok = false; got = 'check error: ' + e.message; }
    await flush();
    if (!ok && failed.length < 5) failed.push({ i, t: c.t, s: c.s, want: c.v !== undefined ? c.v : (c.has !== undefined ? c.has : c.min), got: got === undefined ? null : String(got).slice(0, 80) });
  }
  return { errors: zc.errors, failed, draws: zc.draws, alerts: zc.alerts.slice(0, 5) };
}

let browser = null, launching = null, userDir = null, jobSeq = 0;
async function getBrowser() {
  if (browser && browser.connected) return browser;
  if (launching) return launching;                               // 동시에 여러 번 띄우지 않도록 한 번만 실행
  launching = (async () => {
    userDir = fs.mkdtempSync(path.join(os.tmpdir(), 'zc-chrome-'));
    const args = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--disable-dev-shm-usage',
                  '--disable-extensions', '--disable-background-networking', '--no-first-run',
                  '--host-resolver-rules=MAP * ~NOTFOUND'];          // 외부 네트워크 접근 차단
    if (process.getuid && process.getuid() === 0) args.push('--no-sandbox');   // root(컨테이너)에서는 Chrome 내부 샌드박스를 켤 수 없다
    browser = await puppeteer.launch({ executablePath: CHROME, headless: true, userDataDir: userDir, args });
    return browser;
  })();
  try { return await launching; } finally { launching = null; }
}
async function killBrowser() {
  const b = browser; browser = null;
  if (!b) return;
  try { await withTimeout(b.close(), 2000, 'x'); } catch (_) { try { b.process().kill('SIGKILL'); } catch (_) {} }
}
const withTimeout = (p, ms, msg) => Promise.race([p, new Promise((_, rej) => setTimeout(() => rej(new Error(msg)), ms))]);

// 어떤 단계에서 멈추더라도 작업 하나가 20초를 넘기면 실패로 처리하고 브라우저를 새로 띄운다
async function runOne(job) {
  let timer;
  const guard = new Promise(res => { timer = setTimeout(async () => { await killBrowser(); res({ id: job.id, loaded: false, errors: ['harness timeout (20s)'], failed: [], draws: 0, alerts: [], ms: 20000 }); }, 20000); });
  try { return await Promise.race([runOneInner(job), guard]); } finally { clearTimeout(timer); }
}

async function runOneInner(job) {
  const t0 = Date.now();
  const out = { id: job.id, loaded: false, errors: [], failed: [], draws: 0, alerts: [] };
  let page;
  try {
    const b = await getBrowser();
    page = await b.newPage();
    await page.setViewport({ width: job.width || 900, height: job.height || 700 });
    page.on('pageerror', e => { if (out.errors.length < 8) out.errors.push(String(e.message || e).slice(0, 300)); });
    await page.evaluateOnNewDocument(INSTALL);
    await page.setRequestInterception(true);                 // 가짜 주소 하나만 응답하고 나머지 요청은 모두 차단
    const url = 'http://zc' + (++jobSeq) + '.local/';          // 작업마다 다른 출처 → localStorage 등이 서로 섞이지 않는다
    page.on('request', req => {
      if (req.url() === url) req.respond({ status: 200, contentType: 'text/html; charset=utf-8', body: job.html });
      else req.abort();
    });
    await withTimeout(page.goto(url, { waitUntil: 'load', timeout: 4000 }), 4500, 'load timeout (무한 루프 가능성)');
    out.loaded = true;
    const r = await withTimeout(page.evaluate(RUN, job.checks || [], job.frames === undefined ? 30 : job.frames), 6000, 'run timeout (무한 루프 가능성)');
    out.errors = [...new Set([...out.errors, ...r.errors])];
    out.failed = r.failed; out.draws = r.draws; out.alerts = r.alerts;
  } catch (e) {
    out.errors.push(String(e.message || e).slice(0, 300));
    if (/timeout/.test(String(e.message))) { await killBrowser(); page = null; }
  }
  if (page) { try { await withTimeout(page.close(), 2000, 'close'); } catch (_) {} }
  out.ms = Date.now() - t0;
  return out;
}

(async () => {
  if (!CHROME) { console.log(JSON.stringify({ fatal: 'Chrome/Chromium 을 찾지 못했습니다. CHROME_PATH 환경변수를 지정하세요.' })); process.exit(2); }
  const rl = readline.createInterface({ input: process.stdin });
  const queue = []; let active = 0, closed = false;
  const pump = () => {
    while (active < CONCURRENCY && queue.length) {
      const job = queue.shift(); active++;
      runOne(job).then(r => { process.stdout.write(JSON.stringify(r) + '\n'); })
        .finally(() => { active--; pump(); if (closed && !active && !queue.length) finish(); });
    }
  };
  const finish = async () => { try { if (browser) await browser.close(); } catch (_) {} try { fs.rmSync(userDir, { recursive: true, force: true }); } catch (_) {} process.exit(0); };
  rl.on('line', line => { line = line.trim(); if (!line) return; try { queue.push(JSON.parse(line)); } catch (e) { process.stdout.write(JSON.stringify({ id: null, errors: ['bad json'] }) + '\n'); } pump(); });
  rl.on('close', () => { closed = true; if (!active && !queue.length) finish(); });
})();
