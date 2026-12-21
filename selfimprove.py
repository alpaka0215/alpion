"""
실행 결과 기반 성능 개선 (커리큘럼 8단계)

  python selfimprove.py --ckpt checkpoints/stage2/last.pt --n 400

절차
  1) 학습 분포에서 새 문제를 만든다(평가용으로 빼 둔 조합·알고리즘은 절대 포함하지 않는다).
  2) 현재 모델로 풀게 하고, 격리 환경에서 실제로 실행해 채점한다.
  3) 틀린 문제에서 두 종류의 학습 예제를 만든다.
       - 재학습 예제 : 같은 요청 → 올바른 코드
       - 수정 예제   : 모델이 실제로 낸 틀린 코드 + 실제 오류 메시지 → 올바른 코드   (에이전트의 수정 단계가 겪는 상황 그대로)
  4) data/build/selfplay.bin 으로 저장 → train.py 로 짧게 추가 학습한다(README 참고).
"""
import argparse
import json
import os
import random
import sys
from collections import Counter

import numpy as np

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
from data.synth_gen import render_fn, render_pipe, render_page, pipe_combos, fix_prompt, GENS  # noqa: E402
from data.fnlib import FNS  # noqa: E402
from eval.benchmark import generate_all, judge  # noqa: E402
from tokenizer.bpe import BPETokenizer  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt", required=True)
    ap.add_argument("--n", type=int, default=400)
    ap.add_argument("--build", default="data/build")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--seed", type=int, default=20261221)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    fns = [f for f in FNS if not f["hold"]]
    combos = pipe_combos()
    names = list(GENS)
    items = []
    while len(items) < a.n:
        u = rng.random()
        e = render_fn(rng.choice(fns), rng) if u < 0.2 else render_pipe(rng.choice(combos), rng) if u < 0.45 else render_page(rng.choice(names), rng)
        if e is None or e["hold"]:                    # 평가용으로 제외한 조합은 건너뛴다
            continue
        e.pop("_S", None)
        e["key"] = repr(e["key"])
        e.update(id=f"self-{len(items)}", split="selfplay")
        items.append(e)
    print(f"자기 점검 문제 {len(items)}개 생성·실행 중…", flush=True)
    outs, _ = generate_all(a.ckpt, items, a.workers, 1700)
    rows = judge(items, outs)
    tok = BPETokenizer.load(os.path.join(ROOT, "tokenizer", "vocab.json"))
    fail_by, tot_by = Counter(), Counter()
    extra = []
    for r, e in zip(rows, items):
        tot_by[r["category"]] += 1
        if r["req_ok"]:
            continue
        fail_by[r["category"]] += 1
        extra.append({"prompt": e["prompt"], "code": e["code"], "kind": "retry"})
        bad = outs[e["id"]]["output"]
        msg = (r.get("error") or "").split("\n")[0][:200]
        if bad.strip() and msg and len(tok.encode(bad)) + len(tok.encode(e["code"])) < 1900:
            extra.append({"prompt": fix_prompt(msg, bad, e["lang"], rng), "code": e["code"], "kind": "fix_own_error"})
    report = {"n": len(items), "실패 수": sum(fail_by.values()), "충족률(%)": round(100 * (1 - sum(fail_by.values()) / len(items)), 1),
              "종류별 실패/전체": {c: f"{fail_by[c]}/{tot_by[c]}" for c in sorted(tot_by)},
              "추가 학습 예제": dict(Counter(x["kind"] for x in extra))}
    with open(os.path.join(a.build, "selfplay.jsonl"), "w") as f:
        for x in extra:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    text = "".join("<|bos|><|user|>%s<|assistant|>%s<|end|>" % (x["prompt"], x["code"]) for x in extra)
    ids = tok.encode(text) if text else []
    report["추가 학습 토큰"] = len(ids)
    if ids:
        while len(ids) < 6000:                        # 학습 구간 길이보다 짧으면 이어 붙여 길이를 확보
            ids = ids + ids
        np.array(ids, dtype=np.uint16).tofile(os.path.join(a.build, "selfplay.bin"))
    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    with open(os.path.join(ROOT, "results", "selfimprove_report.json"), "w") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print(json.dumps(report, ensure_ascii=False, indent=1))
    from sandbox import runner
    runner.close()


if __name__ == "__main__":
    main()
