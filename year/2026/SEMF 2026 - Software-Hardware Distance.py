#!/usr/bin/env python3
"""Draws how hard it is to relate layers to each other, as a map: .svg, plus .pdf and .png if Chrome is there.

The length of a link is how much has to be described to build the one out of the other:

    distance(hardware, software) = log10(bits in the shortest "interpreter" between them)

Needs numpy.
"""
import base64, math, shutil, subprocess, sys, tempfile
from html import escape
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve()

# (hardware, software, bits to build the software on that hardware). Rough estimates: change or add any.
LINKS = [
    ("Physics", "Biology", 6e9),                    # a human genome, 3 billion letters of 2 bits
    ("Physics", "Computer", 1e11),                  # a chip layout, billions of transistors
    ("Computer", "Programming language", 2e8),      # an interpreter, tens of megabytes
    ("Programming language", "Minecraft", 2e8),     # the game's code, tens of megabytes
    ("Minecraft", "Computer", 1e7),                 # a redstone computer, about a megabyte of blocks
]
LOOP = [("Minecraft", "Computer")]                  # links that lead back down: self-reference
UNIT = "distance: bits to build one from the other"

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
UNIT_LENGTH, TURN = 4.2, 0              # length of 1 on the log10 scale, degrees to turn the map
PNG_SCALE, PAD = 27.2, 2                # pixels per mm, edge around everything
FONT_SIZE, SMALL, ICON = 3.8, 3, 5.6
R, STROKE = 5, .8                       # circle size, line thickness
CHAR = FONT_SIZE * .6                   # letter width, monospace

# the website's font, embedded so the .svg looks the same everywhere
FONT = next((f for p in HERE.parents if (f := p / "orbitmines.com/orbitmines.com/public/fonts/JetBrainsMono-Regular.ttf").exists()), None)
face = ""
if FONT:
    face = ("@font-face{font-family:'JetBrainsMono';src:url(data:font/ttf;base64,"
            + base64.b64encode(FONT.read_bytes()).decode() + ") format('truetype')}")
else: print("warning: JetBrains Mono not found, using a standard monospace font", file=sys.stderr)

# --- place the layers: links get their exact length, the rest is pushed apart
names = list(dict.fromkeys(n for a, b, _ in LINKS for n in (a, b)))
N, at = len(names), {}
D = np.full((N, N), np.inf); np.fill_diagonal(D, 0)
W = np.full((N, N), .002)
for a, b, bits in LINKS:
    i, j = names.index(a), names.index(b)
    D[i, j] = D[j, i] = math.log10(bits); W[i, j] = W[j, i] = 1
for k in range(N): D = np.minimum(D, D[:, k, None] + D[None, k])
if np.isinf(D).any(): sys.exit("Every layer needs a chain of links to the others")
np.fill_diagonal(W, 0)
def dist(P): return np.linalg.norm(P[:, None] - P[None], axis=2)
def settle(P):
    inverse = np.linalg.pinv(np.diag(W.sum(1)) - W)
    for _ in range(3000):
        B = -W * D / np.maximum(dist(P), 1e-9); np.fill_diagonal(B, 0); np.fill_diagonal(B, -B.sum(1))
        P = inverse @ (B @ P)
    return P
rng = np.random.default_rng(1)
P = min((settle(rng.normal(size=(N, 2)) * 5) for _ in range(6)), key=lambda P: (W * (dist(P) - D) ** 2).sum())
P -= P.mean(0)
P = P @ np.linalg.svd(P, full_matrices=False)[2].T          # widest side horizontal
if P[0, 0] > 0: P[:, 0] *= -1                               # the first layer on the left ...
if P[0, 1] < 0: P[:, 1] *= -1                               # ... and low
c, s = math.cos(math.radians(TURN)), math.sin(math.radians(TURN))
P = P @ np.array([[c, s], [-s, c]]) * UNIT_LENGTH
at = dict(zip(names, P))
for a, b, bits in LINKS:
    off = np.linalg.norm(at[a] - at[b]) / UNIT_LENGTH / math.log10(bits) - 1
    if abs(off) > .03: print(f"warning: {a} - {b} is drawn {off:+.0%} off, these distances don't fit on a flat map", file=sys.stderr)

# --- draw
def above(name):                        # the name goes above the circle if the links leave below it
    ways = [at[b if a == name else a] - at[name] for a, b, _ in LINKS if name in (a, b)]
    return sum(w[1] / np.linalg.norm(w) for w in ways) / len(ways) > .4
name_y = {n: at[n][1] + (-R - 3.4 if above(n) else R + 3.4) for n in names}
wide = np.array([max(R, len(n) * CHAR / 2) for n in names])
left, top = (P[:, 0] - wide).min() - PAD, min(P[:, 1].min() - R - STROKE / 2, min(name_y.values()) - FONT_SIZE / 2) - PAD
WIDTH = round((P[:, 0] + wide).max() + PAD - left, 2)
low = P[:, 1].max() + R + 5
height = round(low + 9 + PAD - top, 2)

def text(x, y, s, fill, size=FONT_SIZE, halo=1.6):
    return (f'<text x="{x:.2f}" y="{y + size * .35:.2f}" font-size="{size}" fill="{fill}" text-anchor="middle" stroke="{BACKGROUND}" '
            f'stroke-width="{halo}" stroke-linejoin="round" paint-order="stroke">{escape(s)}</text>')
power = lambda v: "10" + str(round(v)).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹"))

out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="{left:.2f} {top:.2f} {WIDTH} {height}">
<defs><style>{face} text{{font-family:'JetBrainsMono','JetBrains Mono',monospace}}</style></defs>
<rect x="{left:.2f}" y="{top:.2f}" width="{WIDTH}" height="{height}" fill="{BACKGROUND}"/>''']
labels = []
for k, (a, b, bits) in enumerate(LINKS):
    (x1, y1), (x2, y2) = at[a], at[b]
    way = (at[b] - at[a]) / np.linalg.norm(at[b] - at[a])
    tip = at[b] - way * (R + STROKE / 2 + .3)
    base, side = tip - way * 3, np.array([-way[1], way[0]]) * 1.6
    loop = (a, b) in LOOP
    paint = AMBER if loop else f"url(#link{k})"
    if not loop:
        out.append(f'<linearGradient id="link{k}" gradientUnits="userSpaceOnUse" x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}">'
                   f'<stop offset=".25" stop-color="{HARDWARE}"/><stop offset=".75" stop-color="{SOFTWARE}"/></linearGradient>')
    out += [f'<path d="M{x1:.2f} {y1:.2f}L{base[0]:.2f} {base[1]:.2f}" stroke="{paint}" stroke-width="{STROKE}"/>',
            f'<path d="M{tip[0]:.2f} {tip[1]:.2f}L{base[0] + side[0]:.2f} {base[1] + side[1]:.2f}L{base[0] - side[0]:.2f} {base[1] - side[1]:.2f}Z" fill="{AMBER if loop else SOFTWARE}"/>']
    labels.append(text((x1 + x2) / 2, (y1 + y2) / 2, power(math.log10(bits)), DIM, SMALL, 2.4))
for name, (x, y) in at.items():
    out.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{R}" fill="{BACKGROUND}" stroke="{INK}" stroke-width="{STROKE}"/>')
    if name in ICONS:
        out.append(f'<g transform="translate({x - ICON / 2:.2f} {y - ICON / 2:.2f}) scale({ICON / 24:.4f})" fill="none" stroke="{INK}" '
                   f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</g>')
    labels.append(text(x, name_y[name], name, INK))
out += labels + [text(left + WIDTH / 2, low + 6.5, UNIT, DIM, SMALL), "</svg>"]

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
