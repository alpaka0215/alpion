"""
자동 테스트 — 구성 요소가 설계대로 동작하는지 확인한다.   python tests/run_tests.py

  1 토크나이저 왕복(한글·특수 토큰 포함)      5 격리 실행기: 무한 루프·메모리 폭주·파일 접근 차단
  2 모델: 인과 마스크(미래 토큰 영향 없음)      6 HTML 실행기: 동작 검사·GLSL 컴파일 오류 검출
  3 KV cache 결과 = 전체 재계산 결과           7 학습: 손실이 실제로 감소 + 체크포인트 이어하기
  4 GQA·가중치 공유·파라미터 수                8 추론 엔진: 시드 고정 시 결과 재현
"""
import os
import subprocess
import sys
import tempfile

import numpy as np
import torch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from model.model import Alpion, make_config  # noqa: E402
from tokenizer.bpe import BPETokenizer  # noqa: E402
from sandbox import runner  # noqa: E402

results = []


def test(name):
    def deco(fn):
        try:
            fn()
            results.append((name, True, ""))
        except Exception as e:  # noqa: BLE001
            results.append((name, False, repr(e)[:200]))
        return fn
    return deco


@test("토크나이저 왕복")
def _():
    tok = BPETokenizer.train("function add(a, b) {\n  return a + b;\n}\n" * 50 + "카운터 앱을 만들어줘 " * 50, 400, verbose=False)
    s = "<|bos|><|user|>카운터 앱 만들어줘 😀<|assistant|>function f() {\n\treturn `x${1}`;\n}<|end|>"
    assert tok.decode(tok.encode(s)) == s
    p = os.path.join(tempfile.mkdtemp(), "v.json")
    tok.save(p)
    assert BPETokenizer.load(p).encode(s) == tok.encode(s)


@test("인과 마스크")
def _():
    torch.manual_seed(0)
    m = Alpion(make_config("tiny", 300)).eval()
    x = torch.randint(0, 300, (1, 30))
    y = x.clone()
    y[0, 20:] = torch.randint(0, 300, (10,))
    a, b = m(x)[0], m(y)[0]
    assert torch.allclose(a[0, :20], b[0, :20], atol=1e-5), "미래 토큰이 과거 출력에 영향을 줌"
    assert not torch.allclose(a[0, 20:], b[0, 20:], atol=1e-5)


@test("KV cache 일치")
def _():
    torch.manual_seed(0)
    m = Alpion(make_config("tiny", 300)).eval()
    x = torch.randint(0, 300, (1, 40))
    full = m(x)[0]
    c = m.new_cache()
    outs = [m(x[:, :25], cache=c, start_pos=0)[0], m(x[:, 25:30], cache=c, start_pos=25)[0]]
    outs += [m(x[:, i:i + 1], cache=c, start_pos=i)[0] for i in range(30, 40)]
    assert (torch.cat(outs, 1) - full).abs().max() < 1e-4


@test("GQA·가중치 공유")
def _():
    cfg = make_config("tiny", 300)
    m = Alpion(cfg)
    assert m.head.weight is m.emb.weight
    att = m.blocks[0].attn
    assert att.k.weight.shape[0] == cfg.n_kv_heads * (cfg.dim // cfg.n_heads) < att.q.weight.shape[0]
    assert m.num_params() == sum(p.numel() for p in m.parameters())


@test("JS 격리 실행(무한 루프·메모리·권한)")
def _():
    r = runner.run_js_batch([
        {"id": 0, "code": "function f(a){return a*2}", "tests": [["f(2)", 4], ["f(3)", 7]]},
        {"id": 1, "code": "while(true){}", "tests": []},
        {"id": 2, "code": "const a=[];while(true){a.push(new Array(1000).fill(1))}", "tests": []},
        {"id": 3, "code": "require('fs').writeFileSync('/tmp/zc_escape','x')", "tests": []},
        {"id": 4, "code": "function g(){return 1}", "tests": [["g()", 1]]}])
    assert r[0]["passed"] == 1 and r[0]["fail"]["expr"] == "f(3)"
    assert "timed out" in r[1]["error"]
    assert r[2]["error"] and r[3]["error"] and not os.path.exists("/tmp/zc_escape")
    assert r[4]["passed"] == 1, "충돌 뒤에도 다음 작업을 계속 처리해야 함"


@test("HTML 실행기(동작 검사·GLSL 오류)")
def _():
    h = ('<!DOCTYPE html><html><body><p id="n">0</p><button id="b">+</button><script>let n=0;'
         'document.getElementById("b").addEventListener("click",()=>{n+=2;document.getElementById("n").textContent=n});</script></body></html>')
    r = runner.run_html(h, [{"t": "click", "s": "#b", "n": 3}, {"t": "num", "s": "#n", "v": 6}])
    assert r["loaded"] and not r["errors"] and not r["failed"]
    r = runner.run_html(h, [{"t": "click", "s": "#b"}, {"t": "num", "s": "#n", "v": 5}])
    assert r["failed"]
    bad = ("<canvas id=c></canvas><script>const gl=document.getElementById('c').getContext('webgl');const s=gl.createShader(gl.VERTEX_SHADER);"
           "gl.shaderSource(s,'void main(){gl_Position=vec4(0.0)');gl.compileShader(s);</script>")
    assert any("GLSL" in e for e in runner.run_html(bad)["errors"])
    assert runner.run_html("<script>while(true){}</script>")["errors"]
    assert runner.static_check(h.replace('id="n"', 'id="m"'), "html")


@test("학습: 손실 감소·체크포인트 이어하기")
def _():
    d = tempfile.mkdtemp()
    rng = np.random.default_rng(0)
    base = rng.integers(5, 60, 64)
    np.tile(base, 400).astype(np.uint16).tofile(os.path.join(d, "t.bin"))
    cmd = [sys.executable, os.path.join(ROOT, "train.py"), "--preset", "tiny", "--vocab-size", "64", "--data", os.path.join(d, "t.bin"),
           "--val", os.path.join(d, "t.bin"), "--out", os.path.join(d, "ck"), "--block", "64", "--batch", "8", "--lr", "3e-3", "--warmup", "5",
           "--eval-every", "20", "--save-every", "20", "--log", os.path.join(d, "log.jsonl"), "--amp", "off"]
    subprocess.run(cmd + ["--max-steps", "40"], check=True, capture_output=True, cwd=ROOT)
    ck1 = torch.load(os.path.join(d, "ck", "last.pt"))
    h = ck1["meta"]["history"]
    assert h[-1]["val_loss"] < h[0]["val_loss"] - 0.3, "손실이 줄지 않음"
    subprocess.run(cmd + ["--max-steps", "60", "--resume"], check=True, capture_output=True, cwd=ROOT)
    ck2 = torch.load(os.path.join(d, "ck", "last.pt"))
    assert ck2["step"] == 60 and ck2["meta"]["history"][-1]["val_loss"] <= h[-1]["val_loss"] + 0.05


@test("추론 엔진 재현성")
def _():
    from infer.engine import Engine, latest_checkpoint
    ck = latest_checkpoint()
    assert ck, "체크포인트 없음(학습 후 실행)"
    e = Engine(ck)
    a, _ = e.complete("counter", temperature=0.8, seed=3, max_new_tokens=30)
    b, _ = e.complete("counter", temperature=0.8, seed=3, max_new_tokens=30)
    assert a == b


if __name__ == "__main__":
    for name, ok, msg in results:
        print(("PASS  " if ok else "FAIL  ") + name + ("  → " + msg if msg else ""))
    runner.close()
    print(f"\n{sum(1 for r in results if r[1])}/{len(results)} 통과")
    sys.exit(0 if all(r[1] for r in results) else 1)
