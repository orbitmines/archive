#!/usr/bin/env python3
"""Draws software and hardware as two ways of looking at the same thing: .svg, plus .pdf and .png if Chrome is there.

There is one chain of layers, drawn twice. Above the diagonal you look from the corner outwards: all
that is further along is software. Below it you look back from the other end: all of that same chain
is hardware. Every box is joined to its mirror image, the same relation from the other perspective.
The next box always continues with the same layer, and where it is, is everything up to there added up:

    right:  all the way in, log10(how many times slower): Minecraft in Language in Computer in Physics,
            or in the mirror image Physics in Computer in Language in Minecraft
    up:     the way back, the same chain the other way round

After the last layer the chain goes on with itself, through all layers in between, again and again
(amber). Every round is drawn smaller, so only the part up to the first one is to scale.
"""
import base64, math, shutil, subprocess, sys, tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve()

CORNER = "Physics"                      # what you look from
CHAIN = ["Computer", "Language", "Minecraft"]   # each in the one before it; then the first again, in the last
BESIDE = ["Biology"]                    # also directly in the corner one
# (A, B): slowdown of A in B, and of B in A, in powers of ten. Rough estimates: change or add any.
STEP = {
    ("Computer", "Physics"): (0, 11),   # just runs; atoms: around a microsecond a day
    ("Biology", "Physics"): (0, 21),    # just runs; a person calculating atoms by hand
    ("Language", "Computer"): (2, 2),   # an interpreter; an emulator
    ("Minecraft", "Language"): (0, 3),  # just runs; built out of blocks, on a sped-up server
    ("Computer", "Minecraft"): (5, 2),  # the same blocks; an interpreter
}
OTHER = ("Minecraft", 2, 19.4)          # where "any other layer" branches off, and its place, which means nothing
NAMES = {"Language": "Programming language"}    # longer names for the list
ANY = "any other layer"

# drawn inside a point, as lines on a 24 x 24 grid; a layer without one just gets no icon
ICONS = {
    ANY: '<circle cx="12" cy="12" r="8.5" stroke-dasharray="3.6 3.08"/>',
    "Minecraft": '<path d="M12 2L21 7V17L12 22L3 17V7ZM3 7L12 12L21 7M12 12V22"/>',
    "Language": '<path d="M7 6L1.5 12L7 18M17 6L22.5 12L17 18M14 4L10 20"/>',
    "Computer": '<rect x="2" y="3" width="20" height="14" rx="1.5"/><path d="M12 17V21M7.5 21H16.5"/>',
    "Biology": '<path d="M17.0 2.0L16.9 2.5L16.8 3.0L16.5 3.5L16.0 4.0L15.5 4.5L14.9 5.0L14.3 5.5L13.5 6.0L12.8 6.5L12.0 7.0L11.2 7.5L10.5 8.0L9.7 8.5L9.1 9.0L8.5 9.5L8.0 10.0L7.5 10.5L7.2 11.0L7.1 11.5L7.0 12.0L7.1 12.5L7.2 13.0L7.5 13.5L8.0 14.0L8.5 14.5L9.1 15.0L9.7 15.5L10.5 16.0L11.2 16.5L12.0 17.0L12.8 17.5L13.5 18.0L14.3 18.5L14.9 19.0L15.5 19.5L16.0 20.0L16.5 20.5L16.8 21.0L16.9 21.5L17.0 22.0M7.0 2.0L7.1 2.5L7.2 3.0L7.5 3.5L8.0 4.0L8.5 4.5L9.1 5.0L9.7 5.5L10.5 6.0L11.2 6.5L12.0 7.0L12.8 7.5L13.5 8.0L14.3 8.5L14.9 9.0L15.5 9.5L16.0 10.0L16.5 10.5L16.8 11.0L16.9 11.5L17.0 12.0L16.9 12.5L16.8 13.0L16.5 13.5L16.0 14.0L15.5 14.5L14.9 15.0L14.3 15.5L13.5 16.0L12.8 16.5L12.0 17.0L11.2 17.5L10.5 18.0L9.7 18.5L9.1 19.0L8.5 19.5L8.0 20.0L7.5 20.5L7.2 21.0L7.1 21.5L7.0 22.0M7.2 3H16.8M9.1 5H14.9M9.1 9H14.9M7.0 11.99H17.0M9.1 15H14.9M9.1 19H14.9M7.2 21H16.8"/>',
    "Physics": '<circle cx="12" cy="12" r="9.5"/><circle cx="12" cy="12" r="3.2" fill="#1c2127"/>'
               '<circle cx="18.7" cy="5.3" r="4" fill="#fff" stroke="none"/><circle cx="18.7" cy="5.3" r="1.6" fill="#1c2127"/>',
}

BACKGROUND, INK, DIM = "#ffffff", "#1c2127", "#5f6b7c"
HARDWARE, SOFTWARE, AMBER = "#1c2127", "#2d72d2", "#f0b429"

# all in millimetres, or in powers of ten where it says so
SCALE, EDGE = 5.3, 3                    # length of one power of ten, space around the corner (powers of ten)
SMALLER, SMALLEST = .66, .03            # size of every next round, and where to stop
TINT = .26                              # strength of the gradient between the two sides
PNG_SCALE, PAD = 27.2, 2                # pixels per mm, edge around everything
FONT_SIZE = 2.8
BOX, STROKE, LINE, ROUND = (13.4, 7), .9, 1.1, 5.6      # size of a box, line thickness, the corner
WORDS = ((2.25, 5.5), (6, 2.1))       # where "software" and "hardware" are (powers of ten)
EYE = '<path d="M1.5 12C5 6 8.5 4.5 12 4.5S19 6 22.5 12C19 18 15.5 19.5 12 19.5S5 18 1.5 12Z"/><circle cx="12" cy="12" r="3.4" fill="#1c2127"/>'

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
    return f'<text x="{x:.3f}" y="{y + size * .35:.3f}" font-size="{size:.3f}" fill="{fill}" text-anchor="{anchor}" {more}>{escape(s)}</text>'
def icon(name, x, y, size):
    return (f'<g transform="translate({x - size / 2:.3f} {y - size / 2:.3f}) scale({size / 24:.5f})" fill="none" stroke="{INK}" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{ICONS.get(name, "")}</g>')
def step(a, b):
    if (a, b) not in STEP: sys.exit(f"STEP has nothing for: {a} in {b}")
    return STEP[a, b]
flip = lambda p: (p[1], p[0])

# --- the chain, above the diagonal: (what, in what, where, size)
chain, at, size, before = [], (0, 0), 1, CORNER
while size > SMALLEST:
    for a in CHAIN:
        dx, dy = step(a, before)
        at = at[0] + dx * size, at[1] + dy * size
        chain.append((a, before, at, size))
        before = a
    size *= SMALLER
X, Y = lambda v: v * SCALE, lambda v: -v * SCALE

lines, boxes, far = [], [], [0]         # far: how far it all reaches (powers of ten)
def box(a, b, p, size, color, dashed=False):    # a in b
    x, y, w, h = X(p[0]), Y(p[1]), BOX[0] * size, BOX[1] * size
    far[0] = max(far[0], p[0] + w / 2 / SCALE, p[1] + h / 2 / SCALE)
    dash = f'stroke-dasharray="{1.5 * size} {1.2 * size}"' if dashed else ""
    boxes.extend([f'<rect x="{x - w / 2:.3f}" y="{y - h / 2:.3f}" width="{w:.3f}" height="{h:.3f}" rx="{h / 2:.3f}" fill="{BACKGROUND}" stroke="{color}" '
                  f'stroke-width="{STROKE * size:.3f}" {dash}/>',
                  text(x, y, "in", DIM, 1.9 * size), icon(a, x - w / 4 - .3 * size, y, 4.1 * size), icon(b, x + w / 4 + .3 * size, y, 4.1 * size)])
def line(p, q, size, color, more=""):
    lines.append(f'<path d="M{X(p[0]):.3f} {Y(p[1]):.3f}L{X(q[0]):.3f} {Y(q[1]):.3f}" stroke="{color}" stroke-width="{LINE * size:.3f}" stroke-linecap="round" {more}/>')
def between(name, p, q, colors):
    return (f'<linearGradient id="{name}" gradientUnits="userSpaceOnUse" x1="{X(p[0]):.3f}" y1="{Y(p[1]):.3f}" x2="{X(q[0]):.3f}" y2="{Y(q[1]):.3f}">'
            f'<stop offset="0" stop-color="{colors[0]}"/><stop offset="1" stop-color="{colors[1]}"/></linearGradient>')
def head(p, q, size, color, t=1.0, gap=0.0):    # arrow head on the way from p to q
    (x1, y1), (x2, y2) = (X(p[0]), Y(p[1])), (X(q[0]), Y(q[1]))
    d = math.hypot(x2 - x1, y2 - y1)
    u, v = (x2 - x1) / d, (y2 - y1) / d
    x, y = x1 + u * (d * t - gap), y1 + v * (d * t - gap)
    bx, by, w = x - u * size, y - v * size, size * .55
    lines.append(f'<path d="M{x:.3f} {y:.3f}L{bx - v * w:.3f} {by + u * w:.3f}L{bx + v * w:.3f} {by - u * w:.3f}Z" fill="{color}"/>')
    return bx, by
ups = [(0, 0), *(p for _, _, p, _ in chain)]
wide = max(ups, key=lambda p: p[1] - p[0])
path = "L".join(f"{X(x):.3f} {Y(y):.3f}" for x, y in [*ups, *map(flip, reversed(ups))])
lines.append(between("sides", wide, flip(wide), (SOFTWARE, HARDWARE)) + f'<path d="M{path}Z" fill="url(#sides)" fill-opacity="{TINT}"/>')
for k, (_, _, p, size) in enumerate(chain):     # the same relation, from the other perspective
    lines.append(between(f"same{k}", p, flip(p), (SOFTWARE, HARDWARE)))
    line(p, flip(p), size * .5, f"url(#same{k})")
middle = (sum(ups[-1]) / 2,) * 2
line((0, 0), middle, .28, DIM, 'stroke-dasharray="1.2 1.2"')
for p, (_, _, q, size) in zip(ups, chain):      # outwards above the diagonal, back below it
    line(p, q, size, SOFTWARE)
    line(flip(p), flip(q), size, HARDWARE)
    if math.dist(p, q) > 4 * size:
        head(p, q, 3.4 * size, SOFTWARE, .6)
        head(flip(q), flip(p), 3.4 * size, HARDWARE, .5)
again = [(p, size) for a, _, p, size in chain if a == CHAIN[-1]]
for (p, big), (q, small) in zip(again, again[1:]):      # to itself, past the layers in between
    if small < .1: break
    gap = lambda size: (BOX[1] / 2 * size + .9 * small) * math.sqrt(2)
    for a, b, near in ((p, q, small), (flip(q), flip(p), big)):
        x, y = head(a, b, 3.4 * small, AMBER, 1, gap(near))
        lines.append(f'<path d="M{X(a[0]):.3f} {Y(a[1]):.3f}L{x:.3f} {y:.3f}" stroke="{AMBER}" stroke-width="{LINE * small * 1.3:.3f}"/>')

for n in BESIDE:                        # around the outside, straight out of the corner
    x, y = step(n, CORNER)
    for way, color in ((lambda p: p, SOFTWARE), (flip, HARDWARE)):
        (a, b), (c, d), (e, f) = way((-3, y * .3)), way((-3, y * .7)), way((x, y))
        lines.append(f'<path d="M0 0C{X(a)} {Y(b)} {X(c)} {Y(d)} {X(e)} {Y(f)}" fill="none" stroke="{color}" stroke-width="{LINE}"/>')
    box(n, CORNER, (x, y), 1, SOFTWARE)
    box(CORNER, n, (y, x), 1, HARDWARE)
n, *p = OTHER
start = next(at for a, _, at, _ in chain if a == n)
for q, a, pair, color in ((p, start, (ANY, n), SOFTWARE), (flip(p), flip(start), (n, ANY), HARDWARE)):
    line(a, q, .65, color, 'stroke-dasharray="1.5 1.5"')
    box(*pair, q, 1, color, True)
for a, b, p, size in reversed(chain):
    box(a, b, p, size, AMBER if a == CHAIN[-1] else SOFTWARE)
    box(b, a, flip(p), size, AMBER if a == CHAIN[-1] else HARDWARE)
boxes += [f'<circle r="{ROUND}" fill="{BACKGROUND}" stroke="{INK}" stroke-width="{STROKE * 1.3}"/>', icon(CORNER, 0, 0, ROUND * 1.25)]

lo, hi = -EDGE * SCALE, far[0] * SCALE + 1
left, top = lo - 6 - PAD, -hi - PAD
WIDTH, height = round(hi + PAD - left, 2), round(-lo + 17 + PAD - top, 2)
out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="{left:.3f} {top:.3f} {WIDTH} {height}">
<defs><style>{face} text{{font-family:'JetBrainsMono','JetBrains Mono',monospace}}</style></defs>
<rect x="{left:.3f}" y="{top:.3f}" width="{WIDTH}" height="{height}" fill="{BACKGROUND}"/>
<path d="M{lo} {-hi:.3f}V{-lo}H{hi:.3f}" fill="none" stroke="#dce0e5" stroke-width=".4"/>''', *lines]
ICONS["eye"] = EYE
for (x, y), word, color, looks, dy in zip(WORDS, ("software", "hardware"), (SOFTWARE, HARDWARE), (CORNER, CHAIN[-1]), (-5.2, 5.2)):
    out += [text(X(x), Y(y), word, color, 4), icon("eye", X(x) - 3.4, Y(y) + dy, 5.4), icon(looks, X(x) + 3.4, Y(y) + dy, 4.6)]
out += boxes
power = lambda v: "10" + str(v).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")) + "×"
for v, across, along in [*((v, power(v), power(v)) for v in (0, 10, 20)), (5, "slowdown", "slowdown"), (15, "all the way in", "the way back")]:
    out += [text(X(v), -lo + 4, across, DIM), text(0, 0, along, DIM, more=f'transform="translate({lo - 4} {Y(v)}) rotate(-90)"')]

# the names, once
shown, CHAR = [CORNER, *BESIDE, *CHAIN, ANY], FONT_SIZE * .6
wide = [6.2 + len(NAMES.get(n, n)) * CHAR for n in shown]
gap = (hi - left - PAD - sum(wide)) / (len(shown) - 1)
x = left + PAD
for name, w in zip(shown, wide):
    out += [icon(name, x + 2.5, -lo + 13, 5), text(x + 6.2, -lo + 13, NAMES.get(name, name), INK, FONT_SIZE, "start")]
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
