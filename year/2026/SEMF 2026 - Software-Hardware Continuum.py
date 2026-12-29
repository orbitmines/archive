#!/usr/bin/env python3
"""Draws software/hardware as a continuum next to this file: .svg, plus .pdf and .png if Chrome is there.

Nothing is simply software or hardware: a layer is more software than what is below it, and more
hardware than what is above it.
"""
import base64, math, shutil, subprocess, sys, tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve()

# where each layer sits: 0 = most hardware, 1 = most software. They don't have to be evenly spaced.
LAYERS = {
    "Minecraft": 1,
    "Programming language": .75,
    "Computer": .5,
    "Biology": .25,
    "Physics": 0,
}
LOOP = ("Minecraft", "Computer")        # self-reference, from and back to; None for no loop
UP, DOWN = "more software", "more hardware"

# drawn next to a layer's name, as lines on a 24 x 24 grid; a layer without one just gets no icon
ICONS = {
    "Minecraft": '<path d="M12 2L21 7V17L12 22L3 17V7ZM3 7L12 12L21 7M12 12V22"/>',
    "Programming language": '<path d="M7 6L1.5 12L7 18M17 6L22.5 12L17 18M14 4L10 20"/>',
    "Computer": '<rect x="2" y="3" width="20" height="14" rx="1.5"/><path d="M12 17V21M7.5 21H16.5"/>',
    "Biology": '<path d="M17.0 2.0L16.9 2.5L16.8 3.0L16.5 3.5L16.0 4.0L15.5 4.5L14.9 5.0L14.3 5.5L13.5 6.0L12.8 6.5L12.0 7.0L11.2 7.5L10.5 8.0L9.7 8.5L9.1 9.0L8.5 9.5L8.0 10.0L7.5 10.5L7.2 11.0L7.1 11.5L7.0 12.0L7.1 12.5L7.2 13.0L7.5 13.5L8.0 14.0L8.5 14.5L9.1 15.0L9.7 15.5L10.5 16.0L11.2 16.5L12.0 17.0L12.8 17.5L13.5 18.0L14.3 18.5L14.9 19.0L15.5 19.5L16.0 20.0L16.5 20.5L16.8 21.0L16.9 21.5L17.0 22.0M7.0 2.0L7.1 2.5L7.2 3.0L7.5 3.5L8.0 4.0L8.5 4.5L9.1 5.0L9.7 5.5L10.5 6.0L11.2 6.5L12.0 7.0L12.8 7.5L13.5 8.0L14.3 8.5L14.9 9.0L15.5 9.5L16.0 10.0L16.5 10.5L16.8 11.0L16.9 11.5L17.0 12.0L16.9 12.5L16.8 13.0L16.5 13.5L16.0 14.0L15.5 14.5L14.9 15.0L14.3 15.5L13.5 16.0L12.8 16.5L12.0 17.0L11.2 17.5L10.5 18.0L9.7 18.5L9.1 19.0L8.5 19.5L8.0 20.0L7.5 20.5L7.2 21.0L7.1 21.5L7.0 22.0M7.2 3H16.8M9.1 5H14.9M9.1 9H14.9M7.0 11.99H17.0M9.1 15H14.9M9.1 19H14.9M7.2 21H16.8"/>',
    "Physics": '<circle cx="12" cy="12" r="9.5"/><circle cx="12" cy="12" r="3.2" fill="#1c2127"/>'
               '<circle cx="18.7" cy="5.3" r="4" fill="#fff" stroke="none"/><circle cx="18.7" cy="5.3" r="1.6" fill="#1c2127"/>',
}

BACKGROUND = "#ffffff"
HARDWARE, SOFTWARE, AMBER = "#1c2127", "#2d72d2", "#f0b429"

# all in millimetres
LENGTH, ENDS, PAD = 42, 14, 2           # first to last layer, arrow beyond them, edge around everything
PNG_SCALE = 27.2                        # pixels per mm
FONT_SIZE, ICON = 3.8, 5.6
AXIS, HEAD, R, RING = 1.6, 3, 2, 1.1    # axis thickness, arrow head, ring size and thickness
OUT, STROKE = 9, .7                     # how far the loop goes out, its thickness

# the website's font, embedded so the .svg looks the same everywhere
FONT = next((f for p in HERE.parents if (f := p / "orbitmines.com/orbitmines.com/public/fonts/JetBrainsMono-Regular.ttf").exists()), None)
face = ""
if FONT:
    face = ("@font-face{font-family:'JetBrainsMono';src:url(data:font/ttf;base64,"
            + base64.b64encode(FONT.read_bytes()).decode() + ") format('truetype')}")
else: print("warning: JetBrains Mono not found, using a standard monospace font", file=sys.stderr)

def mix(t):                             # colour at a place on the continuum
    t = min(max(t, 0), 1)
    a, b = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (HARDWARE, SOFTWARE))
    return "#" + "".join(f"{round(p + (q - p) * t):02x}" for p, q in zip(a, b))

CHAR = FONT_SIZE * .6                   # letter width, monospace
NAMES = max(map(len, [*LAYERS, UP, DOWN])) * CHAR
X = NAMES + ICON + 8                    # the axis
place = {name: (1 - t) * LENGTH for name, t in LAYERS.items()}
first, last = -ENDS, LENGTH + ENDS
left, top = -PAD, first - PAD
WIDTH = round(X + (OUT + STROKE / 2 if LOOP else HEAD) + PAD - left, 2)
height = round(last + PAD - top, 2)

def text(y, s, color):
    return f'<text x="{NAMES:.2f}" y="{y + FONT_SIZE * .35:.2f}" font-size="{FONT_SIZE}" fill="{color}" text-anchor="end">{escape(s)}</text>'

out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="{left} {top} {WIDTH} {height}">
<defs><style>{face} text{{font-family:'JetBrainsMono','JetBrains Mono',monospace}}</style>
<linearGradient id="axis" gradientUnits="userSpaceOnUse" x1="0" y1="{LENGTH}" x2="0" y2="0"><stop offset="0" stop-color="{HARDWARE}"/><stop offset="1" stop-color="{SOFTWARE}"/></linearGradient></defs>
<rect x="{left}" y="{top}" width="{WIDTH}" height="{height}" fill="{BACKGROUND}"/>
<path d="M{X} {first}l{HEAD} {HEAD * 1.6}H{X + AXIS / 2}V{last - HEAD * 1.6}H{X + HEAD}L{X} {last}L{X - HEAD} {last - HEAD * 1.6}H{X - AXIS / 2}V{first + HEAD * 1.6}H{X - HEAD}Z" fill="url(#axis)"/>''',
       text(first + HEAD, UP, SOFTWARE), text(last - HEAD, DOWN, HARDWARE)]
if LOOP:
    a, b = (place[n] for n in LOOP)
    side, c, tip = X + OUT, 3.5, X + R + RING / 2 + .3
    out += [f'<path d="M{X} {a}H{side - c}a{c} {c} 0 0 1 {c} {c}V{b - c}a{c} {c} 0 0 1 {-c} {c}H{tip + 2}" fill="none" stroke="{AMBER}" stroke-width="{STROKE}"/>',
            f'<path d="M{tip} {b}l3 -1.6v3.2z" fill="{AMBER}"/>']
for name, y in place.items():
    color = mix(LAYERS[name])
    out += [f'<circle cx="{X}" cy="{y}" r="{R}" fill="{BACKGROUND}" stroke="{color}" stroke-width="{RING}"/>', text(y, name, color)]
    if name in ICONS:
        out.append(f'<g transform="translate({NAMES + 2.5:.2f} {y - ICON / 2:.2f}) scale({ICON / 24:.4f})" fill="none" stroke="{color}" '
                   f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{ICONS[name].replace("#1c2127", color)}</g>')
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
