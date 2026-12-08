#!/usr/bin/env python3
"""Build the hand-authored README SVGs in .github/assets/ (dark + light).

Design language: bryl-minimal — monochrome, typography-driven, hairline rules,
halftone accents, quiet motion that switches off under reduced-motion.

Fonts (Geist, Geist Mono, Geist Pixel Square) are subset per file and embedded
as base64 woff2 so the SVGs render identically inside GitHub's <img> sandbox.

Usage:
    npm pack geist && tar xzf geist-*.tgz      # gives ./package/dist/fonts
    pip install fonttools brotli
    GEIST_FONTS=./package/dist/fonts python3 .github/scripts/build_assets.py
"""
import base64
import io
import os
import re
from html import escape
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools import subset

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / ".github" / "assets"
FONT_DIR = Path(os.environ.get("GEIST_FONTS", "/tmp/fonts/g/package/dist/fonts"))
AVATAR = os.environ.get("AVATAR", "/tmp/fonts/av.png")

FONTS = {
    "sans": FONT_DIR / "geist-sans/Geist-Regular.woff2",
    "sans-semi": FONT_DIR / "geist-sans/Geist-SemiBold.woff2",
    "mono": FONT_DIR / "geist-mono/GeistMono-Regular.woff2",
    "mono-med": FONT_DIR / "geist-mono/GeistMono-Medium.woff2",
    "pixel": FONT_DIR / "geist-pixel/GeistPixel-Square.woff2",
}
FAMILY = {
    "sans": ("Geist", 400),
    "sans-semi": ("Geist", 600),
    "mono": ("Geist Mono", 400),
    "mono-med": ("Geist Mono", 500),
    "pixel": ("Geist Pixel", 400),
}
FALLBACK = {
    "Geist": "system-ui, -apple-system, 'Segoe UI', sans-serif",
    "Geist Mono": "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace",
    "Geist Pixel": "'Geist Mono', ui-monospace, monospace",
}

THEMES = {
    # dark mode is pure black: black page, near-black cards, hairline borders
    "dark": dict(bg="#000000", card="#0a0a0a", ink="#f4f4f5", g50="#111113", g100="#161618",
                 g200="#232327", g300="#34343a", g400="#8a8a92", g500="#a0a0a8",
                 dot="#f4f4f5", dot_a=0.42),
    "light": dict(bg="#ffffff", card="#ffffff", ink="#0a0a0a", g50="#fafafa", g100="#f5f5f5",
                  g200="#e9e9e9", g300="#d4d4d4", g400="#a3a3a3", g500="#737373",
                  dot="#0a0a0a", dot_a=0.9),
}

W = 840  # canvas width; GitHub's README column is ~830px wide

_metrics = {}


def _font(key):
    if key not in _metrics:
        f = TTFont(FONTS[key])
        _metrics[key] = (f.getBestCmap(), f["hmtx"].metrics, f["head"].unitsPerEm)
    return _metrics[key]


def measure(text, key, size, tracking=0.0):
    cmap, hmtx, upm = _font(key)
    w = 0
    for ch in text:
        g = cmap.get(ord(ch))
        adv = hmtx[g][0] if g else upm * 0.6
        w += adv * size / upm + tracking
    return w


def wrap(text, key, size, width):
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if measure(trial, key, size) <= width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


class Svg:
    """Tiny SVG builder that records which glyphs each font needs."""

    def __init__(self, h, title):
        self.h = h
        self.title = title
        self.parts = []
        self.used = {k: set() for k in FONTS}
        self.defs = []
        self.step = 0
        self.css = []

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, key, size, fill, anchor="start", tracking=0, upper=False,
             cls="", extra=""):
        if upper:
            s = s.upper()
        self.used[key].update(s)
        fam, wt = FAMILY[key]
        ls = f' letter-spacing="{tracking}"' if tracking else ""
        c = f' class="{cls}"' if cls else ""
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{fam}" font-weight="{wt}" '
                 f'font-size="{size}" fill="{fill}" text-anchor="{anchor}"{ls}{c}{extra}>'
                 f'{escape(s)}</text>')

    def rise(self):
        """Start a staggered fade-up group (entrance motion)."""
        delay = min(50 + self.step * 70, 330)
        self.step += 1
        self.add(f'<g class="rise" style="animation-delay:{delay}ms">')

    def end(self):
        self.add("</g>")

    def font_css(self):
        out = []
        for key, chars in self.used.items():
            if not chars:
                continue
            opts = subset.Options()
            opts.flavor = "woff2"
            opts.layout_features = ["kern", "liga", "calt"]
            opts.name_IDs = []
            opts.notdef_outline = True
            f = TTFont(FONTS[key])
            sub = subset.Subsetter(opts)
            sub.populate(text="".join(sorted(chars)) + " ")
            sub.subset(f)
            buf = io.BytesIO()
            f.flavor = "woff2"
            f.save(buf)
            b64 = base64.b64encode(buf.getvalue()).decode()
            fam, wt = FAMILY[key]
            out.append(f"@font-face{{font-family:'{fam}';font-weight:{wt};"
                       f"src:url(data:font/woff2;base64,{b64}) format('woff2');}}")
        for fam, fb in FALLBACK.items():
            out.append(f"text[font-family='{fam}']{{font-family:'{fam}',{fb};}}")
        return "\n".join(out)

    def render(self):
        css = self.font_css() + """
.rise{animation:rise .7s cubic-bezier(.16,1,.3,1) backwards}
@keyframes rise{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}
.pulse{animation:pulse 1.8s ease-in-out infinite}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.25}}
.caret{animation:blink 1.1s steps(1) infinite}
@keyframes blink{50%{opacity:0}}
.drift{animation:drift 14s linear infinite}
@keyframes drift{from{transform:translate(0,0)}to{transform:translate(-18px,-18px)}}
.scan{animation:scan 6s cubic-bezier(.45,0,.55,1) infinite}
@keyframes scan{0%{transform:translateY(0);opacity:0}8%{opacity:1}92%{opacity:1}100%{transform:translateY(var(--scan,300px));opacity:0}}
.sweep{animation:sweep 5s cubic-bezier(.16,1,.3,1) infinite}
@keyframes sweep{0%{transform:translateX(-160px)}60%,100%{transform:translateX(var(--sweep,840px))}}
.spin{animation:spin 9s ease-in-out infinite}
@keyframes spin{0%{transform:scaleX(1)}50%{transform:scaleX(-1)}100%{transform:scaleX(1)}}
.nudge{animation:nudge 2.4s cubic-bezier(.16,1,.3,1) infinite}
@keyframes nudge{0%,60%,100%{transform:translate(0,0)}30%{transform:translate(3px,-3px)}}
""" + "\n".join(self.css) + """
@media (prefers-reduced-motion: reduce){.rise,.pulse,.caret,.drift,.scan,.sweep,.spin,.nudge,.anim{animation:none!important;opacity:1;transform:none}}
"""
        return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
                f'width="{W}" height="{self.h}" viewBox="0 0 {W} {self.h}" role="img" '
                f'aria-label="{escape(self.title)}">\n<title>{escape(self.title)}</title>\n'
                f'<defs><style>{css}</style>{"".join(self.defs)}</defs>\n'
                + "\n".join(self.parts) + "\n</svg>\n")


# ---------- shared pieces ----------

P = 32  # inner padding of every section card


def halftone(svg, t, pid, x, y, w, h, cell=9, fade="radial", cx=0.85, cy=0.15, r=0.7, drift=True):
    svg.defs.append(
        f'<pattern id="{pid}-p" width="{cell}" height="{cell}" patternUnits="userSpaceOnUse">'
        f'<circle cx="{cell/2}" cy="{cell/2}" r="1" fill="{t["dot"]}" fill-opacity="{t["dot_a"]}"/>'
        f'</pattern>')
    if fade == "radial":
        grad = (f'<radialGradient id="{pid}-g" cx="{cx}" cy="{cy}" r="{r}">'
                f'<stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/>'
                f'</radialGradient>')
    else:  # fade upward from the bottom edge
        grad = (f'<linearGradient id="{pid}-g" x1="0" y1="1" x2="0" y2="0">'
                f'<stop offset="0" stop-color="#fff" stop-opacity=".9"/><stop offset="1" stop-color="#fff" stop-opacity="0"/>'
                f'</linearGradient>')
    svg.defs.append(grad + f'<mask id="{pid}-m"><rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#{pid}-g)"/></mask>'
                    f'<clipPath id="{pid}-c"><rect x="{x}" y="{y}" width="{w}" height="{h}"/></clipPath>')
    # the dot field drifts slowly under a fixed fade mask
    cls = ' class="drift"' if drift else ""
    svg.add(f'<g mask="url(#{pid}-m)" clip-path="url(#{pid}-c)"><g{cls}>'
            f'<rect x="{x}" y="{y}" width="{w+2*cell*3}" height="{h+2*cell*3}" fill="url(#{pid}-p)"/></g></g>')


def card(svg, t, x, y, w, h, r=16, fill=None, inset=False):
    svg.add(f'<rect x="{x+.5}" y="{y+.5}" width="{w-1}" height="{h-1}" rx="{r}" '
            f'fill="{fill or t["card"]}" stroke="{t["g200"]}"/>')
    if inset:
        svg.add(f'<rect x="{x+5.5}" y="{y+5.5}" width="{w-11}" height="{h-11}" rx="{r-4}" '
                f'fill="none" stroke="{t["g200"]}" stroke-opacity=".6"/>')


def section_card(svg, t, num, name, right, title=None):
    """Outer card + header row: '01 — about' ........ RIGHT LABEL, then a hairline."""
    card(svg, t, 0, 0, W, svg.h)
    svg.rise()
    svg.text(P, 44, f"{num} — {name}", "pixel", 20, t["ink"])
    rw = measure(right.upper(), "mono", 10, 1)
    svg.add(f'<circle class="pulse" cx="{W-P-rw-12:.1f}" cy="40.5" r="2.5" fill="{t["ink"]}"/>')
    svg.text(W - P, 44, right, "mono", 10, t["g400"], anchor="end", tracking=1, upper=True)
    svg.add(f'<line x1="{P}" y1="64.5" x2="{W-P}" y2="64.5" stroke="{t["g200"]}"/>')
    # a short bright segment travels along the header rule
    svg.defs.append(f'<linearGradient id="sw" x1="0" x2="1"><stop offset="0" stop-color="{t["ink"]}" stop-opacity="0"/>'
                    f'<stop offset=".5" stop-color="{t["ink"]}" stop-opacity=".9"/>'
                    f'<stop offset="1" stop-color="{t["ink"]}" stop-opacity="0"/></linearGradient>'
                    f'<clipPath id="swc"><rect x="{P}" y="62" width="{W-2*P}" height="5"/></clipPath>')
    svg.add(f'<g clip-path="url(#swc)"><rect class="sweep" style="--sweep:{W}px" x="0" y="64" width="140" height="1" fill="url(#sw)"/></g>')
    svg.end()
    if title:
        svg.rise()
        svg.text(P, 104, title, "sans-semi", 22, t["ink"], tracking=-0.4)
        svg.end()


def pill(svg, t, x, y, label, inverted=False, size=9.5, live=False):
    label = label.upper()
    tw = measure(label, "mono-med", size, 1)
    extra = 12 if live else 0
    w, h = tw + 18 + extra, 20
    if inverted:
        svg.add(f'<rect x="{x}" y="{y}" width="{w:.1f}" height="{h}" rx="{h/2}" fill="{t["ink"]}"/>')
        col = t["card"]
    else:
        svg.add(f'<rect x="{x+.5}" y="{y+.5}" width="{w-1:.1f}" height="{h-1}" rx="{h/2}" '
                f'fill="none" stroke="{t["g300"]}"/>')
        col = t["g500"]
    if live:
        svg.add(f'<circle class="pulse" cx="{x+11}" cy="{y+10}" r="2.5" fill="{col}"/>')
    svg.text(x + 9 + extra, y + 13.6, label, "mono-med", size, col, tracking=1)
    return w


def pill_w(label, live=False, size=9.5):
    return measure(label.upper(), "mono-med", size, 1) + 18 + (12 if live else 0)


def write(name, theme, svg):
    OUT.mkdir(parents=True, exist_ok=True)
    data = svg.render()
    (OUT / f"{name}-{theme}.svg").write_text(data)
    print(f"{name}-{theme}.svg  {len(data)/1024:.1f} KB")


class Width:
    """Temporarily change the canvas width (pill, buttons)."""

    def __init__(self, w):
        self.w = w

    def __enter__(self):
        global W
        self.saved, W = W, self.w

    def __exit__(self, *a):
        global W
        W = self.saved


# ---------- sections ----------

def hero(t, theme):
    H = 380
    s = Svg(H, "John Michael Arcenal (Kel) — BSIT student at CIT-U building web, mobile and generative AI projects")
    s.css.append(".scanline{display:block}@media (prefers-reduced-motion: reduce){.scan{display:none}}")
    card(s, t, 0, 0, W, H)
    halftone(s, t, "hero", 1, 72, W - 2, 210, cx=0.95, cy=0.45, r=0.55)
    # scanning line that sweeps down the hero
    s.defs.append(f'<linearGradient id="scan-g" x1="0" x2="1"><stop offset="0" stop-color="{t["ink"]}" stop-opacity="0"/>'
                  f'<stop offset=".5" stop-color="{t["ink"]}" stop-opacity=".35"/>'
                  f'<stop offset="1" stop-color="{t["ink"]}" stop-opacity="0"/></linearGradient>'
                  f'<clipPath id="hero-clip"><rect x="1" y="1" width="{W-2}" height="{H-2}" rx="15"/></clipPath>')
    s.add(f'<g clip-path="url(#hero-clip)"><rect class="scan" style="--scan:{H-20}px" x="0" y="10" width="{W}" height="1" fill="url(#scan-g)"/></g>')
    s.rise()
    s.text(40, 52, "00 — index", "pixel", 14, t["g400"])
    loc = "Cebu City, PH · 2026"
    lw = measure(loc.upper(), "mono", 10, 1)
    s.add(f'<circle class="pulse" cx="{W-40-lw-12:.1f}" cy="48.5" r="3" fill="{t["ink"]}"/>')
    s.text(W - 40, 52, loc, "mono", 10, t["g500"], anchor="end", tracking=1, upper=True)
    s.end()
    s.rise()
    s.text(36, 150, "John Michael", "pixel", 72, t["ink"])
    s.text(36, 222, "Arcenal", "pixel", 72, t["ink"])
    cx = 36 + measure("Arcenal", "pixel", 72) + 10
    s.add(f'<rect class="caret" x="{cx:.1f}" y="170" width="16" height="54" fill="{t["ink"]}"/>')
    s.end()
    s.rise()
    s.text(40, 262, "aka zarczx · bsit @ cit-u · class of 2028", "mono", 13, t["g500"])
    s.end()
    s.rise()
    s.add(f'<line x1="40" y1="292.5" x2="{W-40}" y2="292.5" stroke="{t["g200"]}"/>')
    for i, l in enumerate(wrap("I build websites and mobile apps, and these days I'm focused on generative AI.",
                               "sans", 15, 520)):
        s.text(40, 324 + i * 22, l, "sans", 15, t["ink"])
    s.text(W - 40, 324, "web · mobile · gen ai", "mono", 10, t["g400"], anchor="end", tracking=1, upper=True)
    s.end()
    write("hero", theme, s)


def profile_pill(t, theme):
    """Small avatar + domain link pill."""
    label = "ZARCZ.VERCEL.APP ↗"
    size = 11
    h = 40
    w = int(8 + 26 + 12 + 1 + 14 + measure(label, "mono-med", size, 1.6) + 18)
    with Width(w):
        s = Svg(h, "Visit zarcz.vercel.app — Kel Arcenal's portfolio")
        s.add(f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="{h/2-.5}" fill="{t["card"]}" stroke="{t["g300"]}"/>')
        b64 = base64.b64encode(Path(AVATAR).read_bytes()).decode()
        s.defs.append('<clipPath id="av"><circle cx="21" cy="20" r="13"/></clipPath>'
                      '<filter id="mono"><feColorMatrix type="saturate" values="0"/></filter>')
        s.add(f'<image x="8" y="7" width="26" height="26" clip-path="url(#av)" filter="url(#mono)" '
              f'xlink:href="data:image/jpeg;base64,{b64}" href="data:image/jpeg;base64,{b64}"/>')
        s.add(f'<circle cx="21" cy="20" r="13" fill="none" stroke="{t["g300"]}"/>')
        s.add(f'<line x1="46.5" y1="11" x2="46.5" y2="29" stroke="{t["g300"]}"/>')
        s.text(60, 24, label, "mono-med", size, t["ink"], tracking=1.6)
        write("profile-pill", theme, s)


TYPING = ["01 // BSIT student @ CIT-U, class of 2028",
          "02 // building websites & mobile apps",
          "03 // currently deep in generative AI",
          "04 // logistics committee @ CCS, CIT-U",
          "05 // shipping from cebu city, ph"]


def typing(t, theme):
    """Self-hosted typewriter line (replaces the external typing-svg service)."""
    H = 44
    s = Svg(H, "Introduction: " + " · ".join(l.split("// ")[1] for l in TYPING))
    n, per = len(TYPING), 3.2  # seconds each line is on stage
    total = n * per
    size = 14
    for i, line in enumerate(TYPING):
        tw = measure(line, "mono-med", size, 0.4)
        x0 = (W - tw) / 2
        a, b = i / n * 100, (i + 1) / n * 100
        type_end = a + (b - a) * 0.40
        hold_end = a + (b - a) * 0.82
        steps = len(line)
        s.css.append(
            f"@keyframes ty{i}{{0%,{a:.2f}%{{transform:scaleX(0)}}{type_end:.2f}%{{transform:scaleX(1)}}"
            f"{hold_end:.2f}%{{transform:scaleX(1)}}{b:.2f}%,100%{{transform:scaleX(0)}}}}"
            f"#tc{i} rect{{animation:ty{i} {total}s steps({steps}) infinite}}"
            f"@keyframes cu{i}{{0%,{type_end:.2f}%{{opacity:0}}{type_end+0.01:.2f}%,{hold_end:.2f}%{{opacity:1}}"
            f"{hold_end+0.01:.2f}%,100%{{opacity:0}}}}"
            f"#cu{i}{{opacity:0;animation:cu{i} {total}s linear infinite}}")
        s.defs.append(f'<clipPath id="tc{i}"><rect style="transform-origin:{x0:.1f}px 0;transform:scaleX(0)" '
                      f'x="{x0:.1f}" y="0" width="{tw+2:.0f}" height="{H}"/></clipPath>')
        s.add(f'<g clip-path="url(#tc{i})">')
        s.text(x0, 27, line, "mono-med", size, t["ink"], tracking=0.4)
        s.add("</g>")
        s.add(f'<g id="cu{i}"><rect class="caret" x="{x0+tw+5:.1f}" y="13" width="8" height="18" fill="{t["ink"]}" fill-opacity=".85"/></g>')
    # reduced motion: show the first line, still
    s.css.append("@media (prefers-reduced-motion: reduce){#tc0 rect{animation:none!important;transform:none!important}"
                 "[id^=cu]{animation:none!important;opacity:0}}")
    write("typing", theme, s)


def globe(s, t, cx, cy, R):
    """Dotted wireframe globe; meridians turn with a scaleX animation."""
    dot = f'stroke="{t["g400"]}" stroke-width="1.6" stroke-linecap="round" fill="none"'
    s.add(f'<circle cx="{cx}" cy="{cy}" r="{R}" {dot} stroke-dasharray="0 5"/>')
    import math
    tilt = math.radians(14)
    for lat in (-60, -30, 0, 30, 60):
        la = math.radians(lat)
        rx = R * math.cos(la)
        ry = max(rx * math.sin(tilt), 0.5)
        y = cy - R * math.sin(la) * math.cos(tilt)
        s.add(f'<ellipse cx="{cx}" cy="{y:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" {dot} stroke-dasharray="0 5" stroke-opacity=".7"/>')
    for k in range(6):
        s.add(f'<ellipse class="spin" style="transform-origin:{cx}px {cy}px;animation-delay:-{k*1.5}s" '
              f'cx="{cx}" cy="{cy}" rx="{R}" ry="{R}" {dot} stroke-dasharray="0 5" stroke-opacity=".8"/>')
    # Cebu marker
    mx, my = cx + R * 0.38, cy - R * 0.12
    s.add(f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="9" fill="none" stroke="{t["ink"]}" stroke-opacity=".35" class="pulse"/>')
    s.add(f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="3.5" fill="{t["ink"]}"/>')
    s.add(f'<line x1="{mx+4:.1f}" y1="{my:.1f}" x2="{cx+R+10:.1f}" y2="{my-26:.1f}" stroke="{t["g300"]}"/>')
    s.text(cx + R + 14, my - 23, "cebu · ph", "mono-med", 10, t["ink"], tracking=1, upper=True)


def about(t, theme):
    H = 470
    s = Svg(H, "About Kel — BSIT student at CIT-U, 4 shipped projects, 25 tools, 13 certs and badges")
    section_card(s, t, "01", "about", "who · what · where")
    s.rise()
    intro = ("BSIT student at Cebu Institute of Technology – University. I build websites and "
             "mobile apps — peer-tutoring platforms, soft-skill games, Android trackers — and "
             "lately I spend most of my time on generative AI.")
    for i, l in enumerate(wrap(intro, "sans", 17, 470)):
        s.text(P, 110 + i * 28, l, "sans", 17, t["ink"])
    s.end()
    s.rise()
    globe(s, t, W - P - 150, 168, 74)
    s.text(W - P - 150, 268, "built in cebu · gmt+8", "mono", 9.5, t["g400"], anchor="middle", tracking=1, upper=True)
    s.end()
    # stat tiles inside an inner card, hairline-divided
    y0, ch = 290, 92
    s.rise()
    card(s, t, P, y0, W - 2 * P, ch, r=12, fill=t["g50"])
    stats = [("04", "shipped projects"), ("25", "tools in the stack"),
             ("13", "certs & badges"), ("'28", "class of · cit-u")]
    cw = (W - 2 * P) / 4
    for i, (v, lab) in enumerate(stats):
        x = P + i * cw
        if i:
            s.add(f'<line x1="{x+.5:.1f}" y1="{y0+16}" x2="{x+.5:.1f}" y2="{y0+ch-16}" stroke="{t["g200"]}"/>')
        s.text(x + 22, y0 + 50, v, "pixel", 34, t["ink"])
        s.text(x + 22, y0 + 74, lab, "mono", 9.5, t["g400"], tracking=1, upper=True)
    s.end()
    rows = [("aug 2025 — may 2026", "Committee Member, Logistics", "CCS Department · CIT-U"),
            ("2024 — 2028", "BS Information Technology", "Cebu Institute of Technology – University")]
    s.rise()
    for i, (when, role, org) in enumerate(rows):
        y = 418 + i * 30
        s.text(P, y, when, "mono", 10, t["g400"], tracking=1, upper=True)
        s.text(P + 190, y, role, "sans-semi", 14.5, t["ink"])
        s.text(P + 190 + measure(role, "sans-semi", 14.5) + 12, y, org, "sans", 13.5, t["g500"])
    s.end()
    write("about", theme, s)


PROJECTS = [
    ("p/01", "TutorMatch", ["web", "live"],
     "Peer tutoring platform for CIT-U students — subject search, slot booking and learning tracking."),
    ("p/02", "eQuest", ["web", "vercel", "live"],
     "A web game for practicing soft skills through everyday scenarios."),
    ("p/03", "The Final Compilation", ["java swing", "team"],
     "Turn-based fantasy RPG built in Java Swing as a team project."),
    ("p/04", "NutriX", ["kotlin", "android"],
     "Android calorie and macro tracker with a guided onboarding flow."),
]


def showcase(t, theme):
    gap = 14
    cw, chh, top = (W - 2 * P - gap) / 2, 164, 128
    H = top + 2 * chh + gap + P
    s = Svg(H, "Selected work — TutorMatch, eQuest, The Final Compilation, NutriX")
    section_card(s, t, "02", "projects", "selected work · 04 shipped ↗",
                 title="Things I've shipped.")
    for i, (idx, name, tags, desc) in enumerate(PROJECTS):
        x = P + (i % 2) * (cw + gap)
        y = top + (i // 2) * (chh + gap)
        s.rise()
        card(s, t, x, y, cw, chh, r=12, fill=t["g50"], inset=True)
        s.text(x + 24, y + 38, idx, "pixel", 13, t["g400"])
        px = x + cw - 22
        for tag in reversed(tags):
            live = tag == "live"
            px -= pill_w(tag, live)
            pill(s, t, px, y + 24, tag, inverted=live, live=live)
            px -= 6
        s.text(x + 24, y + 82, name, "sans-semi", 19, t["ink"], tracking=-0.4)
        for j, l in enumerate(wrap(desc, "sans", 13.5, cw - 48)):
            s.text(x + 24, y + 110 + j * 20, l, "sans", 13.5, t["g500"])
        s.end()
    write("showcase", theme, s)


STACK = [
    ("languages", ["JavaScript", "Python", "Java", "Kotlin", "C", "PHP", "SQL"]),
    ("frameworks", ["React", "CSS", "Spring Boot", "Django"]),
    ("data · deploy", ["MySQL", "Vercel", "Render"]),
    ("tooling", ["Claude Code", "GitHub", "VS Code", "IntelliJ IDEA", "PyCharm", "Postman"]),
    ("design", ["Figma", "Canva"]),
    ("collab", ["Discord", "Microsoft Teams", "Trello"]),
]
CERTS = [("2026", "Java Object-Oriented Programming", "Codechum"),
         ("2025", "C Programming 1", "Codechum"),
         ("2026", "11 badges — data, web dev, project mgmt", "IBM SkillsBuild")]


def skills(t, theme):
    row_h = 42
    top = 128
    certs_top = top + len(STACK) * row_h + 30
    cert_h = 70 + len(CERTS) * 28
    H = certs_top - 8 + cert_h + P
    s = Svg(H, "Kel's stack — languages, frameworks, data, tooling, design, collaboration — and certifications")
    section_card(s, t, "03", "stack", "25 tools · build · learn · ship", title="Tools I build with.")
    for i, (lab, items) in enumerate(STACK):
        y = top + i * row_h
        s.rise()
        s.text(P, y + 20, f"{i+1:02d}", "mono", 10, t["g400"], tracking=1)
        s.text(P + 30, y + 20, lab, "mono", 10, t["g500"], tracking=1, upper=True)
        x = P + 180
        for it in items:
            w = measure(it, "sans", 13) + 26
            s.add(f'<rect x="{x+.5:.1f}" y="{y+3.5}" width="{w-1:.1f}" height="26" rx="8" '
                  f'fill="{t["g50"]}" stroke="{t["g200"]}"/>')
            s.text(x + 13, y + 21, it, "sans", 13, t["ink"])
            x += w + 7
        s.end()
    s.rise()
    card(s, t, P, certs_top - 8, W - 2 * P, cert_h, r=12, fill=t["g50"])
    s.text(P + 20, certs_top + 20, "certifications", "pixel", 14, t["g400"])
    s.text(W - P - 20, certs_top + 20, "13 total · verified on credly ↗", "mono", 9.5, t["g400"],
           anchor="end", tracking=1, upper=True)
    for i, (yr, name, issuer) in enumerate(CERTS):
        y = certs_top + 54 + i * 28
        s.text(P + 20, y, yr, "mono", 10, t["g400"], tracking=1)
        s.text(P + 180, y, name, "sans", 13.5, t["ink"])
        s.text(W - P - 20, y, issuer, "mono", 9.5, t["g500"], anchor="end", tracking=1, upper=True)
    s.end()
    write("skills-matrix", theme, s)


def header_card(name, num, label, right, sub, theme, t):
    H = 120 if sub else 84
    s = Svg(H, f"{num} — {label}")
    section_card(s, t, num, label, right)
    if sub:
        s.rise()
        s.text(P, 100, sub, "sans", 15, t["g500"])
        s.end()
    write(name, theme, s)


def connect_portfolio(t, theme):
    H = 120
    s = Svg(H, "Visit Kel's full portfolio at zarcz.vercel.app")
    card(s, t, 0, 0, W, H, fill=t["card"], inset=True)
    halftone(s, t, "cp", 1, 1, W - 2, H - 2, cell=6, cx=1.0, cy=0.5, r=0.45)
    s.rise()
    s.text(32, 46, "portfolio", "mono", 10, t["g400"], tracking=1, upper=True)
    s.text(30, 88, "zarcz.vercel.app", "pixel", 34, t["ink"])
    ax = 30 + measure("zarcz.vercel.app ", "pixel", 34)
    s.add(f'<g class="nudge">')
    s.text(ax, 88, "↗", "pixel", 34, t["ink"])
    s.add("</g>")
    s.end()
    write("connect-portfolio", theme, s)


BUTTONS = [
    ("email", "Email", "jmarcenal646@gmail.com", "→"),
    ("linkedin", "LinkedIn", "john-michael-arcenal", "↗"),
    ("resume", "Resume", "download the pdf", "↓"),
    ("credly", "Credly", "verified badges", "↗"),
    ("github", "GitHub", "@Zarczx", "↗"),
    ("facebook", "Facebook", "jm.arcenal.969", "↗"),
]


def connect_button(t, theme, key, label, value, arrow):
    with Width(410):
        H = 84
        s = Svg(H, f"{label} — {value}")
        card(s, t, 0, 0, W, H, r=12)
        s.text(24, 34, label, "mono", 10, t["g400"], tracking=1, upper=True)
        s.text(24, 62, value, "sans-semi", 17, t["ink"], tracking=-0.2)
        s.add('<g class="nudge">')
        s.text(W - 24, 62, arrow, "mono", 18, t["g500"], anchor="end")
        s.add("</g>")
        write(f"connect-{key}", theme, s)


def footer(t, theme):
    H = 200
    s = Svg(H, "Kel Arcenal — building on the web, on mobile and with generative AI, from Cebu City")
    card(s, t, 0, 0, W, H)
    s.defs.append(f'<clipPath id="ftc"><rect x="1" y="1" width="{W-2}" height="{H-2}" rx="15"/></clipPath>')
    s.add('<g clip-path="url(#ftc)">')
    halftone(s, t, "ft", 0, 132, W, 68, fade="linear")
    s.add("</g>")
    s.rise()
    s.text(W / 2, 64, "Kel Arcenal", "pixel", 30, t["ink"], anchor="middle")
    s.text(W / 2, 94, "thanks for scrolling — let's build something", "mono", 11, t["g500"],
           anchor="middle", tracking=1, upper=True)
    s.text(W / 2, 120, "zarcz.vercel.app ↗  ·  cebu city, ph  ·  © 2026", "mono", 10, t["g400"],
           anchor="middle", tracking=1, upper=True)
    s.end()
    write("footer", theme, s)


def main():
    for theme, t in THEMES.items():
        hero(t, theme)
        profile_pill(t, theme)
        typing(t, theme)
        about(t, theme)
        showcase(t, theme)
        skills(t, theme)
        header_card("metrics-header", "04", "telemetry", "contribution velocity · streak", None, theme, t)
        header_card("contribution-header", "05", "contributions", "the last twelve months", None, theme, t)
        header_card("connect-header", "06", "connect", "email · linkedin · resume",
                    "Say hi — email is the fastest way to reach me.", theme, t)
        connect_portfolio(t, theme)
        for key, label, value, arrow in BUTTONS:
            connect_button(t, theme, key, label, value, arrow)
        footer(t, theme)


if __name__ == "__main__":
    main()
