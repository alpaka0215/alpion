"""Canvas 게임·애니메이션·물리 / WebGL·WebGL2·GLSL 합성 데이터 생성기."""
from .gen_common import R, opt, page, common_spec, COLORS
from .webgen_ui import gen, L

SIZES = [(400, 400), (800, 500), (480, 320)]


def cspec(rng, lang, T, p_accent=0.45):
    S = common_spec(rng, lang, T, p_theme=0, p_accent=p_accent, p_title=0.15)
    S["W"], S["H"] = rng.choice(SIZES) if rng.random() < 0.3 else (600, 400)
    return S


def cfeats(S):
    return [(f"캔버스 크기 {S['W']}x{S['H']}", f"canvas size {S['W']}x{S['H']}")] if (S["W"], S["H"]) != (600, 400) else []


def cpage(S, js, top="", canvas_bg="#000000", gl=None):
    css = R("""body {
  margin: 0;
  background: #111111;
  color: #eeeeee;
  font-family: system-ui, sans-serif;
  display: flex;
  flex-direction: column;
  align-items: center;
}
canvas {
  background: @bg@;
  margin-top: 16px;
  max-width: 100%;
}
""", bg=canvas_bg)
    body = (top.strip("\n") + "\n" if top else "") + '<canvas id="canvas" width="%d" height="%d"></canvas>' % (S["W"], S["H"])
    pre = "const canvas = document.getElementById('canvas');\n"
    pre += ("const gl = canvas.getContext('%s');\n" % gl) if gl else "const ctx = canvas.getContext('2d');\n"
    pre += "const W = canvas.width;\nconst H = canvas.height;\n"
    return page(S["title"], css, body, pre + js, S["lang"])


KEYS = """const keys = {};
document.addEventListener('keydown', (e) => {
  keys[e.key] = true;
});
document.addEventListener('keyup', (e) => {
  keys[e.key] = false;
});
"""
LOOP = "\nfunction loop() {\n  update();\n  draw();\n  requestAnimationFrame(loop);\n}\n\nloop();\n"
SCORE = lambda S: '<p>%s: <span id="score">0</span></p>' % L(S, "점수", "Score")


# ------------------------------------------------------------------ bouncing balls (물리)
@gen("balls")
class Balls:
    T = {"ko": "튀는 공", "en": "Bouncing Balls"}
    bases = {"ko": ["캔버스에서 공들이 벽에 튕기며 움직이는 애니메이션을 만들어줘", "Canvas로 튀는 공 시뮬레이션을 만들어줘"],
             "en": ["Create a canvas animation of balls bouncing off the walls", "Build a bouncing balls simulation with Canvas"]}

    @staticmethod
    def spec(rng, lang):
        S = cspec(rng, lang, Balls.T)
        S["n"] = rng.choice([3, 5, 20, 30, 50]) if rng.random() < 0.6 else 10
        S.update(gravity=rng.random() < 0.4, trail=rng.random() < 0.3, collide=rng.random() < 0.35)
        return S

    @staticmethod
    def key(S):
        return (S["gravity"], S["trail"], S["collide"], S["accent"] != "#3498db", S["n"] > 10)

    @staticmethod
    def feats(S, rng):
        f = cfeats(S)
        if S["n"] != 10:
            f.append((f"공 {S['n']}개", f"{S['n']} balls"))
        if S["gravity"]:
            f.append(("중력 적용", "apply gravity"))
        if S["trail"]:
            f.append(("잔상(꼬리) 효과", "motion trail effect"))
        if S["collide"]:
            f.append(("공끼리 충돌 처리", "balls collide with each other"))
        if S["accent"] != "#3498db":
            f.append((f"공 색은 모두 {S['accent']}", f"all balls colored {S['accent']}"))
        return f

    @staticmethod
    def build(S):
        color = "'%s'" % S["accent"] if S["accent"] != "#3498db" else "'hsl(' + Math.floor(Math.random() * 360) + ', 80%, 60%)'"
        js = R("""const balls = [];

for (let i = 0; i < @n@; i++) {
  const r = 8 + Math.random() * 12;
  balls.push({
    x: r + Math.random() * (W - 2 * r),
    y: r + Math.random() * (H - 2 * r),
    vx: (Math.random() - 0.5) * 6,
    vy: (Math.random() - 0.5) * 6,
    r: r,
    color: @color@
  });
}

function update() {
  for (const b of balls) {
""", n=S["n"], color=color)
        js += opt(S["gravity"], "    b.vy += 0.3;\n")
        js += """    b.x += b.vx;
    b.y += b.vy;
    if (b.x - b.r < 0 || b.x + b.r > W) {
      b.vx = -b.vx;
      b.x = Math.max(b.r, Math.min(W - b.r, b.x));
    }
    if (b.y - b.r < 0 || b.y + b.r > H) {
      b.vy = -b.vy%s;
      b.y = Math.max(b.r, Math.min(H - b.r, b.y));
    }
  }
""" % opt(S["gravity"], " * 0.9")
        js += opt(S["collide"], """  for (let i = 0; i < balls.length; i++) {
    for (let j = i + 1; j < balls.length; j++) {
      const a = balls[i];
      const c = balls[j];
      const dx = c.x - a.x;
      const dy = c.y - a.y;
      const dist = Math.hypot(dx, dy);
      if (dist > 0 && dist < a.r + c.r) {
        const nx = dx / dist;
        const ny = dy / dist;
        const p = (a.vx - c.vx) * nx + (a.vy - c.vy) * ny;
        if (p > 0) {
          a.vx -= p * nx;
          a.vy -= p * ny;
          c.vx += p * nx;
          c.vy += p * ny;
        }
      }
    }
  }
""")
        js += "}\n\nfunction draw() {\n"
        js += opt(S["trail"], "  ctx.fillStyle = 'rgba(0, 0, 0, 0.15)';\n  ctx.fillRect(0, 0, W, H);\n", "  ctx.clearRect(0, 0, W, H);\n")
        js += """  for (const b of balls) {
    ctx.beginPath();
    ctx.arc(b.x, b.y, b.r, 0, Math.PI * 2);
    ctx.fillStyle = b.color;
    ctx.fill();
  }
}
""" + LOOP
        ch = [{"t": "tick", "n": 30}, {"t": "draw", "min": S["n"] * 40}]
        if S["accent"] != "#3498db":
            ch.append({"t": "src", "has": S["accent"]})
        return cpage(S, js), ch


# ------------------------------------------------------------------ particles
@gen("particles")
class Particles:
    T = {"ko": "파티클 효과", "en": "Particles"}
    bases = {"ko": ["캔버스를 클릭하면 입자가 터져 나오는 파티클 효과를 만들어줘", "마우스로 파티클을 만드는 Canvas 애니메이션을 만들어줘"],
             "en": ["Create a particle burst effect on a canvas", "Build a Canvas particle animation driven by the mouse"]}

    @staticmethod
    def spec(rng, lang):
        S = cspec(rng, lang, Particles.T)
        S["n"] = rng.choice([10, 50, 100]) if rng.random() < 0.5 else 30
        S["move"] = rng.random() < 0.35
        S["gravity"] = rng.random() < 0.45
        return S

    @staticmethod
    def key(S):
        return (S["move"], S["gravity"], S["n"], S["accent"] != "#3498db")

    @staticmethod
    def feats(S, rng):
        f = cfeats(S)
        f.append(("마우스를 움직일 때마다 입자 생성", "spawn particles as the mouse moves") if S["move"] else ("클릭할 때 입자 생성", "spawn particles on click"))
        if S["n"] != 30:
            f.append((f"한 번에 입자 {S['n']}개", f"{S['n']} particles per burst"))
        if S["gravity"]:
            f.append(("입자에 중력 적용", "particles fall with gravity"))
        if S["accent"] != "#3498db":
            f.append((f"입자 색은 {S['accent']}", f"particle color {S['accent']}"))
        return f

    @staticmethod
    def build(S):
        js = R("""const particles = [];

function burst(x, y) {
  for (let i = 0; i < @n@; i++) {
    const angle = Math.random() * Math.PI * 2;
    const speed = 1 + Math.random() * 4;
    particles.push({
      x: x,
      y: y,
      vx: Math.cos(angle) * speed,
      vy: Math.sin(angle) * speed,
      life: 60
    });
  }
}

canvas.addEventListener('@ev@', (e) => {
  const rect = canvas.getBoundingClientRect();
  burst(e.clientX - rect.left, e.clientY - rect.top);
});

function loop() {
  ctx.fillStyle = 'rgba(0, 0, 0, 0.2)';
  ctx.fillRect(0, 0, W, H);
  for (let i = particles.length - 1; i >= 0; i--) {
    const p = particles[i];
""", n=S["n"], ev="mousemove" if S["move"] else "click")
        js += opt(S["gravity"], "    p.vy += 0.1;\n")
        js += R("""    p.x += p.vx;
    p.y += p.vy;
    p.life--;
    if (p.life <= 0) {
      particles.splice(i, 1);
      continue;
    }
    ctx.globalAlpha = p.life / 60;
    ctx.fillStyle = '@accent@';
    ctx.beginPath();
    ctx.arc(p.x, p.y, 3, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.globalAlpha = 1;
  requestAnimationFrame(loop);
}

loop();
""", **S)
        ch = [{"t": "tick", "n": 5}, {"t": "mouse", "x": 100, "y": 100, "ev": ["mousemove" if S["move"] else "click"]},
              {"t": "tick", "n": 10}, {"t": "draw", "min": 40 + S["n"] * 9}, {"t": "tick", "n": 80}]
        return cpage(S, js), ch


# ------------------------------------------------------------------ starfield
@gen("starfield")
class Starfield:
    T = {"ko": "별 우주", "en": "Starfield"}
    bases = {"ko": ["별들이 화면 밖으로 날아오는 우주 스타필드 애니메이션을 만들어줘", "Canvas로 3D 느낌의 별 배경을 만들어줘"],
             "en": ["Create a starfield animation where stars fly toward the viewer", "Build a 3D-looking star background with Canvas"]}

    @staticmethod
    def spec(rng, lang):
        S = cspec(rng, lang, Starfield.T, p_accent=0.25)
        S["n"] = rng.choice([100, 300, 500]) if rng.random() < 0.5 else 200
        S["speed"] = rng.choice([1, 4, 8]) if rng.random() < 0.5 else 2
        return S

    @staticmethod
    def key(S):
        return (S["n"], S["speed"], S["accent"] != "#3498db")

    @staticmethod
    def feats(S, rng):
        f = cfeats(S)
        if S["n"] != 200:
            f.append((f"별 {S['n']}개", f"{S['n']} stars"))
        if S["speed"] != 2:
            f.append((f"속도 {S['speed']}", f"speed {S['speed']}"))
        if S["accent"] != "#3498db":
            f.append((f"별 색은 {S['accent']}", f"star color {S['accent']}"))
        return f

    @staticmethod
    def build(S):
        js = R("""const stars = [];

function resetStar(s) {
  s.x = (Math.random() - 0.5) * W;
  s.y = (Math.random() - 0.5) * H;
  s.z = W;
}

for (let i = 0; i < @n@; i++) {
  const s = {};
  resetStar(s);
  s.z = Math.random() * W;
  stars.push(s);
}

function loop() {
  ctx.fillStyle = '#000000';
  ctx.fillRect(0, 0, W, H);
  ctx.fillStyle = '@color@';
  for (const s of stars) {
    s.z -= @speed@;
    if (s.z <= 1) resetStar(s);
    const sx = (s.x / s.z) * W + W / 2;
    const sy = (s.y / s.z) * W + H / 2;
    const size = (1 - s.z / W) * 3;
    ctx.fillRect(sx, sy, size, size);
  }
  requestAnimationFrame(loop);
}

loop();
""", n=S["n"], speed=S["speed"], color=S["accent"] if S["accent"] != "#3498db" else "#ffffff")
        return cpage(S, js), [{"t": "tick", "n": 30}, {"t": "draw", "min": S["n"] * 50}]


# ------------------------------------------------------------------ snake
@gen("snake")
class Snake:
    T = {"ko": "스네이크 게임", "en": "Snake Game"}
    bases = {"ko": ["방향키로 조작하는 스네이크(뱀) 게임을 만들어줘", "Canvas로 뱀 게임을 만들어줘"],
             "en": ["Build a snake game controlled with the arrow keys", "Create a snake game with Canvas"]}

    @staticmethod
    def spec(rng, lang):
        S = cspec(rng, lang, Snake.T)
        S["cell"] = rng.choice([10, 25, 40]) if rng.random() < 0.4 else 20
        S["speed"] = rng.choice([60, 150, 200]) if rng.random() < 0.4 else 100
        S["wrap"] = rng.random() < 0.4
        return S

    @staticmethod
    def key(S):
        return (S["cell"], S["speed"], S["wrap"])

    @staticmethod
    def feats(S, rng):
        f = cfeats(S) + [("점수 표시", "show the score")]
        if S["cell"] != 20:
            f.append((f"한 칸 크기 {S['cell']}px", f"cell size {S['cell']}px"))
        if S["speed"] != 100:
            f.append((f"{S['speed']}ms마다 한 칸 이동", f"move one cell every {S['speed']}ms"))
        f.append(("벽을 통과해 반대편으로 나오기", "wrap around the edges") if S["wrap"] else ("벽에 닿으면 게임 오버", "hitting a wall ends the game"))
        if S["accent"] != "#3498db":
            f.append((f"뱀 색은 {S['accent']}", f"snake color {S['accent']}"))
        return f

    @staticmethod
    def build(S):
        js = R("""const CELL = @cell@;
const COLS = Math.floor(W / CELL);
const ROWS = Math.floor(H / CELL);
const scoreEl = document.getElementById('score');
let snake = [{ x: 5, y: 5 }];
let dir = { x: 1, y: 0 };
let food = randomFood();
let score = 0;
let over = false;

function randomFood() {
  return { x: Math.floor(Math.random() * COLS), y: Math.floor(Math.random() * ROWS) };
}

document.addEventListener('keydown', (e) => {
  if (e.key === 'ArrowUp' && dir.y === 0) dir = { x: 0, y: -1 };
  else if (e.key === 'ArrowDown' && dir.y === 0) dir = { x: 0, y: 1 };
  else if (e.key === 'ArrowLeft' && dir.x === 0) dir = { x: -1, y: 0 };
  else if (e.key === 'ArrowRight' && dir.x === 0) dir = { x: 1, y: 0 };
});

function step() {
  if (over) return;
  const head = { x: snake[0].x + dir.x, y: snake[0].y + dir.y };
""", **S)
        js += opt(S["wrap"], "  head.x = (head.x + COLS) % COLS;\n  head.y = (head.y + ROWS) % ROWS;\n",
                  "  if (head.x < 0 || head.x >= COLS || head.y < 0 || head.y >= ROWS) over = true;\n")
        js += R("""  if (snake.some((s) => s.x === head.x && s.y === head.y)) over = true;
  if (!over) {
    snake.unshift(head);
    if (head.x === food.x && head.y === food.y) {
      score++;
      scoreEl.textContent = score;
      food = randomFood();
    } else {
      snake.pop();
    }
  }
  draw();
}

function draw() {
  ctx.fillStyle = '#111111';
  ctx.fillRect(0, 0, W, H);
  ctx.fillStyle = '#e74c3c';
  ctx.fillRect(food.x * CELL, food.y * CELL, CELL - 1, CELL - 1);
  ctx.fillStyle = '@color@';
  for (const s of snake) {
    ctx.fillRect(s.x * CELL, s.y * CELL, CELL - 1, CELL - 1);
  }
  if (over) {
    ctx.fillStyle = '#ffffff';
    ctx.font = '32px sans-serif';
    ctx.fillText('Game Over', W / 2 - 80, H / 2);
  }
}

draw();
setInterval(step, @speed@);
""", color=S["accent"] if S["accent"] != "#3498db" else "#2ecc71", **S)
        ch = [{"t": "sel", "s": "#score"}, {"t": "key", "k": "ArrowDown"}, {"t": "tick", "n": 40}, {"t": "key", "k": "ArrowRight"},
              {"t": "tick", "n": 200}, {"t": "draw", "min": 20}]
        return cpage(S, js, top=SCORE(S)), ch


# ------------------------------------------------------------------ pong
@gen("pong")
class Pong:
    T = {"ko": "퐁 게임", "en": "Pong"}
    bases = {"ko": ["컴퓨터와 대결하는 퐁(탁구) 게임을 만들어줘", "Canvas로 퐁 게임을 만들어줘"],
             "en": ["Build a Pong game against a computer opponent", "Create a Pong game with Canvas"]}

    @staticmethod
    def spec(rng, lang):
        S = cspec(rng, lang, Pong.T, p_accent=0.2)
        S["ctrl"] = rng.choice(["ws", "mouse"]) if rng.random() < 0.5 else "arrows"
        S["speed"] = rng.choice([3, 6, 8]) if rng.random() < 0.4 else 4
        S["win"] = rng.choice([3, 5, 10]) if rng.random() < 0.4 else 0
        return S

    @staticmethod
    def key(S):
        return (S["ctrl"], S["speed"], S["win"])

    @staticmethod
    def feats(S, rng):
        f = cfeats(S)
        f.append({"arrows": ("위·아래 방향키로 조작", "control with the up and down arrow keys"), "ws": ("W, S 키로 조작", "control with the W and S keys"),
                  "mouse": ("마우스로 패들 조작", "control the paddle with the mouse")}[S["ctrl"]])
        if S["speed"] != 4:
            f.append((f"공 속도 {S['speed']}", f"ball speed {S['speed']}"))
        if S["win"]:
            f.append((f"{S['win']}점을 먼저 얻으면 승리", f"first to {S['win']} points wins"))
        return f

    @staticmethod
    def build(S):
        up, down = ("w", "s") if S["ctrl"] == "ws" else ("ArrowUp", "ArrowDown")
        js = R("""const PADDLE_W = 10;
const PADDLE_H = 80;
const SPEED = @speed@;
let playerY = H / 2 - PADDLE_H / 2;
let cpuY = H / 2 - PADDLE_H / 2;
let playerScore = 0;
let cpuScore = 0;
let ball = { x: W / 2, y: H / 2, vx: SPEED, vy: SPEED * 0.6 };
""", **S) + opt(S["win"], "let over = false;\n")
        js += opt(S["ctrl"] == "mouse", """
canvas.addEventListener('mousemove', (e) => {
  const rect = canvas.getBoundingClientRect();
  playerY = e.clientY - rect.top - PADDLE_H / 2;
});
""", KEYS)
        js += """
function resetBall(direction) {
  ball = { x: W / 2, y: H / 2, vx: SPEED * direction, vy: (Math.random() - 0.5) * SPEED * 2 };
}

function update() {
"""
        js += opt(S["win"], "  if (over) return;\n")
        js += opt(S["ctrl"] != "mouse", "  if (keys['%s']) playerY -= 6;\n  if (keys['%s']) playerY += 6;\n" % (up, down))
        js += """  playerY = Math.max(0, Math.min(H - PADDLE_H, playerY));
  cpuY += Math.sign(ball.y - (cpuY + PADDLE_H / 2)) * 3;
  cpuY = Math.max(0, Math.min(H - PADDLE_H, cpuY));
  ball.x += ball.vx;
  ball.y += ball.vy;
  if (ball.y < 8 || ball.y > H - 8) ball.vy = -ball.vy;
  if (ball.vx < 0 && ball.x < 20 + PADDLE_W && ball.x > 20 && ball.y > playerY && ball.y < playerY + PADDLE_H) {
    ball.vx = -ball.vx;
  }
  if (ball.vx > 0 && ball.x > W - 20 - PADDLE_W && ball.x < W - 20 && ball.y > cpuY && ball.y < cpuY + PADDLE_H) {
    ball.vx = -ball.vx;
  }
  if (ball.x < 0) {
    cpuScore++;
    resetBall(1);
  }
  if (ball.x > W) {
    playerScore++;
    resetBall(-1);
  }
"""
        js += opt(S["win"], "  if (playerScore >= %d || cpuScore >= %d) over = true;\n" % (S["win"], S["win"]))
        js += R("""}

function draw() {
  ctx.fillStyle = '#000000';
  ctx.fillRect(0, 0, W, H);
  ctx.fillStyle = '@color@';
  ctx.fillRect(20, playerY, PADDLE_W, PADDLE_H);
  ctx.fillRect(W - 20 - PADDLE_W, cpuY, PADDLE_W, PADDLE_H);
  ctx.beginPath();
  ctx.arc(ball.x, ball.y, 8, 0, Math.PI * 2);
  ctx.fill();
  ctx.font = '24px sans-serif';
  ctx.fillText(playerScore, W / 2 - 50, 30);
  ctx.fillText(cpuScore, W / 2 + 35, 30);
""", color=S["accent"] if S["accent"] != "#3498db" else "#ffffff")
        js += opt(S["win"], "  if (over) {\n    ctx.fillText(playerScore > cpuScore ? 'You Win' : 'Game Over', W / 2 - 60, H / 2);\n  }\n")
        js += "}\n" + LOOP
        ch = [{"t": "keydown", "k": down}, {"t": "tick", "n": 20}, {"t": "keyup", "k": down}, {"t": "mouse", "x": 50, "y": 200, "ev": ["mousemove"]},
              {"t": "tick", "n": 300}, {"t": "draw", "min": 900}]
        return cpage(S, js), ch


# ------------------------------------------------------------------ breakout
@gen("breakout")
class Breakout:
    T = {"ko": "벽돌 깨기", "en": "Breakout"}
    bases = {"ko": ["벽돌 깨기 게임을 만들어줘", "Canvas로 공을 튕겨 벽돌을 부수는 게임을 만들어줘"],
             "en": ["Build a Breakout brick-breaking game", "Create a Canvas game where a ball breaks bricks"]}

    @staticmethod
    def spec(rng, lang):
        S = cspec(rng, lang, Breakout.T)
        S["rows"] = rng.choice([3, 5, 6]) if rng.random() < 0.5 else 4
        S["cols"] = rng.choice([6, 10, 12]) if rng.random() < 0.5 else 8
        S["lives"] = rng.choice([2, 3, 5]) if rng.random() < 0.45 else 0
        S["mouse"] = rng.random() < 0.35
        return S

    @staticmethod
    def key(S):
        return (S["rows"], S["cols"], S["lives"] > 0, S["mouse"])

    @staticmethod
    def feats(S, rng):
        f = cfeats(S)
        if (S["rows"], S["cols"]) != (4, 8):
            f.append((f"벽돌 {S['rows']}줄 {S['cols']}칸", f"{S['rows']} rows and {S['cols']} columns of bricks"))
        if S["lives"]:
            f.append((f"목숨 {S['lives']}개", f"{S['lives']} lives"))
        f.append(("마우스로 패들 이동", "move the paddle with the mouse") if S["mouse"] else ("좌우 방향키로 패들 이동", "move the paddle with the left and right arrow keys"))
        if S["accent"] != "#3498db":
            f.append((f"패들 색은 {S['accent']}", f"paddle color {S['accent']}"))
        return f

    @staticmethod
    def build(S):
        js = R("""const ROWS = @rows@;
const COLS = @cols@;
const BRICK_W = W / COLS;
const BRICK_H = 20;
const bricks = [];
const paddle = { x: W / 2 - 50, y: H - 20, w: 100, h: 10 };
let ball = { x: W / 2, y: H - 40, vx: 3, vy: -3, r: 6 };
let score = 0;
let over = false;
""", **S) + opt(S["lives"], "let lives = %d;\n" % S["lives"])
        js += """
for (let r = 0; r < ROWS; r++) {
  for (let c = 0; c < COLS; c++) {
    bricks.push({ x: c * BRICK_W, y: 40 + r * BRICK_H, row: r, alive: true });
  }
}
"""
        js += opt(S["mouse"], """
canvas.addEventListener('mousemove', (e) => {
  const rect = canvas.getBoundingClientRect();
  paddle.x = e.clientX - rect.left - paddle.w / 2;
});
""", "\n" + KEYS)
        js += "\nfunction update() {\n  if (over) return;\n"
        js += opt(not S["mouse"], "  if (keys['ArrowLeft']) paddle.x -= 7;\n  if (keys['ArrowRight']) paddle.x += 7;\n")
        js += """  paddle.x = Math.max(0, Math.min(W - paddle.w, paddle.x));
  ball.x += ball.vx;
  ball.y += ball.vy;
  if (ball.x < ball.r || ball.x > W - ball.r) ball.vx = -ball.vx;
  if (ball.y < ball.r) ball.vy = -ball.vy;
  if (ball.vy > 0 && ball.y + ball.r >= paddle.y && ball.y < paddle.y + paddle.h && ball.x >= paddle.x && ball.x <= paddle.x + paddle.w) {
    ball.vy = -ball.vy;
    ball.vx = (ball.x - (paddle.x + paddle.w / 2)) * 0.1;
  }
  for (const b of bricks) {
    if (b.alive && ball.x > b.x && ball.x < b.x + BRICK_W && ball.y > b.y && ball.y < b.y + BRICK_H) {
      b.alive = false;
      ball.vy = -ball.vy;
      score += 10;
      break;
    }
  }
  if (ball.y > H) {
"""
        js += opt(S["lives"], """    lives--;
    if (lives <= 0) {
      over = true;
    } else {
      ball = { x: W / 2, y: H - 40, vx: 3, vy: -3, r: 6 };
    }
""", "    over = true;\n")
        js += R("""  }
  if (bricks.every((b) => !b.alive)) over = true;
}

function draw() {
  ctx.fillStyle = '#000000';
  ctx.fillRect(0, 0, W, H);
  for (const b of bricks) {
    if (!b.alive) continue;
    ctx.fillStyle = 'hsl(' + b.row * 40 + ', 70%, 55%)';
    ctx.fillRect(b.x + 1, b.y + 1, BRICK_W - 2, BRICK_H - 2);
  }
  ctx.fillStyle = '@accent@';
  ctx.fillRect(paddle.x, paddle.y, paddle.w, paddle.h);
  ctx.fillStyle = '#ffffff';
  ctx.beginPath();
  ctx.arc(ball.x, ball.y, ball.r, 0, Math.PI * 2);
  ctx.fill();
  ctx.font = '16px sans-serif';
  ctx.fillText('Score: ' + score, 10, 20);
""", **S)
        js += opt(S["lives"], "  ctx.fillText('Lives: ' + lives, W - 80, 20);\n")
        js += "  if (over) {\n    ctx.font = '32px sans-serif';\n    ctx.fillText('Game Over', W / 2 - 80, H / 2);\n  }\n}\n" + LOOP
        ch = [{"t": "keydown", "k": "ArrowLeft"}, {"t": "tick", "n": 30}, {"t": "keyup", "k": "ArrowLeft"}, {"t": "mouse", "x": 300, "y": 300, "ev": ["mousemove"]},
              {"t": "tick", "n": 300}, {"t": "draw", "min": 600}]
        return cpage(S, js), ch


# ------------------------------------------------------------------ catch game
@gen("catch")
class Catch:
    T = {"ko": "받기 게임", "en": "Catch Game"}
    bases = {"ko": ["위에서 떨어지는 물체를 바구니로 받는 게임을 만들어줘", "떨어지는 블록을 받아 점수를 얻는 Canvas 게임을 만들어줘"],
             "en": ["Build a game where a basket catches falling objects", "Create a Canvas game that scores points by catching falling blocks"]}

    @staticmethod
    def spec(rng, lang):
        S = cspec(rng, lang, Catch.T)
        S["speed"] = rng.choice([2, 5, 7]) if rng.random() < 0.45 else 3
        S["miss"] = rng.choice([3, 5, 10]) if rng.random() < 0.45 else 0
        S["mouse"] = rng.random() < 0.35
        return S

    @staticmethod
    def key(S):
        return (S["speed"], S["miss"] > 0, S["mouse"])

    @staticmethod
    def feats(S, rng):
        f = cfeats(S) + [("점수 표시", "show the score")]
        if S["speed"] != 3:
            f.append((f"낙하 속도 {S['speed']}", f"fall speed {S['speed']}"))
        if S["miss"]:
            f.append((f"{S['miss']}개를 놓치면 게임 오버", f"game over after {S['miss']} misses"))
        f.append(("마우스로 바구니 이동", "move the basket with the mouse") if S["mouse"] else ("좌우 방향키로 바구니 이동", "move the basket with the arrow keys"))
        return f

    @staticmethod
    def build(S):
        js = "const scoreEl = document.getElementById('score');\nconst basket = { x: W / 2 - 40, y: H - 30, w: 80, h: 15 };\nlet items = [];\nlet score = 0;\nlet frame = 0;\n"
        js += opt(S["miss"], "let missed = 0;\nlet over = false;\n")
        js += opt(S["mouse"], """
canvas.addEventListener('mousemove', (e) => {
  const rect = canvas.getBoundingClientRect();
  basket.x = e.clientX - rect.left - basket.w / 2;
});
""", "\n" + KEYS)
        js += "\nfunction update() {\n" + opt(S["miss"], "  if (over) return;\n")
        js += opt(not S["mouse"], "  if (keys['ArrowLeft']) basket.x -= 7;\n  if (keys['ArrowRight']) basket.x += 7;\n")
        js += R("""  basket.x = Math.max(0, Math.min(W - basket.w, basket.x));
  frame++;
  if (frame % 40 === 0) {
    items.push({ x: Math.random() * (W - 20), y: -20, size: 20 });
  }
  for (let i = items.length - 1; i >= 0; i--) {
    const it = items[i];
    it.y += @speed@;
    if (it.y + it.size >= basket.y && it.y < basket.y + basket.h && it.x + it.size > basket.x && it.x < basket.x + basket.w) {
      items.splice(i, 1);
      score++;
      scoreEl.textContent = score;
    } else if (it.y > H) {
      items.splice(i, 1);
""", **S)
        js += opt(S["miss"], "      missed++;\n      if (missed >= %d) over = true;\n" % S["miss"])
        js += R("""    }
  }
}

function draw() {
  ctx.fillStyle = '#000000';
  ctx.fillRect(0, 0, W, H);
  ctx.fillStyle = '#f1c40f';
  for (const it of items) {
    ctx.fillRect(it.x, it.y, it.size, it.size);
  }
  ctx.fillStyle = '@accent@';
  ctx.fillRect(basket.x, basket.y, basket.w, basket.h);
""", **S)
        js += opt(S["miss"], "  if (over) {\n    ctx.fillStyle = '#ffffff';\n    ctx.font = '32px sans-serif';\n    ctx.fillText('Game Over', W / 2 - 80, H / 2);\n  }\n")
        js += "}\n" + LOOP
        ch = [{"t": "sel", "s": "#score"}, {"t": "keydown", "k": "ArrowRight"}, {"t": "tick", "n": 30}, {"t": "keyup", "k": "ArrowRight"},
              {"t": "mouse", "x": 200, "y": 300, "ev": ["mousemove"]}, {"t": "tick", "n": 400}, {"t": "draw", "min": 800}]
        return cpage(S, js, top=SCORE(S)), ch


# ------------------------------------------------------------------ platformer (중력·점프·충돌)
@gen("platformer")
class Platformer:
    T = {"ko": "플랫폼 게임", "en": "Platformer"}
    bases = {"ko": ["중력과 점프가 있는 간단한 플랫폼 게임을 만들어줘", "발판 위를 뛰어다니는 2D 플랫포머를 Canvas로 만들어줘"],
             "en": ["Build a simple platformer with gravity and jumping", "Create a 2D platformer with Canvas where the player jumps between platforms"]}

    @staticmethod
    def spec(rng, lang):
        S = cspec(rng, lang, Platformer.T)
        S["speed"] = rng.choice([3, 6]) if rng.random() < 0.4 else 4
        S["jump"] = rng.choice([8, 12, 14]) if rng.random() < 0.4 else 10
        S["grav"] = rng.choice([0.3, 0.8]) if rng.random() < 0.35 else 0.5
        S["coins"] = rng.random() < 0.45
        return S

    @staticmethod
    def key(S):
        return (S["speed"], S["jump"], S["grav"], S["coins"])

    @staticmethod
    def feats(S, rng):
        f = cfeats(S) + [("좌우 방향키로 이동, 스페이스바로 점프", "arrow keys to move, space to jump")]
        if S["speed"] != 4:
            f.append((f"이동 속도 {S['speed']}", f"move speed {S['speed']}"))
        if S["jump"] != 10:
            f.append((f"점프 힘 {S['jump']}", f"jump strength {S['jump']}"))
        if S["grav"] != 0.5:
            f.append((f"중력 {S['grav']}", f"gravity {S['grav']}"))
        if S["coins"]:
            f.append(("동전을 모으면 점수 증가", "collect coins to score"))
        return f

    @staticmethod
    def build(S):
        W, H = S["W"], S["H"]
        plats = [(0, H - 20, W, 20), (int(W * 0.2), H - 100, 120, 15), (int(W * 0.5), H - 170, 120, 15), (int(W * 0.75), H - 240, 100, 15)]
        js = "const player = { x: 30, y: 0, w: 30, h: 30, vx: 0, vy: 0, onGround: false };\nconst platforms = [\n"
        js += ",\n".join("  { x: %d, y: %d, w: %d, h: %d }" % p for p in plats) + "\n];\n"
        if S["coins"]:
            js += "const scoreEl = document.getElementById('score');\nconst coins = [\n"
            js += ",\n".join("  { x: %d, y: %d, taken: false }" % (p[0] + p[2] // 2, p[1] - 20) for p in plats[1:]) + "\n];\nlet score = 0;\n"
        js += KEYS + R("""
function update() {
  player.vx = 0;
  if (keys['ArrowLeft']) player.vx = -@speed@;
  if (keys['ArrowRight']) player.vx = @speed@;
  if ((keys[' '] || keys['ArrowUp']) && player.onGround) {
    player.vy = -@jump@;
    player.onGround = false;
  }
  player.vy += @grav@;
  player.x += player.vx;
  player.y += player.vy;
  player.onGround = false;
  for (const p of platforms) {
    const overlapX = player.x < p.x + p.w && player.x + player.w > p.x;
    const wasAbove = player.y + player.h - player.vy <= p.y;
    if (overlapX && wasAbove && player.y + player.h >= p.y && player.vy >= 0) {
      player.y = p.y - player.h;
      player.vy = 0;
      player.onGround = true;
    }
  }
  player.x = Math.max(0, Math.min(W - player.w, player.x));
  if (player.y > H) {
    player.x = 30;
    player.y = 0;
    player.vy = 0;
  }
""", **S)
        js += opt(S["coins"], """  for (const c of coins) {
    if (!c.taken && Math.abs(player.x + player.w / 2 - c.x) < 20 && Math.abs(player.y + player.h / 2 - c.y) < 20) {
      c.taken = true;
      score++;
      scoreEl.textContent = score;
    }
  }
""")
        js += R("""}

function draw() {
  ctx.fillStyle = '#1b2838';
  ctx.fillRect(0, 0, W, H);
  ctx.fillStyle = '#7f8c8d';
  for (const p of platforms) {
    ctx.fillRect(p.x, p.y, p.w, p.h);
  }
""") + opt(S["coins"], """  ctx.fillStyle = '#f1c40f';
  for (const c of coins) {
    if (c.taken) continue;
    ctx.beginPath();
    ctx.arc(c.x, c.y, 8, 0, Math.PI * 2);
    ctx.fill();
  }
""") + R("  ctx.fillStyle = '@accent@';\n  ctx.fillRect(player.x, player.y, player.w, player.h);\n}\n", **S) + LOOP
        ch = [{"t": "tick", "n": 120}, {"t": "keydown", "k": "ArrowRight"}, {"t": "tick", "n": 20}, {"t": "keydown", "k": " "}, {"t": "tick", "n": 5},
              {"t": "keyup", "k": " "}, {"t": "tick", "n": 100}, {"t": "keyup", "k": "ArrowRight"}, {"t": "draw", "min": 1000}]
        return cpage(S, js, top=SCORE(S) if S["coins"] else ""), ch


# ------------------------------------------------------------------ paint
@gen("paint")
class Paint:
    T = {"ko": "그림판", "en": "Paint"}
    bases = {"ko": ["마우스로 그림을 그리는 그림판을 만들어줘", "Canvas 드로잉 앱을 만들어줘"],
             "en": ["Build a paint app where I draw with the mouse", "Create a Canvas drawing app"]}

    @staticmethod
    def spec(rng, lang):
        S = cspec(rng, lang, Paint.T)
        S["brush"] = rng.choice([2, 8, 12]) if rng.random() < 0.4 else 4
        S.update(picker=rng.random() < 0.55, slider=rng.random() < 0.4, clear=rng.random() < 0.6)
        return S

    @staticmethod
    def key(S):
        return (S["picker"], S["slider"], S["clear"], S["brush"])

    @staticmethod
    def feats(S, rng):
        f = cfeats(S)
        f.append(("색상 선택기 포함", "include a color picker") if S["picker"] else (f"선 색은 {S['accent']}", f"line color {S['accent']}"))
        f.append(("붓 굵기 슬라이더 포함", "include a brush size slider") if S["slider"] else (f"붓 굵기 {S['brush']}px", f"brush size {S['brush']}px"))
        if S["clear"]:
            f.append(("전체 지우기 버튼", "a clear button"))
        return f

    @staticmethod
    def build(S):
        top = ""
        if S["picker"] or S["slider"] or S["clear"]:
            top = '<div class="tools">\n' + opt(S["picker"], '  <input id="color" type="color" value="%s">\n' % S["accent"])
            top += opt(S["slider"], '  <input id="size" type="range" min="1" max="30" value="%d">\n' % S["brush"])
            top += opt(S["clear"], '  <button id="clear">%s</button>\n' % L(S, "지우기", "Clear")) + "</div>"
        js = """let drawing = false;
let lastX = 0;
let lastY = 0;

function position(e) {
  const rect = canvas.getBoundingClientRect();
  return { x: e.clientX - rect.left, y: e.clientY - rect.top };
}

canvas.addEventListener('mousedown', (e) => {
  drawing = true;
  const p = position(e);
  lastX = p.x;
  lastY = p.y;
});

canvas.addEventListener('mousemove', (e) => {
  if (!drawing) return;
  const p = position(e);
"""
        js += "  ctx.strokeStyle = %s;\n" % ("document.getElementById('color').value" if S["picker"] else "'%s'" % S["accent"])
        js += "  ctx.lineWidth = %s;\n" % ("Number(document.getElementById('size').value)" if S["slider"] else S["brush"])
        js += """  ctx.lineCap = 'round';
  ctx.beginPath();
  ctx.moveTo(lastX, lastY);
  ctx.lineTo(p.x, p.y);
  ctx.stroke();
  lastX = p.x;
  lastY = p.y;
});

canvas.addEventListener('mouseup', () => {
  drawing = false;
});
canvas.addEventListener('mouseleave', () => {
  drawing = false;
});
"""
        js += opt(S["clear"], "document.getElementById('clear').addEventListener('click', () => {\n  ctx.clearRect(0, 0, W, H);\n});\n")
        ch = [{"t": "mouse", "x": 20, "y": 20, "ev": ["mousemove"]}, {"t": "draw", "min": 0, "max": 0}, {"t": "mouse", "x": 20, "y": 20, "ev": ["mousedown"]},
              {"t": "mouse", "x": 80, "y": 60, "ev": ["mousemove"]}, {"t": "mouse", "x": 120, "y": 90, "ev": ["mousemove", "mouseup"]}, {"t": "draw", "min": 2}]
        if S["clear"]:
            ch.append({"t": "click", "s": "#clear"})
        return cpage(S, js, top=top, canvas_bg="#ffffff"), ch


# ------------------------------------------------------------------ game of life
@gen("life")
class Life:
    T = {"ko": "라이프 게임", "en": "Game of Life"}
    bases = {"ko": ["콘웨이의 라이프 게임을 Canvas로 만들어줘", "세포 자동자(Game of Life) 시뮬레이션을 만들어줘"],
             "en": ["Build Conway's Game of Life with Canvas", "Create a cellular automaton (Game of Life) simulation"]}

    @staticmethod
    def spec(rng, lang):
        S = cspec(rng, lang, Life.T)
        S["cell"] = rng.choice([8, 16, 20]) if rng.random() < 0.4 else 10
        S["ms"] = rng.choice([50, 300, 500]) if rng.random() < 0.4 else 150
        S.update(pause=rng.random() < 0.45, click=rng.random() < 0.4)
        return S

    @staticmethod
    def key(S):
        return (S["cell"], S["ms"], S["pause"], S["click"])

    @staticmethod
    def feats(S, rng):
        f = cfeats(S)
        if S["cell"] != 10:
            f.append((f"셀 크기 {S['cell']}px", f"cell size {S['cell']}px"))
        if S["ms"] != 150:
            f.append((f"{S['ms']}ms마다 다음 세대로", f"advance a generation every {S['ms']}ms"))
        if S["pause"]:
            f.append(("일시정지 버튼", "a pause button"))
        if S["click"]:
            f.append(("클릭으로 셀 켜고 끄기", "click to toggle cells"))
        return f

    @staticmethod
    def build(S):
        js = R("""const CELL = @cell@;
const COLS = Math.floor(W / CELL);
const ROWS = Math.floor(H / CELL);
let grid = [];
""", **S) + opt(S["pause"], "let running = true;\n") + """
for (let y = 0; y < ROWS; y++) {
  const row = [];
  for (let x = 0; x < COLS; x++) {
    row.push(Math.random() < 0.3 ? 1 : 0);
  }
  grid.push(row);
}

function countNeighbors(x, y) {
  let count = 0;
  for (let dy = -1; dy <= 1; dy++) {
    for (let dx = -1; dx <= 1; dx++) {
      if (dx === 0 && dy === 0) continue;
      const nx = (x + dx + COLS) % COLS;
      const ny = (y + dy + ROWS) % ROWS;
      count += grid[ny][nx];
    }
  }
  return count;
}

function step() {
  grid = grid.map((row, y) => row.map((cell, x) => {
    const n = countNeighbors(x, y);
    if (cell === 1 && (n === 2 || n === 3)) return 1;
    if (cell === 0 && n === 3) return 1;
    return 0;
  }));
}

function draw() {
  ctx.fillStyle = '#000000';
  ctx.fillRect(0, 0, W, H);
  ctx.fillStyle = '%s';
  for (let y = 0; y < ROWS; y++) {
    for (let x = 0; x < COLS; x++) {
      if (grid[y][x]) ctx.fillRect(x * CELL, y * CELL, CELL - 1, CELL - 1);
    }
  }
}
""".replace("%s", S["accent"])
        js += opt(S["pause"], "\ndocument.getElementById('pause').addEventListener('click', () => {\n  running = !running;\n});\n")
        js += opt(S["click"], """
canvas.addEventListener('click', (e) => {
  const rect = canvas.getBoundingClientRect();
  const x = Math.floor((e.clientX - rect.left) / CELL);
  const y = Math.floor((e.clientY - rect.top) / CELL);
  grid[y][x] = grid[y][x] ? 0 : 1;
  draw();
});
""")
        js += "\ndraw();\nsetInterval(() => {\n" + opt(S["pause"], "  if (!running) return;\n") + "  step();\n  draw();\n}, %d);\n" % S["ms"]
        ch = [{"t": "tick", "n": 200}, {"t": "draw", "min": 50}, {"t": "mouse", "x": 33, "y": 33, "ev": ["click"]}]
        if S["pause"]:
            ch += [{"t": "click", "s": "#pause"}, {"t": "tick", "n": 60}]
        return cpage(S, js, top='<button id="pause">%s</button>' % L(S, "일시정지", "Pause") if S["pause"] else ""), ch


# ------------------------------------------------------------------ shooter
@gen("shooter")
class Shooter:
    T = {"ko": "슈팅 게임", "en": "Space Shooter"}
    bases = {"ko": ["스페이스바로 총알을 쏴서 적을 맞히는 슈팅 게임을 만들어줘", "스페이스 인베이더 같은 Canvas 슈팅 게임을 만들어줘"],
             "en": ["Build a shooter where the space bar fires bullets at enemies", "Create a Space Invaders style Canvas game"]}

    @staticmethod
    def spec(rng, lang):
        S = cspec(rng, lang, Shooter.T)
        S["rows"] = rng.choice([2, 4, 5]) if rng.random() < 0.5 else 3
        S["espeed"] = rng.choice([2, 3]) if rng.random() < 0.4 else 1
        return S

    @staticmethod
    def key(S):
        return (S["rows"], S["espeed"], S["accent"] != "#3498db")

    @staticmethod
    def feats(S, rng):
        f = cfeats(S) + [("좌우 방향키로 이동", "move with the left and right arrow keys"), ("점수 표시", "show the score")]
        if S["rows"] != 3:
            f.append((f"적 {S['rows']}줄", f"{S['rows']} rows of enemies"))
        if S["espeed"] != 1:
            f.append((f"적 이동 속도 {S['espeed']}", f"enemy speed {S['espeed']}"))
        if S["accent"] != "#3498db":
            f.append((f"플레이어 색은 {S['accent']}", f"player color {S['accent']}"))
        return f

    @staticmethod
    def build(S):
        cols = (S["W"] - 80) // 60
        js = R("""const scoreEl = document.getElementById('score');
const player = { x: W / 2 - 20, y: H - 30, w: 40, h: 15 };
let bullets = [];
let enemies = [];
let direction = 1;
let score = 0;
let over = false;
const keys = {};

for (let r = 0; r < @rows@; r++) {
  for (let c = 0; c < @cols@; c++) {
    enemies.push({ x: 40 + c * 60, y: 30 + r * 40, w: 30, h: 20, dead: false });
  }
}

document.addEventListener('keydown', (e) => {
  keys[e.key] = true;
  if (e.key === ' ' && !over) {
    bullets.push({ x: player.x + player.w / 2 - 2, y: player.y, w: 4, h: 10, dead: false });
  }
});
document.addEventListener('keyup', (e) => {
  keys[e.key] = false;
});

function hit(a, b) {
  return a.x < b.x + b.w && a.x + a.w > b.x && a.y < b.y + b.h && a.y + a.h > b.y;
}

function update() {
  if (over) return;
  if (keys['ArrowLeft']) player.x -= 5;
  if (keys['ArrowRight']) player.x += 5;
  player.x = Math.max(0, Math.min(W - player.w, player.x));
  for (const b of bullets) {
    b.y -= 8;
    if (b.y < -10) b.dead = true;
  }
  let edge = false;
  for (const e of enemies) {
    e.x += @espeed@ * direction;
    if (e.x < 0 || e.x + e.w > W) edge = true;
  }
  if (edge) {
    direction = -direction;
    for (const e of enemies) e.y += 15;
  }
  for (const b of bullets) {
    for (const e of enemies) {
      if (!b.dead && !e.dead && hit(b, e)) {
        b.dead = true;
        e.dead = true;
        score += 10;
        scoreEl.textContent = score;
      }
    }
  }
  bullets = bullets.filter((b) => !b.dead);
  enemies = enemies.filter((e) => !e.dead);
  if (enemies.length === 0 || enemies.some((e) => e.y + e.h >= player.y)) over = true;
}

function draw() {
  ctx.fillStyle = '#000000';
  ctx.fillRect(0, 0, W, H);
  ctx.fillStyle = '@accent@';
  ctx.fillRect(player.x, player.y, player.w, player.h);
  ctx.fillStyle = '#f1c40f';
  for (const b of bullets) ctx.fillRect(b.x, b.y, b.w, b.h);
  ctx.fillStyle = '#e74c3c';
  for (const e of enemies) ctx.fillRect(e.x, e.y, e.w, e.h);
  if (over) {
    ctx.fillStyle = '#ffffff';
    ctx.font = '32px sans-serif';
    ctx.fillText(enemies.length === 0 ? 'You Win' : 'Game Over', W / 2 - 80, H / 2);
  }
}
""", cols=cols, **S) + LOOP
        ch = [{"t": "sel", "s": "#score"}, {"t": "tick", "n": 10}]
        for _ in range(6):
            ch += [{"t": "key", "k": " "}, {"t": "tick", "n": 12}]
        ch += [{"t": "keydown", "k": "ArrowLeft"}, {"t": "tick", "n": 200}, {"t": "draw", "min": 500}]
        return cpage(S, js, top=SCORE(S)), ch


# ------------------------------------------------------------------ 3D wireframe (벡터·행렬·투영)
@gen("cube3d")
class Cube3D:
    T = {"ko": "3D 와이어프레임", "en": "3D Wireframe"}
    bases = {"ko": ["2D 캔버스에 회전하는 3D 와이어프레임 도형을 그려줘", "원근 투영으로 회전하는 3D 도형을 Canvas로 만들어줘"],
             "en": ["Draw a rotating 3D wireframe shape on a 2D canvas", "Create a rotating 3D shape with perspective projection using Canvas"]}

    @staticmethod
    def spec(rng, lang):
        S = cspec(rng, lang, Cube3D.T)
        S["shape"] = "pyramid" if rng.random() < 0.4 else "cube"
        S["speed"] = rng.choice([0.01, 0.04, 0.05]) if rng.random() < 0.45 else 0.02
        S["size"] = rng.choice([60, 140]) if rng.random() < 0.4 else 100
        S["dots"] = rng.random() < 0.35
        return S

    @staticmethod
    def key(S):
        return (S["shape"], S["speed"], S["size"], S["dots"])

    @staticmethod
    def feats(S, rng):
        f = cfeats(S) + [("도형은 피라미드", "the shape is a pyramid") if S["shape"] == "pyramid" else ("도형은 정육면체", "the shape is a cube")]
        if S["speed"] != 0.02:
            f.append((f"회전 속도 {S['speed']}", f"rotation speed {S['speed']}"))
        if S["size"] != 100:
            f.append((f"크기 {S['size']}", f"size {S['size']}"))
        if S["dots"]:
            f.append(("꼭짓점에 점 표시", "draw dots at the vertices"))
        if S["accent"] != "#3498db":
            f.append((f"선 색은 {S['accent']}", f"line color {S['accent']}"))
        return f

    @staticmethod
    def build(S):
        if S["shape"] == "cube":
            js = """const vertices = [
  [-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
  [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]
];
const edges = [
  [0, 1], [1, 2], [2, 3], [3, 0],
  [4, 5], [5, 6], [6, 7], [7, 4],
  [0, 4], [1, 5], [2, 6], [3, 7]
];
"""
            ne = 12
        else:
            js = """const vertices = [
  [-1, 1, -1], [1, 1, -1], [1, 1, 1], [-1, 1, 1], [0, -1, 0]
];
const edges = [
  [0, 1], [1, 2], [2, 3], [3, 0],
  [0, 4], [1, 4], [2, 4], [3, 4]
];
"""
            ne = 8
        js += R("""let angle = 0;

function rotate(v, a) {
  const cos = Math.cos(a);
  const sin = Math.sin(a);
  const x = v[0] * cos - v[2] * sin;
  const z = v[0] * sin + v[2] * cos;
  const y = v[1] * cos - z * sin;
  const z2 = v[1] * sin + z * cos;
  return [x, y, z2];
}

function project(v) {
  const scale = 4 / (4 + v[2]);
  return [W / 2 + v[0] * @size@ * scale, H / 2 + v[1] * @size@ * scale];
}

function loop() {
  ctx.fillStyle = '#000000';
  ctx.fillRect(0, 0, W, H);
  const points = vertices.map((v) => project(rotate(v, angle)));
  ctx.strokeStyle = '@accent@';
  ctx.lineWidth = 2;
  for (const [a, b] of edges) {
    ctx.beginPath();
    ctx.moveTo(points[a][0], points[a][1]);
    ctx.lineTo(points[b][0], points[b][1]);
    ctx.stroke();
  }
""", **S)
        js += opt(S["dots"], """  ctx.fillStyle = '#ffffff';
  for (const p of points) {
    ctx.beginPath();
    ctx.arc(p[0], p[1], 4, 0, Math.PI * 2);
    ctx.fill();
  }
""")
        js += "  angle += %s;\n  requestAnimationFrame(loop);\n}\n\nloop();\n" % S["speed"]
        return cpage(S, js), [{"t": "tick", "n": 30}, {"t": "draw", "min": 60 * (ne + 1)}]


# ------------------------------------------------------------------ sine wave
@gen("wave")
class Wave:
    T = {"ko": "사인파", "en": "Sine Wave"}
    bases = {"ko": ["움직이는 사인파 애니메이션을 Canvas로 만들어줘", "물결처럼 흐르는 파형을 그려줘"],
             "en": ["Create a moving sine wave animation with Canvas", "Draw a flowing wave form"]}

    @staticmethod
    def spec(rng, lang):
        S = cspec(rng, lang, Wave.T)
        S["amp"] = rng.choice([30, 80, 120]) if rng.random() < 0.45 else 50
        S["freq"] = rng.choice([0.01, 0.05]) if rng.random() < 0.4 else 0.02
        S["count"] = rng.choice([2, 3, 5]) if rng.random() < 0.4 else 1
        return S

    @staticmethod
    def key(S):
        return (S["amp"], S["freq"], S["count"])

    @staticmethod
    def feats(S, rng):
        f = cfeats(S)
        if S["amp"] != 50:
            f.append((f"진폭 {S['amp']}", f"amplitude {S['amp']}"))
        if S["freq"] != 0.02:
            f.append((f"주파수 {S['freq']}", f"frequency {S['freq']}"))
        if S["count"] != 1:
            f.append((f"파형 {S['count']}개를 겹쳐서", f"{S['count']} overlapping waves"))
        if S["accent"] != "#3498db":
            f.append((f"선 색은 {S['accent']}", f"line color {S['accent']}"))
        return f

    @staticmethod
    def build(S):
        js = R("""let t = 0;

function loop() {
  ctx.fillStyle = '#000000';
  ctx.fillRect(0, 0, W, H);
  ctx.strokeStyle = '@accent@';
  ctx.lineWidth = 2;
  for (let k = 0; k < @count@; k++) {
    ctx.beginPath();
    for (let x = 0; x <= W; x += 2) {
      const y = H / 2 + Math.sin(x * @freq@ + t + k * 1.5) * @amp@;
      if (x === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.stroke();
  }
  t += 0.05;
  requestAnimationFrame(loop);
}

loop();
""", **S)
        return cpage(S, js), [{"t": "tick", "n": 30}, {"t": "draw", "min": 60 * (S["count"] + 1)}]


# ------------------------------------------------------------------ top-down movement + AABB collision
@gen("topdown")
class TopDown:
    T = {"ko": "탑다운 이동", "en": "Top-down Movement"}
    bases = {"ko": ["위에서 내려다보는 시점으로 캐릭터가 벽에 막히며 움직이는 게임을 만들어줘", "탑다운 RPG처럼 캐릭터를 움직이고 벽과 충돌 처리하는 Canvas 예제를 만들어줘"],
             "en": ["Build a top-down game where a character moves and is blocked by walls", "Create a Canvas example with top-down RPG movement and wall collision"]}

    @staticmethod
    def spec(rng, lang):
        S = cspec(rng, lang, TopDown.T)
        S["ctrl"] = "arrows" if rng.random() < 0.4 else "wasd"
        S["speed"] = rng.choice([2, 5]) if rng.random() < 0.4 else 3
        S["coins"] = rng.random() < 0.5
        return S

    @staticmethod
    def key(S):
        return (S["ctrl"], S["speed"], S["coins"])

    @staticmethod
    def feats(S, rng):
        f = cfeats(S) + [("방향키로 이동", "move with the arrow keys") if S["ctrl"] == "arrows" else ("WASD 키로 이동", "move with WASD")]
        if S["speed"] != 3:
            f.append((f"이동 속도 {S['speed']}", f"move speed {S['speed']}"))
        if S["coins"]:
            f.append(("동전을 먹으면 점수 증가", "collect coins to score"))
        if S["accent"] != "#3498db":
            f.append((f"캐릭터 색은 {S['accent']}", f"character color {S['accent']}"))
        return f

    @staticmethod
    def build(S):
        W, H = S["W"], S["H"]
        k = {"arrows": ("ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"), "wasd": ("w", "s", "a", "d")}[S["ctrl"]]
        walls = [(int(W * 0.25), 0, 20, int(H * 0.6)), (int(W * 0.5), int(H * 0.4), 20, H - int(H * 0.4)), (int(W * 0.7), int(H * 0.25), int(W * 0.2), 20)]
        js = "const player = { x: 20, y: 20, w: 24, h: 24 };\nconst walls = [\n" + ",\n".join("  { x: %d, y: %d, w: %d, h: %d }" % w for w in walls) + "\n];\n"
        if S["coins"]:
            cs = [(int(W * 0.12), int(H * 0.8)), (int(W * 0.38), int(H * 0.2)), (int(W * 0.62), int(H * 0.7)), (int(W * 0.88), int(H * 0.12))]
            js += "const scoreEl = document.getElementById('score');\nconst coins = [\n" + ",\n".join("  { x: %d, y: %d, w: 12, h: 12, taken: false }" % c for c in cs) + "\n];\nlet score = 0;\n"
        js += KEYS + R("""
function overlaps(a, b) {
  return a.x < b.x + b.w && a.x + a.w > b.x && a.y < b.y + b.h && a.y + a.h > b.y;
}

function update() {
  let dx = 0;
  let dy = 0;
  if (keys['@u@']) dy -= @speed@;
  if (keys['@d@']) dy += @speed@;
  if (keys['@l@']) dx -= @speed@;
  if (keys['@r@']) dx += @speed@;
  player.x += dx;
  if (walls.some((w) => overlaps(player, w))) player.x -= dx;
  player.y += dy;
  if (walls.some((w) => overlaps(player, w))) player.y -= dy;
  player.x = Math.max(0, Math.min(W - player.w, player.x));
  player.y = Math.max(0, Math.min(H - player.h, player.y));
""", u=k[0], d=k[1], l=k[2], r=k[3], speed=S["speed"])
        js += opt(S["coins"], """  for (const c of coins) {
    if (!c.taken && overlaps(player, c)) {
      c.taken = true;
      score++;
      scoreEl.textContent = score;
    }
  }
""")
        js += "}\n\nfunction draw() {\n  ctx.fillStyle = '#1e272e';\n  ctx.fillRect(0, 0, W, H);\n  ctx.fillStyle = '#7f8c8d';\n  for (const w of walls) ctx.fillRect(w.x, w.y, w.w, w.h);\n"
        js += opt(S["coins"], "  ctx.fillStyle = '#f1c40f';\n  for (const c of coins) {\n    if (!c.taken) ctx.fillRect(c.x, c.y, c.w, c.h);\n  }\n")
        js += "  ctx.fillStyle = '%s';\n  ctx.fillRect(player.x, player.y, player.w, player.h);\n}\n" % S["accent"] + LOOP
        ch = [{"t": "keydown", "k": k[3]}, {"t": "tick", "n": 120}, {"t": "keyup", "k": k[3]}, {"t": "keydown", "k": k[1]}, {"t": "tick", "n": 150},
              {"t": "keyup", "k": k[1]}, {"t": "draw", "min": 1000}]
        if S["coins"]:
            ch.append({"t": "sel", "s": "#score"})
        return cpage(S, js, top=SCORE(S) if S["coins"] else ""), ch


# ================================================================== WebGL
def hex_rgb(h):
    return tuple(round(int(h[i:i + 2], 16) / 255, 2) for i in (1, 3, 5))


GL_SHADER_FN = """
function createShader(type, source) {
  const shader = gl.createShader(type);
  gl.shaderSource(shader, source);
  gl.compileShader(shader);
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
    console.error(gl.getShaderInfoLog(shader));
  }
  return shader;
}

const program = gl.createProgram();
gl.attachShader(program, createShader(gl.VERTEX_SHADER, vsSource));
gl.attachShader(program, createShader(gl.FRAGMENT_SHADER, fsSource));
gl.linkProgram(program);
gl.useProgram(program);
"""


@gen("glshape")
class GLShape:
    T = {"ko": "WebGL 도형", "en": "WebGL Shape"}
    bases = {"ko": ["WebGL로 도형을 그려줘", "WebGL 셰이더로 화면에 도형을 렌더링하는 예제를 만들어줘"],
             "en": ["Draw a shape with WebGL", "Create an example that renders a shape with WebGL shaders"]}

    @staticmethod
    def spec(rng, lang):
        S = cspec(rng, lang, GLShape.T)
        S["shape"] = "square" if rng.random() < 0.45 else "triangle"
        S["solid"] = S["accent"] != "#3498db"
        S["rotate"] = rng.choice([1, 2, 3]) if rng.random() < 0.5 else 0
        S["bg"] = rng.choice(["#ffffff", "#34495e"]) if rng.random() < 0.3 else "#000000"
        return S

    @staticmethod
    def key(S):
        return (S["shape"], S["solid"], S["rotate"], S["bg"])

    @staticmethod
    def feats(S, rng):
        f = cfeats(S) + [("도형은 사각형", "the shape is a square") if S["shape"] == "square" else ("도형은 삼각형", "the shape is a triangle")]
        f.append((f"도형 색은 {S['accent']} 단색", f"solid color {S['accent']}") if S["solid"] else ("꼭짓점마다 다른 색(그라데이션)", "a different color at each vertex"))
        if S["rotate"]:
            f.append((f"회전 애니메이션(속도 {S['rotate']})", f"rotate it (speed {S['rotate']})"))
        if S["bg"] != "#000000":
            f.append((f"배경색 {S['bg']}", f"background {S['bg']}"))
        return f

    @staticmethod
    def build(S):
        rot = S["rotate"]
        js = "\nconst vsSource = `\nattribute vec2 a_position;\nattribute vec3 a_color;\n" + opt(rot, "uniform float u_angle;\n") + "varying vec3 v_color;\nvoid main() {\n"
        js += opt(rot, "  float c = cos(u_angle);\n  float s = sin(u_angle);\n  vec2 p = vec2(a_position.x * c - a_position.y * s, a_position.x * s + a_position.y * c);\n  gl_Position = vec4(p, 0.0, 1.0);\n",
                  "  gl_Position = vec4(a_position, 0.0, 1.0);\n")
        js += "  v_color = a_color;\n}\n`;\n\nconst fsSource = `\nprecision mediump float;\nvarying vec3 v_color;\nvoid main() {\n  gl_FragColor = vec4(v_color, 1.0);\n}\n`;\n" + GL_SHADER_FN
        pts = [(0.0, 0.6), (-0.6, -0.6), (0.6, -0.6)] if S["shape"] == "triangle" else [(-0.5, -0.5), (0.5, -0.5), (-0.5, 0.5), (0.5, 0.5)]
        rainbow = [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), (1.0, 1.0, 0.0)]
        js += "\nconst data = new Float32Array([\n"
        for i, p in enumerate(pts):
            c = hex_rgb(S["accent"]) if S["solid"] else rainbow[i]
            js += "  %s, %s, %s, %s, %s,\n" % (p[0], p[1], c[0], c[1], c[2])
        js = js.rstrip(",\n") + "\n]);\n"
        bg = hex_rgb(S["bg"])
        mode, n = ("gl.TRIANGLES", 3) if S["shape"] == "triangle" else ("gl.TRIANGLE_STRIP", 4)
        js += """const buffer = gl.createBuffer();
gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);

const positionLoc = gl.getAttribLocation(program, 'a_position');
const colorLoc = gl.getAttribLocation(program, 'a_color');
gl.enableVertexAttribArray(positionLoc);
gl.vertexAttribPointer(positionLoc, 2, gl.FLOAT, false, 20, 0);
gl.enableVertexAttribArray(colorLoc);
gl.vertexAttribPointer(colorLoc, 3, gl.FLOAT, false, 20, 8);
"""
        draw = "gl.clearColor(%s, %s, %s, 1.0);\n@gl.clear(gl.COLOR_BUFFER_BIT);\n@gl.drawArrays(%s, 0, %d);\n" % (bg[0], bg[1], bg[2], mode, n)
        if rot:
            js += "const angleLoc = gl.getUniformLocation(program, 'u_angle');\n\nfunction render(time) {\n  gl.uniform1f(angleLoc, time * 0.001 * %d);\n  " % rot
            js += draw.replace("@", "  ") + "  requestAnimationFrame(render);\n}\n\nrequestAnimationFrame(render);\n"
        else:
            js += "\n" + draw.replace("@", "")
        ch = [{"t": "tick", "n": 20}, {"t": "draw", "min": 15 if rot else 1}]
        return cpage(S, js, gl="webgl"), ch


@gen("glcube")
class GLCube:
    T = {"ko": "WebGL2 큐브", "en": "WebGL2 Cube"}
    bases = {"ko": ["WebGL2로 회전하는 3D 큐브를 렌더링해줘", "WebGL2와 행렬 연산으로 회전하는 정육면체를 만들어줘"],
             "en": ["Render a rotating 3D cube with WebGL2", "Create a spinning cube using WebGL2 and matrix math"]}

    @staticmethod
    def spec(rng, lang):
        S = cspec(rng, lang, GLCube.T, p_accent=0)
        S["speed"] = rng.choice([0.5, 2, 3]) if rng.random() < 0.45 else 1
        S["fov"] = rng.choice([45, 75, 90]) if rng.random() < 0.45 else 60
        S["dist"] = rng.choice([4, 8, 10]) if rng.random() < 0.4 else 6
        S["yonly"] = rng.random() < 0.35
        return S

    @staticmethod
    def key(S):
        return (S["speed"], S["fov"], S["dist"], S["yonly"])

    @staticmethod
    def feats(S, rng):
        f = cfeats(S) + [("면마다 다른 색", "a different color on each face"), ("깊이 테스트 사용", "enable depth testing")]
        if S["speed"] != 1:
            f.append((f"회전 속도 {S['speed']}", f"rotation speed {S['speed']}"))
        if S["fov"] != 60:
            f.append((f"시야각 {S['fov']}도", f"{S['fov']} degree field of view"))
        if S["dist"] != 6:
            f.append((f"카메라 거리 {S['dist']}", f"camera distance {S['dist']}"))
        if S["yonly"]:
            f.append(("Y축으로만 회전", "rotate around the Y axis only"))
        return f

    @staticmethod
    def build(S):
        js = """
const vsSource = `#version 300 es
in vec3 a_position;
in vec3 a_color;
uniform mat4 u_matrix;
out vec3 v_color;
void main() {
  gl_Position = u_matrix * vec4(a_position, 1.0);
  v_color = a_color;
}
`;

const fsSource = `#version 300 es
precision mediump float;
in vec3 v_color;
out vec4 outColor;
void main() {
  outColor = vec4(v_color, 1.0);
}
`;
""" + GL_SHADER_FN + """
const corners = [
  [-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
  [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]
];
const faces = [[0, 1, 2, 3], [5, 4, 7, 6], [4, 0, 3, 7], [1, 5, 6, 2], [3, 2, 6, 7], [4, 5, 1, 0]];
const faceColors = [[1, 0, 0], [0, 1, 0], [0, 0, 1], [1, 1, 0], [1, 0, 1], [0, 1, 1]];
const positions = [];
const colors = [];
faces.forEach((face, i) => {
  for (const k of [0, 1, 2, 0, 2, 3]) {
    positions.push(...corners[face[k]]);
    colors.push(...faceColors[i]);
  }
});

function setAttribute(name, values) {
  const buffer = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(values), gl.STATIC_DRAW);
  const loc = gl.getAttribLocation(program, name);
  gl.enableVertexAttribArray(loc);
  gl.vertexAttribPointer(loc, 3, gl.FLOAT, false, 0, 0);
}

setAttribute('a_position', positions);
setAttribute('a_color', colors);

function perspective(fov, aspect, near, far) {
  const f = 1 / Math.tan(fov / 2);
  return [f / aspect, 0, 0, 0, 0, f, 0, 0, 0, 0, (far + near) / (near - far), -1, 0, 0, (2 * far * near) / (near - far), 0];
}

function multiply(a, b) {
  const out = new Array(16).fill(0);
  for (let col = 0; col < 4; col++) {
    for (let row = 0; row < 4; row++) {
      for (let k = 0; k < 4; k++) {
        out[col * 4 + row] += a[k * 4 + row] * b[col * 4 + k];
      }
    }
  }
  return out;
}

function translation(x, y, z) {
  return [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1];
}

function rotationY(t) {
  const c = Math.cos(t);
  const s = Math.sin(t);
  return [c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, 0, 0, 0, 1];
}
"""
        js += opt(not S["yonly"], """
function rotationX(t) {
  const c = Math.cos(t);
  const s = Math.sin(t);
  return [1, 0, 0, 0, 0, c, s, 0, 0, -s, c, 0, 0, 0, 0, 1];
}
""")
        js += R("""
const matrixLoc = gl.getUniformLocation(program, 'u_matrix');
gl.enable(gl.DEPTH_TEST);

function render(time) {
  const t = time * 0.001 * @speed@;
  const projection = perspective((@fov@ * Math.PI) / 180, W / H, 0.1, 100);
  const model = @model@;
  const matrix = multiply(projection, multiply(translation(0, 0, -@dist@), model));
  gl.uniformMatrix4fv(matrixLoc, false, new Float32Array(matrix));
  gl.clearColor(0.05, 0.05, 0.1, 1.0);
  gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  gl.drawArrays(gl.TRIANGLES, 0, 36);
  requestAnimationFrame(render);
}

requestAnimationFrame(render);
""", model="rotationY(t)" if S["yonly"] else "multiply(rotationY(t), rotationX(t * 0.7))", **S)
        return cpage(S, js, gl="webgl2"), [{"t": "tick", "n": 20}, {"t": "draw", "min": 15}]


EFFECTS = {
    "plasma": (("플라즈마 효과", "a plasma effect"), """  float v = sin(uv.x * 10.0 + u_time) + sin(uv.y * 10.0 + u_time * 1.3) + sin((uv.x + uv.y) * 10.0);
  gl_FragColor = vec4(0.5 + 0.5 * sin(v), 0.5 + 0.5 * sin(v + 2.0), 0.5 + 0.5 * sin(v + 4.0), 1.0);"""),
    "rings": (("퍼져 나가는 동심원 무늬", "expanding concentric rings"), """  float d = distance(uv, vec2(0.5));
  float c = 0.5 + 0.5 * sin(d * @n@.0 - u_time * 3.0);
  gl_FragColor = vec4(vec3(c) * vec3(@rgb@), 1.0);"""),
    "stripes": (("움직이는 줄무늬", "moving stripes"), """  float c = step(0.5, fract(uv.x * @n@.0 + u_time * 0.5));
  gl_FragColor = vec4(vec3(c) * vec3(@rgb@), 1.0);"""),
    "gradient": (("시간에 따라 변하는 그라데이션", "a gradient that changes over time"), """  gl_FragColor = vec4(uv.x, uv.y, 0.5 + 0.5 * sin(u_time), 1.0);"""),
    "checker": (("체커보드 무늬", "a checkerboard pattern"), """  vec2 g = floor(uv * @n@.0);
  float c = mod(g.x + g.y, 2.0);
  gl_FragColor = vec4(vec3(c) * vec3(@rgb@), 1.0);"""),
}


@gen("shader")
class Shader:
    T = {"ko": "GLSL 셰이더", "en": "GLSL Shader"}
    bases = {"ko": ["GLSL 프래그먼트 셰이더로 화면 전체에 효과를 그려줘", "WebGL과 GLSL 셰이더로 애니메이션 배경을 만들어줘"],
             "en": ["Draw a full-screen effect with a GLSL fragment shader", "Create an animated background with WebGL and a GLSL shader"]}

    @staticmethod
    def spec(rng, lang):
        S = cspec(rng, lang, Shader.T)
        S["fx"] = rng.choice(list(EFFECTS))
        S["n"] = rng.choice([4, 8, 20, 40]) if rng.random() < 0.5 else 10
        return S

    @staticmethod
    def key(S):
        return (S["fx"], S["n"], S["accent"] != "#3498db")

    @staticmethod
    def feats(S, rng):
        f = cfeats(S) + [EFFECTS[S["fx"]][0]]
        if S["fx"] in ("rings", "stripes", "checker"):
            if S["n"] != 10:
                f.append((f"무늬 개수(밀도) {S['n']}", f"pattern density {S['n']}"))
            if S["accent"] != "#3498db":
                f.append((f"색은 {S['accent']}", f"color {S['accent']}"))
        return f

    @staticmethod
    def build(S):
        rgb = "%s, %s, %s" % (hex_rgb(S["accent"]) if S["accent"] != "#3498db" else (1.0, 1.0, 1.0))
        body = EFFECTS[S["fx"]][1].replace("@n@", str(S["n"])).replace("@rgb@", rgb)
        js = """
const vsSource = `
attribute vec2 a_position;
void main() {
  gl_Position = vec4(a_position, 0.0, 1.0);
}
`;

const fsSource = `
precision mediump float;
uniform float u_time;
uniform vec2 u_resolution;
void main() {
  vec2 uv = gl_FragCoord.xy / u_resolution;
""" + body + "\n}\n`;\n" + GL_SHADER_FN + """
const buffer = gl.createBuffer();
gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
const positionLoc = gl.getAttribLocation(program, 'a_position');
gl.enableVertexAttribArray(positionLoc);
gl.vertexAttribPointer(positionLoc, 2, gl.FLOAT, false, 0, 0);

const timeLoc = gl.getUniformLocation(program, 'u_time');
const resolutionLoc = gl.getUniformLocation(program, 'u_resolution');

function render(time) {
  gl.uniform1f(timeLoc, time * 0.001);
  gl.uniform2f(resolutionLoc, W, H);
  gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  requestAnimationFrame(render);
}

requestAnimationFrame(render);
"""
        return cpage(S, js, gl="webgl"), [{"t": "tick", "n": 20}, {"t": "draw", "min": 15}]
