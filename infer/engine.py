"""
Alpion 추론 엔진 — 학습된 체크포인트를 불러와 토큰을 하나씩 생성한다.

  - KV cache 로 이미 계산한 부분을 재사용 (토큰 1개당 1개 위치만 계산)
  - Temperature / Top-P / Top-K 샘플링, 시드 고정
  - 컨텍스트 길이를 넘으면 뒤쪽 절반만 남기고 이어서 생성(슬라이딩 윈도)
  - 스트리밍: 토큰이 나올 때마다 글자 조각을 내보낸다
외부 AI·검색·템플릿을 쓰지 않는다. 출력은 전부 이 신경망의 다음 토큰 예측에서 나온다.
"""
import codecs
import os
import resource
import sys
import time

import torch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from model.model import Alpion, ModelConfig  # noqa: E402
from tokenizer.bpe import BPETokenizer, SPECIALS  # noqa: E402

BOS, USER, ASSISTANT, END = (SPECIALS.index(s) for s in ("<|bos|>", "<|user|>", "<|assistant|>", "<|end|>"))


class Engine:
    def __init__(self, ckpt=None, tok_path=None, threads=None):
        if threads:
            torch.set_num_threads(threads)
        self.tok = BPETokenizer.load(tok_path or os.path.join(ROOT, "tokenizer", "vocab.json"))
        self.model, self.cfg, self.ckpt_path, self.meta = None, None, None, {}
        if ckpt:
            self.load(ckpt)

    def load(self, ckpt):
        ck = torch.load(ckpt, map_location="cpu")
        self.cfg = ModelConfig(**ck["config"])
        m = Alpion(self.cfg)
        m.load_state_dict(ck["model"])
        self.model = m.eval()
        self.ckpt_path = ckpt
        self.meta = {"step": ck.get("step"), "stage": ck.get("meta", {}).get("stage"),
                     "val_loss": ck.get("meta", {}).get("final_val_loss")}

    def info(self):
        return {"checkpoint": self.ckpt_path, "params": self.model.num_params() if self.model else 0,
                "config": self.cfg.to_dict() if self.cfg else None, "vocab_size": self.tok.vocab_size,
                "peak_memory_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1), **self.meta}

    def build_prompt(self, user_text):
        return [BOS, USER] + self.tok.encode(user_text) + [ASSISTANT]

    @torch.no_grad()
    def stream(self, user_text, max_new_tokens=1500, temperature=0.2, top_p=0.95, top_k=0, seed=None, stop=None):
        """{'text': 조각} 을 차례로 내보내고 마지막에 {'done': True, ...통계} 를 내보낸다."""
        model, ctx = self.model, self.cfg.ctx
        gen = torch.Generator()
        gen.manual_seed(int(seed) if seed is not None else int(time.time() * 1000) % (2 ** 31))
        ids = self.build_prompt(user_text)
        truncated = False
        if len(ids) > ctx - 16:                      # 프롬프트가 너무 길면 뒤쪽(코드 쪽)을 남긴다
            ids = ids[:2] + ids[-(ctx - 18):]
            truncated = True
        cache = model.new_cache()
        logits, _ = model(torch.tensor([ids]), cache=cache, start_pos=0)
        pos = len(ids)
        out, window = [], list(ids)
        dec = codecs.getincrementaldecoder("utf-8")(errors="replace")
        t0, slides, finished = time.time(), 0, False
        for _ in range(max_new_tokens):
            lg = logits[0, -1].float()
            if temperature <= 0:
                nxt = int(torch.argmax(lg))
            else:
                lg = lg / temperature
                if top_k and top_k < lg.numel():
                    kth = torch.topk(lg, top_k).values[-1]
                    lg[lg < kth] = -float("inf")
                probs = torch.softmax(lg, dim=-1)
                if top_p < 1.0:
                    sp, si = torch.sort(probs, descending=True)
                    keep = torch.cumsum(sp, 0) - sp < top_p
                    sp = sp * keep
                    nxt = int(si[torch.multinomial(sp / sp.sum(), 1, generator=gen)])
                else:
                    nxt = int(torch.multinomial(probs, 1, generator=gen))
            if nxt == END or nxt == BOS or (stop and stop()):
                finished = nxt in (END, BOS)
                break
            out.append(nxt)
            window.append(nxt)
            piece = dec.decode(self.tok.decode_bytes([nxt]))
            if piece:
                yield {"text": piece}
            if pos >= ctx:                           # 컨텍스트가 가득 참 → 뒤쪽 절반으로 다시 시작
                window = window[-(ctx // 2):]
                cache = model.new_cache()
                logits, _ = model(torch.tensor([window]), cache=cache, start_pos=0)
                pos = len(window)
                slides += 1
            else:
                logits, _ = model(torch.tensor([[nxt]]), cache=cache, start_pos=pos)
                pos += 1
        tail = dec.decode(b"", final=True)
        if tail:
            yield {"text": tail}
        dt = time.time() - t0
        yield {"done": True, "tokens": len(out), "seconds": round(dt, 2), "tok_per_s": round(len(out) / max(dt, 1e-6), 1),
               "finished": finished, "window_slides": slides, "prompt_tokens": len(ids), "prompt_truncated": truncated}

    def complete(self, user_text, **kw):
        parts, stats = [], {}
        for ev in self.stream(user_text, **kw):
            if "text" in ev:
                parts.append(ev["text"])
            else:
                stats = ev
        return "".join(parts), stats


def latest_checkpoint():
    best, bt = None, -1
    cdir = os.path.join(ROOT, "checkpoints")
    for root, _, names in os.walk(cdir):
        for n in names:
            if n.endswith(".pt"):
                p = os.path.join(root, n)
                if os.path.getmtime(p) > bt:
                    best, bt = p, os.path.getmtime(p)
    return best


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("prompt")
    ap.add_argument("--ckpt", default=None)
    ap.add_argument("--temperature", type=float, default=0.2)
    ap.add_argument("--top-p", type=float, default=0.95)
    ap.add_argument("--max-new-tokens", type=int, default=1500)
    a = ap.parse_args()
    eng = Engine(a.ckpt or latest_checkpoint())
    for ev in eng.stream(a.prompt, temperature=a.temperature, top_p=a.top_p, max_new_tokens=a.max_new_tokens):
        if "text" in ev:
            print(ev["text"], end="", flush=True)
        else:
            print("\n\n[%d토큰, %.1f토큰/초, 정상 종료=%s]" % (ev["tokens"], ev["tok_per_s"], ev["finished"]), file=sys.stderr)
