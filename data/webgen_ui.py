"""UI 컴포넌트 / 웹 페이지 / CSS 합성 데이터 생성기.
각 생성기: spec(rng, lang) → 조건, feats(S, rng) → 프롬프트에 쓸 조건 문구, build(S) → (코드, 자동 검사 절차)
"""
from .gen_common import R, opt, page, clean, common_spec, common_feats, css_base, THEMES, COLORS, color_name

GENS = {}


def gen(name, kind="html", short=False):
    def deco(cls):
        cls.name, cls.kind, cls.short = name, kind, short
        GENS[name] = cls
        return cls
    return deco


def L(S, ko, en):
    return ko if S["lang"] == "ko" else en


# ------------------------------------------------------------------ counter
@gen("counter", short=True)
class Counter:
    T = {"ko": "카운터", "en": "Counter"}
    bases = {"ko": ["카운터 앱을 만들어줘", "버튼으로 숫자를 올리고 내리는 카운터 페이지를 만들어줘", "HTML, CSS, JavaScript로 카운터를 작성해줘"],
             "en": ["Build a counter app", "Create a counter page with plus and minus buttons", "Make a simple counter in HTML, CSS and JavaScript"]}
    EDITS = {"step": ([2, 3, 5, 10], "증가·감소 단위를 {v}로 바꿔줘", "change the step to {v}"),
             "start": ([10, 50, 100], "시작 값을 {v}로 바꿔줘", "change the starting value to {v}")}

    @staticmethod
    def spec(rng, lang):
        S = common_spec(rng, lang, Counter.T)
        S.update(step=1, start=0, reset=False, min0=False)
        if rng.random() < 0.5:
            S["step"] = rng.choice([2, 3, 5, 10])
        if rng.random() < 0.3:
            S["start"] = rng.choice([10, 50, 100])
        if rng.random() < 0.5:
            S["reset"] = True
        if rng.random() < 0.25:
            S["min0"] = True
        return S

    @staticmethod
    def key(S):
        return (S["step"] != 1, S["start"] != 0, S["reset"], S["min0"], S["theme"])

    @staticmethod
    def feats(S, rng):
        f = []
        if S["step"] != 1:
            f.append((f"한 번에 {S['step']}씩 증가·감소", f"step of {S['step']}"))
        if S["start"] != 0:
            f.append((f"시작 값은 {S['start']}", f"start at {S['start']}"))
        if S["reset"]:
            f.append(("초기화 버튼 포함", "include a reset button"))
        if S["min0"]:
            f.append(("0 아래로 내려가지 않게", "never go below 0"))
        return f

    @staticmethod
    def build(S):
        css = css_base(S) + "#count {\n  font-size: 64px;\n  margin: 20px;\n}\n.row {\n  display: flex;\n  gap: 10px;\n}"
        body = R('<h1>@title@</h1>\n<div id="count">@start@</div>\n<div class="row">\n  <button id="dec">-</button>\n  <button id="inc">+</button>\n', **S)
        body += opt(S["reset"], '  <button id="reset">%s</button>\n' % L(S, "초기화", "Reset")) + "</div>"
        js = R("""let count = @start@;
const countEl = document.getElementById('count');

function render() {
  countEl.textContent = count;
}

document.getElementById('inc').addEventListener('click', () => {
  count += @step@;
  render();
});

document.getElementById('dec').addEventListener('click', () => {
  count -= @step@;
""", **S) + opt(S["min0"], "  if (count < 0) count = 0;\n") + "  render();\n});\n"
        js += opt(S["reset"], R("""
document.getElementById('reset').addEventListener('click', () => {
  count = @start@;
  render();
});
""", **S))
        st, sp = S["start"], S["step"]
        ch = [{"t": "num", "s": "#count", "v": st}, {"t": "click", "s": "#inc", "n": 3}, {"t": "num", "s": "#count", "v": st + 3 * sp},
              {"t": "click", "s": "#dec"}, {"t": "num", "s": "#count", "v": st + 2 * sp}]
        if S["min0"]:
            ch += [{"t": "click", "s": "#dec", "n": 60}, {"t": "num", "s": "#count", "v": 0}]
        if S["reset"]:
            ch += [{"t": "click", "s": "#inc"}, {"t": "click", "s": "#reset"}, {"t": "num", "s": "#count", "v": st}]
        ch.append({"t": "text", "s": "h1", "has": S["title"]})
        return page(S["title"], css, body, js, S["lang"]), ch


# ------------------------------------------------------------------ todo
@gen("todo")
class Todo:
    T = {"ko": "할 일 목록", "en": "Todo List"}
    bases = {"ko": ["할 일 목록(투두 리스트) 앱을 만들어줘", "할 일을 추가할 수 있는 투두 리스트 페이지를 만들어줘", "바닐라 JavaScript로 todo 앱을 작성해줘"],
             "en": ["Build a todo list app", "Create a to-do list page where I can add tasks", "Write a todo app in vanilla JavaScript"]}

    @staticmethod
    def spec(rng, lang):
        S = common_spec(rng, lang, Todo.T)
        S.update(delete=rng.random() < 0.7, done=rng.random() < 0.5, count=rng.random() < 0.4, storage=rng.random() < 0.35)
        return S

    @staticmethod
    def key(S):
        return (S["delete"], S["done"], S["count"], S["storage"])

    @staticmethod
    def feats(S, rng):
        f = []
        if S["delete"]:
            f.append(("항목마다 삭제 버튼", "a delete button for each item"))
        if S["done"]:
            f.append(("항목을 클릭하면 완료 표시(취소선)", "click an item to mark it done with a line-through"))
        if S["count"]:
            f.append(("남은 할 일 개수 표시", "show the number of remaining tasks"))
        if S["storage"]:
            f.append(("localStorage에 저장", "persist to localStorage"))
        return f

    @staticmethod
    def build(S):
        T = THEMES[S["theme"]]
        css = css_base(S) + R(""".row {
  display: flex;
  gap: 8px;
}
input {
  padding: 10px;
  font-size: 16px;
  border: 1px solid @line@;
  border-radius: 8px;
}
ul {
  list-style: none;
  padding: 0;
  width: 320px;
}
li {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 12px;
  margin-top: 8px;
  background: @card@;
  border-radius: 8px;
}
""", **T) + opt(S["done"], ".done {\n  text-decoration: line-through;\n  opacity: 0.5;\n}\n")
        body = R("""<h1>@title@</h1>
<div class="row">
  <input id="todo-input" type="text" placeholder="@ph@">
  <button id="add-btn">@add@</button>
</div>
<ul id="todo-list"></ul>
""", title=S["title"], ph=L(S, "할 일을 입력하세요", "What needs to be done?"), add=L(S, "추가", "Add"))
        body += opt(S["count"], '<p id="remaining"></p>\n')
        js = "const input = document.getElementById('todo-input');\nconst list = document.getElementById('todo-list');\n"
        js += opt(S["storage"], "let todos = JSON.parse(localStorage.getItem('todos') || '[]');\n", "let todos = [];\n")
        js += """
function render() {
  list.innerHTML = '';
  todos.forEach((todo, index) => {
    const li = document.createElement('li');
    const span = document.createElement('span');
    span.textContent = todo.text;
"""
        js += opt(S["done"], """    if (todo.done) span.classList.add('done');
    span.addEventListener('click', () => {
      todo.done = !todo.done;
      render();
    });
""")
        js += "    li.appendChild(span);\n"
        js += opt(S["delete"], R("""    const del = document.createElement('button');
    del.textContent = '@del@';
    del.addEventListener('click', () => {
      todos.splice(index, 1);
      render();
    });
    li.appendChild(del);
""", **{"del": L(S, "삭제", "Delete")}))
        js += "    list.appendChild(li);\n  });\n"
        js += opt(S["count"], "  document.getElementById('remaining').textContent = '%s' + todos.filter((t) => !t.done).length;\n" % L(S, "남은 할 일: ", "Remaining: "))
        js += opt(S["storage"], "  localStorage.setItem('todos', JSON.stringify(todos));\n")
        js += """}

function addTodo() {
  const text = input.value.trim();
  if (!text) return;
  todos.push({ text: text, done: false });
  input.value = '';
  render();
}

document.getElementById('add-btn').addEventListener('click', addTodo);
input.addEventListener('keydown', (e) => {
  if (e.key === 'Enter') addTodo();
});
render();
"""
        ch = [{"t": "input", "s": "#todo-input", "v": "Alpha"}, {"t": "click", "s": "#add-btn"},
              {"t": "input", "s": "#todo-input", "v": "Beta"}, {"t": "click", "s": "#add-btn"},
              {"t": "click", "s": "#add-btn"},
              {"t": "sel", "s": "#todo-list li", "min": 2, "max": 2}, {"t": "text", "s": "#todo-list", "has": "Beta"}]
        if S["count"]:
            ch.append({"t": "num", "s": "#remaining", "v": 2})
        if S["storage"]:
            ch.append({"t": "ls", "k": "todos", "has": "Alpha"})
        if S["done"]:
            ch += [{"t": "click", "s": "#todo-list li span"}, {"t": "cls", "s": "#todo-list li span", "c": "done"}]
            if S["count"]:
                ch.append({"t": "num", "s": "#remaining", "v": 1})
        if S["delete"]:
            ch += [{"t": "click", "s": "#todo-list li button"}, {"t": "sel", "s": "#todo-list li", "min": 1, "max": 1}]
        return page(S["title"], css, body, js, S["lang"]), ch


# ------------------------------------------------------------------ dark mode toggle
@gen("darkmode", short=True)
class DarkMode:
    T = {"ko": "다크 모드", "en": "Dark Mode"}
    bases = {"ko": ["다크 모드 전환 버튼이 있는 페이지를 만들어줘", "버튼을 누르면 다크 모드와 라이트 모드가 바뀌는 페이지를 만들어줘"],
             "en": ["Create a page with a dark mode toggle button", "Build a page that switches between light and dark mode with a button"]}
    EDITS = {}

    @staticmethod
    def spec(rng, lang):
        S = common_spec(rng, lang, DarkMode.T, p_theme=0)
        S.update(remember=rng.random() < 0.4, label=rng.random() < 0.4)
        return S

    @staticmethod
    def key(S):
        return (S["remember"], S["label"], S["accent"] != "#3498db")

    @staticmethod
    def feats(S, rng):
        f = []
        if S["remember"]:
            f.append(("선택한 모드를 localStorage에 기억", "remember the choice in localStorage"))
        if S["label"]:
            f.append(("버튼 글자도 현재 모드에 맞게 변경", "update the button label to match the mode"))
        return f

    @staticmethod
    def build(S):
        css = css_base(S) + "body.dark {\n  background: #121212;\n  color: #f0f0f0;\n}\n"
        dark, light = L(S, "다크 모드", "Dark mode"), L(S, "라이트 모드", "Light mode")
        body = R('<h1>@title@</h1>\n<p>@p@</p>\n<button id="toggle">@dark@</button>', title=S["title"], dark=dark,
                 p=L(S, "버튼을 눌러 테마를 바꿔 보세요.", "Press the button to switch the theme."))
        js = "const btn = document.getElementById('toggle');\n"
        js += opt(S["remember"], "\nif (localStorage.getItem('theme') === 'dark') {\n  document.body.classList.add('dark');\n" +
                  opt(S["label"], "  btn.textContent = '%s';\n" % light) + "}\n")
        js += "\nbtn.addEventListener('click', () => {\n  document.body.classList.toggle('dark');\n"
        if S["remember"] or S["label"]:
            js += "  const isDark = document.body.classList.contains('dark');\n"
        js += opt(S["remember"], "  localStorage.setItem('theme', isDark ? 'dark' : 'light');\n")
        js += opt(S["label"], "  btn.textContent = isDark ? '%s' : '%s';\n" % (light, dark))
        js += "});\n"
        ch = [{"t": "cls", "s": "body", "c": "dark", "on": False}, {"t": "click", "s": "#toggle"}, {"t": "cls", "s": "body", "c": "dark"}]
        if S["label"]:
            ch.append({"t": "text", "s": "#toggle", "has": light})
        if S["remember"]:
            ch.append({"t": "ls", "k": "theme", "has": "dark"})
        ch += [{"t": "click", "s": "#toggle"}, {"t": "cls", "s": "body", "c": "dark", "on": False}]
        return page(S["title"], css, body, js, S["lang"]), ch


# ------------------------------------------------------------------ modal
@gen("modal", short=True)
class Modal:
    T = {"ko": "모달 예제", "en": "Modal Example"}
    bases = {"ko": ["버튼을 누르면 열리는 모달 창을 만들어줘", "모달(팝업) 대화상자가 있는 페이지를 만들어줘"],
             "en": ["Create a modal dialog that opens with a button", "Build a page with a popup modal window"]}
    EDITS = {}

    @staticmethod
    def spec(rng, lang):
        S = common_spec(rng, lang, Modal.T)
        S.update(overlay=rng.random() < 0.45, esc=rng.random() < 0.45)
        return S

    @staticmethod
    def key(S):
        return (S["overlay"], S["esc"], S["theme"], S["accent"] != "#3498db")

    @staticmethod
    def feats(S, rng):
        f = []
        if S["overlay"]:
            f.append(("바깥 배경을 클릭해도 닫힘", "close when clicking the backdrop"))
        if S["esc"]:
            f.append(("Esc 키로 닫기", "close with the Escape key"))
        return f

    @staticmethod
    def build(S):
        css = css_base(S) + R(""".overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
}
.overlay.hidden {
  display: none;
}
.box {
  background: @card@;
  padding: 24px;
  border-radius: 12px;
  min-width: 260px;
}
""", **THEMES[S["theme"]])
        body = R("""<h1>@title@</h1>
<button id="open-btn">@open@</button>
<div id="modal" class="overlay hidden">
  <div class="box">
    <p>@msg@</p>
    <button id="close-btn">@close@</button>
  </div>
</div>""", title=S["title"], open=L(S, "열기", "Open"), close=L(S, "닫기", "Close"), msg=L(S, "모달 창입니다.", "This is a modal window."))
        js = """const modal = document.getElementById('modal');

function openModal() {
  modal.classList.remove('hidden');
}

function closeModal() {
  modal.classList.add('hidden');
}

document.getElementById('open-btn').addEventListener('click', openModal);
document.getElementById('close-btn').addEventListener('click', closeModal);
"""
        js += opt(S["overlay"], "modal.addEventListener('click', (e) => {\n  if (e.target === modal) closeModal();\n});\n")
        js += opt(S["esc"], "document.addEventListener('keydown', (e) => {\n  if (e.key === 'Escape') closeModal();\n});\n")
        ch = [{"t": "vis", "s": "#modal", "on": False}, {"t": "click", "s": "#open-btn"}, {"t": "vis", "s": "#modal"},
              {"t": "click", "s": "#close-btn"}, {"t": "vis", "s": "#modal", "on": False}]
        if S["esc"]:
            ch += [{"t": "click", "s": "#open-btn"}, {"t": "key", "k": "Escape"}, {"t": "vis", "s": "#modal", "on": False}]
        if S["overlay"]:
            ch += [{"t": "click", "s": "#open-btn"}, {"t": "click", "s": "#modal"}, {"t": "vis", "s": "#modal", "on": False}]
        return page(S["title"], css, body, js, S["lang"]), ch


# ------------------------------------------------------------------ tabs
TAB_NAMES = {"ko": ["홈", "소개", "서비스", "연락처", "설정"], "en": ["Home", "About", "Services", "Contact", "Settings"]}


@gen("tabs")
class Tabs:
    T = {"ko": "탭 메뉴", "en": "Tabs"}
    bases = {"ko": ["탭 메뉴 UI를 만들어줘", "탭을 클릭하면 내용이 바뀌는 탭 컴포넌트를 만들어줘"],
             "en": ["Build a tabs component", "Create a tabbed interface where clicking a tab switches the content"]}

    @staticmethod
    def spec(rng, lang):
        S = common_spec(rng, lang, Tabs.T)
        S["n"] = rng.choice([2, 4, 5]) if rng.random() < 0.6 else 3
        return S

    @staticmethod
    def key(S):
        return (S["n"], S["theme"], S["accent"])

    @staticmethod
    def feats(S, rng):
        return [(f"탭은 {S['n']}개", f"{S['n']} tabs")] if S["n"] != 3 else []

    @staticmethod
    def build(S):
        names = TAB_NAMES[S["lang"]][:S["n"]]
        css = css_base(S) + R(""".tabs {
  display: flex;
  gap: 4px;
}
.tab {
  background: @card@;
  color: @fg@;
}
.tab.active {
  background: @accent@;
  color: #ffffff;
}
.panel {
  display: none;
  padding: 20px;
}
.panel.active {
  display: block;
}
""", accent=S["accent"], **THEMES[S["theme"]])
        body = '<h1>%s</h1>\n<div class="tabs">\n' % S["title"]
        for i, n in enumerate(names):
            body += '  <button class="tab%s">%s</button>\n' % (" active" if i == 0 else "", n)
        body += '</div>\n<div id="panels">\n'
        for i, n in enumerate(names):
            body += '  <div class="panel%s">%s</div>\n' % (" active" if i == 0 else "", L(S, f"{n} 내용입니다.", f"{n} content."))
        body += "</div>"
        js = """const tabs = document.querySelectorAll('.tab');
const panels = document.querySelectorAll('.panel');

tabs.forEach((tab, index) => {
  tab.addEventListener('click', () => {
    tabs.forEach((t) => t.classList.remove('active'));
    panels.forEach((p) => p.classList.remove('active'));
    tab.classList.add('active');
    panels[index].classList.add('active');
  });
});
"""
        n = S["n"]
        ch = [{"t": "sel", "s": ".tab", "min": n, "max": n}, {"t": "vis", "s": "#panels .panel:nth-child(1)"},
              {"t": "click", "s": ".tab:nth-child(2)"}, {"t": "vis", "s": "#panels .panel:nth-child(2)"},
              {"t": "vis", "s": "#panels .panel:nth-child(1)", "on": False}, {"t": "cls", "s": ".tab:nth-child(2)", "c": "active"},
              {"t": "click", "s": f".tab:nth-child({n})"}, {"t": "vis", "s": f"#panels .panel:nth-child({n})"}]
        return page(S["title"], css, body, js, S["lang"]), ch


# ------------------------------------------------------------------ accordion
QA = {"ko": [("배송은 얼마나 걸리나요?", "보통 2~3일 걸립니다."), ("환불이 가능한가요?", "구매 후 7일 이내에 가능합니다."),
             ("회원 가입은 무료인가요?", "네, 무료입니다."), ("고객센터 운영 시간은?", "평일 9시부터 18시까지입니다."),
             ("결제 수단은 무엇이 있나요?", "카드와 계좌 이체를 지원합니다.")],
      "en": [("How long does shipping take?", "Usually 2 to 3 days."), ("Can I get a refund?", "Yes, within 7 days of purchase."),
             ("Is sign-up free?", "Yes, it is free."), ("When is support available?", "Weekdays from 9 to 6."),
             ("Which payment methods are supported?", "Cards and bank transfer.")]}


@gen("accordion")
class Accordion:
    T = {"ko": "자주 묻는 질문", "en": "FAQ"}
    bases = {"ko": ["아코디언 형태의 FAQ를 만들어줘", "제목을 클릭하면 내용이 펼쳐지는 아코디언 메뉴를 만들어줘"],
             "en": ["Build an FAQ accordion", "Create an accordion where clicking a header expands its content"]}

    @staticmethod
    def spec(rng, lang):
        S = common_spec(rng, lang, Accordion.T)
        S["n"] = rng.choice([2, 4, 5]) if rng.random() < 0.5 else 3
        S["single"] = rng.random() < 0.45
        return S

    @staticmethod
    def key(S):
        return (S["n"], S["single"], S["theme"])

    @staticmethod
    def feats(S, rng):
        f = []
        if S["n"] != 3:
            f.append((f"항목 {S['n']}개", f"{S['n']} items"))
        if S["single"]:
            f.append(("한 번에 하나만 열리게", "only one item open at a time"))
        return f

    @staticmethod
    def build(S):
        css = css_base(S) + R(""".item {
  width: 360px;
  margin-top: 8px;
}
.head {
  width: 100%;
  text-align: left;
}
.content {
  display: none;
  padding: 12px;
  background: @card@;
}
.content.open {
  display: block;
}
""", **THEMES[S["theme"]])
        body = '<h1>%s</h1>\n<div id="accordion">\n' % S["title"]
        for q, a in QA[S["lang"]][:S["n"]]:
            body += '  <div class="item">\n    <button class="head">%s</button>\n    <div class="content">%s</div>\n  </div>\n' % (q, a)
        body += "</div>"
        js = "document.querySelectorAll('.head').forEach((head) => {\n  head.addEventListener('click', () => {\n    const content = head.nextElementSibling;\n"
        if S["single"]:
            js += """    const wasOpen = content.classList.contains('open');
    document.querySelectorAll('.content').forEach((c) => c.classList.remove('open'));
    if (!wasOpen) content.classList.add('open');
"""
        else:
            js += "    content.classList.toggle('open');\n"
        js += "  });\n});\n"
        n = S["n"]
        ch = [{"t": "sel", "s": ".item", "min": n, "max": n}, {"t": "vis", "s": ".item:nth-child(1) .content", "on": False},
              {"t": "click", "s": ".item:nth-child(1) .head"}, {"t": "vis", "s": ".item:nth-child(1) .content"},
              {"t": "click", "s": ".item:nth-child(2) .head"}, {"t": "vis", "s": ".item:nth-child(2) .content"},
              {"t": "vis", "s": ".item:nth-child(1) .content", "on": not S["single"]},
              {"t": "click", "s": ".item:nth-child(2) .head"}, {"t": "vis", "s": ".item:nth-child(2) .content", "on": False}]
        return page(S["title"], css, body, js, S["lang"]), ch


# ------------------------------------------------------------------ form validation
@gen("form")
class Form:
    T = {"ko": "회원 가입", "en": "Sign Up"}
    bases = {"ko": ["입력값을 검증하는 회원 가입 폼을 만들어줘", "유효성 검사가 있는 입력 폼 페이지를 만들어줘"],
             "en": ["Build a sign-up form with validation", "Create a form page that validates its inputs"]}

    @staticmethod
    def spec(rng, lang):
        S = common_spec(rng, lang, Form.T)
        S["password"] = rng.choice([6, 8, 10, 12]) if rng.random() < 0.5 else 0
        S["age"] = rng.choice([1, 14, 18, 19]) if rng.random() < 0.4 else 0
        return S

    @staticmethod
    def key(S):
        return (S["password"], S["age"])

    @staticmethod
    def feats(S, rng):
        f = [("이름과 이메일 입력", "name and email fields")]
        if S["password"]:
            f.append((f"비밀번호는 {S['password']}자 이상", f"password of at least {S['password']} characters"))
        if S["age"]:
            f.append((f"나이는 {S['age']}세 이상 120세 이하", f"age between {S['age']} and 120"))
        return f

    @staticmethod
    def build(S):
        css = css_base(S) + R("""form {
  display: flex;
  flex-direction: column;
  gap: 10px;
  width: 300px;
}
input {
  padding: 10px;
  font-size: 16px;
  border: 1px solid @line@;
  border-radius: 8px;
}
#error {
  color: #e74c3c;
}
#success {
  color: #2ecc71;
}
""", **THEMES[S["theme"]])
        body = R("""<h1>@title@</h1>
<form id="form">
  <input id="name" type="text" placeholder="@n@">
  <input id="email" type="text" placeholder="@e@">
""", title=S["title"], n=L(S, "이름", "Name"), e=L(S, "이메일", "Email"))
        body += opt(S["password"], '  <input id="password" type="password" placeholder="%s">\n' % L(S, "비밀번호", "Password"))
        body += opt(S["age"], '  <input id="age" type="number" placeholder="%s">\n' % L(S, "나이", "Age"))
        body += '  <button type="submit">%s</button>\n</form>\n<p id="error"></p>\n<p id="success"></p>' % L(S, "가입하기", "Submit")
        js = """const form = document.getElementById('form');
const errorEl = document.getElementById('error');
const successEl = document.getElementById('success');

form.addEventListener('submit', (e) => {
  e.preventDefault();
  const errors = [];
  const name = document.getElementById('name').value.trim();
  const email = document.getElementById('email').value.trim();
  if (!name) errors.push('%s');
  if (!/^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$/.test(email)) errors.push('%s');
""" % (L(S, "이름을 입력하세요.", "Name is required."), L(S, "올바른 이메일을 입력하세요.", "Enter a valid email."))
        if S["password"]:
            js += "  const password = document.getElementById('password').value;\n  if (password.length < %d) errors.push('%s');\n" % (
                S["password"], L(S, f"비밀번호는 {S['password']}자 이상이어야 합니다.", f"Password must be at least {S['password']} characters."))
        if S["age"]:
            js += "  const age = Number(document.getElementById('age').value);\n  if (!Number.isInteger(age) || age < %d || age > 120) errors.push('%s');\n" % (
                S["age"], L(S, "나이를 올바르게 입력하세요.", "Enter a valid age."))
        js += "  errorEl.textContent = errors.join(' ');\n  successEl.textContent = errors.length === 0 ? '%s' : '';\n});\n" % L(S, "제출되었습니다!", "Submitted!")
        ok = L(S, "제출되었습니다", "Submitted")
        ch = [{"t": "click", "s": "#form button"}, {"t": "nonempty", "s": "#error"}, {"t": "eq", "s": "#success", "v": ""},
              {"t": "input", "s": "#name", "v": "Kim"}, {"t": "input", "s": "#email", "v": "bad-email"},
              {"t": "click", "s": "#form button"}, {"t": "nonempty", "s": "#error"},
              {"t": "input", "s": "#email", "v": "kim@test.com"}]
        if S["password"]:
            ch += [{"t": "input", "s": "#password", "v": "a" * (S["password"] - 1)}]
            if S["age"]:
                ch += [{"t": "input", "s": "#age", "v": "30"}]
            ch += [{"t": "click", "s": "#form button"}, {"t": "nonempty", "s": "#error"}, {"t": "input", "s": "#password", "v": "a" * S["password"]}]
        if S["age"]:
            ch += [{"t": "input", "s": "#age", "v": str(S["age"] - 1)}, {"t": "click", "s": "#form button"}, {"t": "nonempty", "s": "#error"},
                   {"t": "input", "s": "#age", "v": str(S["age"])}]
        ch += [{"t": "click", "s": "#form button"}, {"t": "eq", "s": "#error", "v": ""}, {"t": "text", "s": "#success", "has": ok}]
        return page(S["title"], css, body, js, S["lang"]), ch


# ------------------------------------------------------------------ clock
@gen("clock", short=True)
class Clock:
    T = {"ko": "디지털 시계", "en": "Digital Clock"}
    bases = {"ko": ["현재 시간을 보여주는 디지털 시계를 만들어줘", "1초마다 갱신되는 디지털 시계 페이지를 만들어줘"],
             "en": ["Build a digital clock that shows the current time", "Create a digital clock page that updates every second"]}
    EDITS = {}

    @staticmethod
    def spec(rng, lang):
        S = common_spec(rng, lang, Clock.T)
        S.update(h12=rng.random() < 0.4, date=rng.random() < 0.4, sec=rng.random() >= 0.3)
        return S

    @staticmethod
    def key(S):
        return (S["h12"], S["date"], S["sec"], S["theme"])

    @staticmethod
    def feats(S, rng):
        f = []
        if S["h12"]:
            f.append(("12시간제(AM/PM) 표시", "12-hour format with AM/PM"))
        if S["date"]:
            f.append(("날짜도 함께 표시", "also show the date"))
        if not S["sec"]:
            f.append(("초는 표시하지 않기", "do not show seconds"))
        return f

    @staticmethod
    def build(S):
        css = css_base(S) + R("#clock {\n  font-size: 72px;\n  font-weight: bold;\n  color: @accent@;\n}\n", **S)
        body = '<h1>%s</h1>\n<div id="clock"></div>' % S["title"] + opt(S["date"], '\n<div id="date"></div>')
        js = "const clockEl = document.getElementById('clock');\n" + opt(S["date"], "const dateEl = document.getElementById('date');\n")
        js += "\nfunction pad(n) {\n  return String(n).padStart(2, '0');\n}\n\nfunction update() {\n  const now = new Date();\n"
        js += ("  let h = now.getHours();\n" if S["h12"] else "  const h = now.getHours();\n") + "  const m = now.getMinutes();\n"
        js += opt(S["sec"], "  const s = now.getSeconds();\n")
        js += opt(S["h12"], "  const ampm = h >= 12 ? 'PM' : 'AM';\n  h = h % 12 || 12;\n")
        js += "  clockEl.textContent = pad(h) + ':' + pad(m)" + opt(S["sec"], " + ':' + pad(s)") + opt(S["h12"], " + ' ' + ampm") + ";\n"
        js += opt(S["date"], "  dateEl.textContent = now.getFullYear() + '-' + pad(now.getMonth() + 1) + '-' + pad(now.getDate());\n")
        js += "}\n\nupdate();\nsetInterval(update, 1000);\n"
        ch = [{"t": "text", "s": "#clock", "has": ":"}, {"t": "tick", "n": 130}, {"t": "text", "s": "#clock", "has": ":"}]
        if S["date"]:
            ch.append({"t": "text", "s": "#date", "has": "-"})
        if S["h12"]:
            ch.append({"t": "text", "s": "#clock", "has": "M"})
        return page(S["title"], css, body, js, S["lang"]), ch


# ------------------------------------------------------------------ stopwatch
@gen("stopwatch")
class Stopwatch:
    T = {"ko": "스톱워치", "en": "Stopwatch"}
    bases = {"ko": ["시작, 정지, 초기화 버튼이 있는 스톱워치를 만들어줘", "스톱워치 앱을 만들어줘"],
             "en": ["Build a stopwatch with start, stop and reset buttons", "Create a stopwatch app"]}

    @staticmethod
    def spec(rng, lang):
        S = common_spec(rng, lang, Stopwatch.T)
        S["lap"] = rng.random() < 0.45
        return S

    @staticmethod
    def key(S):
        return (S["lap"], S["theme"], S["accent"])

    @staticmethod
    def feats(S, rng):
        return [("랩 타임 기록 기능", "a lap button that records lap times")] if S["lap"] else []

    @staticmethod
    def build(S):
        css = css_base(S) + "#display {\n  font-size: 64px;\n  margin: 20px;\n}\n.row {\n  display: flex;\n  gap: 10px;\n}\n"
        body = R("""<h1>@title@</h1>
<div id="display">0.0</div>
<div class="row">
  <button id="start">@a@</button>
  <button id="stop">@b@</button>
  <button id="reset">@c@</button>
""", title=S["title"], a=L(S, "시작", "Start"), b=L(S, "정지", "Stop"), c=L(S, "초기화", "Reset"))
        body += opt(S["lap"], '  <button id="lap">%s</button>\n' % L(S, "랩", "Lap")) + "</div>" + opt(S["lap"], '\n<ul id="laps"></ul>')
        js = """const display = document.getElementById('display');
let tenths = 0;
let timer = null;

function render() {
  display.textContent = (tenths / 10).toFixed(1);
}

document.getElementById('start').addEventListener('click', () => {
  if (timer) return;
  timer = setInterval(() => {
    tenths++;
    render();
  }, 100);
});

document.getElementById('stop').addEventListener('click', () => {
  clearInterval(timer);
  timer = null;
});

document.getElementById('reset').addEventListener('click', () => {
  clearInterval(timer);
  timer = null;
  tenths = 0;
  render();
"""
        js += opt(S["lap"], "  document.getElementById('laps').innerHTML = '';\n") + "});\n"
        js += opt(S["lap"], """
document.getElementById('lap').addEventListener('click', () => {
  const li = document.createElement('li');
  li.textContent = display.textContent;
  document.getElementById('laps').appendChild(li);
});
""")
        ch = [{"t": "click", "s": "#start"}, {"t": "click", "s": "#start"}, {"t": "tick", "n": 125}, {"t": "num", "s": "#display", "v": 2}]
        if S["lap"]:
            ch += [{"t": "click", "s": "#lap"}, {"t": "sel", "s": "#laps li", "min": 1, "max": 1}]
        ch += [{"t": "click", "s": "#stop"}, {"t": "tick", "n": 60}, {"t": "num", "s": "#display", "v": 2},
               {"t": "click", "s": "#reset"}, {"t": "num", "s": "#display", "v": 0}]
        return page(S["title"], css, body, js, S["lang"]), ch


# ------------------------------------------------------------------ countdown
@gen("countdown", short=True)
class Countdown:
    T = {"ko": "카운트다운 타이머", "en": "Countdown Timer"}
    bases = {"ko": ["카운트다운 타이머를 만들어줘", "시작 버튼을 누르면 숫자가 줄어드는 타이머를 만들어줘"],
             "en": ["Build a countdown timer", "Create a timer that counts down when I press start"]}
    EDITS = {"secs": ([5, 20, 30, 60], "시작 시간을 {v}초로 바꿔줘", "change the duration to {v} seconds")}

    @staticmethod
    def spec(rng, lang):
        S = common_spec(rng, lang, Countdown.T)
        S["secs"] = rng.choice([5, 20, 30, 60]) if rng.random() < 0.6 else 10
        S["reset"] = rng.random() < 0.4
        return S

    @staticmethod
    def key(S):
        return (S["secs"], S["reset"], S["theme"])

    @staticmethod
    def feats(S, rng):
        f = []
        if S["secs"] != 10:
            f.append((f"{S['secs']}초부터 시작", f"start from {S['secs']} seconds"))
        if S["reset"]:
            f.append(("초기화 버튼 포함", "include a reset button"))
        return f

    @staticmethod
    def build(S):
        done = L(S, "시간 종료!", "Time is up!")
        css = css_base(S) + "#time {\n  font-size: 80px;\n  margin: 20px;\n}\n.row {\n  display: flex;\n  gap: 10px;\n}\n"
        body = R('<h1>@title@</h1>\n<div id="time">@secs@</div>\n<div class="row">\n  <button id="start">@a@</button>\n', a=L(S, "시작", "Start"), **S)
        body += opt(S["reset"], '  <button id="reset">%s</button>\n' % L(S, "초기화", "Reset")) + '</div>\n<p id="msg"></p>'
        js = R("""const timeEl = document.getElementById('time');
const msgEl = document.getElementById('msg');
let remaining = @secs@;
let timer = null;

document.getElementById('start').addEventListener('click', () => {
  if (timer || remaining <= 0) return;
  timer = setInterval(() => {
    remaining--;
    timeEl.textContent = remaining;
    if (remaining <= 0) {
      clearInterval(timer);
      timer = null;
      msgEl.textContent = '@done@';
    }
  }, 1000);
});
""", done=done, **S)
        js += opt(S["reset"], R("""
document.getElementById('reset').addEventListener('click', () => {
  clearInterval(timer);
  timer = null;
  remaining = @secs@;
  timeEl.textContent = remaining;
  msgEl.textContent = '';
});
""", **S))
        n = S["secs"]
        ch = [{"t": "num", "s": "#time", "v": n}, {"t": "click", "s": "#start"}, {"t": "tick", "n": 63}, {"t": "num", "s": "#time", "v": n - 1},
              {"t": "tick", "n": 63 * n}, {"t": "num", "s": "#time", "v": 0}, {"t": "text", "s": "#msg", "has": done}]
        if S["reset"]:
            ch += [{"t": "click", "s": "#reset"}, {"t": "num", "s": "#time", "v": n}, {"t": "eq", "s": "#msg", "v": ""}]
        return page(S["title"], css, body, js, S["lang"]), ch


# ------------------------------------------------------------------ random color
@gen("randomcolor", short=True)
class RandomColor:
    T = {"ko": "랜덤 색상", "en": "Random Color"}
    bases = {"ko": ["버튼을 누르면 배경색이 무작위로 바뀌는 페이지를 만들어줘", "랜덤 배경색 생성기를 만들어줘"],
             "en": ["Create a page whose background changes to a random color when a button is clicked", "Build a random background color generator"]}
    EDITS = {}

    @staticmethod
    def spec(rng, lang):
        S = common_spec(rng, lang, RandomColor.T, p_theme=0)
        S["rgb"] = rng.random() < 0.4
        S["auto"] = rng.choice([1, 2, 3]) if rng.random() < 0.3 else 0
        return S

    @staticmethod
    def key(S):
        return (S["rgb"], S["auto"], S["accent"] != "#3498db")

    @staticmethod
    def feats(S, rng):
        f = [("색상 코드도 화면에 표시", "show the color code on screen")]
        if S["rgb"]:
            f.append(("rgb(r, g, b) 형식 사용", "use rgb(r, g, b) format"))
        if S["auto"]:
            f.append((f"{S['auto']}초마다 자동으로도 변경", f"also change automatically every {S['auto']} seconds"))
        return f

    @staticmethod
    def build(S):
        css = css_base(S) + "#code {\n  font-size: 32px;\n  margin: 20px;\n}\n"
        body = '<h1>%s</h1>\n<div id="code">-</div>\n<button id="btn">%s</button>' % (S["title"], L(S, "색 바꾸기", "Change color"))
        if S["rgb"]:
            js = """function randomColor() {
  const r = Math.floor(Math.random() * 256);
  const g = Math.floor(Math.random() * 256);
  const b = Math.floor(Math.random() * 256);
  return 'rgb(' + r + ', ' + g + ', ' + b + ')';
}
"""
        else:
            js = "function randomColor() {\n  return '#' + Math.floor(Math.random() * 16777216).toString(16).padStart(6, '0');\n}\n"
        js += """
function changeColor() {
  const color = randomColor();
  document.body.style.background = color;
  document.getElementById('code').textContent = color;
}

document.getElementById('btn').addEventListener('click', changeColor);
"""
        js += opt(S["auto"], "setInterval(changeColor, %d);\n" % (S["auto"] * 1000))
        mark = "rgb(" if S["rgb"] else "#"
        ch = [{"t": "click", "s": "#btn"}, {"t": "text", "s": "#code", "has": mark}]
        if S["auto"]:
            ch = [{"t": "tick", "n": 63 * S["auto"]}, {"t": "text", "s": "#code", "has": mark}] + ch
        else:
            ch = [{"t": "eq", "s": "#code", "v": "-"}] + ch
        return page(S["title"], css, body, js, S["lang"]), ch


# ------------------------------------------------------------------ calculator
@gen("calculator")
class Calculator:
    T = {"ko": "계산기", "en": "Calculator"}
    bases = {"ko": ["사칙연산 계산기를 만들어줘", "버튼을 눌러 계산하는 계산기 앱을 만들어줘"],
             "en": ["Build a basic four-function calculator", "Create a calculator app with clickable buttons"]}

    @staticmethod
    def spec(rng, lang):
        S = common_spec(rng, lang, Calculator.T)
        S["percent"] = rng.random() < 0.35
        S["sign"] = rng.random() < 0.3
        return S

    @staticmethod
    def key(S):
        return (S["percent"], S["sign"], S["theme"])

    @staticmethod
    def feats(S, rng):
        f = []
        if S["percent"]:
            f.append(("퍼센트(%) 버튼 포함", "include a percent (%) button"))
        if S["sign"]:
            f.append(("부호 전환(±) 버튼 포함", "include a sign toggle (±) button"))
        return f

    @staticmethod
    def build(S):
        css = css_base(S) + R("""#display {
  width: 260px;
  padding: 16px;
  text-align: right;
  font-size: 32px;
  background: @card@;
  border-radius: 8px;
  box-sizing: border-box;
}
.keys {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 8px;
  width: 260px;
  margin-top: 12px;
}
""", **THEMES[S["theme"]])
        keys = ["7", "8", "9", "/", "4", "5", "6", "*", "1", "2", "3", "-", "0", ".", "=", "+", "C"]
        if S["percent"]:
            keys.append("%")
        if S["sign"]:
            keys.append("±")
        body = '<h1>%s</h1>\n<div id="display">0</div>\n<div class="keys">\n' % S["title"]
        for k in keys:
            body += '  <button data-k="%s">%s</button>\n' % (k, k)
        body += "</div>"
        js = """const display = document.getElementById('display');
let current = '0';
let previous = null;
let operator = null;
let fresh = true;

function calculate(a, b, op) {
  if (op === '+') return a + b;
  if (op === '-') return a - b;
  if (op === '*') return a * b;
  if (op === '/') return b === 0 ? 0 : a / b;
  return b;
}

function press(key) {
  if (/[0-9.]/.test(key)) {
    if (fresh) {
      current = key === '.' ? '0.' : key;
      fresh = false;
    } else if (key !== '.' || !current.includes('.')) {
      current += key;
    }
  } else if (key === 'C') {
    current = '0';
    previous = null;
    operator = null;
    fresh = true;
"""
        js += opt(S["percent"], "  } else if (key === '%') {\n    current = String(parseFloat(current) / 100);\n    fresh = true;\n")
        js += opt(S["sign"], "  } else if (key === '±') {\n    current = String(-parseFloat(current));\n")
        js += """  } else if (key === '=') {
    if (operator !== null) {
      current = String(calculate(previous, parseFloat(current), operator));
      operator = null;
      previous = null;
      fresh = true;
    }
  } else {
    if (operator !== null && !fresh) {
      current = String(calculate(previous, parseFloat(current), operator));
    }
    previous = parseFloat(current);
    operator = key;
    fresh = true;
  }
  display.textContent = current;
}

document.querySelectorAll('.keys button').forEach((btn) => {
  btn.addEventListener('click', () => press(btn.dataset.k));
});
"""
        def k(x):
            return {"t": "click", "s": 'button[data-k="%s"]' % x}
        ch = [k("7"), k("+"), k("5"), k("="), {"t": "num", "s": "#display", "v": 12}, k("C"), {"t": "num", "s": "#display", "v": 0},
              k("9"), k("*"), k("3"), k("-"), k("2"), k("="), {"t": "num", "s": "#display", "v": 25},
              k("C"), k("1"), k("."), k("5"), k("/"), k("3"), k("="), {"t": "num", "s": "#display", "v": 0.5}]
        if S["percent"]:
            ch += [k("C"), k("5"), k("0"), k("%"), {"t": "num", "s": "#display", "v": 0.5}]
        if S["sign"]:
            ch += [k("C"), k("8"), k("±"), {"t": "num", "s": "#display", "v": -8}]
        return page(S["title"], css, body, js, S["lang"]), ch


# ------------------------------------------------------------------ card grid (CSS 레이아웃)
@gen("cardgrid", short=True)
class CardGrid:
    T = {"ko": "카드 목록", "en": "Card Grid"}
    bases = {"ko": ["CSS Grid로 반응형 카드 레이아웃을 만들어줘", "카드가 격자로 배치되는 반응형 페이지를 만들어줘"],
             "en": ["Build a responsive card layout with CSS Grid", "Create a responsive page with cards arranged in a grid"]}
    EDITS = {"cols": ([2, 4, 5], "열 개수를 {v}개로 바꿔줘", "change the number of columns to {v}"),
             "gap": ([8, 24, 32], "카드 간격을 {v}px로 바꿔줘", "change the gap to {v}px")}

    @staticmethod
    def spec(rng, lang):
        S = common_spec(rng, lang, CardGrid.T)
        S["n"] = rng.choice([3, 4, 8, 9]) if rng.random() < 0.6 else 6
        S["cols"] = rng.choice([2, 4, 5]) if rng.random() < 0.5 else 3
        S["gap"] = rng.choice([8, 24, 32]) if rng.random() < 0.35 else 16
        S["hover"] = rng.random() < 0.45
        return S

    @staticmethod
    def key(S):
        return (S["n"], S["cols"], S["hover"])

    @staticmethod
    def feats(S, rng):
        f = []
        if S["n"] != 6:
            f.append((f"카드 {S['n']}장", f"{S['n']} cards"))
        if S["cols"] != 3:
            f.append((f"데스크톱에서 {S['cols']}열", f"{S['cols']} columns on desktop"))
        if S["gap"] != 16:
            f.append((f"카드 간격 {S['gap']}px", f"{S['gap']}px gap"))
        if S["hover"]:
            f.append(("마우스를 올리면 카드가 떠오르는 효과", "cards lift on hover"))
        return f

    @staticmethod
    def build(S):
        css = css_base(S, center=False) + R("""h1 {
  text-align: center;
}
.grid {
  display: grid;
  grid-template-columns: repeat(@cols@, 1fr);
  gap: @gap@px;
  max-width: 1000px;
  margin: 0 auto;
  padding: 16px;
}
.card {
  background: @card@;
  border-radius: 12px;
  padding: 20px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
  border-top: 4px solid @accent@;
""", cols=S["cols"], gap=S["gap"], accent=S["accent"], **THEMES[S["theme"]])
        css += opt(S["hover"], "  transition: transform 0.2s;\n}\n.card:hover {\n  transform: translateY(-6px);\n}\n", "}\n")
        css += "@media (max-width: 600px) {\n  .grid {\n    grid-template-columns: 1fr;\n  }\n}\n"
        body = '<h1>%s</h1>\n<div class="grid">\n' % S["title"]
        for i in range(1, S["n"] + 1):
            body += '  <div class="card">\n    <h3>%s</h3>\n    <p>%s</p>\n  </div>\n' % (
                L(S, f"카드 {i}", f"Card {i}"), L(S, "카드 설명이 들어갑니다.", "Card description goes here."))
        body += "</div>"
        ch = [{"t": "sel", "s": ".card", "min": S["n"], "max": S["n"]}, {"t": "style", "s": ".grid", "p": "display", "v": "grid"},
              {"t": "style", "s": ".grid", "p": "columnGap", "v": f"{S['gap']}px"}, {"t": "src", "has": f"repeat({S['cols']}, 1fr)"},
              {"t": "src", "has": "@media"}]
        return page(S["title"], css, body, "", S["lang"]), ch


# ------------------------------------------------------------------ landing page
BRANDS = ["Nova", "Pixel", "Orbit", "Lumen", "Mint", "Atlas", "Coda", "Bloom"]
MENU = {"ko": ["홈", "기능", "가격", "블로그", "문의"], "en": ["Home", "Features", "Pricing", "Blog", "Contact"]}


@gen("landing")
class Landing:
    T = {"ko": "랜딩 페이지", "en": "Landing Page"}
    bases = {"ko": ["내비게이션 바와 히어로 영역이 있는 반응형 랜딩 페이지를 만들어줘", "제품 소개용 반응형 웹사이트 첫 화면을 만들어줘"],
             "en": ["Build a responsive landing page with a navbar and a hero section", "Create a responsive product landing page"]}

    @staticmethod
    def spec(rng, lang):
        S = common_spec(rng, lang, Landing.T, p_title=0)
        S["brand"] = rng.choice(BRANDS)
        S["n"] = rng.choice([3, 5]) if rng.random() < 0.5 else 4
        S.update(burger=rng.random() < 0.5, features=rng.random() < 0.5, footer=rng.random() < 0.4)
        return S

    @staticmethod
    def key(S):
        return (S["n"], S["burger"], S["features"], S["footer"])

    @staticmethod
    def feats(S, rng):
        f = [(f"브랜드 이름은 {S['brand']}", f"brand name {S['brand']}")]
        if S["n"] != 4:
            f.append((f"메뉴 {S['n']}개", f"{S['n']} menu links"))
        if S["burger"]:
            f.append(("모바일에서는 햄버거 버튼으로 메뉴 열기", "a hamburger button toggles the menu on mobile"))
        if S["features"]:
            f.append(("기능 소개 카드 3개 섹션", "a features section with 3 cards"))
        if S["footer"]:
            f.append(("푸터 포함", "include a footer"))
        return f

    @staticmethod
    def build(S):
        T = THEMES[S["theme"]]
        css = css_base(S, center=False) + R("""nav {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 24px;
  background: @card@;
}
.brand {
  font-size: 22px;
  font-weight: bold;
  color: @accent@;
}
#menu {
  display: flex;
  gap: 20px;
  list-style: none;
  margin: 0;
  padding: 0;
}
#menu a {
  color: @fg@;
  text-decoration: none;
}
.hero {
  text-align: center;
  padding: 100px 20px;
}
.hero h1 {
  font-size: 48px;
  margin: 0 0 16px;
}
""", accent=S["accent"], **T)
        css += opt(S["burger"], "#menu-btn {\n  display: none;\n}\n")
        css += opt(S["features"], R(""".features {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 20px;
  padding: 40px 24px;
}
.feature {
  background: @card@;
  padding: 24px;
  border-radius: 12px;
}
""", **T))
        css += opt(S["footer"], R("footer {\n  text-align: center;\n  padding: 24px;\n  border-top: 1px solid @line@;\n}\n", **T))
        css += "@media (max-width: 700px) {\n  .hero h1 {\n    font-size: 32px;\n  }\n"
        css += opt(S["burger"], "  #menu-btn {\n    display: block;\n  }\n  #menu {\n    display: none;\n    flex-direction: column;\n  }\n  #menu.open {\n    display: flex;\n  }\n")
        css += opt(S["features"], "  .features {\n    grid-template-columns: 1fr;\n  }\n") + "}\n"
        body = '<nav>\n  <div class="brand">%s</div>\n' % S["brand"]
        body += opt(S["burger"], '  <button id="menu-btn">☰</button>\n') + '  <ul id="menu">\n'
        for m in MENU[S["lang"]][:S["n"]]:
            body += '    <li><a href="#">%s</a></li>\n' % m
        body += "  </ul>\n</nav>\n"
        body += R('<section class="hero">\n  <h1>@h@</h1>\n  <p>@p@</p>\n  <button id="cta">@c@</button>\n</section>\n',
                  h=L(S, f"{S['brand']}와 함께 시작하세요", f"Get started with {S['brand']}"),
                  p=L(S, "더 빠르고 간편한 방법을 만나 보세요.", "A faster and simpler way to work."), c=L(S, "시작하기", "Get Started"))
        if S["features"]:
            body += '<section class="features">\n'
            for a, b in zip(L(S, ["빠른 속도", "쉬운 사용", "안전한 보안"], ["Fast", "Simple", "Secure"]),
                            L(S, ["기다림 없이 바로 사용합니다.", "누구나 쉽게 쓸 수 있습니다.", "데이터를 안전하게 지킵니다."],
                              ["No waiting around.", "Anyone can use it.", "Your data stays safe."])):
                body += '  <div class="feature">\n    <h3>%s</h3>\n    <p>%s</p>\n  </div>\n' % (a, b)
            body += "</section>\n"
        body += opt(S["footer"], "<footer>© 2025 %s</footer>\n" % S["brand"])
        js = opt(S["burger"], "document.getElementById('menu-btn').addEventListener('click', () => {\n  document.getElementById('menu').classList.toggle('open');\n});\n")
        ch = [{"t": "sel", "s": "#menu a", "min": S["n"], "max": S["n"]}, {"t": "text", "s": ".brand", "has": S["brand"]},
              {"t": "sel", "s": ".hero h1"}, {"t": "sel", "s": "#cta"}, {"t": "src", "has": "@media"}]
        if S["burger"]:
            ch += [{"t": "click", "s": "#menu-btn"}, {"t": "cls", "s": "#menu", "c": "open"}, {"t": "click", "s": "#menu-btn"}, {"t": "cls", "s": "#menu", "c": "open", "on": False}]
        if S["features"]:
            ch.append({"t": "sel", "s": ".feature", "min": 3, "max": 3})
        if S["footer"]:
            ch.append({"t": "text", "s": "footer", "has": S["brand"]})
        return page(S["brand"], css, body, js, S["lang"]), ch


# ------------------------------------------------------------------ fetch + async
APIS = [("https://jsonplaceholder.typicode.com/users", "name"), ("https://jsonplaceholder.typicode.com/posts", "title"),
        ("https://jsonplaceholder.typicode.com/todos", "title"), ("https://api.example.com/items", "name")]


@gen("fetchlist")
class FetchList:
    T = {"ko": "데이터 목록", "en": "Data List"}
    bases = {"ko": ["API에서 데이터를 받아와 목록으로 보여주는 페이지를 만들어줘", "fetch와 async/await로 데이터를 불러와 화면에 표시해줘"],
             "en": ["Create a page that fetches data from an API and renders it as a list", "Load data with fetch and async/await and display it"]}

    @staticmethod
    def spec(rng, lang):
        S = common_spec(rng, lang, FetchList.T)
        S["url"], S["field"] = rng.choice(APIS)
        S["limit"] = rng.choice([3, 5, 10]) if rng.random() < 0.4 else 0
        S["retry"] = rng.random() < 0.45
        return S

    @staticmethod
    def key(S):
        return (S["field"], S["limit"], S["retry"])

    @staticmethod
    def feats(S, rng):
        f = [(f"주소는 {S['url']}", f"URL {S['url']}"), (f"각 항목의 {S['field']} 필드를 표시", f"show the {S['field']} field of each item"),
             ("로딩 중 표시와 오류 처리 포함", "handle loading and errors")]
        if S["limit"]:
            f.append((f"처음 {S['limit']}개만 표시", f"only show the first {S['limit']} items"))
        if S["retry"]:
            f.append(("다시 시도 버튼", "a retry button"))
        return f

    @staticmethod
    def build(S):
        css = css_base(S) + R("li {\n  padding: 8px 12px;\n  margin-top: 6px;\n  background: @card@;\n  border-radius: 8px;\n}\nul {\n  list-style: none;\n  padding: 0;\n  width: 360px;\n}\n", **THEMES[S["theme"]])
        body = '<h1>%s</h1>\n<p id="status"></p>\n' % S["title"] + opt(S["retry"], '<button id="retry">%s</button>\n' % L(S, "다시 시도", "Retry")) + '<ul id="list"></ul>'
        js = R("""const list = document.getElementById('list');
const statusEl = document.getElementById('status');

async function load() {
  statusEl.textContent = '@loading@';
  list.innerHTML = '';
  try {
    const res = await fetch('@url@');
    if (!res.ok) throw new Error('HTTP ' + res.status);
    const data = await res.json();
    data@slice@.forEach((item) => {
      const li = document.createElement('li');
      li.textContent = item.@field@;
      list.appendChild(li);
    });
    statusEl.textContent = '';
  } catch (err) {
    statusEl.textContent = '@err@' + err.message;
  }
}

""", loading=L(S, "불러오는 중...", "Loading..."), err=L(S, "오류가 발생했습니다: ", "Something went wrong: "),
               slice=opt(S["limit"], ".slice(0, %d)" % S["limit"]), url=S["url"], field=S["field"])
        js += opt(S["retry"], "document.getElementById('retry').addEventListener('click', load);\n") + "load();\n"
        n = min(5, S["limit"] or 5)
        ch = [{"t": "sel", "s": "#list li", "min": n, "max": n}, {"t": "eq", "s": "#status", "v": ""},
              {"t": "text", "s": "#list li", "has": "Item 1" if S["field"] == "name" else "Title 1"}]
        if S["retry"]:
            ch += [{"t": "fetchfail"}, {"t": "click", "s": "#retry"}, {"t": "text", "s": "#status", "has": "Network error"}, {"t": "sel", "s": "#list li", "min": 0, "max": 0}]
        return page(S["title"], css, body, js, S["lang"]), ch


# ------------------------------------------------------------------ search filter
POOLS = {"ko": {"과일": ["사과", "바나나", "포도", "딸기", "수박", "복숭아", "오렌지", "키위"],
                "도시": ["서울", "부산", "대구", "인천", "광주", "대전", "울산", "제주"],
                "동물": ["강아지", "고양이", "토끼", "호랑이", "코끼리", "기린", "펭귄", "여우"]},
         "en": {"fruits": ["Apple", "Banana", "Grape", "Strawberry", "Watermelon", "Peach", "Orange", "Kiwi"],
                "cities": ["Seoul", "Tokyo", "Paris", "London", "Berlin", "Madrid", "Rome", "Cairo"],
                "languages": ["JavaScript", "Python", "Rust", "Kotlin", "Swift", "Ruby", "Haskell", "Go"]}}


@gen("searchfilter")
class SearchFilter:
    T = {"ko": "검색 필터", "en": "Search Filter"}
    bases = {"ko": ["입력한 글자로 목록을 실시간으로 걸러 주는 검색 필터를 만들어줘", "검색창에 입력하면 목록이 필터링되는 페이지를 만들어줘"],
             "en": ["Build a live search filter for a list", "Create a page where typing in a search box filters a list"]}

    @staticmethod
    def spec(rng, lang):
        S = common_spec(rng, lang, SearchFilter.T)
        S["pool"] = rng.choice(list(POOLS[lang]))
        S["empty"] = rng.random() < 0.5
        S["cnt"] = rng.random() < 0.35
        return S

    @staticmethod
    def key(S):
        return (S["pool"], S["empty"], S["cnt"])

    @staticmethod
    def feats(S, rng):
        f = [(f"목록은 {S['pool']} 이름 8개", f"the list has 8 {S['pool']}")]
        if S["empty"]:
            f.append(("결과가 없으면 안내 문구 표시", "show a message when nothing matches"))
        if S["cnt"]:
            f.append(("검색된 개수 표시", "show the number of matches"))
        return f

    @staticmethod
    def build(S):
        items = POOLS[S["lang"]][S["pool"]]
        css = css_base(S) + R("input {\n  padding: 10px;\n  font-size: 16px;\n  width: 280px;\n  border: 1px solid @line@;\n  border-radius: 8px;\n}\nul {\n  list-style: none;\n  padding: 0;\n  width: 300px;\n}\nli {\n  padding: 8px;\n  border-bottom: 1px solid @line@;\n}\n", **THEMES[S["theme"]])
        body = '<h1>%s</h1>\n<input id="search" type="text" placeholder="%s">\n' % (S["title"], L(S, "검색어 입력", "Search..."))
        body += opt(S["cnt"], '<p id="count"></p>\n') + '<ul id="list"></ul>'
        body += opt(S["empty"], '\n<p id="empty">%s</p>' % L(S, "검색 결과가 없습니다.", "No results found."))
        js = "const items = [" + ", ".join("'%s'" % x for x in items) + "];\n"
        js += """const list = document.getElementById('list');
const search = document.getElementById('search');

function render(keyword) {
  const matched = items.filter((item) => item.toLowerCase().includes(keyword.toLowerCase()));
  list.innerHTML = '';
  matched.forEach((item) => {
    const li = document.createElement('li');
    li.textContent = item;
    list.appendChild(li);
  });
"""
        js += opt(S["cnt"], "  document.getElementById('count').textContent = matched.length + '%s';\n" % L(S, "개", " found"))
        js += opt(S["empty"], "  document.getElementById('empty').style.display = matched.length === 0 ? 'block' : 'none';\n")
        js += "}\n\nsearch.addEventListener('input', () => render(search.value));\nrender('');\n"
        one = items[3]
        ch = [{"t": "sel", "s": "#list li", "min": 8, "max": 8}, {"t": "input", "s": "#search", "v": one.lower()},
              {"t": "sel", "s": "#list li", "min": 1, "max": 1}, {"t": "text", "s": "#list", "has": one}]
        if S["cnt"]:
            ch.append({"t": "num", "s": "#count", "v": 1})
        if S["empty"]:
            ch.append({"t": "vis", "s": "#empty", "on": False})
        ch += [{"t": "input", "s": "#search", "v": "zzzz"}, {"t": "sel", "s": "#list li", "min": 0, "max": 0}]
        if S["empty"]:
            ch.append({"t": "vis", "s": "#empty"})
        return page(S["title"], css, body, js, S["lang"]), ch


# ------------------------------------------------------------------ unit converter
CONV = {"c2f": ("value * 9 / 5 + 32", "°F", ("섭씨를 화씨로", "Celsius to Fahrenheit"), 212.0),
        "f2c": ("(value - 32) * 5 / 9", "°C", ("화씨를 섭씨로", "Fahrenheit to Celsius"), 37.777778),
        "km2mi": ("value * 0.621371", "mi", ("킬로미터를 마일로", "kilometers to miles"), 62.1371),
        "kg2lb": ("value * 2.20462", "lb", ("킬로그램을 파운드로", "kilograms to pounds"), 220.462),
        "cm2in": ("value / 2.54", "in", ("센티미터를 인치로", "centimeters to inches"), 39.370079)}


@gen("converter", short=True)
class Converter:
    T = {"ko": "단위 변환기", "en": "Unit Converter"}
    bases = {"ko": ["단위 변환기를 만들어줘", "숫자를 입력하면 바로 변환 결과가 나오는 변환기 페이지를 만들어줘"],
             "en": ["Build a unit converter", "Create a converter page that updates the result as I type"]}
    EDITS = {"dec": ([0, 1, 3], "결과를 소수점 {v}자리로 표시하게 바꿔줘", "show the result with {v} decimal places")}

    @staticmethod
    def spec(rng, lang):
        S = common_spec(rng, lang, Converter.T)
        S["kind"] = rng.choice(list(CONV))
        S["dec"] = rng.choice([0, 1, 3]) if rng.random() < 0.35 else 2
        return S

    @staticmethod
    def key(S):
        return (S["kind"], S["dec"])

    @staticmethod
    def feats(S, rng):
        ko, en = CONV[S["kind"]][2]
        f = [(f"{ko} 변환", f"convert {en}")]
        if S["dec"] != 2:
            f.append((f"소수점 {S['dec']}자리까지 표시", f"{S['dec']} decimal places"))
        return f

    @staticmethod
    def build(S):
        expr, unit, _, v100 = CONV[S["kind"]]
        css = css_base(S) + R("input {\n  padding: 10px;\n  font-size: 20px;\n  width: 200px;\n  border: 1px solid @line@;\n  border-radius: 8px;\n}\n#result {\n  font-size: 40px;\n  margin: 20px;\n}\n", **THEMES[S["theme"]])
        body = '<h1>%s</h1>\n<input id="input" type="number" placeholder="%s">\n<div id="result">-</div>' % (S["title"], L(S, "값 입력", "Enter a value"))
        js = R("""const input = document.getElementById('input');
const result = document.getElementById('result');

input.addEventListener('input', () => {
  const value = parseFloat(input.value);
  if (Number.isNaN(value)) {
    result.textContent = '-';
    return;
  }
  const converted = @expr@;
  result.textContent = converted.toFixed(@dec@) + ' @unit@';
});
""", expr=expr, unit=unit, dec=S["dec"])
        ch = [{"t": "eq", "s": "#result", "v": "-"}, {"t": "input", "s": "#input", "v": "100"},
              {"t": "num", "s": "#result", "v": round(v100, S["dec"])}, {"t": "text", "s": "#result", "has": unit},
              {"t": "input", "s": "#input", "v": ""}, {"t": "eq", "s": "#result", "v": "-"}]
        return page(S["title"], css, body, js, S["lang"]), ch


# ------------------------------------------------------------------ number guessing game
@gen("guess")
class Guess:
    T = {"ko": "숫자 맞히기", "en": "Guess the Number"}
    bases = {"ko": ["숫자 맞히기 게임을 만들어줘", "컴퓨터가 고른 숫자를 맞히는 업다운 게임을 만들어줘"],
             "en": ["Build a number guessing game", "Create a higher-or-lower guessing game"]}

    @staticmethod
    def spec(rng, lang):
        S = common_spec(rng, lang, Guess.T)
        S["max"] = rng.choice([10, 20, 50, 1000]) if rng.random() < 0.5 else 100
        S["tries"] = rng.random() < 0.5
        S["again"] = rng.random() < 0.35
        return S

    @staticmethod
    def key(S):
        return (S["max"], S["tries"], S["again"])

    @staticmethod
    def feats(S, rng):
        f = []
        if S["max"] != 100:
            f.append((f"1부터 {S['max']} 사이의 숫자", f"numbers from 1 to {S['max']}"))
        if S["tries"]:
            f.append(("시도 횟수 표시", "show the number of attempts"))
        if S["again"]:
            f.append(("새 게임 버튼", "a new game button"))
        return f

    @staticmethod
    def build(S):
        css = css_base(S) + R("input {\n  padding: 10px;\n  font-size: 18px;\n  width: 120px;\n  border: 1px solid @line@;\n  border-radius: 8px;\n}\n.row {\n  display: flex;\n  gap: 8px;\n}\n#msg {\n  font-size: 24px;\n}\n", **THEMES[S["theme"]])
        body = R('<h1>@title@</h1>\n<p>@d@</p>\n<div class="row">\n  <input id="guess" type="number">\n  <button id="guess-btn">@b@</button>\n', title=S["title"],
                 d=L(S, f"1부터 {S['max']} 사이의 숫자를 맞혀 보세요.", f"Guess a number between 1 and {S['max']}."), b=L(S, "확인", "Guess"))
        body += opt(S["again"], '  <button id="new-btn">%s</button>\n' % L(S, "새 게임", "New game")) + '</div>\n<p id="msg"></p>' + opt(S["tries"], '\n<p id="tries"></p>')
        js = R("""let answer = Math.floor(Math.random() * @max@) + 1;
let tries = 0;
const msg = document.getElementById('msg');

document.getElementById('guess-btn').addEventListener('click', () => {
  const value = Number(document.getElementById('guess').value);
  tries++;
  if (value === answer) {
    msg.textContent = '@ok@';
  } else if (value < answer) {
    msg.textContent = '@up@';
  } else {
    msg.textContent = '@down@';
  }
""", max=S["max"], ok=L(S, "정답입니다!", "Correct!"), up=L(S, "더 큰 수입니다.", "Higher."), down=L(S, "더 작은 수입니다.", "Lower."))
        js += opt(S["tries"], "  document.getElementById('tries').textContent = '%s' + tries;\n" % L(S, "시도 횟수: ", "Attempts: ")) + "});\n"
        js += opt(S["again"], R("""
document.getElementById('new-btn').addEventListener('click', () => {
  answer = Math.floor(Math.random() * @max@) + 1;
  tries = 0;
  msg.textContent = '';
""", **S) + opt(S["tries"], "  document.getElementById('tries').textContent = '';\n") + "});\n")
        ch = [{"t": "input", "s": "#guess", "v": "0"}, {"t": "click", "s": "#guess-btn"}, {"t": "text", "s": "#msg", "has": L(S, "더 큰", "Higher")},
              {"t": "input", "s": "#guess", "v": str(S["max"] + 1)}, {"t": "click", "s": "#guess-btn"}, {"t": "text", "s": "#msg", "has": L(S, "더 작은", "Lower")}]
        if S["tries"]:
            ch.append({"t": "num", "s": "#tries", "v": 2})
        if S["again"]:
            ch += [{"t": "click", "s": "#new-btn"}, {"t": "eq", "s": "#msg", "v": ""}]
        return page(S["title"], css, body, js, S["lang"]), ch


# ------------------------------------------------------------------ character counter
@gen("charcount", short=True)
class CharCount:
    T = {"ko": "글자 수 세기", "en": "Character Counter"}
    bases = {"ko": ["입력한 글자 수를 실시간으로 세어 주는 페이지를 만들어줘", "글자 수 제한이 있는 텍스트 입력창을 만들어줘"],
             "en": ["Build a live character counter for a textarea", "Create a text area with a character limit indicator"]}
    EDITS = {"max": ([50, 140, 200, 280], "최대 글자 수를 {v}자로 바꿔줘", "change the limit to {v} characters")}

    @staticmethod
    def spec(rng, lang):
        S = common_spec(rng, lang, CharCount.T)
        S["max"] = rng.choice([50, 140, 200, 280]) if rng.random() < 0.6 else 100
        S["words"] = rng.random() < 0.35
        return S

    @staticmethod
    def key(S):
        return (S["max"], S["words"])

    @staticmethod
    def feats(S, rng):
        f = [("제한을 넘으면 빨간색으로 표시", "turn red when over the limit")]
        if S["max"] != 100:
            f.append((f"최대 {S['max']}자", f"limit of {S['max']} characters"))
        if S["words"]:
            f.append(("단어 수도 표시", "also show the word count"))
        return f

    @staticmethod
    def build(S):
        css = css_base(S) + R("textarea {\n  width: 320px;\n  height: 140px;\n  padding: 10px;\n  font-size: 16px;\n  border: 1px solid @line@;\n  border-radius: 8px;\n}\n.over {\n  color: #e74c3c;\n}\n", **THEMES[S["theme"]])
        body = '<h1>%s</h1>\n<textarea id="text"></textarea>\n<p id="count">0 / %d</p>' % (S["title"], S["max"]) + opt(S["words"], '\n<p id="words">0</p>')
        js = R("""const text = document.getElementById('text');
const count = document.getElementById('count');

text.addEventListener('input', () => {
  const length = text.value.length;
  count.textContent = length + ' / @max@';
  count.classList.toggle('over', length > @max@);
""", **S)
        js += opt(S["words"], "  document.getElementById('words').textContent = text.value.trim() === '' ? 0 : text.value.trim().split(/\\s+/).length;\n") + "});\n"
        ch = [{"t": "input", "s": "#text", "v": "hello world"}, {"t": "num", "s": "#count", "v": 11}, {"t": "cls", "s": "#count", "c": "over", "on": False}]
        if S["words"]:
            ch.append({"t": "num", "s": "#words", "v": 2})
        ch += [{"t": "input", "s": "#text", "v": "x" * (S["max"] + 1)}, {"t": "cls", "s": "#count", "c": "over"}]
        return page(S["title"], css, body, js, S["lang"]), ch


# ================================================================== CSS 전용 과제
CSSGENS = {}


def cssgen(name):
    def deco(fn):
        CSSGENS[name] = fn
        return fn
    return deco


@cssgen("css_center")
def css_center(rng, lang):
    how = rng.choice(["flex", "grid"])
    sel = rng.choice([".container", ".wrapper", ".box", "#app", ".center"])
    h = rng.choice(["100vh", "300px", "50vh"])
    ko = f"{sel} 요소 안의 내용을 가로·세로 가운데로 정렬하는 CSS를 {how}로 작성해줘. 높이는 {h}."
    en = f"Write CSS that centers the content of {sel} both horizontally and vertically using {how}. Height {h}."
    if how == "flex":
        code = f"{sel} {{\n  display: flex;\n  justify-content: center;\n  align-items: center;\n  height: {h};\n}}"
    else:
        code = f"{sel} {{\n  display: grid;\n  place-items: center;\n  height: {h};\n}}"
    return (ko if lang == "ko" else en), code, (how, h), [f"display: {how}", h]


@cssgen("css_button")
def css_button(rng, lang):
    sel = rng.choice([".btn", ".button", "button", ".primary"])
    c = rng.choice(list(COLORS)[:13])
    rad = rng.choice([4, 8, 12, 999])
    hov = rng.choice(["opacity", "scale", "shadow"])
    n = color_name(c, lang, rng)
    hk = {"opacity": ("투명도가 0.8로", "opacity drops to 0.8"), "scale": ("1.05배로 커지게", "it scales to 1.05"), "shadow": ("그림자가 생기게", "a shadow appears")}[hov]
    ko = f"{sel} 버튼 스타일 CSS를 작성해줘. 배경색 {n}, 모서리 반경 {rad}px, 마우스를 올리면 {hk[0]}."
    en = f"Write CSS for a {sel} button: background {n}, border radius {rad}px, and on hover {hk[1]}."
    hv = {"opacity": "opacity: 0.8;", "scale": "transform: scale(1.05);", "shadow": "box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);"}[hov]
    code = (f"{sel} {{\n  padding: 10px 20px;\n  border: none;\n  border-radius: {rad}px;\n  background: {c};\n  color: #ffffff;\n  cursor: pointer;\n"
            f"  transition: all 0.2s;\n}}\n{sel}:hover {{\n  {hv}\n}}")
    return (ko if lang == "ko" else en), code, (hov, rad), [c, f"{rad}px", ":hover"]


@cssgen("css_anim")
def css_anim(rng, lang):
    kind = rng.choice(["spin", "pulse", "bounce", "fade", "slide", "shake"])
    sel = rng.choice([".box", ".icon", ".loader", ".item", ".ball"])
    dur = rng.choice([0.5, 1, 1.5, 2, 3])
    names = {"spin": ("계속 회전하는", "spins forever"), "pulse": ("커졌다 작아지는", "pulses in size"), "bounce": ("위아래로 튀는", "bounces up and down"),
             "fade": ("서서히 나타나는", "fades in"), "slide": ("왼쪽에서 미끄러져 들어오는", "slides in from the left"), "shake": ("좌우로 흔들리는", "shakes side to side")}
    frames = {"spin": "  from {\n    transform: rotate(0deg);\n  }\n  to {\n    transform: rotate(360deg);\n  }",
              "pulse": "  0%, 100% {\n    transform: scale(1);\n  }\n  50% {\n    transform: scale(1.2);\n  }",
              "bounce": "  0%, 100% {\n    transform: translateY(0);\n  }\n  50% {\n    transform: translateY(-30px);\n  }",
              "fade": "  from {\n    opacity: 0;\n  }\n  to {\n    opacity: 1;\n  }",
              "slide": "  from {\n    transform: translateX(-100%);\n  }\n  to {\n    transform: translateX(0);\n  }",
              "shake": "  0%, 100% {\n    transform: translateX(0);\n  }\n  25% {\n    transform: translateX(-8px);\n  }\n  75% {\n    transform: translateX(8px);\n  }"}
    rep = "1" if kind in ("fade", "slide") else "infinite"
    tim = "linear" if kind == "spin" else "ease-in-out"
    ko = f"{sel} 요소가 {names[kind][0]} CSS 애니메이션을 작성해줘. 한 번에 {dur}초."
    en = f"Write a CSS animation so that {sel} {names[kind][1]}. Duration {dur}s."
    code = f"@keyframes {kind} {{\n{frames[kind]}\n}}\n{sel} {{\n  animation: {kind} {dur}s {tim} {rep};\n}}"
    return (ko if lang == "ko" else en), code, (kind, dur), ["@keyframes", f"{dur}s"]


@cssgen("css_grid")
def css_grid(rng, lang):
    sel = rng.choice([".grid", ".gallery", ".cards", ".list"])
    cols, gap, bp = rng.choice([2, 3, 4, 5, 6]), rng.choice([8, 12, 16, 24]), rng.choice([480, 600, 768])
    ko = f"{sel}를 {cols}열 그리드로 만들고 간격은 {gap}px, 화면 폭이 {bp}px 이하이면 1열이 되는 반응형 CSS를 작성해줘."
    en = f"Write responsive CSS that makes {sel} a {cols}-column grid with a {gap}px gap, collapsing to one column below {bp}px."
    code = (f"{sel} {{\n  display: grid;\n  grid-template-columns: repeat({cols}, 1fr);\n  gap: {gap}px;\n}}\n"
            f"@media (max-width: {bp}px) {{\n  {sel} {{\n    grid-template-columns: 1fr;\n  }}\n}}")
    return (ko if lang == "ko" else en), code, (cols, bp), [f"repeat({cols}, 1fr)", f"{gap}px", f"{bp}px"]


@cssgen("css_card")
def css_card(rng, lang):
    sel = rng.choice([".card", ".panel", ".tile", ".box"])
    rad, pad, w = rng.choice([8, 12, 16, 20]), rng.choice([12, 16, 24, 32]), rng.choice([240, 300, 360])
    c = rng.choice(list(COLORS)[:13])
    n = color_name(c, lang, rng)
    ko = f"그림자가 있는 {sel} 카드 CSS를 작성해줘. 너비 {w}px, 안쪽 여백 {pad}px, 모서리 반경 {rad}px, 위쪽 테두리 색 {n}."
    en = f"Write CSS for a {sel} card with a shadow: width {w}px, padding {pad}px, border radius {rad}px, top border color {n}."
    code = (f"{sel} {{\n  width: {w}px;\n  padding: {pad}px;\n  border-radius: {rad}px;\n  border-top: 4px solid {c};\n"
            f"  background: #ffffff;\n  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.15);\n}}")
    return (ko if lang == "ko" else en), code, (rad, pad, w), [c, f"{w}px", "box-shadow"]
