"""
Alpion 서버 — 추론 엔진(infer/)과 사용자 화면(ui/)을 HTTP API 로 분리해 연결한다. 표준 라이브러리만 사용.

  python server/app.py --port 8000            → 브라우저에서 http://localhost:8000

API
  GET  /api/status            모델·체크포인트 정보        POST /api/load {path}     체크포인트 불러오기
  GET  /api/checkpoints       체크포인트 목록             GET  /api/train_log        학습 기록(손실·처리량)
  POST /api/generate          코드 생성(SSE 스트리밍)     POST /api/stop             생성 중지
  POST /api/verify {code}     문법·실행 검증              GET  /api/benchmark        벤치마크 결과
  GET/POST/DELETE /api/file   프로젝트 파일 읽기·저장·삭제  GET  /api/files            파일 목록
"""
import argparse
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from infer.engine import Engine, latest_checkpoint  # noqa: E402
from agent.agent import Agent, verify, dependency_report, extract_code  # noqa: E402

WORKSPACE = os.path.join(ROOT, "workspace")
STATE = {"engine": None, "agent": None, "lock": threading.Lock(), "stop": False}


def safe_path(rel):
    p = os.path.normpath(os.path.join(WORKSPACE, rel.lstrip("/\\")))
    if not p.startswith(WORKSPACE + os.sep):
        raise ValueError("허용되지 않는 경로")
    return p


def list_checkpoints():
    out = []
    for root, _, names in os.walk(os.path.join(ROOT, "checkpoints")):
        for n in sorted(names):
            if n.endswith(".pt"):
                p = os.path.join(root, n)
                out.append({"path": os.path.relpath(p, ROOT), "mb": round(os.path.getsize(p) / 1e6, 1),
                            "modified": time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(p)))})
    return sorted(out, key=lambda x: x["modified"], reverse=True)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}")

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        try:
            if u.path in ("/", "/index.html"):
                body = open(os.path.join(ROOT, "ui", "index.html"), "rb").read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif u.path == "/api/status":
                e = STATE["engine"]
                self._json({"ready": e is not None and e.model is not None, **(e.info() if e and e.model else {})})
            elif u.path == "/api/checkpoints":
                self._json(list_checkpoints())
            elif u.path == "/api/train_log":
                p = os.path.join(ROOT, "results", "train_log.jsonl")
                recs = [json.loads(l) for l in open(p)] if os.path.exists(p) else []
                self._json(recs[-2000:])
            elif u.path == "/api/benchmark":
                p = os.path.join(ROOT, "results", "benchmark.json")
                self._json(json.load(open(p)) if os.path.exists(p) else {})
            elif u.path == "/api/files":
                out = []
                for root, _, names in os.walk(WORKSPACE):
                    for n in sorted(names):
                        p = os.path.join(root, n)
                        out.append({"path": os.path.relpath(p, WORKSPACE).replace(os.sep, "/"), "bytes": os.path.getsize(p)})
                self._json(sorted(out, key=lambda x: x["path"]))
            elif u.path == "/api/file":
                self._json({"content": open(safe_path(q["path"][0]), encoding="utf-8").read()})
            else:
                self._json({"error": "not found"}, 404)
        except Exception as ex:
            self._json({"error": str(ex)}, 400)

    def do_DELETE(self):
        try:
            os.remove(safe_path(parse_qs(urlparse(self.path).query)["path"][0]))
            self._json({"ok": True})
        except Exception as ex:
            self._json({"error": str(ex)}, 400)

    def do_POST(self):
        u = urlparse(self.path)
        try:
            d = self._body()
            if u.path == "/api/generate":
                return self._generate(d)
            if u.path == "/api/stop":
                STATE["stop"] = True
                return self._json({"ok": True})
            if u.path == "/api/load":
                with STATE["lock"]:
                    p = os.path.normpath(os.path.join(ROOT, d["path"]))
                    if not p.startswith(os.path.join(ROOT, "checkpoints")):
                        raise ValueError("checkpoints 폴더 안의 파일만 불러올 수 있습니다")
                    STATE["engine"].load(p)
                return self._json(STATE["engine"].info())
            if u.path == "/api/verify":
                v = verify(d.get("code", ""))
                v.pop("details", None)
                if v["kind"] == "html":
                    v["project"] = dependency_report(d.get("code", ""))
                return self._json(v)
            if u.path == "/api/file":
                p = safe_path(d["path"])
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, "w", encoding="utf-8") as f:
                    f.write(d.get("content", ""))
                return self._json({"ok": True})
            self._json({"error": "not found"}, 404)
        except Exception as ex:
            self._json({"error": str(ex)}, 400)

    def _generate(self, d):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()

        def emit(ev):
            try:
                self.wfile.write(b"data: " + json.dumps(ev, ensure_ascii=False).encode() + b"\n\n")
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                STATE["stop"] = True
        if not STATE["lock"].acquire(timeout=120):
            emit({"type": "error", "message": "다른 생성 작업이 진행 중입니다"})
            return
        try:
            STATE["stop"] = False
            eng = STATE["engine"]
            stop = lambda: STATE["stop"]
            kw = dict(temperature=float(d.get("temperature", 0.2)), top_p=float(d.get("top_p", 0.95)),
                      max_new_tokens=int(d.get("max_tokens", 1500)), seed=int(d.get("seed", 0)))
            if d.get("agent", True):
                STATE["agent"].max_attempts = int(d.get("attempts", 4))
                STATE["agent"].run(d["prompt"], emit=emit, stop=stop, **kw)
            else:
                parts = []
                for ev in eng.stream(d["prompt"], stop=stop, **kw):
                    if "text" in ev:
                        parts.append(ev["text"])
                        emit({"type": "token", "text": ev["text"]})
                    else:
                        emit({"type": "final", "code": extract_code("".join(parts)), "ok": None, "attempts": 1,
                              "tokens": ev["tokens"], "tok_per_s": ev["tok_per_s"], "finished": ev["finished"]})
        except Exception as ex:
            emit({"type": "error", "message": str(ex)})
        finally:
            STATE["lock"].release()
            self.close_connection = True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--ckpt", default=None)
    a = ap.parse_args()
    os.makedirs(WORKSPACE, exist_ok=True)
    ck = a.ckpt or latest_checkpoint()
    STATE["engine"] = Engine(ck)
    STATE["agent"] = Agent(STATE["engine"])
    print(f"Alpion 서버: http://{a.host}:{a.port}  (체크포인트: {ck})", flush=True)
    ThreadingHTTPServer((a.host, a.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
