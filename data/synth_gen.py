"""
합성 학습 데이터 생성 + 검증 + 분할

  python -m data.synth_gen --out data/build --scale 1.0

만드는 과제 종류
  fn        알고리즘·자료구조 함수 (fnlib.py)                      → 테스트 케이스로 실행 검증
  pipe      조건·변환·집계를 조합한 배열/수열 처리 함수(조합형)       → 파이썬 기준 구현과 대조 검증
  fix_js    위 함수에 버그를 주입한 뒤 "오류 메시지 + 코드 → 고친 코드"
  <page>    HTML/CSS/JS 페이지 33종 (webgen_*.py)                 → 헤드리스 Chrome 실행 검증
  fix_html  페이지 스크립트에 오류를 주입한 수정 과제
  edit      "기존 코드 + 변경 요청 → 수정된 코드"
  css_*     CSS 전용 과제

분할 (암기 여부를 가릴 수 있도록 설계)
  train / val            학습·검증
  test_indist            학습에 쓴 조합과 같은 종류지만 문장·이름·색 등이 다른 새 예제
  test_combo             학습에서 통째로 제외한 '조건 조합' (조합 일반화)
  test_novel             학습에서 통째로 제외한 알고리즘 (처음 보는 문제)
"""
import argparse
import copy
import hashlib
import json
import os
import random
import re
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from data.gen_common import clean, is_holdout, color_name, ACCENTS, TITLES, make_prompt, common_feats  # noqa: E402
from data.fnlib import FNS, POOLS  # noqa: E402
from data.webgen_ui import GENS, CSSGENS  # noqa: E402
import data.webgen_canvas  # noqa: E402,F401  (GENS 에 등록)
from sandbox import runner  # noqa: E402


# ============================================================ 함수 과제
def indent(body, n=2):
    return "\n".join((" " * n + ln) if ln else ln for ln in body.split("\n"))


def render_fn(fn, rng, name=None, lang=None):
    name = name or rng.choice(fn["names"])
    lang = lang or ("ko" if rng.random() < 0.7 else "en")
    params, used = [], set()
    for t in fn["ptypes"]:
        c = [p for p in POOLS[t] if p not in used and p != name]
        p = rng.choice(c)
        used.add(p)
        params.append(p)
    impl = rng.choice(fn["impls"])
    body = re.sub(r"\bP(\d)\b", lambda m: params[int(m.group(1)) - 1], impl).replace("NAME", name)
    arrow = (not fn["raw"]) and rng.random() < 0.3
    if fn["raw"]:
        code = body
    elif arrow:
        code = "const %s = (%s) => {\n%s\n};" % (name, ", ".join(params), indent(body))
    else:
        code = "function %s(%s) {\n%s\n}" % (name, ", ".join(params), indent(body))
    tests = [[t.replace("NAME", name) if "NAME" in t else "%s(%s)" % (name, t), exp] for t, exp in fn["tests"]]
    if lang == "ko":
        d = rng.choice(fn["ko"])
        if fn["raw"]:
            p = rng.choice([f"{d}를 자바스크립트로 작성해줘. 클래스 이름은 {name}.", f"{name}라는 이름으로 {d}를 구현해줘."])
        else:
            p = rng.choice([f"{d} 함수 {name}를 작성해줘.", f"{d} 자바스크립트 함수를 만들어줘. 함수 이름은 {name}.",
                            f"함수 {name}: {d} 함수를 구현해줘.", f"자바스크립트로 {d} 함수 {name} 구현해줘."])
            if arrow:
                p += " 화살표 함수로 작성해줘."
            if params and rng.random() < 0.3:
                p += " 매개변수 이름은 " + ", ".join(params) + "."
    else:
        d = rng.choice(fn["en"])
        if fn["raw"]:
            p = rng.choice([f"Write {d} in JavaScript. Name the class {name}.", f"Implement {d} called {name}."])
        else:
            p = rng.choice([f"Write a JavaScript function {name} that {d}.", f"Implement {name}: a function that {d}.",
                            f"Create a function called {name} that {d}."])
            if arrow:
                p += " Use an arrow function."
            if params and rng.random() < 0.3:
                p += " Parameter names: " + ", ".join(params) + "."
    return dict(family="fn", key=fn["key"], lang=lang, kind="js", task="gen", prompt=p, code=code, tests=tests,
                hold="novel" if fn["hold"] else None)


# ============================================================ 조합형 파이프라인 과제
PREDS = {
    "none": (None, None, None, lambda x, k: True),
    "even": ("x % 2 === 0", "짝수", "the even numbers", lambda x, k: x % 2 == 0),
    "odd": ("x % 2 !== 0", "홀수", "the odd numbers", lambda x, k: x % 2 != 0),
    "pos": ("x > 0", "양수", "the positive numbers", lambda x, k: x > 0),
    "neg": ("x < 0", "음수", "the negative numbers", lambda x, k: x < 0),
    "gt": ("x > K", "K보다 큰 수", "the numbers greater than K", lambda x, k: x > k),
    "lt": ("x < K", "K보다 작은 수", "the numbers less than K", lambda x, k: x < k),
    "div": ("x % K === 0", "K의 배수", "the multiples of K", lambda x, k: x % k == 0),
}
TRANS = {
    "none": (None, None, None, lambda x, k: x),
    "sq": ("x * x", "제곱", "squares each one", lambda x, k: x * x),
    "dbl": ("x * 2", "2배 한 값", "doubles each one", lambda x, k: x * 2),
    "abs": ("Math.abs(x)", "절댓값", "takes the absolute value of each one", lambda x, k: abs(x)),
    "add": ("x + K", "K를 더한 값", "adds K to each one", lambda x, k: x + k),
    "mul": ("x * K", "K를 곱한 값", "multiplies each one by K", lambda x, k: x * k),
    "neg": ("-x", "부호를 바꾼 값", "negates each one", lambda x, k: -x),
}
REDS = {"sum": ("합", "their sum"), "prod": ("곱", "their product"), "count": ("개수", "how many there are"),
        "max": ("최댓값", "the largest value"), "min": ("최솟값", "the smallest value"),
        "avg": ("평균(해당하는 수가 없으면 0)", "their average (0 if there are none)"), "list": ("", "them as an array")}
PIPE_NAMES = ["solve", "compute", "calc", "process", "run", "getResult", "transform", "myFunc", "calculate", "handle", "work", "evaluate"]


def pipe_combos():
    out = []
    for src in ("arr", "range"):
        for p in PREDS:
            if src == "range" and p in ("pos", "neg"):
                continue
            for t in TRANS:
                for r in REDS:
                    if r == "count" and t != "none":
                        continue
                    if p == "none" and t == "none" and r in ("list", "count"):
                        continue
                    out.append((src, p, t, r))
    return out


def pipe_ref(src, p, t, r, pk, tk, arg):
    xs = list(range(1, arg + 1)) if src == "range" else arg
    vals = [TRANS[t][3](x, tk) for x in xs if PREDS[p][3](x, pk)]
    if r == "sum":
        return sum(vals)
    if r == "prod":
        acc = 1.0
        for v in vals:
            acc *= v
        return acc
    if r == "count":
        return len(vals)
    if r in ("max", "min"):
        return (max(vals) if r == "max" else min(vals)) if vals else None
    if r == "avg":
        return sum(vals) / len(vals) if vals else 0
    return vals


def render_pipe(combo, rng, lang=None):
    src, p, t, r = combo
    lang = lang or ("ko" if rng.random() < 0.7 else "en")
    pk = rng.choice([2, 3, 4, 5, 6, 7, 8, 9, 10, 20, 50]) if p in ("gt", "lt") else rng.choice([3, 4, 5, 6, 7, 8, 9])
    tk = rng.choice([1, 2, 3, 4, 5, 10]) if t == "add" else rng.choice([3, 4, 5, 6, 7, 8, 9, 10])
    name = rng.choice(PIPE_NAMES) + (str(rng.randrange(1, 10)) if rng.random() < 0.25 else "")
    A = rng.choice(POOLS["a"]) if src == "arr" else rng.choice(["n", "num", "limit", "count"])
    pred = PREDS[p][0].replace("K", str(pk)) if p != "none" else None
    V = TRANS[t][0].replace("K", str(tk)) if t != "none" else "x"
    chain = rng.random() < 0.3
    if chain:
        base = A if src == "arr" else "Array.from({ length: %s }, (_, i) => i + 1)" % A
        c = base + (".filter((x) => %s)" % pred if pred else "") + (".map((x) => %s)" % V if t != "none" else "")
        if r == "sum":
            body = "return %s.reduce((acc, x) => acc + x, 0);" % c
        elif r == "prod":
            body = "return %s.reduce((acc, x) => acc * x, 1);" % c
        elif r == "count":
            body = "return %s.length;" % c
        elif r in ("max", "min"):
            body = "return Math.%s(...%s);" % (r, c)
        elif r == "avg":
            body = "const picked = %s;\nif (picked.length === 0) return 0;\nreturn picked.reduce((acc, x) => acc + x, 0) / picked.length;" % c
        else:
            body = "return %s;" % (c if c != A else "[...%s]" % A)
    else:
        init = {"sum": "let res = 0;", "prod": "let res = 1;", "count": "let res = 0;", "max": "let res = -Infinity;", "min": "let res = Infinity;",
                "avg": "let total = 0;\nlet cnt = 0;", "list": "const res = [];"}[r]
        pre = ""
        if r in ("max", "min") and t != "none":
            pre, V2 = "const v = %s;\n" % V, "v"
        else:
            V2 = V
        upd = {"sum": "res += %s;" % V2, "prod": "res *= %s;" % V2, "count": "res++;", "max": "if (%s > res) res = %s;" % (V2, V2),
               "min": "if (%s < res) res = %s;" % (V2, V2), "avg": "total += %s;\ncnt++;" % V2, "list": "res.push(%s);" % V2}[r]
        inner = pre + upd
        if pred:
            inner = "if (%s) {\n%s\n}" % (pred, indent(inner))
        head = "for (const x of %s) {" % A if src == "arr" else "for (let x = 1; x <= %s; x++) {" % A
        ret = "return cnt === 0 ? 0 : total / cnt;" if r == "avg" else "return res;"
        body = "%s\n%s\n%s\n}\n%s" % (init, head, indent(inner), ret)
    code = "function %s(%s) {\n%s\n}" % (name, A, indent(body))
    # 테스트 (파이썬 기준 구현으로 기대값 계산)
    tests = []
    for _ in range(40):
        if len(tests) >= 3:
            break
        arg = rng.choice([4, 6, 9, 10, 12, 15]) if src == "range" else [rng.randrange(-12, 13) for _ in range(rng.randrange(4, 8))]
        exp = pipe_ref(src, p, t, r, pk, tk, arg)
        if exp is None or (r == "prod" and abs(exp) > 1e15):
            continue
        tests.append(["%s(%s)" % (name, json.dumps(arg)), exp])
    if len(tests) < 2:
        return None
    if lang == "ko":
        s = "숫자 배열을 받아" if src == "arr" else "정수 n을 받아 1부터 n까지의 정수 중"
        pp = (PREDS[p][1].replace("K", str(pk)) + "만 골라") if p != "none" else ("모든 원소의" if src == "arr" else "모든 수의")
        noun = TRANS[t][1].replace("K", str(tk)) if t != "none" else None
        if r == "list":
            tail = (f"{noun}을 담은 배열을 반환하는" if noun else "그 수들을 배열로 반환하는")
            if p == "none":
                pp = "모든 원소에 대해" if src == "arr" else "모든 수에 대해"
        else:
            rk = REDS[r][0]
            tail = (f"{noun}의 {rk}을 반환하는" if noun else (f"그 {rk}을 반환하는" if p != "none" else f"{rk}을 반환하는"))
        prompt = f"{s} {pp} {tail} 함수 {name}를 작성해줘."
        if chain:
            prompt += rng.choice([" filter, map, reduce 같은 배열 메서드를 사용해줘.", " 반복문 대신 배열 메서드로 작성해줘."])
        elif rng.random() < 0.25:
            prompt += " for 반복문을 사용해줘."
    else:
        s = "takes an array of numbers" if src == "arr" else "takes an integer n and looks at the integers from 1 to n"
        pp = "keeps only " + PREDS[p][2].replace("K", str(pk)) if p != "none" else "uses every number"
        tt = (", " + TRANS[t][2].replace("K", str(tk))) if t != "none" else ""
        prompt = f"Write a JavaScript function {name} that {s}, {pp}{tt}, and returns {REDS[r][1]}."
        if chain:
            prompt += " Use array methods such as filter, map and reduce."
        elif rng.random() < 0.25:
            prompt += " Use a for loop."
    return dict(family="pipe", key=combo, lang=lang, kind="js", task="gen", prompt=prompt, code=code, tests=tests,
                hold="combo" if is_holdout("pipe", combo) else None)


# ============================================================ 버그 주입
OPS = [(" += ", " -= "), (" < ", " <= "), (" <= ", " < "), (" > ", " < "), (" === ", " !== "), (" + ", " - "), (" * ", " + "),
       (" - ", " + "), ("= 0;", "= 1;"), ("= 1;", "= 0;"), (" && ", " || "), (" >= ", " > ")]


def mutate(code, rng, kinds=("op", "ref", "syntax", "ret")):
    for _ in range(12):
        kind = rng.choice(kinds)
        if kind == "op":
            cand = [(a, b) for a, b in OPS if a in code]
            if not cand:
                continue
            a, b = rng.choice(cand)
            pos = [m.start() for m in re.finditer(re.escape(a), code)]
            i = rng.choice(pos)
            return code[:i] + b + code[i + len(a):], kind
        if kind == "ref":
            names = [n for n in set(re.findall(r"(?:let|const) (\w{3,}) =", code)) if len(re.findall(r"\b%s\b" % n, code)) >= 2]
            if not names:
                continue
            n = rng.choice(names)
            occ = [m.start() for m in re.finditer(r"\b%s\b" % n, code)][1:]
            i = rng.choice(occ)
            typo = rng.choice([n + n[-1], n[:-1], n[0].upper() + n[1:]])
            return code[:i] + typo + code[i + len(n):], kind
        if kind == "syntax":
            pos = [i for i, ch in enumerate(code) if ch in ")}]"]
            if not pos:
                continue
            i = rng.choice(pos)
            return code[:i] + code[i + 1:], kind
        if kind == "ret":
            i = code.rfind("return ")
            if i < 0:
                continue
            return code[:i] + code[i + 7:], kind
        if kind == "id":
            ids = re.findall(r"getElementById\('([^']+)'\)", code)
            if not ids:
                continue
            n = rng.choice(ids)
            return code.replace("getElementById('%s')" % n, "getElementById('%s')" % (n + rng.choice(["s", "1", "El"])), 1), kind
    return None, None


def fix_prompt(msg, code, lang, rng):
    if lang == "ko":
        return rng.choice(["다음 코드에 버그가 있어. 고쳐줘.\n오류: %s\n\n%s", "이 코드를 수정해줘.\n문제: %s\n\n%s",
                           "아래 코드가 제대로 동작하지 않아. 오류 내용: %s\n\n%s"]) % (msg, code)
    return rng.choice(["Fix the bug in this code.\nError: %s\n\n%s", "This code does not work. Problem: %s\n\n%s"]) % (msg, code)


def js_failure_message(res, lang):
    """실행 결과(run_js.js 출력)를 사람이 읽을 오류 문장으로 — 에이전트의 수정 요청에도 같은 형식을 쓴다."""
    if res.get("error"):
        return res["error"]
    f = res.get("fail")
    if not f:
        return None
    if str(f["got"]).startswith("ERROR "):
        return f["got"][6:]
    if lang == "ko":
        return "%s 의 결과가 %s 인데 %s 이어야 해" % (f["expr"], f["got"], f["want"])
    return "%s returned %s but expected %s" % (f["expr"], f["got"], f["want"])


# ============================================================ 페이지 과제
def render_page(name, rng, lang=None, S=None):
    G = GENS[name]
    lang = lang or ("ko" if rng.random() < 0.7 else "en")
    S = S or G.spec(rng, lang)
    code, checks = G.build(S)
    feats = G.feats(S, rng) + common_feats(S, rng)
    prompt = make_prompt(S, rng, G.bases, feats)
    key = G.key(S)
    return dict(family=name, key=key, lang=lang, kind="html", task="gen", prompt=prompt, code=clean(code), checks=checks,
                hold="combo" if is_holdout(name, key) else None, _S=S)


def render_edit(name, rng):
    G = GENS[name]
    lang = "ko" if rng.random() < 0.7 else "en"
    S = G.spec(rng, lang)
    S2 = copy.deepcopy(S)
    opts = ["accent", "theme", "title"] + list(getattr(G, "EDITS", {}))
    if name in ("darkmode", "randomcolor"):
        opts.remove("theme")
    k = rng.choice(opts)
    if k == "accent":
        S2["accent"] = rng.choice([c for c in ACCENTS if c != S["accent"]])
        n = color_name(S2["accent"], lang, rng)
        inst = (f"강조 색(버튼 색)을 {n}로 바꿔줘", f"change the accent color to {n}")
    elif k == "theme":
        S2["theme"] = "dark" if S["theme"] == "light" else "light"
        inst = ("다크 테마로 바꿔줘", "switch to a dark theme") if S2["theme"] == "dark" else ("밝은 테마로 바꿔줘", "switch to a light theme")
    elif k == "title":
        S2["title"] = rng.choice([t for t in TITLES[lang] if t != S["title"]])
        inst = (f"제목을 '{S2['title']}'로 바꿔줘", f"change the title to '{S2['title']}'")
    else:
        vals, ko, en = G.EDITS[k]
        S2[k] = rng.choice([v for v in vals if v != S[k]])
        inst = (ko.format(v=S2[k]), en.format(v=S2[k]))
    c1, _ = G.build(S)
    c2, checks = G.build(S2)
    c1, c2 = clean(c1), clean(c2)
    if c1 == c2 or len(c1) > 1700:
        return None
    i = inst[0] if lang == "ko" else inst[1]
    prompt = rng.choice(["다음 코드를 수정해줘: %s\n\n%s", "%s\n\n%s", "아래 페이지에서 %s\n\n%s"] if lang == "ko"
                        else ["Modify this code: %s\n\n%s", "%s\n\n%s"]) % (i, c1)
    key = (name, k, G.key(S2))
    return dict(family="edit", key=key, lang=lang, kind="html", task="edit", prompt=prompt, code=c2, checks=checks,
                hold="combo" if is_holdout(name, G.key(S2)) else None)


def render_css(name, rng):
    lang = "ko" if rng.random() < 0.7 else "en"
    prompt, code, key, must = CSSGENS[name](rng, lang)
    return dict(family=name, key=key, lang=lang, kind="css", task="gen", prompt=prompt, code=code, must=must,
                hold="combo" if is_holdout(name, key) else None)


# ============================================================ 메인
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/build")
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--chrome-sample", type=float, default=0.3, help="학습용 페이지 중 Chrome 실행 검증 비율(평가용은 전수)")
    a = ap.parse_args()
    rng = random.Random(a.seed)
    os.makedirs(a.out, exist_ok=True)
    sc = a.scale
    report = {"dropped": Counter(), "generated": Counter()}
    ex = []

    # ---- 1) 함수·파이프라인 생성
    for fn in FNS:
        for _ in range(int((14 if fn["hold"] else 44) * sc)):
            ex.append(render_fn(fn, rng))
    for combo in pipe_combos():
        for _ in range(int(7 * sc)):
            e = render_pipe(combo, rng)
            if e:
                ex.append(e)
    # 실행 검증
    res = runner.run_js_batch([{"id": i, "code": e["code"], "tests": e.get("tests", [])} for i, e in enumerate(ex)])
    good = []
    for i, e in enumerate(ex):
        r = res.get(i, {})
        if r.get("syntax_ok") and r.get("run_ok") and r.get("passed") == r.get("total"):
            good.append(e)
        else:
            report["dropped"][f"{e['family']}:{e['key']}"] += 1
            if report["dropped"][f"{e['family']}:{e['key']}"] == 1:
                print("  [검증 실패]", e["family"], e["key"], r.get("error") or r.get("fail"), file=sys.stderr)
    js_ex = good

    # ---- 2) 버그 수정 과제 (JS)
    cands = []
    for e in js_ex:
        if not e.get("tests") or rng.random() > 0.55:
            continue
        m, kind = mutate(e["code"], rng)
        if m and m != e["code"]:
            cands.append((e, m, kind))
    res = runner.run_js_batch([{"id": i, "code": m, "tests": e["tests"]} for i, (e, m, k) in enumerate(cands)])
    fix_ex = []
    for i, (e, m, kind) in enumerate(cands):
        r = res.get(i, {})
        if r.get("passed") == r.get("total") and not r.get("error"):
            continue                                   # 버그가 드러나지 않은 변형은 버린다
        msg = js_failure_message(r, e["lang"])
        if not msg or "timed out" in msg:
            continue
        fix_ex.append(dict(family="fix_js", key=(e["family"], e["key"], kind), lang=e["lang"], kind="js", task="fix",
                           prompt=fix_prompt(msg, m, e["lang"], rng), code=e["code"], tests=e["tests"], hold=e["hold"]))

    # ---- 3) 페이지·CSS·수정·편집 과제
    page_ex = []
    for name in GENS:
        for _ in range(int(230 * sc)):
            page_ex.append(render_page(name, rng))
    css_ex = [render_css(n, rng) for n in CSSGENS for _ in range(int(200 * sc))]
    short = [n for n, G in GENS.items() if G.short]
    edit_ex = [e for e in (render_edit(rng.choice(short), rng) for _ in range(int(1500 * sc))) if e]

    # 문법 검증(전수): HTML 구조 + 인라인 스크립트 파싱 + CSS 구조 + id 참조
    def static_ok(e):
        errs = runner.static_check(e["code"], e["kind"])
        if errs:
            report["dropped"][f"{e['family']}:static"] += 1
            if report["dropped"][f"{e['family']}:static"] == 1:
                print("  [문법 검증 실패]", e["family"], errs[:2], file=sys.stderr)
        return not errs
    page_ex = [e for e in page_ex if static_ok(e)]
    css_ex = [e for e in css_ex if static_ok(e) and all(m.lower() in e["code"].lower() for m in e["must"])]
    edit_ex = [e for e in edit_ex if static_ok(e)]

    # 실행 검증(Chrome): 평가용(hold)·조합별 대표는 전수, 나머지 학습용은 표본
    seen_keys, jobs = set(), []
    for i, e in enumerate(page_ex + edit_ex):
        k = (e["family"], repr(e["key"]))
        if e["hold"] or k not in seen_keys or rng.random() < a.chrome_sample:
            seen_keys.add(k)
            jobs.append({"id": i, "html": e["code"], "checks": e["checks"], "frames": 30})
    print(f"Chrome 실행 검증: {len(jobs)} / {len(page_ex) + len(edit_ex)} 페이지", file=sys.stderr)
    res = runner.run_html_batch(jobs)
    bad = set()
    for i, r in res.items():
        if r["errors"] or r["failed"] or not r["loaded"]:
            bad.add(i)
            e = (page_ex + edit_ex)[i]
            report["dropped"][f"{e['family']}:exec"] += 1
            if report["dropped"][f"{e['family']}:exec"] <= 1:
                print("  [실행 검증 실패]", e["family"], e["key"], r["errors"][:2], r["failed"][:2], file=sys.stderr)
    report["chrome_verified"] = len(jobs)
    allp = page_ex + edit_ex
    page_ok = [e for i, e in enumerate(allp) if i not in bad]

    # ---- 4) 버그 수정 과제 (HTML): 짧은 페이지의 스크립트에 오류 주입
    hf_c = []
    for e in page_ok:
        if e["task"] != "gen" or len(e["code"]) > 1700 or "<script>" not in e["code"] or rng.random() > 0.5:
            continue
        head, _, rest = e["code"].partition("<script>")
        js, _, tail = rest.partition("</script>")
        m, kind = mutate(js, rng, kinds=("ref", "syntax", "id"))
        if m and m != js:
            hf_c.append((e, head + "<script>" + m + "</script>" + tail, kind))
    hfix = []
    need_run = []
    for e, m, kind in hf_c:
        errs = runner.static_check(m, "html")
        if errs:
            hfix.append((e, m, kind, errs[0]))
        else:
            need_run.append((e, m, kind))
    res = runner.run_html_batch([{"id": i, "html": m, "checks": e["checks"], "frames": 30} for i, (e, m, k) in enumerate(need_run)])
    for i, (e, m, kind) in enumerate(need_run):
        r = res.get(i, {})
        if r.get("errors"):
            hfix.append((e, m, kind, r["errors"][0].split("\n")[0]))
    hfix_ex = [dict(family="fix_html", key=(e["family"], e["key"], kind), lang=e["lang"], kind="html", task="fix",
                    prompt=fix_prompt(msg, m, e["lang"], rng), code=e["code"], checks=e["checks"], hold=e["hold"])
               for e, m, kind, msg in hfix]

    # ---- 5) 중복 제거 + 분할
    allex = js_ex + fix_ex + page_ok + hfix_ex + css_ex
    seen, uniq = set(), []
    for e in allex:
        e.pop("_S", None)
        h = hashlib.md5(e["prompt"].encode()).hexdigest()
        if h in seen:
            report["dropped"]["duplicate"] += 1
            continue
        seen.add(h)
        e["key"] = repr(e["key"])
        uniq.append(e)
    rng.shuffle(uniq)
    splits = defaultdict(list)
    for e in uniq:
        if e["hold"] == "novel":
            splits["test_novel"].append(e)
        elif e["hold"] == "combo":
            splits["test_combo"].append(e)
        else:
            u = rng.random()
            splits["val" if u < 0.03 else "test_indist" if u < 0.06 else "train"].append(e)
    # 평가용 조합이 학습에 섞이지 않았는지 재확인
    train_keys = {(e["family"], e["key"]) for e in splits["train"] + splits["val"]}
    leak = [e for s in ("test_combo", "test_novel") for e in splits[s] if (e["family"], e["key"]) in train_keys]
    assert not leak, "학습/평가 누출"
    train_codes = {e["code"] for e in splits["train"] + splits["val"]}
    # 조합 일반화 평가는 '정답 코드가 학습 데이터에 한 번도 나오지 않은' 문제만 남긴다
    report["test_combo_removed_code_overlap"] = sum(1 for e in splits["test_combo"] if e["code"] in train_codes)
    splits["test_combo"] = [e for e in splits["test_combo"] if e["code"] not in train_codes]
    for s, lst in splits.items():
        with open(os.path.join(a.out, s + ".jsonl"), "w") as f:
            for i, e in enumerate(lst):
                e["id"] = f"{s}-{i}"
                f.write(json.dumps(e, ensure_ascii=False) + "\n")
        report["generated"][s] = len(lst)
    report["by_family_train"] = dict(Counter(e["family"] for e in splits["train"]))
    report["test_combo_code_in_train"] = sum(1 for e in splits["test_combo"] if e["code"] in train_codes)
    report["test_indist_code_in_train"] = sum(1 for e in splits["test_indist"] if e["code"] in train_codes)
    report["dropped"] = dict(report["dropped"])
    report["generated"] = dict(report["generated"])
    with open(os.path.join(a.out, "synth_report.json"), "w") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in report.items() if k != "dropped"}, ensure_ascii=False, indent=1))
    print("dropped:", {k: v for k, v in report["dropped"].items()})
    runner.close()


if __name__ == "__main__":
    main()
