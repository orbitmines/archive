#!/usr/bin/env python3
"""Draws layers of organization climbing out of physics: .svg, plus .pdf and .png if Chrome is there.

Every step up adds a slowdown both ways, in powers of ten:

    right:  how much slower the layer runs than physics itself
    up:     how much slower physics would run when simulated in that layer

The blue side is a layer seen from physics (software), the black side its mirror image: physics seen
from that layer (hardware). When a layer turns up inside itself the climb does not close into a
loop, it repeats: the same steps again, further along the diagonal.
"""
import base64, math, shutil, subprocess, sys, tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve()

BASE = "Physics"
# From the base up: (layer, slowdown of it in the one below, slowdown of the one below in it).
# Powers of ten, rough estimates.
CLIMB = [
    ("Computer", 0, 11),                # just runs; atoms, around a microsecond a day
    ("Language", 2, 2),                 # an interpreter; an emulator
    ("Minecraft", 0, 3),                # just runs; together with redstone about 10^5 back to a computer
    ("Redstone", 2, 1),
    ("Computer", 3, 1),
    ("Language", 2, 2),
    ("Minecraft", 0, 3),
    ("Redstone", 2, 1),
    ("Computer", 3, 1),
]
FADE = 7                                # the climb fades out after this many layers
AGAIN = "Minecraft"                     # the layer that turns up inside itself
SIDE = [("Biology", 0, 21)]             # other things directly on the base
# room for any other layer: (step of the climb or name of a side layer, right, up)
OPEN = [(2, 1, 3.4), (4, -1.4, 3), ("Biology", 1.8, 2.8)]
OTHER = "any other layer"
X_AXIS, Y_AXIS = "slowdown in physics", "slowdown of physics in it"

# drawn inside a point, as lines on a 24 x 24 grid; a layer without one just gets no icon
ICONS = {
    "Minecraft": '<path d="M12 2L21 7V17L12 22L3 17V7ZM3 7L12 12L21 7M12 12V22"/>',
    "Language": '<path d="M7 6L1.5 12L7 18M17 6L22.5 12L17 18M14 4L10 20"/>',
    "Computer": '<rect x="2" y="3" width="20" height="14" rx="1.5"/><path d="M12 17V21M7.5 21H16.5"/>',
    "Biology": '<path d="M17.0 2.0L16.9 2.5L16.8 3.0L16.5 3.5L16.0 4.0L15.5 4.5L14.9 5.0L14.3 5.5L13.5 6.0L12.8 6.5L12.0 7.0L11.2 7.5L10.5 8.0L9.7 8.5L9.1 9.0L8.5 9.5L8.0 10.0L7.5 10.5L7.2 11.0L7.1 11.5L7.0 12.0L7.1 12.5L7.2 13.0L7.5 13.5L8.0 14.0L8.5 14.5L9.1 15.0L9.7 15.5L10.5 16.0L11.2 16.5L12.0 17.0L12.8 17.5L13.5 18.0L14.3 18.5L14.9 19.0L15.5 19.5L16.0 20.0L16.5 20.5L16.8 21.0L16.9 21.5L17.0 22.0M7.0 2.0L7.1 2.5L7.2 3.0L7.5 3.5L8.0 4.0L8.5 4.5L9.1 5.0L9.7 5.5L10.5 6.0L11.2 6.5L12.0 7.0L12.8 7.5L13.5 8.0L14.3 8.5L14.9 9.0L15.5 9.5L16.0 10.0L16.5 10.5L16.8 11.0L16.9 11.5L17.0 12.0L16.9 12.5L16.8 13.0L16.5 13.5L16.0 14.0L15.5 14.5L14.9 15.0L14.3 15.5L13.5 16.0L12.8 16.5L12.0 17.0L11.2 17.5L10.5 18.0L9.7 18.5L9.1 19.0L8.5 19.5L8.0 20.0L7.5 20.5L7.2 21.0L7.1 21.5L7.0 22.0M7.2 3H16.8M9.1 5H14.9M9.1 9H14.9M7.0 11.99H17.0M9.1 15H14.9M9.1 19H14.9M7.2 21H16.8"/>',
    "Physics": '<circle cx="12" cy="12" r="9.5"/><circle cx="12" cy="12" r="3.2" fill="#1c2127"/>'
               '<circle cx="18.7" cy="5.3" r="4" fill="#fff" stroke="none"/><circle cx="18.7" cy="5.3" r="1.6" fill="#1c2127"/>',
    "Redstone": '<path d="M12 11V22M9.5 6H14.5V11H9.5ZM12 2V3M5 8.5H6M18 8.5H19M6.8 3.6L7.5 4.3M17.2 3.6L16.5 4.3"/>',
}

BACKGROUND, INK, DIM = "#ffffff", "#1c2127", "#5f6b7c"
HARDWARE, SOFTWARE, AMBER = "#1c2127", "#2d72d2", "#f0b429"

# all in millimetres
SCALE, EDGE = 5.4, 2.4                  # length of one power of ten, space around (powers of ten)
R, STROKE, LINE = 4.1, .8, 1            # circle size, its outline, the climb
TINT = .22                              # colour between the two sides
PNG_SCALE, PAD = 27.2, 2                # pixels per mm, edge around everything
FONT_SIZE, SMALL, ICON = 2.8, 2.8, 4.8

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

# --- add up the steps
climb, x, y = [], 0, 0
for name, there, back in CLIMB:
    x, y = x + there, y + back
    climb.append((name, x, y))
def strength(i): return 1 if i < FADE else max(1 - (i - FADE + 1) / (len(climb) - FADE + 1), .1)
side = {name: (x, y) for name, x, y in SIDE}
size = max(max(x, y) for _, x, y in climb) + EDGE - 1
lo, hi = -EDGE * SCALE, size * SCALE
left, top = lo - 6 - PAD, -hi - PAD
WIDTH, height = round(hi + PAD - left, 2), round(-lo + 17 + PAD - top, 2)

def icon(name, x, y, size=ICON):
    if name not in ICONS: return ""
    return (f'<g transform="translate({x - size / 2:.2f} {y - size / 2:.2f}) scale({size / 24:.4f})" fill="none" stroke="{INK}" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</g>')
def circle(name, x, y, color, alpha=1):
    return (f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{R}" fill="{BACKGROUND}"/><g opacity="{alpha:.2f}"><circle cx="{x:.2f}" cy="{y:.2f}" r="{R}" '
            f'fill="{BACKGROUND}" stroke="{color}" stroke-width="{STROKE}"/>{icon(name, x, y)}</g>')
def empty(x, y, color, r=2.2):
    return (f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{BACKGROUND}" stroke="{color}" stroke-width=".55" '
            f'stroke-dasharray="{r * math.pi / 6:.3f}"/>')

out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="{left} {top} {WIDTH} {height}">
<defs><style>{face} text{{font-family:'JetBrainsMono','JetBrains Mono',monospace}}</style>''']
_, fx, fy = climb[FADE - 1]
_, ex, ey = climb[-1]
f, e = (fx + fy) / 2 * SCALE, (ex + ey) / 2 * SCALE
wide = max(y - x for _, x, y in climb) / 2 * SCALE      # half of the distance between the sides
middle = (climb[2][1] + climb[2][2]) / 2 * SCALE
out += [f'<linearGradient id="across" gradientUnits="userSpaceOnUse" x1="{middle - wide}" y1="{-middle - wide}" x2="{middle + wide}" y2="{-middle + wide}">'
        f'<stop offset="0" stop-color="{SOFTWARE}"/><stop offset="1" stop-color="{HARDWARE}"/></linearGradient>',
        f'<linearGradient id="end" gradientUnits="userSpaceOnUse" x1="{f}" y1="{-f}" x2="{e}" y2="{-e}">'
        '<stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>',
        f'<mask id="fade" maskUnits="userSpaceOnUse" x="{left}" y="{top}" width="{WIDTH}" height="{height}"><rect x="{left}" y="{top}" width="{WIDTH}" height="{height}" fill="url(#end)"/></mask></defs>',
        f'<rect x="{left}" y="{top}" width="{WIDTH}" height="{height}" fill="{BACKGROUND}"/>',
        f'<path d="M{lo} {-hi}V{-lo}H{hi}" fill="none" stroke="#dce0e5" stroke-width=".4"/>']

# a place on the blue side, or its mirror image on the black side
def on(mirrored, x, y): return (y * SCALE, -x * SCALE) if mirrored else (x * SCALE, -y * SCALE)
def path(points): return "M" + "L".join(f"{a:.2f} {b:.2f}" for a, b in points)
rail = [(0, 0)] + [(x, y) for _, x, y in climb]
out += ['<g mask="url(#fade)">',
        f'<path d="{path([on(0, *p) for p in rail] + [on(1, *p) for p in reversed(rail)])}Z" fill="url(#across)" fill-opacity="{TINT}"/>']
for m, color in ((0, SOFTWARE), (1, HARDWARE)):
    out.append(f'<path d="{path([on(m, *p) for p in rail])}" fill="none" stroke="{color}" stroke-width="{LINE}" stroke-linejoin="round"/>')
out += [f'<path d="M0 0L{hi} {-hi}" stroke="{DIM}" stroke-width=".3" stroke-dasharray="1.2 1.2"/>', "</g>"]

for m, color in ((0, SOFTWARE), (1, HARDWARE)):
    for name, (x, y) in side.items():   # bends around the climb
        (ax, ay), (bx, by), (cx, cy) = on(m, x, y), on(m, -2.7, y / 2), on(m, -1.3, y * .62)
        out += [f'<path d="M0 0Q{bx:.2f} {by:.2f} {ax:.2f} {ay:.2f}" fill="none" stroke="{color}" stroke-width="{LINE}"/>',
                empty(*on(m, 2 * .24 * .76 * -2.7, y * .76), color)]
    out.append(empty(*on(m, climb[0][1] / 2, climb[0][2] / 2), color))
    for at, dx, dy in OPEN:             # what else could have been built here
        x, y = side[at] if at in side else climb[at][1:]
        (ax, ay), (bx, by) = on(m, x, y), on(m, x + dx, y + dy)
        out += [f'<path d="M{ax:.2f} {ay:.2f}L{bx:.2f} {by:.2f}" stroke="{color}" stroke-width=".55" stroke-dasharray="1.1 1.1"/>', empty(bx, by, color, 3)]
    # from the layer to itself, several layers further
    same = [(i, x, y) for i, (n, x, y) in enumerate(climb) if n == AGAIN]
    for (_, x1, y1), (_, x2, y2) in zip(same, same[1:]):
        (ax, ay), (bx, by) = on(m, x1, y1), on(m, x2, y2)
        (qx, qy) = on(m, (x1 + x2) / 2 + 6.4, (y1 + y2) / 2 - 6.4)
        d = math.hypot(bx - qx, by - qy)
        way = ((bx - qx) / d, (by - qy) / d)
        tip = (bx - way[0] * (R + .8), by - way[1] * (R + .8))
        out += [f'<path d="M{ax:.2f} {ay:.2f}Q{qx:.2f} {qy:.2f} {tip[0] - way[0] * 2.4:.2f} {tip[1] - way[1] * 2.4:.2f}" fill="none" stroke="{AMBER}" stroke-width="{LINE}"/>',
                head(tip, way, 3.2, AMBER)]
    for i, (name, x, y) in enumerate(climb):
        out.append(circle(name, *on(m, x, y), AMBER if name == AGAIN else color, strength(i)))
    for name, at in side.items(): out.append(circle(name, *on(m, *at), color))
out.append(circle(BASE, 0, 0, mix(HARDWARE, SOFTWARE, .5)))

power = lambda v: "10" + str(v).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")) + "×"
def both(v, s): return [text(v, -lo + 4, s, DIM, SMALL), text(0, 0, s, DIM, SMALL, more=f'transform="translate({lo - 4} {-v}) rotate(-90)"')]
for v in range(0, int(size) + 1, 10): out += both(v * SCALE, power(v))
out += [text(15 * SCALE, -lo + 4, X_AXIS, DIM, 2.4), text(0, 0, Y_AXIS, DIM, 2.4, more=f'transform="translate({lo - 4} {-15 * SCALE}) rotate(-90)"')]
for m, word, color in ((0, "software", SOFTWARE), (1, "hardware", HARDWARE)):
    x, y = on(m, 5, 10.6)
    out.append(f'<text x="{x:.2f}" y="{y:.2f}" font-size="5.2" fill="{color}" text-anchor="middle">{word}</text>')

# the names, once
CHAR, shown = FONT_SIZE * .6, list(dict.fromkeys([BASE, *side, *(n for n, *_ in climb), OTHER]))
widths = [ICON + 1.3 + len(n) * CHAR for n in shown]
gap = (hi - lo - sum(widths)) / (len(shown) - 1)
x, y = lo, -lo + 13
for name, w in zip(shown, widths):
    out += [empty(x + ICON / 2, y, DIM) if name == OTHER else icon(name, x + ICON / 2, y), text(x + ICON + 1.3, y, name, INK, FONT_SIZE, "start")]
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
