#!/usr/bin/env python3
"""Draws what is software and what is hardware, seen from one layer: .svg, plus .pdf and .png if Chrome is there.

The layer you look from is in the middle. To the right is what is software to it, to the left the
mirror image, the same layers the other way round: "A in B" against "B in A".

    sideways:   how much easier the one way is than the other, log10(slowdown there / slowdown back)
    up or down: how many layers away

The next box always continues with the same layer. When the chain is at its end, that layer becomes
the middle, and the same picture starts again from there, smaller: a fractal. (In those smaller ones
the shape is repeated, only the first picture is to scale.)
"""
import base64, math, shutil, subprocess, sys, tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve()

MIDDLE = "Physics"                      # what you look from
CHAIN = ["Computer", "Language", "Minecraft"]   # each in the one before it; the last one becomes the middle
BESIDE = ["Biology"]                    # also directly in the middle one
# (A, B): slowdown of A in B, and of B in A, in powers of ten. Rough estimates: change or add any.
STEP = {
    ("Computer", "Physics"): (0, 11),   # just runs; atoms: around a microsecond a day
    ("Biology", "Physics"): (0, 21),    # just runs; a person calculating atoms by hand
    ("Language", "Computer"): (2, 2),   # an interpreter; an emulator
    ("Minecraft", "Language"): (0, 3),  # just runs; built out of blocks, on a sped-up server
}
OTHER = 9                               # where to put "any other layer"; means nothing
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

# all in millimetres
SCALE, LAYER = 3.4, 17                  # one power of ten sideways, one layer up
SMALLER, SMALLEST = .45, .03            # size of the next picture in the last box, and where to stop
TINT = .3                               # strength of the gradient between the two sides
PNG_SCALE, PAD = 27.2, 2                # pixels per mm, edge around everything
FONT_SIZE = 2.8
BOX, STROKE, LINE, ROUND = (15, 7.6), .9, 1.1, 6.4      # size of a box, line thickness, the middle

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
def text(x, y, s, fill, size=FONT_SIZE, anchor="middle"):
    return f'<text x="{x:.3f}" y="{y + size * .35:.3f}" font-size="{size:.3f}" fill="{fill}" text-anchor="{anchor}">{escape(s)}</text>'
def icon(name, x, y, size):
    return (f'<g transform="translate({x - size / 2:.3f} {y - size / 2:.3f}) scale({size / 24:.5f})" fill="none" stroke="{INK}" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{ICONS.get(name, "")}</g>')
def lean(a, b):
    if (a, b) not in STEP: sys.exit(f"STEP has nothing for: {a} in {b}")
    return (STEP[a, b][1] - STEP[a, b][0]) * SCALE

# --- the shape: where every layer is, on the software side
shape, x = [], 0
for k, (b, a) in enumerate(zip([MIDDLE, *CHAIN], CHAIN)):
    x += lean(a, b)
    shape.append((x, -(k + 1) * LAYER))
SHADE = {1: SOFTWARE, -1: HARDWARE}
HALF = mix(HARDWARE, SOFTWARE, .5)

lines, boxes, reach = [], [], [0, 0, 0]     # reach: right, top, bottom
def box(a, b, x, y, size, color, dashed=False):     # a in b
    w, h = BOX[0] * size, BOX[1] * size
    reach[:] = max(reach[0], abs(x) + w / 2), min(reach[1], y - h / 2), max(reach[2], y + h / 2)
    boxes.extend([f'<rect x="{x - w / 2:.3f}" y="{y - h / 2:.3f}" width="{w:.3f}" height="{h:.3f}" rx="{h / 2:.3f}" fill="{BACKGROUND}" stroke="{color}" '
                  f'stroke-width="{STROKE * size:.3f}" {f'stroke-dasharray="{1.5 * size} {1.2 * size}"' if dashed else ""}/>',
                  text(x, y, "in", DIM, 2 * size), icon(a, x - w / 4 - .4 * size, y, 4.4 * size), icon(b, x + w / 4 + .4 * size, y, 4.4 * size)])
def line(p, q, size, color, more=""):
    lines.append(f'<path d="M{p[0]:.3f} {p[1]:.3f}L{q[0]:.3f} {q[1]:.3f}" stroke="{color}" stroke-width="{LINE * size:.3f}" stroke-linecap="round" {more}/>')
def picture(middle, ox, oy, size):      # the whole thing, seen from one layer
    if size < SMALLEST: return
    at = lambda way: [(ox + way * x * size, oy + y * size) for x, y in shape]
    path = "L".join(f"{x:.3f} {y:.3f}" for x, y in [(ox, oy), *at(1), *reversed(at(-1))])
    lines.append(f'<path d="M{path}Z" fill="{BACKGROUND}"/><path d="M{path}Z" fill="url(#sides)" fill-opacity="{TINT}"/>')
    top = oy + shape[-1][1] * size
    lines.append(f'<path d="M{ox:.3f} {oy:.3f}V{top:.3f}" stroke="{DIM}" stroke-width="{.3 * size:.3f}" stroke-dasharray="{1.2 * size:.3f}"/>')
    for way in (1, -1):
        for p, q in zip([(ox, oy), *at(way)], at(way)): line(p, q, size, SHADE[way])
    for way in (1, -1): picture(CHAIN[-1], *at(way)[-1], size * SMALLER)
    for way in (1, -1):
        for a, b, p in zip(CHAIN, [middle, *CHAIN], at(way)):
            box(*((a, b) if way > 0 else (b, a)), *p, size, AMBER if a == CHAIN[-1] else SHADE[way])

for way in (1, -1):                     # what else is in the middle one
    for n in BESIDE:
        p = way * lean(n, MIDDLE), LAYER
        lines.append(f'<path d="M0 0C{p[0] * .3} {LAYER * 1.15} {p[0] * .6} {LAYER} {p[0]} {LAYER}" fill="none" stroke="{SHADE[way]}" stroke-width="{LINE}"/>')
        box(*((n, MIDDLE) if way > 0 else (MIDDLE, n)), *p, 1, SHADE[way])
    p = way * OTHER * SCALE, 0
    line((0, 0), p, .65, SHADE[way], 'stroke-dasharray="1.5 1.5"')
    box(*((ANY, MIDDLE) if way > 0 else (MIDDLE, ANY)), *p, 1, SHADE[way], True)
picture(MIDDLE, 0, 0, 1)
boxes += [f'<circle r="{ROUND}" fill="{BACKGROUND}" stroke="{INK}" stroke-width="{STROKE * 1.3}"/>', icon(MIDDLE, 0, 0, ROUND * 1.25)]

side = reach[0] + PAD
top, base = reach[1] - PAD, reach[2] + 5
WIDTH, height = round(2 * side, 2), round(base + 20 + PAD - top, 2)
out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="{-side:.3f} {top:.3f} {WIDTH} {height}">
<defs><style>{face} text{{font-family:'JetBrainsMono','JetBrains Mono',monospace}}</style>
<linearGradient id="sides"><stop offset="0" stop-color="{HARDWARE}"/><stop offset="1" stop-color="{SOFTWARE}"/></linearGradient></defs>
<rect x="{-side:.3f}" y="{top:.3f}" width="{WIDTH}" height="{height}" fill="{BACKGROUND}"/>''', *lines,
       text(-shape[0][0] * .42, -LAYER * 1.6, "hardware", HARDWARE, 5), text(shape[0][0] * .42, -LAYER * 1.6, "software", SOFTWARE, 5), *boxes]

# how much easier one way than the other
power = lambda v: "10" + str(v).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")) + "×"
end = side - PAD
out.append(f'<path d="M{-end:.2f} {base}H{end:.2f}" stroke="#dce0e5" stroke-width=".4"/>')
for v in range(-20, 21, 10):
    if abs(v * SCALE) < end - 5: out += [f'<path d="M{v * SCALE} {base - 1}v2" stroke="{DIM}" stroke-width=".4"/>', text(v * SCALE, base + 4, power(abs(v)), DIM)]
for way in (1, -1): out.append(text(way * 5 * SCALE, base + 4, "easier" if way > 0 else "harder", DIM))

# the names, once
shown, CHAR = [MIDDLE, *BESIDE, *CHAIN, ANY], FONT_SIZE * .6
wide = [6.2 + len(NAMES.get(n, n)) * CHAR for n in shown]
gap = min((2 * end - sum(wide)) / (len(shown) - 1), 9)
x = -(sum(wide) + gap * (len(shown) - 1)) / 2
for name, w in zip(shown, wide):
    out += [icon(name, x + 2.5, base + 14, 5), text(x + 6.2, base + 14, NAMES.get(name, name), INK, FONT_SIZE, "start")]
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
