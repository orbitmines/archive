#!/usr/bin/env python3
"""Draws the relative software/hardware layers next to this file: .svg, plus .pdf and .png if Chrome is there.

Every layer is software to the layer below it, and hardware to the layer above it.
"""
import base64, math, shutil, subprocess, sys, tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve()

# top to bottom. A name used twice gets the self-reference arc.
LAYERS = ["Minecraft", "Minecraft", "a deeper layer"]
ARC_TEXT = "Minecraft running Minecraft"
SOFTWARE = ("software", "dependent variables")
HARDWARE = ("hardware", "independent variables")

BACKGROUND, INK, LINE, DIM = "#ffffff", "#1c2127", "#abb3bf", "#5f6b7c"
AMBER, BLUE = "#f0b429", "#2d72d2"

# all in millimetres
WIDTH = 210                             # A4
STEP, ENDS = 48, 36                     # between layers, and the fading ends
X = WIDTH / 2                           # the line
R, STROKE, BULGE = 2.4, 1, 13           # ring size, line thickness, how far the arc goes out

# the website's font, embedded so the .svg looks the same everywhere
FONT = next((f for p in HERE.parents if (f := p / "orbitmines.com/orbitmines.com/public/fonts/JetBrainsMono-Regular.ttf").exists()), None)
face = ""
if FONT:
    face = ("@font-face{font-family:'JetBrainsMono';src:url(data:font/ttf;base64,"
            + base64.b64encode(FONT.read_bytes()).decode() + ") format('truetype')}")
else: print("warning: JetBrains Mono not found, using a standard monospace font", file=sys.stderr)

ys = [ENDS + i * STEP for i in range(len(LAYERS))]
height = 2 * ENDS + STEP * (len(LAYERS) - 1)

def text(x, y, s, size, fill, more=""):
    return f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" fill="{fill}" {more}>{escape(s)}</text>'
def role(y, pair, color, opacity=1):    # what the layer is, seen from this side
    return (f'<g opacity="{opacity}">' + text(X + 9, y, pair[0], 5.4, color)
            + text(X + 9, y + 5.2, pair[1], 3.5, DIM, 'font-style="italic"') + '</g>')

out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="0 0 {WIDTH} {height}">
<defs><style>{face} text{{font-family:'JetBrainsMono','JetBrains Mono',monospace}}</style>
<linearGradient id="fade" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="{height}">
<stop offset="{5 / height}" stop-color="{LINE}" stop-opacity="0"/><stop offset="{ENDS / height}" stop-color="{LINE}"/>
<stop offset="{1 - ENDS / height}" stop-color="{LINE}"/><stop offset="{1 - 5 / height}" stop-color="{LINE}" stop-opacity="0"/>
</linearGradient></defs>
<rect width="100%" height="100%" fill="{BACKGROUND}"/>
<rect x="{X - STROKE / 2}" y="0" width="{STROKE}" height="{height}" fill="url(#fade)"/>''']

for i, name in enumerate(LAYERS):       # arcs, under the rings
    if name in LAYERS[i + 1:]:
        a, b = ys[i], ys[LAYERS.index(name, i + 1)]
        half = (b - a) / 2
        radius = (half ** 2 + BULGE ** 2) / (2 * BULGE)
        out += [f'<path d="M{X} {a} A{radius:.2f} {radius:.2f} 0 0 0 {X} {b}" fill="none" stroke="{AMBER}" stroke-width="{STROKE}"/>',
                text(X - BULGE - 5, (a + b) / 2 + 1.2, ARC_TEXT, 3.8, DIM, 'font-style="italic" text-anchor="end"')]

for i, (name, y) in enumerate(zip(LAYERS, ys)):
    again = LAYERS.count(name) > 1
    out += [f'<circle cx="{X}" cy="{y}" r="{R}" fill="{BACKGROUND}" stroke="{AMBER if again else LINE}" stroke-width="{STROKE}"/>',
            text(X - 9, y + 2.4, name, 7.4 if again else 5.4, INK if again else DIM, 'text-anchor="end"'),
            role(y - 11, HARDWARE, INK, .4 if i == 0 else 1),
            role(y + 9.5, SOFTWARE, BLUE, .4 if i == len(LAYERS) - 1 else 1)]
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
