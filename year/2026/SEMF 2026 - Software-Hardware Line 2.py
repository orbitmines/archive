#!/usr/bin/env python3
"""Draws software/hardware as a line that branches into itself: .svg, plus .pdf and .png if Chrome is there.

Every layer runs in the one before it. Along a line is software, back along it is hardware. Every step
has a slowdown in both directions, and those two decide how it looks:

    length:     both together, there + back: how far apart the two layers are (the axis, for the big lines)
    gradient:   the difference, (back - there) / (back + there): how clearly the next one is the software.
                1: black to blue. 0: pale, as much one as the other. Below 0: the other way around.

Out of every layer grows a smaller line, on which that layer is the first: through the others and back
to itself (amber), and out of the layers on there again. So any of them can be the origin.
"""
import base64, math, shutil, subprocess, sys, tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve()

START = "Physics"
CYCLE = ["Computer", "Language", "Minecraft"]   # each in the one before it, and the first in the last again
ROUNDS = 2                              # how often the big line goes through them
BESIDE = "Biology"                      # also directly in the start
BEFORE = "any other layer"              # what the start is in
# (A, B): slowdown of A in B (there), and of B in A (back), in powers of ten. Rough estimates: change any.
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
SCALE = 4.6                             # one power of ten on the axis
BESIDE_DOWN = -36                       # how far below the start what is beside it ends up; means nothing
WIDE, GLOW = .28, .36                   # width of a lobe relative to its length, and its strength
LINE, NODE, STROKE = 2.4, 5, 1.5        # line, radius of a node, its ring
GROWN, SMALLER, SMALLEST = .36, .62, .035       # size of a line growing out of another, of every next round, where to stop
AWAY, BEND = 62, 5                      # degrees: how far it turns away, and how much it bends back per step
RUNS_ON = (34, 40)                      # how far the big line goes on before the first and after the last one
PNG_SCALE, PAD = 25, 3                  # pixels per mm, edge around everything
NAME_AT = {2: (1.5, -12), 3: (8.6, -.8), 6: (7.6, 6.2)}      # names on the big line that need another place: (right, up) from the node
LABEL, SMALL, BIG = 4, 3, 6.4           # sizes of the names, the axis, and the two words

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
    there, back = STEP[a, b]
    if there + back <= 0: sys.exit(f"{a} in {b}: at least one direction has to cost something")
    return there + back, (back - there) / (back + there)    # distance, and how clearly a is the software
def colors(lean):                       # at the start, in the middle, at the end
    low, high = (HARDWARE, SOFTWARE) if lean >= 0 else (SOFTWARE, HARDWARE)
    return mix(NEITHER, low, abs(lean)), NEITHER, mix(NEITHER, high, abs(lean))
def word(x, y, s, size, color, anchor="middle", more=""):
    if size < .35: return ""
    return f'<text x="{x:.2f}" y="{-y + size * .35:.2f}" font-size="{size:.2f}" fill="{color}" text-anchor="{anchor}" {more}>{escape(s)}</text>'
def grade(name, p, q, stops):
    return (f'<linearGradient id="{name}" gradientUnits="userSpaceOnUse" x1="{p[0]:.2f}" y1="{-p[1]:.2f}" x2="{q[0]:.2f}" y2="{-q[1]:.2f}">'
            + "".join(f'<stop offset="{o:.3f}" stop-color="{c}"/>' for o, c in stops) + "</linearGradient>")
def go(p, turn, d): return p[0] + d * math.cos(math.radians(turn)), p[1] + d * math.sin(math.radians(turn))

layers, count, reach = {}, 0, [0, 0, 0, 0]
def put(z, kind, thing): layers.setdefault((round(z, 5), kind), []).append(thing)    # small ones first, lobes under lines under nodes
def part(p, q, lean, z, wide=WIDE):     # one step: a lobe, with the line through it
    global count
    count += 1
    d, turn = math.dist(p, q), math.degrees(math.atan2(q[1] - p[1], q[0] - p[0]))
    stops = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in zip((0, .5, 1), colors(lean)))
    x, y = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
    put(z, 0, f'<linearGradient id="lobe{count}">{stops}</linearGradient><ellipse rx="{d / 2:.2f}" ry="{d / 2 * wide:.2f}" '
              f'transform="translate({x:.2f} {-y:.2f}) rotate({-turn:.1f})" fill="url(#lobe{count})" fill-opacity="{GLOW}"/>')
    put(z, 1, grade(f"step{count}", p, q, list(zip((0, .5, 1), colors(lean))))
              + f'<path d="M{p[0]:.2f} {-p[1]:.2f}L{q[0]:.2f} {-q[1]:.2f}" stroke="url(#step{count})" stroke-width="{LINE * z:.3f}"/>')
def node(name, p, turn, z, before, after, side, again=False, big=1, spot=None):   # its name on the side where nothing grows
    global count
    count += 1
    (x, y), r = p, NODE * z * big
    size, outer = r * 1.2, r + (1.7 * z if again else .5 * z)
    made = ""
    if again: made += f'<circle cx="{x:.2f}" cy="{-y:.2f}" r="{outer:.2f}" fill="{BACKGROUND}" stroke="{AMBER}" stroke-width="{.9 * z:.3f}"/>'
    made += (grade(f"node{count}", go(p, turn, -r), go(p, turn, r), [(.3, colors(before)[2]), (.7, colors(after)[0])])     # to the one before it, to the next
             + f'<circle cx="{x:.2f}" cy="{-y:.2f}" r="{r:.2f}" fill="{BACKGROUND}" stroke="url(#node{count})" stroke-width="{STROKE * z:.3f}"/>')
    if r > .3: made += f'<use href="#{name}" transform="translate({x - size / 2:.2f} {-y - size / 2:.2f}) scale({size / 24:.4f})"/>'
    u, v = go((0, 0), turn - side * 90, 1)
    u, v, anchor = (u, v, "start" if u > 0 else "end") if abs(u) > .4 else (0, math.copysign(1, v), "middle")
    if spot: made += word(x + spot[0], y + spot[1], name, LABEL * z, INK, "start")
    else: made += word(x + u * (outer + 1.6 * z) + (.6 * z if u > 0 else -.6 * z if u < 0 else 0), y + v * (outer + (3.2 if anchor == "middle" else 1.6) * z), name, LABEL * z, INK, anchor)
    put(z, 2, made)
    for i, m in ((0, -1), (1, -1), (2, 1), (3, 1)): reach[i] = (min if m < 0 else max)(reach[i], p[i % 2] + m * r)

def next_one(name): return CYCLE[(CYCLE.index(name) + 1) % len(CYCLE)] if name in CYCLE else CYCLE[0]
def grow(first, p, turn, z, side, edge):        # from the edge of its node: a line on which this layer is the first
    back = first if first in CYCLE else CYCLE[-1]
    name, way, p = first, -side, go(p, turn, edge * 1.1)
    while z > SMALLEST:
        a = next_one(name)
        d, lean = step(a, name)
        q = go(p, turn, d * SCALE * math.sqrt(2) * z)
        part(p, q, lean, z)
        after = step(next_one(a), a)[1]
        node(a, q, turn, z, lean, after, way, a == back)
        grow(a, q, turn + way * AWAY, z * GROWN, way, NODE * z)
        if a == back: z *= SMALLER
        p, name, way, turn = q, a, -way, turn - side * BEND

# the big line, measured on the axis
chain = [START, *CYCLE * ROUNDS]
at = lambda v: (v * SCALE, v * SCALE)
total, before, side = 0, 1, 1
for k, name in enumerate(chain):
    a = next_one(name)
    d, lean = step(a, name)
    if k: grow(name, at(total), 45 + side * AWAY, GROWN, side, NODE)
    node(name, at(total), 45, 1, before, lean, side if k else -1, name == CYCLE[-1], 1 if k else 1.25, NAME_AT.get(k))
    if k < len(chain) - 1: part(at(total), at(total + d), lean, 1); total += d
    before, side = lean, side if k == 0 else -side
end = total + max(d, RUNS_ON[1] * math.sqrt(.5) / SCALE)
d, lean = step(BESIDE, START)           # and what is beside it
beside = d * SCALE, BESIDE_DOWN
turn = math.degrees(math.atan2(beside[1], beside[0]))
part((0, 0), beside, lean, 1, WIDE * .6)
node(BESIDE, beside, turn, 1, lean, step(next_one(BESIDE), BESIDE)[1], 1)
grow(BESIDE, beside, turn + 24, GROWN, 1, NODE)
drawing = [thing for key in sorted(layers) for thing in layers[key]]
layers.clear()
part(go((0, 0), 45, -2 * RUNS_ON[0]), (0, 0), 1, 1)
behind = [thing for key in sorted(layers) for thing in layers[key]]
layers.clear()
part(at(total), at(end), step(next_one(chain[-1]), chain[-1])[1], 1)
beyond = [thing for key in sorted(layers) for thing in layers[key]]

def direction(name, off, color, back):  # the two directions, along the first step
    middle = step(chain[1], START)[0] * SCALE * math.sqrt(2) / 2
    if back: middle += 9                # room for what is beside it
    half, long, size, way = len(name) * BIG * .3 + 2, 9, 3.4, -1 if back else 1
    spot = lambda along, o=0: go(go((0, 0), 45, along), 135, off + o)
    tip = middle + way * (half + long)
    line = lambda a, b: "M{:.2f} {:.2f}L{:.2f} {:.2f}".format(spot(a)[0], -spot(a)[1], spot(b)[0], -spot(b)[1])
    points = [spot(tip), spot(tip - way * size, size * .55), spot(tip - way * size, -size * .55)]
    x, y = spot(middle)
    return [f'<path d="{line(middle + way * half, tip - way * size * .8)}" stroke="{color}" stroke-width=".9"/>',
            '<path d="M' + "L".join(f"{u:.2f} {-v:.2f}" for u, v in points) + f'Z" fill="{color}"/>',
            f'<text transform="translate({x:.2f} {-y:.2f}) rotate(-45)" y="{BIG * .33:.2f}" font-size="{BIG}" fill="{color}" text-anchor="middle">{name}</text>']
words = direction("software", 15, SOFTWARE, False) + direction("hardware", -15, HARDWARE, True)

low, right = -RUNS_ON[0] * .72, max(reach[2], at(end)[0]) + PAD
high, base = max(reach[3], at(end)[1]) + PAD, min(reach[1], -RUNS_ON[0] * .72) - 5
WIDTH, height = round(right - low, 2), round(high - base + 13, 2)
power = lambda v: "10" + str(v).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")) + "×"
axis = [f'<path d="M{low + PAD:.2f} {-base:.2f}H{right - PAD:.2f}" stroke="#dce0e5" stroke-width=".4"/>']
for v in range(0, int(end) + 1, 10): axis += [f'<path d="M{v * SCALE} {-base - 1:.2f}v2" stroke="{DIM}" stroke-width=".4"/>', word(v * SCALE, base - 5, power(v), SMALL, DIM)]
axis += [word(5 * SCALE, base - 5, "slowdown", SMALL, DIM), word(15 * SCALE, base - 5, "there and back", SMALL, DIM)]
symbols = "".join(f'<g id="{n}" fill="none" stroke="{INK}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{d}</g>' for n, d in ICONS.items())
def mask(name, p, q): return (grade(f"{name}fade", p, q, [(0, "#000"), (1, "#fff")]) + f'<mask id="{name}" maskUnits="userSpaceOnUse" x="{low:.2f}" y="{-high:.2f}" width="{WIDTH}" height="{height}">'
                              f'<rect x="{low:.2f}" y="{-high:.2f}" width="{WIDTH}" height="{height}" fill="url(#{name}fade)"/></mask>')
out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="{low:.2f} {-high:.2f} {WIDTH} {height}">
<defs><style>{face} text{{font-family:'JetBrainsMono','JetBrains Mono',monospace}}</style>{symbols}{mask("behind", go((0, 0), 45, -RUNS_ON[0] * .95), (-5, -5))}{mask("beyond", at(end), at(total + 1))}</defs>
<rect x="{low:.2f}" y="{-high:.2f}" width="{WIDTH}" height="{height}" fill="{BACKGROUND}"/>
<g mask="url(#behind)">''', *behind, '</g><g mask="url(#beyond)">', *beyond, "</g>", *drawing, *words,
       word(-7, -23, BEFORE, SMALL, DIM, "start"), *axis, "</svg>"]
print(count, "parts")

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
