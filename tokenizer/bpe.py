"""
Alpion BPE 토크나이저 — 바이트 단위 BPE 를 직접 구현한 것 (외부 토크나이저/사전 학습 어휘 없음)

  학습 : python -m tokenizer.bpe train --input data/build/tok_corpus.txt --vocab 4096 --out tokenizer/vocab.json
  사용 : tok = BPETokenizer.load("tokenizer/vocab.json"); ids = tok.encode("..."); tok.decode(ids)

한글 등 비ASCII 문자도 UTF-8 바이트로 처리하므로 어떤 문자열이든 손실 없이 왕복된다.
"""
import json
import re
import sys
from collections import Counter, defaultdict

SPECIALS = ["<|pad|>", "<|bos|>", "<|user|>", "<|assistant|>", "<|end|>"]
N_SPECIAL = len(SPECIALS)
BYTE_OFFSET = N_SPECIAL            # 바이트 b 의 토큰 id = b + BYTE_OFFSET

# 병합이 일어날 수 있는 범위(청크)를 정하는 사전 분할 규칙
CHUNK_RE = re.compile(
    r" ?[A-Za-z_$]+|[0-9]+|\n[ \t]*|[ \t]+|[^\x00-\x7f]+|[^\sA-Za-z0-9_$]+|.", re.S)
SPECIAL_RE = re.compile("(" + "|".join(re.escape(s) for s in SPECIALS) + ")")


class BPETokenizer:
    def __init__(self, merges):
        self.merges = [tuple(m) for m in merges]                 # [(a, b), ...]  새 id = 256+N_SPECIAL+i
        self.rank = {m: i for i, m in enumerate(self.merges)}
        self.vocab_size = N_SPECIAL + 256 + len(self.merges)
        self.special_id = {s: i for i, s in enumerate(SPECIALS)}
        self.bytes_of = [s.encode() for s in SPECIALS] + [bytes([b]) for b in range(256)]
        for a, b in self.merges:
            self.bytes_of.append(self.bytes_of[a] + self.bytes_of[b])
        self._cache = {}

    # ---------- 학습 ----------
    @classmethod
    def train(cls, text: str, vocab_size: int, verbose=True):
        counts = Counter()
        for part in SPECIAL_RE.split(text):
            if part in SPECIALS or not part:
                continue
            counts.update(CHUNK_RE.findall(part))
        words = [[b + BYTE_OFFSET for b in w.encode("utf-8")] for w in counts]
        freqs = list(counts.values())
        pair_cnt, pair_words = defaultdict(int), defaultdict(set)
        for i, w in enumerate(words):
            f = freqs[i]
            for p in zip(w, w[1:]):
                pair_cnt[p] += f
                pair_words[p].add(i)
        merges = []
        n_merges = vocab_size - N_SPECIAL - 256
        for m in range(n_merges):
            if not pair_cnt:
                break
            best = max(pair_cnt, key=pair_cnt.get)
            if pair_cnt[best] < 2:
                break
            a, b = best
            new_id = N_SPECIAL + 256 + m
            merges.append(best)
            for i in pair_words.pop(best):
                w, f = words[i], freqs[i]
                if len(w) < 2:
                    continue
                for p in zip(w, w[1:]):
                    pair_cnt[p] -= f
                    if pair_cnt[p] <= 0:
                        del pair_cnt[p]
                nw, j, n = [], 0, len(w)
                while j < n:
                    if j < n - 1 and w[j] == a and w[j + 1] == b:
                        nw.append(new_id)
                        j += 2
                    else:
                        nw.append(w[j])
                        j += 1
                words[i] = nw
                for p in zip(nw, nw[1:]):
                    pair_cnt[p] += f
                    pair_words[p].add(i)
            pair_cnt.pop(best, None)
            if verbose and (m + 1) % 500 == 0:
                print(f"  merge {m + 1}/{n_merges}", flush=True)
        return cls(merges)

    # ---------- 인코딩 / 디코딩 ----------
    def _encode_chunk(self, chunk: str):
        ids = self._cache.get(chunk)
        if ids is not None:
            return ids
        w = [b + BYTE_OFFSET for b in chunk.encode("utf-8")]
        while len(w) > 1:
            best, best_rank = None, None
            for p in zip(w, w[1:]):
                r = self.rank.get(p)
                if r is not None and (best_rank is None or r < best_rank):
                    best, best_rank = p, r
            if best is None:
                break
            a, b = best
            new_id = N_SPECIAL + 256 + best_rank
            nw, j, n = [], 0, len(w)
            while j < n:
                if j < n - 1 and w[j] == a and w[j + 1] == b:
                    nw.append(new_id)
                    j += 2
                else:
                    nw.append(w[j])
                    j += 1
            w = nw
        if len(self._cache) < 500000:
            self._cache[chunk] = w
        return w

    def encode(self, text: str):
        out = []
        for part in SPECIAL_RE.split(text):
            if not part:
                continue
            if part in self.special_id:
                out.append(self.special_id[part])
            else:
                for ch in CHUNK_RE.findall(part):
                    out.extend(self._encode_chunk(ch))
        return out

    def decode_bytes(self, ids):
        return b"".join(self.bytes_of[i] for i in ids)

    def decode(self, ids):
        return self.decode_bytes(ids).decode("utf-8", errors="replace")

    # ---------- 저장 / 불러오기 ----------
    def save(self, path):
        with open(path, "w") as f:
            json.dump({"specials": SPECIALS, "merges": self.merges}, f)

    @classmethod
    def load(cls, path):
        with open(path) as f:
            d = json.load(f)
        assert d["specials"] == SPECIALS
        return cls(d["merges"])


if __name__ == "__main__":
    import argparse
    import time
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["train"])
    ap.add_argument("--input", required=True)
    ap.add_argument("--vocab", type=int, default=4096)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    text = open(a.input, encoding="utf-8").read()
    t = time.time()
    tok = BPETokenizer.train(text, a.vocab)
    tok.save(a.out)
    sample = text[:200000]
    ids = tok.encode(sample)
    assert tok.decode(ids) == sample, "왕복 검증 실패"
    print(f"vocab={tok.vocab_size} 학습시간={time.time() - t:.1f}s "
          f"압축률={len(sample.encode()) / len(ids):.2f} bytes/token (왕복 검증 통과)")
