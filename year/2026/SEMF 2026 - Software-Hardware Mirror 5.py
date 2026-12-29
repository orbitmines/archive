#!/usr/bin/env python3
"""Draws software/hardware as a mirror that repeats: .svg, plus .pdf and .png if Chrome is there.

Every lobe is one chain of layers, each running in the one before it, looked at from both ends:

    above the diagonal, from the start outwards:    everything further along is software
    below it, mirrored, looking back:               everything on the way is hardware

    across the diagonal:    from which side you look
    along the diagonal:     how deep you are

Both sides meet at the last layer. There the same lobe starts again, from that layer through all the
others back to itself, smaller: a fractal. And it does not begin anywhere: behind the layer you look
from is a bigger lobe, that fades out. The eye is where you look from now, the faint eyes are everywhere
else it could have been: any point can be the origin. It shows the order of the layers, sizes are not measured.
"""
import base64, math, shutil, subprocess, sys, tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve()

START = "Physics"
BETWEEN = ["Computer", "Language"]      # on the way, on both sides of every lobe
AGAIN = "Minecraft"                     # where both sides meet, and everything starts again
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
HARDWARE, SOFTWARE, AMBER, FAINT = "#1c2127", "#2d72d2", "#f0b429", "#a3adba"

# all in millimetres, from the start: to the right, and up
LENGTH, WIDE = 104, .7                  # of the first lobe, and its width relative to that
SMALLER, SMALLEST = .54, .012           # size of every next lobe, and where to stop
SPREAD = 50                             # degrees between the first and last layer on a side
# branches above the diagonal, mirrored below: (from, two points it bends towards, to, what, open?, name above / below the diagonal)
BRANCHES = [
    ((0, 0), (-38, 38), (-48, 86), (-8, 112), "Biology", False, "right", "right"),
    ((-8, 112), (-4, 124), (4, 133), (18, 136), ANY, True, "", ""),
    ((73.5, 73.5), (62, 84), (54, 90), (50, 103), ANY, True, "left", "right"),
]
BEHIND, GONE = 56, (-52, -10)            # how much is visible behind the start, and where that fades out (along both axes)
EYES = 1.2                              # smallest node that still gets an eye
TINT = .34                              # strength of the gradient between the two sides
PNG_SCALE, PAD = 25, 2                  # pixels per mm, edge around everything
NODE, ROUND, STROKE, LINE = 5.4, 7, 1, 1.2      # radius of a layer, of the start, line thicknesses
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
    if size < .35: return ""
    return f'<text x="{x:.3f}" y="{-y + size * .35:.3f}" font-size="{size:.3f}" fill="{color}" text-anchor="{anchor}">{escape(s)}</text>'
def icon(name, x, y, size):
    return (f'<g transform="translate({x - size / 2:.3f} {-y - size / 2:.3f}) scale({size / 24:.5f})" fill="none" stroke="{INK}" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{ICONS.get(name, "")}</g>')
def node(p, name, r, color, where="", size=LABEL, opened=False):
    (x, y), away = p, r + size * .5
    dash = f'stroke-dasharray="{r * math.pi / 8:.3f}"' if opened else ""
    dx, dy, anchor = {"right": (away, 0, "start"), "left": (-away, 0, "end"), "corner": (-away * .72, -away * .72, "end"), "": (0, 0, "")}[where]
    return (f'<circle cx="{x:.3f}" cy="{-y:.3f}" r="{r:.3f}" fill="{BACKGROUND}" stroke="{color}" stroke-width="{r * STROKE / NODE * (.75 if opened else 1):.3f}" {dash}/>'
            + ("" if opened else icon(name, x, y, r * 1.16)) + (word(x + dx, y + dy, name, size, DIM if opened else INK, anchor) if where else ""))
def head(p, way, size, color):          # arrow head, its middle at p
    (x, y), d = p, math.hypot(*way)
    u, v, w = way[0] / d, way[1] / d, size * .55
    x, y = x + u * size / 2, y + v * size / 2
    bx, by = x - u * size, y - v * size
    return f'<path d="M{x:.3f} {-y:.3f}L{bx - v * w:.3f} {-by - u * w:.3f}L{bx + v * w:.3f} {-by + u * w:.3f}Z" fill="{color}"/>'
def eye(p, r, towards, here=False):     # on the edge of a node: you could look from here
    if r < EYES: return ""
    x, y, e = p[0] + towards[0] * r, p[1] + towards[1] * r, r * .44
    made = icon("eye", x, y, e * 1.5)
    if not here: made = made.replace(INK, FAINT).replace("#1c2127", FAINT)
    return f'<circle cx="{x:.3f}" cy="{-y:.3f}" r="{e:.3f}" fill="{BACKGROUND}" stroke="{INK if here else FAINT}" stroke-width="{e * .14:.3f}"/>' + made
def curve(points): return "M{:.3f} {:.3f}C".format(points[0][0], -points[0][1]) + " ".join(f"{x:.3f} {-y:.3f}" for x, y in points[1:])
flip = lambda p: (p[1], p[0])
R = math.sqrt(.5)

lines, nodes, reach = [], [], [0, 0]
def lobe(k, start, z, first):
    """An ellipse on the diagonal, from one layer to the next one it starts again from."""
    a, b = LENGTH * z / 2, LENGTH * z / 2 * WIDE
    def at(along, off): return start + (along - off) * R, start + (along + off) * R
    def on(turn): return at(a - a * math.cos(turn), b * math.sin(turn))             # from the start (0) to the end (pi)
    def way(turn): return (a * math.sin(turn) - b * math.cos(turn)) * R, (a * math.sin(turn) + b * math.cos(turn)) * R
    q = .5522847                        # an ellipse out of four cubic Bezier curves
    half = [at(0, 0), at(0, q * b), at(a - q * a, b), at(a, b), at(a + q * a, b), at(2 * a, q * b), at(2 * a, 0)]
    (x1, y1), (x2, y2) = at(a, b), at(a, -b)
    stops = lambda s: "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in s)
    grade = f'gradientUnits="userSpaceOnUse" x1="{x1:.3f}" y1="{-y1:.3f}" x2="{x2:.3f}" y2="{-y2:.3f}"'
    mid = mix(HARDWARE, SOFTWARE, .5)
    lines.append(f'<linearGradient id="in{k}" {grade}>{stops([(0, SOFTWARE), (1, HARDWARE)])}</linearGradient>'
                 f'<linearGradient id="on{k}" {grade}>{stops([(0, SOFTWARE), (.36, SOFTWARE), (.5, mid), (.64, HARDWARE), (1, HARDWARE)])}</linearGradient>'
                 f'<path d="{curve(half)}" fill="url(#in{k})" fill-opacity="{TINT}"/><path d="{curve([flip(p) for p in half])}" fill="url(#in{k})" fill-opacity="{TINT}"/>')
    (x1, y1), (x2, y2) = at(0, 0), at(2 * a, 0)
    lines.append(f'<path d="M{x1:.3f} {-y1:.3f}L{x2:.3f} {-y2:.3f}" stroke="{DIM}" stroke-width="{.3 * z:.3f}" stroke-dasharray="{1.3 * z:.3f}"/>')
    for side in (half, [flip(p) for p in half]):
        lines.append(f'<path d="{curve(side)}" fill="none" stroke="url(#on{k})" stroke-width="{LINE * z:.3f}"/>')
    turns = [math.radians(90 - SPREAD / 2 + SPREAD * i / max(len(BETWEEN) - 1, 1)) for i in range(len(BETWEEN))]
    for i, (t1, t2) in enumerate(zip([0, *turns], [*turns, math.pi])):      # outwards above, back below
        t = (t1 + t2) / 2
        lines.append(head(on(t), way(t), 3.6 * z, SOFTWARE))
        lines.append(head(flip(on(t)), [-v for v in flip(way(t))], 3.6 * z, HARDWARE))
    if first is None: return            # the one behind: only its lines
    for name, t in zip(BETWEEN, turns):
        nodes.append(node(on(t), name, NODE * z, SOFTWARE, "left", LABEL * z))
        nodes.append(eye(on(t), NODE * z, (R, -R)))
        nodes.append(node(flip(on(t)), name, NODE * z, HARDWARE, "right", LABEL * z))
        nodes.append(eye(flip(on(t)), NODE * z, (-R, R)))
    for (along, off), what, color, looks in (((a * .98, b * .47), "software", SOFTWARE, first), ((a * .98, -b * .47), "hardware", HARDWARE, AGAIN)):
        x, y = at(along, off)
        says, size = f"from {looks}", 3 * z
        wide = 6.6 * z + len(says) * size * .6
        nodes.extend([word(x, y + 3.3 * z, what, 6.2 * z, color), word(x - wide / 2 + 6.6 * z, y - 3.3 * z, says, size, DIM, "start")])
        if size > .3: nodes.append(icon("eye", x - wide / 2 + 2.5 * z, y - 3.3 * z, 5 * z))
    return at(2 * a, 0)[0]

for p, c, d, q, name, opened, above, below in BRANCHES:
    for turned, color, where in ((lambda p: p, SOFTWARE, above), (flip, HARDWARE, below)):
        points = [turned(v) for v in (p, c, d, q)]
        dash = f'stroke-dasharray="1.8 1.5"' if opened else ""
        lines.append(f'<path d="{curve(points)}" fill="none" stroke="{color}" stroke-width="{LINE * (.75 if opened else 1):.3f}" {dash}/>')
        if not opened:
            middle = [sum(w * v[i] for w, v in zip((.125, .375, .375, .125), points)) for i in (0, 1)]
            go = [(points[3][i] + points[2][i] - points[1][i] - points[0][i]) * (1 if color == SOFTWARE else -1) for i in (0, 1)]
            lines.append(head(middle, go, 3.6, color))
        nodes.append(node(points[3], name, NODE * (.85 if opened else 1), color, where, LABEL * (.85 if opened else 1), opened))
        if not opened: nodes.append(eye(points[3], NODE, (R, -R) if color == SOFTWARE else (-R, R)))

lines.append('<g mask="url(#behind)">')
lobe("behind", -LENGTH / SMALLER * R, 1 / SMALLER, None)
lines.append("</g>")
at, z, k, name = 0, 1, 0, START
while z > SMALLEST:
    end = lobe(k, at, z, name)
    nodes.append(node((end, end), AGAIN, ROUND * z * math.sqrt(SMALLER), AMBER, "left", LABEL * z))
    nodes.append(eye((end, end), ROUND * z * math.sqrt(SMALLER), (0, -1)))
    at, z, k, name = end, z * SMALLER, k + 1, AGAIN
nodes += [node((0, 0), START, ROUND, INK, "left"), eye((0, 0), ROUND, (0, -1), True), word(-37, -16, ANY, LABEL * .85, DIM)]

low, high = -BEHIND, at + 2 + PAD
WIDTH = height = round(high - low, 2)
out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="{low} {-high:.3f} {WIDTH} {height}">
<defs><style>{face} text{{font-family:'JetBrainsMono','JetBrains Mono',monospace}}</style>
<linearGradient id="fades" gradientUnits="userSpaceOnUse" x1="{GONE[0]}" y1="{-GONE[0]}" x2="{GONE[1]}" y2="{-GONE[1]}"><stop offset="0" stop-color="#000"/><stop offset="1" stop-color="#fff"/></linearGradient>
<mask id="behind" maskUnits="userSpaceOnUse" x="{low}" y="{-high:.3f}" width="{WIDTH}" height="{height}"><rect x="{low}" y="{-high:.3f}" width="{WIDTH}" height="{height}" fill="url(#fades)"/></mask></defs>
<rect x="{low}" y="{-high:.3f}" width="{WIDTH}" height="{height}" fill="{BACKGROUND}"/>''', *lines, *nodes, "</svg>"]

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
