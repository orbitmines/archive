#!/usr/bin/env python3
"""Draws the .md list next to this file as a semantic map (.svg, and .png if inkscape is there).

Needs numpy, scipy, Pillow. Same list in, same picture out.
"""
import re, shutil, subprocess, sys
from html import escape
from pathlib import Path
import numpy as np
from PIL import ImageFont
from scipy.sparse.csgraph import shortest_path

HERE = Path(__file__)
SRC, SVG, PNG = (HERE.with_suffix(s) for s in (".md", ".svg", ".png"))

SIZES = {"theme": 46, "bold": 27, "normal": 18}
COLORS = ["#2563eb", "#c2410c", "#0f766e", "#7c3aed", "#be185d",
          "#a16207", "#15803d", "#475569", "#b91c1c", "#0e7490"]
ASPECT = 1.5        # wider than tall
GAP = (16, 9)       # space around words
MIDDLE = ["Interoperability", "Reprogrammability"]   # held in the middle, left to right ([] = free)
LINES = False       # faint lines for the ~ links
FONT = "Liberation Sans, Arial, Helvetica, sans-serif"

# --- read the list
words, links, theme = [], [], None      # word: (name, kind, theme number)
themes = 0
for n, line in enumerate(SRC.read_text().splitlines(), 1):
    m = re.match(r"(##|-)\s+(.+)", line)
    if not m: continue
    mark, (name, _, rel) = m[1], m[2].partition(" ~ ")
    name = name.strip()
    if mark == "##":
        theme = None if name.startswith("(") else themes
        if theme is None: continue
        themes += 1
        kind = "theme"
    elif theme is None: continue
    else:
        kind = "bold" if name.startswith("**") else "normal"
        name = name.strip("*")
    words.append((name, kind, theme))
    links += [(name, r.strip(), n) for r in rel.split(",") if r.strip()]

index = {w[0].lower(): i for i, w in enumerate(words)}
if len(index) < len(words):
    names = [w[0].lower() for w in words]
    sys.exit("Listed twice: " + ", ".join(sorted({x for x in names if names.count(x) > 1})))
bad = [f"line {n}: '{b}'" for _, b, n in links if b.lower() not in index]
if bad: sys.exit("Unknown name after ~\n  " + "\n  ".join(bad))
lost = [m for m in MIDDLE if m.lower() not in index]
if lost: sys.exit("MIDDLE has names that are not in the list: " + ", ".join(lost))
pins = [index[m.lower()] for m in MIDDLE]
edges = [(index[a.lower()], index[b.lower()]) for a, b, _ in links]

# --- semantic distance = shortest path over themes and links
N = len(words)
T = np.array([w[2] for w in words])
heads = [i for i, w in enumerate(words) if w[1] == "theme"]
G = np.zeros((N, N))
def join(a, b, d):
    if a != b: G[a, b] = G[b, a] = min(d, G[a, b] or d)
for a in heads:
    for b in heads: join(a, b, 5)
for i in range(N): join(i, heads[T[i]], 1)
for a, b in edges: join(a, b, 1 if T[a] == T[b] else 2.2)
D = shortest_path(G)
same = T[:, None] == T[None, :]
D = np.where(same, np.minimum(D, 1.6), D)
np.fill_diagonal(D, 0)

# --- layout: stress minimisation, then squeeze together without overlaps
def dist(X):
    x, y = X.T
    return np.hypot(x[:, None] - x, y[:, None] - y)
W = 1 / np.maximum(D, 1) ** 2; np.fill_diagonal(W, 0)
Vi, WD = np.linalg.pinv(np.diag(W.sum(1)) - W), W * D
def smacof(X, steps=150):
    for _ in range(steps):
        B = -WD / np.maximum(dist(X), 1e-9); np.fill_diagonal(B, 0)
        np.fill_diagonal(B, -B.sum(1))
        X = Vi @ (B @ X)
        if pins: X[pins] = np.c_[(np.arange(len(pins)) - (len(pins) - 1) / 2) * 2.2, np.zeros(len(pins))]
    return X
rng = np.random.default_rng(1)
def stress(X): return (W * (dist(X) - D) ** 2).sum()
X = min((smacof(rng.normal(size=(N, 2)) * 4) for _ in range(12)), key=stress)
if not pins:
    X -= X.mean(0)
    X = X @ np.linalg.svd(X, full_matrices=False)[2].T      # longest side horizontal

def width(text, kind):
    size = SIZES[kind]
    bold = kind != "normal"
    try:
        f = ImageFont.truetype(f"LiberationSans-{'Bold' if bold else 'Regular'}.ttf", size)
        return f.getlength(text)
    except OSError:
        return len(text) * size * (.58 if bold else .52)
size = np.array([SIZES[w[1]] for w in words])
half = np.c_[[width(w[0], w[1]) for w in words], size * .95] / 2
P = X * [170 * ASPECT, 170]
need = half[:, None] + half[None] + GAP
need = need + np.where(same, 0, 7)[..., None]           # a bit more air between themes
pinned = np.zeros((len(pins), 2))                        # side by side, centred on 0
if pins:
    w = half[pins, 0] * 2 + 40
    pinned[:, 0] = np.cumsum(w) - w / 2 - w.sum() / 2
needx, needy = need[..., 0], need[..., 1]
def separate(P, rounds):
    P = P.copy()
    for _ in range(rounds):
        P[pins] = pinned
        dx, dy = P[:, 0, None] - P[:, 0], P[:, 1, None] - P[:, 1]
        hit = (np.abs(dx) < needx - .01) & (np.abs(dy) < needy - .01)
        np.fill_diagonal(hit, False)
        i, j = np.nonzero(hit)
        if not len(i): break
        dx, dy = dx[i, j], dy[i, j]
        ox, oy = needx[i, j] - np.abs(dx), needy[i, j] - np.abs(dy)
        side = ox < oy * 1.5                            # push along the cheaper axis
        damp = .5 / np.sqrt(np.bincount(i, minlength=N))[i]
        P[:, 0] += np.bincount(i, np.where(side, ox * np.where(dx >= 0, 1, -1), 0) * damp, N)
        P[:, 1] += np.bincount(i, np.where(side, 0, oy * np.where(dy >= 0, 1, -1)) * damp, N)
    return P
for step in range(260):
    centre = np.array([P[T == t].mean(0) for t in range(themes)])
    P = P + (centre[T] - P) * .03                       # keep themes together
    P = separate(P * .988, 12)
P = separate(P, 4000)
P[pins] = pinned
d = np.abs(P[:, None] - P[None]); clash = (d < half[:, None] + half[None]).all(2)
np.fill_diagonal(clash, False)
if clash.any(): print("warning: some words still overlap", file=sys.stderr)

# --- draw
M = 60
low, high = (P - half).min(0) - M, (P + half).max(0) + M
if pins: high = np.maximum(high, -low); low = -high      # keep the middle in the middle
P = P - low; w, h = high - low
out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h:.0f}" viewBox="0 0 {w:.0f} {h:.0f}">',
       '<rect width="100%" height="100%" fill="#fff"/>']
if LINES:
    out.append('<g stroke="#94a3b8" stroke-opacity=".28" stroke-width="1.2">')
    out += [f'<line x1="{P[a][0]:.1f}" y1="{P[a][1]:.1f}" x2="{P[b][0]:.1f}" y2="{P[b][1]:.1f}"/>' for a, b in edges]
    out.append('</g>')
out.append(f'<g font-family="{FONT}" text-anchor="middle" stroke="#fff" stroke-width="7" stroke-linejoin="round" paint-order="stroke">')
for (name, kind, t), (x, y), s in zip(words, P, size):
    out.append(f'<text x="{x:.1f}" y="{y + s * .35:.1f}" font-size="{s}" fill="{COLORS[t % len(COLORS)]}"'
               f'{"" if kind == "normal" else " font-weight=" + chr(34) + "bold" + chr(34)}>{escape(name)}</text>')
out += ['</g>', '</svg>']
SVG.write_text("\n".join(out) + "\n")
print(f"{N} keywords, {themes} themes -> {SVG.name}")
if shutil.which("inkscape"):
    subprocess.run(["inkscape", str(SVG), "-d", "144", "-o", str(PNG)], check=True, capture_output=True)
    print(f"-> {PNG.name}")
