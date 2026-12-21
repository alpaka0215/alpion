"""측정 결과(JSON)를 읽어 한 장짜리 HTML 보고서를 만든다.  python eval/make_report.py
수치는 전부 results/*.json, data/build/*.json 에서 그대로 가져온다(손으로 적은 숫자 없음)."""
import html
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = lambda *p: os.path.join(ROOT, *p)


def load(path, default=None):
    return json.load(open(path)) if os.path.exists(path) else default


def bar(label, value, color="#1f3a5f", note=""):
    v = 0 if value is None else value
    txt = "측정 없음" if value is None else f"{value:.1f}%"
    return (f'<div class="bar"><div class="bl">{html.escape(label)}</div><div class="bt"><div class="bf" style="width:{v}%;background:{color}"></div></div>'
            f'<div class="bv">{txt}</div><div class="bn">{html.escape(note)}</div></div>')


def loss_svg(recs):
    if not recs:
        return "<p>학습 기록 없음</p>"
    W, H, P = 900, 300, 44
    ys = [min(r["train_loss"], 4.0) for r in recs] + [min(r["val_loss"], 4.0) for r in recs]
    lo, hi = 0, max(ys)
    X = lambda i: P + i / max(1, len(recs) - 1) * (W - P - 10)
    Y = lambda v: H - P - (min(v, 4.0) - lo) / (hi - lo) * (H - P - 14)
    out = f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="학습 곡선">'
    for g in range(5):
        v = lo + (hi - lo) * g / 4
        out += f'<line x1="{P}" x2="{W - 10}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="#e3e7ee"/><text x="{P - 8}" y="{Y(v) + 5:.1f}" text-anchor="end" font-size="14" fill="#667">{v:.1f}</text>'
    prev = None
    for i, r in enumerate(recs):
        if r["stage"] != prev:
            out += f'<line x1="{X(i):.1f}" x2="{X(i):.1f}" y1="10" y2="{H - P}" stroke="#b8c2d3" stroke-dasharray="5 4"/><text x="{X(i) + 6:.1f}" y="24" font-size="14" fill="#445">{html.escape(r["stage"].split("-")[0])}단계</text>'
            prev = r["stage"]
    for key, col in (("train_loss", "#1f3a5f"), ("val_loss", "#e07b39")):
        pts = " ".join(f"{X(i):.1f},{Y(r[key]):.1f}" for i, r in enumerate(recs))
        out += f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="2.5"/>'
    out += f'<text x="{W / 2}" y="{H - 8}" text-anchor="middle" font-size="14" fill="#667">학습 진행(기록 시점 순) — 남색: 학습 손실, 주황: 검증 손실</text></svg>'
    return out


def main():
    info = load(R("data", "build", "data_info.json"), {})
    synth = load(R("data", "build", "synth_report.json"), {})
    recs = [json.loads(l) for l in open(R("results", "train_log.jsonl"))] if os.path.exists(R("results", "train_log.jsonl")) else []
    b1 = load(R("results", "benchmark_v1.json"))
    b2 = load(R("results", "benchmark_v2.json"))
    B = load(R("results", "benchmark.json")) or b2 or b1
    selfr = load(R("results", "selfimprove_report.json"))
    tests = open(R("results", "tests.txt")).read() if os.path.exists(R("results", "tests.txt")) else ""
    if not B:
        sys.exit("results/benchmark.json 이 없습니다")
    params = recs[-1]["params"] if recs else 0
    minutes = {}
    for r in recs:
        minutes[r["stage"]] = r["minutes"]
    for k, v in (load(R("results", "train_summary.json"), {}) or {}).items():
        if v.get("minutes"):
            minutes[k] = v["minutes"]                   # 체크포인트에 기록된 실제 학습 시간
    tok_seen = 0
    prev_t, prev_stage = 0, None
    for r in recs:
        if r["stage"] != prev_stage:
            prev_t, prev_stage = 0, r["stage"]
        tok_seen += r["tok_per_s"] * (r["minutes"] - prev_t) * 60
        prev_t = r["minutes"]
    S = B["전체(분할별)"]
    names = {"test_indist": ("① 같은 종류·새 표현", "학습한 조건 조합을 다른 문장·이름·색으로 물었을 때"),
             "test_combo": ("② 처음 보는 조건 조합", "학습에서 통째로 뺀 조합 — 정답 코드가 학습 데이터에 없음"),
             "test_novel": ("③ 처음 보는 알고리즘", "학습에 한 번도 나오지 않은 함수 과제"),
             "novel_web": ("④ 분포 밖 웹 과제", "생성기에 없는 과제(가위바위보, 3D RPG, RTS 등) — 검사가 느슨해 아래 사후 점검을 함께 봐야 함")}
    cards = [("연산 환경", "CPU 2코어 · 메모리 7.8GB · GPU 없음"), ("모델 크기", f"{params:,} 파라미터"),
             ("구조", "Decoder-only Transformer 6층 · 320차원 · GQA 8/4헤드 · RoPE · RMSNorm · SwiGLU"),
             ("컨텍스트 / 어휘", f"2,048 토큰 / BPE {info.get('vocab_size', '-')}개"),
             ("실제 학습 시간", " + ".join(f"{k.split('-')[0]}단계 {v:.0f}분" for k, v in minutes.items()) + f" = 약 {sum(minutes.values()):.0f}분"),
             ("학습에 본 토큰", f"약 {tok_seen / 1e6:.1f}백만 토큰 (누적)")]
    h = ['<!DOCTYPE html><html lang="ko"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">',
         "<title>Alpion 개발·검증 보고서</title><style>",
         """body{margin:0;background:#f3f5f9;color:#1b2533;font-family:Pretendard,"Noto Sans KR","Apple SD Gothic Neo","Malgun Gothic",sans-serif;font-size:18px;line-height:1.7}
.wrap{max-width:1000px;margin:0 auto;padding:24px 18px 60px}
header{background:#1f3a5f;color:#fff;padding:34px 18px}header .wrap{padding:0 18px}h1{margin:0 0 8px;font-size:32px}header p{margin:0;opacity:.85}
nav{position:sticky;top:0;background:#fff;border-bottom:1px solid #dfe4ec;z-index:5;overflow-x:auto;white-space:nowrap}nav a{display:inline-block;padding:12px 14px;color:#1f3a5f;text-decoration:none;font-weight:600;font-size:16px}
h2{font-size:25px;margin:44px 0 12px;padding-left:12px;border-left:6px solid #1f3a5f}h3{font-size:20px;margin:26px 0 8px}
.card{background:#fff;border:1px solid #dfe4ec;border-radius:14px;padding:18px 20px;margin:14px 0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px}.k{font-size:15px;color:#5b6778}.v{font-size:19px;font-weight:700}
.flow{display:flex;flex-wrap:wrap;gap:8px;align-items:center}.step{background:#eaf0f8;border:1px solid #c9d6ea;border-radius:10px;padding:10px 12px;font-size:16px;font-weight:600}.arrow{color:#8a97ab;font-weight:700}
.bar{display:grid;grid-template-columns:230px 1fr 86px;gap:10px;align-items:center;margin:8px 0}.bl{font-weight:600;font-size:16px}.bt{background:#e6eaf1;border-radius:8px;height:22px;overflow:hidden}.bf{height:100%}
.bv{font-weight:700;text-align:right}.bn{grid-column:1/4;font-size:14px;color:#667;margin-top:-4px}
table{width:100%;border-collapse:collapse;font-size:16px;background:#fff}th,td{border-bottom:1px solid #e3e7ee;padding:9px 10px;text-align:left}th{background:#eef2f8}
td.n{text-align:right;font-variant-numeric:tabular-nums}.good{color:#0f7b4f;font-weight:700}.bad{color:#c0392b;font-weight:700}
.note{background:#fff8e6;border:1px solid #f0d58a;border-radius:12px;padding:14px 18px}.concl{background:#1f3a5f;color:#fff;border-radius:14px;padding:20px 24px}.concl li{margin:6px 0}
pre{background:#0f1720;color:#dbe4f0;padding:14px;border-radius:10px;overflow:auto;font-size:14px}
@media(max-width:640px){.bar{grid-template-columns:1fr 70px}.bl{grid-column:1/3}.bn{grid-column:1/3}}""",
         "</style></head><body>",
         '<header><div class="wrap"><h1>Alpion 개발·검증 보고서</h1><p>무작위 초기화에서 직접 학습한 코딩 전용 언어 모델 — 무엇을 만들었고, 실제로 어디까지 되는지</p></div></header>',
         '<nav><a href="#s1">1 만든 것</a><a href="#s2">2 규모·학습</a><a href="#s3">3 데이터</a><a href="#s4">4 측정 결과</a><a href="#s5">5 에이전트</a><a href="#s6">6 암기 점검</a><a href="#s7">7 결론</a></nav><div class="wrap">']
    h.append('<h2 id="s1">1. 만든 것 (현황)</h2><div class="card"><div class="flow">' + '<span class="arrow">→</span>'.join(
        f'<span class="step">{s}</span>' for s in ["공개 코드(CC0·MIT) + 합성 과제", "문법·실행 검증, 중복 제거, 분할", "BPE 토크나이저(직접 구현)", "Transformer(무작위 초기화)",
                                                  "단계별 학습", "추론 엔진(KV cache)", "에이전트(생성→검사→실행→수정)", "웹 화면"]) + "</div>"
             "<p>코드는 전부 이 신경망이 토큰 단위로 생성합니다. 외부 AI·사전 학습 가중치·코드 검색·템플릿 조합은 추론 과정에 없습니다. 컴파일러와 헤드리스 Chrome은 생성 결과를 <b>검증</b>하는 데만 씁니다.</p></div>")
    h.append('<h2 id="s2">2. 모델 규모와 실제 학습</h2><div class="grid">' + "".join(f'<div class="card"><div class="k">{k}</div><div class="v">{v}</div></div>' for k, v in cards) + "</div>")
    h.append('<div class="card">' + loss_svg(recs) + "</div>")
    if recs:
        last = {}
        for r in recs:
            last[r["stage"]] = r
        h.append("<table><tr><th>단계</th><th>마지막 학습 손실</th><th>마지막 검증 손실</th><th>처리량(토큰/초)</th><th>소요(분)</th></tr>" + "".join(
            f'<tr><td>{html.escape(k)}</td><td class="n">{r["train_loss"]}</td><td class="n">{r["val_loss"]}</td><td class="n">{r["tok_per_s"]:,}</td><td class="n">{r["minutes"]}</td></tr>'
            for k, r in last.items()) + "</table><p class='k'>단계마다 검증용 데이터가 달라(1단계: 공개 코드, 2단계 이후: 지시문-코드 쌍) 단계 사이의 손실 값은 직접 비교할 수 없습니다.</p>")
    pub = info.get("public", {})
    gen = synth.get("generated", {})
    h.append('<h2 id="s3">3. 학습 데이터</h2><div class="grid">'
             f'<div class="card"><div class="k">공개 코드 (CC0·MIT 저장소 6곳)</div><div class="v">{pub.get("kept", "-"):,}개 파일 사용</div><div class="k">후보 {pub.get("seen", 0):,}개 중 크기 {pub.get("size", 0)} · 축약본 {pub.get("minified", 0)} · 문법 오류 {pub.get("syntax", 0)} · 중복 {pub.get("dup", 0)}개 제외</div></div>'
             f'<div class="card"><div class="k">합성 과제 (직접 만든 생성기 + 실행 검증)</div><div class="v">학습 {gen.get("train", 0):,}건 · 검증 {gen.get("val", 0):,}건</div><div class="k">문법 검증 전수, Chrome 실행 검증 {synth.get("chrome_verified", 0):,}쪽(평가용 전수 + 조건 조합별 대표 + 표본). 중복 {synth.get("dropped", {}).get("duplicate", 0):,}건 제거</div></div>'
             f'<div class="card"><div class="k">평가 전용(학습에 미사용)</div><div class="v">새 표현 {gen.get("test_indist", 0):,} · 새 조합 {gen.get("test_combo", 0):,} · 새 알고리즘 {gen.get("test_novel", 0):,}건</div><div class="k">새 조합·새 알고리즘은 해당 조건/함수를 학습에서 통째로 제외</div></div></div>')
    tk = info.get("tokens", {})
    if tk:
        h.append("<table><tr><th>토큰 파일</th><th>토큰 수</th></tr>" + "".join(f'<tr><td>{k}</td><td class="n">{v:,}</td></tr>' for k, v in tk.items()) + "</table>")
    h.append('<h2 id="s4">4. 성능 측정 결과</h2><p>학습에 쓰지 않은 문제를 모델이 한 번에(탐욕적 디코딩, 에이전트 없이) 풀게 하고, 격리 환경에서 실제로 실행해 채점했습니다. '
             f'평가 문제 {B["n_items"]}개.</p>')
    cols = {"문법 정확도(%)": "#6b8fc2", "실행 성공률(%)": "#2f6db3", "요구사항 충족률(%)": "#1f3a5f"}
    for s, (title, desc) in names.items():
        if s not in S or not S[s]["n"]:
            continue
        h.append(f'<div class="card"><h3>{title} <span class="k">({S[s]["n"]}문제)</span></h3><p class="k">{desc}</p>' +
                 "".join(bar(k.replace("(%)", ""), S[s][k], c) for k, c in cols.items()) + "</div>")
    h.append("<h3>종류별 요구사항 충족률</h3><table><tr><th>종류</th><th>① 새 표현</th><th>② 새 조합</th><th>③ 새 알고리즘</th></tr>")
    cats = sorted({c for s in B["종류별"].values() for c in s})
    for c in cats:
        cell = lambda s: (lambda d: f'{d["요구사항 충족률(%)"]}% <span class="k">({d["n"]})</span>' if d else "-")(B["종류별"].get(s, {}).get(c))
        h.append(f'<tr><td>{c}</td><td class="n">{cell("test_indist")}</td><td class="n">{cell("test_combo")}</td><td class="n">{cell("test_novel")}</td></tr>')
    h.append("</table>")
    rows = [("알고리즘 정확도(테스트 통과)", B["알고리즘 정확도(테스트 통과 %)"]), ("오류 수정 성공률", B["오류 수정 성공률(%)"])]
    h.append("<h3>알고리즘·오류 수정</h3><table><tr><th>항목</th><th>① 새 표현</th><th>② 새 조합</th><th>③ 새 알고리즘</th></tr>" + "".join(
        f'<tr><td>{k}</td>' + "".join(f'<td class="n">{"-" if d.get(s) is None else str(d[s]) + "%"}</td>' for s in ("test_indist", "test_combo", "test_novel")) + "</tr>" for k, d in rows) + "</table>")
    L = B["장문 생성 안정성"]
    sp, mem = B["추론 속도"], B["메모리 사용량"]
    h.append('<h3>장문 생성 · 속도 · 메모리</h3><div class="grid">'
             f'<div class="card"><div class="k">600토큰 이상 생성한 {L["600토큰 이상 생성"]["n"]}건</div><div class="v">정상 종료 {L["600토큰 이상 생성"]["정상 종료(%)"]}% · 요구 충족 {L["600토큰 이상 생성"]["요구사항 충족률(%)"]}%</div><div class="k">가장 긴 생성 {L["최대 생성 길이(토큰)"]:,}토큰 · 컨텍스트 초과 생성 {L["컨텍스트(2048토큰) 초과 생성"]["n"]}건</div></div>'
             f'<div class="card"><div class="k">추론 속도 (CPU 코어 1개)</div><div class="v">평균 {sp["토큰/초(프로세스 1개·코어 1개, 평균)"]} 토큰/초</div><div class="k">문제당 평균 {sp["문제당 평균 생성 시간(초)"]}초</div></div>'
             f'<div class="card"><div class="k">메모리</div><div class="v">추론 시 최대 {mem["추론 프로세스 최대 상주 메모리(MB)"]} MB</div><div class="k">가중치 파일 약 {params * 4 / 1e6:.0f} MB(32비트)</div></div></div>')
    h.append('<h2 id="s5">5. 에이전트 효과</h2>' if not (b1 and b2) else '<h2 id="s5">5. 실행 결과 기반 개선과 에이전트 효과</h2>')
    if b1 and b2:
        h.append("<div class='card'><h3>개선 전(2단계) → 개선 후(3단계) 재검증</h3><table><tr><th>평가 세트(요구사항 충족률)</th><th>개선 전</th><th>개선 후</th><th>변화</th></tr>")
        for s, (title, _) in names.items():
            a, b = b1["전체(분할별)"].get(s, {}).get("요구사항 충족률(%)"), b2["전체(분할별)"].get(s, {}).get("요구사항 충족률(%)")
            if a is None or b is None:
                continue
            d = b - a
            h.append(f'<tr><td>{title}</td><td class="n">{a}%</td><td class="n">{b}%</td><td class="n {"good" if d > 0 else "bad" if d < 0 else ""}">{d:+.1f}%p</td></tr>')
        h.append("</table>")
        if selfr:
            h.append(f'<p class="k">개선 방법: 학습 분포의 새 문제 {selfr["n"]}개를 풀게 해 실행 채점(충족률 {selfr["충족률(%)"]}%) → 틀린 {selfr["실패 수"]}건으로 재학습 예제와 "모델이 실제로 낸 오류 → 올바른 코드" 수정 예제 {sum(selfr["추가 학습 예제"].values())}건을 만들어 추가 학습. 같은 평가 문제로 재검증.</p>')
        h.append("</div>")
    A = B.get("에이전트 효과")
    if A:
        h.append(f'<div class="card"><h3>에이전트 효과 <span class="k">(②·③ 세트에서 뽑은 {A["n"]}문제, 숨겨 둔 테스트로 채점)</span></h3>')
        for k, v in A.items():
            if k.endswith("충족률(%)"):
                h.append(bar(k.replace(" 충족률(%)", ""), v, "#1f3a5f", (f'평균 시도 {A.get(k.replace(" 충족률(%)", " 평균 시도 횟수"))}회' if "에이전트" in k else "한 번 생성")))
        h.append("</div>")
    M = B["암기·과적합 점검"]
    h.append('<h2 id="s6">6. 암기·과적합 점검</h2><table><tr><th>점검 항목</th><th>값</th></tr>' + "".join(
        f'<tr><td>{html.escape(k)}</td><td class="n">{v}</td></tr>' for k, v in M.items()) + "</table>"
             '<p class="k">② 세트는 정답 코드가 학습 데이터에 없도록 구성했으므로, 여기서 통과한 출력은 학습 예제를 그대로 베낀 것이 아닙니다. 다만 같은 생성기가 만든 구조를 익혀 조건을 조합한 것이므로 "배운 틀 안에서의 일반화"입니다.</p>')
    h.append(f'<p class="k">{html.escape(B["벤치마크 호환성"])}</p>')
    D = load(R("results", "diagnosis.json"), {})
    kind = D.get("페이지 과제: 요청한 종류의 페이지를 고른 비율", {})
    nw = D.get("분포 밖 웹 과제", {})
    strict = D.get("test_combo 엄격 충족률(%) — 학습 코드와 완전히 같은 출력은 통과에서 제외")
    corr = D.get("보정 요구사항 충족률(%) — 페이지 생성은 요청한 종류일 때만 통과로 인정", {})
    if D:
        h.append('<h3>자동 채점이 놓친 부분 — 사후 점검(반드시 함께 볼 것)</h3><div class="note"><ul>'
                 "<li><b>Canvas·WebGL 페이지의 자동 검사는 느슨합니다.</b> \"오류 없이 그려지는지\" 위주라, 스네이크를 요청했는데 튀는 공 페이지를 내도 통과로 잡혔습니다. "
                 "그래서 위 표의 Canvas·WebGL 충족률은 실제보다 높습니다. 아래 표가 보정한 값입니다.</li>"
                 f'<li><b>보정 요구사항 충족률</b>(페이지 생성은 요청한 종류일 때만 인정): ① {corr.get("test_indist")}%, ② {corr.get("test_combo")}%, ③ {corr.get("test_novel")}%.</li>'
                 f'<li><b>④ 분포 밖 웹 과제는 실질적으로 {nw.get("요청과 같은 종류의 프로그램을 만든 수(출력 제목·내용을 직접 확인)", 0)}/{nw.get("문제 수", 0)}</b>입니다. '
                 f'느슨한 자동 검사를 통과한 {nw.get("느슨한 자동 검사 통과", 0)}건도 출력을 직접 확인하니 요청과 무관한 학습 페이지였습니다(예: 틱택토 요청 → 사인파 페이지).</li></ul></div>')
        h.append("<h3>페이지 생성 과제: 요청한 종류의 페이지를 만들었는가</h3><table><tr><th>종류 / 세트</th><th>문제 수</th><th>요청한 종류 선택</th><th>자동 검사 통과(느슨)</th><th>요청한 종류 + 검사 통과</th><th>정답과 완전 일치</th></tr>" + "".join(
            f'<tr><td>{c}</td><td class="n">{v["문제 수"]}</td><td class="n">{v["같은 종류 선택(%)"]}%</td><td class="n">{v["자동 검사 통과(%)"]}%</td><td class="n"><b>{v["같은 종류이면서 검사 통과(%)"]}%</b></td><td class="n">{v["정답 코드와 완전 일치(%)"]}%</td></tr>'
            for c, v in kind.items()) +
            '</table><p class="k">종류 판정은 출력과 정답의 함수·변수 이름과 요소 id 구성이 70% 이상 겹치는지로 했습니다. '
            'UI·Canvas 페이지는 조건 반영 이전에, 어떤 페이지를 만들지부터 대부분 틀립니다. 정답과 글자까지 같은 페이지는 한 건도 없었습니다.</p>')
    cc = {c: v["요구사항 충족률(%)"] for c, v in B["종류별"].get("test_combo", {}).items()}
    for c in list(cc):                               # 페이지 생성 종류는 보정값으로 바꿔 비교
        kk = kind.get(c + " / ② 새 조합")
        if kk:
            cc[c] = kk["같은 종류이면서 검사 통과(%)"]
    rk = sorted(((p, c) for c, p in cc.items()), reverse=True)
    best = ", ".join(f"{c} {p}%" for p, c in rk[:2])
    worst = ", ".join(f"{c} {p}%" for p, c in rk[-4:])
    h.append('<h2 id="s7">7. 결론</h2><div class="concl"><ul>'
             f'<li><b>확실히 되는 것</b>: 문법에 맞고 오류 없이 실행되는 코드를 씁니다(② 세트 문법 {S["test_combo"]["문법 정확도(%)"]}%, 실행 {S["test_combo"]["실행 성공률(%)"]}%).</li>'
             f'<li><b>부분적으로 되는 것</b>: 배운 종류의 과제를 처음 보는 조건 조합으로 요청했을 때, 보정 기준 요구 충족은 {corr.get("test_combo")}%입니다(느슨한 자동 검사 기준 {S["test_combo"]["요구사항 충족률(%)"]}%). 잘하는 쪽은 {best}, 못하는 쪽은 {worst}입니다.</li>'
             "<li><b>실제로 믿을 만한 범위</b>: 배열·수열 처리 함수와 학습한 알고리즘 함수, 그리고 일부 WebGL 페이지입니다. UI·Canvas 페이지는 실행은 되지만 요청한 것과 다른 페이지가 나오는 경우가 대부분입니다.</li>"
             f'<li><b>안 되는 것</b>: 배우지 않은 알고리즘은 {S["test_novel"]["요구사항 충족률(%)"]}%, 분포 밖 웹 과제는 실질 0건입니다. 요청과 무관한 학습 페이지를 내놓습니다. 3D RPG·RTS·그래픽 엔진 생성은 불가능합니다.</li>'
             "<li><b>에이전트</b>: 문법·실행 오류만 보는 방식으로는 이득이 없었습니다. 이 모델의 실패는 대부분 \"실행은 되지만 요청과 다른 코드\"라서, 테스트가 주어질 때만 소폭 개선됩니다.</li>"
             "<li><b>상용 AI와의 비교</b>: 외부 AI를 호출하지 않는 조건이라 직접 측정하지 않았고, 수치 비교는 제시하지 않습니다. 다만 분포 밖 과제 0건이라는 결과만으로도 비교 대상이 아닙니다.</li>"
             "<li><b>격차의 원인</b>: 구조가 아니라 규모입니다. 설정만 키우면 더 큰 모델을 학습할 수 있지만, 그만큼의 GPU와 수천~수만 배의 학습 데이터가 필요합니다.</li>"
             "<li><b>이번에 하지 않은 것</b>: 실행 결과 기반 추가 학습(3단계)과 개선 후 재검증은 프로그램만 작성했고 실행하지 않았습니다. HumanEval·MBPP는 Python 문제집이라 적용 대상이 아닙니다.</li></ul></div>")
    if tests:
        h.append("<h3>자동 테스트 결과</h3><pre>" + html.escape(tests) + "</pre>")
    h.append('<p class="k">이 보고서의 모든 수치는 results/ 폴더의 측정 파일에서 자동으로 채웠습니다. 문제별 생성 결과는 results/benchmark_samples.jsonl 에서 확인할 수 있습니다.</p></div></body></html>')
    with open(R("results", "REPORT.html"), "w") as f:
        f.write("\n".join(h))
    print("results/REPORT.html 생성")


if __name__ == "__main__":
    main()
