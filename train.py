"""
Alpion 학습 프로그램

  python train.py --preset small --data data/build/pretrain_train.bin --val data/build/pretrain_val.bin \
                  --out checkpoints/stage1 --max-minutes 20 --stage "1-문법 사전학습"

포함 기능: AdamW, 워밍업+코사인 학습률, Gradient Clipping, Gradient Accumulation,
Mixed Precision(GPU 에서 자동 사용), 체크포인트 저장/이어하기(--resume), 손실·처리량 기록.
가중치는 무작위 초기화에서 시작한다(--init/--resume 을 주지 않으면).
"""
import argparse
import json
import math
import os
import time

import numpy as np
import torch

from model.model import Alpion, ModelConfig, make_config


def parse_streams(specs):
    out = []
    for s in specs:
        path, _, w = s.partition(":")
        out.append((np.memmap(path, dtype=np.uint16, mode="r"), float(w or 1.0), path))
    return out


def get_batch(streams, batch, block, device, rng):
    weights = np.array([w for _, w, _ in streams])
    weights = weights / weights.sum()
    xs, ys = [], []
    for _ in range(batch):
        arr = streams[rng.choice(len(streams), p=weights)][0]
        i = rng.integers(0, len(arr) - block - 1)
        seg = torch.from_numpy(arr[i:i + block + 1].astype(np.int64))
        xs.append(seg[:-1])
        ys.append(seg[1:])
    return torch.stack(xs).to(device), torch.stack(ys).to(device)


class ExampleSampler:
    """지시문-코드 예제를 '예제 경계'에 맞춰 뽑는다.
    - 짧은 과제(함수·오류 수정·CSS)와 긴 과제(페이지)를 정해진 비율로 섞어, 토큰 수가 적은 짧은 과제가 묻히지 않게 한다.
    - 사용자 요청문 구간은 손실 계산에서 제외(-100)해, 모델이 '요청을 읽고 코드를 쓰는' 쪽에 집중하게 한다."""
    BOS, USER, ASSISTANT = 1, 2, 3

    def __init__(self, path, short_len=400):
        self.arr = np.memmap(path, dtype=np.uint16, mode="r")
        b = np.flatnonzero(np.asarray(self.arr) == self.BOS)
        self.start, self.end = b, np.append(b[1:], len(self.arr))
        ln = self.end - self.start
        self.short, self.long = np.flatnonzero(ln <= short_len), np.flatnonzero(ln > short_len)

    def row(self, block, rng, pool):
        out, n = [], 0
        while n < block + 1:
            i = pool[rng.integers(len(pool))]
            seg = self.arr[self.start[i]:self.end[i]]
            out.append(seg)
            n += len(seg)
        ids = np.concatenate(out)[:block + 1].astype(np.int64)
        in_user = np.cumsum(ids == self.USER) > np.cumsum(ids == self.ASSISTANT)
        y = ids[1:].copy()
        y[in_user[1:]] = -100
        return ids[:-1], y


def get_batch_mixed(sampler, streams, batch, block, device, rng, short_frac, crop_frac):
    xs, ys = [], []
    for _ in range(batch):
        u = rng.random()
        if u < crop_frac:                              # 기존 방식: 흐름에서 무작위 구간(긴 코드의 뒷부분도 학습)
            x, y = get_batch(streams, 1, block, "cpu", rng)
            xs.append(x[0])
            ys.append(y[0])
        else:
            pool = sampler.short if u < crop_frac + short_frac else sampler.long
            x, y = sampler.row(block, rng, pool)
            xs.append(torch.from_numpy(x))
            ys.append(torch.from_numpy(y))
    return torch.stack(xs).to(device), torch.stack(ys).to(device)


@torch.no_grad()
def evaluate(model, val, batch, block, device, iters=12):
    model.eval()
    rng = np.random.default_rng(1234)                 # 매번 같은 검증 배치
    losses = []
    for _ in range(iters):
        x, y = get_batch(val, batch, block, device, rng)
        losses.append(model(x, y)[1].item())
    model.train()
    return float(np.mean(losses))


def save_ckpt(path, model, opt, step, cfg, meta):
    tmp = path + ".tmp"
    torch.save({"model": model.state_dict(), "opt": opt.state_dict(), "step": step,
                "config": cfg.to_dict(), "meta": meta}, tmp)
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", default="small")
    ap.add_argument("--vocab-size", type=int, default=4096)
    ap.add_argument("--data", nargs="+", required=True, help="토큰 파일[:가중치] 여러 개 가능")
    ap.add_argument("--val", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--init", help="이전 단계 체크포인트(가중치만 이어받음)")
    ap.add_argument("--resume", action="store_true", help="--out 의 last.pt 에서 이어서 학습")
    ap.add_argument("--stage", default="train")
    ap.add_argument("--block", default=None, help="학습 구간 길이. '1024,2048' 처럼 여러 개를 주면 매 스텝 무작위로 고른다(토큰 수는 일정하게 유지)")
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--accum", type=int, default=1)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--min-lr", type=float, default=1e-4)
    ap.add_argument("--warmup", type=int, default=100)
    ap.add_argument("--max-steps", type=int, default=100000)
    ap.add_argument("--max-minutes", type=float, default=1e9)
    ap.add_argument("--weight-decay", type=float, default=0.05)
    ap.add_argument("--clip", type=float, default=1.0)
    ap.add_argument("--eval-every", type=int, default=100)
    ap.add_argument("--save-every", type=int, default=200)
    ap.add_argument("--examples", help="지시문-코드 토큰 파일. 주면 예제 경계 정렬 + 과제 비율 조절 + 요청문 손실 제외 방식으로 뽑는다")
    ap.add_argument("--short-frac", type=float, default=0.45, help="배치 중 짧은 과제로 채우는 비율")
    ap.add_argument("--crop-frac", type=float, default=0.15, help="배치 중 무작위 구간(기존 방식)으로 채우는 비율")
    ap.add_argument("--amp", choices=["auto", "on", "off"], default="auto")
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--log", default="results/train_log.jsonl")
    a = ap.parse_args()

    if a.threads:
        torch.set_num_threads(a.threads)
    torch.manual_seed(a.seed)
    rng = np.random.default_rng(a.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    cpu_bf16 = False
    try:
        cpu_bf16 = any(f in open("/proc/cpuinfo").read() for f in ("amx_bf16", "avx512_bf16"))
    except OSError:
        pass
    # GPU 이거나, CPU 가 bfloat16 가속(AMX/AVX512-BF16)을 지원하면 혼합 정밀도를 켠다
    use_amp = a.amp == "on" or (a.amp == "auto" and (device == "cuda" or cpu_bf16))
    os.makedirs(a.out, exist_ok=True)
    os.makedirs(os.path.dirname(a.log) or ".", exist_ok=True)
    last = os.path.join(a.out, "last.pt")

    step, meta = 0, {"stage": a.stage, "history": []}
    ck = None
    if a.resume and os.path.exists(last):
        ck = torch.load(last, map_location=device)
        cfg = ModelConfig(**ck["config"])
        step, meta = ck["step"], ck["meta"]
    elif a.init:
        ck = torch.load(a.init, map_location=device)
        cfg = ModelConfig(**ck["config"])
        meta["init_from"] = a.init
    else:
        cfg = make_config(a.preset, a.vocab_size)
    model = Alpion(cfg).to(device)                 # 무작위 초기화
    if ck is not None:
        model.load_state_dict(ck["model"])
    blocks = [int(x) for x in str(a.block).split(",")] if a.block else [cfg.ctx]
    block = blocks[0]

    decay = [p for n, p in model.named_parameters() if p.dim() >= 2]
    no_decay = [p for n, p in model.named_parameters() if p.dim() < 2]
    opt = torch.optim.AdamW([{"params": decay, "weight_decay": a.weight_decay},
                             {"params": no_decay, "weight_decay": 0.0}],
                            lr=a.lr, betas=(0.9, 0.95))
    if a.resume and ck is not None:
        opt.load_state_dict(ck["opt"])
    scaler = torch.amp.GradScaler(device, enabled=use_amp and device == "cuda")

    train, val = parse_streams(a.data), parse_streams(a.val)
    sampler = ExampleSampler(a.examples) if a.examples else None
    n_tokens = sum(len(s[0]) for s in train)
    print(f"[{a.stage}] device={device} amp={use_amp} params={model.num_params():,} "
          f"train_tokens={n_tokens:,} block={blocks} batch={a.batch}x{a.accum} ctx={cfg.ctx}", flush=True)

    def lr_at(s):
        if s < a.warmup:
            return a.lr * (s + 1) / a.warmup
        p = min(1.0, (s - a.warmup) / max(1, a.max_steps - a.warmup))
        return a.min_lr + 0.5 * (a.lr - a.min_lr) * (1 + math.cos(math.pi * p))

    t0 = time.time()
    tok_seen, t_last, loss_acc, n_acc = 0, time.time(), 0.0, 0
    logf = open(a.log, "a")
    model.train()
    start_step = step
    while step < a.max_steps:
        elapsed_min = (time.time() - t0) / 60
        if elapsed_min >= a.max_minutes:
            break
        # 시간 예산이 있을 때는 남은 시간에 맞춰 코사인 일정을 진행시킨다
        if a.max_minutes < 1e8:
            frac = elapsed_min / a.max_minutes
            lr = a.lr * (step - start_step + 1) / a.warmup if step - start_step < a.warmup else \
                a.min_lr + 0.5 * (a.lr - a.min_lr) * (1 + math.cos(math.pi * frac))
        else:
            lr = lr_at(step)
        for g in opt.param_groups:
            g["lr"] = lr
        opt.zero_grad(set_to_none=True)
        for _ in range(a.accum):                      # Gradient Accumulation
            blk = blocks[int(rng.integers(len(blocks)))]
            bsz = max(1, a.batch * block // blk)
            if sampler is not None:
                x, y = get_batch_mixed(sampler, train, bsz, blk, device, rng, a.short_frac, a.crop_frac)
            else:
                x, y = get_batch(train, bsz, blk, device, rng)
            with torch.autocast(device_type=device, dtype=torch.bfloat16, enabled=use_amp):
                _, loss = model(x, y)
            scaler.scale(loss / a.accum).backward()
            loss_acc += loss.item()
            n_acc += 1
            tok_seen += x.numel()
        scaler.unscale_(opt)
        torch.nn.utils.clip_grad_norm_(model.parameters(), a.clip)   # Gradient Clipping
        scaler.step(opt)
        scaler.update()
        step += 1

        if step % a.eval_every == 0 or step == a.max_steps:
            vl = evaluate(model, val, a.batch, block, device)
            now = time.time()
            rec = {"stage": a.stage, "step": step, "train_loss": round(loss_acc / n_acc, 4),
                   "val_loss": round(vl, 4), "lr": round(lr, 6),
                   "tok_per_s": round(tok_seen / (now - t_last)),
                   "minutes": round((now - t0) / 60, 2),
                   "progress": round(min(1.0, max((step - start_step) / max(1, a.max_steps - start_step),
                                                  (now - t0) / 60 / a.max_minutes)), 4),
                   "params": model.num_params(), "time": int(now)}
            print(json.dumps(rec, ensure_ascii=False), flush=True)
            logf.write(json.dumps(rec, ensure_ascii=False) + "\n")
            logf.flush()
            meta["history"].append(rec)
            tok_seen, t_last, loss_acc, n_acc = 0, time.time(), 0.0, 0
        if step % a.save_every == 0:
            save_ckpt(last, model, opt, step, cfg, meta)

    vl = evaluate(model, val, a.batch, block, device, iters=24)
    meta["final_val_loss"] = vl
    meta["train_minutes"] = round((time.time() - t0) / 60, 2)
    save_ckpt(last, model, opt, step, cfg, meta)
    print(f"[{a.stage}] 완료 step={step} val_loss={vl:.4f} 저장={last}", flush=True)


if __name__ == "__main__":
    main()
