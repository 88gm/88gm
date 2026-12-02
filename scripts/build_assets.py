"""Builds the SVGs used by the profile README (assets/ folder).

Usage:
    pip install fonttools brotli
    python scripts/build_assets.py

To update the career, copy or colors, edit the constants at the top and run it again.

Why generated SVGs instead of ready-made widgets:
- nothing depends on third-party servers (the public github-readme-stats is often down);
- fonts are embedded and subset to the characters actually used.

Why each image has three versions:
- `-dark` and `-light` for desktop, picked by `prefers-color-scheme` in <picture>;
- `-mobile`, picked by width only, which handles the theme itself with inner CSS. GitHub rewrites
  every <source> that mentions prefers-color-scheme when a user pins a theme, and the width
  condition is lost in that rewrite. So width and theme never share a media query.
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

logging.getLogger("fontTools").setLevel(logging.ERROR)  # it warns about a table we don't use

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FONTS = Path(__file__).resolve().parent / "fonts"

# --------------------------------------------------------------------------- content

TODAY = date.today()
NOW = TODAY.year + TODAY.timetuple().tm_yday / 366  # decimal year: the current role grows with every build
AXIS = (2019, TODAY.year + 1)


@dataclass(frozen=True)
class Span:
    """A job, drawn as a trace span. Dates are decimal years."""

    company: str
    role: str
    start: float
    end: float
    stack: str
    live: bool = False


CAREER = [
    Span("Target Work", "Intern, then Junior Fullstack", 2019.5, 2020.8, "C#, React, RabbitMQ"),
    Span("CPQi", "Developer, BTG Pactual payments", 2020.8, 2022.0, ".NET Core, Lambda, SQS, Datadog"),
    Span("CI&T", "Fullstack Developer", 2022.0, 2024.5, ".NET Core, Angular, AWS"),
    Span("CI&T", "Senior IT Analyst", 2024.2, 2026.2, "Lambda, GitHub Actions, SQL"),
    Span("CI&T", "Senior AI Engineer", 2026.2, NOW, "Claude, MCP, agent evaluation", live=True),
]

# Certifications become "span events" on the current role row.
EVENTS = [(2026.22, "AI for Devs"), (2026.59, "Claude Certified Architect")]

# In the order the signal travels the loop.
STATIONS = [
    ("spec", "requirements"),
    ("rules", "standards"),
    ("skills", "reusable tasks"),
    ("model", "LLM"),
    ("hooks", "guardrails"),
    ("tools + MCP", "integrations"),
    ("subagents", "delegation"),
    ("traces", "observability"),
    ("evals", "quality checks"),
]
MODEL_INDEX = 3

BUTTONS = {"linkedin": "LinkedIn", "website": "Website", "credential": "Claude Certified Architect"}

# Real excerpt from 88gm/arize-phoenix-poc/01-agentic-loop-clima. It is the mug's texture.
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

# --------------------------------------------------------------------------- theme

# Dark and light versions of the same green. The amber comes from the personal site.
PALETTES = {
    "dark": {
        "bg": "#0c1714", "edge": "#22382f", "ink": "#e4eee8", "mist": "#9fb6aa", "faint": "#6f897d",
        "line": "#22382f", "bar": "#3d7358", "accent": "#ffb000", "accent-text": "#ffb000",
        "rock": "#13271f",
        "m0": "#2f5647", "m1": "#467d66", "m2": "#74b593", "coffee": "#7a4a22",
    },
    "light": {
        "bg": "#ecf2ee", "edge": "#c3d2ca", "ink": "#12241d", "mist": "#40564b", "faint": "#5f786c",
        "line": "#c3d2ca", "bar": "#6fa389", "accent": "#ffb000", "accent-text": "#8a5200",
        "rock": "#cfddd5",
        "m0": "#2c5443", "m1": "#4b7a65", "m2": "#7da392", "coffee": "#6b3f1d",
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
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""

# --------------------------------------------------------------------------- SVG

ADVANCE = {"commit": 0.6, "departure": 7 / 11}  # width of one character, in em


def font_face(family: str, weight: int, file: str, chars: set[str]) -> str:
    """Subsets the font to the characters used and returns an @font-face with it embedded."""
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
    """Collects SVG elements and tracks which characters each font needs."""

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

CELL_W, CELL_H = 4.8, 8.0  # one Commit Mono character at 8px


@dataclass(frozen=True)
class Mug:
    """Mug geometry. (cx, floor) is the center of its base; scale 1 is a 210x200 body."""

    cx: float
    floor: float
    scale: float

    @property
    def half(self) -> float:
        return 105 * self.scale

    @property
    def rim(self) -> float:
        return self.floor - 190 * self.scale

    def outline(self) -> str:
        """Body plus handle. The handle is a ring, so the path relies on the evenodd rule."""
        k, x0, x1 = self.scale, self.cx - self.half, self.cx + self.half
        corner = 30 * k
        body = (f"M{x0:g} {self.rim:g}A{self.half:g} {20 * k:g} 0 0 1 {x1:g} {self.rim:g}V{self.floor - corner:g}"
                f"Q{x1:g} {self.floor:g} {x1 - corner:g} {self.floor:g}H{x0 + corner:g}"
                f"Q{x0:g} {self.floor:g} {x0:g} {self.floor - corner:g}Z")
        top, bottom = self.rim + 34 * k, self.rim + 144 * k
        inner_bottom = bottom - 24 * k
        handle = (f"M{x1:g} {top:g}h{16 * k:g}a{55 * k:g} {55 * k:g} 0 0 1 0 {110 * k:g}h{-16 * k:g}V{inner_bottom:g}"
                  f"h{16 * k:g}a{31 * k:g} {31 * k:g} 0 0 0 0 {-62 * k:g}h{-16 * k:g}Z")
        return body + handle


def mug_level(mug: Mug, x: float, y: float, noise) -> str:
    """Shade class for one character: a cylinder lit from the left."""
    u = (x - mug.cx) / mug.half
    if u > 1:  # handle: a thin tube, lit on its upper part
        light = 0.86 - (y - mug.rim) / (260 * mug.scale)
    else:
        light = -0.62 * u + 0.78 * math.sqrt(max(0.0, 1 - u * u))
    light += 0.22 * (noise(x, y) - 0.5)
    return "m2" if light > 0.7 else "m1" if light > 0.36 else "m0"


def value_noise(seed: int = 88):
    """Smooth noise, so the bands of light don't have perfectly straight edges."""
    rng = random.Random(seed)
    grid = [[rng.random() for _ in range(64)] for _ in range(64)]

    def sample(x: float, y: float) -> float:
        gx, gy = x / 11, y / 24
        ix, iy = int(gx), int(gy)
        fx, fy = gx - ix, gy - iy
        top = grid[iy % 64][ix % 64] * (1 - fx) + grid[iy % 64][(ix + 1) % 64] * fx
        bottom = grid[(iy + 1) % 64][ix % 64] * (1 - fx) + grid[(iy + 1) % 64][(ix + 1) % 64] * fx
        return top * (1 - fy) + bottom * fy

    return sample


def draw_mug(canvas: Canvas, mug: Mug) -> None:
    """Draws a coffee mug out of the run_agent code."""
    k = mug.scale
    outline = mug.outline()
    canvas.defs.append(f'<clipPath id="mug"><path d="{outline}" clip-rule="evenodd"/></clipPath>')
    canvas.css.append(
        ".code{font-size:8px;white-space:pre}"
        + "".join(f".m{i}{{fill:var(--m{i})}}" for i in range(3))
        + ".cursor{animation:cursor 1.1s steps(1) infinite}@keyframes cursor{50%{opacity:0}}"
    )
    canvas.add(f'<path d="{outline}" fill="var(--rock)" fill-rule="evenodd"/>')

    noise = value_noise()
    code = " ".join(RUN_AGENT.split())
    canvas.use_chars("400", code)
    left, right = mug.cx - mug.half, mug.cx + mug.half + 74 * k
    columns = math.ceil((right - left) / CELL_W)
    rows, cursor, y = [], 0, mug.rim - 20 * k
    while y < mug.floor:
        cells = []
        for column in range(columns):
            x = left + (column + 0.5) * CELL_W
            cells.append((code[cursor % len(code)], mug_level(mug, x, y + CELL_H / 2, noise)))
            cursor += 1
        rows.append(code_row(left, y, cells))
        y += CELL_H
    canvas.add(f'<g clip-path="url(#mug)">{"".join(rows)}</g>')

    canvas.add(f'<ellipse cx="{mug.cx:g}" cy="{mug.rim:g}" rx="{mug.half:g}" ry="{20 * k:g}" fill="var(--m2)"/>'
               f'<ellipse cx="{mug.cx:g}" cy="{mug.rim + 1:g}" rx="{mug.half - 6 * k:g}" ry="{15.5 * k:g}" fill="var(--m0)"/>'
               f'<ellipse cx="{mug.cx:g}" cy="{mug.rim + 4 * k:g}" rx="{mug.half - 12 * k:g}" ry="{11.5 * k:g}" '
               'fill="var(--coffee)"/>')
    size = 77 * k
    start, baseline = mug.cx - size * ADVANCE["departure"], mug.rim + 128 * k
    for index, char in enumerate(">_"):
        canvas.text(start + index * size * ADVANCE["departure"], baseline, char, size, "d" + " cursor" * index,
                    extra=' fill="var(--accent)"')
    draw_steam(canvas, mug, code)


def draw_steam(canvas: Canvas, mug: Mug, code: str) -> None:
    """Three wisps of characters that fade out as they rise."""
    canvas.css.append(
        ".steam{animation:steam 5s ease-in-out infinite alternate}"
        "@keyframes steam{from{transform:translateY(5px);opacity:.55}to{transform:translateY(-5px);opacity:1}}"
    )
    letters = code.replace(" ", "")
    index = 0
    for wisp, (offset, height) in enumerate([(-44, 88), (0, 116), (44, 78)]):
        glyphs = []
        steps = int(height * mug.scale / CELL_H)
        for step in range(steps):
            progress = step / steps
            x = mug.cx + offset * mug.scale + 9 * mug.scale * math.sin(step * 0.62 + wisp * 1.7)
            y = mug.rim - 24 * mug.scale - step * CELL_H
            glyphs.append(f'<text class="code mist" x="{x - CELL_W:.1f}" y="{y:.1f}" opacity="{0.85 * (1 - progress) + 0.08:.2f}">'
                          f"{escape(letters[index:index + 2], quote=False)}</text>")
            index += 2
        canvas.add(f'<g class="steam" style="animation-delay:-{wisp * 1.9:.1f}s">{"".join(glyphs)}</g>')


def code_row(x: float, y: float, cells: list[tuple[str, str]]) -> str:
    spans, index = [], 0
    while index < len(cells):
        end = index
        while end < len(cells) and cells[end][1] == cells[index][1]:
            end += 1
        chunk = escape("".join(char for char, _ in cells[index:end]), quote=False)
        spans.append(f'<tspan class="{cells[index][1]}">{chunk}</tspan>')
        index = end
    return f'<text class="code" xml:space="preserve" x="{x:g}" y="{y + 6.6:g}">{"".join(spans)}</text>'


def status_bar(canvas: Canvas, y: float) -> None:
    """Footer strip. The rectangle hides anything drawn below the line."""
    canvas.add(f'<rect x="1" y="{y:g}" width="{canvas.width - 2}" height="{canvas.height - y - 1:g}" fill="var(--bg)"/>'
               f'<path d="M1 {y:g}H{canvas.width - 1}" stroke="var(--line)"/>')


def typed_prompt(canvas: Canvas, x: float, y: float, size: float) -> None:
    command = "whoami"
    prompt = "$ "
    start = x + len(prompt) * size * ADVANCE["commit"]
    width = len(command) * size * ADVANCE["commit"]
    canvas.defs.append(f'<clipPath id="typed"><rect class="typed" x="{start:g}" y="{y - size:g}" '
                       f'width="{width:g}" height="{size * 1.5:g}"/></clipPath>')
    canvas.css.append(
        f".typed{{transform-box:fill-box;transform-origin:left;animation:type .8s .3s steps({len(command)}) backwards}}"
        "@keyframes type{from{transform:scaleX(0)}}"
    )
    canvas.text(x, y, prompt.strip(), size, "amber")
    canvas.text(start, y, command, size, "mist", extra=' clip-path="url(#typed)"')


HERO_TITLE = (
    "Gabriel Marques, Senior AI Engineer at CI&T, working remotely. AI agents, MCP integrations and AI-driven software "
    "development. Illustration: a coffee mug drawn with source code."
)


def hero_desktop(theme: str) -> str:
    c = Canvas(846, 400, HERO_TITLE, theme)
    c.defs.append('<clipPath id="frame"><rect x="1" y="1" width="844" height="398" rx="9.5"/></clipPath>')
    c.card()
    c.add('<g clip-path="url(#frame)">')
    draw_mug(c, Mug(cx=638, floor=360, scale=1))
    status_bar(c, 360)
    c.add("</g>")

    typed_prompt(c, 40, 56, 14)
    c.text(37, 138, "Gabriel", 88, "d ink")
    c.text(37, 214, "Marques", 88, "d ink")
    c.text(38, 270, "Senior AI Engineer", 38.5, "d amber")
    c.text(40, 308, "AI agents, MCP integrations and", 15, "ink")
    c.text(40, 330, "AI-driven software development.", 15, "ink")

    c.text(40, 385, "CI&T", 13, "b ink")
    c.text(106, 385, "Remote", 13, "mist")
    c.text(806, 385, "In software engineering since 2019", 13, "mist", "end")
    return c.render()


def hero_mobile() -> str:
    c = Canvas(340, 520, HERO_TITLE, "auto")
    c.defs.append('<clipPath id="frame"><rect x="1" y="1" width="338" height="518" rx="9.5"/></clipPath>')
    c.card()
    c.add('<g clip-path="url(#frame)">')
    draw_mug(c, Mug(cx=152, floor=476, scale=0.68))
    status_bar(c, 476)
    c.add("</g>")

    typed_prompt(c, 22, 38, 13)
    c.text(20, 98, "Gabriel", 66, "d ink")
    c.text(20, 155, "Marques", 66, "d ink")
    c.text(21, 194, "Senior AI Engineer", 24.75, "d amber")
    c.text(22, 226, "AI agents, MCP integrations and", 14, "ink")
    c.text(22, 246, "AI-driven software development.", 14, "ink")

    c.text(22, 503, "CI&T", 13, "b ink")
    c.text(318, 503, "Remote", 13, "mist", "end")
    return c.render()


# --------------------------------------------------------------------------- career trace

TRACE_TITLE = "Career trace: " + "; ".join(
    f"{s.role} at {s.company}, {int(s.start)} to {'now' if s.live else int(s.end)}" for s in CAREER
)
TRACE_CSS = """
.grow{transform-box:fill-box;transform-origin:left;animation:grow .9s cubic-bezier(.2,.8,.2,1) backwards}
@keyframes grow{from{transform:scaleX(0)}}
.ping{transform-box:fill-box;transform-origin:center;animation:ping 2.2s ease-out infinite}
@keyframes ping{from{transform:scale(1);opacity:.8}to{transform:scale(3.2);opacity:0}}
"""


def trace_bar(c: Canvas, span: Span, index: int, x0: float, x1: float, y: float, height: float) -> None:
    fill = "var(--accent)" if span.live else "var(--bar)"
    # Faded static copy: the bar is there even if the animation hasn't started.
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

    c.text(40, 44, "Career timeline", 22, "d ink")
    for year in range(AXIS[0], AXIS[1]):
        c.add(f'<path d="M{scale(year):.1f} 58V{bottom}" stroke="var(--line)"/>')
        c.text(scale(year) + 5, 66, str(year), 12, "faint")

    for index, span in enumerate(CAREER):
        y = first + index * row + (live_gap if span.live else 0)
        x0, x1 = scale(span.start), scale(span.end)
        if span.live:
            c.text(39, y + 11, span.role, 24.75, "d amber")
        else:
            c.text(40, y + 12, span.role, 14, "b ink")
        c.text(40, y + (34 if span.live else 30), span.company, 13, "mist")
        before = span.start > 2023  # no room on the right, so the text is end-aligned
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
    c.text(60, baseline, "certifications: " + ", ".join(name for _, name in EVENTS), 12, "mist")
    c.text(806, baseline, "current role", 12, "amber", "end")
    return c.render()


def trace_mobile() -> str:
    row, first, live_gap = 74, 92, 14
    c = Canvas(340, first + row * len(CAREER) + live_gap + 56, TRACE_TITLE, "auto")
    c.css.append(TRACE_CSS)
    c.card()
    left, right = 22, 318
    scale = lambda year: left + (year - AXIS[0]) / (AXIS[1] - AXIS[0]) * (right - left)
    bottom = first + row * len(CAREER) + live_gap - 10

    c.text(22, 40, "Career timeline", 22, "d ink")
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
    c.text(40, bottom + 24, "AI for Devs (branas.io)", 11.5, "mist")
    event_marker(c, 28, bottom + 40)
    c.text(40, bottom + 44, "Claude Certified Architect", 11.5, "mist")
    return c.render()


# --------------------------------------------------------------------------- harness loop

LOOP_TITLE = "Agent development cycle: " + ", ".join(f"{name} ({gloss})" for name, gloss in STATIONS)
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

    c.text(423, 166, "Agent development cycle", 22, "d ink", "middle")
    c.text(423, 196, "From spec to evaluation", 22, "d mist", "middle")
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
    c.text(22, 40, "Agent development cycle", 16.5, "d ink")
    c.text(22, 64, "From spec to evaluation", 16.5, "d mist")
    c.add(f'<path d="{track}" fill="none" stroke="var(--line)" stroke-width="3"/>'
          f'<path class="packet" d="{track}" fill="none" stroke="var(--accent)" stroke-width="3" stroke-linecap="round"/>')
    direction(c, back_x, (first + last) / 2, down=False)
    for index, (name, gloss) in enumerate(STATIONS):
        y = first + index * step
        station(c, x, y, index, (y - first) / length)
        c.text(x + 24, y + 5, name, 14, "b amber" if index == MODEL_INDEX else "b ink")
        c.text(318, y + 5, gloss, 11.5, "mist", "end")
    return c.render()


# --------------------------------------------------------------------------- buttons

def button(label: str, theme: str) -> str:
    size, padding = 14, 16
    width = round(len(label) * size * ADVANCE["commit"] + padding * 2 + 18)
    c = Canvas(width, 36, label, theme)
    c.add(f'<rect x="1" y="1" width="{width - 2}" height="34" rx="6" fill="var(--bg)" stroke="var(--edge)" '
          'stroke-width="1.5"/>')
    c.add(f'<rect x="{padding}" y="13" width="7" height="11" fill="var(--accent)"/>')
    c.text(padding + 16, 23, label, size, "b ink")
    return c.render()


# --------------------------------------------------------------------------- output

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
