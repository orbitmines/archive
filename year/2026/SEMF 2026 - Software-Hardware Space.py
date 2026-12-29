#!/usr/bin/env python3
"""Draws layers in a 2D space of scale and software-ness: .svg, plus .pdf and .png if Chrome is there.

Left to right the background goes from micro to macro (its grain gets coarser), bottom to top from
hardware to software (its colour). Near each other in that space = easy to relate. In a pair the
higher one is always the software (blue end) and the lower one the hardware (black end), so the
same layer can be either.
"""
import base64, math, shutil, subprocess, sys, tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve()

# (micro 0 .. 1 macro, hardware 0 .. 1 software, side of the name: above or below, + left). A judgement call: move them around.
LAYERS = {
    "Physics": (.09, .16, "below"),
    "Biology": (.27, .58, "above"),
    "Computer": (.53, .30, "below"),
    "Programming language": (.60, .70, "above left"),
    "Minecraft": (.88, .82, "above"),
}
PAIRS = [                               # in any order, the direction follows from the space
    ("Physics", "Biology"),
    ("Physics", "Computer"),
    ("Biology", "Computer"),
    ("Computer", "Programming language"),
    ("Programming language", "Minecraft"),
]
LOOPS = [("Minecraft", "Computer")]     # self-reference: from the software back into its own hardware
X_AXIS, Y_AXIS = ("micro", "macro"), ("hardware", "software")

# drawn inside a layer's circle, as lines on a 24 x 24 grid; a layer without one just gets no icon
ICONS = {
    "Minecraft": '<path d="M12 2L21 7V17L12 22L3 17V7ZM3 7L12 12L21 7M12 12V22"/>',
    "Programming language": '<path d="M7 6L1.5 12L7 18M17 6L22.5 12L17 18M14 4L10 20"/>',
    "Computer": '<rect x="2" y="3" width="20" height="14" rx="1.5"/><path d="M12 17V21M7.5 21H16.5"/>',
    "Biology": '<path d="M17.0 2.0L16.9 2.5L16.8 3.0L16.5 3.5L16.0 4.0L15.5 4.5L14.9 5.0L14.3 5.5L13.5 6.0L12.8 6.5L12.0 7.0L11.2 7.5L10.5 8.0L9.7 8.5L9.1 9.0L8.5 9.5L8.0 10.0L7.5 10.5L7.2 11.0L7.1 11.5L7.0 12.0L7.1 12.5L7.2 13.0L7.5 13.5L8.0 14.0L8.5 14.5L9.1 15.0L9.7 15.5L10.5 16.0L11.2 16.5L12.0 17.0L12.8 17.5L13.5 18.0L14.3 18.5L14.9 19.0L15.5 19.5L16.0 20.0L16.5 20.5L16.8 21.0L16.9 21.5L17.0 22.0M7.0 2.0L7.1 2.5L7.2 3.0L7.5 3.5L8.0 4.0L8.5 4.5L9.1 5.0L9.7 5.5L10.5 6.0L11.2 6.5L12.0 7.0L12.8 7.5L13.5 8.0L14.3 8.5L14.9 9.0L15.5 9.5L16.0 10.0L16.5 10.5L16.8 11.0L16.9 11.5L17.0 12.0L16.9 12.5L16.8 13.0L16.5 13.5L16.0 14.0L15.5 14.5L14.9 15.0L14.3 15.5L13.5 16.0L12.8 16.5L12.0 17.0L11.2 17.5L10.5 18.0L9.7 18.5L9.1 19.0L8.5 19.5L8.0 20.0L7.5 20.5L7.2 21.0L7.1 21.5L7.0 22.0M7.2 3H16.8M9.1 5H14.9M9.1 9H14.9M7.0 11.99H17.0M9.1 15H14.9M9.1 19H14.9M7.2 21H16.8"/>',
    "Physics": '<circle cx="12" cy="12" r="9.5"/><circle cx="12" cy="12" r="3.2" fill="#1c2127"/>'
               '<circle cx="18.7" cy="5.3" r="4" fill="#fff" stroke="none"/><circle cx="18.7" cy="5.3" r="1.6" fill="#1c2127"/>',
}

BACKGROUND, INK, DIM = "#ffffff", "#1c2127", "#5f6b7c"
HARDWARE, SOFTWARE, AMBER = "#1c2127", "#2d72d2", "#f0b429"

# all in millimetres
W, H = 130, 82                          # the space
GRAIN = (1.5, 6.5)                      # distance between background dots, micro and macro
FAINT = .3                              # strength of the background, 0 to 1
THICK = (1.5, .5)                       # link thickness: next to each other, and all the way across
PNG_SCALE, PAD = 27.2, 2                # pixels per mm, edge around everything
FONT_SIZE, SMALL, ICON = 3.8, 3.4, 5.6
R, STROKE = 5, .8                       # circle size, line thickness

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

at = {n: (x * W, (1 - y) * H) for n, (x, y, _) in LAYERS.items()}
left, top = -6 - PAD, -PAD
WIDTH, height = W + PAD - left, H + 7 + PAD - top
out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="{left} {top} {WIDTH} {height}">
<defs><style>{face} text{{font-family:'JetBrainsMono','JetBrains Mono',monospace}}</style></defs>
<rect x="{left}" y="{top}" width="{WIDTH}" height="{height}" fill="{BACKGROUND}"/>''']

# the space itself
x = 0
while x <= W:
    grain = GRAIN[0] + (GRAIN[1] - GRAIN[0]) * x / W
    rows = round(H / grain)
    for i in range(rows + 1):
        y = i * H / rows
        color = mix(BACKGROUND, mix(SOFTWARE, HARDWARE, y / H), FAINT)
        out.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{grain * .13:.2f}" fill="{color}"/>')
    x += grain
out += [text(0, H + 5, X_AXIS[0], DIM, SMALL, "start"), text(W, H + 5, X_AXIS[1], DIM, SMALL, "end"),
        text(0, 0, Y_AXIS[0], HARDWARE, SMALL, "start", f'transform="translate(-4.5 {H}) rotate(-90)"'),
        text(0, 0, Y_AXIS[1], SOFTWARE, SMALL, "end", 'transform="translate(-4.5 0) rotate(-90)"')]

for k, pair in enumerate(PAIRS):
    hard, soft = sorted(pair, key=lambda n: LAYERS[n][1])
    (x1, y1), (x2, y2) = at[hard], at[soft]
    length = math.hypot(x2 - x1, y2 - y1)
    way = ((x2 - x1) / length, (y2 - y1) / length)
    thick = THICK[0] + (THICK[1] - THICK[0]) * min(length / math.hypot(W, H) * 1.5, 1)
    size, gap = 2 + thick * 1.6, R + STROKE / 2 + .4
    tip = (x2 - way[0] * gap, y2 - way[1] * gap)
    out += [f'<linearGradient id="pair{k}" gradientUnits="userSpaceOnUse" x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}">'
            f'<stop offset=".25" stop-color="{HARDWARE}"/><stop offset=".75" stop-color="{SOFTWARE}"/></linearGradient>',
            f'<path d="M{x1:.2f} {y1:.2f}L{tip[0] - way[0] * size * .9:.2f} {tip[1] - way[1] * size * .9:.2f}" stroke="url(#pair{k})" stroke-width="{thick:.2f}"/>',
            head(tip, way, size, SOFTWARE)]
for a, b in LOOPS:                      # down on the macro side, back in from the right
    (x1, y1), (x2, y2) = at[a], at[b]
    tip = x2 + R + STROKE / 2 + .4
    out += [f'<path d="M{x1:.2f} {y1:.2f}C{x1:.2f} {y2 - (y2 - y1) * .1:.2f} {x1 - (x1 - x2) * .25:.2f} {y2:.2f} {tip + 2.8:.2f} {y2:.2f}" '
            f'fill="none" stroke="{AMBER}" stroke-width="1.1"/>', head((tip, y2), (-1, 0), 3.8, AMBER)]
for name, (x, y) in at.items():
    out.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{R}" fill="{BACKGROUND}" stroke="{INK}" stroke-width="{STROKE}"/>')
    if name in ICONS:
        out.append(f'<g transform="translate({x - ICON / 2:.2f} {y - ICON / 2:.2f}) scale({ICON / 24:.4f})" fill="none" stroke="{INK}" '
                   f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</g>')
    side = LAYERS[name][2]
    out.append(text(x + R if "left" in side else x, y + (R + 3.4) * (-1 if "above" in side else 1), name, INK,
                    anchor="end" if "left" in side else "middle"))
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
