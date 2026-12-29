#!/usr/bin/env python3
"""Draws software/hardware as parallel lines, one from every layer: .svg, plus .pdf and .png if Chrome is there.

On a line every layer runs in the one before it. Up the lines is software, down is hardware. Every step
has a slowdown in both directions, and those two decide how it looks:

    length:     both together, up + down: how far apart the two layers are (the arrow in the middle is the axis)
    gradient:   the difference, (down - up) / (down + up): how clearly the upper one is the software.
                1: black to blue. 0: pale, as much one as the other. Below 0: the other way around.

Any layer can be the first: every line starts from another one. Amber is that layer, and where it comes back.
"""
import base64, math, shutil, subprocess, sys, tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve()

CYCLE = ["Computer", "Language", "Minecraft"]   # each in the one before it, and the first in the last again
# the lines: (the layer it starts from, what that is in itself), above and below the arrow
ABOVE = [("Physics", "any other layer"), ("Biology", "Physics")]
BELOW = [("Computer", "Physics"), ("Language", "Computer"), ("Minecraft", "Language")]
UNTIL = 28                              # how far the lines go, in powers of ten
# (A, B): slowdown of A in B (up), and of B in A (down), in powers of ten. Rough estimates: change or add any.
STEP = {
    ("Computer", "Physics"): (0, 11),   # just runs; atoms: around a microsecond a day
    ("Biology", "Physics"): (0, 21),    # just runs; a person calculating atoms by hand
    ("Computer", "Biology"): (10, 3),   # a person calculating by hand; a brain, neuron by neuron
    ("Language", "Computer"): (2, 2),   # an interpreter; an emulator
    ("Minecraft", "Language"): (0, 3),  # just runs; built out of blocks, on a sped-up server
    ("Computer", "Minecraft"): (5, 2),  # the same blocks; an interpreter
}

# drawn inside a point, as lines on a 24 x 24 grid; a layer without one just gets no icon
ICONS = {
    "Minecraft": '<path d="M12 2L21 7V17L12 22L3 17V7ZM3 7L12 12L21 7M12 12V22"/>',
    "Language": '<path d="M7 6L1.5 12L7 18M17 6L22.5 12L17 18M14 4L10 20"/>',
    "Computer": '<rect x="2" y="3" width="20" height="14" rx="1.5"/><path d="M12 17V21M7.5 21H16.5"/>',
    "Biology": '<path d="M17.0 2.0L16.9 2.5L16.8 3.0L16.5 3.5L16.0 4.0L15.5 4.5L14.9 5.0L14.3 5.5L13.5 6.0L12.8 6.5L12.0 7.0L11.2 7.5L10.5 8.0L9.7 8.5L9.1 9.0L8.5 9.5L8.0 10.0L7.5 10.5L7.2 11.0L7.1 11.5L7.0 12.0L7.1 12.5L7.2 13.0L7.5 13.5L8.0 14.0L8.5 14.5L9.1 15.0L9.7 15.5L10.5 16.0L11.2 16.5L12.0 17.0L12.8 17.5L13.5 18.0L14.3 18.5L14.9 19.0L15.5 19.5L16.0 20.0L16.5 20.5L16.8 21.0L16.9 21.5L17.0 22.0M7.0 2.0L7.1 2.5L7.2 3.0L7.5 3.5L8.0 4.0L8.5 4.5L9.1 5.0L9.7 5.5L10.5 6.0L11.2 6.5L12.0 7.0L12.8 7.5L13.5 8.0L14.3 8.5L14.9 9.0L15.5 9.5L16.0 10.0L16.5 10.5L16.8 11.0L16.9 11.5L17.0 12.0L16.9 12.5L16.8 13.0L16.5 13.5L16.0 14.0L15.5 14.5L14.9 15.0L14.3 15.5L13.5 16.0L12.8 16.5L12.0 17.0L11.2 17.5L10.5 18.0L9.7 18.5L9.1 19.0L8.5 19.5L8.0 20.0L7.5 20.5L7.2 21.0L7.1 21.5L7.0 22.0M7.2 3H16.8M9.1 5H14.9M9.1 9H14.9M7.0 11.99H17.0M9.1 15H14.9M9.1 19H14.9M7.2 21H16.8"/>',
    "Physics": '<circle cx="12" cy="12" r="9.5"/><circle cx="12" cy="12" r="3.2" fill="#1c2127"/>'
               '<circle cx="18.7" cy="5.3" r="4" fill="#fff" stroke="none"/><circle cx="18.7" cy="5.3" r="1.6" fill="#1c2127"/>',
}

BACKGROUND, INK, DIM = "#ffffff", "#1c2127", "#5f6b7c"
HARDWARE, NEITHER, SOFTWARE, AMBER = "#1c2127", "#cfd5de", "#2d72d2", "#f0b429"

# all in millimetres
SCALE, APART = 5.6, 27                  # one power of ten along the lines, and the space between them
WIDE, GLOW = .26, .34                   # width of a lobe relative to its length, and its strength
LINE, NODE, STROKE = 2.4, 4.6, 1.4      # line, radius of a node, its ring
RUNS_ON = (24, 26)                      # how far the lines go on before the first and after the last layer
PNG_SCALE, PAD = 27.2, 3                # pixels per mm, edge around everything
LABEL, NUMBER, BIG = 3.8, 3.2, 7.5      # sizes of the names, the slowdowns, and the two words

# the website's font, embedded so the .svg looks the same everywhere
FONT = next((f for p in HERE.parents if (f := p / "orbitmines.com/orbitmines.com/public/fonts/JetBrainsMono-Regular.ttf").exists()), None)
face = ""
if FONT:
    face = ("@font-face{font-family:'JetBrainsMono';src:url(data:font/ttf;base64,"
            + base64.b64encode(FONT.read_bytes()).decode() + ") format('truetype')}")
else: print("warning: JetBrains Mono not found, using a standard monospace font", file=sys.stderr)

def mix(a, b, t):
    a, b = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b))
    return "#" + "".join(f"{round(p + (q - p) * t):02x}" for p, q in zip(a, b))
def step(a, b):
    if (a, b) not in STEP: sys.exit(f"STEP has nothing for: {a} in {b}")
    return STEP[a, b]
def colors(lean):                       # below, in the middle, above
    left, bottom = at(start, edge[0] - 4)[0], -at(start, edge[1] + 4)[1]
right, top = at(end, edge[1] + 4)[0], -at(end, edge[0] - 4)[1]
low, high = left, top
WIDTH, height = round(right - left, 2), round(top - bottom, 2)
fade = [(0, "#000"), (RUNS_ON[0] * .85 / (end - start), "#fff"), (1 - RUNS_ON[1] * .8 / (end - start), "#fff"), (1, "#000")]
out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="{low:.2f} {-high:.2f} {WIDTH} {height}">
<defs><style>{face} text{{font-family:'JetBrainsMono','JetBrains Mono',monospace}}</style>{grade("fades", start, end, fade)}
<mask id="ends" maskUnits="userSpaceOnUse" x="{low:.2f}" y="{-high:.2f}" width="{WIDTH}" height="{height}"><rect x="{low:.2f}" y="{-high:.2f}" width="{WIDTH}" height="{height}" fill="url(#fades)"/></mask></defs>
<rect x="{low:.2f}" y="{-high:.2f}" width="{WIDTH}" height="{height}" fill="{BACKGROUND}"/>
<g mask="url(#ends)">''', *under, *over, "</g>", *nodes, *words, "</svg>"]

svg = HERE.with_suffix(".svg")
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
