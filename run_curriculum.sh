#!/bin/sh
# 단계별 학습(커리큘럼). 시간 예산(분): S1_MIN, S2_MIN, S2B_MIN. GPU 가 있으면 PRESET=base 등으로 실행.
set -e
PRESET=${PRESET:-small}
S1_MIN=${S1_MIN:-12}
S2_MIN=${S2_MIN:-24}
S2B_MIN=${S2B_MIN:-40}
B=data/build
VOCAB=$(python3 -c "import json;print(json.load(open('$B/data_info.json'))['vocab_size'])")
# 1단계: 프로그래밍 언어 문법·코드 구조 사전학습 (공개 코드 + 합성 코드 본문, 요청문 없음)
python3 train.py --preset $PRESET --vocab-size $VOCAB \
  --data $B/public_train.bin:1.0 $B/synthcode_train.bin:0.5 --val $B/public_val.bin \
  --out checkpoints/stage1 --stage "1-문법·구조 사전학습" --block 512 --batch 12 --lr 1.5e-3 --warmup 100 --max-minutes $S1_MIN
# 2단계: 자연어→코드, 명령 수행, 알고리즘, 오류 수정, 편집, 장문 (지시문-코드 쌍, 무작위 구간)
python3 train.py --init checkpoints/stage1/last.pt \
  --data $B/instruct_train.bin:1.0 $B/public_train.bin:0.06 --val $B/instruct_val.bin \
  --out checkpoints/stage2a --stage "2-명령 수행·알고리즘·오류 수정·장문" --block 1024,2048 --batch 6 --lr 1e-3 --min-lr 3e-4 --warmup 100 --max-minutes $S2_MIN
# 2b단계: 요청문 조건 반영 강화 (예제 경계 정렬, 짧은 과제 비율 상향, 요청문 구간 손실 제외)
python3 train.py --init checkpoints/stage2a/last.pt --examples $B/instruct_train.bin --short-frac 0.45 --crop-frac 0.15 \
  --data $B/instruct_train.bin:1.0 $B/public_train.bin:0.06 --val $B/instruct_val.bin \
  --out checkpoints/stage2 --stage "2b-요청문 조건 반영 강화(과제 비율 조절)" --block 1024,2048 --batch 6 --lr 8e-4 --min-lr 5e-5 --warmup 50 --max-minutes $S2B_MIN
