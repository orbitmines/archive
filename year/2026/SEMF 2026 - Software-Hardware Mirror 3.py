#!/usr/bin/env python3
"""Draws software/hardware as a mirror that repeats: .svg, plus .pdf and .png if Chrome is there.

Every node is a layer, running in the one before it. It is one chain, looked at from both ends:

    above the diagonal, from the corner outwards:   everything further along is software
    below it, mirrored, looking back:               everything on the way is hardware

Where a node is, is everything up to there added up, from the corner:

    right:  all the way in, log10(how many times slower)
    up:     the way back, the same chain the other way round

Both meet on the diagonal, at the last layer. From there it goes through all layers back to itself
(amber), again and again, each time smaller: a fractal. Those are not to scale.
"""
import base64, math, shutil, subprocess, sys, tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve()

# (A, B): what the step from B to A adds, in powers of ten: (slowdown of A in B, slowdown of B in A).
# Rough estimates: change or add any.
STEP = {
    ("Computer", "Physics"): (0, 11),   # just runs; atoms: around a microsecond a day
    ("Biology", "Physics"): (0, 21),    # just runs; a person calculating atoms by hand
    ("Language", "Computer"): (2, 2),   # an interpreter; an emulator
    ("Minecraft", "Language"): (0, 3),  # just runs; built out of blocks, on a sped-up server
    ("Computer", "Minecraft"): (5, 2),  # the same blocks; an interpreter
}
BASE = "Physics"                        # in the corner: where you start
CYCLE = ["Computer", "Language", "Minecraft"]   # one in the other, and then the first again, in the last
BESIDE = ["Biology"]                    # also directly in the base, not part of the cycle
# any other layer: (in what, right, up). Only the place it branches off means something.
OTHER = [("Minecraft", 2, 19.2), ("Biology", 2.8, 23.2)]
ANY = "any other layer"

# drawn inside a point, as lines on a 24 x 24 grid; a layer without one just gets no icon
ICONS = {
    "eye": '<path d="M1.5 12C5 6 8.5 4.5 12 4.5S19 6 22.5 12C19 18 15.5 19.5 12 19.5S5 18 1.5 12Z"/><circle cx="12" cy="12" r="3.4" fill="#1c2127"/>',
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
SMALLER, SMALLEST = .54, .02            # size of every next round along the diagonal, and where to stop
TINT = (.2, .42)                        # strength of the gradient: outside, and along the diagonal
PNG_SCALE, PAD = 27.2, 2                # pixels per mm, edge around everything
FONT_SIZE, SMALL, ICON = 2.8, 2.8, 5
NODE, STROKE, ROUND = 4.5, .95, 6       # radius of a node, line thickness, radius of the corner
LABEL = 3.3                             # size of the names
WORDS = ((3.3, 7.6), (7.9, 3.1))            # where "software" and "hardware" are (powers of ten)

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

# --- follow the steps
def step(a, b):
    if (a, b) not in STEP: sys.exit(f"STEP has nothing for: {a} in {b}")
    return STEP[a, b]
add = lambda p, d: (p[0] + d[0], p[1] + d[1])
flip = lambda p: (p[1], p[0])
def follow(start, at, layers):          # [(position, what, in what)], every layer in the one before it
    made = []
    for n in layers:
        at = add(at, step(n, start))
        made.append((at, n, start))
        start = n
    return made
last = CYCLE[-1]
around = follow(last, (0, 0), CYCLE)    # once through all layers, back to the same one
once, other_way = around[-1][0]
if once != other_way or once <= 0: sys.exit(f"Once around has to cost the same both ways, but is {once} and {other_way}")

outside = follow(BASE, (0, 0), CYCLE)
place = {BASE: (0, 0), **{a: p for p, a, _ in outside}}
for n in BESIDE: place[n] = step(n, BASE)
centre = sum(place[last]) / 2           # where the two sides meet
climb = [(0, 0), *(p for p, *_ in outside), (centre, centre)]

# (where, layer, size, colour of the ring, where its name goes)
nodes = []
def both(p, name, z, above, below):     # a node and its mirror image
    nodes.extend([(p, name, z, SOFTWARE, above), (flip(p), name, z, HARDWARE, below)])
for k, (p, a, _) in enumerate(outside): both(p, a, 1, "left" if k == 1 else "right", "above" if k == 1 else "below")
for n in BESIDE: both(place[n], n, 1, "right", "right")
for k, (n, x, y) in enumerate(OTHER): both((x, y), ANY, 1, "right" if k == 0 else "", "above" if k == 0 else "")
beads, meet, at, size = [], [((centre, centre), 1)], centre, 1      # along the diagonal, from the last layer to itself
while size > SMALLEST:
    here = [((at + p[0] * size, at + p[1] * size), a) for p, a, _ in around]
    for p, a in here[:-1]: nodes += [(flip(p), a, size, SOFTWARE, "left"), (p, a, size, HARDWARE, "right")]
    beads.append(([(at, at), *(flip(p) for p, _ in here)], size))
    at += once * size
    size *= SMALLER
    meet.append(((at, at), size))
nodes += [(p, last, z, AMBER, "corner" if k else "left") for k, (p, z) in enumerate(meet)]
nodes = [(p, a, z, AMBER if a == last else c, w) for p, a, z, c, w in nodes]

X, Y = lambda v: v * SCALE, lambda v: -v * SCALE
lo, hi = -EDGE * SCALE, SIZE * SCALE
left, top = lo - 6 - PAD, -hi - PAD
WIDTH, height = round(hi + PAD - left, 2), round(-lo + 6 + PAD - top, 2)
MIDDLE = mix(HARDWARE, SOFTWARE, .5)     # on the diagonal: as much one as the other
def shade(p): return MIDDLE if p[0] == p[1] else SOFTWARE if p[1] > p[0] else HARDWARE
def icon(name, x, y, size=ICON):
    return (f'<g transform="translate({x - size / 2:.3f} {y - size / 2:.3f}) scale({size / 24:.5f})" fill="none" stroke="{INK}" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{ICONS.get(name, "")}</g>')
def gradient(name, p, q, stops):
    return (f'<linearGradient id="{name}" gradientUnits="userSpaceOnUse" x1="{X(p[0])}" y1="{Y(p[1])}" x2="{X(q[0])}" y2="{Y(q[1])}">'
            + "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in stops) + "</linearGradient>")
def area(name, half, strength):         # a side and its mirror image, with the gradient in between
    wide = max(half, key=lambda p: p[1] - p[0])
    path = "L".join(f"{X(x)} {Y(y)}" for x, y in [*half, *map(flip, reversed(half))])
    return [gradient(name, wide, flip(wide), [(0, SOFTWARE), (1, HARDWARE)]),
            f'<path d="M{path}Z" fill="{BACKGROUND}"/><path d="M{path}Z" fill="url(#{name})" fill-opacity="{strength}"/>']
def side(name, half, z=1):                   # the lines from box to box, on both sides
    made = []
    for i, (p, q) in enumerate(zip(half, half[1:])):
        for m, (a, b) in enumerate(((p, q), (flip(p), flip(q)))):
            made += [gradient(f"{name}{i}{m}", a, b, [(0, shade(a)), (1, shade(b))]),
                     f'<path d="M{X(a[0])} {Y(a[1])}L{X(b[0])} {Y(b[1])}" stroke="url(#{name}{i}{m})" stroke-width="{1.1 * z:.3f}" stroke-linecap="round"/>']
            d = math.dist(a, b)
            if d > 4.5 * z:             # outwards above the diagonal, back below it
                (u, v), (e, f) = (a, b) if shade((a[0] + b[0], a[1] + b[1])) == SOFTWARE else (b, a)
                t = .55 if m == 0 else .5
                made.append(head((X(u + (e - u) * t), Y(v + (f - v) * t)), ((e - u) / d, (v - f) / d), 3.2 * z, SOFTWARE if (a[1] + b[1]) > (a[0] + b[0]) else HARDWARE))
    return made
def again(p, q, z, near):               # to itself, past the layers in between
    gap = (NODE * near + 1.1 * z) * .7071   # from the edge of the next node
    x, y, x2, y2 = X(p), Y(p), X(q) - gap, Y(q) + gap
    return [f'<path d="M{x} {y}L{x2 - 1.5 * z} {y2 + 1.5 * z}" stroke="{AMBER}" stroke-width="{1.1 * z:.3f}"/>', head((x2, y2), (.7071, -.7071), 3.2 * z, AMBER)]
def word(x, y, s, size, color, anchor="middle"):
    return f'<text x="{x:.3f}" y="{y + size * .35:.3f}" font-size="{size:.3f}" fill="{color}" text-anchor="{anchor}">{escape(s)}</text>'
def draw(p, name, z, color, where):
    x, y, n, other = X(p[0]), Y(p[1]), NODE * z, name == ANY
    dash = f'stroke-dasharray="{n * math.pi / 8:.3f}"' if other else ""     # an open ring: could be anything
    made = [f'<circle cx="{x:.3f}" cy="{y:.3f}" r="{n:.3f}" fill="{BACKGROUND}" stroke="{color}" stroke-width="{(.7 if other else STROKE) * z:.3f}" {dash}/>']
    if not other: made.append(icon(name, x, y, 5.2 * z))
    away, size = n + 1.7 * z, (LABEL * .85 if other else LABEL) * z
    dx, dy, anchor = {"right": (away, 0, "start"), "left": (-away, 0, "end"), "above": (0, -away - .8 * z, "middle"),
                      "below": (0, away + .8 * z, "middle"), "corner": (away, 2.6 * z, "start"), "": (0, 0, "")}[where]
    if anchor and size > .4: made.append(word(x + dx, y + dy, name, size, DIM if other else INK, anchor))
    return made

out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="{left} {top} {WIDTH} {height}">
<defs><style>{face} text{{font-family:'JetBrainsMono','JetBrains Mono',monospace}}</style></defs>
<rect x="{left}" y="{top}" width="{WIDTH}" height="{height}" fill="{BACKGROUND}"/>
<path d="M{lo} {-hi}V{-lo}H{hi}" fill="none" stroke="#dce0e5" stroke-width=".4"/>''']
power = lambda v: "10" + str(v).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")) + "×"
for v, words in [*((v, power(v)) for v in range(0, SIZE, 10)), (5, "slowdown"), (15, "all the way in")]:
    out += [text(X(v), -lo + 4, words, DIM, SMALL),
            text(0, 0, {15: "the way back"}.get(v, words), DIM, SMALL, more=f'transform="translate({lo - 4} {Y(v)}) rotate(-90)"')]

out += area("outside", climb, TINT[0])
for k, (half, _) in enumerate(beads): out += area(f"bead{k}-", half, TINT[1])
out.append(f'<path d="M0 0L{hi} {-hi}" stroke="{DIM}" stroke-width=".3" stroke-dasharray="1.2 1.2"/>')
# from where you look
for (x, y), what, color, looks in zip(WORDS, ("software", "hardware"), (SOFTWARE, HARDWARE), (BASE, last)):
    says, size = f"from {looks}", 2.7
    wide = 6 + len(says) * size * .6
    out += [word(X(x), Y(y), what, 5.6, color), icon("eye", X(x) - wide / 2 + 2.2, Y(y) + 5.8, 4.6), word(X(x) - wide / 2 + 6, Y(y) + 5.8, says, size, DIM, "start")]
# next to it: around the outside, straight out of the base
for n in BESIDE:
    x, y = place[n]
    for a, b, c, d, color in ((-3, y * .3, -3, y * .7, SOFTWARE), (y * .3, -3, y * .7, -3, HARDWARE)):
        ex, ey = (x, y) if color == SOFTWARE else (y, x)
        out.append(f'<path d="M0 0C{X(a)} {Y(b)} {X(c)} {Y(d)} {X(ex)} {Y(ey)}" fill="none" stroke="{color}" stroke-width="1.1"/>')
for n, x, y in OTHER:
    p = place[n]
    for a, b in ((p, (x, y)), (flip(p), (y, x))):
        out.append(f'<path d="M{X(a[0])} {Y(a[1])}L{X(b[0])} {Y(b[1])}" stroke="{shade(a)}" stroke-width=".7" stroke-dasharray="1.5 1.2"/>')
out += side("climb", climb)
for k, (half, z) in enumerate(beads): out += side(f"line{k}-", half, z)
for (half, z), (p, _), (q, near) in zip(beads, meet, meet[1:]): out += again(p[0], q[0], z, near)
for node in sorted(nodes, key=lambda n: n[2]): out += draw(*node)
out += [f'<circle cx="0" cy="0" r="{ROUND}" fill="{BACKGROUND}" stroke="{INK}" stroke-width="{STROKE * 1.3}"/>', icon(BASE, 0, 0, 7.4), word(0, ROUND + 3.4, BASE, LABEL, INK)]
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
