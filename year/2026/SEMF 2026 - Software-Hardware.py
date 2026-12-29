#!/usr/bin/env python3
"""Draws the relative software/hardware layers next to this file, one picture per example: .svg, plus .pdf and .png if Chrome is there.

Every line selects some layers. Its lowest one is the hardware, its highest one the software, and
anything selected in between is both. In a loop the top layer runs the bottom one again: all are both.
"""
import base64, math, shutil, subprocess, sys, tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve()

# One picture each: what is added to the file name, the layers from top to bottom, and the lines from
# left to right. A line lists its layers from hardware up to software.
EXAMPLES = [
    dict(
        file="",
        layers=["Minecraft", "Programming language", "Computer", "Physics"],
        selections=[
            ["Physics", "Computer"],
            ["Computer", "Minecraft"],
            ["Physics", "Computer", "Programming language", "Minecraft"],
        ],
        loops=[["Computer", "Programming language", "Minecraft"]],
    ),
    dict(
        file=" (Biology)",
        layers=["Psychology", "Neuroscience", "Biology", "Physics"],
        selections=[
            ["Physics", "Biology"],
            ["Biology", "Psychology"],
            ["Physics", "Biology", "Neuroscience", "Psychology"],
        ],
        loops=[["Biology", "Neuroscience", "Psychology"]],
    ),
]

BACKGROUND, INK, GUIDE = "#ffffff", "#1c2127", "#dce0e5"
HARDWARE, SOFTWARE, AMBER = "#1c2127", "#2d72d2", "#f0b429"

# all in millimetres
STEP, GAP = 10.5, 9                     # space between layers, between lines
LEGEND, PAD = 10, 2                     # space down to the legend, edge around everything
PNG_SCALE = 27.2                        # pixels per mm, the same for every picture
FONT_SIZE = 3.8
R, RING, STROKE, LOOP = 1.8, 1, .7, 3.5  # ring size, ring thickness, line thickness, loop radius

# the website's font, embedded so the .svg looks the same everywhere
FONT = next((f for p in HERE.parents if (f := p / "orbitmines.com/orbitmines.com/public/fonts/JetBrainsMono-Regular.ttf").exists()), None)
face = ""
if FONT:
    face = ("@font-face{font-family:'JetBrainsMono';src:url(data:font/ttf;base64,"
            + base64.b64encode(FONT.read_bytes()).decode() + ") format('truetype')}")
else: print("warning: JetBrains Mono not found, using a standard monospace font", file=sys.stderr)

def draw(file, layers, selections, loops):
    lines = [(s, False) for s in selections] + [(s, True) for s in loops]
    unknown = {n for s, _ in lines for n in s} - set(layers)
    if unknown: sys.exit("Not in the layers: " + ", ".join(sorted(unknown)))
    CHAR = FONT_SIZE * .6                   # letter width, monospace
    NAMES = max(map(len, layers)) * CHAR    # where names end
    FIRST = NAMES + 6                       # first line
    row = {name: i * STEP for i, name in enumerate(layers)}
    RIGHT = FIRST + (len(lines) - 1) * GAP + (2 * LOOP + 1.6 if loops else R + RING / 2)
    bottom = max(row.values()) + LEGEND
    left, top = -PAD, -(3 + LOOP + STROKE / 2 if loops else R + RING / 2) - PAD
    WIDTH = round(RIGHT + PAD - left, 2)
    height = round(bottom + R + RING / 2 + PAD - top, 2)

    def text(x, y, s, color, more=""):
        return f'<text x="{x:.2f}" y="{y + FONT_SIZE * .35:.2f}" font-size="{FONT_SIZE}" fill="{color}" {more}>{escape(s)}</text>'
    def ring(x, y, below, above):           # coloured by what it is to the layer below, and to the one above
        half = lambda sweep, color: (f'<path d="M{x - R:.2f} {y}A{R} {R} 0 0 {sweep} {x + R:.2f} {y}" fill="none" '
                                     f'stroke="{color}" stroke-width="{RING}"/>')
        return f'<circle cx="{x:.2f}" cy="{y}" r="{R}" fill="{BACKGROUND}"/>' + half(0, below) + half(1, above)

    out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="{left} {top} {WIDTH} {height}">
    <defs><style>{face} text{{font-family:'JetBrainsMono','JetBrains Mono',monospace}}</style>
    <linearGradient id="link" x1="0" y1="1" x2="0" y2="0"><stop offset=".2" stop-color="{HARDWARE}"/><stop offset=".8" stop-color="{SOFTWARE}"/></linearGradient></defs>
    <rect x="{left}" y="{top}" width="{WIDTH}" height="{height}" fill="{BACKGROUND}"/>''']
    for name, y in row.items():
        out += [f'<path d="M{NAMES + 2.5} {y}H{RIGHT}" stroke="{GUIDE}" stroke-width=".3"/>',
                text(NAMES, y, name, INK, 'text-anchor="end"')]

    for i, (chosen, loop) in enumerate(lines):
        x = FIRST + i * GAP
        at = sorted((row[n] for n in chosen), reverse=True)     # from the bottom up
        low, high = at[0], at[-1]
        if loop:                            # out of the top layer, round, and into the bottom one
            side, mid = x + 2 * LOOP, (low + high) / 2
            out += [f'<path d="M{x} {high}v-3a{LOOP} {LOOP} 0 0 1 {2 * LOOP} 0V{low + 3}a{LOOP} {LOOP} 0 0 1 {-2 * LOOP} 0V{low}" '
                    f'fill="none" stroke="{AMBER}" stroke-width="{STROKE}"/>',
                    f'<path d="M{side} {mid + 1.7}l-1.6 -3h3.2z" fill="{AMBER}"/>']
        out += [f'<rect x="{x - STROKE / 2:.2f}" y="{b}" width="{STROKE}" height="{a - b}" fill="url(#link)"/>' for a, b in zip(at, at[1:])]
        out += [ring(x, y, HARDWARE if y == low and not loop else SOFTWARE, SOFTWARE if y == high and not loop else HARDWARE) for y in at]

    legend = [("hardware", HARDWARE, HARDWARE), ("software", SOFTWARE, SOFTWARE), ("both", SOFTWARE, HARDWARE)]
    x = (RIGHT - sum(len(n) * CHAR + 4 for n, _, _ in legend) - 5 * (len(legend) - 1)) / 2 + R
    for name, below, above in legend:
        out += [ring(x, bottom, below, above), text(x + 4, bottom, name, SOFTWARE if name == "software" else INK)]
        x += len(name) * CHAR + 9
    out.append("</svg>")

    svg = HERE.with_name(HERE.stem + file + ".svg")
    svg.write_text("\n".join(out) + "\n")
    print(f"-> {svg.name} ({WIDTH} x {height} mm)")

    chrome = next(filter(None, map(shutil.which, ("google-chrome", "chromium", "chromium-browser"))), None)
    if chrome:
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "page.html"
            page.write_text(f"<meta charset=utf-8><style>@page{{size:{WIDTH}mm {height}mm;margin:0}}html,body{{margin:0;overflow:hidden}}"
                            f"svg{{display:block}}@media screen{{svg{{width:{WIDTH * PNG_SCALE / 2}px;height:auto}}}}</style>{svg.read_text()}")
            px = [math.ceil(v * PNG_SCALE / 2) for v in (WIDTH, height)]
            base = [chrome, "--headless=new", "--disable-gpu", f"--user-data-dir={tmp}/profile"]
            for kind, args in (("pdf", ["--no-pdf-header-footer", "--print-to-pdf="]),
                               ("png", [f"--window-size={px[0]},{px[1]}", "--force-device-scale-factor=2", "--screenshot="])):
                target = svg.with_suffix("." + kind)
                subprocess.run([*base, *args[:-1], args[-1] + str(target), page.as_uri()], check=True, capture_output=True, timeout=60)
                print(f"-> {target.name}")

for example in EXAMPLES: draw(**example)
