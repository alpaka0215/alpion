"""
Alpion 자동 평가 — 학습에 쓰지 않은 문제로 실제 생성·실행해서 측정한다.

  python eval/benchmark.py --ckpt checkpoints/stage2/last.pt --out results/benchmark.json

측정 항목: 문법 정확도 / 실행 성공률 / 요구사항 충족률(테스트·동작 검사 통과) / 알고리즘 정확도 /
          오류 수정 성공률 / 장문 생성 안정성 / 추론 속도 / 메모리 / 학습 데이터 암기 여부 / 에이전트 효과
평가 세트: test_indist(같은 종류·새 표현), test_combo(학습에서 제외한 조건 조합), test_novel(학습에서 제외한 알고리즘),
          novel_web(생성기에 없는 직접 쓴 웹 과제 — 분포 밖)
모든 수치는 이 스크립트가 실제로 생성하고 실행한 결과이며 추정치는 없다.
"""
import argparse
import difflib
import json
import multiprocessing as mp
import os
import random
import resource
import sys
import time
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

UI = {"counter", "todo", "darkmode", "modal", "tabs", "accordion", "form", "clock", "stopwatch", "countdown", "randomcolor", "calculator",
      "cardgrid", "landing", "fetchlist", "searchfilter", "converter", "guess", "charcount"}
GL = {"glshape", "glcube", "shader"}


def category(e):
    f = e["family"]
    if f == "fn":
        return "알고리즘·자료구조 함수"
    if f == "pipe":
        return "조합형 처리 함수"
    if f == "fix_js":
        return "JS 오류 수정"
    if f == "fix_html":
        return "HTML 오류 수정"
    if f == "edit":
        return "기존 코드 편집"
    if f.startswith("css_"):
        return "CSS"
    if f in UI:
        return "UI 페이지(HTML/CSS/JS)"
    if f in GL:
        return "WebGL·GLSL"
    if f == "novel_web":
        return "분포 밖 웹 과제"
    return "Canvas 게임·물리·애니메이션"


# 생성기에 없는(학습 분포 밖) 직접 작성 과제. 검사는 느슨하게: 오류 없이 실행되고, 최소한의 요소가 있는지.
NOVEL_WEB = [
    ("가위바위보 게임을 만들어줘. 가위, 바위, 보 버튼 3개와 결과 표시.", [{"t": "sel", "s": "button", "min": 3}, {"t": "src", "has": "가위"}, {"t": "click", "s": "button"}]),
    ("BMI 계산기를 만들어줘. 키와 몸무게를 입력하면 BMI를 계산해서 보여줘.", [{"t": "sel", "s": "input", "min": 2}, {"t": "src", "has": "BMI"}]),
    ("틱택토 게임을 만들어줘. 3x3 칸을 번갈아 클릭하고 승자를 표시해줘.", [{"t": "src", "has": "X"}, {"t": "sel", "s": "button, td, .cell, canvas", "min": 1}]),
    ("메모장 앱을 만들어줘. 텍스트를 입력하고 저장 버튼을 누르면 localStorage에 저장.", [{"t": "sel", "s": "textarea"}, {"t": "src", "has": "localStorage"}]),
    ("주사위 굴리기 버튼을 만들어줘. 누를 때마다 1부터 6 사이 숫자를 보여줘.", [{"t": "sel", "s": "button"}, {"t": "click", "s": "button"}, {"t": "src", "has": "6"}]),
    ("4지선다 퀴즈 앱을 만들어줘. 문제 3개와 점수 표시.", [{"t": "sel", "s": "button", "min": 4}]),
    ("Canvas로 비가 내리는 애니메이션을 만들어줘.", [{"t": "sel", "s": "canvas"}, {"t": "tick", "n": 30}, {"t": "draw", "min": 30}]),
    ("카드 짝 맞추기(메모리) 게임을 만들어줘. 4x4 카드.", [{"t": "sel", "s": ".card, button, td", "min": 16}]),
    ("별 5개로 평점을 매기는 별점 UI를 만들어줘.", [{"t": "src", "has": "★"}]),
    ("3D RPG 게임을 만들어줘. 캐릭터 이동, 몬스터, 인벤토리 포함.", [{"t": "sel", "s": "canvas"}, {"t": "src", "has": "inventory"}, {"t": "tick", "n": 30}, {"t": "draw", "min": 30}]),
    ("실시간 전략 시뮬레이션 게임을 만들어줘. 유닛 생산과 자원 채집.", [{"t": "sel", "s": "canvas"}, {"t": "src", "has": "unit"}, {"t": "tick", "n": 30}, {"t": "draw", "min": 30}]),
    ("WebGL2로 조명(퐁 셰이딩)이 적용된 회전하는 구를 렌더링해줘.", [{"t": "src", "has": "webgl2"}, {"t": "src", "has": "normal"}, {"t": "tick", "n": 20}, {"t": "draw", "min": 10}]),
    ("원 여러 개가 중력으로 떨어져 바닥에 쌓이는 물리 엔진을 Canvas로 만들어줘.", [{"t": "sel", "s": "canvas"}, {"t": "src", "has": "gravity"}, {"t": "tick", "n": 60}, {"t": "draw", "min": 60}]),
    ("Build a tip calculator with a bill amount input and a tip percentage slider.", [{"t": "sel", "s": "input", "min": 2}, {"t": "src", "has": "tip"}]),
    ("Create a digital piano with 8 keys that play different notes using the Web Audio API.", [{"t": "src", "has": "AudioContext"}, {"t": "sel", "s": "button, .key", "min": 8}]),
    ("Build a kanban board with three columns where cards can be added.", [{"t": "src", "has": "column"}, {"t": "sel", "s": "button"}]),
]


def worker(args):
    """한 프로세스가 맡은 문제들을 생성한다(코어 1개 사용)."""
    ckpt, items, max_new, agent_mode = args
    import torch
    torch.set_num_threads(1)
    from infer.engine import Engine
    eng = Engine(ckpt)
    out = []
    if agent_mode:
        from agent.agent import Agent
        ag = Agent(eng, max_attempts=4)
    for e in items:
        t0 = time.time()
        if agent_mode:
            kw = {"tests": e.get("tests"), "checks": e.get("checks")} if agent_mode == "tests" else {}
            r = ag.run(e["prompt"], temperature=0.0, max_new_tokens=max_new, seed=0, **kw)
            out.append({"id": e["id"], "output": r["code"], "attempts": r["attempts"], "tokens": r["tokens"], "agent_ok": r["ok"],
                        "seconds": round(time.time() - t0, 2)})
        else:
            text, st = eng.complete(e["prompt"], temperature=0.0, max_new_tokens=max_new)
            out.append({"id": e["id"], "output": text.strip("\n"), "tokens": st["tokens"], "tok_per_s": st["tok_per_s"], "finished": st["finished"],
                        "slides": st["window_slides"], "prompt_tokens": st["prompt_tokens"], "seconds": st["seconds"]})
    return out, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


def generate_all(ckpt, items, workers, max_new, agent_mode=None):
    shards = [items[i::workers] for i in range(workers)]
    with mp.get_context("spawn").Pool(workers) as pool:
        res = pool.map(worker, [(ckpt, s, max_new, agent_mode) for s in shards])
    outs = {}
    for lst, _ in res:
        for o in lst:
            outs[o["id"]] = o
    return outs, max(m for _, m in res)


def judge(items, outs):
    """생성 결과를 실제로 검사·실행해 항목별 판정을 붙인다."""
    from sandbox import runner
    rows = []
    js_jobs, html_jobs = [], []
    for i, e in enumerate(items):
        o = outs[e["id"]]
        code = o["output"]
        errs = runner.static_check(code, e["kind"]) if code.strip() else ["빈 출력"]
        row = {"id": e["id"], "split": e["split"], "family": e["family"], "category": category(e), "kind": e["kind"], "task": e["task"],
               "syntax_ok": not errs, "exec_ok": False, "req_ok": False, "error": errs[0] if errs else None,
               "exact": code.strip() == e.get("code", "\0").strip(), **{k: o.get(k) for k in ("tokens", "tok_per_s", "finished", "slides", "attempts", "seconds")}}
        rows.append(row)
        if errs:
            continue
        if e["kind"] == "js":
            js_jobs.append({"id": i, "code": code, "tests": e.get("tests", [])})
        elif e["kind"] == "html":
            html_jobs.append({"id": i, "html": code, "checks": e.get("checks", []), "frames": 30})
        else:
            row["exec_ok"] = True
            row["req_ok"] = all(m.lower() in code.lower() for m in e.get("must", []))
    for i, r in runner.run_js_batch(js_jobs).items():
        rows[i]["exec_ok"] = bool(r.get("run_ok")) and not r.get("error")
        has_tests = r.get("total", 0) > 0
        rows[i]["req_ok"] = rows[i]["exec_ok"] and (r.get("passed") == r.get("total") if has_tests else rows[i]["exact"])
        if not rows[i]["req_ok"]:
            rows[i]["error"] = r.get("error") or json.dumps(r.get("fail"), ensure_ascii=False)
    for i, r in runner.run_html_batch(html_jobs).items():
        rows[i]["exec_ok"] = bool(r.get("loaded")) and not r.get("errors")
        rows[i]["req_ok"] = rows[i]["exec_ok"] and not r.get("failed")
        if not rows[i]["req_ok"]:
            rows[i]["error"] = (r.get("errors") or [json.dumps(r.get("failed")[:1], ensure_ascii=False)])[0][:200]
    return rows


def rate(rows, key):
    return round(100 * sum(1 for r in rows if r[key]) / len(rows), 1) if rows else None


def summarize(rows):
    return {"n": len(rows), "문법 정확도(%)": rate(rows, "syntax_ok"), "실행 성공률(%)": rate(rows, "exec_ok"),
            "요구사항 충족률(%)": rate(rows, "req_ok"), "정답 코드와 완전 일치(%)": rate(rows, "exact")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt", required=True)
    ap.add_argument("--out", default="results/benchmark.json")
    ap.add_argument("--build", default="data/build")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--n-indist", type=int, default=150)
    ap.add_argument("--n-combo", type=int, default=260)
    ap.add_argument("--n-novel", type=int, default=60)
    ap.add_argument("--n-agent", type=int, default=60)
    ap.add_argument("--max-new", type=int, default=1700)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    rng = random.Random(a.seed)
    t_start = time.time()
    load = lambda s: [dict(json.loads(l), split=s) for l in open(os.path.join(a.build, s + ".jsonl"))]
    train = load("train")
    train_codes = {e["code"].strip() for e in train}

    def sample(split, n):
        """종류(category)별로 고르게 뽑는다."""
        by = defaultdict(list)
        for e in load(split):
            by[category(e)].append(e)
        out, per = [], max(1, n // max(1, len(by)))
        for c in sorted(by):
            rng.shuffle(by[c])
            out += by[c][:per]
        return out

    items = sample("test_indist", a.n_indist) + sample("test_combo", a.n_combo) + sample("test_novel", a.n_novel)
    items += [dict(id=f"novel_web-{i}", split="novel_web", family="novel_web", kind="html", task="gen", prompt=p, checks=c, code="")
              for i, (p, c) in enumerate(NOVEL_WEB)]
    print(f"평가 문제 {len(items)}개 생성 시작 (프로세스 {a.workers}개, 탐욕적 디코딩)", flush=True)
    outs, peak_mb = generate_all(a.ckpt, items, a.workers, a.max_new)
    rows = judge(items, outs)
    for r, e in zip(rows, items):
        r["copied_from_train"] = outs[e["id"]]["output"].strip() in train_codes
        r["ref_in_train"] = e.get("code", "").strip() in train_codes

    R = {"checkpoint": a.ckpt, "tag": a.tag, "n_items": len(items), "decoding": "greedy (temperature 0), 단일 시도, 에이전트 미사용"}
    R["전체(분할별)"] = {s: summarize([r for r in rows if r["split"] == s]) for s in ("test_indist", "test_combo", "test_novel", "novel_web")}
    R["종류별"] = {}
    for s in ("test_indist", "test_combo", "test_novel"):
        cats = sorted({r["category"] for r in rows if r["split"] == s})
        R["종류별"][s] = {c: summarize([r for r in rows if r["split"] == s and r["category"] == c]) for c in cats}
    algo = [r for r in rows if r["family"] in ("fn", "pipe")]
    R["알고리즘 정확도(테스트 통과 %)"] = {s: rate([r for r in algo if r["split"] == s], "req_ok") for s in ("test_indist", "test_combo", "test_novel")}
    fix = [r for r in rows if r["task"] == "fix"]
    R["오류 수정 성공률(%)"] = {s: rate([r for r in fix if r["split"] == s], "req_ok") for s in ("test_indist", "test_combo", "test_novel")}
    # 장문 생성 안정성
    longs = [r for r in rows if (r["tokens"] or 0) >= 600 and r["split"] != "novel_web"]
    over = [r for r in rows if (r.get("slides") or 0) > 0]
    R["장문 생성 안정성"] = {"600토큰 이상 생성": {**summarize(longs), "정상 종료(%)": rate(longs, "finished")},
                       "컨텍스트(2048토큰) 초과 생성": {**summarize(over), "정상 종료(%)": rate(over, "finished")},
                       "최대 생성 길이(토큰)": max(r["tokens"] or 0 for r in rows)}
    # 속도·메모리
    tps = [r["tok_per_s"] for r in rows if r.get("tok_per_s")]
    R["추론 속도"] = {"토큰/초(프로세스 1개·코어 1개, 평균)": round(sum(tps) / len(tps), 1), "최소": min(tps), "최대": max(tps),
                  "문제당 평균 생성 시간(초)": round(sum(r["seconds"] for r in rows) / len(rows), 2)}
    R["메모리 사용량"] = {"추론 프로세스 최대 상주 메모리(MB)": round(peak_mb, 1)}
    # 암기 여부
    combo = [r for r in rows if r["split"] == "test_combo"]
    ind = [r for r in rows if r["split"] == "test_indist"]
    sims = []
    by_fam = defaultdict(list)
    for e in train:
        if len(by_fam[e["family"]]) < 150:
            by_fam[e["family"]].append(e["code"].split("\n"))
    for r, e in zip(rows, items):
        if r["split"] == "test_combo" and r["req_ok"] and len(sims) < 60 and e["task"] == "gen":
            o = outs[e["id"]]["output"].split("\n")
            sims.append(max(difflib.SequenceMatcher(None, o, t, autojunk=False).ratio() for t in by_fam[e["family"]]))
    R["암기·과적합 점검"] = {
        "test_combo: 정답 코드가 학습 데이터에 있는 문제 수": sum(1 for r in combo if r["ref_in_train"]),
        "test_combo: 출력이 학습 데이터의 어떤 코드와 완전히 같은 비율(%)": rate(combo, "copied_from_train"),
        "test_combo: 통과한 문제 중 학습 코드와 완전히 같은 출력 수": sum(1 for r in combo if r["req_ok"] and r["copied_from_train"]),
        "test_indist: 정답 코드가 학습에도 있는 문제(표현만 다름) 충족률(%)": rate([r for r in ind if r["ref_in_train"]], "req_ok"),
        "test_indist: 정답 코드가 학습에 없는 문제 충족률(%)": rate([r for r in ind if not r["ref_in_train"]], "req_ok"),
        "test_combo 통과 출력과 가장 비슷한 학습 코드의 줄 단위 유사도(평균, 표본 %d개)" % len(sims): round(sum(sims) / len(sims), 3) if sims else None,
    }
    R["벤치마크 호환성"] = "HumanEval·MBPP는 Python 문제집이라 HTML/CSS/JS 전용인 이 모델에는 적용할 수 없어 측정하지 않았다."

    # 에이전트 효과 (같은 문제를 에이전트로 다시 풀어 숨겨 둔 테스트로 채점)
    if a.n_agent > 0:
        pool = [e for e in items if e["split"] in ("test_combo", "test_novel") and e["kind"] in ("js", "html")]
        rng.shuffle(pool)
        sub = pool[:a.n_agent]
        base = {r["id"]: r for r in rows}
        R["에이전트 효과"] = {"n": len(sub), "단일 생성 충족률(%)": rate([base[e["id"]] for e in sub], "req_ok")}
        for mode, label in (("blind", "에이전트(문법·실행 오류만 보고 수정)"), ("tests", "에이전트(테스트·동작 검사 결과까지 보고 수정)")):
            o2, _ = generate_all(a.ckpt, sub, a.workers, a.max_new, agent_mode=mode)
            r2 = judge(sub, o2)
            R["에이전트 효과"][label + " 충족률(%)"] = rate(r2, "req_ok")
            R["에이전트 효과"][label + " 평균 시도 횟수"] = round(sum(o2[e["id"]]["attempts"] for e in sub) / len(sub), 2)

    R["평가 소요 시간(분)"] = round((time.time() - t_start) / 60, 1)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w") as f:
        json.dump(R, f, ensure_ascii=False, indent=1)
    with open(a.out.replace(".json", "_samples.jsonl"), "w") as f:
        for r, e in zip(rows, items):
            f.write(json.dumps({**r, "prompt": e["prompt"][:600], "output": outs[e["id"]]["output"][:6000]}, ensure_ascii=False) + "\n")
    print(json.dumps(R, ensure_ascii=False, indent=1))
    from sandbox import runner
    runner.close()


if __name__ == "__main__":
    main()
