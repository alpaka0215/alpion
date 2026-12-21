// Alpion 브라우저 추론 엔진 — 서버 없이 이 파일이 신경망 계산을 직접 수행한다(Web Worker).
// infer/engine.py · model/model.py · tokenizer/bpe.py 와 같은 계산을 자바스크립트로 옮긴 것이다.
// 외부 AI 호출 없음: 가중치 파일(weights.bin)을 내려받아 브라우저 안에서 다음 토큰을 계산한다.
'use strict';

const SPECIALS = ['<|pad|>', '<|bos|>', '<|user|>', '<|assistant|>', '<|end|>'];
const N_SPECIAL = 5, BOS = 1, USER = 2, ASSISTANT = 3, END = 4;
const CHUNK_RE = / ?[A-Za-z_$]+|[0-9]+|\n[ \t]*|[ \t]+|[^\x00-\x7f]+|[^\sA-Za-z0-9_$]+|[\s\S]/g;
const SPECIAL_RE = /(<\|pad\|>|<\|bos\|>|<\|user\|>|<\|assistant\|>|<\|end\|>)/;
const enc = new TextEncoder();

let cfg = null, W = null, tok = null, stopFlag = false;
let K = [], V = [], freqs = null;
let bufs = null;

// ---------------- 토크나이저 (바이트 단위 BPE)
class Tokenizer {
  constructor(merges) {
    this.rank = new Map();
    this.bytesOf = SPECIALS.map((s) => enc.encode(s));
    for (let b = 0; b < 256; b++) this.bytesOf.push(new Uint8Array([b]));
    merges.forEach((m, i) => {
      this.rank.set(m[0] * 65536 + m[1], i);
      const a = this.bytesOf[m[0]], b = this.bytesOf[m[1]];
      const c = new Uint8Array(a.length + b.length);
      c.set(a); c.set(b, a.length);
      this.bytesOf.push(c);
    });
    this.cache = new Map();
  }
  encodeChunk(chunk) {
    const hit = this.cache.get(chunk);
    if (hit) return hit;
    let w = Array.from(enc.encode(chunk), (b) => b + N_SPECIAL);
    while (w.length > 1) {
      let best = -1, bestRank = Infinity;
      for (let i = 0; i < w.length - 1; i++) {
        const r = this.rank.get(w[i] * 65536 + w[i + 1]);
        if (r !== undefined && r < bestRank) { bestRank = r; best = i; }
      }
      if (best < 0) break;
      const a = w[best], b = w[best + 1], id = N_SPECIAL + 256 + bestRank, nw = [];
      for (let j = 0; j < w.length; j++) {
        if (j < w.length - 1 && w[j] === a && w[j + 1] === b) { nw.push(id); j++; } else nw.push(w[j]);
      }
      w = nw;
    }
    this.cache.set(chunk, w);
    return w;
  }
  encode(text) {
    const out = [];
    for (const part of text.split(SPECIAL_RE)) {
      if (!part) continue;
      const s = SPECIALS.indexOf(part);
      if (s >= 0) { out.push(s); continue; }
      for (const ch of part.match(CHUNK_RE) || []) out.push(...this.encodeChunk(ch));
    }
    return out;
  }
}

// ---------------- 가중치 불러오기 (float16 → float32)
function halfToFloat(h16) {
  const out = new Float32Array(h16.length);
  for (let i = 0; i < h16.length; i++) {
    const h = h16[i], s = (h & 0x8000) ? -1 : 1, e = (h >> 10) & 0x1f, m = h & 0x3ff;
    out[i] = e === 0 ? s * m * 5.960464477539063e-8 : e === 31 ? (m ? NaN : s * Infinity) : s * (1 + m / 1024) * Math.pow(2, e - 15);
  }
  return out;
}

async function load(base) {
  const meta = await (await fetch(base + 'model.json')).json();
  const vocab = await (await fetch(base + 'vocab.json')).json();
  const res = await fetch(base + 'weights.bin');
  const reader = res.body.getReader();
  const raw = new Uint8Array(meta.bytes);
  let off = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    raw.set(value, off);
    off += value.length;
    postMessage({ type: 'progress', loaded: off, total: meta.bytes });
  }
  const all = halfToFloat(new Uint16Array(raw.buffer));
  cfg = meta.config;
  W = {};
  for (const [name, t] of Object.entries(meta.tensors)) {
    W[name] = all.subarray(t.offset, t.offset + t.shape.reduce((a, b) => a * b, 1));
  }
  tok = new Tokenizer(vocab.merges);
  const d = cfg.dim, hd = d / cfg.n_heads, kd = cfg.n_kv_heads * hd;
  cfg.hd = hd; cfg.kd = kd; cfg.hidden = W['blocks.0.mlp.w1.weight'].length / d;
  freqs = new Float64Array(hd / 2);
  for (let j = 0; j < hd / 2; j++) freqs[j] = 1 / Math.pow(10000, (2 * j) / hd);
  for (let l = 0; l < cfg.n_layers; l++) { K.push(new Float32Array(cfg.ctx * kd)); V.push(new Float32Array(cfg.ctx * kd)); }
  bufs = { x: new Float32Array(d), h: new Float32Array(d), q: new Float32Array(d), att: new Float32Array(d), tmp: new Float32Array(d),
           a: new Float32Array(cfg.hidden), b: new Float32Array(cfg.hidden), sc: new Float32Array(cfg.ctx), logits: new Float32Array(cfg.vocab_size) };
  postMessage({ type: 'ready', params: meta.count, config: { dim: d, n_layers: cfg.n_layers, n_heads: cfg.n_heads, n_kv_heads: cfg.n_kv_heads, ctx: cfg.ctx, vocab_size: cfg.vocab_size } });
}

// ---------------- 신경망 계산
function matvec(Wm, x, y, rows, cols) {            // y = W x  (W: rows x cols, 행 우선)
  const c4 = cols - (cols % 4);
  for (let r = 0, o = 0; r < rows; r++, o += cols) {
    let s0 = 0, s1 = 0, s2 = 0, s3 = 0, i = 0;
    for (; i < c4; i += 4) {
      s0 += Wm[o + i] * x[i]; s1 += Wm[o + i + 1] * x[i + 1]; s2 += Wm[o + i + 2] * x[i + 2]; s3 += Wm[o + i + 3] * x[i + 3];
    }
    for (; i < cols; i++) s0 += Wm[o + i] * x[i];
    y[r] = s0 + s1 + s2 + s3;
  }
}
function rmsnorm(x, w, y) {
  let ss = 0;
  for (let i = 0; i < x.length; i++) ss += x[i] * x[i];
  const r = 1 / Math.sqrt(ss / x.length + 1e-6);
  for (let i = 0; i < x.length; i++) y[i] = x[i] * r * w[i];
}
function rope(v, off, heads, pos) {                // 회전 위치 임베딩: 짝·홀 차원을 한 쌍으로 회전
  const hd = cfg.hd;
  for (let h = 0; h < heads; h++) {
    const base = off + h * hd;
    for (let j = 0; j < hd / 2; j++) {
      const ang = pos * freqs[j], c = Math.cos(ang), s = Math.sin(ang);
      const a = v[base + 2 * j], b = v[base + 2 * j + 1];
      v[base + 2 * j] = a * c - b * s;
      v[base + 2 * j + 1] = a * s + b * c;
    }
  }
}
function step(id, pos) {                           // 토큰 1개를 넣고 다음 토큰의 점수(logits)를 계산 — KV cache 사용
  const d = cfg.dim, hd = cfg.hd, kd = cfg.kd, H = cfg.hidden, rep = cfg.n_heads / cfg.n_kv_heads, scale = 1 / Math.sqrt(hd);
  const { x, h, q, att, tmp, a, b, sc, logits } = bufs;
  x.set(W['emb.weight'].subarray(id * d, (id + 1) * d));
  for (let l = 0; l < cfg.n_layers; l++) {
    const p = 'blocks.' + l + '.', Kl = K[l], Vl = V[l];
    rmsnorm(x, W[p + 'n1.weight'], h);
    matvec(W[p + 'attn.q.weight'], h, q, d, d);
    matvec(W[p + 'attn.k.weight'], h, Kl.subarray(pos * kd, (pos + 1) * kd), kd, d);
    matvec(W[p + 'attn.v.weight'], h, Vl.subarray(pos * kd, (pos + 1) * kd), kd, d);
    rope(q, 0, cfg.n_heads, pos);
    rope(Kl, pos * kd, cfg.n_kv_heads, pos);
    for (let hh = 0; hh < cfg.n_heads; hh++) {     // GQA: query 헤드 rep 개가 key/value 헤드 하나를 공유
      const ko = Math.floor(hh / rep) * hd, qo = hh * hd;
      let mx = -Infinity;
      for (let t = 0; t <= pos; t++) {
        let s = 0;
        const kb = t * kd + ko;
        for (let j = 0; j < hd; j++) s += q[qo + j] * Kl[kb + j];
        s *= scale;
        sc[t] = s;
        if (s > mx) mx = s;
      }
      let z = 0;
      for (let t = 0; t <= pos; t++) { sc[t] = Math.exp(sc[t] - mx); z += sc[t]; }
      for (let j = 0; j < hd; j++) att[qo + j] = 0;
      for (let t = 0; t <= pos; t++) {
        const pw = sc[t] / z;
        if (pw < 1e-9) continue;
        const vb = t * kd + ko;
        for (let j = 0; j < hd; j++) att[qo + j] += pw * Vl[vb + j];
      }
    }
    matvec(W[p + 'attn.o.weight'], att, tmp, d, d);
    for (let i = 0; i < d; i++) x[i] += tmp[i];
    rmsnorm(x, W[p + 'n2.weight'], h);
    matvec(W[p + 'mlp.w1.weight'], h, a, H, d);
    matvec(W[p + 'mlp.w2.weight'], h, b, H, d);
    for (let i = 0; i < H; i++) a[i] = (a[i] / (1 + Math.exp(-a[i]))) * b[i];   // SwiGLU
    matvec(W[p + 'mlp.w3.weight'], a, tmp, d, H);
    for (let i = 0; i < d; i++) x[i] += tmp[i];
  }
  rmsnorm(x, W['norm.weight'], h);
  matvec(W['emb.weight'], h, logits, cfg.vocab_size, d);   // 출력층은 입력 임베딩과 가중치 공유
  return logits;
}

function mulberry32(seed) {
  let a = seed >>> 0;
  return () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
function sample(logits, temperature, topP, rnd) {
  const n = logits.length;
  if (temperature <= 0) { let b = 0; for (let i = 1; i < n; i++) if (logits[i] > logits[b]) b = i; return b; }
  let mx = -Infinity;
  for (let i = 0; i < n; i++) if (logits[i] > mx) mx = logits[i];
  const idx = [], pr = [];
  let z = 0;
  for (let i = 0; i < n; i++) { const p = Math.exp((logits[i] - mx) / temperature); if (p > 1e-7) { idx.push(i); pr.push(p); z += p; } }
  const order = idx.map((_, i) => i).sort((i, j) => pr[j] - pr[i]);
  let cum = 0, keep = 0;
  for (; keep < order.length; keep++) { if (cum >= topP * z) break; cum += pr[order[keep]]; }
  let r = rnd() * cum;
  for (let k = 0; k < keep; k++) { r -= pr[order[k]]; if (r <= 0) return idx[order[k]]; }
  return idx[order[0]];
}

async function generate(m) {
  stopFlag = false;
  const ctx = cfg.ctx, rnd = mulberry32(m.seed || 0);
  let ids = [BOS, USER, ...tok.encode(m.prompt), ASSISTANT];
  let truncated = false;
  if (ids.length > ctx - 16) { ids = ids.slice(0, 2).concat(ids.slice(-(ctx - 18))); truncated = true; }
  const t0 = performance.now();
  let logits = null, pos = 0;
  for (let i = 0; i < ids.length; i++) {             // 요청문 읽기
    logits = step(ids[i], pos++);
    if (i % 16 === 15) { postMessage({ type: 'reading', done: i + 1, total: ids.length }); await new Promise((r) => setTimeout(r, 0)); if (stopFlag) break; }
  }
  const tRead = performance.now();
  const dec = new TextDecoder('utf-8');
  let window = ids.slice(), n = 0, finished = false, slides = 0;
  while (n < m.max_tokens && !stopFlag) {
    const nxt = sample(logits, m.temperature, m.top_p, rnd);
    if (nxt === END || nxt === BOS) { finished = true; break; }
    n++;
    window.push(nxt);
    const piece = dec.decode(tok.bytesOf[nxt], { stream: true });
    if (piece) postMessage({ type: 'token', text: piece });
    if (pos >= ctx) {                                // 컨텍스트가 가득 참 → 뒤쪽 절반만 남기고 다시 읽는다
      window = window.slice(-(ctx / 2));
      pos = 0; slides++;
      for (const id of window) logits = step(id, pos++);
    } else {
      logits = step(nxt, pos++);
    }
    if (n % 4 === 0) await new Promise((r) => setTimeout(r, 0));
  }
  const tail = dec.decode();
  if (tail) postMessage({ type: 'token', text: tail });
  const now = performance.now();
  postMessage({ type: 'done', tokens: n, finished, stopped: stopFlag, slides, truncated, prompt_tokens: ids.length,
                read_seconds: (tRead - t0) / 1000, tok_per_s: n / Math.max(0.001, (now - tRead) / 1000) });
}

onmessage = (e) => {
  const m = e.data;
  if (m.type === 'load') load(m.base).catch((err) => postMessage({ type: 'error', message: String(err) }));
  else if (m.type === 'generate') generate(m).catch((err) => postMessage({ type: 'error', message: String(err) }));
  else if (m.type === 'stop') stopFlag = true;
};
