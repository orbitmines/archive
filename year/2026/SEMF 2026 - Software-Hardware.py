#!/usr/bin/env python3
"""Draws the relative software/hardware layers next to this file: .svg, plus .pdf and .png if Chrome is there.

Every line selects some layers. Its lowest one is the hardware, its highest one the software, and
anything selected in between is both. In a loop the top layer runs the bottom one again: all are both.
"""
import base64, math, shutil, subprocess, sys, tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve()

LAYERS = ["Minecraft", "Programming language", "Computer", "Physics"]     # top to bottom

# one line each, left to right; layers from hardware up to software
SELECTIONS = [
    ["Physics", "Computer"],
    ["Computer", "Programming language"],
    ["Programming language", "Minecraft"],
    ["Physics", "Programming language"],
    ["Computer", "Minecraft"],
    ["Physics", "Minecraft"],
    ["Physics", "Computer", "Programming language", "Minecraft"],
]
LOOPS = [
    ["Computer", "Programming language", "Minecraft"],
]

BACKGROUND, INK, GUIDE = "#ffffff", "#1c2127", "#dce0e5"
HARDWARE, SOFTWARE, AMBER = "#1c2127", "#2d72d2", "#f0b429"

# all in millimetres
WIDTH = 210                             # A4
TOP, STEP, END = 28, 27, 36             # first layer, between layers, below the last
NAMES, FIRST, LAST = 74, 90, 184        # where names end, first line, last line
R, RING, STROKE, LOOP = 2.6, 1.4, 1, 5  # ring size, ring thickness, line thickness, loop radius

# the website's font, embedded so the .svg looks the same everywhere
FONT = next((f for p in HERE.parents if (f := p / "orbitmines.com/orbitmines.com/public/fonts/JetBrainsMono-Regular.ttf").exists()), None)
face = ""
if FONT:
    face = ("@font-face{font-family:'JetBrainsMono';src:url(data:font/ttf;base64,"
            + base64.b64encode(FONT.read_bytes()).decode() + ") format('truetype')}")
else: print("warning: JetBrains Mono not found, using a standard monospace font", file=sys.stderr)

lines = [(s, False) for s in SELECTIONS] + [(s, True) for s in LOOPS]
unknown = {n for s, _ in lines for n in s} - set(LAYERS)
if unknown: sys.exit("Not in LAYERS: " + ", ".join(sorted(unknown)))
row = {name: TOP + i * STEP for i, name in enumerate(LAYERS)}
height = max(row.values()) + END

def text(x, y, s, color, more=""):
    return f'<text x="{x:.2f}" y="{y + 1.7:.2f}" font-size="4.8" fill="{color}" {more}>{escape(s)}</text>'
def ring(x, y, below, above):           # coloured by what it is to the layer below, and to the one above
    half = lambda sweep, color: (f'<path d="M{x - R:.2f} {y}A{R} {R} 0 0 {sweep} {x + R:.2f} {y}" fill="none" '
                                 f'stroke="{color}" stroke-width="{RING}"/>')
    return f'<circle cx="{x:.2f}" cy="{y}" r="{R}" fill="{BACKGROUND}"/>' + half(0, below) + half(1, above)

out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="0 0 {WIDTH} {height}">
<defs><style>{face} text{{font-family:'JetBrainsMono','JetBrains Mono',monospace}}</style>
<linearGradient id="link" x1="0" y1="1" x2="0" y2="0"><stop offset=".2" stop-color="{HARDWARE}"/><stop offset=".8" stop-color="{SOFTWARE}"/></linearGradient></defs>
<rect width="100%" height="100%" fill="{BACKGROUND}"/>''']
for name, y in row.items():
    out += [f'<path d="M{NAMES + 4} {y}H{WIDTH - 10}" stroke="{GUIDE}" stroke-width=".4"/>',
            text(NAMES, y, name, INK, 'text-anchor="end"')]

for i, (chosen, loop) in enumerate(lines):
    x = FIRST + i * (LAST - FIRST) / max(len(lines) - 1, 1)
    at = sorted((row[n] for n in chosen), reverse=True)     # from the bottom up
    low, high = at[0], at[-1]
    if loop:                            # out of the top layer, round, and into the bottom one
        side, mid = x + 2 * LOOP, (low + high) / 2
        out += [f'<path d="M{x} {high}v-4a{LOOP} {LOOP} 0 0 1 {2 * LOOP} 0V{low + 4}a{LOOP} {LOOP} 0 0 1 {-2 * LOOP} 0V{low}" '
                f'fill="none" stroke="{AMBER}" stroke-width="{STROKE}"/>',
                f'<path d="M{side} {mid + 2.4}l-2.3 -4.2h4.6z" fill="{AMBER}"/>']
    out += [f'<rect x="{x - STROKE / 2:.2f}" y="{b}" width="{STROKE}" height="{a - b}" fill="url(#link)"/>' for a, b in zip(at, at[1:])]
    out += [ring(x, y, HARDWARE if y == low and not loop else SOFTWARE, SOFTWARE if y == high and not loop else HARDWARE) for y in at]

y = height - 13
for x, name, below, above in ((FIRST, "hardware", HARDWARE, HARDWARE), (FIRST + 40, "software", SOFTWARE, SOFTWARE),
                              (FIRST + 80, "both", SOFTWARE, HARDWARE)):
    out += [ring(x, y, below, above), text(x + 6, y, name, SOFTWARE if name == "software" else INK)]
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
