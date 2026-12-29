#!/usr/bin/env python3
"""Draws the relative software/hardware layers next to this file: .svg, plus .pdf and .png if Chrome is there.

Each column picks another layer as "your hardware"; everything above it is then your software.
"""
import base64, math, shutil, subprocess, sys, tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve()

# top to bottom: (name, short name for above the columns). A name used twice gets the self-reference arc.
LAYERS = [
    ("Minecraft", "Minecraft"),
    ("Minecraft", "Minecraft"),
    ("Programming language", "language"),
    ("Computer", "computer"),
    ("Physics", "physics"),
]
ARC_TEXT = "Minecraft running Minecraft"
CAPTION = "What you deem hardware decides what your software is."
COLUMNS_TEXT = "if your hardware is ..."

BACKGROUND, INK, LINE, DIM = "#ffffff", "#1c2127", "#abb3bf", "#5f6b7c"
AMBER, BLUE = "#f0b429", "#2d72d2"
SOFT_FILL, HARD_FILL = "#e8f0fc", "#e5e8eb"

# all in millimetres
WIDTH, MARGIN = 210, 10                 # A4
TOP, STEP, END = 80, 27, 30             # first layer, between layers, below the last
X = 76                                  # the line
R, STROKE, BULGE = 2.4, 1, 9            # ring size, line thickness, how far the arc goes out
FIRST, CELL = 92, 23                    # where the columns start, how wide they are
ICON = 11

# the website's font, embedded so the .svg looks the same everywhere
FONT = next((f for p in HERE.parents if (f := p / "orbitmines.com/orbitmines.com/public/fonts/JetBrainsMono-Regular.ttf").exists()), None)
face = ""
if FONT:
    face = ("@font-face{font-family:'JetBrainsMono';src:url(data:font/ttf;base64,"
            + base64.b64encode(FONT.read_bytes()).decode() + ") format('truetype')}")
else: print("warning: JetBrains Mono not found, using a standard monospace font", file=sys.stderr)

N = len(LAYERS)
names = [n for n, _ in LAYERS]
ys = [TOP + i * STEP for i in range(N)]
height = ys[-1] + END

def text(x, y, s, size, fill, more=""):
    return f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" fill="{fill}" {more}>{escape(s)}</text>'
def icon(kind, x, y, size=ICON, opacity=1):     # centred on x, y; drawn on a 24 x 24 grid
    return f'<use href="#{kind}" transform="translate({x - size / 2:.2f} {y - size / 2:.2f}) scale({size / 24:.4f})" opacity="{opacity}"/>'

pins = "".join(f'<path d="M{v} 2V5M{v} 19V22M2 {v}H5M19 {v}H22"/>' for v in (8.5, 12, 15.5))
start, stop = TOP - 28, height - 4
at = lambda y: (y - start) / (stop - start)
out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="0 0 {WIDTH} {height}">
<defs><style>{face} text{{font-family:'JetBrainsMono','JetBrains Mono',monospace}}</style>
<linearGradient id="fade" gradientUnits="userSpaceOnUse" x1="0" y1="{start}" x2="0" y2="{stop}">
<stop offset="0" stop-color="{LINE}" stop-opacity="0"/><stop offset="{at(ys[0]):.3f}" stop-color="{LINE}"/>
<stop offset="{at(ys[-1]):.3f}" stop-color="{LINE}"/><stop offset="1" stop-color="{LINE}" stop-opacity="0"/>
</linearGradient>
<g id="software" fill="none" stroke="{BLUE}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="3.5" width="20" height="17" rx="2"/><path d="M2 8H22M9 11.5L6.5 14.2L9 17M15 11.5L17.5 14.2L15 17M12.9 11.3L11.1 17.2"/></g>
<g id="hardware" fill="none" stroke="{INK}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="5" width="14" height="14" rx="1.5"/><rect x="9.5" y="9.5" width="5" height="5"/>{pins}</g>
</defs>
<rect width="100%" height="100%" fill="{BACKGROUND}"/>
<rect x="{X - STROKE / 2}" y="{start}" width="{STROKE}" height="{stop - start}" fill="url(#fade)"/>''']

# the question
for x, kind, color in ((MARGIN, "software", BLUE), (WIDTH / 2 + 2, "hardware", INK)):
    out += [icon(kind, x + 6, 17, 12),
            f'<text x="{x + 15}" y="19" font-size="5.4" fill="{DIM}">What is your <tspan fill="{color}">{kind}</tspan>?</text>']
out += [text(MARGIN, 34, CAPTION, 4, DIM, 'font-style="italic"'),
        text(FIRST, TOP - 29, COLUMNS_TEXT, 3.6, DIM, 'font-style="italic"')]

# the layers
for i, name in enumerate(names):
    if name in names[i + 1:]:
        a, b = ys[i], ys[names.index(name, i + 1)]
        radius = (((b - a) / 2) ** 2 + BULGE ** 2) / (2 * BULGE)
        out += [f'<path d="M{X} {a} A{radius:.2f} {radius:.2f} 0 0 0 {X} {b}" fill="none" stroke="{AMBER}" stroke-width="{STROKE}"/>',
                text(X - BULGE - 4, (a + b) / 2 + 1, ARC_TEXT, 3, DIM, 'font-style="italic" text-anchor="end"')]
for name, y in zip(names, ys):
    out += [f'<circle cx="{X}" cy="{y}" r="{R}" fill="{BACKGROUND}" stroke="{AMBER if names.count(name) > 1 else LINE}" stroke-width="{STROKE}"/>',
            text(X - 8, y + 1.6, name, 4.8, INK, 'text-anchor="end"')]

# one column per choice of hardware, from the deepest layer up
for c, cut in enumerate(range(N - 1, 0, -1)):
    x, w, edge = FIRST + c * (CELL + 4), CELL, ys[cut] - STEP / 2
    top, bottom = ys[0] - STEP / 2 + 1, ys[-1] + STEP / 2 - 1
    out += [text(x + w / 2, TOP - 19, LAYERS[cut][1], 3.9, INK, 'text-anchor="middle"'),
            f'<rect x="{x}" y="{top}" width="{w}" height="{edge - 1 - top}" rx="2" fill="{SOFT_FILL}"/>',
            f'<rect x="{x}" y="{edge + 1}" width="{w}" height="{bottom - edge - 1}" rx="2" fill="{HARD_FILL}"/>']
    out += [icon("software" if i < cut else "hardware", x + w / 2, y, opacity=1 if i in (cut, cut - 1) else .35)
            for i, y in enumerate(ys)]
out.append("</svg>")

svg = HERE.with_suffix(".svg")
svg.write_text("\n".join(out) + "\n")
print(f"-> {svg.name} ({WIDTH} x {height} mm)")

chrome = next(filter(None, map(shutil.which, ("google-chrome", "chromium", "chromium-browser"))), None)
if chrome:
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "page.html"
        page.write_text(f"<meta charset=utf-8><style>@page{{size:{WIDTH}mm {height}mm;margin:0}}html,body{{margin:0;overflow:hidden}}"
                        f"svg{{display:block}}</style>{svg.read_text()}")
        px = [math.floor(v / 25.4 * 96) for v in (WIDTH, height)]
        base = [chrome, "--headless=new", "--disable-gpu", f"--user-data-dir={tmp}/profile"]
        for kind, args in (("pdf", ["--no-pdf-header-footer", "--print-to-pdf="]),
                           ("png", [f"--window-size={px[0]},{px[1]}", "--force-device-scale-factor=3", "--screenshot="])):
            target = svg.with_suffix("." + kind)
            subprocess.run([*base, *args[:-1], args[-1] + str(target), page.as_uri()], check=True, capture_output=True, timeout=60)
            print(f"-> {target.name}")
