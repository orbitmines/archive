#!/usr/bin/env python3
"""Draws software/hardware as a fractal: .svg, plus .pdf and .png if Chrome is there.

All layers are on both axes, so every cell is a relation: the row simulated in the column. Blue: the
row is the software of the two. Black: it is the hardware. The number is how many times slower it
runs there. "B in A" is always the mirror image of "A in B".

On the diagonal a layer is in itself. There it can contain every layer again, so there the whole
picture is repeated, and in there again. No level is the bottom one: hardware and software only
exist between two layers, at every scale in the same way.
"""
import base64, math, shutil, subprocess, sys, tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve()

LAYERS = ["Physics", "Computer", "Language", "Minecraft", "Biology"]    # from the corner outwards
AGAIN = "Minecraft"                     # followed into itself, into itself, ...
# (A, B): slowdown of A directly in B, in powers of ten. Rough estimates: change or add any.
# Pairs that are not here are worked out through the layers in between.
COST = {
    ("Biology", "Physics"): 0,          # it just runs
    ("Computer", "Physics"): 0,         # it just runs
    ("Physics", "Computer"): 11,        # atoms: around a microsecond a day
    ("Language", "Computer"): 2,        # an interpreter
    ("Computer", "Language"): 2,        # an emulator
    ("Minecraft", "Language"): 0,       # it just runs
    ("Computer", "Minecraft"): 5,       # built out of blocks, on a sped-up server
    ("Computer", "Biology"): 10,        # a person calculating by hand
    ("Biology", "Computer"): 3,         # a brain, neuron by neuron
}
NAMES = {"Language": "Programming language"}

# drawn next to a layer's name, as lines on a 24 x 24 grid; a layer without one just gets no icon
ICONS = {
    "Minecraft": '<path d="M12 2L21 7V17L12 22L3 17V7ZM3 7L12 12L21 7M12 12V22"/>',
    "Language": '<path d="M7 6L1.5 12L7 18M17 6L22.5 12L17 18M14 4L10 20"/>',
    "Computer": '<rect x="2" y="3" width="20" height="14" rx="1.5"/><path d="M12 17V21M7.5 21H16.5"/>',
    "Biology": '<path d="M17.0 2.0L16.9 2.5L16.8 3.0L16.5 3.5L16.0 4.0L15.5 4.5L14.9 5.0L14.3 5.5L13.5 6.0L12.8 6.5L12.0 7.0L11.2 7.5L10.5 8.0L9.7 8.5L9.1 9.0L8.5 9.5L8.0 10.0L7.5 10.5L7.2 11.0L7.1 11.5L7.0 12.0L7.1 12.5L7.2 13.0L7.5 13.5L8.0 14.0L8.5 14.5L9.1 15.0L9.7 15.5L10.5 16.0L11.2 16.5L12.0 17.0L12.8 17.5L13.5 18.0L14.3 18.5L14.9 19.0L15.5 19.5L16.0 20.0L16.5 20.5L16.8 21.0L16.9 21.5L17.0 22.0M7.0 2.0L7.1 2.5L7.2 3.0L7.5 3.5L8.0 4.0L8.5 4.5L9.1 5.0L9.7 5.5L10.5 6.0L11.2 6.5L12.0 7.0L12.8 7.5L13.5 8.0L14.3 8.5L14.9 9.0L15.5 9.5L16.0 10.0L16.5 10.5L16.8 11.0L16.9 11.5L17.0 12.0L16.9 12.5L16.8 13.0L16.5 13.5L16.0 14.0L15.5 14.5L14.9 15.0L14.3 15.5L13.5 16.0L12.8 16.5L12.0 17.0L11.2 17.5L10.5 18.0L9.7 18.5L9.1 19.0L8.5 19.5L8.0 20.0L7.5 20.5L7.2 21.0L7.1 21.5L7.0 22.0M7.2 3H16.8M9.1 5H14.9M9.1 9H14.9M7.0 11.99H17.0M9.1 15H14.9M9.1 19H14.9M7.2 21H16.8"/>',
    "Physics": '<circle cx="12" cy="12" r="9.5"/><circle cx="12" cy="12" r="3.2" fill="#1c2127"/>'
               '<circle cx="18.7" cy="5.3" r="4" fill="#fff" stroke="none"/><circle cx="18.7" cy="5.3" r="1.6" fill="#1c2127"/>',
}

BACKGROUND, INK, DIM = "#ffffff", "#1c2127", "#5f6b7c"
HARDWARE, SOFTWARE, AMBER = "#1c2127", "#2d72d2", "#f0b429"

# all in millimetres
SIDE, DEPTH = 130, 4                    # size of the square, how many times it repeats
GAP, ROUND = .035, .09                  # space between cells and their corners, relative to a cell
PNG_SCALE, PAD = 27.2, 2                # pixels per mm, edge around everything
FONT_SIZE, ICON = 3.8, 6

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
def text(x, y, s, fill, size=FONT_SIZE, anchor="middle"):
    return f'<text x="{x:.2f}" y="{y + size * .35:.2f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}">{escape(s)}</text>'
def icon(name, x, y):
    if name not in ICONS: return ""
    return (f'<g transform="translate({x - ICON / 2:.2f} {y - ICON / 2:.2f}) scale({ICON / 24:.4f})" fill="none" stroke="{INK}" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</g>')

# --- cheapest way to simulate everything in everything
everything = list(dict.fromkeys([*LAYERS, *(n for pair in COST for n in pair)]))
cost = {(a, b): 0 if a == b else COST.get((a, b), math.inf) for a in everything for b in everything}
for via in everything:
    for a in everything:
        for b in everything: cost[a, b] = min(cost[a, b], cost[a, via] + cost[via, b])
lost = [f"{a} in {b}" for a in LAYERS for b in LAYERS if cost[a, b] == math.inf]
if lost: sys.exit("No chain of costs for: " + ", ".join(lost))
lean = {(a, b): cost[b, a] - cost[a, b] for a in LAYERS for b in LAYERS}    # + software, - hardware
most = max(lean.values()) or 1
def color(a, b):
    v = lean[a, b]
    if v == 0: return mix(BACKGROUND, mix(HARDWARE, SOFTWARE, .5), .3)      # as much one as the other
    return mix(BACKGROUND, SOFTWARE if v > 0 else HARDWARE, .35 + .65 * (abs(v) / most) ** .8)

# --- one level is a square of 1 x 1; its diagonal holds the next level
N = len(LAYERS)
cell = 1 / N
def corner(i, j): return j * cell, 1 - (i + 1) * cell    # row i from the bottom, column j
def square(i, j, fill, more=""):
    (x, y), g = corner(i, j), GAP * cell
    return (f'<rect x="{x + g:.5f}" y="{y + g:.5f}" width="{cell - 2 * g:.5f}" height="{cell - 2 * g:.5f}" '
            f'rx="{ROUND * cell:.5f}" fill="{fill}" {more}/>')
inner = cell * (1 - 2 * GAP)
def inside(i):                          # moves and shrinks a whole level into its diagonal cell
    x, y = corner(i, i)
    return f"translate({x + GAP * cell:.6f} {y + GAP * cell:.6f}) scale({inner:.6f})"
level = "".join(square(i, j, color(a, b)) for i, a in enumerate(LAYERS) for j, b in enumerate(LAYERS) if i != j)
last = "".join(square(i, i, mix(BACKGROUND, mix(HARDWARE, SOFTWARE, .5), .3)) for i in range(N))
defs = [f'<g id="level1">{level}{last}</g>']
for d in range(2, DEPTH + 1):
    defs.append(f'<g id="level{d}">{level}' + "".join(f'<use href="#level{d - 1}" transform="{inside(i)}"/>' for i in range(N)) + "</g>")

CHAR = FONT_SIZE * .6
names = max(len(NAMES.get(n, n)) for n in LAYERS) * CHAR
left, top = -names - ICON - 5 - PAD, -PAD
WIDTH, height = round(SIDE + PAD - left, 2), round(SIDE + 21 + PAD - top, 2)
out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="{left} {top} {WIDTH} {height}">
<defs><style>{face} text{{font-family:'JetBrainsMono','JetBrains Mono',monospace}}</style>{"".join(defs)}</defs>
<rect x="{left}" y="{top}" width="{WIDTH}" height="{height}" fill="{BACKGROUND}"/>
<use href="#level{DEPTH}" transform="scale({SIDE})"/>''']

power = lambda v: "10" + str(v).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")) + "×"
for i, a in enumerate(LAYERS):
    middle = (i + .5) * cell * SIDE
    out += [text(-ICON - 4, SIDE - middle, NAMES.get(a, a), INK, anchor="end"), icon(a, -ICON / 2 - 1.8, SIDE - middle), icon(a, middle, SIDE + ICON / 2 + 2)]
    for j, b in enumerate(LAYERS):
        if a == b: continue
        light = .35 + .65 * (abs(lean[a, b]) / most) ** .8 < .55 or lean[a, b] == 0
        out.append(text((j + .5) * cell * SIDE, SIDE - middle, power(cost[a, b]), INK if light else "#fff", 4.4))
out.append(text(-ICON / 2 - 1.8, SIDE + ICON / 2 + 2, "in", DIM))

# the same layer in itself, in itself, ...: closing in on one point
if AGAIN in LAYERS:
    i, x, y, size = LAYERS.index(AGAIN), 0, 0, SIDE
    for d in range(DEPTH):
        cx, cy = corner(i, i)
        x, y, size = x + (cx + GAP * cell) * size, y + (cy + GAP * cell) * size, size * inner
        line = max(size * .035, .12)
        out.append(f'<rect x="{x - line * .3:.3f}" y="{y - line * .3:.3f}" width="{size + line * .6:.3f}" height="{size + line * .6:.3f}" '
                   f'rx="{size * .06:.3f}" fill="none" stroke="{AMBER}" stroke-width="{line:.3f}"/>')

# what the colours are
key = [("software", SOFTWARE, True), ("hardware", HARDWARE, True), ("in itself", AMBER, False)]
x, y = SIDE / 2 - (sum(len(n) * CHAR + 6 for n, *_ in key) + 7 * (len(key) - 1)) / 2, SIDE + 17
for name, c, full in key:
    out += [f'<rect x="{x + .4}" y="{y - 1.7}" width="3.4" height="3.4" rx=".5" fill="{c if full else BACKGROUND}" stroke="{c}" stroke-width=".8"/>', text(x + 6, y, name, INK, anchor="start")]
    x += len(name) * CHAR + 13
out.append("</svg>")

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
