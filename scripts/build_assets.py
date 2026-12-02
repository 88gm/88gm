"""Gera os SVGs do README do perfil (pasta assets/).

Uso:
    pip install fonttools brotli
    python scripts/build_assets.py

Para atualizar a carreira, os textos ou as cores, edite as constantes do topo e rode de novo.

Por que SVG gerado em vez de widgets prontos:
- nada depende do servidor de terceiros (o github-readme-stats público vive fora do ar);
- as fontes vão embutidas e reduzidas só aos caracteres usados.

Por que cada imagem tem três versões:
- `-dark` e `-light` para desktop, escolhidas por `prefers-color-scheme` no <picture>;
- `-mobile`, escolhida só por largura, que resolve o tema sozinha com CSS interno. O GitHub
  reescreve os <source> que citam prefers-color-scheme quando a pessoa fixa um tema, e nessa
  reescrita a condição de largura se perde. Por isso largura e tema nunca dividem a mesma query.
"""

from __future__ import annotations

import base64
import io
import logging
import math
import random
from dataclasses import dataclass
from datetime import date
from html import escape
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

logging.getLogger("fontTools").setLevel(logging.ERROR)  # avisa de uma tabela que não usamos

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FONTS = Path(__file__).resolve().parent / "fonts"

# --------------------------------------------------------------------------- conteúdo

TODAY = date.today()
NOW = TODAY.year + TODAY.timetuple().tm_yday / 366  # ano decimal: o span aberto cresce a cada build
AXIS = (2019, TODAY.year + 1)


@dataclass(frozen=True)
class Span:
    """Um emprego, desenhado como um span de trace. Datas em ano decimal."""

    company: str
    role: str
    start: float
    end: float
    stack: str
    live: bool = False


CAREER = [
    Span("Target Work", "Estágio e Júnior Fullstack", 2019.5, 2020.8, "C#, React, RabbitMQ"),
    Span("CPQi", "Analista, pagamentos do BTG Pactual", 2020.8, 2022.0, ".NET Core, Lambda, SQS, Datadog"),
    Span("CI&T", "Fullstack", 2022.0, 2024.5, ".NET Core, Angular, AWS"),
    Span("CI&T", "Analista de Sistemas Sênior", 2024.2, 2026.2, "Lambda, GitHub Actions, SQL"),
    Span("CI&T", "AI Engineer", 2026.2, NOW, "Claude, MCP, evals, harness", live=True),
]

# Certificações viram "span events" na linha de AI Engineer.
EVENTS = [(2026.22, "AI para Devs"), (2026.59, "Claude Certified Architect")]

# Na ordem em que o sinal percorre o loop.
STATIONS = [
    ("spec", "o contrato"),
    ("rules", "o que vale sempre"),
    ("skills", "sob demanda"),
    ("modelo", "raciocina"),
    ("hooks", "a trava"),
    ("tools + MCP", "as mãos"),
    ("subagents", "contexto isolado"),
    ("traces", "o que aconteceu"),
    ("evals", "ficou bom mesmo?"),
]
MODEL_INDEX = 3

BUTTONS = {"linkedin": "LinkedIn", "site": "Site", "credencial": "Claude Certified Architect"}

# Trecho real de 88gm/arize-phoenix-poc/01-agentic-loop-clima. É a textura da montanha.
RUN_AGENT = """
def run_agent(user_message: str, max_iterations: int = 5) -> str:
 with tracer.start_as_current_span("run_agent") as span:
 span.set_attribute(SpanAttributes.INPUT_VALUE, user_message)
 messages = [{"role": "user", "content": user_message}]
 for _ in range(max_iterations):
 response = client.messages.create(model=MODEL, max_tokens=4096, tools=TOOLS, messages=messages)
 if response.stop_reason != "tool_use":
 final_text = "".join(block.text for block in response.content if block.type == "text")
 span.set_attribute(SpanAttributes.OUTPUT_VALUE, final_text)
 span.set_status(Status(StatusCode.OK))
 return final_text
 messages.append({"role": "assistant", "content": response.content})
 tool_results = []
 for block in response.content:
 if block.type != "tool_use": continue
 result = TOOL_FUNCTIONS[block.name](**block.input)
 tool_results.append({"type": "tool_result", "tool_use_id": block.id, "content": json.dumps(result)})
 messages.append({"role": "user", "content": tool_results})
"""

# --------------------------------------------------------------------------- tema

# Madrugada na serra (dark) e manhã de neblina (light). O âmbar é o mesmo do site pessoal.
PALETTES = {
    "dark": {
        "bg": "#0c1714", "edge": "#22382f", "ink": "#e4eee8", "mist": "#9fb6aa", "faint": "#6f897d",
        "line": "#22382f", "bar": "#3d7358", "accent": "#ffb000", "accent-text": "#ffb000",
        "on-accent": "#0c1714", "far": "#12241d", "rock": "#13271f",
        "m0": "#2f5647", "m1": "#467d66", "m2": "#74b593", "m3": "#e39f1a", "m4": "#ffd070",
    },
    "light": {
        "bg": "#ecf2ee", "edge": "#c3d2ca", "ink": "#12241d", "mist": "#40564b", "faint": "#5f786c",
        "line": "#c3d2ca", "bar": "#6fa389", "accent": "#ffb000", "accent-text": "#8a5200",
        "on-accent": "#12241d", "far": "#dde8e2", "rock": "#cfddd5",
        "m0": "#2c5443", "m1": "#4b7a65", "m2": "#7da392", "m3": "#bd7a00", "m4": "#e89c00",
    },
}


def theme_css(theme: str) -> str:
    def block(name: str) -> str:
        return ":root{" + "".join(f"--{k}:{v};" for k, v in PALETTES[name].items()) + "}"

    if theme == "auto":
        return block("dark") + "@media (prefers-color-scheme:light){" + block("light") + "}"
    return block(theme)


BASE_CSS = """
text{font-family:'Commit Mono',ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.d{font-family:'Departure Mono','Commit Mono',ui-monospace,Menlo,Consolas,monospace}
.b{font-weight:600}
.ink{fill:var(--ink)}.mist{fill:var(--mist)}.faint{fill:var(--faint)}.amber{fill:var(--accent-text)}
.blink{animation:blink 1.1s steps(1) infinite}
@keyframes blink{50%{opacity:0}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""

# --------------------------------------------------------------------------- SVG

ADVANCE = {"commit": 0.6, "departure": 7 / 11}  # largura de um caractere, em em


def font_face(family: str, weight: int, file: str, chars: set[str]) -> str:
    """Reduz a fonte aos caracteres usados e devolve um @font-face com ela embutida."""
    font = TTFont(FONTS / file)
    options = subset.Options(flavor="woff2", layout_features=[], hinting=False, notdef_outline=True)
    subsetter = subset.Subsetter(options)
    subsetter.populate(text="".join(sorted(chars)))
    subsetter.subset(font)
    font.flavor = "woff2"
    buffer = io.BytesIO()
    font.save(buffer)
    data = base64.b64encode(buffer.getvalue()).decode()
    return (
        f"@font-face{{font-family:'{family}';font-weight:{weight};"
        f"src:url(data:font/woff2;base64,{data}) format('woff2')}}"
    )


class Canvas:
    """Acumula elementos SVG e registra quais caracteres cada fonte precisa ter."""

    def __init__(self, width: int, height: int, title: str, theme: str) -> None:
        self.width, self.height, self.title, self.theme = width, height, title, theme
        self.body: list[str] = []
        self.defs: list[str] = []
        self.css: list[str] = []
        self.chars: dict[str, set[str]] = {"400": set(), "600": set(), "departure": set()}

    def add(self, markup: str) -> None:
        self.body.append(markup)

    def use_chars(self, font: str, text: str) -> None:
        self.chars[font].update(text)

    def text(self, x: float, y: float, value: str, size: float, cls: str = "ink", anchor: str = "start",
             extra: str = "") -> None:
        classes = cls.split()
        self.use_chars("departure" if "d" in classes else "600" if "b" in classes else "400", value)
        anchor_attr = "" if anchor == "start" else f' text-anchor="{anchor}"'
        self.add(f'<text x="{x:g}" y="{y:g}" font-size="{size:g}" class="{cls}"{anchor_attr}{extra}>'
                 f"{escape(value, quote=False)}</text>")

    def card(self) -> None:
        self.add(f'<rect x=".5" y=".5" width="{self.width - 1}" height="{self.height - 1}" rx="10" '
                 'fill="var(--bg)" stroke="var(--edge)"/>')

    def render(self) -> str:
        faces = [
            font_face("Commit Mono", 400, "CommitMono-400.woff2", self.chars["400"]) if self.chars["400"] else "",
            font_face("Commit Mono", 600, "CommitMono-600.woff2", self.chars["600"]) if self.chars["600"] else "",
            font_face("Departure Mono", 400, "DepartureMono-Regular.woff2", self.chars["departure"])
            if self.chars["departure"] else "",
        ]
        style = "".join(faces) + theme_css(self.theme) + BASE_CSS + "".join(self.css)
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.width} {self.height}" '
            f'width="{self.width}" height="{self.height}" role="img">'
            f"<title>{escape(self.title)}</title><style>{style}</style>"
            f'<defs>{"".join(self.defs)}</defs>{"".join(self.body)}</svg>\n'
        )


# --------------------------------------------------------------------------- hero

# Perfil da Serra dos Órgãos visto de Teresópolis, da esquerda para a direita:
# Escalavrado, Dedo de Deus, Cabeça de Peixe.
RIDGE = [
    (0, 376), (30, 344), (62, 310), (88, 276), (104, 246), (115, 224), (123, 219), (134, 232), (148, 258),
    (164, 272), (180, 262), (194, 244), (206, 232), (212, 214), (215, 176), (218, 136), (222, 106), (230, 88),
    (243, 81), (257, 84), (266, 97), (270, 122), (272, 152), (277, 172), (288, 178), (300, 172), (309, 182),
    (318, 206), (334, 232), (350, 236), (364, 216), (378, 194), (390, 188), (400, 198), (410, 194), (424, 214),
    (440, 232), (470, 252),
]
FAR_RIDGE = [(16, 376), (56, 318), (96, 312), (150, 250), (186, 236), (230, 262), (300, 226), (340, 198), (372, 214),
             (420, 176), (446, 168), (470, 180)]
TIP = (247, 81)
CELL_W, CELL_H = 4.8, 8.0  # uma letra de Commit Mono em corpo 8


def interpolate(points: list[tuple[float, float]], x: float) -> float:
    if x <= points[0][0]:
        return points[0][1]
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return points[-1][1]


def rock_noise(seed: int = 88):
    """Ruído de valor esticado na vertical, para parecer as fendas do granito."""
    rng = random.Random(seed)
    grid = [[rng.random() for _ in range(64)] for _ in range(64)]

    def sample(x: float, y: float) -> float:
        gx, gy = x / 11, y / 46
        ix, iy = int(gx), int(gy)
        fx, fy = gx - ix, gy - iy
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        at = lambda i, j: grid[j % 64][i % 64]
        top = at(ix, iy) * (1 - fx) + at(ix + 1, iy) * fx
        bottom = at(ix, iy + 1) * (1 - fx) + at(ix + 1, iy + 1) * fx
        return top * (1 - fy) + bottom * fy

    return sample


def mountain(canvas: Canvas, left: float, top: float, width: float, floor: float) -> None:
    """Desenha a serra com o código do run_agent. A luz vem da esquerda e pega primeiro os cumes."""
    front = [(left + x, top + y) for x, y in RIDGE]
    back = [(left + x, top + y) for x, y in FAR_RIDGE]
    path = lambda pts: "M" + "L".join(f"{x:g} {y:g}" for x, y in [*pts, (pts[-1][0], floor), (pts[0][0], floor)]) + "Z"

    canvas.defs.append(f'<clipPath id="ridge"><path d="{path(front)}"/></clipPath>')
    canvas.add(f'<path d="{path(back)}" fill="var(--far)"/><path d="{path(front)}" fill="var(--rock)"/>')
    canvas.css.append(
        ".rock{font-size:8px;white-space:pre}"
        + "".join(f".m{i}{{fill:var(--m{i})}}" for i in range(5))
        + ".m3{animation:dawn 5s ease-out backwards}.m4{animation:dawn 4s 1.2s ease-out backwards}"
        "@keyframes dawn{from{fill:var(--m1)}}"
    )

    noise = rock_noise()
    code = " ".join(RUN_AGENT.split())
    canvas.use_chars("400", code)
    cursor = 0
    rows: list[str] = []
    y = min(p[1] for p in front)
    while y < floor:
        column, run_start, cells = 0, None, []
        while left + column * CELL_W < left + width:
            x = left + column * CELL_W
            mid = x + CELL_W / 2
            depth = (y + CELL_H) - interpolate(front, mid)
            if depth > 0:
                run_start = x if run_start is None else run_start
                cells.append((code[cursor % len(code)], rock_level(front, mid, y, depth, top, noise)))
                cursor += 1
            elif cells:
                rows.append(rock_row(run_start, y, cells))
                run_start, cells = None, []
            column += 1
        if cells:
            rows.append(rock_row(run_start, y, cells))
        y += CELL_H
    canvas.add(f'<g clip-path="url(#ridge)">{"".join(rows)}</g>')


def rock_level(front, x: float, y: float, depth: float, top: float, noise) -> int:
    reach = 5 + depth * 0.22
    slope = (interpolate(front, x - reach) - interpolate(front, x + reach)) / (2 * reach)
    light = 0.42 + 0.34 * math.tanh(slope * 1.1) + 0.52 * (noise(x, y) - 0.5)
    altitude = 1 - (y - top - 80) / 260
    if light > 0.60 and altitude > 0.46:
        return 4 if light > 0.78 and altitude > 0.6 else 3
    light -= max(0.0, depth - 60) / 420
    return 2 if light > 0.52 else 1 if light > 0.3 else 0


def rock_row(x: float, y: float, cells: list[tuple[str, int]]) -> str:
    spans, index = [], 0
    while index < len(cells):
        end = index
        while end < len(cells) and cells[end][1] == cells[index][1]:
            end += 1
        chunk = escape("".join(char for char, _ in cells[index:end]), quote=False)
        spans.append(f'<tspan class="m{cells[index][1]}">{chunk}</tspan>')
        index = end
    return f'<text class="rock" xml:space="preserve" x="{x:g}" y="{y + 6.6:g}">{"".join(spans)}</text>'


def fog(canvas: Canvas, banks: list[tuple[float, float, float, float]]) -> None:
    """Neblina da serra: elipses na cor do fundo que deslizam devagar por cima da rocha."""
    canvas.defs.append(
        '<radialGradient id="fog"><stop stop-color="var(--bg)" stop-opacity=".9"/>'
        '<stop offset=".45" stop-color="var(--bg)" stop-opacity=".6"/>'
        '<stop offset="1" stop-color="var(--bg)" stop-opacity="0"/></radialGradient>'
    )
    canvas.css.append(
        ".fog{animation:drift 26s ease-in-out infinite alternate}"
        "@keyframes drift{from{transform:translateX(-40px)}to{transform:translateX(60px)}}"
    )
    canvas.add('<g clip-path="url(#ridge)">')
    for index, (cx, cy, rx, ry) in enumerate(banks):
        canvas.add(f'<ellipse class="fog" style="animation-delay:-{index * 9}s" cx="{cx:g}" cy="{cy:g}" '
                   f'rx="{rx:g}" ry="{ry:g}" fill="url(#fog)"/>')
    canvas.add("</g>")


def status_bar(canvas: Canvas, y: float) -> None:
    """Faixa do rodapé. O retângulo cobre o que sobra da montanha abaixo da linha."""
    canvas.add(f'<rect x="1" y="{y:g}" width="{canvas.width - 2}" height="{canvas.height - y - 1:g}" fill="var(--bg)"/>'
               f'<path d="M1 {y:g}H{canvas.width - 1}" stroke="var(--line)"/>')


def summit_cursor(canvas: Canvas, x: float, y: float) -> None:
    canvas.add(f'<rect class="blink" x="{x - 5:g}" y="{y - 24:g}" width="10" height="18" fill="var(--accent)"/>')


def typed_prompt(canvas: Canvas, x: float, y: float, size: float) -> None:
    command = "claude --agent gabriel"
    prompt = "$ "
    start = x + len(prompt) * size * ADVANCE["commit"]
    width = len(command) * size * ADVANCE["commit"]
    canvas.defs.append(f'<clipPath id="typed"><rect class="typed" x="{start:g}" y="{y - size:g}" '
                       f'width="{width:g}" height="{size * 1.5:g}"/></clipPath>')
    canvas.css.append(
        f".typed{{transform-box:fill-box;transform-origin:left;animation:type 1.4s .3s steps({len(command)}) backwards}}"
        "@keyframes type{from{transform:scaleX(0)}}"
    )
    canvas.text(x, y, prompt.strip(), size, "amber")
    canvas.text(start, y, command, size, "mist", extra=' clip-path="url(#typed)"')


HERO_TITLE = (
    "Gabriel Marques, AI Engineer na CI&T. Ao fundo, o Dedo de Deus visto de Teresópolis, "
    "desenhado com o código de um agente."
)


def hero_desktop(theme: str) -> str:
    c = Canvas(846, 400, HERO_TITLE, theme)
    c.defs.append('<clipPath id="frame"><rect x="1" y="1" width="844" height="398" rx="9.5"/></clipPath>')
    c.card()
    c.add('<g clip-path="url(#frame)">')
    mountain(c, left=376, top=0, width=470, floor=360)
    fog(c, [(500, 300, 150, 22), (700, 268, 130, 14), (640, 344, 230, 30)])
    summit_cursor(c, 376 + TIP[0], TIP[1])
    status_bar(c, 360)
    c.add("</g>")
    c.text(376 + TIP[0] + 36, 92, "Dedo de Deus", 12, "mist")
    c.text(376 + TIP[0] + 36, 108, "1.692 m", 12, "faint")

    typed_prompt(c, 40, 56, 14)
    c.text(37, 138, "Gabriel", 88, "d ink")
    c.text(37, 214, "Marques", 88, "d ink")
    c.text(38, 272, "AI Engineer", 44, "d amber")
    c.text(40, 308, "Faço agente de IA sair da", 15, "ink")
    c.text(40, 330, "demo e aguentar produção.", 15, "ink")

    c.text(40, 385, "CI&T", 13, "b ink")
    c.text(106, 385, "Teresópolis, RJ", 13, "mist")
    c.text(806, 385, "harness engineering, evals, MCP, SDLC com IA", 13, "mist", "end")
    return c.render()


def hero_mobile() -> str:
    c = Canvas(340, 520, HERO_TITLE, "auto")
    c.defs.append('<clipPath id="frame"><rect x="1" y="1" width="338" height="518" rx="9.5"/></clipPath>')
    c.card()
    c.add('<g clip-path="url(#frame)">')
    mountain(c, left=-76, top=202, width=470, floor=476)
    fog(c, [(90, 462, 130, 20), (270, 440, 110, 14)])
    summit_cursor(c, -76 + TIP[0], 202 + TIP[1])
    status_bar(c, 476)
    c.add("</g>")

    typed_prompt(c, 22, 38, 13)
    c.text(20, 98, "Gabriel", 66, "d ink")
    c.text(20, 155, "Marques", 66, "d ink")
    c.text(21, 198, "AI Engineer", 33, "d amber")
    c.text(22, 226, "Faço agente de IA sair da demo", 14, "ink")
    c.text(22, 246, "e aguentar produção.", 14, "ink")
    c.text(318, 296, "Dedo de Deus", 11, "mist", "end")
    c.text(318, 311, "1.692 m", 11, "faint", "end")

    c.text(22, 503, "CI&T", 13, "b ink")
    c.text(318, 503, "Teresópolis, RJ", 13, "mist", "end")
    return c.render()


# --------------------------------------------------------------------------- trace da carreira

TRACE_TITLE = "Trace da carreira: " + "; ".join(
    f"{s.role} na {s.company}, {int(s.start)} a {'hoje' if s.live else int(s.end)}" for s in CAREER
)
TRACE_CSS = """
.grow{transform-box:fill-box;transform-origin:left;animation:grow .9s cubic-bezier(.2,.8,.2,1) backwards}
@keyframes grow{from{transform:scaleX(0)}}
.ping{transform-box:fill-box;transform-origin:center;animation:ping 2.2s ease-out infinite}
@keyframes ping{from{transform:scale(1);opacity:.8}to{transform:scale(3.2);opacity:0}}
"""


def trace_bar(c: Canvas, span: Span, index: int, x0: float, x1: float, y: float, height: float) -> None:
    fill = "var(--accent)" if span.live else "var(--bar)"
    # Cópia esmaecida e parada: a barra existe mesmo se a animação não tiver começado.
    c.add(f'<rect x="{x0:.1f}" y="{y:g}" width="{x1 - x0:.1f}" height="{height:g}" rx="2" fill="{fill}" opacity=".35"/>')
    c.add(f'<rect class="grow" style="animation-delay:{0.25 + index * 0.28:.2f}s" x="{x0:.1f}" y="{y:g}" '
          f'width="{x1 - x0:.1f}" height="{height:g}" rx="2" fill="{fill}"/>')
    if span.live:
        middle = y + height / 2
        c.add(f'<circle class="ping" cx="{x1:.1f}" cy="{middle:g}" r="5" fill="var(--accent)"/>'
              f'<circle cx="{x1:.1f}" cy="{middle:g}" r="5" fill="var(--accent)" stroke="var(--bg)" stroke-width="2"/>')


def event_marker(c: Canvas, x: float, y: float, stem: float = 0) -> None:
    if stem:
        c.add(f'<path d="M{x:.1f} {y:g}v{stem:g}" stroke="var(--accent)" stroke-width="1.6"/>')
    c.add(f'<path d="M{x:.1f} {y - 5:g}l5 5-5 5-5-5z" fill="var(--bg)" stroke="var(--accent)" stroke-width="1.6"/>')


def trace_desktop(theme: str) -> str:
    row, first, live_gap = 50, 92, 22
    c = Canvas(846, first + row * len(CAREER) + live_gap + 52, TRACE_TITLE, theme)
    c.css.append(TRACE_CSS)
    c.card()
    left, right = 356, 806
    scale = lambda year: left + (year - AXIS[0]) / (AXIS[1] - AXIS[0]) * (right - left)
    bottom = first + row * len(CAREER) + live_gap - 8

    c.text(40, 44, "gabriel.carreira", 22, "d ink")
    for year in range(AXIS[0], AXIS[1]):
        c.add(f'<path d="M{scale(year):.1f} 58V{bottom}" stroke="var(--line)"/>')
        c.text(scale(year) + 5, 66, str(year), 12, "faint")

    for index, span in enumerate(CAREER):
        y = first + index * row + (live_gap if span.live else 0)
        x0, x1 = scale(span.start), scale(span.end)
        if span.live:
            c.text(39, y + 11, span.role, 33, "d amber")
        else:
            c.text(40, y + 12, span.role, 14, "b ink")
        c.text(40, y + (34 if span.live else 30), span.company, 13, "mist")
        before = span.start > 2023  # sem espaço à direita, o texto vai para a esquerda da barra
        label_x, anchor = (x1, "end") if before else (x0, "start")
        c.add(f'<rect x="{label_x - (len(span.stack) * 7.2 + 6 if before else 2):.1f}" y="{y + 18}" '
              f'width="{len(span.stack) * 7.2 + 8:.1f}" height="17" fill="var(--bg)"/>')
        c.text(label_x, y + 31, span.stack, 12, "mist", anchor)
        trace_bar(c, span, index, x0, x1, y, 14)

    live_y = first + (len(CAREER) - 1) * row + live_gap
    for year, _ in EVENTS:
        event_marker(c, scale(year), live_y - 14, stem=14)
    c.add(f'<path d="M1 {bottom + 10}H845" stroke="var(--line)"/>')
    baseline = bottom + 35
    event_marker(c, 46, baseline - 4)
    c.text(60, baseline, "certificações: " + " e ".join(name for _, name in EVENTS), 12, "mist")
    c.text(806, baseline, "span aberto, ainda rodando", 12, "amber", "end")
    return c.render()


def trace_mobile() -> str:
    row, first, live_gap = 74, 92, 14
    c = Canvas(340, first + row * len(CAREER) + live_gap + 56, TRACE_TITLE, "auto")
    c.css.append(TRACE_CSS)
    c.card()
    left, right = 22, 318
    scale = lambda year: left + (year - AXIS[0]) / (AXIS[1] - AXIS[0]) * (right - left)
    bottom = first + row * len(CAREER) + live_gap - 10

    c.text(22, 40, "gabriel.carreira", 22, "d ink")
    for year in range(AXIS[0], AXIS[1]):
        c.text(scale(year) + (0 if year == AXIS[0] else 2), 66, f"{year}" if year == AXIS[0] else f"{year % 100}", 11, "faint")

    for index, span in enumerate(CAREER):
        y = first + index * row + (live_gap if span.live else 0)
        if span.live:
            c.text(21, y + 4, span.role, 22, "d amber")
        else:
            c.text(22, y + 8, span.role, 13, "b ink")
        c.add(f'<path d="M{left} {y + 23}H{right}" stroke="var(--line)"/>')
        trace_bar(c, span, index, scale(span.start), scale(span.end), y + 17, 12)
        c.text(22, y + 46, f"{span.company}: {span.stack}", 11.5, "mist")

    live_y = first + (len(CAREER) - 1) * row + live_gap + 17
    for year, _ in EVENTS:
        event_marker(c, scale(year), live_y - 12, stem=12)
    c.add(f'<path d="M1 {bottom}H339" stroke="var(--line)"/>')
    event_marker(c, 28, bottom + 20)
    c.text(40, bottom + 24, "AI para Devs (branas.io)", 11.5, "mist")
    event_marker(c, 28, bottom + 40)
    c.text(40, bottom + 44, "Claude Certified Architect", 11.5, "mist")
    return c.render()


# --------------------------------------------------------------------------- loop do harness

LOOP_TITLE = (
    "Modelo bom é o começo. O harness é o que entrega. Loop de nove peças: "
    + ", ".join(name for name, _ in STATIONS)
    + ". Só uma delas é o modelo."
)
LOOP_SECONDS = 12


def loop_css(length: float) -> str:
    return (
        f".packet{{stroke-dasharray:26 {length - 26:.1f};animation:run {LOOP_SECONDS}s linear infinite}}"
        f"@keyframes run{{from{{stroke-dashoffset:26}}to{{stroke-dashoffset:{26 - length:.1f}}}}}"
        f".hit{{opacity:0;animation:hit {LOOP_SECONDS}s linear infinite}}"
        "@keyframes hit{0%{opacity:1}9%{opacity:0}100%{opacity:0}}"
    )


def direction(c: Canvas, x: float, y: float, down: bool) -> None:
    dy = 6 if down else -6
    c.add(f'<path d="M{x - 7:g} {y - dy / 2:g}l7 {dy}l7 {-dy}" fill="none" stroke="var(--faint)" stroke-width="2.5" '
          'stroke-linecap="round" stroke-linejoin="round"/>')


def station(c: Canvas, x: float, y: float, index: int, progress: float) -> None:
    delay = f'style="animation-delay:{progress * LOOP_SECONDS - LOOP_SECONDS:.2f}s"'
    if index == MODEL_INDEX:
        c.add(f'<rect x="{x - 11:g}" y="{y - 11:g}" width="22" height="22" rx="3" fill="var(--accent)"/>')
        return
    c.add(f'<rect x="{x - 8:g}" y="{y - 8:g}" width="16" height="16" rx="3" fill="var(--bg)" stroke="var(--bar)" '
          f'stroke-width="2"/><rect class="hit" {delay} x="{x - 8:g}" y="{y - 8:g}" width="16" height="16" rx="3" '
          'fill="var(--accent)"/>')


def loop_desktop(theme: str) -> str:
    c = Canvas(846, 336, LOOP_TITLE, theme)
    c.card()
    x0, x1, y0, y1 = 46, 800, 92, 252
    radius = (y1 - y0) / 2
    top_count = MODEL_INDEX + 2
    bottom_count = len(STATIONS) - top_count
    straight = (x1 - radius) - (x0 + radius)
    arc = math.pi * radius
    length = 2 * straight + 2 * arc
    start_x = x0 + radius
    track = (f"M{start_x:g} {y0}H{x1 - radius:g}A{radius:g} {radius:g} 0 0 1 {x1 - radius:g} {y1}"
             f"H{start_x:g}A{radius:g} {radius:g} 0 0 1 {start_x:g} {y0}Z")
    c.css.append(loop_css(length))
    c.add(f'<path d="{track}" fill="none" stroke="var(--line)" stroke-width="3"/>'
          f'<path class="packet" d="{track}" fill="none" stroke="var(--accent)" stroke-width="3" stroke-linecap="round"/>')

    direction(c, x1, (y0 + y1) / 2, down=True)
    direction(c, x0, (y0 + y1) / 2, down=False)
    for index, (name, gloss) in enumerate(STATIONS):
        model = index == MODEL_INDEX
        if index < top_count:
            offset = straight * index / (top_count - 1)
            x, y, progress = start_x + offset, y0, offset / length
            name_y, gloss_y = y - 40, y - 23
        else:
            offset = straight * (index - top_count + 0.5) / bottom_count
            x, y, progress = x1 - radius - offset, y1, (straight + arc + offset) / length
            name_y, gloss_y = y + 34, y + 51
        station(c, x, y, index, progress)
        c.text(x, name_y, name, 14, "b amber" if model else "b ink", "middle")
        c.text(x, gloss_y, gloss, 12, "mist", "middle")

    c.text(423, 166, "Modelo bom é o começo.", 22, "d mist", "middle")
    c.text(423, 196, "O harness é o que entrega.", 22, "d ink", "middle")
    return c.render()


def loop_mobile() -> str:
    step, first = 46, 130
    c = Canvas(340, first + step * (len(STATIONS) - 1) + 44, LOOP_TITLE, "auto")
    c.card()
    back_x, x, radius = 30, 74, 22
    last = first + step * (len(STATIONS) - 1)
    straight, arc = last - first, math.pi * radius
    length = 2 * straight + 2 * arc
    track = (f"M{x} {first}V{last}A{radius} {radius} 0 0 1 {back_x} {last}V{first}"
             f"A{radius} {radius} 0 0 1 {x} {first}Z")
    c.css.append(loop_css(length))
    c.text(22, 40, "Modelo bom é o começo.", 16.5, "d mist")
    c.text(22, 64, "O harness é o que entrega.", 16.5, "d ink")
    c.add(f'<path d="{track}" fill="none" stroke="var(--line)" stroke-width="3"/>'
          f'<path class="packet" d="{track}" fill="none" stroke="var(--accent)" stroke-width="3" stroke-linecap="round"/>')
    direction(c, back_x, (first + last) / 2, down=False)
    for index, (name, gloss) in enumerate(STATIONS):
        y = first + index * step
        station(c, x, y, index, (y - first) / length)
        c.text(x + 24, y + 5, name, 14, "b amber" if index == MODEL_INDEX else "b ink")
        c.text(318, y + 5, gloss, 11.5, "mist", "end")
    return c.render()


# --------------------------------------------------------------------------- botões

def button(label: str, theme: str) -> str:
    size, padding = 14, 16
    width = round(len(label) * size * ADVANCE["commit"] + padding * 2 + 18)
    c = Canvas(width, 36, label, theme)
    c.add(f'<rect x="1" y="1" width="{width - 2}" height="34" rx="6" fill="var(--bg)" stroke="var(--edge)" '
          'stroke-width="1.5"/>')
    c.add(f'<rect x="{padding}" y="13" width="7" height="11" fill="var(--accent)"/>')
    c.text(padding + 16, 23, label, size, "b ink")
    return c.render()


# --------------------------------------------------------------------------- saída

def main() -> None:
    ASSETS.mkdir(exist_ok=True)
    files = {"hero-mobile": hero_mobile(), "trace-mobile": trace_mobile(), "loop-mobile": loop_mobile()}
    for theme in ("dark", "light"):
        files[f"hero-{theme}"] = hero_desktop(theme)
        files[f"trace-{theme}"] = trace_desktop(theme)
        files[f"loop-{theme}"] = loop_desktop(theme)
        for slug, label in BUTTONS.items():
            files[f"btn-{slug}-{theme}"] = button(label, theme)
    for name, svg in files.items():
        (ASSETS / f"{name}.svg").write_text(svg, encoding="utf-8", newline="\n")
        print(f"{name}.svg  {len(svg) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
