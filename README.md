# Alpion — 처음부터 직접 학습한 코딩 전용 언어 모델

무작위로 초기화한 신경망을 이 저장소의 코드로 직접 학습시켜, 자연어 요청을 받아 HTML·CSS·JavaScript 코드를 토큰 단위로 생성하는 시스템입니다.

- 외부 AI API, 사전 학습 모델·가중치를 쓰지 않습니다.
- 추론할 때 완성된 코드를 검색하거나 템플릿을 조합하지 않습니다. 출력은 전부 신경망의 다음 토큰 예측입니다.
- 컴파일러(Node)와 헤드리스 Chrome은 생성된 코드를 **검증**하는 데만 씁니다.

> **먼저 읽어 주세요 — 현재 수준**
> 이 모델은 CPU 2코어에서 약 77분 학습한 약 838만 파라미터짜리 소형 모델입니다.
> 문법에 맞고 실행되는 코드는 거의 항상 쓰지만, 요청 조건까지 맞추는 비율은 과제 종류에 따라 크게 다릅니다(배열 처리 함수·WebGL 은 높고 UI 페이지는 낮음).
> 배우지 않은 종류의 프로그램(3D RPG, 실시간 전략 게임, 그래픽 엔진 등)은 전혀 만들지 못합니다.
> 상용 코딩 AI와 같은 수준이 아니며, 실제 측정 결과는 `results/REPORT.html` 에 그대로 적었습니다.

## 1. 측정 결과 요약

CPU 2코어에서 약 77분 학습한 8,377,920 파라미터 모델을, 학습에 쓰지 않은 399문제로 측정한 결과입니다(한 번 생성, 에이전트 없이, 실제 실행 채점).

| 평가 세트 | 문제 수 | 문법 정확도 | 실행 성공률 | 요구사항 충족률 |
|---|---|---|---|---|
| ① 같은 종류·새 표현 | 117 | 97.4% | 97.4% | 58.1% |
| ② 처음 보는 조건 조합 | 216 | 99.1% | 99.1% | 37.5% (엄격 기준 29.2%) |
| ③ 처음 보는 알고리즘 | 50 | 98.0% | 98.0% | 0.0% |
| ④ 분포 밖 웹 과제 | 16 | 100% | 100% | 실질 0건 |

- **잘하는 것**: 조합형 배열 처리 함수(② 92.6%), WebGL·GLSL(② 74.1%), 알고리즘 함수(① 84.6%)
- **못하는 것**: UI 페이지(② 11.1% — 19종 중 어떤 페이지를 만들지부터 75%를 틀림), 기존 코드 편집(② 7.4%), HTML 오류 수정(② 11.1%)
- **전혀 안 되는 것**: 배우지 않은 알고리즘(0/50), 생성기에 없는 웹 과제(0/16). 요청과 무관한 학습 페이지를 내놓습니다.
- ②의 "엄격 기준"은 출력이 학습 코드와 글자까지 같은 18건을 통과에서 뺀 값입니다. Canvas·WebGL 동작 검사가 "오류 없이 그려지는지"까지만 보기 때문입니다.
- ④는 느슨한 자동 검사를 4건이 통과했지만, 출력을 직접 확인하니 전부 요청과 무관한 페이지였습니다(`results/diagnosis.json`).
- 에이전트(50문제): 한 번 생성 32% → 문법·실행 오류만 보고 수정 32%(이득 없음) → 테스트 결과까지 보고 수정 38%
- 추론 속도 평균 169.7토큰/초(CPU 코어 1개), 추론 메모리 최대 664MB, 자동 테스트 8/8 통과
- **하지 않은 것**: 실행 결과 기반 추가 학습(3단계)과 개선 후 재검증은 프로그램(`selfimprove.py`)만 있고 실행하지 않았습니다.

자세한 표·그래프: `results/REPORT.html` / 원본 수치: `results/benchmark.json` / 문제별 생성 결과: `results/benchmark_samples.jsonl`

## 2. 폴더 구성

| 경로 | 내용 |
|---|---|
| `model/model.py` | 신경망 전체(Decoder-only Transformer, RoPE, RMSNorm, GQA, SwiGLU, KV cache). 크기 설정 `tiny`~`xl` |
| `tokenizer/bpe.py`, `tokenizer/vocab.json` | 직접 구현한 바이트 단위 BPE 토크나이저와 학습된 어휘 |
| `data/fetch_public.sh` | 공개 코드(CC0·MIT) 내려받기 |
| `data/synth_gen.py`, `data/fnlib.py`, `data/webgen_*.py` | 합성 과제 생성기(함수 100여 종, 조합형 함수, 페이지 33종, CSS, 오류 수정, 편집) + 실행 검증 + 분할 |
| `data/prepare.py` | 공개 코드 필터링·문법 검증·중복 제거, 토크나이저 학습, 토큰 파일 생성 |
| `data/build/` | 만들어진 데이터(jsonl)와 토큰 파일(bin), 데이터 통계 |
| `train.py`, `run_curriculum.sh` | 학습 프로그램과 단계별 학습 스크립트 |
| `selfimprove.py` | 실행 결과 기반 개선(모델이 틀린 문제로 추가 학습 데이터 생성) |
| `checkpoints/alpion_final.pt` | 실제 학습된 가중치(추론·추가 학습용) |
| `infer/engine.py` | 추론 엔진(KV cache, Temperature·Top-P, 스트리밍, 슬라이딩 윈도) |
| `agent/agent.py` | 코딩 에이전트(생성 → 문법 검사 → 실행 → 오류를 모델에 되돌려 수정 → 재검증) |
| `sandbox/` | 격리 실행기(Node vm + 권한 모델, 헤드리스 Chrome) |
| `server/app.py`, `ui/index.html` | HTTP API 서버와 웹 화면 |
| `eval/benchmark.py`, `eval/make_report.py` | 자동 평가와 보고서 생성 |
| `tests/run_tests.py` | 구성 요소 자동 테스트 |
| `results/` | 학습 기록, 벤치마크 결과, 보고서 |

## 3. 설치와 실행

필요한 것: Python 3.10 이상, Node.js 22 이상, Chrome 또는 Chromium(실행 검증용).

```bash
pip install torch numpy
cd sandbox && npm install && cd ..        # puppeteer-core 설치 (Chrome 자체는 내려받지 않음)
python server/app.py --port 8000          # 브라우저에서 http://localhost:8000
```

- Chrome 위치를 못 찾으면 `CHROME_PATH=/경로/chrome` 환경변수를 지정합니다.
- 명령줄에서 바로 생성: `python infer/engine.py "카운터 앱을 만들어줘. 조건: 한 번에 5씩 증가·감소, 초기화 버튼 포함"`
- 자동 테스트: `python tests/run_tests.py`

### 화면에서 할 수 있는 일
자연어 입력 → 실시간 코드 생성(스트리밍) · 구문 강조 · 복사/내려받기/프로젝트 파일 저장 · HTML 미리보기 · 대화 기록 ·
현재 코드에 대한 수정 요청 · 프로젝트 파일 관리(HTML/CSS/JS 분리 저장 포함) · 학습 곡선 확인 · Temperature/Top-P/최대 토큰/시드 ·
체크포인트 불러오기 · 에이전트 모드 켜기/끄기 · 밝게/어둡게 · PC/모바일 화면.

### 잘 되는 요청의 형태
학습 데이터가 "무엇을 만들지 + 조건 나열" 형태이므로 같은 형태로 요청할 때 가장 잘 동작합니다.

```
스네이크 게임을 만들어줘. 조건: 점수 표시, 벽을 통과해 반대편으로 나오기, 한 칸 크기 25px
숫자 배열을 받아 3의 배수만 골라 제곱의 합을 반환하는 함수 solve를 작성해줘.
WebGL2로 회전하는 3D 큐브를 렌더링해줘. 조건: 시야각 75도, 회전 속도 2
Write a JavaScript function isPrime that checks whether a number is prime.
```

## 4. 모델

| 설정 | 차원 | 층 | 헤드(KV) | 컨텍스트 | 용도 |
|---|---|---|---|---|---|
| tiny | 128 | 4 | 4(2) | 512 | 동작 확인 |
| **small (이번 학습)** | 320 | 6 | 8(4) | 2,048 | CPU 2코어 |
| mid | 384 | 8 | 8(4) | 2,048 | CPU 다코어·소형 GPU |
| base | 768 | 12 | 12(4) | 2,048 | GPU 1장(약 1억 파라미터) |
| large | 1280 | 24 | 20(5) | 4,096 | GPU 여러 장 |
| xl | 2048 | 32 | 32(8) | 8,192 | 대규모 클러스터 |

적용 기술: Decoder-only Transformer, Grouped Query Attention, Rotary Positional Embedding, RMSNorm(pre-norm), SwiGLU, 잔차 연결,
인과 마스크, KV cache, 입력·출력 임베딩 공유, BPE 토크나이저, AdamW, 워밍업+코사인 학습률, Gradient Clipping, Gradient Accumulation,
Mixed Precision(bfloat16 — GPU, 또는 AMX/AVX512-BF16 지원 CPU에서 자동 사용), 체크포인트 저장·이어하기.

small 설정을 고른 근거(이 환경에서 직접 잰 학습 처리량): 838만 파라미터 약 3,000토큰/초, 1,456만 파라미터(mid) 약 2,300토큰/초.
주어진 시간 안에 데이터를 한 번 이상 보려면 small 이 한계였습니다. 혼합 정밀도는 CPU의 AMX 가속 덕분에 켰을 때 약 1.8배 빨랐습니다.

## 5. 데이터

**공개 코드(문법·구조 사전학습용)** — `data/fetch_public.sh` 로 내려받는 6개 저장소:
mdn/dom-examples, mdn/learning-area, mdn/css-examples, mdn/js-examples, mdn/webgl-examples (CC0), trekhleb/javascript-algorithms (MIT).
크기·축약본 필터 → 문법 검증 → 중복 제거 후 사용했고, 파일 목록과 라이선스는 `data/build/public_manifest.json` 에 있습니다.
용량 때문에 원본 저장소는 ZIP 에 넣지 않았습니다(토큰 파일은 포함).

**합성 과제(자연어 → 코드 학습용)** — 공개 데이터만으로는 "요청문과 코드의 대응"을 배울 수 없어 생성기를 직접 만들었습니다.
- 요청문에 적힌 조건만 코드에 반영하고 나머지는 기본값을 쓰도록 설계해, 요청과 코드의 대응이 일관됩니다.
- 함수는 테스트 케이스 실행으로, 페이지는 헤드리스 Chrome 에서 실제로 클릭·키 입력·프레임 진행을 해 보는 동작 검사로 검증했습니다.
- 문법 검증은 전수, Chrome 실행 검증은 평가용 전수 + 조건 조합별 대표 + 무작위 표본입니다.
- 오류 수정 과제는 올바른 코드에 버그를 넣고 실제로 실행해 나온 오류 메시지를 요청문에 넣었습니다.

**분할(암기와 일반화를 구분하기 위한 설계)**
- `test_indist`: 학습한 조건 조합을 다른 문장·이름·색으로 물은 새 예제
- `test_combo`: 조건 조합 자체를 학습에서 통째로 뺀 것(정답 코드가 학습 데이터에 없음)
- `test_novel`: 함수 종류 자체를 학습에서 통째로 뺀 것(lcm, median, 삽입 정렬, DFS, 동전 교환 등 16종)

데이터 다시 만들기:
```bash
sh data/fetch_public.sh ../raw
python -m data.synth_gen --out data/build
python -m data.prepare --raw ../raw --build data/build --vocab 5000
```

## 6. 학습

학습 순서(1·2·2b 단계는 실제 수행, `results/train_log.jsonl` 에 손실·처리량 기록):

| 단계 | 내용 | 데이터 |
|---|---|---|
| 1 | 문법·코드 구조 사전학습 | 공개 코드 + 합성 코드 본문(요청문 없음) |
| 2 | 자연어→코드, 명령 수행, 알고리즘, 오류 수정, 편집, 장문 | 지시문-코드 쌍(무작위 구간) |
| 2b | 요청문 조건 반영 강화 | 같은 데이터를 예제 경계에 맞춰, 짧은 과제 비율을 높이고 요청문 구간은 손실에서 제외 |
| 3 | 실행 결과 기반 개선 — **이번에는 실행하지 않음**(프로그램만 제공) | 모델이 실제로 틀린 문제 + 모델이 낸 오류의 수정 예제 |

2단계 도중 점검에서 모델이 문법은 맞지만 요청문을 반영하지 않는 문제를 확인해(손실의 대부분을 긴 페이지의 반복 구조가 차지),
학습 방식을 2b 로 바꿨습니다. 이 과정도 기록에 그대로 남아 있습니다.

```bash
sh run_curriculum.sh                      # 1 → 2 → 2b 단계 (시간은 S1_MIN, S2_MIN, S2B_MIN 으로 조절)
python selfimprove.py --ckpt checkpoints/stage2/last.pt --n 400
python train.py --init checkpoints/stage2/last.pt --examples data/build/instruct_train.bin \
  --data data/build/instruct_train.bin:1.0 data/build/selfplay.bin:1.0 --val data/build/instruct_val.bin \
  --out checkpoints/stage3 --stage "3-실행 결과 기반 개선" --block 1024,2048 --batch 6 --lr 3e-4 --max-minutes 12
```

**이어서 학습**: `--resume`(같은 `--out` 폴더의 `last.pt` 에서 옵티마이저 상태까지 이어감) 또는 `--init 체크포인트`(가중치만 이어받음).
ZIP 에는 용량 때문에 가중치만 든 `alpion_final.pt` 를 넣었으므로 `--init checkpoints/alpion_final.pt` 로 이어서 학습합니다.

**더 큰 모델로 확장**: GPU 가 있으면 `PRESET=base sh run_curriculum.sh` 처럼 설정만 바꾸면 됩니다(코드는 CUDA·혼합 정밀도를 자동 사용).
다만 모델만 키우면 지금 데이터(약 1천만 토큰)를 외울 뿐이므로 데이터를 함께 늘려야 합니다. `data/prepare.py` 의 저장소 목록에
허용 라이선스 코드를 추가하고, `data/webgen_*.py`·`data/fnlib.py` 에 생성기를 추가하는 것이 확장 지점입니다.

## 7. 에이전트

`agent/agent.py` 가 하는 일: 요구사항에서 기계적으로 확인 가능한 조건 추출 → 모델로 코드 생성 → 문법 검사 → 파일 간 참조 검사(스크립트가 찾는 id 가 HTML 에 있는지) →
격리 환경 실행 → 실패하면 오류 메시지와 코드를 모델에 돌려 수정 요청(학습한 오류 수정 형식과 동일) 또는 다른 시드로 재생성 → 가장 나은 결과 선택.
HTML 결과는 `index.html / style.css / script.js` 로 나누고 의존 관계를 정리해 줍니다.

작업 순서를 정하는 것은 모델이 아니라 이 절차 코드입니다. 이 크기의 모델은 스스로 계획을 세우지 못합니다.

**격리 실행의 범위**: JS 는 Node 의 vm 컨텍스트 + 권한 모델(파일 쓰기·프로세스 실행 차단) + 시간·메모리 제한으로,
HTML 은 네트워크를 차단한 헤드리스 Chrome(임시 프로필, 작업마다 다른 출처)에서 실행합니다. 일반 PC 에서는 Chrome 자체 샌드박스도 켜집니다
(root 로 도는 컨테이너에서는 꺼집니다). 악성 코드를 막기 위한 보안 제품 수준의 격리는 아닙니다.

## 8. 한계와 다음 단계

- **범위**: 배운 과제 종류 밖에서는 문법이 맞더라도 요청과 무관한 코드를 내는 경우가 많습니다.
- **길이**: 한 번에 볼 수 있는 길이가 2,048토큰(약 5천 자)입니다. 그보다 긴 코드는 앞부분을 잊은 채 이어 씁니다. 수천 줄 프로젝트는 불가능합니다.
- **기존 코드 분석·수정**: 학습한 페이지 종류의 색·제목·수치 변경과, 한 군데짜리 오류 수정만 다룹니다.
- **HumanEval·MBPP**: Python 문제집이라 적용할 수 없어 측정하지 않았습니다.
- **상용 AI 대비**: 직접 비교 측정은 하지 않았습니다(외부 AI 호출 금지 조건). 분포 밖 과제 통과율이 현재 수준을 보여 줍니다.

상용 수준에 다가가려면 필요한 것은 구조 변경이 아니라 규모입니다: 수십억 토큰 이상의 다양한 실제 코드와 자연어-코드 쌍,
수억~수십억 파라미터, 그리고 그것을 학습할 GPU 자원입니다. 이 저장소는 그 방향으로 설정만 바꿔 키울 수 있게 만들어 두었습니다.
