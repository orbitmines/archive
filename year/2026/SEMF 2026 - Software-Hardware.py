#!/usr/bin/env python3
"""Draws the relative software/hardware layers next to this file: .svg, plus .pdf and .png if Chrome is there.

One line per layer. Seen from that layer (the ring), what is below is hardware: straight, rigid.
What is above is software: wavy, flexible. A loop is a layer that runs itself.
"""
import base64, math, shutil, subprocess, sys, tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve()

LAYERS = ["Minecraft", "Programming language", "Computer", "Physics"]     # top to bottom
LOOPS = ["Minecraft"]                   # layers that run themselves

BACKGROUND, INK, GUIDE = "#ffffff", "#1c2127", "#dce0e5"
AMBER, BLUE = "#f0b429", "#2d72d2"

# all in millimetres
WIDTH = 210                             # A4
TOP, STEP, END = 46, 28, 36             # first layer, between layers, below the last
NAMES, FIRST, LAST = 76, 94, 176        # where names end, first line, last line
R, STROKE, LOOP = 2.4, 1, 8             # ring size, line thickness, loop size
WAVE, SWING = 8, 1.9                    # wave length, wave width

# the website's font, embedded so the .svg looks the same everywhere
FONT = next((f for p in HERE.parents if (f := p / "orbitmines.com/orbitmines.com/public/fonts/JetBrainsMono-Regular.ttf").exists()), None)
face = ""
if FONT:
    face = ("@font-face{font-family:'JetBrainsMono';src:url(data:font/ttf;base64,"
            + base64.b64encode(FONT.read_bytes()).decode() + ") format('truetype')}")
else: print("warning: JetBrains Mono not found, using a standard monospace font", file=sys.stderr)

N = len(LAYERS)
ys = [TOP + i * STEP for i in range(N)]
xs = [LAST - i * (LAST - FIRST) / max(N - 1, 1) for i in range(N)]     # the deepest layer is on the left
height = ys[-1] + END
start, stop = 8, height - 8

def text(y, s, color):
    return f'<text x="{NAMES}" y="{y + 1.7:.2f}" font-size="4.8" fill="{color}" text-anchor="end">{escape(s)}</text>'
def fade(name, color, y1, y2):          # from invisible at y1 to full colour at y2
    return (f'<linearGradient id="{name}" gradientUnits="userSpaceOnUse" x1="0" y1="{y1}" x2="0" y2="{y2}">'
            f'<stop offset="0" stop-color="{color}" stop-opacity="0"/><stop offset="1" stop-color="{color}"/></linearGradient>')
def wave(x, y):                         # upwards from the ring, calm where it starts
    points = []
    for k in range(int((y - start) * 4) + 1):
        up = k / 4
        points.append(f"{x + SWING * min(up / 8, 1) * math.sin(2 * math.pi * up / WAVE):.2f} {y - up:.2f}")
    return "M" + "L".join(points)

out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="0 0 {WIDTH} {height}">
<defs><style>{face} text{{font-family:'JetBrainsMono','JetBrains Mono',monospace}}</style>
{fade("soft", BLUE, start, start + 16)}{fade("hard", INK, stop, stop - 16)}</defs>
<rect width="100%" height="100%" fill="{BACKGROUND}"/>''',
       text(start + 8, "software", BLUE), text(stop - 8, "hardware", INK)]
out += [f'<path d="M{NAMES + 4} {y}H{x}" stroke="{GUIDE}" stroke-width=".4"/>' for x, y in zip(xs, ys)]
for name, x, y in zip(LAYERS, xs, ys):
    loop = name in LOOPS
    out += [f'<path d="{wave(x, y)}" fill="none" stroke="url(#soft)" stroke-width="{STROKE}" stroke-linejoin="round"/>',
            f'<rect x="{x - STROKE / 2}" y="{y}" width="{STROKE}" height="{stop - y}" fill="url(#hard)"/>']
    if loop:                            # leaves the ring and comes back to it
        out += [f'<circle cx="{x + LOOP}" cy="{y}" r="{LOOP}" fill="none" stroke="{AMBER}" stroke-width="{STROKE}"/>',
                f'<path d="M{x + 2 * LOOP} {y + 2.4}l-2.3 -4h4.6z" fill="{AMBER}"/>']
    out += [f'<circle cx="{x}" cy="{y}" r="{R}" fill="{BACKGROUND}" stroke="{AMBER if loop else INK}" stroke-width="{STROKE}"/>',
            text(y, name, INK)]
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
