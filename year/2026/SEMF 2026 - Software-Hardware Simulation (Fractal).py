#!/usr/bin/env python3
"""Draws how easily layers simulate each other: .svg, plus .pdf and .png if Chrome is there.

A box is a step, "A in B": A simulated in terms of B. The next box always continues with the same layer.
Where it is, is everything from the corner up to there added up:

    right:  all the way in, log10(how many times slower)
    up:     the way back, the same chain the other way round

Above the diagonal you look from the corner outwards: what is further along is software. Below it is the
mirror image, looking back: the same chain as hardware. A loop ends at the layer it started with.

The last layer of the chain (amber) is the corner of the same picture again, smaller, inside this one: a
fractal. Only the first picture is to scale.
"""
import base64, math, shutil, subprocess, sys, tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve()

# (A, B): cost of simulating A in B, in powers of ten. Rough estimates: change or add any.
COST = {
    ("Computer", "Physics"): 0,         # it just runs
    ("Physics", "Computer"): 11,        # atoms: around a microsecond a day
    ("Language", "Computer"): 2,        # an interpreter
    ("Computer", "Language"): 2,        # an emulator
    ("Minecraft", "Language"): 0,       # it just runs
    ("Language", "Minecraft"): 3,       # built out of blocks, on a sped-up server
    ("Biology", "Physics"): 0,          # it just runs
    ("Physics", "Biology"): 21,         # a person calculating atoms by hand
}
CORNER = "Physics"
CHAIN = ["Computer", "Language", "Minecraft"]   # each in the one before it; the last one has it all in itself again
BESIDE = "Biology"                      # also directly in the corner: the loop around it
OTHER = (2, 19.25)                      # "any other layer" in the last one; its place means nothing
NAMES = {"Language": "Programming language"}    # longer names for the list below
ANY = "any other layer"

# drawn inside a point, as lines on a 24 x 24 grid; a layer without one just gets no icon
ICONS = {
    ANY: '<circle cx="12" cy="12" r="8.5" stroke-dasharray="3.6 3.08"/>',
    "eye": '<path d="M1.5 12C5 6 8.5 4.5 12 4.5S19 6 22.5 12C19 18 15.5 19.5 12 19.5S5 18 1.5 12Z"/><circle cx="12" cy="12" r="3.4" fill="#1c2127"/>',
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
SCALE, EDGE = 5.6, 2.9                  # length of one power of ten, space around the points (powers of ten)
TINT = .2                               # strength of the gradient inside each loop
PNG_SCALE, PAD = 27.2, 2                # pixels per mm, edge around everything
FONT_SIZE, SMALL, ICON = 2.8, 2.8, 5
BOX, STROKE, ROUND = (15, 7.6), .9, 5.4 # size of a box, line thickness, a layer itself
INSIDE, SMALLER, SMALLEST = 5.5, .5, .02        # corner of the picture inside (powers of ten), its size, where to stop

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

# --- the loops, from the corner: up, across the diagonal, and back down the mirror image
def costs(a, b):
    if (a, b) not in COST or (b, a) not in COST: sys.exit(f"COST needs both {a} in {b} and {b} in {a}")
    return COST[a, b], COST[b, a]
flip = lambda p: (p[1], p[0])
up, at = [], (0, 0)
for b, a in zip([CORNER, *CHAIN], CHAIN):
    x, y = costs(a, b)
    at = at[0] + x, at[1] + y
    up.append(at)
end = (sum(at),) * 2                    # there and back
beside = costs(BESIDE, CORNER)
around = (sum(beside),) * 2

size = max(*end, *around) + 2.2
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
out += [text(X(5), -lo + 4, "slowdown", DIM, SMALL), text(X(15), -lo + 4, "all the way in", DIM, SMALL),
        text(0, 0, "slowdown", DIM, SMALL, more=f'transform="translate({lo - 4} {Y(5)}) rotate(-90)"'),
        text(0, 0, "the way back", DIM, SMALL, more=f'transform="translate({lo - 4} {Y(15)}) rotate(-90)"')]
MIDDLE = mix(HARDWARE, SOFTWARE, .5)     # on the diagonal: as much one as the other
def shade(at): return MIDDLE if at[0] == at[1] else SOFTWARE if at[1] > at[0] else HARDWARE
def gradient(name, start, end, colors):
    stops = "".join(f'<stop offset="{i / (len(colors) - 1)}" stop-color="{c}"/>' for i, c in enumerate(colors))
    return (f'<linearGradient id="{name}" gradientUnits="userSpaceOnUse" x1="{X(start[0])}" y1="{Y(start[1])}" '
            f'x2="{X(end[0])}" y2="{Y(end[1])}">{stops}</linearGradient>')
def fill(name, corners, strength):      # between the boxes
    far = max(corners, key=lambda p: p[1] - p[0])
    path = "L".join(f"{X(x):.3f} {Y(y):.3f}" for x, y in corners)
    return [gradient(name, far, flip(far), [SOFTWARE, HARDWARE]), f'<path d="M{path}Z" fill="{BACKGROUND}"/>',
            f'<path d="M{path}Z" fill="url(#{name})" fill-opacity="{strength:.2f}"/>']
def side(name, p, q, z, colors=None):   # and from box to box
    d, colors = math.hypot(q[0] - p[0], q[1] - p[1]), colors or [shade(p), shade(q)]
    made = [gradient(name, p, q, colors), f'<path d="M{X(p[0]):.3f} {Y(p[1]):.3f}L{X(q[0]):.3f} {Y(q[1]):.3f}" stroke="url(#{name})" stroke-width="{1.1 * z:.3f}"/>']
    if d * SCALE > 20 * z:              # no room for an arrow on a short step
        made.append(head((X(p[0] + (q[0] - p[0]) * .55), Y(p[1] + (q[1] - p[1]) * .55)), ((q[0] - p[0]) / d, (p[1] - q[1]) / d), 3.2 * z, mix(*colors, .55)))
    return made
def small(x, y, z): return f'<text x="{x:.3f}" y="{y + .7 * z:.3f}" font-size="{2 * z:.3f}" fill="{DIM}" text-anchor="middle">in</text>'
def box(a, b, p, z=1, color=None, dash=""):
    x, y, w, h = X(p[0]), Y(p[1]), BOX[0] * z, BOX[1] * z
    return [f'<rect x="{x - w / 2:.3f}" y="{y - h / 2:.3f}" width="{w:.3f}" height="{h:.3f}" rx="{h / 2:.3f}" fill="{BACKGROUND}" stroke="{color or shade(p)}" stroke-width="{STROKE * z:.3f}" {dash}/>',
            small(x, y, z), icon(a, x - w / 4 - .4 * z, y, 4.4 * z), icon(b, x + w / 4 + .4 * z, y, 4.4 * z)]
def itself(a, p, z, color):
    return [f'<circle cx="{X(p[0]):.3f}" cy="{Y(p[1]):.3f}" r="{ROUND * z:.3f}" fill="{BACKGROUND}" stroke="{color}" stroke-width="{STROKE * 1.2 * z:.3f}"/>', icon(a, X(p[0]), Y(p[1]), 6.4 * z)]

def picture(corner, o, z, depth=0):     # the loop from a layer to itself, and the same in there
    if z < SMALLEST: return []
    put = lambda p: (o + p[0] * z, o + p[1] * z)
    there, back = [put(p) for p in up], [put(flip(p)) for p in up]
    start, stop, color = put((0, 0)), put(end), AMBER if depth else INK
    corners = [start, *there, stop, *reversed(back)]
    made = fill(f"fill{depth}", corners, TINT * min(1.6 + depth * .5, 2.6))
    made.append(f'<path d="M{X(o):.3f} {Y(o):.3f}L{X(stop[0]):.3f} {Y(stop[1]):.3f}" stroke="{DIM}" stroke-width="{.3 * z:.3f}" stroke-dasharray="{1.2 * z:.3f}"/>')
    for i, (p, q) in enumerate(zip(corners, corners[1:] + corners[:1])):
        made += side(f"side{depth}-{i}", p, q, z, [AMBER, AMBER] if depth and stop in (p, q) else None)
    inside = put((INSIDE, INSIDE))      # the last layer is the corner of the next one
    for way in (lambda p: p, flip):
        curve = [way(p) for p in (up[-1], (4.6, 15.6), (3.6, 9), (INSIDE, INSIDE))]
        a, b, c, d = [(X(x), Y(y)) for x, y in map(put, curve)]
        made.append(f'<path d="M{a[0]:.3f} {a[1]:.3f}C{b[0]:.3f} {b[1]:.3f} {c[0]:.3f} {c[1]:.3f} {d[0]:.3f} {d[1]:.3f}" fill="none" stroke="{AMBER}" stroke-width="{.8 * z:.3f}" stroke-dasharray="{1.6 * z:.3f} {1.2 * z:.3f}"/>')
    made += picture(CHAIN[-1], inside[0], z * SMALLER, depth + 1)
    for a, b, p, q in zip(CHAIN, [corner, *CHAIN], there, back):
        last = AMBER if a == CHAIN[-1] else None
        made += box(a, b, p, z, last) + box(b, a, q, z, last)
    return made + itself(corner, start, z, color) + itself(corner, stop, z, color)

# the loop around it, through the other one
out += fill("around", [(0, 0), beside, around, flip(beside)], TINT)
out.append(f'<path d="M{lo} {-lo}L{hi} {-hi}" stroke="{DIM}" stroke-width=".3" stroke-dasharray="1.2 1.2"/>')
x, y = beside
for way, color, turn in ((lambda p: p, SOFTWARE, 1), (flip, HARDWARE, -1)):
    a, b, c = [(X(u), Y(v)) for u, v in map(way, ((-2.6, y * .3), (-2.6, y * .7), beside))]
    out.append(f'<path d="M0 0C{a[0]} {a[1]} {b[0]} {b[1]} {c[0]} {c[1]}" fill="none" stroke="{color}" stroke-width="1.1"/>')
    middle = way((x / 8 - 1.95, y / 2 + .3 * turn))
    out.append(head((X(middle[0]), Y(middle[1])), (0, -1) if turn > 0 else (-1, 0), 3.2, color))
out += side("around1", beside, around, 1) + side("around2", around, flip(beside), 1)
main = picture(CORNER, 0, 1)
out += main
for p, start, pair in ((OTHER, up[-1], (ANY, CHAIN[-1])), (flip(OTHER), flip(up[-1]), (CHAIN[-1], ANY))):
    towards = [(a + (b - a) * t) for t in (.26, 1) for a, b in zip(start, p)] if p[1] > p[0] else [start[0] + BOX[0] / 2 / SCALE, start[1], *p]
    out.append(f'<path d="M{X(towards[0])} {Y(towards[1])}L{X(towards[2])} {Y(towards[3])}" stroke="{shade(p)}" stroke-width=".7" stroke-dasharray="1.2 1"/>')
    out += box(*pair, p, 1, None, 'stroke-dasharray="1.5 1.2"')
out += box(BESIDE, CORNER, beside) + box(CORNER, BESIDE, flip(beside)) + itself(CORNER, around, 1, INK)

# which way you look
for x, y, word, color, looks, dy in ((2.3, 7, "software", SOFTWARE, CORNER, -5.2), (7, 2.6, "hardware", HARDWARE, CHAIN[-1], 5.2)):
    out += [f'<text x="{X(x):.2f}" y="{Y(y) + 1.4:.2f}" font-size="4" fill="{color}" text-anchor="middle">{word}</text>',
            icon("eye", X(x) - 3.4, Y(y) + dy, 5.2), icon(looks, X(x) + 3.4, Y(y) + dy, 4.6)]

# the names, once
CHAR, shown = FONT_SIZE * .6, [CORNER, BESIDE, *CHAIN, ANY]
wide = [ICON + 1.5 + len(NAMES.get(n, n)) * CHAR for n in shown]
gap = (hi - left - PAD - sum(wide)) / max(len(shown) - 1, 1)
x = left + PAD
for name, w in zip(shown, wide):
    out += [icon(name, x + ICON / 2, -lo + 14), text(x + ICON + 1.5, -lo + 14, NAMES.get(name, name), INK, FONT_SIZE, "start")]
    x += w + gap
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
