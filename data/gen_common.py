"""합성 학습 데이터 생성기 공통 도구.

원칙
  1) 프롬프트에 적힌 조건만 코드에 반영하고, 적히지 않은 조건은 항상 기본값을 쓴다
     → '요청 문장 → 코드' 대응이 결정적이므로 모델이 대응 관계를 배울 수 있고, 자동 채점도 가능하다.
  2) 모든 예제는 생성 후 실제로 실행해 검증한다(preprocess.py).
"""
import hashlib
import re

COLORS = {
    "#e74c3c": ("빨간색", "red"), "#3498db": ("파란색", "blue"), "#2ecc71": ("초록색", "green"),
    "#f1c40f": ("노란색", "yellow"), "#9b59b6": ("보라색", "purple"), "#e67e22": ("주황색", "orange"),
    "#1abc9c": ("청록색", "teal"), "#e84393": ("분홍색", "pink"), "#34495e": ("남색", "navy"),
    "#95a5a6": ("회색", "gray"), "#00d2ff": ("하늘색", "sky blue"), "#8e5a2b": ("갈색", "brown"),
    "#b2ff59": ("연두색", "lime"), "#ffffff": ("흰색", "white"), "#ff6b6b": ("산호색", "coral"),
}
ACCENTS = [c for c in COLORS if c != "#ffffff"]
DEFAULT_ACCENT = "#3498db"
THEMES = {"light": dict(bg="#f4f4f4", fg="#222222", card="#ffffff", line="#dddddd"),
          "dark": dict(bg="#121212", fg="#f0f0f0", card="#1e1e1e", line="#333333")}
TITLES = {"ko": ["나의 앱", "데모 페이지", "연습장", "샘플", "테스트", "오늘의 작업", "미니 프로젝트"],
          "en": ["My App", "Demo Page", "Playground", "Sample", "Test", "Daily Work", "Mini Project"]}


def R(text, **kw):
    """@이름@ 자리표시자를 값으로 바꾼다 (JS/CSS 중괄호와 충돌하지 않도록)."""
    def sub(m):
        k = m.group(1)
        if k not in kw:
            raise KeyError(k)
        return str(kw[k])
    return re.sub(r"@(\w+)@", sub, text)


def opt(cond, text, other=""):
    return text if cond else other


def page(title, css, body, js, lang="ko"):
    out = ('<!DOCTYPE html>\n<html lang="%s">\n<head>\n<meta charset="UTF-8">\n'
           '<meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
           '<title>%s</title>\n<style>\n%s\n</style>\n</head>\n<body>\n%s\n' % (lang, title, css.strip("\n"), body.strip("\n")))
    if js and js.strip():
        out += "<script>\n%s\n</script>\n" % js.strip("\n")
    return out + "</body>\n</html>"


def clean(code):
    """빈 줄 중복·줄 끝 공백 정리"""
    lines = [ln.rstrip() for ln in code.split("\n")]
    out = []
    for ln in lines:
        if ln == "" and out and out[-1] == "":
            continue
        out.append(ln)
    return "\n".join(out).strip("\n")


def color_name(hex_, lang, rng):
    ko, en = COLORS[hex_]
    r = rng.random()
    if r < 0.45:
        return ko if lang == "ko" else en
    if r < 0.75:
        return hex_
    return f"{ko}({hex_})" if lang == "ko" else f"{en} ({hex_})"


def common_spec(rng, lang, default_title, p_theme=0.3, p_accent=0.45, p_title=0.3):
    S = {"lang": lang, "theme": "light", "accent": DEFAULT_ACCENT, "title": default_title[lang]}
    if rng.random() < p_theme:
        S["theme"] = "dark"
    if rng.random() < p_accent:
        S["accent"] = rng.choice([c for c in ACCENTS if c != DEFAULT_ACCENT])
    if rng.random() < p_title:
        S["title"] = rng.choice(TITLES[lang])
    S["_default_title"] = default_title[lang]
    return S


def common_feats(S, rng):
    f = []
    if S["theme"] == "dark":
        f.append(("다크 테마" if rng.random() < 0.6 else "어두운 배경", "dark theme"))
    if S["accent"] != DEFAULT_ACCENT:
        n = color_name(S["accent"], S["lang"], rng)
        f.append((rng.choice([f"강조 색은 {n}", f"버튼 색은 {n}", f"포인트 색상 {n}"]),
                  rng.choice([f"accent color {n}", f"use {n} as the accent color"])))
    if S["title"] != S["_default_title"]:
        f.append((f"제목은 '{S['title']}'", f"title '{S['title']}'"))
    return f


def make_prompt(S, rng, bases, feats):
    """bases: {'ko': [...완결 문장...], 'en': [...]}  feats: [(ko, en), ...]"""
    lang = S["lang"]
    base = rng.choice(bases[lang])
    fs = [f[0] if lang == "ko" else f[1] for f in feats]
    rng.shuffle(fs)
    if not fs:
        return base + ("." if lang == "en" or rng.random() < 0.5 else "")
    style = rng.randrange(4)
    if lang == "ko":
        if style == 0:
            return base + ". 조건: " + ", ".join(fs) + "."
        if style == 1:
            return base + ".\n" + "\n".join("- " + x for x in fs)
        if style == 2:
            return base + ". " + ", ".join(fs) + "."
        return base + ". 요구사항: " + "; ".join(fs)
    if style == 0:
        return base + ". Requirements: " + ", ".join(fs) + "."
    if style == 1:
        return base + ".\n" + "\n".join("- " + x for x in fs)
    if style == 2:
        return base + " with " + ", ".join(fs) + "."
    return base + ". Details: " + "; ".join(fs)


def is_holdout(family, key, pct=12):
    """의미 조합(key) 단위로 학습에서 완전히 제외할지 결정 — 결정적 해시"""
    h = hashlib.md5((family + "|" + repr(key)).encode()).hexdigest()
    return int(h[:8], 16) % 100 < pct


def css_base(S, center=True):
    T = THEMES[S["theme"]]
    c = R("""body {
  margin: 0;
  font-family: system-ui, sans-serif;
  background: @bg@;
  color: @fg@;
""", **T)
    if center:
        c += "  display: flex;\n  flex-direction: column;\n  align-items: center;\n  padding: 40px 16px;\n"
    c += "}\n"
    c += R("""button {
  padding: 10px 18px;
  border: none;
  border-radius: 8px;
  background: @accent@;
  color: #ffffff;
  font-size: 16px;
  cursor: pointer;
}
""", accent=S["accent"])
    return c
