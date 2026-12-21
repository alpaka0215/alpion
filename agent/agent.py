"""
Alpion 코딩 에이전트 — 생성 → 검사 → 실행 → 오류 분석 → 재생성/수정의 반복 루프.

역할 구분(중요)
  - 코드를 '쓰는' 것은 언제나 자체 학습 모델(infer/engine.py)이다.
  - 이 파일의 절차 코드는 작업 순서를 정하고, 컴파일러·실행기(sandbox/)로 결과를 '검증'하고,
    실패 원인을 문장으로 만들어 모델에게 다시 넘기는 일만 한다. 외부 AI 는 쓰지 않는다.
  - 따라서 '계획 수립'은 모델이 아니라 이 절차가 정한 고정 단계다(솔직하게 밝혀 둔다).
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from sandbox import runner  # noqa: E402

PLAN = ["요구사항 분석(언어·명시 조건 추출)", "코드 생성(자체 모델)", "문법 검사", "파일 간 참조 검사(id·스크립트)",
        "격리 환경에서 실행", "오류 원인 정리 → 모델에 수정 요청 또는 재생성", "가장 좋은 결과 선택"]


def is_korean(s):
    return bool(re.search(r"[가-힣]", s))


def analyze_request(req):
    """요청문에서 기계적으로 확인할 수 있는 조건만 뽑는다(색상 코드, 따옴표 안 문구). 검증용이며 생성에는 쓰지 않는다."""
    head = req.split("\n\n")[0] if "<" in req else req
    return {"lang": "ko" if is_korean(req) else "en",
            "colors": sorted(set(c.lower() for c in re.findall(r"#[0-9a-fA-F]{6}\b", head))),
            "quoted": [q for q in re.findall(r"'([^'\n]{1,40})'", head)][:5],
            "is_fix": bool(re.search(r"버그|고쳐|수정|오류|fix|bug|error|does not work", head, re.I)) and "\n\n" in req}


def extract_code(text):
    """모델 출력에서 코드만 꺼낸다(혹시 ``` 로 감쌌다면 벗긴다)."""
    m = re.search(r"```[a-zA-Z]*\n(.*?)```", text, re.S)
    return (m.group(1) if m else text).strip("\n")


def dependency_report(html):
    """단일 HTML 을 index.html / style.css / script.js 로 나누고 파일 간 의존 관계를 정리한다."""
    p = runner.split_html(html)
    css = "\n\n".join(s for _, s in p.styles).strip("\n")
    js = "\n\n".join(s for _, s in p.scripts).strip("\n")
    index = re.sub(r"<style>.*?</style>", '<link rel="stylesheet" href="style.css">' if css else "", html, count=1, flags=re.S)
    index = re.sub(r"<style>.*?</style>\n?", "", index, flags=re.S)
    index = re.sub(r"<script>.*?</script>", '<script src="script.js"></script>' if js else "", index, count=1, flags=re.S)
    index = re.sub(r"<script>.*?</script>\n?", "", index, flags=re.S)
    ids = sorted(set(re.findall(r'\bid\s*=\s*["\']([^"\']+)["\']', html)))
    used = sorted(set(re.findall(r"getElementById\(\s*['\"]([^'\"]+)['\"]\s*\)", js)))
    classes = sorted(set(c for g in re.findall(r'class\s*=\s*["\']([^"\']+)["\']', html) for c in g.split()))
    styled = sorted(set(re.findall(r"\.([A-Za-z_][\w-]*)", re.sub(r"\{[^}]*\}", "{}", css))))
    files = {"index.html": index}
    if css:
        files["style.css"] = css
    if js:
        files["script.js"] = js
    return {"files": files,
            "dependencies": {"index.html → style.css": bool(css), "index.html → script.js": bool(js),
                             "script.js 가 쓰는 id": used, "HTML 에 없는 id": [u for u in used if u not in ids],
                             "CSS 에만 있고 HTML 에 없는 클래스": [c for c in styled if c not in classes][:10]}}


def verify(code, kind=None, tests=None, checks=None, lang="ko", frames=60, hints=None):
    """검증 결과: {ok, kind, stage, message, errors, details}. stage 는 처음 실패한 단계."""
    kind = kind or runner.detect_lang(code)
    out = {"ok": False, "kind": kind, "stage": "syntax", "errors": [], "message": None, "score": 0}
    if not code.strip():
        out["errors"] = ["빈 출력"]
        out["message"] = "빈 출력"
        return out
    errs = runner.static_check(code, kind)
    if errs:
        out["errors"], out["message"] = errs, errs[0]
        return out
    out["score"] = 1
    out["stage"] = "exec"
    if kind == "js":
        r = runner.run_js_tests(code, tests or [])
        out["details"] = r
        if r.get("error") or not r.get("run_ok"):
            out["errors"] = [r.get("error") or "실행 실패"]
            out["message"] = out["errors"][0]
            return out
        out["score"] = 2
        out["stage"] = "tests"
        if r.get("passed") != r.get("total"):
            f = r.get("fail") or {}
            got = str(f.get("got", ""))
            out["message"] = got[6:] if got.startswith("ERROR ") else (
                "%s 의 결과가 %s 인데 %s 이어야 해" % (f.get("expr"), got, f.get("want")) if lang == "ko"
                else "%s returned %s but expected %s" % (f.get("expr"), got, f.get("want")))
            out["errors"] = [out["message"]]
            return out
    elif kind == "html":
        generic = []
        if "<canvas" in code:
            generic.append({"t": "draw", "min": 1})
        r = runner.run_html(code, (checks or []) + ([] if checks else generic), frames=frames)
        out["details"] = r
        if r.get("errors") or not r.get("loaded"):
            out["errors"] = r.get("errors") or ["페이지를 불러오지 못함"]
            out["message"] = out["errors"][0].split("\n")[0]
            return out
        out["score"] = 2
        out["stage"] = "tests"
        if r.get("failed"):
            f = r["failed"][0]
            out["message"] = ("캔버스에 아무것도 그려지지 않음" if f["t"] == "draw" else
                              "동작 검사 실패: %s %s (기대 %s, 실제 %s)" % (f["t"], f.get("s") or "", f.get("want"), f.get("got")))
            out["errors"] = [out["message"]]
            return out
    if hints:
        low = code.lower()
        miss = [c for c in hints.get("colors", []) if c not in low] + [q for q in hints.get("quoted", []) if q not in code]
        out["missing_hints"] = miss
    out["ok"], out["stage"], out["score"] = True, "done", 3
    return out


class Agent:
    def __init__(self, engine, max_attempts=4):
        self.engine, self.max_attempts = engine, max_attempts

    def _generate(self, prompt, emit, temperature, top_p, max_new_tokens, seed, stop=None):
        parts, stats = [], {}
        for ev in self.engine.stream(prompt, temperature=temperature, top_p=top_p, max_new_tokens=max_new_tokens, seed=seed, stop=stop):
            if "text" in ev:
                parts.append(ev["text"])
                emit({"type": "token", "text": ev["text"]})
            else:
                stats = ev
        return extract_code("".join(parts)), stats

    def run(self, request, tests=None, checks=None, kind=None, emit=None, temperature=0.2, top_p=0.95,
            max_new_tokens=1500, seed=0, stop=None):
        emit = emit or (lambda ev: None)
        info = analyze_request(request)
        emit({"type": "plan", "steps": PLAN, "analysis": info})
        ctx = self.engine.cfg.ctx
        best, history, prompt, mode = None, [], request, "generate"
        total_tokens = 0
        for attempt in range(1, self.max_attempts + 1):
            if stop and stop():
                break
            temp = temperature if attempt == 1 else (temperature if mode == "repair" else max(0.5, temperature + 0.3))
            emit({"type": "attempt", "n": attempt, "mode": mode, "temperature": round(temp, 2)})
            code, stats = self._generate(prompt, emit, temp, top_p, max_new_tokens, seed + attempt - 1, stop)
            total_tokens += stats.get("tokens", 0)
            v = verify(code, kind=kind, tests=tests, checks=checks, lang=info["lang"], hints=info)
            rec = {"attempt": attempt, "mode": mode, "ok": v["ok"], "stage": v["stage"], "message": v["message"],
                   "tokens": stats.get("tokens"), "tok_per_s": stats.get("tok_per_s"), "finished": stats.get("finished")}
            history.append(rec)
            emit({"type": "check", **rec, "kind": v["kind"]})
            if best is None or v["score"] > best[1]["score"]:
                best = (code, v, stats)
            if v["ok"]:
                break
            # 다음 시도 방식 결정: 오류 메시지와 함께 모델에게 수정 요청(코드가 컨텍스트에 들어갈 때만), 아니면 다른 시드로 재생성
            fix = ("다음 코드에 버그가 있어. 고쳐줘.\n오류: %s\n\n%s" if info["lang"] == "ko" else "Fix the bug in this code.\nError: %s\n\n%s") % (v["message"], code)
            fits = 2 * len(self.engine.tok.encode(code)) + 80 < ctx
            if mode != "repair" and fits and v["message"] and code.strip():
                prompt, mode = fix, "repair"
            else:
                prompt, mode = request, "generate"
        code, v, stats = best
        result = {"code": code, "ok": v["ok"], "kind": v["kind"], "stage": v["stage"], "message": v["message"],
                  "attempts": len(history), "history": history, "tokens": total_tokens, "stats": stats,
                  "missing_hints": v.get("missing_hints", [])}
        if v["kind"] == "html" and code.strip():
            result["project"] = dependency_report(code)
        emit({"type": "final", **{k: result[k] for k in ("ok", "kind", "stage", "message", "attempts", "tokens", "missing_hints")},
              "code": code, "project": result.get("project")})
        return result
