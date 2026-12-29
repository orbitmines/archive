#!/usr/bin/env python3
"""Draws software/hardware as a mirror that repeats: .svg, plus .pdf and .png if Chrome is there.

A box is not a layer but a pair, "A in B": A simulated in terms of B.

    right:  cost(A in B) = log10(how many times slower than the real A)
    up:     cost(B in A), the same the other way round

Above the diagonal A is the software of the two, below it the hardware, and "B in A" is always the
mirror image of "A in B". Costs add up through the layers. So going from a layer, through others, back
to that same layer is always the same step along the diagonal, wherever you start: the amber arrows.
After it everything repeats, one level deeper, without ever closing.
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
BASE = "Physics"                        # everything on the outside is in this
CYCLE = ["Computer", "Language", "Minecraft"]   # one in the other, and then the first again, in the last
BESIDE = ["Biology"]                    # also directly in the base, not part of the cycle
# any other layer: (in what, right, up). Only the place it branches off means something.
OTHER = [("Physics", 0, 7.6), ("Minecraft", 2, 19.2), ("Biology", 2.8, 23.2)]
NAMES = {"Language": "Programming language"}    # longer names for the list below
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
SCALE, EDGE, SIZE = 5.8, 2.6, 25        # length of one power of ten; space at the start, and the end (powers of ten)
FADE = (14, 20.5)                       # where along the diagonal it fades out (powers of ten)
TINT = (.2, .42)                        # strength of the gradient: outside, and along the diagonal
PNG_SCALE, PAD = 27.2, 2                # pixels per mm, edge around everything
FONT_SIZE, SMALL, ICON = 2.8, 2.8, 5
BOX, STROKE = (15, 7.6), .9             # size of a box, line thickness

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
def at(a, b):
    if math.inf in (cost[a, b], cost[b, a]): sys.exit(f"No chain of costs in both directions for: {a}, {b}")
    return cost[a, b], cost[b, a]
first, last = CYCLE[0], CYCLE[-1]
once = sum(at(last, first))             # once through all layers, back to the same one
if once <= 0: sys.exit("The cycle has to cost something, or it never moves")
add = lambda p, d: (p[0] + d, p[1] + d)
flip = lambda p: (p[1], p[0])

boxes, climb, beads = {}, [(0, 0)], []  # position -> pair
for k in range(math.ceil(SIZE / once) + 1):
    for n in CYCLE:                     # the outside: everything in the base
        climb.append(add(at(n, BASE), k * once))
        boxes[climb[-1]] = (n, BASE)
    side = [add(at(n, first), k * once) for n in CYCLE[1:]]     # along the diagonal: in each other
    for n, p in zip(CYCLE[1:], side): boxes[p] = (n, first)
    boxes[add((0, 0), (k + 1) * once)] = (last, last)
    beads.append([add((0, 0), k * once), *side, add((0, 0), (k + 1) * once)])
for n in BESIDE: boxes[at(n, BASE)] = (n, BASE)
for n, x, y in OTHER: boxes[x, y] = (ANY, n)
boxes.update({flip(p): (b, a) for p, (a, b) in list(boxes.items()) if p[0] != p[1]})

X, Y = lambda v: v * SCALE, lambda v: -v * SCALE
lo, hi = -EDGE * SCALE, SIZE * SCALE
left, top = lo - 6 - PAD, -hi - PAD
WIDTH, height = round(hi + PAD - left, 2), round(-lo + 18 + PAD - top, 2)
MIDDLE = mix(HARDWARE, SOFTWARE, .5)     # on the diagonal: as much one as the other
def shade(p): return MIDDLE if p[0] == p[1] else SOFTWARE if p[1] > p[0] else HARDWARE
def icon(name, x, y, size=ICON):
    return (f'<g transform="translate({x - size / 2:.2f} {y - size / 2:.2f}) scale({size / 24:.4f})" fill="none" stroke="{INK}" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{ICONS.get(name, "")}</g>')
def gradient(name, p, q, stops):
    return (f'<linearGradient id="{name}" gradientUnits="userSpaceOnUse" x1="{X(p[0])}" y1="{Y(p[1])}" x2="{X(q[0])}" y2="{Y(q[1])}">'
            + "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in stops) + "</linearGradient>")
def area(name, half, strength):         # a side and its mirror image, with the gradient in between
    wide = max(half, key=lambda p: p[1] - p[0])
    path = "L".join(f"{X(x)} {Y(y)}" for x, y in [*half, *map(flip, reversed(half))])
    return [gradient(name, wide, flip(wide), [(0, SOFTWARE), (1, HARDWARE)]),
            f'<path d="M{path}Z" fill="{BACKGROUND}"/><path d="M{path}Z" fill="url(#{name})" fill-opacity="{strength}"/>']
def side(name, half):                   # the lines from box to box, on both sides
    made = []
    for i, (p, q) in enumerate(zip(half, half[1:])):
        for m, (a, b) in enumerate(((p, q), (flip(p), flip(q)))):
            made += [gradient(f"{name}{i}{m}", a, b, [(0, shade(a)), (1, shade(b))]),
                     f'<path d="M{X(a[0])} {Y(a[1])}L{X(b[0])} {Y(b[1])}" stroke="url(#{name}{i}{m})" stroke-width="1.1" stroke-linecap="round"/>']
    return made
def again(p):                           # one step deeper, to the same pair
    gap = BOX[1] / 2 + 1.1              # from the edge of one box to the edge of the next
    x, y, x2, y2 = X(p[0]), Y(p[1]), X(p[0] + once) - gap, Y(p[1] + once) + gap
    return [f'<path d="M{x} {y}L{x2 - 1.5} {y2 + 1.5}" stroke="{AMBER}" stroke-width="1.1"/>', head((x2, y2), (.7071, -.7071), 3.2, AMBER)]

out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="{left} {top} {WIDTH} {height}">
<defs><style>{face} text{{font-family:'JetBrainsMono','JetBrains Mono',monospace}}</style>
{gradient("fade", (FADE[0],) * 2, (FADE[1],) * 2, [(0, "#fff"), (1, "#000")])}
<mask id="open" maskUnits="userSpaceOnUse" x="{left}" y="{top}" width="{WIDTH}" height="{height}"><rect x="{left}" y="{top}" width="{WIDTH}" height="{height}" fill="url(#fade)"/></mask></defs>
<rect x="{left}" y="{top}" width="{WIDTH}" height="{height}" fill="{BACKGROUND}"/>
<path d="M{lo} {-hi}V{-lo}H{hi}" fill="none" stroke="#dce0e5" stroke-width=".4"/>''']
power = lambda v: "10" + str(v).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")) + "×"
for v, words in [*((v, power(v)) for v in range(0, SIZE, 10)), (5, "A in B"), (15, "slowdown")]:
    out += [text(X(v), -lo + 4, words, DIM, SMALL),
            text(0, 0, "B in A" if v == 5 else words, DIM, SMALL, more=f'transform="translate({lo - 4} {Y(v)}) rotate(-90)"')]

out.append('<g mask="url(#open)">')
out += area("outside", climb, TINT[0])
for k, half in enumerate(beads): out += area(f"bead{k}-", half, TINT[1])
out.append(f'<path d="M{lo} {-lo}L{hi} {-hi}" stroke="{DIM}" stroke-width=".3" stroke-dasharray="1.2 1.2"/>')
for x, y, word, color in ((6, 14.4, "software", SOFTWARE), (13.6, 5, "hardware", HARDWARE)):
    out.append(f'<text x="{X(x):.2f}" y="{Y(y):.2f}" font-size="5.4" fill="{color}" text-anchor="middle">{word}</text>')
# next to it: around the outside, straight out of the base
for n in BESIDE:
    x, y = at(n, BASE)
    for a, b, c, d, color in ((-3, y * .3, -3, y * .7, SOFTWARE), (y * .3, -3, y * .7, -3, HARDWARE)):
        ex, ey = (x, y) if color == SOFTWARE else (y, x)
        out.append(f'<path d="M0 0C{X(a)} {Y(b)} {X(c)} {Y(d)} {X(ex)} {Y(ey)}" fill="none" stroke="{color}" stroke-width="1.1"/>')
for n, x, y in OTHER:
    if n == BASE: continue              # lies on the line already
    p = at(n, BASE)
    for a, b in ((p, (x, y)), (flip(p), (y, x))):
        out.append(f'<path d="M{X(a[0])} {Y(a[1])}L{X(b[0])} {Y(b[1])}" stroke="{shade(a)}" stroke-width=".7" stroke-dasharray="1.5 1.2"/>')
out += side("climb", climb)
for k, half in enumerate(beads): out += side(f"line{k}-", half)
for k in range(len(beads)): out += again((k * once,) * 2)
p = at(last, BASE)
out += again(p) + again(flip(p))
out.append(f'<circle cx="0" cy="0" r="1.9" fill="{BACKGROUND}" stroke="{AMBER}" stroke-width="1.1"/>')
for (px, py), (a, b) in boxes.items():
    x, y, (w, h) = X(px), Y(py), BOX
    if px * SCALE + w / 2 > hi or py * SCALE + h / 2 > hi or (px + py) / 2 > FADE[1]: continue
    other = ANY in (a, b)
    out += [f'<rect x="{x - w / 2}" y="{y - h / 2}" width="{w}" height="{h}" rx="{h / 2}" fill="{BACKGROUND}" stroke="{AMBER if a == b else shade((px, py))}" '
            f'stroke-width="{.6 if other else STROKE}" {'stroke-dasharray="1.5 1.2"' if other else ""}/>',
            text(x, y, "in", DIM, 2), icon(a, x - w / 4 - .4, y, 4.4), icon(b, x + w / 4 + .4, y, 4.4)]
out.append("</g>")

# the names, once
shown, CHAR = [BASE, *BESIDE, *CYCLE, ANY], FONT_SIZE * .6
wide = [ICON + 1.2 + len(NAMES.get(n, n)) * CHAR for n in shown]
gap = (hi - left - PAD - sum(wide)) / (len(shown) - 1)
x = left + PAD
for name, w in zip(shown, wide):
    out += [icon(name, x + ICON / 2, -lo + 13), text(x + ICON + 1.2, -lo + 13, NAMES.get(name, name), INK, FONT_SIZE, "start")]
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
