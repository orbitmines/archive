#!/usr/bin/env python3
"""Draws layers inside layers inside layers: .svg, plus .pdf and .png if Chrome is there.

Every circle is a layer, running in the one around it. Its edge is the same at every scale: blue
towards the outside (it is software to what is around it), black towards the inside (it is hardware
to what is in it). The line goes through every layer on the way in. After Minecraft comes a computer
again, so the same picture repeats inside itself, forever.

How tightly a layer fits in the one around it is how easy they are to relate:

    size inside / size outside = e ^ -(cost(A in B) + cost(B in A)) / EASE
"""
import base64, math, shutil, subprocess, sys, tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve()

START = ["Physics"]                                 # once, from the outside in
REPEAT = ["Computer", "Language", "Minecraft"]      # then these, over and over
AGAIN = "Minecraft"                                 # marked: the layer that turns up in itself
BESIDE = "Biology"                                  # next to the way in, directly in the first layer
# (A, B): slowdown of A directly in B, in powers of ten. Rough estimates: change or add any.
# Pairs that are not here are worked out through the layers in between.
COST = {
    ("Biology", "Physics"): 0,          # it just runs
    ("Computer", "Physics"): 0,         # it just runs
    ("Physics", "Computer"): 11,        # atoms: around a microsecond a day
    ("Language", "Computer"): 2,        # an interpreter
    ("Computer", "Language"): 2,        # an emulator
    ("Minecraft", "Language"): 0,       # it just runs
    ("Computer", "Minecraft"): 5,       # built out of blocks, on a sped-up server
    ("Computer", "Biology"): 10,        # a person calculating by hand
    ("Biology", "Computer"): 3,         # a brain, neuron by neuron
}
NAMES = {"Language": "Programming language"}
OTHER = "any other layer"
KEY = [("software to what is around it", 1), ("hardware to what is in it", 0)]
FIT = "tighter fit: easier to relate"

# drawn in its layer, as lines on a 24 x 24 grid; a layer without one just gets no icon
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
SIZE, SMALLEST = 66, .35                # radius of the outer layer, and where to stop
EASE = 20                               # higher: everything fits tighter
DIRECTION, TURN = -28, -78              # where the first layer sits (degrees), turn per layer
EDGE = .06                              # thickness of an edge, relative to its circle
PNG_SCALE, PAD = 27.2, 2                # pixels per mm, edge around everything
FONT_SIZE = 3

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
def text(x, y, s, fill, size=FONT_SIZE, anchor="start"):
    return f'<text x="{x:.2f}" y="{y + size * .35:.2f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}">{escape(s)}</text>'
def icon(name, x, y, size):
    if name not in ICONS: return ""
    return (f'<g transform="translate({x - size / 2:.4f} {y - size / 2:.4f}) scale({size / 24:.5f})" fill="none" stroke="{INK}" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</g>')
def other(x, y, r):
    return (f'<circle cx="{x:.3f}" cy="{y:.3f}" r="{r:.3f}" fill="{BACKGROUND}" stroke="{DIM}" stroke-width="{r * .16:.3f}" '
            f'stroke-dasharray="{r * math.pi / 8:.4f}"/>')
def towards(x, y, angle, d): return x + d * math.cos(math.radians(angle)), y - d * math.sin(math.radians(angle))

# --- how tightly everything fits in everything
everything = list(dict.fromkeys(n for pair in COST for n in pair))
cost = {(a, b): 0 if a == b else COST.get((a, b), math.inf) for a in everything for b in everything}
for via in everything:
    for a in everything:
        for b in everything: cost[a, b] = min(cost[a, b], cost[a, via] + cost[via, b])
def fit(a, b):
    both = cost.get((a, b), math.inf) + cost.get((b, a), math.inf)
    if both == math.inf: sys.exit(f"No chain of costs in both directions for: {a}, {b}")
    return math.exp(-both / EASE)

# --- the way in
layers, x, y, r, angle = [], 0, 0, SIZE, DIRECTION
names = [*START, *REPEAT]
while r > SMALLEST:
    name = names[len(layers)] if len(layers) < len(names) else REPEAT[(len(layers) - len(START)) % len(REPEAT)]
    follow = len(layers) + 1
    after = names[follow] if follow < len(names) else REPEAT[(follow - len(START)) % len(REPEAT)]
    inner = r * fit(after, name)
    layers.append((name, x, y, r, angle, inner))
    x, y = towards(x, y, angle, r * (1 - EDGE) - inner)
    r, angle = inner, angle + TURN

def circle(x, y, r): return f'<circle cx="{x:.4f}" cy="{y:.4f}" r="{r:.4f}" fill="url(#layer)"/>'
def room(k, turned=0):                  # middle of the free space opposite the next layer, and how wide it is
    _, x, y, r, angle, inner = layers[k]
    wall, d = r * (1 - EDGE), r * (1 - EDGE) - inner
    a = math.radians(180 + turned)      # along this ray, from the next layer's edge to the wall
    near = d * math.cos(a) + math.sqrt(inner ** 2 - (d * math.sin(a)) ** 2)
    return *towards(x, y, angle + 180 + turned, (near + wall) / 2), wall - near

left, top = -SIZE - 5 - PAD, -SIZE - 5 - PAD
WIDTH, height = -2 * left, round(-2 * top + 15, 2)
light = mix(BACKGROUND, HARDWARE, .13)
out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="{left} {top} {WIDTH} {height}">
<defs><style>{face} text{{font-family:'JetBrainsMono','JetBrains Mono',monospace}}</style>
<radialGradient id="layer"><stop offset="0" stop-color="{BACKGROUND}"/><stop offset=".55" stop-color="{BACKGROUND}"/><stop offset="{1 - EDGE}" stop-color="{light}"/>
<stop offset="{1 - EDGE}" stop-color="{HARDWARE}"/><stop offset="{1 - EDGE * .75}" stop-color="{HARDWARE}"/><stop offset="{1 - EDGE * .3}" stop-color="{SOFTWARE}"/><stop offset="1" stop-color="{SOFTWARE}"/></radialGradient></defs>
<rect x="{left}" y="{top}" width="{WIDTH}" height="{height}" fill="{BACKGROUND}"/>
<circle r="{SIZE + 4}" fill="none" stroke="{DIM}" stroke-width=".5" stroke-dasharray="2.2 2.2"/>''']
out += [circle(x, y, r) for _, x, y, r, _, _ in layers]

# next to the way in
base, _, _, r, angle, inner = layers[0]
wall, b = r * (1 - EDGE), SIZE * fit(BESIDE, base)
b = min(b, wall - inner)
bx, by = towards(0, 0, angle + 180, wall - b)
out += [circle(bx, by, b), other(*towards(bx, by, angle + 180, b * .6), b * .2),
        other(*towards(bx, by, angle + 60, b * .58), b * .15), other(*towards(bx, by, angle - 62, b * .58), b * .18)]
split = wall - 2 * b                    # where the two layers in the first one touch
pocket = lambda side, far: (lambda p: towards(*p, angle + 90 * side, far * wall))(towards(0, 0, angle + 180, split + 2))
ox, oy = pocket(-1, .72)
out += [other(ox, oy, SIZE * .1), other(*pocket(-1, .47), SIZE * .055)]

# the line through every layer
stops = [(*pocket(1, .7), SIZE * .2)] + [room(k) for k in range(1, len(layers) - 1)]
for (x1, y1, w1), (x2, y2, w2), k in zip(stops, stops[1:], range(len(stops))):
    p0 = stops[k - 1] if k else (x1, y1)
    p3 = stops[k + 2] if k + 2 < len(stops) else (x2, y2)
    c1 = x1 + (x2 - p0[0]) / 6, y1 + (y2 - p0[1]) / 6
    c2 = x2 - (p3[0] - x1) / 6, y2 - (p3[1] - y1) / 6
    out.append(f'<path d="M{x1:.3f} {y1:.3f}C{c1[0]:.3f} {c1[1]:.3f} {c2[0]:.3f} {c2[1]:.3f} {x2:.3f} {y2:.3f}" fill="none" '
               f'stroke="{AMBER}" stroke-width="{max(min(layers[k + 1][3] * .03, 1.1), .08):.3f}" stroke-linecap="round"/>')
for k, (x, y, w) in enumerate(stops):
    name, _, _, r, _, _ = layers[k]
    if k:                               # what else could be in here
        # on the side the line does not come from
        px, py, free = max((room(k, t) for t in (52, -52)), key=lambda p: math.dist(p[:2], stops[k - 1][:2]))
        if free > r * .16: out.append(other(px, py, min(free * .3, r * .1)))
    size = min(w * .43, r * .16)
    out += [f'<circle cx="{x:.3f}" cy="{y:.3f}" r="{size:.3f}" fill="{BACKGROUND}" stroke="{AMBER if name == AGAIN else INK}" stroke-width="{size * .16:.3f}"/>',
            icon(name, x, y, size * 1.2)]
size = b * .27
out += [f'<circle cx="{bx:.3f}" cy="{by:.3f}" r="{size:.3f}" fill="{BACKGROUND}" stroke="{INK}" stroke-width="{size * .16:.3f}"/>', icon(BESIDE, bx, by, size * 1.2)]

# names, once
CHAR, y = FONT_SIZE * .6, SIZE + 10.5
shown = [*START, BESIDE, *REPEAT, OTHER]
widths = [6 + len(NAMES.get(n, n)) * CHAR for n in shown]
if sum(widths) > WIDTH - 2 * PAD - 10: widths = [6 + len(n) * CHAR for n in shown]; NAMES = {}
gap = (WIDTH - 2 * PAD - sum(widths)) / (len(shown) - 1)
x = left + PAD
for name, w in zip(shown, widths):
    out += [other(x + 2.3, y, 1.9) if name == OTHER else icon(name, x + 2.3, y, 4.6), text(x + 6, y, NAMES.get(name, name), INK)]
    x += w + gap
small = 2.6
out += [text(left + PAD, y + 7.5, KEY[0][0], SOFTWARE, small), text(0, y + 7.5, KEY[1][0], HARDWARE, small, "middle"),
        text(-left - PAD, y + 7.5, FIT, DIM, small, "end")]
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
