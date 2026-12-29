#!/usr/bin/env python3
"""Draws layers inside layers, where both dimensions mean something: .svg, plus .pdf and .png if Chrome is there.

Every rectangle is a layer A inside the layer B it runs in. Relative to the room inside B:

    width  = e ^ -(cost(A in B) / EASE)     how easily A runs in B
    height = e ^ -(cost(B in A) / EASE)     how easily B runs in A

So wide is software, tall is hardware, the same shape as what is around it is neither, and small is
hard to relate. It only says something about two layers, and it says the same at every scale. Layers
that come back contain everything they contained before: a fractal.
"""
import base64, math, shutil, subprocess, sys, tempfile
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve()

OUTER = "Physics"
# what is drawn in a layer: "up" is stacked from the bottom, "right" from left to right.
# None is any other layer, with a width and height that mean nothing.
INSIDE = {
    "Physics": ("up", ["Computer", "Biology", (None, .42, .17)]),
    "Computer": ("up", ["Language"]),
    "Language": ("up", ["Minecraft"]),
    "Minecraft": ("right", ["Computer", "Physics"]),
    "Biology": ("up", [(None, .3, .42)]),
}
AGAIN = "Minecraft"                     # outlined: the layer that turns up in itself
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
WIDE, TALL = "width: how easily it runs in what is around it", "height: how easily what is around it runs in it"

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
SIZE = (180, 176)                       # the outer layer
EASE = 12                               # higher: everything gets bigger
SMALLEST = .9                           # where to stop
PNG_SCALE, PAD = 20, 2                  # pixels per mm, edge around everything
FONT_SIZE = 3.4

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
def text(x, y, s, fill, size=FONT_SIZE, anchor="start", more=""):
    return f'<text x="{x:.3f}" y="{y + size * .35:.3f}" font-size="{size:.3f}" fill="{fill}" text-anchor="{anchor}" {more}>{escape(s)}</text>'

# --- cheapest way to run everything in everything
everything = list(dict.fromkeys(n for pair in COST for n in pair))
cost = {(a, b): 0 if a == b else COST.get((a, b), math.inf) for a in everything for b in everything}
for via in everything:
    for a in everything:
        for b in everything: cost[a, b] = min(cost[a, b], cost[a, via] + cost[via, b])
most = max(abs(cost[a, b] - cost[b, a]) for a in everything for b in everything if math.inf not in (cost[a, b], cost[b, a])) or 1
def shape(a, b):
    if math.inf in (cost[a, b], cost[b, a]): sys.exit(f"No chain of costs in both directions for: {a}, {b}")
    return math.exp(-cost[a, b] / EASE), math.exp(-cost[b, a] / EASE)
def colors(a, b):                       # fill and outline: which of the two it is, and how clearly
    v = cost[b, a] - cost[a, b]
    pure = SOFTWARE if v > 0 else HARDWARE if v < 0 else mix(HARDWARE, SOFTWARE, .5)
    return mix(BACKGROUND, pure, .1 + .45 * (abs(v) / most) ** .8), pure

out = []
def box(x, y, w, h, fill, line, more=""):
    small = min(w, h)
    thick = min(small * .035, .8)
    out.append(f'<rect x="{x + thick / 2:.3f}" y="{y + thick / 2:.3f}" width="{w - thick:.3f}" height="{h - thick:.3f}" '
               f'rx="{min(small * .09, 2.2):.3f}" fill="{fill}" stroke="{line}" stroke-width="{thick:.3f}" {more}/>')
def label(name, x, y, w, h, most):            # in the free strip at the top
    size = min(h * .8, most, w * .5)   # never bigger than the name of what is around it
    if size < .5: return size
    middle = y + h / 2 if h < 11 else y + 5.5
    out.append(f'<g transform="translate({x + size * .15:.3f} {middle - size / 2:.3f}) scale({size / 24:.5f})" fill="none" stroke="{INK}" '
               f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{ICONS.get(name, "")}</g>')
    letters = min(size * .62, FONT_SIZE)
    title = NAMES.get(name, name)
    if letters > .7 and size * 1.5 + len(title) * letters * .6 < w: out.append(text(x + size * 1.45, middle, title, INK, letters))
    return size

def draw(name, around, x, y, w, h, most=7):
    fill, line = colors(name, around) if around else (BACKGROUND, INK)
    box(x, y, w, h, fill, AMBER if name == AGAIN else line)
    edge = min(min(w, h) * .05, 1.8)
    x, y, w, h = x + edge, y + edge, w - 2 * edge, h - 2 * edge     # the room inside
    direction, content = INSIDE.get(name, ("up", []))
    sizes = [(c, *(c[1:] if isinstance(c, tuple) else shape(c, name))) for c in content]
    used = sum(b if direction == "up" else a for _, a, b in sizes)
    if used > 1.001: sys.exit(f"Does not fit in {name}: lower EASE or put less in it")
    free = (1 - used) / max(len(sizes), 1) * .55
    if direction == "up": free = min(free, .035)
    solid = [(a, b) for c, a, b in sizes if not isinstance(c, tuple)]
    top = 1 - (sum(b for _, b in solid) + free * len(solid) if direction == "up" else solid[0][1] if solid else 0)
    beside = 1 - max((a for c, a, _ in sizes if isinstance(c, tuple)), default=0) if direction == "up" else sizes[0][1]
    size = label(name, x, y, beside * w, top * h, most)
    at = 0
    for child, a, b in sizes:
        cw, ch = a * w, b * h
        cx, cy = (x, y + h - at * h - ch) if direction == "up" else (x + at * w, y + h - ch)
        if direction == "right" and at: cx = x + w - cw             # the last one on the right
        at += (b if direction == "up" else a) + free
        if min(cw, ch) < SMALLEST: continue
        if isinstance(child, tuple):
            thick = min(min(cw, ch) * .03, .5)
            out.append(f'<rect x="{x + w - cw:.3f}" y="{cy:.3f}" width="{cw:.3f}" height="{ch:.3f}" rx="{min(min(cw, ch) * .09, 2.2):.3f}" fill="none" '
                       f'stroke="{DIM}" stroke-width="{thick:.3f}" stroke-dasharray="{thick * 3.5:.3f}"/>')
        else: draw(child, name, cx, cy, cw, ch, size * .9)

W, H = SIZE
draw(OUTER, None, 0, 0, W, H)
left, top = -8 - PAD, -PAD
WIDTH, height = W + PAD - left, H + 9 + PAD - top
arrow = lambda x, y, turn: f'<path d="M0 0l-2.4 -1.3v2.6z" fill="{DIM}" transform="translate({x} {y}) rotate({turn})"/>'
CHAR = 3 * .6
def axis(words, length):                # along the x direction, with arrows on both sides
    a, b = length / 2 - len(words) * CHAR / 2 - 3, length / 2 + len(words) * CHAR / 2 + 3
    return (f'<path d="M1 0H{a}M{b} 0H{length - 1}" stroke="{DIM}" stroke-width=".35"/>' + arrow(0, 0, 180) + arrow(length, 0, 0)
            + text(length / 2, 0, words, INK, 3, "middle"))
drawing = out
out = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}mm" height="{height}mm" viewBox="{left} {top} {WIDTH} {height}">
<defs><style>{face} text{{font-family:'JetBrainsMono','JetBrains Mono',monospace}}</style></defs>
<rect x="{left}" y="{top}" width="{WIDTH}" height="{height}" fill="{BACKGROUND}"/>''', *drawing,
       f'<g transform="translate(0 {H + 6})">{axis(WIDE, W)}</g>', f'<g transform="translate(-6 {H}) rotate(-90)">{axis(TALL, H)}</g>', "</svg>"]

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
