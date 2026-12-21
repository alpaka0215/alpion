"""
검증 도구 묶음 (파이썬 쪽 창구)
  - check_js / run_js_tests : Node vm 격리 실행 (권한 모델로 파일 쓰기·프로세스 실행 차단, 시간 제한)
  - run_html                : 헤드리스 Chrome 실행 (네트워크 차단, 임시 프로필, 시간 제한)
  - html_structure_errors   : HTML 태그 구조 검사 / split_html : 인라인 <script>, <style> 추출
  - check_css               : 중괄호·선언 구조 검사
  - cross_reference_errors  : 스크립트가 참조하는 id 가 HTML 에 실제로 있는지 검사(의존성 분석)
이 도구들은 생성 결과의 '검증'에만 쓰이며 코드를 만들어내지 않는다.
"""
import json
import os
import queue
import re
import subprocess
import threading
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))


class _Proc:
    """JSON 한 줄 입력 → JSON 한 줄 출력 방식의 상주 프로세스"""

    def __init__(self, cmd, env=None, sequential=False):
        self.cmd, self.env, self.p, self.sequential = cmd, env, None, sequential
        self.lock = threading.Lock()

    def _start(self):
        e = dict(os.environ)
        e.update(self.env or {})
        self.p = subprocess.Popen(self.cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True, cwd=HERE, env=e, bufsize=1)
        self.q = q = queue.Queue()

        def read(proc=self.p):
            for line in proc.stdout:
                q.put(line)
            q.put(None)
        threading.Thread(target=read, daemon=True).start()

    def batch(self, jobs):
        """jobs: dict 목록(id 필수). 결과를 id→결과 dict 로 돌려준다.
        검증 대상 코드 때문에 프로세스가 죽어도(메모리 초과 등) 다시 띄워 나머지를 계속 처리한다."""
        if not jobs:
            return {}
        with self.lock:
            res, rounds = {}, 0
            pending = list(jobs)
            while pending and rounds < 200:
                rounds += 1
                if self.p is None or self.p.poll() is not None:
                    self._start()
                proc = self.p

                def feed(batch=pending, proc=proc):
                    try:
                        for j in batch:
                            proc.stdin.write(json.dumps(j, ensure_ascii=False) + "\n")
                        proc.stdin.flush()
                    except (BrokenPipeError, OSError, ValueError):
                        pass
                th = threading.Thread(target=feed, daemon=True)
                th.start()
                want = {j["id"] for j in pending}
                while want:
                    try:
                        line = self.q.get(timeout=90)   # 90초 동안 아무 결과도 없으면 멈춘 것으로 보고 다시 띄운다
                    except queue.Empty:
                        break
                    if line is None:                    # 프로세스 종료
                        break
                    try:
                        r = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if r.get("fatal"):
                        raise RuntimeError(r["fatal"])
                    res[r.get("id")] = r
                    want.discard(r.get("id"))
                th.join(timeout=5)
                pending = [j for j in pending if j["id"] not in res]
                if pending:                            # 프로세스가 도중에 종료됨
                    self.close()
                    if self.sequential or rounds > 3:
                        j = pending.pop(0)             # 순차 처리기: 첫 미처리 작업이 원인
                        res[j["id"]] = {"id": j["id"], "syntax_ok": True, "run_ok": False, "loaded": False, "passed": 0,
                                        "total": len(j.get("tests") or []), "failed": [], "draws": 0,
                                        "error": "실행 중 프로세스가 종료됨 (메모리 초과 가능성)",
                                        "errors": ["실행 중 프로세스가 종료됨"]}
            return res

    def close(self):
        if self.p is not None:
            try:
                if self.p.poll() is None:
                    self.p.stdin.close()
                    self.p.wait(timeout=5)
            except Exception:
                try:
                    self.p.kill()
                except Exception:
                    pass
        self.p = None


_js = _Proc(["node", "--permission", f"--allow-fs-read={HERE}", "--experimental-vm-modules",
             "--no-warnings", "--max-old-space-size=256", os.path.join(HERE, "run_js.js")], sequential=True)
_html = _Proc(["node", os.path.join(HERE, "run_html.js")])


def run_js_batch(jobs):
    return _js.batch(jobs)


def run_html_batch(jobs):
    return _html.batch(jobs)


def check_js(code):
    r = _js.batch([{"id": 0, "code": code, "mode": "check"}]).get(0, {})
    return r.get("error")


def run_js_tests(code, tests):
    return _js.batch([{"id": 0, "code": code, "tests": tests}]).get(0, {"error": "harness failure"})


def run_html(html, checks=None, frames=30):
    return _html.batch([{"id": 0, "html": html, "checks": checks or [], "frames": frames}]).get(
        0, {"loaded": False, "errors": ["harness failure"], "failed": [], "draws": 0})


def close():
    _js.close()
    _html.close()


# ---------------- 정적 검사 ----------------
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
OPTIONAL_END = {"li", "p", "td", "th", "tr", "dt", "dd", "option", "thead", "tbody", "tfoot", "html", "head", "body", "colgroup"}


class _Struct(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.errors, self.tags = [], [], set()
        self.scripts, self.styles, self._cur = [], [], None

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        if tag in VOID:
            return
        self.stack.append(tag)
        d = dict(attrs)
        if tag == "script" and not d.get("src"):
            self._cur = ("script", d.get("type", ""), [])
        elif tag == "style":
            self._cur = ("style", "", [])

    def handle_startendtag(self, tag, attrs):
        self.tags.add(tag)

    def handle_data(self, data):
        if self._cur:
            self._cur[2].append(data)

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if self._cur and tag == self._cur[0]:
            (self.scripts if tag == "script" else self.styles).append((self._cur[1], "".join(self._cur[2])))
            self._cur = None
        if tag not in self.stack:
            self.errors.append(f"짝이 없는 닫는 태그 </{tag}>")
            return
        while self.stack:
            t = self.stack.pop()
            if t == tag:
                break
            if t not in OPTIONAL_END:
                self.errors.append(f"<{t}> 가 닫히지 않음 (</{tag}> 앞)")


def split_html(html):
    p = _Struct()
    try:
        p.feed(html)
        p.close()
    except Exception as e:
        p.errors.append(f"HTML 파싱 오류: {e}")
    for t in p.stack:
        if t not in OPTIONAL_END:
            p.errors.append(f"<{t}> 가 닫히지 않음")
    return p


def html_structure_errors(html):
    return split_html(html).errors


def check_css(css):
    s = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    s = re.sub(r'"[^"\n]*"|\'[^\'\n]*\'', '""', s)
    depth = 0
    for ch in s:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                return "CSS: 닫는 중괄호가 더 많음"
    if depth != 0:
        return "CSS: 중괄호가 닫히지 않음"
    if s.count("(") != s.count(")"):
        return "CSS: 괄호 짝이 맞지 않음"
    for body in re.findall(r"\{([^{}]*)\}", s):
        for decl in body.split(";"):
            d = decl.strip()
            if d and ":" not in d:
                return f"CSS: 잘못된 선언 '{d[:30]}'"
    return None


def cross_reference_errors(html):
    """스크립트가 getElementById/querySelector('#id') 로 찾는 id 가 HTML 에 있는지 확인"""
    ids = set(re.findall(r'\bid\s*=\s*["\']([^"\']+)["\']', html))
    errs = []
    for m in re.finditer(r'getElementById\(\s*["\']([^"\']+)["\']\s*\)', html):
        if m.group(1) not in ids:
            errs.append(f"id '{m.group(1)}' 가 HTML 에 없음")
    for m in re.finditer(r'querySelector\(\s*["\']#([A-Za-z0-9_-]+)["\']\s*\)', html):
        if m.group(1) not in ids:
            errs.append(f"id '{m.group(1)}' 가 HTML 에 없음")
    return sorted(set(errs))


def static_check(code, lang):
    """문법 수준 검사. 오류 문자열 목록을 돌려준다(비어 있으면 통과)."""
    errs = []
    if lang == "js":
        e = check_js(code)
        if e:
            errs.append(e)
    elif lang == "css":
        e = check_css(code)
        if e:
            errs.append(e)
    else:
        p = split_html(code)
        errs += p.errors[:3]
        if "html" not in p.tags and "body" not in p.tags and len(p.tags) < 2:
            errs.append("HTML 요소가 거의 없음")
        jobs = [{"id": i, "code": src, "mode": "check"} for i, (tp, src) in enumerate(p.scripts)
                if tp in ("", "module", "text/javascript")]
        for i, r in sorted(run_js_batch(jobs).items()):
            if r.get("error"):
                errs.append(r["error"])
        for _, css in p.styles:
            e = check_css(css)
            if e:
                errs.append(e)
        errs += cross_reference_errors(code)
    return errs


def detect_lang(code):
    s = code.lstrip().lower()
    if s.startswith("<!doctype") or s.startswith("<html") or re.match(r"<(div|canvas|style|script|body|head|section|main|h1|p|button|form|ul|nav)\b", s):
        return "html"
    if re.match(r"(@media|@keyframes|@import|[.#:*]?[a-z][\w\-.#: >,\[\]=\"']*\s*\{)", s) and "function" not in s and "=>" not in s and "const " not in s:
        return "css"
    return "js"
