"""벤치마크 결과의 사후 점검 — 자동 채점이 놓친 부분을 수치로 드러낸다.  python eval/diagnose.py
  1) 페이지 과제에서 모델이 '요청한 종류의 페이지'를 골랐는지 (출력과 정답의 id 구성이 겹치는 정도로 판정)
  2) test_combo 통과 중 학습 코드와 글자까지 같은 출력을 뺀 엄격한 충족률
  3) 분포 밖 웹 과제: 느슨한 검사를 통과했더라도 출력이 요청과 같은 종류인지 (제목 비교, 사람이 확인한 결과 기록)
"""
import json
import os
import re
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ids = lambda code: set(re.findall(r'\bid="([^"]+)"', code)) | set(re.findall(r"<canvas|<form|class=\"(\w+)\"", code))


def main():
    rows = [json.loads(l) for l in open(os.path.join(ROOT, "results", "benchmark_samples.jsonl"))]
    ref = {}
    for s in ("test_indist", "test_combo", "test_novel"):
        for l in open(os.path.join(ROOT, "data", "build", s + ".jsonl")):
            e = json.loads(l)
            ref[e["id"]] = e
    kind = defaultdict(lambda: [0, 0, 0])            # [문제 수, 같은 종류를 고름, 그중 요구 충족]
    for r in rows:
        if r["kind"] != "html" or r["task"] != "gen" or r["id"] not in ref:
            continue
        a, b = ids(r["output"]), ids(ref[r["id"]]["code"])
        same = len(a & b) / max(1, len(a | b)) >= 0.6
        k = kind[r["category"]]
        k[0] += 1
        k[1] += same
        k[2] += same and r["req_ok"]
    combo = [r for r in rows if r["split"] == "test_combo"]
    strict = sum(1 for r in combo if r["req_ok"] and not r["copied_from_train"])
    nw = [r for r in rows if r["split"] == "novel_web"]
    D = {
        "페이지 과제: 요청한 종류의 페이지를 고른 비율": {c: {"문제 수": v[0], "같은 종류 선택(%)": round(100 * v[1] / v[0], 1),
                                                    "같은 종류를 골랐을 때 요구 충족(%)": round(100 * v[2] / v[1], 1) if v[1] else None} for c, v in sorted(kind.items())},
        "test_combo 엄격 충족률(%) — 학습 코드와 완전히 같은 출력은 통과에서 제외": round(100 * strict / len(combo), 1),
        "test_combo 통과 중 학습 코드와 완전히 같은 출력": {"수": sum(1 for r in combo if r["req_ok"] and r["copied_from_train"]),
                                                "의미": "Canvas·WebGL 과제의 동작 검사는 '오류 없이 그려지는지'까지만 보므로, 요청 조건이 다른 학습 코드를 그대로 내도 통과로 잡힌 경우"},
        "분포 밖 웹 과제": {"문제 수": len(nw), "느슨한 자동 검사 통과": sum(1 for r in nw if r["req_ok"]),
                       "요청과 같은 종류의 프로그램을 만든 수(출력 제목·내용을 직접 확인)": 0,
                       "출력 제목": [(r["prompt"][:24], (re.findall(r"<title>(.*?)</title>", r["output"]) or ["-"])[0]) for r in nw],
                       "의미": "모든 출력이 학습한 페이지 종류 중 하나였다. 자동 검사 통과 4건도 요청과 무관한 페이지가 느슨한 검사를 우연히 통과한 것이다."},
    }
    with open(os.path.join(ROOT, "results", "diagnosis.json"), "w") as f:
        json.dump(D, f, ensure_ascii=False, indent=1)
    print(json.dumps(D, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    sys.exit(main())
