#!/usr/bin/env python3
"""Draws software/hardware where every node can be the origin: .svg, plus .pdf and .png if Chrome is there.

Every lobe is one chain of layers, each running in the one before it, looked at from both ends:

    left of its middle line, from the start outwards:   everything further along is software
    right of it, mirrored, looking back:                everything on the way is hardware

Where both sides meet the next lobe starts, smaller. And every layer on the way is an origin too: the
same lobes grow out of it, from that layer through the others back to itself, and out of the layers in
there again. Nor is the biggest lobe the first: behind it is a bigger one, that fades out.
It shows the order of the layers, sizes are not measured.
"""
import base64, math, shutil, subprocess, sys, tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve()

START = "Physics"
CYCLE = ["Computer", "Language", "Minecraft"]   # each in the one before it, and the first in the last again
BESIDE = "Biology"                      # also directly in the start
BEHIND = "any other layer"              # what the start is in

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

# all in millimetres, from the start: to the right, and up
LENGTH, WIDE = 104, .7                  # of the biggest lobe, and its width relative to that
SMALLER = .54                           # size of the next lobe
GROWN = .25                             # size of the lobes growing out of a node on the way
SMALLEST = .022                         # where to stop
SPREAD = 50                             # degrees between the first and last layer on a side
BRANCH = ((0, 0), (-24, 24), (-52, 14), (-57, 34))      # curve to what is beside it, mirrored below the diagonal
BESIDE_TURN = 165                       # direction in which its lobes grow (degrees)
LOW, GONE = -86, (-60, -8)              # how much is visible behind the start, and where that fades out
TINT = .34                              # strength of the gradient between the two sides
PNG_SCALE, PAD = 25, 2                  # pixels per mm, edge around everything
NODE, ROUND, STROKE, LINE = 5.4, 7, 1, 1.2      # radius of a layer, of where lobes meet, line thicknesses
LABEL = 3.6                             # size of the names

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
def word(x, y, s, size, color, anchor="middle"):
    if size < .3: return ""
    return f'<text x="{x:.2f}" y="{-y + size * .35:.2f}" font-size="{size:.2f}" fill="{color}" text-anchor="{anchor}">{escape(s)}</text>'
def node(p, name, r, color):
    (x, y), size = p, r * 1.16
    ring = f'<circle cx="{x:.2f}" cy="{-y:.2f}" r="{r:.3f}" fill="{BACKGROUND}" stroke="{color}" stroke-width="{r * STROKE / NODE:.3f}"/>'
    if r < .25: return ring
    return ring + f'<use href="#{name}" transform="translate({x - size / 2:.3f} {-y - size / 2:.3f}) scale({size / 24:.5f})"/>'
def head(p, way, size, color):          # arrow head, its middle at p
    if size < .25: return ""
    (x, y), d = p, math.hypot(*way)
    u, v, w = way[0] / d, way[1] / d, size * .55
    x, y = x + u * size / 2, y + v * size / 2
    bx, by = x - u * size, y - v * size
    return f'<path d="M{x:.2f} {-y:.2f}L{bx - v * w:.2f} {-by - u * w:.2f}L{bx + v * w:.2f} {-by + u * w:.2f}Z" fill="{color}"/>'
def curve(points): return "M{:.3f} {:.3f}C".format(points[0][0], -points[0][1]) + " ".join(f"{x:.3f} {-y:.3f}" for x, y in points[1:])

def after(name):                        # the layers on the way, and where it ends
    if name not in CYCLE: return CYCLE[:-1], CYCLE[-1]
    i = CYCLE.index(name)
    return (CYCLE[i + 1:] + CYCLE[:i]), name

def inside(p, way, name, z):             # a name next to its node, just far enough to clear it
    wide, tall = NODE + 1.2 + len(name) * LABEL * .3, NODE + 1 + LABEL * .5
    d = min(wide / max(abs(way[0]), .01), tall / max(abs(way[1]), .01)) * z
    return word(p[0] + way[0] * d, p[1] + way[1] * d, name, LABEL * z, INK)

layers, reach = {}, [0]                 # drawing order: small ones first, so nothing covers a bigger one
def put(z, *things): layers.setdefault(round(z, 4), []).extend(things)
count = 0
def lobe(name, start, turn, z, bare=False):
    """An ellipse from one layer to where both sides meet, in the direction of turn; returns that place."""
    global count
    count += 1
    k, a, b = count, LENGTH * z / 2, LENGTH * z / 2 * WIDE
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    vector = lambda along, off: (along * c - off * s, along * s + off * c)
    def at(along, off):
        x, y = vector(along, off)
        return start[0] + x, start[1] + y
    q = .5522847                        # an ellipse out of four cubic Bezier curves
    half = lambda m: [at(0, 0), at(0, m * q * b), at(a - q * a, m * b), at(a, m * b), at(a + q * a, m * b), at(2 * a, m * q * b), at(2 * a, 0)]
    (x1, y1), (x2, y2) = at(a, b), at(a, -b)
    stops = lambda o: "".join(f'<stop offset="{p}" stop-color="{col}"/>' for p, col in o)
    grade = f'gradientUnits="userSpaceOnUse" x1="{x1:.2f}" y1="{-y1:.2f}" x2="{x2:.2f}" y2="{-y2:.2f}"'
    put(z, f'<linearGradient id="in{k}" {grade}>{stops([(0, SOFTWARE), (1, HARDWARE)])}</linearGradient>'
           f'<linearGradient id="on{k}" {grade}>{stops([(0, SOFTWARE), (.36, SOFTWARE), (.5, mix(HARDWARE, SOFTWARE, .5)), (.64, HARDWARE), (1, HARDWARE)])}</linearGradient>')
    for m in (1, -1): put(z, f'<path d="{curve(half(m))}" fill="url(#in{k})" fill-opacity="{TINT}"/>')
    end = at(2 * a, 0)
    put(z, f'<path d="M{start[0]:.2f} {-start[1]:.2f}L{end[0]:.2f} {-end[1]:.2f}" stroke="{DIM}" stroke-width="{.3 * z:.3f}" stroke-dasharray="{1.3 * z:.3f}"/>')
    for m in (1, -1): put(z, f'<path d="{curve(half(m))}" fill="none" stroke="url(#on{k})" stroke-width="{LINE * z:.3f}"/>')
    between, last = after(name)
    places = [math.radians(90 - SPREAD / 2 + SPREAD * i / max(len(between) - 1, 1)) for i in range(len(between))]
    for t1, t2 in zip([0, *places], [*places, math.pi]):    # outwards on the one side, back on the other
        t = (t1 + t2) / 2
        for m, color in ((1, SOFTWARE), (-1, HARDWARE)):
            put(z, head(at(a - a * math.cos(t), m * b * math.sin(t)), [m * v for v in vector(a * math.sin(t), m * b * math.cos(t))], 3.6 * z, color))
    if bare: return end, last
    for what, t in zip(between, places):
        for m, color in ((1, SOFTWARE), (-1, HARDWARE)):
            p = at(a - a * math.cos(t), m * b * math.sin(t))
            u, v = vector(-math.cos(t) / a, m * math.sin(t) / b)    # straight out of the lobe
            d = math.hypot(u, v)
            u, v = u / d, v / d
            put(z, node(p, what, NODE * z, color), inside(p, (-u, -v), what, z))
            chain(what, p, math.degrees(math.atan2(v, u)), z * GROWN)
    for off, what, color, looks in ((b * .47, "software", SOFTWARE, name), (-b * .47, "hardware", HARDWARE, last)):
        x, y = at(a * .98, off)
        put(z, word(x, y + 2.9 * z, what, (6.2 if turn == 45 else 4.6) * z, color), word(x, y - 2.6 * z, f"from {looks}", 3 * z, DIM))
    return end, last
def chain(name, p, turn, z):            # lobe after lobe
    while z > SMALLEST:
        p, name = lobe(name, p, turn, z)
        reach[0] = max(reach[0], *p)
        r, way = ROUND * z * math.sqrt(SMALLER), 1 if math.cos(math.radians(turn)) < 0 else -1
        put(z, node(p, name, r, AMBER), word(p[0] + way * (r + 1.8 * z), p[1], name, LABEL * z, INK, "start" if way > 0 else "end"))
        z *= SMALLER

chain(START, (0, 0), 45, 1)
for color, turned, turn in ((SOFTWARE, lambda p: p, BESIDE_TURN), (HARDWARE, lambda p: (p[1], p[0]), 90 - BESIDE_TURN)):
    points = [turned(p) for p in BRANCH]
    middle = [sum(w * v[i] for w, v in zip((.125, .375, .375, .125), points)) for i in (0, 1)]
    go = [(points[3][i] + points[2][i] - points[1][i] - points[0][i]) * (1 if color == SOFTWARE else -1) for i in (0, 1)]
    x, y = points[3]
    put(1, f'<path d="{curve(points)}" fill="none" stroke="{color}" stroke-width="{LINE}"/>', head(middle, go, 3.6, color),
        node((x, y), BESIDE, NODE, color), word(x + NODE + 1.8, y + (0 if color == SOFTWARE else 3), BESIDE, LABEL, INK, "start"))
    chain(BESIDE, (x, y), turn, GROWN)
put(1, node((0, 0), START, ROUND, INK), word(-ROUND - 1.8, 0, START, LABEL, INK, "end"))
drawing = [thing for z in sorted(layers) for thing in layers[z]]
layers.clear()
back = LENGTH / SMALLER * math.sqrt(.5)
lobe(None, (-back, -back), 45, 1 / SMALLER, bare=True)
behind = [thing for z in layers for thing in layers[z]]

high = reach[0] + 2 + PAD
WIDTH = height = round(high - LOW, 2)
symbols = "".join(f'<g id="{n}" fill="none" stroke="{INK}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{d}</g>' for n, d in ICONS.items())
out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="{LOW} {-high:.3f} {WIDTH} {height}">
<defs><style>{face} text{{font-family:'JetBrainsMono','JetBrains Mono',monospace}}</style>{symbols}
<linearGradient id="fades" gradientUnits="userSpaceOnUse" x1="{GONE[0]}" y1="{-GONE[0]}" x2="{GONE[1]}" y2="{-GONE[1]}"><stop offset="0" stop-color="#000"/><stop offset="1" stop-color="#fff"/></linearGradient>
<mask id="behind" maskUnits="userSpaceOnUse" x="{LOW}" y="{-high:.3f}" width="{WIDTH}" height="{height}"><rect x="{LOW}" y="{-high:.3f}" width="{WIDTH}" height="{height}" fill="url(#fades)"/></mask></defs>
<rect x="{LOW}" y="{-high:.3f}" width="{WIDTH}" height="{height}" fill="{BACKGROUND}"/>
<g mask="url(#behind)">''', *behind, "</g>", word(-37, -16, BEHIND, LABEL * .85, DIM), *drawing, "</svg>"]
print(count, "lobes")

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
