#!/usr/bin/env python3
"""Draws software/hardware as a line that branches: .svg, plus .pdf and .png if Chrome is there.

On a line every layer runs in the one before it. Up the lines is software, down is hardware.

    length:     the slowdown of a step, there and back added up (STEP). The arrow is the axis, from the first layer
    colour:     how reprogrammable the hardware is: black is what it keeps for itself, blue what the software controls.
                Where it turns over is log(bits it can set) / log(all the bits there are) (BITS)
    enclosed:   fully reprogrammable, or as good as (FULL)
    thickness:  how easily the one can be translated into the other: from 10 GB, and every factor ten smaller is one
                thicker (SIZE). Striped: we don't have a translation yet

Amber is the first layer of a line, if it comes back: in itself, through the layers in between.
The space between the lines means nothing.
"""
import base64, lzma, math, shutil, subprocess, sys, tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve()

# every layer is in the one before it
MAIN = ["Physics", "Computer", "Language", "Minecraft"]
BRANCH = ["Physics", "Biology", "Computer"]     # starts from the first one of MAIN
BELOW = ["Minecraft", "Computer", "Language", "Minecraft", "Computer", "Physics"]     # a line of its own, from another layer
BEHIND = "any layer"                    # what the first ones are in
# (A, B): what it takes today to build A out of B: the size in bytes of something real that does it, by order of
# magnitude and from memory, not looked up. None: nobody can do it yet (striped). Or a file, "like/this.c": then its
# compressed size is measured
SIZE = {
    ("Computer", "Physics"): 1e10,      # the drawing of a modern chip, and that still needs the factory
    ("Biology", "Physics"): None,       # nobody has built a living cell from only non-living parts
    ("Computer", "Biology"): 1e5,       # the manual of a simple processor, for a person who follows it by hand
    ("Language", "Computer"): 1e5,      # a small C compiler, like TCC
    ("Minecraft", "Language"): 2.5e7,   # the game itself, without sounds and music
    ("Physics", "Computer"): 1e7,       # a program that simulates molecules: only a small piece, and approximately
    ("Computer", "Minecraft"): 5e5,     # a saved build of a working computer
}
MOST, UNKNOWN = 8, 4                    # thickness at the end of the axis (1 kB), and for "any layer"
FULL = .9                               # from how much control on it counts as fully reprogrammable
# (A, B): slowdown of A in B (up), and of B in A (down), in powers of ten: how much slower than the real thing, with
# what we have today, on one ordinary computer with a good graphics card. By order of magnitude, from memory
# The pieces they come from:
#   a processor does about 5 x 10^9 instructions a second; a person by hand about one in 20 seconds
#   molecules on a graphics card: about a microsecond a day, for some 25,000 atoms: 86400 s / 10^-6 s = 10^11
#   the same by hand: the card does some 10^12 useful calculations a second, a person 0.03: 10^14 slower again
#   a processor built in Minecraft: about 1 step a second, 10^4 on a server made for it, 8 bits instead of 64: 10^7
#   a brain of simplified neurons: about 100 times slower on some 10^4 graphics cards: 10^6 on one
STEP = {
    ("Computer", "Physics"): (0, 11),   # just runs; molecules on a graphics card
    ("Physics", "Computer"): (11, 0),   # the same, the other way around
    ("Biology", "Physics"): (0, 25),    # just runs; the same molecules, calculated by hand
    ("Computer", "Biology"): (11, 6),   # a person doing the instructions by hand; a brain on one graphics card
    ("Language", "Computer"): (.5, 1),  # a small compiler, around 3 times slower than a good one; a fast emulator, 10 times
    ("Minecraft", "Language"): (0, 7),  # just runs; a program on the processor built in Minecraft
    ("Computer", "Minecraft"): (7, 0),  # that processor; the game just runs
}

# (A, B): how many bits of B A can set, out of how many there are. By order of magnitude, from memory
BITS = {
    ("Computer", "Physics"): (1e13, 1e26),      # its memory and disk; the state of all of its atoms
    ("Biology", "Physics"): (1e15, 1e29),       # the connections in a brain; all the atoms of a body
    ("Computer", "Biology"): (1e4, 1e15),       # what is on the paper; the brain of who is calculating
    ("Language", "Computer"): (1e12, 1e13),     # nearly everything, except what the system keeps for itself
    ("Minecraft", "Language"): (1e8, 1e11),     # the blocks around you; all the memory of the running program
    ("Computer", "Minecraft"): (1e4, 1e8),      # the switches of that computer; the blocks around you
    ("Physics", "Computer"): (1e7, 1e13),       # 25,000 atoms; all the memory and disk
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
SCALE, APART = 5.4, 28                  # one power of ten along the lines, and the space between them
THICK, STRIPED = .8, 1.6                # thickness of a line for every step of ease, and of a striped one
NODE, STROKE = 3.4, 1.2                 # radius of a node, its ring
RUNS_ON = 18                            # how far the line goes on before the first layer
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
R = math.sqrt(.5)
def at(along, off=0): return (along - off) * R, -(along + off) * R      # off: to the upper left
def word(p, s, size, color, anchor="middle", more=""):
    return f'<text x="{p[0]:.2f}" y="{p[1] + size * .35:.2f}" font-size="{size}" fill="{color}" text-anchor="{anchor}" {more}>{escape(s)}</text>'
def grade(name, a, b, stops):
    (x1, y1), (x2, y2) = at(a), at(b)
    return (f'<linearGradient id="{name}" gradientUnits="userSpaceOnUse" x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}">'
            + "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in stops) + "</linearGradient>")
power = lambda v: "10" + str(v).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")) + "×"

def ease(a, b):                         # the thickness
    if (a, b) not in SIZE: sys.exit(f"SIZE has nothing for: {a} in {b}")
    size = SIZE[a, b]
    if size is None: return 0
    if isinstance(size, str): size = len(lzma.compress((HERE.parent / size).read_bytes(), preset=9))
    return min(MOST, max(1, round(11 - math.log10(size))))
def control(a, b):
    if (a, b) not in BITS: sys.exit(f"BITS has nothing for: {a} in {b}")
    can, total = BITS[a, b]
    return min(1, math.log10(can) / math.log10(total))
under, over, nodes, count = [], [], [], 0
def line(points, share, many, seen=(1, 1)):     # one step; seen: how visible at the start and at the end
    global count
    count += 1
    (x1, y1), (x2, y2) = points[0], points[-1]
    path, turn = "M" + "L".join(f"{x:.2f} {y:.2f}" for x, y in points), 1 - share
    if share >= FULL: stops = [(0, SOFTWARE), (1, SOFTWARE)]
    else: stops = [(0, HARDWARE), (max(0, turn - .3), HARDWARE), (turn, NEITHER), (min(1, turn + .3), SOFTWARE), (1, SOFTWARE)]
    over.append(f'<linearGradient id="line{count}" gradientUnits="userSpaceOnUse" x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}">'
                + "".join(f'<stop offset="{o:.3f}" stop-color="{c}" stop-opacity="{seen[0] + (seen[1] - seen[0]) * o:.2f}"/>' for o, c in stops) + "</linearGradient>"
                + f'<path d="{path}" fill="none" stroke="url(#line{count})" stroke-width="{many * THICK or STRIPED:.2f}"{"" if many else DASHED}/>')
    if share >= FULL and seen == (1, 1):        # enclosed
        for w, c in ((2 * NODE + 5.2, SOFTWARE), (2 * NODE + 3.8, mix(BACKGROUND, SOFTWARE, .16))):
            under.append(f'<path d="{path}" fill="none" stroke="{c}" stroke-width="{w:.2f}" stroke-linecap="round"/>')
DASHED = ' stroke-dasharray="2.4 1.6"'
def bent(a, b, off, to):                # the points of a step that goes over to another line
    long, points = b - a, []
    ends = [(a, off), (a + long * .30, off + (to - off) * .75), (a + long * .52, to), (b, to)]
    for k in range(81):
        t = k / 80
        w = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3
        points.append(at(*(sum(c * e[i] for c, e in zip(w, ends)) for i in (0, 1))))
    return points
def node(name, spot, off, before, now, first=False, own=False, aside=0):
    global count
    count += 1
    (x, y), r = at(spot, off), NODE * (1.2 if first else 1)
    size = r * 1.2
    if own: nodes.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r + 1.6:.2f}" fill="{BACKGROUND}" stroke="{AMBER}" stroke-width=".9"/>')
    nodes.extend([f'<linearGradient id="node{count}" gradientUnits="userSpaceOnUse" x1="{x - r * R:.2f}" y1="{y + r * R:.2f}" x2="{x + r * R:.2f}" y2="{y - r * R:.2f}">'
                  f'<stop offset=".3" stop-color="{before}"/><stop offset=".7" stop-color="{now}"/></linearGradient>',     # to what is below, to what is above
                  f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{BACKGROUND}" stroke="url(#node{count})" stroke-width="{STROKE}"/>',
                  f'<g transform="translate({x - size / 2:.2f} {y - size / 2:.2f}) scale({size / 24:.4f})" fill="none" stroke="{INK}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{ICONS.get(name, "")}</g>',
                  word((x + r + (3 if own else 2.2) + aside, y + 4.2 + aside * .3), name, LABEL * (1.2 if first else 1), INK, "start")])
def row(names, off, start=None):        # one line; start: the line it branches from
    place, enclosed = 0, False
    if start is None: line([at(-RUNS_ON, off), at(0, off)], 1, UNKNOWN, (0, 1))
    for k, name in enumerate(names):
        up = names[k + 1] if k + 1 < len(names) else None
        share = control(up, name) if up else 1
        if k or start is None:          # below it is the software, above it the hardware, unless that is fully reprogrammable
            node(name, place * SCALE, off, SOFTWARE, SOFTWARE if share >= FULL else HARDWARE, k == 0, name == names[0] and names.count(name) > 1,
                 1.3 if enclosed or up and share >= FULL else 0)
        enclosed = share >= FULL
        if not up: return place * SCALE
        to = place + sum(step(up, name))
        line(bent(0, to * SCALE, start, off) if k == 0 and start is not None else [at(place * SCALE, off), at(to * SCALE, off)], share, ease(up, name))
        place = to
high_line, low_line, below = 3.1 * APART, 2.1 * APART, 1.15 * APART
ends = [row(BRANCH, low_line, high_line), row(MAIN, high_line), row(BELOW, below)]
UNTIL = int(max(ends) / SCALE)

# the arrow below them, which is the axis
power = lambda v: "10" + str(v).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")) + "×"
first, final, words = -12, max(ends) + 12, []
edge = high_line + 8, -8
for v in range(0, UNTIL + 1, 10):       # the same distance on every line
    (x1, y1), (x2, y2) = at(v * SCALE, edge[0] if v * SCALE < ends[1] else low_line + 8 if v * SCALE < ends[0] else below + 8), at(v * SCALE, edge[1])
    under.insert(0, f'<path d="M{x1:.2f} {y1:.2f}L{x2:.2f} {y2:.2f}" stroke="#dce0e5" stroke-width=".35"/>')
def along(spot, s, size, color):
    x, y = at(spot)
    return f'<text transform="translate({x:.2f} {y:.2f}) rotate(-45)" y="{size * .33:.2f}" font-size="{size}" fill="{color}" text-anchor="middle">{s}</text>'
marks = [(v * SCALE, power(v), NUMBER, DIM) for v in range(0, UNTIL + 1, 10)] + [
    (5 * SCALE, "hardware", BIG, HARDWARE), (25 * SCALE, "slowdown", NUMBER * 1.15, DIM), (35 * SCALE, "software", BIG, SOFTWARE)]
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

x, y = at(-RUNS_ON - 3, (high_line + below) / 2)
words.append(f'<text transform="translate({x:.2f} {y:.2f}) rotate(45)" y="{LABEL * .35:.2f}" font-size="{LABEL}" fill="{DIM}" text-anchor="middle">{BEHIND}</text>')
# the other axis, across, out of the first region: from one line to all of them
spot, near, title, size = sum(step(MAIN[1], MAIN[0])) / 2 * SCALE, high_line + 7, '"ease of translation"', LABEL
half, most = len(title) * size * .3 + 1.6, MOST
far = near + 2 * half
(x1, y1), (x2, y2), (x3, y3) = at(spot, near), at(spot + most * THICK / 2, far), at(spot - most * THICK / 2, far)
words.append(f'<path d="M{x1:.2f} {y1:.2f}L{x2:.2f} {y2:.2f}L{x3:.2f} {y3:.2f}Z" fill="{DIM}"/>')
x, y = at(spot + most * THICK / 2 + 4, near + half)
words.append(f'<text transform="translate({x:.2f} {y:.2f}) rotate(45)" y="{size * .33:.2f}" font-size="{size}" fill="{DIM}" text-anchor="middle">{title}</text>')
left = min(at(-RUNS_ON, high_line)[0] - 3, at(spot - most * THICK, far + 5)[0] - 2) - PAD
right, top = at(final)[0] + 2 + PAD, max(-at(final)[1], -at(ends[1], high_line)[1] + 7, -at(ends[0], low_line)[1] + 7, -at(ends[2], below)[1] + 8) + PAD
bottom = -at(first)[1] - 2 - PAD
# the legend, in the corner below the arrow
LEGEND, ROW, SIGN = 3.4, 7.6, 16        # size of the text, space for every line, width of the signs
x, y = right - PAD - 96, -bottom - PAD - 6 * ROW - 4
def gradient(name, *stops): return f'<linearGradient id="{name}" gradientUnits="userSpaceOnUse" x1="{x}" y1="0" x2="{x + SIGN}" y2="0">' + "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in stops) + "</linearGradient>"
def flat(y, w, color, more=""): return f'<path d="M{x:.2f} {y:.2f}h{SIGN}" fill="none" stroke="{color}" stroke-width="{w}" {more}/>'
def ring(y, color, r=NODE * .8): return f'<circle cx="{x + SIGN / 2:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{BACKGROUND}" stroke="{color}" stroke-width="{STROKE}"/>'
signs = [
    (lambda y: gradient("sign", (0, HARDWARE), (.2, HARDWARE), (.5, NEITHER), (.8, SOFTWARE), (1, SOFTWARE)) + flat(y, 2.6, "url(#sign)"), "control: hardware to software"),
    (lambda y: "".join(f'<path d="M{x + 5:.2f} {y:.2f}h{SIGN - 10}" stroke="{c}" stroke-width="{w}" stroke-linecap="round"/>' for w, c in ((6, SOFTWARE), (4.8, mix(BACKGROUND, SOFTWARE, .16))))
               + f'<path d="M{x + 5:.2f} {y:.2f}h{SIGN - 10}" stroke="{SOFTWARE}" stroke-width="2"/>', "fully reprogrammable"),
    (lambda y: f'<path d="M{x:.2f} {y:.2f}L{x + SIGN:.2f} {y - 2.4:.2f}V{y + 2.4:.2f}Z" fill="{DIM}"/>', "thicker: easier to translate"),
    (lambda y: flat(y, STRIPED, DIM, DASHED), "no translation yet"),
    (lambda y: flat(y, .5, DIM) + f'<path d="M{x:.2f} {y - 1.6:.2f}v3.2M{x + SIGN:.2f} {y - 1.6:.2f}v3.2" stroke="{DIM}" stroke-width=".5"/>', "longer: more slowdown, both ways"),
    (lambda y: f'<linearGradient id="half" x1="0" y1="1" x2="1" y2="0"><stop offset=".35" stop-color="{SOFTWARE}"/><stop offset=".65" stop-color="{HARDWARE}"/></linearGradient>'
               + ring(y, "url(#half)"), "software to below, hardware to above"),
    (lambda y: ring(y, AMBER), "comes back within itself"),
]
for k, (sign, text) in enumerate(signs):
    words.append(sign(y + k * ROW) + word((x + SIGN + 4, y + k * ROW), text, LEGEND, DIM, "start"))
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
