"""학습된 가중치를 브라우저용 파일로 내보낸다.   python web/export_web.py
  web/weights.bin  : 16비트 부동소수(float16) 이어 붙인 것   web/model.json : 설정과 각 텐서의 위치
  web/vocab.json   : 토크나이저 병합 규칙
"""
import json
import os
import shutil
import sys

import numpy as np
import torch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ck = torch.load(os.path.join(ROOT, "checkpoints", "alpion_final.pt"), map_location="cpu")
tensors, chunks, off = {}, [], 0
for name, t in ck["model"].items():
    if name == "head.weight":                       # 입력 임베딩과 같은 가중치(공유)
        continue
    a = t.numpy().astype(np.float16)
    tensors[name] = {"offset": off, "shape": list(a.shape)}
    chunks.append(a.ravel())
    off += a.size
blob = np.concatenate(chunks)
blob.tofile(os.path.join(ROOT, "web", "weights.bin"))
json.dump({"config": ck["config"], "tensors": tensors, "count": int(off), "bytes": int(off) * 2},
          open(os.path.join(ROOT, "web", "model.json"), "w"))
shutil.copy(os.path.join(ROOT, "tokenizer", "vocab.json"), os.path.join(ROOT, "web", "vocab.json"))
print("텐서", len(tensors), "개, 값", off, "개,", round(off * 2 / 1e6, 1), "MB")
