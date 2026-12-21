"""
데이터 전처리: 공개 코드 수집·필터링 → 토크나이저 학습 → 토큰 파일(.bin) 생성

  python -m data.prepare --raw ../raw --build data/build --vocab 5000

공개 코드 출처(라이선스): mdn/dom-examples, mdn/learning-area, mdn/css-examples, mdn/js-examples, mdn/webgl-examples (CC0),
                        trekhleb/javascript-algorithms (MIT). data/fetch_public.sh 로 내려받는다.
처리: 크기·축약(minified) 필터 → 문법 검증 → 중복 제거 → 학습/검증 분리.
"""
import argparse
import hashlib
import json
import os
import random
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sandbox import runner  # noqa: E402
from tokenizer.bpe import BPETokenizer  # noqa: E402

LICENSES = {"dom-examples": "CC0-1.0", "learning-area": "CC0-1.0", "css-examples": "CC0-1.0", "js-examples": "CC0-1.0",
            "webgl-examples": "CC0-1.0", "javascript-algorithms": "MIT"}
SKIP = re.compile(r"node_modules|/vendor/|/dist/|\.min\.|/lib/|jquery|bootstrap|three\.|/__test__/|\.test\.js$|polyfill", re.I)


def collect(raw):
    stats = {"seen": 0, "size": 0, "minified": 0, "syntax": 0, "dup": 0, "kept": 0}
    files, seen = [], set()
    cand = []
    for repo in sorted(os.listdir(raw)):
        if repo not in LICENSES:
            continue
        for root, _, names in os.walk(os.path.join(raw, repo)):
            for n in names:
                ext = n.rsplit(".", 1)[-1].lower()
                p = os.path.join(root, n)
                if ext not in ("html", "css", "js") or SKIP.search(p):
                    continue
                stats["seen"] += 1
                try:
                    if not 200 <= os.path.getsize(p) <= 60000:
                        stats["size"] += 1
                        continue
                    text = open(p, encoding="utf-8").read().replace("\r\n", "\n")
                except (UnicodeDecodeError, OSError):
                    stats["size"] += 1
                    continue
                lines = text.split("\n")
                if max(len(x) for x in lines) > 400 or len(text) / len(lines) > 100:
                    stats["minified"] += 1
                    continue
                cand.append((repo, ext, p, text))
    js_res = runner.run_js_batch([{"id": i, "code": c[3], "mode": "check"} for i, c in enumerate(cand) if c[1] == "js"])
    for i, (repo, ext, p, text) in enumerate(cand):
        if ext == "js":
            ok = not js_res.get(i, {}).get("error")
        elif ext == "css":
            ok = runner.check_css(text) is None
        else:
            sp = runner.split_html(text)
            ok = not sp.errors
            if ok:
                r = runner.run_js_batch([{"id": j, "code": s, "mode": "check"} for j, (tp, s) in enumerate(sp.scripts) if tp in ("", "module", "text/javascript")])
                ok = not any(v.get("error") for v in r.values())
        if not ok:
            stats["syntax"] += 1
            continue
        h = hashlib.md5(re.sub(r"\s+", " ", text).encode()).hexdigest()
        if h in seen:
            stats["dup"] += 1
            continue
        seen.add(h)
        files.append({"repo": repo, "license": LICENSES[repo], "ext": ext, "path": os.path.relpath(p, raw), "text": text.strip("\n")})
    stats["kept"] = len(files)
    stats["bytes"] = sum(len(f["text"]) for f in files)
    return files, stats


def fmt(e):
    return "<|bos|><|user|>%s<|assistant|>%s<|end|>" % (e["prompt"], e["code"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="../raw")
    ap.add_argument("--build", default="data/build")
    ap.add_argument("--vocab", type=int, default=5000)
    a = ap.parse_args()
    rng = random.Random(0)
    B = a.build

    files, stats = collect(a.raw)
    rng.shuffle(files)
    nv = max(10, len(files) // 30)
    pub_val, pub_train = files[:nv], files[nv:]
    with open(os.path.join(B, "public_manifest.json"), "w") as f:
        json.dump({"stats": stats, "files": [{k: v for k, v in x.items() if k != "text"} for x in files]}, f, indent=1)
    print("공개 코드:", stats)

    load = lambda s: [json.loads(l) for l in open(os.path.join(B, s + ".jsonl"))]
    train, val = load("train"), load("val")
    doc = lambda x: "<|bos|>" + x + "<|end|>"
    texts = {
        "public_train": "".join(doc(f["text"]) for f in pub_train),
        "public_val": "".join(doc(f["text"]) for f in pub_val),
        "synthcode_train": "".join(doc(e["code"]) for e in train if e["task"] == "gen"),
        "instruct_train": "".join(fmt(e) for e in train),
        "instruct_val": "".join(fmt(e) for e in val),
    }
    # 토크나이저는 학습용 텍스트만으로 학습한다
    corpus = texts["public_train"] + texts["instruct_train"][: 4 * len(texts["public_train"]) // 3]
    tok = BPETokenizer.train(corpus, a.vocab)
    tok.save("tokenizer/vocab.json")
    info = {"vocab_size": tok.vocab_size, "public": stats, "tokens": {}}
    for name, text in texts.items():
        ids = tok.encode(text)
        assert max(ids) < 65536
        np.array(ids, dtype=np.uint16).tofile(os.path.join(B, name + ".bin"))
        info["tokens"][name] = len(ids)
        info.setdefault("bytes_per_token", {})[name] = round(len(text.encode()) / len(ids), 2)
    lens = sorted(len(tok.encode(fmt(e))) for e in train)
    info["example_tokens"] = {"median": lens[len(lens) // 2], "p90": lens[int(len(lens) * 0.9)], "max": lens[-1],
                              "over_1024": sum(1 for x in lens if x > 1024), "n": len(lens)}
    s = texts["instruct_val"][:50000]
    assert tok.decode(tok.encode(s)) == s, "토크나이저 왕복 검증 실패"
    with open(os.path.join(B, "data_info.json"), "w") as f:
        json.dump(info, f, indent=1, ensure_ascii=False)
    print(json.dumps(info, indent=1, ensure_ascii=False))
    runner.close()


if __name__ == "__main__":
    main()
