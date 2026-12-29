#!/usr/bin/env python3
"""Draws how much software or hardware everything is, relative to everything else: .svg, plus .pdf and .png if Chrome is there.

Nothing has a software-ness of its own, only one relative to something else:

    softwareness(A seen from B) = log10(time B takes to change / time A takes to change)

+3 means A changes 1000 times faster than B, so A is software to B. Seen the other way round it is
always the opposite, -3: B is hardware to A. Anything is 0 to itself.
"""
import base64, math, shutil, subprocess, sys, tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve()

YEAR = 3.156e7
# seconds one change takes, macro to micro. Rough estimates: change them, or add anything else.
LAYERS = {
    "Minecraft": 1,                     # placing a block
    "Programming language": 1 * YEAR,   # a new version
    "Computer": 5 * YEAR,               # new hardware
    "Biology": 1e6 * YEAR,              # a new species
    "Physics": 13.8e9 * YEAR,           # not once in the age of the universe
}
def softwareness(a, b): return math.log10(LAYERS[b] / LAYERS[a])

SEEN_FROM, SCALE = "seen from", "micro → macro"
LEGEND = ("hardware", "software")
UNIT = "+n: changes 10ⁿ× faster"

# drawn next to a layer's name, as lines on a 24 x 24 grid; a layer without one just gets no icon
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
CELL, SPACE, PAD = 10, .8, 2            # cell size, space between cells, edge around everything
PNG_SCALE = 27.2                        # pixels per mm
FONT_SIZE, SMALL, ICON = 3.8, 3, 5.6

# the website's font, embedded so the .svg looks the same everywhere
FONT = next((f for p in HERE.parents if (f := p / "orbitmines.com/orbitmines.com/public/fonts/JetBrainsMono-Regular.ttf").exists()), None)
face = ""
if FONT:
    face = ("@font-face{font-family:'JetBrainsMono';src:url(data:font/ttf;base64,"
            + base64.b64encode(FONT.read_bytes()).decode() + ") format('truetype')}")
else: print("warning: JetBrains Mono not found, using a standard monospace font", file=sys.stderr)

most = max(abs(softwareness(a, b)) for a in LAYERS for b in LAYERS) or 1
def color(value):                       # white at 0, towards software or hardware on either side
    t = (abs(value) / most) ** .6 if value else 0
    end = SOFTWARE if value > 0 else HARDWARE
    return "#" + "".join(f"{round(255 + (int(end[i:i + 2], 16) - 255) * t):02x}" for i in (1, 3, 5)), t

CHAR = FONT_SIZE * .6                   # letter width, monospace
NAMES = 6 + max(map(len, LAYERS)) * CHAR
GRID = NAMES + ICON + 5                 # left side of the cells
END = GRID + len(LAYERS) * CELL
BOTTOM = len(LAYERS) * CELL
left, top = -PAD, -ICON - 4 - PAD
WIDTH, height = round(END + 2 * PAD, 2), round(BOTTOM + 16 + PAD - top, 2)

def text(x, y, s, fill, size=FONT_SIZE, anchor="end", more=""):
    return f'<text x="{x:.2f}" y="{y + size * .35:.2f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" {more}>{escape(s)}</text>'
def icon(name, x, y):
    if name not in ICONS: return ""
    return (f'<g transform="translate({x - ICON / 2:.2f} {y - ICON / 2:.2f}) scale({ICON / 24:.4f})" fill="none" stroke="{INK}" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</g>')

out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="{left} {top} {WIDTH} {height}">
<defs><style>{face} text{{font-family:'JetBrainsMono','JetBrains Mono',monospace}}</style>
<linearGradient id="scale">{"".join(f'<stop offset="{i / 10}" stop-color="{color((i / 5 - 1) * most)[0]}"/>' for i in range(11))}</linearGradient></defs>
<rect x="{left}" y="{top}" width="{WIDTH}" height="{height}" fill="{BACKGROUND}"/>''',
       text(GRID - 2, -ICON / 2 - 2, SEEN_FROM, DIM, SMALL),
       text(0, 0, SCALE, DIM, SMALL, "middle", f'transform="translate(1.5 {BOTTOM / 2}) rotate(-90)"')]
for i, a in enumerate(LAYERS):
    y = (i + .5) * CELL
    out += [text(NAMES, y, a, INK), icon(a, NAMES + 2.5 + ICON / 2, y), icon(a, GRID + (i + .5) * CELL, -ICON / 2 - 2)]
    for j, b in enumerate(LAYERS):
        x, value, size = GRID + (j + .5) * CELL, softwareness(a, b), CELL - SPACE
        if a == b:                      # itself
            out.append(f'<circle cx="{x}" cy="{y}" r="2" fill="none" stroke="{AMBER}" stroke-width=".8"/>')
            continue
        fill, t = color(value)
        out += [f'<rect x="{x - size / 2:.2f}" y="{y - size / 2:.2f}" width="{size}" height="{size}" rx="1.2" fill="{fill}"/>',
                text(x, y, f"{round(value):+d}".replace("-", "\u2212"), "#fff" if t > .55 else INK, FONT_SIZE, "middle")]

y, bar = BOTTOM + 6, 24                 # legend
middle = END / 2
out += [f'<rect x="{middle - bar / 2}" y="{y - 1.3}" width="{bar}" height="2.6" rx="1.3" fill="url(#scale)" stroke="#dce0e5" stroke-width=".2"/>',
        text(middle - bar / 2 - 2.5, y, LEGEND[0], HARDWARE), text(middle + bar / 2 + 2.5, y, LEGEND[1], SOFTWARE, FONT_SIZE, "start"),
        text(middle, y + 7, UNIT, DIM, SMALL, "middle")]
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
