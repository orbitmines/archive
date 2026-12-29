#!/usr/bin/env python3
"""Draws how easily layers simulate each other: .svg, plus .pdf and .png if Chrome is there.

A point is not a layer but a pair, "A in B": A simulated in terms of B.

    right:  cost(A in B) = log10(how many times slower than the real A)
    up:     cost(B in A), the same the other way round

Near the corner both are easy: close together. Above the diagonal A is the software of the two, below
it the hardware, on it neither. Costs add up through layers in between, so going from A through B back
to A is adding two arrows: that loop always ends on the diagonal.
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
    ("Computer", "Minecraft"): 9,       # redstone: about one step a second, instead of a billion
    ("Computer", "Biology"): 10,        # a person calculating by hand
    ("Biology", "Computer"): 3,         # a brain, neuron by neuron
}
# what to draw: (A, B) and where its name goes from the middle of the point: right, up, alignment
POINTS = {
    ("Language", "Computer"): (-4, 6, "start"),
    ("Minecraft", "Computer"): (3, -6, "start"),
    ("Computer", "Minecraft"): (9.8, 0, "start"),
    ("Physics", "Computer"): (9.8, 0, "start"),
    ("Physics", "Minecraft"): (8.5, 6, "end"),
    ("Biology", "Physics"): (9.8, 0, "start"),
}
LOOP = ("Minecraft", "Computer")        # self-reference: the first, through the second, back in itself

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
SCALE, EDGE = 5, 1.5                    # length of one power of ten, space around the points (powers of ten)
GRAIN, FAINT = 3.2, .38                 # distance between background dots, their strength
PNG_SCALE, PAD = 27.2, 2                # pixels per mm, edge around everything
FONT_SIZE, SMALL, ICON = 2.8, 2.8, 5
BOX, STROKE = (17, 7.4), .7             # size of a point, line thickness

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
where = {(a, b): (cost[a, b], cost[b, a]) for a, b in POINTS}
lost = [f"{a} in {b}" for (a, b), at in where.items() if math.inf in at]
if lost: sys.exit("No chain of costs in both directions for: " + ", ".join(lost))
points = {pair: (at, name) for (pair, at), name in zip(where.items(), POINTS.values())}
if LOOP:
    a, b = LOOP
    there, back = cost[a, b], cost[b, a]
    points[a, a] = ((there + back,) * 2, (0, 6, "middle"))

size = max(max(at) for at, _ in points.values()) + EDGE
X, Y = lambda v: v * SCALE, lambda v: -v * SCALE
lo, hi = -EDGE * SCALE, size * SCALE
left, top = lo - 6 - PAD, -hi - PAD
WIDTH, height = round(hi + PAD - left, 2), round(-lo + 11 + PAD - top, 2)
out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="{left} {top} {WIDTH} {height}">
<defs><style>{face} text{{font-family:'JetBrainsMono','JetBrains Mono',monospace}}</style></defs>
<rect x="{left}" y="{top}" width="{WIDTH}" height="{height}" fill="{BACKGROUND}"/>''']

# the space: software on one side of the diagonal, hardware on the other
steps = int((hi - lo) / GRAIN)
for i in range(steps + 1):
    for j in range(steps + 1):
        x, y = lo + i * (hi - lo) / steps, lo + j * (hi - lo) / steps
        lean = (y - x) / (hi - lo)
        color = mix(BACKGROUND, SOFTWARE if lean > 0 else HARDWARE, FAINT * (.25 + .75 * min(abs(lean) * 1.6, 1)))
        out.append(f'<circle cx="{x:.2f}" cy="{-y:.2f}" r=".42" fill="{color}"/>')
out.append(f'<path d="M{lo} {-lo}L{hi} {-hi}" stroke="{DIM}" stroke-width=".3" stroke-dasharray="1.2 1.2"/>')
power = lambda v: "10" + str(v).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")) + "×"
for v in range(0, int(size) + 1, 10):
    out += [text(X(v), -lo + 4, power(v), DIM, SMALL),
            text(0, 0, power(v), DIM, SMALL, more=f'transform="translate({lo - 4} {Y(v)}) rotate(-90)"')]
out += [text(hi / 2, -lo + 9, "slowdown of A in B", DIM, SMALL),
        text(0, 0, "slowdown of B in A", DIM, SMALL, more=f'transform="translate({lo - 4} {Y(15 if size > 20 else size / 2)}) rotate(-90)"'),
        text(hi - 2, -hi / 3, "A is hardware", HARDWARE, 3.8, "end"), text(hi / 3, -hi + 14, "A is software", SOFTWARE, 3.8, "start")]

if LOOP:                                # there and back, and the other way round: together a loop
    end = there + back
    corners = [(0, 0), (there, back), (end, end), (back, there)]
    out.append('<path d="M' + "L".join(f"{X(x)} {Y(y)}" for x, y in corners) + f'Z" fill="none" stroke="{AMBER}" stroke-width="1" stroke-linejoin="round"/>')
    for (x1, y1), (x2, y2) in zip(corners, corners[1:] + corners[:1]):
        d = math.hypot(x2 - x1, y2 - y1)
        u, v = (x2 - x1) / d, (y1 - y2) / d
        out.append(head((X(x1 + (x2 - x1) * .55), Y(y1 + (y2 - y1) * .55)), (u, v), 3, AMBER))
    out.append(f'<circle cx="0" cy="0" r="1.7" fill="{BACKGROUND}" stroke="{AMBER}" stroke-width="1"/>')

for (a, b), ((x, y), (dx, dy, anchor)) in points.items():      # names first, so they never cover a point
    out.append(text(X(x) + dx, Y(y) - dy, f"{a} in {b}", INK, FONT_SIZE, anchor))
for (a, b), ((x, y), _) in points.items():
    x, y = X(x), Y(y)
    w, h = BOX
    out.append(f'<rect x="{x - w / 2}" y="{y - h / 2}" width="{w}" height="{h}" rx="{h / 2}" fill="{BACKGROUND}" stroke="{AMBER if a == b else INK}" stroke-width="{STROKE}"/>')
    for name, cx in ((a, x - w / 4 - .3), (b, x + w / 4 + .3)):
        if name in ICONS:
            out.append(f'<g transform="translate({cx - ICON / 2:.2f} {y - ICON / 2:.2f}) scale({ICON / 24:.4f})" fill="none" stroke="{INK}" '
                       f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</g>')
    out.append(text(x, y, "in", DIM, 2.2))
    print(f"{a} in {b}: 10^{cost[a, b] if a != b else there + back}, {b} in {a}: 10^{cost[b, a] if a != b else there + back}")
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
