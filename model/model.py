"""
Alpion 신경망 모델 — Decoder-only Transformer (자기회귀 언어 모델)

구성 요소 (모두 이 파일에 직접 구현, 사전 학습 가중치 없음):
  - Rotary Positional Embedding (RoPE)
  - RMSNorm (pre-norm)
  - Grouped Query Attention (n_kv_heads < n_heads 이면 GQA, 같으면 일반 Multi-head)
  - SwiGLU 피드포워드
  - Residual connection, Causal attention mask
  - KV Cache (추론 시 이미 계산한 key/value 재사용)
  - 입력 임베딩과 출력층 가중치 공유(weight tying)
"""
from dataclasses import dataclass, asdict
import math
import torch
import torch.nn as nn
import torch.nn.functional as F


@dataclass
class ModelConfig:
    vocab_size: int = 4096
    dim: int = 256
    n_layers: int = 6
    n_heads: int = 8
    n_kv_heads: int = 4
    ctx: int = 1024
    hidden_mult: float = 8 / 3   # SwiGLU 은닉 크기 = dim * 8/3
    dropout: float = 0.0
    tie_weights: bool = True

    def to_dict(self):
        return asdict(self)


# 하드웨어에 따라 고르는 설정. tiny/small 은 CPU, base 이상은 GPU 를 전제로 한다.
PRESETS = {
    "tiny":  dict(dim=128,  n_layers=4,  n_heads=4,  n_kv_heads=2, ctx=512),    # 동작 확인용
    "small": dict(dim=320,  n_layers=6,  n_heads=8,  n_kv_heads=4, ctx=2048),   # CPU 2코어 학습용
    "mid":   dict(dim=384,  n_layers=8,  n_heads=8,  n_kv_heads=4, ctx=2048),   # CPU 다코어 / 소형 GPU
    "base":  dict(dim=768,  n_layers=12, n_heads=12, n_kv_heads=4, ctx=2048),   # GPU 1장 (약 1억 파라미터)
    "large": dict(dim=1280, n_layers=24, n_heads=20, n_kv_heads=5, ctx=4096),   # GPU 여러 장
    "xl":    dict(dim=2048, n_layers=32, n_heads=32, n_kv_heads=8, ctx=8192),   # 대규모 클러스터
}


def make_config(preset: str, vocab_size: int, **overrides) -> ModelConfig:
    cfg = dict(PRESETS[preset])
    cfg.update({k: v for k, v in overrides.items() if v is not None})
    return ModelConfig(vocab_size=vocab_size, **cfg)


class RMSNorm(nn.Module):
    def __init__(self, dim, eps=1e-6):
        super().__init__()
        self.eps = eps
        self.weight = nn.Parameter(torch.ones(dim))

    def forward(self, x):
        return x * torch.rsqrt(x.pow(2).mean(-1, keepdim=True) + self.eps) * self.weight


def build_rope(head_dim: int, ctx: int, base: float = 10000.0):
    """각 위치·주파수의 cos/sin 표를 미리 계산한다. shape = (ctx, head_dim/2)"""
    freqs = 1.0 / (base ** (torch.arange(0, head_dim, 2).float() / head_dim))
    t = torch.arange(ctx).float()
    ang = torch.outer(t, freqs)
    return ang.cos(), ang.sin()


def apply_rope(x, cos, sin):
    """x: (B, H, T, head_dim). 짝/홀 차원을 한 쌍으로 보고 위치에 비례해 회전시킨다."""
    x1, x2 = x[..., 0::2], x[..., 1::2]
    cos, sin = cos[None, None], sin[None, None]
    return torch.stack((x1 * cos - x2 * sin, x1 * sin + x2 * cos), dim=-1).flatten(-2)


class Attention(nn.Module):
    def __init__(self, cfg: ModelConfig):
        super().__init__()
        assert cfg.dim % cfg.n_heads == 0 and cfg.n_heads % cfg.n_kv_heads == 0
        self.nh, self.nkv = cfg.n_heads, cfg.n_kv_heads
        self.hd = cfg.dim // cfg.n_heads
        self.q = nn.Linear(cfg.dim, self.nh * self.hd, bias=False)
        self.k = nn.Linear(cfg.dim, self.nkv * self.hd, bias=False)
        self.v = nn.Linear(cfg.dim, self.nkv * self.hd, bias=False)
        self.o = nn.Linear(cfg.dim, cfg.dim, bias=False)
        self.dropout = cfg.dropout

    def forward(self, x, cos, sin, cache=None):
        B, T, _ = x.shape
        q = self.q(x).view(B, T, self.nh, self.hd).transpose(1, 2)
        k = self.k(x).view(B, T, self.nkv, self.hd).transpose(1, 2)
        v = self.v(x).view(B, T, self.nkv, self.hd).transpose(1, 2)
        q, k = apply_rope(q, cos, sin), apply_rope(k, cos, sin)

        past = 0
        if cache is not None:                       # KV cache: 과거 key/value 를 이어 붙인다
            if cache.get("k") is not None:
                past = cache["k"].shape[2]
                k = torch.cat([cache["k"], k], dim=2)
                v = torch.cat([cache["v"], v], dim=2)
            cache["k"], cache["v"] = k, v

        rep = self.nh // self.nkv
        if rep > 1:                                  # GQA: key/value 헤드를 query 헤드 그룹이 공유
            k = k.repeat_interleave(rep, dim=1)
            v = v.repeat_interleave(rep, dim=1)

        dp = self.dropout if self.training else 0.0
        if past == 0:
            y = F.scaled_dot_product_attention(q, k, v, is_causal=True, dropout_p=dp)
        elif T == 1:                                 # 새 토큰 1개는 과거 전체를 볼 수 있다
            y = F.scaled_dot_product_attention(q, k, v, dropout_p=dp)
        else:
            mask = torch.ones(T, past + T, dtype=torch.bool, device=x.device).tril(diagonal=past)
            y = F.scaled_dot_product_attention(q, k, v, attn_mask=mask, dropout_p=dp)
        y = y.transpose(1, 2).contiguous().view(B, T, -1)
        return self.o(y)


class SwiGLU(nn.Module):
    def __init__(self, cfg: ModelConfig):
        super().__init__()
        hidden = int(cfg.dim * cfg.hidden_mult)
        hidden = (hidden + 7) // 8 * 8
        self.w1 = nn.Linear(cfg.dim, hidden, bias=False)
        self.w2 = nn.Linear(cfg.dim, hidden, bias=False)
        self.w3 = nn.Linear(hidden, cfg.dim, bias=False)

    def forward(self, x):
        return self.w3(F.silu(self.w1(x)) * self.w2(x))


class Block(nn.Module):
    def __init__(self, cfg: ModelConfig):
        super().__init__()
        self.n1, self.attn = RMSNorm(cfg.dim), Attention(cfg)
        self.n2, self.mlp = RMSNorm(cfg.dim), SwiGLU(cfg)
        self.drop = nn.Dropout(cfg.dropout)

    def forward(self, x, cos, sin, cache=None):
        x = x + self.drop(self.attn(self.n1(x), cos, sin, cache))   # residual
        x = x + self.drop(self.mlp(self.n2(x)))                    # residual
        return x


class Alpion(nn.Module):
    def __init__(self, cfg: ModelConfig):
        super().__init__()
        self.cfg = cfg
        self.emb = nn.Embedding(cfg.vocab_size, cfg.dim)
        self.blocks = nn.ModuleList([Block(cfg) for _ in range(cfg.n_layers)])
        self.norm = RMSNorm(cfg.dim)
        self.head = nn.Linear(cfg.dim, cfg.vocab_size, bias=False)
        if cfg.tie_weights:
            self.head.weight = self.emb.weight
        cos, sin = build_rope(cfg.dim // cfg.n_heads, cfg.ctx)
        self.register_buffer("rope_cos", cos, persistent=False)
        self.register_buffer("rope_sin", sin, persistent=False)
        self.apply(self._init)                       # 무작위 초기화
        for n, p in self.named_parameters():
            if n.endswith("o.weight") or n.endswith("w3.weight"):
                nn.init.normal_(p, mean=0.0, std=0.02 / math.sqrt(2 * cfg.n_layers))

    @staticmethod
    def _init(m):
        if isinstance(m, (nn.Linear, nn.Embedding)):
            nn.init.normal_(m.weight, mean=0.0, std=0.02)

    def num_params(self):
        return sum(p.numel() for p in self.parameters())

    def new_cache(self):
        return [dict() for _ in self.blocks]

    def forward(self, idx, targets=None, cache=None, start_pos=0):
        B, T = idx.shape
        assert start_pos + T <= self.cfg.ctx, "컨텍스트 길이 초과"
        cos = self.rope_cos[start_pos:start_pos + T]
        sin = self.rope_sin[start_pos:start_pos + T]
        x = self.emb(idx)
        for i, blk in enumerate(self.blocks):
            x = blk(x, cos, sin, None if cache is None else cache[i])
        x = self.norm(x)
        if targets is None:
            return self.head(x), None
        logits = self.head(x)
        loss = F.cross_entropy(logits.view(-1, logits.size(-1)), targets.view(-1), ignore_index=-100)
        return logits, loss
