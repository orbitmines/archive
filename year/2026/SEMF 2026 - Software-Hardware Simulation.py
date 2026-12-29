#!/usr/bin/env python3
"""Draws how easily layers simulate each other: .svg, plus .pdf and .png if Chrome is there.

A point is not a layer but a pair, "A in B": A simulated in terms of B.

    right:  cost(A in B) = log10(how many times slower than the real A)
    up:     cost(B in A), the same the other way round

Near the corner both are easy: close together. Above the diagonal A is the software of the two, below
it the hardware. "B in A" is always the mirror image of "A in B". Costs add up, so going up through the
levels and back down is adding steps: that lands on the diagonal, and both ways round are a loop.
"""
import base64, math, shutil, subprocess, sys, tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve()

# (A, B): cost of simulating A directly in B, in powers of ten. Rough estimates: change or add any.
# Pairs that are not here are worked out through the layers in between.
COST = {
    ("Biology", "Physics"): 0,          # it just runs
    ("Computer", "Physics"): 0,         # it just runs
    ("Physics", "Computer"): 11,        # atoms: around a microsecond a day
    ("Language", "Computer"): 2,        # an interpreter
    ("Computer", "Language"): 2,        # an emulator
    ("Minecraft", "Language"): 0,       # it just runs
    ("Computer", "Minecraft"): 5,       # redstone on a sped-up server: 10 000 steps a second or so, instead of a billion
    ("Computer", "Biology"): 10,        # a person calculating by hand
    ("Biology", "Computer"): 3,         # a brain, neuron by neuron
}
# The loops to draw, each from the lowest layer up, one step per level of organization:
# "Computer in Physics", "Language in Physics", ... then across the diagonal and back down the mirror
# image. The name after it is what ends up in itself on the diagonal.
LOOPS = [
    (["Physics", "Biology"], "Biology"),
    (["Physics", "Computer", "Language", "Minecraft"], "Physics"),
    (["Computer", "Language", "Minecraft"], "Minecraft"),
]
NAMES = {"Language": "Programming language"}    # longer names for the list below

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
HARDWARE, SOFTWARE, AMBER = "#1c2127", "#2d72d2", "#f0b429"

# all in millimetres
SCALE, EDGE = 5.6, 2.4                    # length of one power of ten, space around the points (powers of ten)
TINT = .2                               # strength of the gradient inside each loop
PNG_SCALE, PAD = 27.2, 2                # pixels per mm, edge around everything
FONT_SIZE, SMALL, ICON = 2.8, 2.8, 5
BOX, STROKE = (15, 7.6), .9             # size of a point, line thickness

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
def text(x, y, s, fill, size=FONT_SIZE, anchor="middle", more=""):
    return (f'<text x="{x:.2f}" y="{y + size * .35:.2f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" stroke="{BACKGROUND}" '
            f'stroke-width="2" stroke-linejoin="round" paint-order="stroke" {more}>{escape(s)}</text>')
def head(tip, way, size, color):        # arrow head
    (x, y), (u, v) = tip, way
    bx, by, w = x - u * size, y - v * size, size * .55
    return f'<path d="M{x:.2f} {y:.2f}L{bx - v * w:.2f} {by + u * w:.2f}L{bx + v * w:.2f} {by - u * w:.2f}Z" fill="{color}"/>'

# --- cheapest way to simulate everything in everything
names = list(dict.fromkeys(n for pair in COST for n in pair))
cost = {(a, b): 0 if a == b else COST.get((a, b), math.inf) for a in names for b in names}
for via in names:
    for a in names:
        for b in names: cost[a, b] = min(cost[a, b], cost[a, via] + cost[via, b])
points, loops = {}, []
for (base, *levels), itself in LOOPS:
    up = [(cost[n, base], cost[base, n]) for n in levels]
    if any(math.inf in at for at in up): sys.exit(f"No chain of costs in both directions from: {base}")
    around = (sum(up[-1]),) * 2
    for n, (x, y) in zip(levels, up):
        points[n, base] = (x, y)
        if x != y: points[base, n] = (y, x)
    points[itself, itself] = around
    loops.append([(0, 0), *up, around, *((y, x) for x, y in reversed(up))])

size = max(max(at) for at in points.values()) + EDGE
X, Y = lambda v: v * SCALE, lambda v: -v * SCALE
lo, hi = -EDGE * SCALE, size * SCALE
left, top = lo - 6 - PAD, -hi - PAD
WIDTH, height = round(hi + PAD - left, 2), round(-lo + 20 + PAD - top, 2)
def icon(name, x, y, size=ICON):
    if name not in ICONS: return ""
    return (f'<g transform="translate({x - size / 2:.2f} {y - size / 2:.2f}) scale({size / 24:.4f})" fill="none" stroke="{INK}" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</g>')

out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="{left} {top} {WIDTH} {height}">
<defs><style>{face} text{{font-family:'JetBrainsMono','JetBrains Mono',monospace}}</style></defs>
<rect x="{left}" y="{top}" width="{WIDTH}" height="{height}" fill="{BACKGROUND}"/>
<path d="M{lo} {-hi}V{-lo}H{hi}" fill="none" stroke="#dce0e5" stroke-width=".4"/>''']
power = lambda v: "10" + str(v).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")) + "×"
for v in range(0, int(size) + 1, 10):
    out += [text(X(v), -lo + 4, power(v), DIM, SMALL),
            text(0, 0, power(v), DIM, SMALL, more=f'transform="translate({lo - 4} {Y(v)}) rotate(-90)"')]
out += [text(X(5), -lo + 4, "A in B", DIM, SMALL), text(X(15), -lo + 4, "slowdown", DIM, SMALL),
        text(0, 0, "B in A", DIM, SMALL, more=f'transform="translate({lo - 4} {Y(5)}) rotate(-90)"'),
        text(0, 0, "slowdown", DIM, SMALL, more=f'transform="translate({lo - 4} {Y(15)}) rotate(-90)"')]
MIDDLE = mix(HARDWARE, SOFTWARE, .5)     # on the diagonal: as much one as the other
order = sorted(loops, key=lambda c: -max(x for x, _ in c))
def shade(at): return MIDDLE if at[0] == at[1] else SOFTWARE if at[1] > at[0] else HARDWARE
def gradient(name, start, end, colors):
    stops = "".join(f'<stop offset="{i / (len(colors) - 1)}" stop-color="{c}"/>' for i, c in enumerate(colors))
    return (f'<linearGradient id="{name}" gradientUnits="userSpaceOnUse" x1="{X(start[0])}" y1="{Y(start[1])}" '
            f'x2="{X(end[0])}" y2="{Y(end[1])}">{stops}</linearGradient>')
for k, corners in enumerate(order):     # between the squares, the biggest loop at the back
    far = max(corners, key=lambda at: at[1] - at[0])
    out += [gradient(f"fill{k}", far, far[::-1], [SOFTWARE, HARDWARE]),
            '<path d="M' + "L".join(f"{X(x)} {Y(y)}" for x, y in corners) + f'Z" fill="{BACKGROUND}"/>',
            '<path d="M' + "L".join(f"{X(x)} {Y(y)}" for x, y in corners) + f'Z" fill="url(#fill{k})" fill-opacity="{TINT * (1 + k * .6):.2f}"/>']
out.append(f'<path d="M{lo} {-lo}L{hi} {-hi}" stroke="{DIM}" stroke-width=".3" stroke-dasharray="1.2 1.2"/>')
for x, y, word, color in ((7.4, 12.6, "software", SOFTWARE), (12.9, 7, "hardware", HARDWARE)):
    out.append(f'<text x="{X(x):.2f}" y="{Y(y):.2f}" font-size="5.4" fill="{color}" text-anchor="middle">{word}</text>')
for k, corners in enumerate(order):     # and from square to square
    for i, (p, q) in enumerate(zip(corners, corners[1:] + corners[:1])):
        d, shades = math.hypot(q[0] - p[0], q[1] - p[1]), [shade(p), shade(q)]
        out += [gradient(f"side{k}{i}", p, q, shades),
                f'<path d="M{X(p[0])} {Y(p[1])}L{X(q[0])} {Y(q[1])}" stroke="url(#side{k}{i})" stroke-width="1.1"/>']
        if d * SCALE > 20:              # no room for an arrow on a short step
            out.append(head((X(p[0] + (q[0] - p[0]) * .55), Y(p[1] + (q[1] - p[1]) * .55)), ((q[0] - p[0]) / d, (p[1] - q[1]) / d), 3.2, mix(*shades, .55)))
out.append(f'<circle cx="0" cy="0" r="1.7" fill="{BACKGROUND}" stroke="{AMBER}" stroke-width="1"/>')
for (a, b), (x, y) in points.items():
    x, y, (w, h) = X(x), Y(y), BOX
    out += [f'<rect x="{x - w / 2}" y="{y - h / 2}" width="{w}" height="{h}" rx="{h / 2}" fill="{BACKGROUND}" stroke="{AMBER if a == b else shade((x, -y))}" stroke-width="{STROKE}"/>',
            text(x, y, "in", DIM, 2), icon(a, x - w / 4 - .4, y, 4.4), icon(b, x + w / 4 + .4, y, 4.4)]

# the names, once
CHAR, shown = FONT_SIZE * .6, list(dict.fromkeys(n for chain, _ in LOOPS for n in chain))
wide = [ICON + 1.5 + len(NAMES.get(n, n)) * CHAR for n in shown]
gap = (hi - lo - sum(wide)) / max(len(shown) - 1, 1)
x = lo
for name, w in zip(shown, wide):
    out += [icon(name, x + ICON / 2, -lo + 14), text(x + ICON + 1.5, -lo + 14, NAMES.get(name, name), INK, FONT_SIZE, "start")]
    x += w + gap
for (a, b), (x, y) in points.items(): print(f"{a} in {b}: 10^{x}")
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
