#!/usr/bin/env python3
"""Draws software/hardware as parallel lines, one from every layer: .svg, plus .pdf and .png if Chrome is there.

On a line every layer runs in the one before it. Up the lines is software, down is hardware. Every step
has a slowdown in both directions, and those two decide how it looks:

    length:     both together, up + down: how far apart the two layers are (the arrow in the middle is the axis)
    gradient:   the difference, (down - up) / (down + up): how clearly the upper one is the software.
                1: black to blue. 0: pale, as much one as the other. Below 0: the other way around.

Any layer can be the first: every line starts from another one. Amber is that layer, and where it comes back.

Across, the thickness and the number of lines: how easily one layer can be translated into the next.
That is computed from how small the translation is (SIZE): the shortest instructions to build the next layer, if this
one is all you have. One line is 10 GB, and every factor ten smaller is one more.
Any layer can be the one a line starts from; the space between the three lines means nothing.
"""
import base64, lzma, math, shutil, subprocess, sys, tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve()

CYCLE = ["Computer", "Language", "Minecraft"]   # each in the one before it, and the first in the last again
# the lines: (the layer it starts from, what that is in itself: only for the colour behind it), above and below the arrow
ABOVE = [("Physics", ""), ("Biology", "Physics"), ("Minecraft", "Language")]
BELOW = []
BEHIND = "any layer"                    # what all of them come out of
# (A, B): size in bytes of the instructions to build A out of B. Or a file with them, "like/this.c": then its compressed
# size is measured, which is the closest you can compute to the shortest description. The numbers are rough estimates
SIZE = {
    ("Computer", "Physics"): 1e10,      # the drawing of a chip
    ("Computer", "Biology"): 8e8,       # the human genome: 3.1 billion letters of 2 bits. A brain that can calculate
    ("Language", "Computer"): 1e5,      # a small compiler
    ("Minecraft", "Language"): 2.5e7,   # the game itself
    ("Computer", "Minecraft"): 5e5,     # a computer built out of its blocks
}
MOST, UNKNOWN = 8, 4                    # lines at the end of the axis (1 kB), and for "any layer"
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
SCALE, APART = 7, 34                  # one power of ten along the lines, and the space between them
WAY, GLOW = .9, .26                     # space every line takes on both sides of the line, and the strength of a region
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
    low, high = (HARDWARE, SOFTWARE) if lean >= 0 else (SOFTWARE, HARDWARE)
    return mix(NEITHER, low, abs(lean)), NEITHER, mix(NEITHER, high, abs(lean))
R = math.sqrt(.5)
def at(along, off=0): return (along - off) * R, -(along + off) * R      # off: to the upper left
def word(p, s, size, color, anchor="middle", more=""):
    return f'<text x="{p[0]:.2f}" y="{p[1] + size * .35:.2f}" font-size="{size}" fill="{color}" text-anchor="{anchor}" {more}>{escape(s)}</text>'
def grade(name, a, b, stops):
    (x1, y1), (x2, y2) = at(a), at(b)
    return (f'<linearGradient id="{name}" gradientUnits="userSpaceOnUse" x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}">'
            + "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in stops) + "</linearGradient>")
power = lambda v: "10" + str(v).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")) + "×"

def ease(a, b):                         # the number of lines
    if (a, b) not in SIZE: sys.exit(f"SIZE has nothing for: {a} in {b}")
    size = SIZE[a, b]
    if isinstance(size, str): size = len(lzma.compress((HERE.parent / size).read_bytes(), preset=9))
    return min(MOST, max(1, round(11 - math.log10(size))))
under, over, nodes, count = [], [], [], 0
def part(a, b, off, lean, many, seen=(1, 1, 1)):      # seen: how visible at the start, in the middle and at the end; one step: a lobe, with the line through it
    global count
    count += 1
    (x, y), long, stops = at((a + b) / 2, off), (b - a) / 2, [(o, f'{c}" stop-opacity="{v}') for o, c, v in zip((0, .5, 1), colors(lean), seen)]
    under.append(f'<linearGradient id="lobe{count}">' + "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in stops) + "</linearGradient>"
                 + f'<ellipse rx="{long:.2f}" ry="{many * WAY:.2f}" transform="translate({x:.2f} {y:.2f}) rotate(-45)" fill="url(#lobe{count})" fill-opacity="{GLOW}"/>'
                 + f'<g transform="translate({x:.2f} {y:.2f}) rotate(-45)" fill="none" stroke="url(#lobe{count})" stroke-width=".3" stroke-opacity=".75">'
                 + "".join(f'<path d="M{-long:.2f} 0A{long:.2f} {k * WAY:.2f} 0 0 {side} {long:.2f} 0"/>' for k in range(1, many + 1) for side in (0, 1)) + "</g>")
    (x1, y1), (x2, y2) = at(a, off), at(b, off)
    over.append(grade(f"step{count}", a, b, stops) + f'<path d="M{x1:.2f} {y1:.2f}L{x2:.2f} {y2:.2f}" stroke="url(#step{count})" stroke-width="{LINE}"/>')
def lean(a, b):
    up, down = step(a, b)
    if up + down <= 0: sys.exit(f"{a} in {b}: at least one direction has to cost something")
    return (down - up) / (up + down)
def after(name): return CYCLE[(CYCLE.index(name) + 1) % len(CYCLE)] if name in CYCLE else CYCLE[0]
def row(first, inside, off):            # one line, from one layer
    global count
    name, place, before = first, 0, lean(first, inside) if (first, inside) in STEP else 1
    part(-2 * RUNS_ON[0], 0, off, before, UNKNOWN, (0, 0, 1))
    while True:
        up = after(name)
        now, long = lean(up, name), sum(step(up, name))
        count += 1
        x, y = at(place * SCALE, off)
        r, own = NODE * (1.2 if place == 0 else 1), name == first
        size = r * 1.2
        if own: nodes.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r + 1.6:.2f}" fill="{BACKGROUND}" stroke="{AMBER}" stroke-width=".9"/>')
        nodes.extend([grade(f"node{count}", place * SCALE - r, place * SCALE + r, [(.3, colors(before)[2]), (.7, colors(now)[0])]),    # to what is below, to what is above
                      f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{BACKGROUND}" stroke="url(#node{count})" stroke-width="{STROKE}"/>',
                      f'<g transform="translate({x - size / 2:.2f} {y - size / 2:.2f}) scale({size / 24:.4f})" fill="none" stroke="{INK}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{ICONS.get(name, "")}</g>',
                      word((x + r + (3 if own else 2.2), y + 4.2), name, LABEL * (1.2 if place == 0 else 1), INK, "start")])
        if place >= UNTIL: break
        part(place * SCALE, (place + long) * SCALE, off, now, ease(up, name))
        name, place, before = up, place + long, now
    part(place * SCALE, place * SCALE + max(long * SCALE, RUNS_ON[1]), off, now, ease(up, name), (1, .5, 0))
    return place * SCALE
ends = [row(*line, (len(ABOVE) - k) * APART) for k, line in enumerate(ABOVE)] + [row(*line, -(k + 1) * APART) for k, line in enumerate(BELOW)]

# the arrow between them, which is the axis
power = lambda v: "10" + str(v).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")) + "×"
first, final, words = -12, max(ends) + 12, []
edge = len(ABOVE) * APART + 8, -len(BELOW) * APART - 8
for v in range(0, UNTIL + 3, 10):       # the same distance on every line
    (x1, y1), (x2, y2) = at(v * SCALE, edge[0]), at(v * SCALE, edge[1])
    under.insert(0, f'<path d="M{x1:.2f} {y1:.2f}L{x2:.2f} {y2:.2f}" stroke="#dce0e5" stroke-width=".35"/>')
def along(spot, s, size, color):
    x, y = at(spot)
    return f'<text transform="translate({x:.2f} {y:.2f}) rotate(-45)" y="{size * .33:.2f}" font-size="{size}" fill="{color}" text-anchor="middle">{s}</text>'
marks = [(v * SCALE, power(v), NUMBER, DIM) for v in range(0, UNTIL + 3, 10)] + [
    (5 * SCALE, "hardware", BIG, HARDWARE), (15 * SCALE, "slowdown", NUMBER * 1.15, DIM), (25 * SCALE, "software", BIG, SOFTWARE)]
words.append(grade("axis", first, final, [(0, HARDWARE), (.5, NEITHER), (1, SOFTWARE)]))
cursor = first + 3
for spot, s, size, color in [*sorted(marks), (final - 3, "", 0, "")]:
    half = len(s) * size * .3 + (1.6 if s else 0)
    if spot - half > cursor:
        (x1, y1), (x2, y2) = at(cursor), at(spot - half)
        words.append(f'<path d="M{x1:.2f} {y1:.2f}L{x2:.2f} {y2:.2f}" stroke="url(#axis)" stroke-width="1.1"/>')
    if s: words.append(along(spot, s, size, color))
    cursor = spot + half
for tip, way, color in ((first, -1, HARDWARE), (final, 1, SOFTWARE)):
    corners = [at(tip), at(tip - way * 4.4, 2.4), at(tip - way * 4.4, -2.4)]
    words.append('<path d="M' + "L".join(f"{u:.2f} {v:.2f}" for u, v in corners) + f'Z" fill="{color}"/>')

rows = [(len(ABOVE) - k) * APART for k in range(len(ABOVE))] + [-(k + 1) * APART for k in range(len(BELOW))]
x, y = at(-RUNS_ON[0] - 5, (rows[0] + rows[-1]) / 2)
words.append(f'<text transform="translate({x:.2f} {y:.2f}) rotate(45)" y="{LABEL * .35:.2f}" font-size="{LABEL}" fill="{DIM}" text-anchor="middle">{BEHIND}</text>')
# the other axis, across, out of the first region: from one line to all of them
spot, near, title, size = sum(step(after(ABOVE[0][0]), ABOVE[0][0])) / 2 * SCALE, rows[0] + 7, "ease of translation", LABEL
half, most = len(title) * size * .3 + 1.6, MOST
far = near + 2 * half
def fan(p, q):                          # the part of it between p and q
    for k in range(-most, most + 1):
        (x1, y1), (x2, y2) = (at(spot + k * WAY * (o - near) / (far - near), o) for o in (p, q))
        words.append(f'<path d="M{x1:.2f} {y1:.2f}L{x2:.2f} {y2:.2f}" stroke="{DIM}" stroke-width="{.3 if k else 1.1}" stroke-opacity="{.6 if k else 1}"/>')
fan(near, far)
x, y = at(spot + most * WAY + 4.5, near + half)
words.append(f'<text transform="translate({x:.2f} {y:.2f}) rotate(45)" y="{size * .33:.2f}" font-size="{size}" fill="{DIM}" text-anchor="middle">{title}</text>')
for k, t in ((2, "1 GB"), (5, "1 MB"), (8, "1 kB")):
    x, y = at(spot - k * WAY - 3.5, near + (far - near) * k / most)
    words.append(f'<text transform="translate({x:.2f} {y:.2f}) rotate(45)" y="{NUMBER * .33:.2f}" font-size="{NUMBER}" fill="{DIM}" text-anchor="middle">{t}</text>')
words.append('<path d="M' + "L".join("{:.2f} {:.2f}".format(*at(spot + u, far + v)) for u, v in ((0, 4.4), (2.4, 0), (-2.4, 0))) + f'Z" fill="{DIM}"/>')
start, end = -RUNS_ON[0] - 6, max(ends) + RUNS_ON[1]
left, bottom = at(start, edge[0] - 4)[0], -at(start, edge[1] + 4)[1]
right, top = at(end, edge[1] + 4)[0], -at(end, edge[0] - 4)[1]
left = min(left, at(spot - most * WAY - 5, far + 5)[0] - 4)     # room for the other axis
low, high = left, top
WIDTH, height = round(right - left, 2), round(top - bottom, 2)
out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="{low:.2f} {-high:.2f} {WIDTH} {height}">
<defs><style>{face} text{{font-family:'JetBrainsMono','JetBrains Mono',monospace}}</style></defs>
<rect x="{low:.2f}" y="{-high:.2f}" width="{WIDTH}" height="{height}" fill="{BACKGROUND}"/>
<g>''', *under, *over, "</g>", *nodes, *words, "</svg>"]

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
