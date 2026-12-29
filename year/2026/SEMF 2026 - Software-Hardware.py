#!/usr/bin/env python3
"""Draws the relative software/hardware stack next to this file: .svg, plus .pdf and .png if inkscape is there.

Every layer is software to the layer below it, and hardware to the layer above it.
"""
import shutil, subprocess
from html import escape
from pathlib import Path

# top to bottom: (name, description). A name used twice gets the self-reference loop.
LAYERS = [
    ("Minecraft", "a program running on the redstone computer"),
    ("Redstone computer", "a machine built out of blocks"),
    ("Minecraft", "a program running on the operating system"),
    ("Operating system", "a program running on the processor"),
    ("Processor", "a machine built out of transistors"),
    ("Transistors", "a machine built out of matter"),
]
LOOP_TEXT = "Minecraft in Minecraft"
SOFT, HARD = "#2563eb", "#c2410c"       # software, hardware

# all in millimetres
WIDTH, MARGIN = 210, 10                 # A4 is 210 wide
BAR, GAP = 25, 2.5                      # layer height, space between layers
LEFT = 34                               # room for the loop
ENDS = 15                               # room for the dots above and below
FONT = "Liberation Sans, Arial, Helvetica, sans-serif"

x0, x1 = MARGIN + LEFT, WIDTH - MARGIN
height = 2 * ENDS + len(LAYERS) * (BAR + GAP) - GAP
top = [ENDS + i * (BAR + GAP) for i in range(len(LAYERS))]

def text(x, y, s, size, fill, more=""):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" {more}>{escape(s)}</text>'

out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="0 0 {WIDTH} {height}">
<defs>
<linearGradient id="layer" x1="0" y1="0" x2="0" y2="1">
<stop offset="0" stop-color="{HARD}" stop-opacity=".26"/><stop offset=".5" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="{SOFT}" stop-opacity=".26"/>
</linearGradient>
</defs>
<rect width="100%" height="100%" fill="#fff"/>
<g font-family="{FONT}">''']

for (name, about), y in zip(LAYERS, top):
    again = [n for n, _ in LAYERS].count(name) > 1
    out += [f'<rect x="{x0}" y="{y}" width="{x1 - x0}" height="{BAR}" rx="2" fill="url(#layer)" stroke="#111" stroke-width="{.9 if again else .3}"/>',
            text(x0 + 7, y + BAR / 2 + .6, name, 7.5, "#111", 'font-weight="bold"'),
            text(x0 + 7, y + BAR / 2 + 6.6, about, 3.9, "#475569"),
            text(x1 - 5, y + 6.2, "hardware to the layer above ↑", 3.9, HARD, 'text-anchor="end"'),
            text(x1 - 5, y + BAR - 3.6, "software to the layer below ↓", 3.9, SOFT, 'text-anchor="end"')]

# the stack goes on in both directions
mid = (x0 + x1) / 2
for y in (ENDS / 2, height - ENDS / 2):
    out += [f'<circle cx="{mid}" cy="{y + d}" r=".8" fill="#94a3b8"/>' for d in (-3.2, 0, 3.2)]

# self-reference: from a layer up to the next one with the same name
for i, (name, _) in enumerate(LAYERS):
    later = [j for j in range(i + 1, len(LAYERS)) if LAYERS[j][0] == name]
    if not later: continue
    a, b, x, r = top[later[0]] + BAR / 2, top[i] + BAR / 2, MARGIN + 12, 6
    out += [f'<path d="M{x0} {a} H{x + r} Q{x} {a} {x} {a - r} V{b + r} Q{x} {b} {x + r} {b} H{x0 - 3}" fill="none" stroke="#111" stroke-width=".9"/>',
            f'<path d="M{x0 - .6} {b} l-4.4 -2.4 v4.8 z" fill="#111"/>',
            text(0, 0, LOOP_TEXT, 4.6, "#111", f'font-weight="bold" text-anchor="middle" transform="translate({x - 3.5} {(a + b) / 2}) rotate(-90)"')]

out += ["</g>", "</svg>"]
svg = Path(__file__).with_suffix(".svg")
svg.write_text("\n".join(out) + "\n")
print(f"-> {svg.name} ({WIDTH} x {height} mm)")
if shutil.which("inkscape"):
    for kind in ("pdf", "png"):
        subprocess.run(["inkscape", str(svg), "-d", "300", "-o", str(svg.with_suffix("." + kind))], check=True, capture_output=True)
        print(f"-> {svg.with_suffix('.' + kind).name}")
