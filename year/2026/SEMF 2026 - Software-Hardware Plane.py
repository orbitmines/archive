#!/usr/bin/env python3
"""Draws software/hardware as a plane, seen from one layer: .svg, plus .pdf and .png if Chrome is there.

    along:      slowdown from the first layer, there and back added up
    across:     how much slower the first layer runs in the one a line starts from

Every line is what you see from another layer. It starts at its own place in the plane, so what is on
it is right below the same thing on the line of the first layer (dashed).

    region:     what a step costs, above the line to go there, below it to go back. Nothing: it just runs.
                On one side only: one of the two is clearly the software. The same on both: neither is.
    colour of the line: that difference, (back - there) / (back + there), from black (hardware) to blue
                (software). Pale: neither.
"""
import base64, math, shutil, subprocess, sys, tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve()

CYCLE = ["Computer", "Language", "Minecraft"]   # each in the one before it, and the first in the last again
FIRST, STEPS = "Physics", 6             # what everything is seen from, and how many steps its line has
INNER, INNER_STEPS = "Minecraft", 3     # a layer on that line that gets a line of its own
BESIDE, BESIDE_STEPS = "Biology", 3     # another one, directly in the first
BEHIND = "any layer"                    # what the first is in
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
SCALE = 5.4                             # one power of ten, along and across
REGION, GLOW = .24, .24                 # height of a region per power of ten, relative to that, and its strength
LINE, NODE, STROKE = 2.2, 4.4, 1.4      # line, radius of a node, its ring
RUNS_ON, AXIS = 24, 27                  # how far the lines go on, space between the last line and the arrow
PNG_SCALE, PAD = 25, 4                  # pixels per mm, edge around everything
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
    if sum(STEP[a, b]) <= 0: sys.exit(f"{a} in {b}: at least one direction has to cost something")
    return STEP[a, b]
def colors(there, back):                # at the start, in the middle, at the end
    lean = (back - there) / (back + there)
    low, high = (HARDWARE, SOFTWARE) if lean >= 0 else (SOFTWARE, HARDWARE)
    return mix(NEITHER, low, abs(lean)), NEITHER, mix(NEITHER, high, abs(lean))
R = math.sqrt(.5)
def at(along, across=0): return (along + across) * R * SCALE, -(along - across) * R * SCALE     # powers of ten to millimetres
def grade(name, p, q, stops):
    return (f'<linearGradient id="{name}" gradientUnits="userSpaceOnUse" x1="{p[0]:.2f}" y1="{p[1]:.2f}" x2="{q[0]:.2f}" y2="{q[1]:.2f}">'
            + "".join(f'<stop offset="{o}" stop-color="{c}" stop-opacity="{v}"/>' for o, c, v in stops) + "</linearGradient>")
def word(x, y, s, size, color, anchor="middle", turn=0):
    return f'<text transform="translate({x:.2f} {y:.2f}) rotate({turn})" y="{size * .35:.2f}" font-size="{size}" fill="{color}" text-anchor="{anchor}">{escape(s)}</text>'
power = lambda v: "10" + str(v).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")) + "×"

regions, lines, nodes, count = [], [], [], 0
def part(p, q, there, back, seen=(1, 1, 1), thin=1, size=None):     # one step, and its region
    global count
    count += 1
    d, turn = math.dist(p, q), math.degrees(math.atan2(q[1] - p[1], q[0] - p[0]))
    for cost, side, color in ((there, 0, SOFTWARE), (back, 1, HARDWARE)):
        if not cost: continue
        name = f"region{count}{side}"
        regions.append(f'<linearGradient id="{name}">' + "".join(f'<stop offset="{o}" stop-color="{color}" stop-opacity="{v}"/>' for o, v in zip((0, .5, 1), seen)) + "</linearGradient>"
                       + f'<path transform="translate({p[0]:.2f} {p[1]:.2f}) rotate({turn:.2f})" d="M0 0A{d / 2:.2f} {cost * REGION * SCALE:.2f} 0 0 {1 - side} {d:.2f} 0Z" fill="url(#{name})" fill-opacity="{GLOW}"/>')
    lines.append(grade(f"step{count}", p, q, zip((0, .5, 1), colors(there, back), seen))
                 + f'<path d="M{p[0]:.2f} {p[1]:.2f}L{q[0]:.2f} {q[1] + .001:.3f}" stroke="url(#step{count})" stroke-width="{LINE * thin}"/>')
def node(name, p, before, now, first=False, own=False, where=(1, .3)):
    global count
    count += 1
    (x, y), r = p, NODE * (1.15 if first else 1)
    size, edge = r * 1.2, r + (1.5 if own else 0)
    if own: nodes.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{edge:.2f}" fill="{BACKGROUND}" stroke="{AMBER}" stroke-width=".9"/>')
    k = r * R
    nodes.extend([grade(f"node{count}", (x - k, y + k), (x + k, y - k), [(.3, colors(*before)[2], 1), (.7, colors(*now)[0], 1)]),
                  f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{BACKGROUND}" stroke="url(#node{count})" stroke-width="{STROKE}"/>',
                  f'<g transform="translate({x - size / 2:.2f} {y - size / 2:.2f}) scale({size / 24:.4f})" fill="none" stroke="{INK}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{ICONS.get(name, "")}</g>',
                  word(x + where[0] * (edge + 2), y + where[1] * edge, name, LABEL * (1.15 if first else 1), INK, "start" if where[0] > 0 else "end")])
def after(name): return CYCLE[(CYCLE.index(name) + 1) % len(CYCLE)] if name in CYCLE else CYCLE[0]
def row(first, along, across, steps, before, where=(1, .3)):    # what you see from one layer; gives back where everything is
    name, places = first, []
    for k in range(steps + 1):
        now = step(after(name), name)
        node(name, at(along, across), before, now, k == 0, name == first, where)
        places.append((name, along))
        if k == steps: break
        part(at(along, across), at(along + sum(now), across), *now)
        name, along, before = after(name), along + sum(now), now
    part(at(along, across), at(along + max(sum(now), RUNS_ON / SCALE), across), *now, (1, .5, 0))
    return places

part(at(-2 * RUNS_ON / SCALE), at(0), 0, 9, (0, 0, 1))
main = row(FIRST, 0, 0, STEPS, (0, 1), (-1, -.35))
# the layer on that line that gets its own: as far across as the way back to the first
k = next(i for i, (name, _) in enumerate(main) if name == INNER)
way = [step(main[i + 1][0], main[i][0]) for i in range(k)]
inner = row(INNER, main[k][1], sum(back for _, back in way), INNER_STEPS, way[-1], (-1, 0))
depth = sum(back for _, back in way)
links = []
for name, along in inner:               # the same thing, on both lines
    if (name, along) not in main: continue
    (x1, y1), (x2, y2) = at(along), at(along, depth)
    links.append(f'<path d="M{x1:.2f} {y1:.2f}L{x2:.2f} {y2:.2f}" stroke="{AMBER if name == INNER else "#c3cad4"}" stroke-width="{.7 if name == INNER else .5}" stroke-dasharray="1.6 1.4"/>')
# and the one directly in the first
there, back = step(BESIDE, FIRST)
part(at(0), at(there + back, back), there, back, thin=.65)
row(BESIDE, there + back, back, BESIDE_STEPS, (there, back))

# the two axes
long = max(sum(sum(step(b, a)) for a, b in zip([BESIDE, *CYCLE], CYCLE)) + there + back, main[-1][1])
low, words = max(depth, back) + AXIS / SCALE, []
def axis(name, spot, turn, marks, first, final, tips):
    cursor = first
    words.append(grade(name, spot(first), spot(final), [(0, HARDWARE, 1), (.5, NEITHER, 1), (1, SOFTWARE, 1)] if tips else [(0, NEITHER, 1), (1, NEITHER, 1)]))
    for v, s, size, color in [*sorted(marks), (final, "", 0, "")]:
        half = (len(s) * size * .3 + (1.6 if s else 0)) / SCALE
        if v - half > cursor:
            (x1, y1), (x2, y2) = spot(cursor), spot(v - half)
            words.append(f'<path d="M{x1:.2f} {y1:.2f}L{x2:.2f} {y2:.2f}" stroke="url(#{name})" stroke-width="{1.1 if tips else .6}"/>')
        if s: words.append(word(*spot(v), s, size, color, turn=turn))
        cursor = v + half
    for v, m, color in tips:
        x, y = spot(v)
        words.append(f'<path transform="translate({x:.2f} {y:.2f}) rotate({turn})" d="M{m * 4} 0L0 -2.4V2.4Z" fill="{color}"/>')
axis("axis", lambda v: at(v, low), -45, [*((v, power(v), NUMBER, DIM) for v in range(0, int(long) + 1, 10)), (5, "hardware", BIG, HARDWARE), (15, "slowdown", NUMBER * 1.15, DIM),
     (25, f"from {FIRST}", NUMBER * 1.15, DIM), (35, "software", BIG, SOFTWARE)], -2.2, long + 2.2, ((-2.2, -1, HARDWARE), (long + 2.2, 1, SOFTWARE)))
axis("across", lambda v: at(-8.5, v), 45, [*((v, power(v), NUMBER, DIM) for v in range(0, int(low) + 1, 10)), (5, "slowdown", NUMBER * 1.15, DIM), (15, f"of {FIRST} in it", NUMBER * 1.15, DIM)], 0, low - 2.5, ())
x, y = at(-RUNS_ON / SCALE - .5)
nodes.append(word(x, y, BEHIND, LABEL * .9, DIM, "middle", 45))

tail = max(sum(step(after(main[-1][0]), main[-1][0])), RUNS_ON / SCALE)
left, right = at(-8.5)[0] - PAD, max(at(long + 7, back)[0], at(long + 3, low)[0]) + PAD
top, bottom = at(main[-1][1] + tail)[1] - PAD, at(-2.6, low)[1] + PAD
WIDTH, height = round(right - left, 2), round(bottom - top, 2)
out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="{left:.2f} {top:.2f} {WIDTH} {height}">
<defs><style>{face} text{{font-family:'JetBrainsMono','JetBrains Mono',monospace}}</style></defs>
<rect x="{left:.2f}" y="{top:.2f}" width="{WIDTH}" height="{height}" fill="{BACKGROUND}"/>''', *regions, *links, *lines, *nodes, *words, "</svg>"]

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
