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
    "dark": dict(bg="#0c0c0f", ink="#f4f4f5", g50="#18181b", g100="#1e1e22",
                 g200="#2a2a30", g300="#3a3a42", g400="#8a8a92", g500="#a0a0a8",
                 dot="#f4f4f5", dot_a=0.42),
    "light": dict(bg="#ffffff", ink="#0a0a0a", g50="#fafafa", g100="#f5f5f5",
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
@media (prefers-reduced-motion: reduce){.rise,.pulse,.caret{animation:none;opacity:1;transform:none}}
"""
        return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
                f'width="{W}" height="{self.h}" viewBox="0 0 {W} {self.h}" role="img" '
                f'aria-label="{escape(self.title)}">\n<title>{escape(self.title)}</title>\n'
                f'<defs><style>{css}</style>{"".join(self.defs)}</defs>\n'
                + "\n".join(self.parts) + "\n</svg>\n")


# ---------- shared pieces ----------

def halftone(svg, t, pid, x, y, w, h, cell=9, fade="radial", cx=0.85, cy=0.15, r=0.7):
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
    svg.defs.append(grad + f'<mask id="{pid}-m"><rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#{pid}-g)"/></mask>')
    svg.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#{pid}-p)" mask="url(#{pid}-m)"/>')


def card(svg, t, x, y, w, h, r=16, fill=None, inset=False):
    svg.add(f'<rect x="{x+.5}" y="{y+.5}" width="{w-1}" height="{h-1}" rx="{r}" '
            f'fill="{fill or t["bg"]}" stroke="{t["g200"]}"/>')
    if inset:
        svg.add(f'<rect x="{x+5.5}" y="{y+5.5}" width="{w-11}" height="{h-11}" rx="{r-4}" '
                f'fill="none" stroke="{t["g200"]}" stroke-opacity=".6"/>')


def section_header(svg, t, num, name, right, y=34):
    svg.rise()
    svg.text(0, y, f"{num} — {name}", "pixel", 22, t["ink"])
    svg.text(W, y, right, "mono", 10, t["g400"], anchor="end", tracking=1, upper=True)
    svg.add(f'<line x1="0" y1="{y+16.5}" x2="{W}" y2="{y+16.5}" stroke="{t["g200"]}"/>')
    svg.end()


def pill(svg, t, x, y, label, inverted=False, size=9.5):
    label = label.upper()
    tw = measure(label, "mono-med", size, 1)
    w, h = tw + 18, 20
    if inverted:
        svg.add(f'<rect x="{x}" y="{y}" width="{w:.1f}" height="{h}" rx="{h/2}" fill="{t["ink"]}"/>')
        col = t["bg"]
    else:
        svg.add(f'<rect x="{x+.5}" y="{y+.5}" width="{w-1:.1f}" height="{h-1}" rx="{h/2}" '
                f'fill="none" stroke="{t["g300"]}"/>')
        col = t["g500"]
    svg.text(x + 9, y + 13.6, label, "mono-med", size, col, tracking=1)
    return w


def save(name, theme, svg):
    OUT.mkdir(parents=True, exist_ok=True)
    data = svg.render()
    (OUT / f"{name}-{theme}.svg").write_text(data)
    print(f"{name}-{theme}.svg  {len(data)/1024:.1f} KB")


# ---------- sections ----------

def hero(t, theme):
    H = 380
    s = Svg(H, "John Michael Arcenal (Kel) — BSIT student at CIT-U building web, mobile and generative AI projects")
    card(s, t, 0, 0, W, H, fill=t["bg"])
    halftone(s, t, "hero", 1, 72, W - 2, 210, cx=0.95, cy=0.45, r=0.55)
    s.rise()
    s.text(40, 52, "00 — index", "pixel", 14, t["g400"])
    loc = "Cebu City, PH · 2026"
    lw = measure(loc.upper(), "mono", 10, 1)
    s.add(f'<circle class="pulse" cx="{W-40-lw-12:.1f}" cy="48.5" r="3" fill="{t["ink"]}"/>')
    s.text(W - 40, 52, loc, "mono", 10, t["g500"], anchor="end", tracking=1, upper=True)
    s.end()
    s.rise()
    s.text(36, 150, "john michael", "pixel", 72, t["ink"])
    s.text(36, 222, "arcenal", "pixel", 72, t["ink"])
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
    save("hero", theme, s)


def profile_pill(t, theme):
    """Small avatar + domain link pill (like a browser-chrome URL badge)."""
    label = "ZARCZ.VERCEL.APP"
    size = 11
    tw = measure(label + " ↗", "mono-med", size, 1.6)
    h = 40
    w = int(8 + 26 + 12 + 1 + 14 + tw + 18)
    s = Svg(h, "Visit zarcz.vercel.app — Kel Arcenal's portfolio")
    global W
    saved, W = W, w
    s.add(f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="{h/2-.5}" fill="{t["g50"]}" stroke="{t["g300"]}"/>')
    b64 = base64.b64encode(Path(AVATAR).read_bytes()).decode()
    s.defs.append('<clipPath id="av"><circle cx="21" cy="20" r="13"/></clipPath>'
                  '<filter id="mono"><feColorMatrix type="saturate" values="0"/></filter>')
    s.add(f'<image x="8" y="7" width="26" height="26" clip-path="url(#av)" filter="url(#mono)" '
          f'xlink:href="data:image/jpeg;base64,{b64}" href="data:image/jpeg;base64,{b64}"/>')
    s.add(f'<circle cx="21" cy="20" r="13" fill="none" stroke="{t["g300"]}"/>')
    s.add(f'<line x1="46.5" y1="11" x2="46.5" y2="29" stroke="{t["g300"]}"/>')
    s.text(60, 24, label + " ↗", "mono-med", size, t["ink"], tracking=1.6)
    out = s.render()
    W = saved
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"profile-pill-{theme}.svg").write_text(out)
    print(f"profile-pill-{theme}.svg  {len(out)/1024:.1f} KB")


def about(t, theme):
    H = 400
    s = Svg(H, "About Kel — BSIT student at CIT-U, 4 shipped projects, 25 tools, 13 certs and badges")
    section_header(s, t, "01", "about", "who · what · where")
    s.rise()
    intro = ("BSIT student at Cebu Institute of Technology – University. I build websites and "
             "mobile apps — peer-tutoring platforms, soft-skill games, Android trackers — and "
             "lately I spend most of my time on generative AI.")
    for i, l in enumerate(wrap(intro, "sans", 17, 640)):
        s.text(0, 96 + i * 28, l, "sans", 17, t["ink"])
    s.end()
    # stat row — hairlines are the design
    y0, ch = 190, 96
    s.rise()
    s.add(f'<line x1="0" y1="{y0+.5}" x2="{W}" y2="{y0+.5}" stroke="{t["g200"]}"/>')
    s.add(f'<line x1="0" y1="{y0+ch+.5}" x2="{W}" y2="{y0+ch+.5}" stroke="{t["g200"]}"/>')
    stats = [("04", "shipped projects"), ("25", "tools in the stack"),
             ("13", "certs & badges"), ("'28", "class of · cit-u")]
    cw = W / 4
    for i, (v, lab) in enumerate(stats):
        x = i * cw
        if i:
            s.add(f'<line x1="{x+.5:.1f}" y1="{y0}" x2="{x+.5:.1f}" y2="{y0+ch}" stroke="{t["g200"]}"/>')
        s.text(x + (20 if i else 0), y0 + 50, v, "pixel", 38, t["ink"])
        s.text(x + (20 if i else 0), y0 + 76, lab, "mono", 10, t["g400"], tracking=1, upper=True)
    s.end()
    # timeline
    rows = [("aug 2025 — may 2026", "Committee Member, Logistics", "CCS Department · CIT-U"),
            ("2024 — 2028", "BS Information Technology", "Cebu Institute of Technology – University")]
    s.rise()
    for i, (when, role, org) in enumerate(rows):
        y = 330 + i * 42
        s.text(0, y, when, "mono", 10, t["g400"], tracking=1, upper=True)
        s.text(200, y, role, "sans-semi", 15, t["ink"])
        s.text(200 + measure(role, "sans-semi", 15) + 12, y, org, "sans", 14, t["g500"])
        if i == 0:
            s.add(f'<line x1="0" y1="{y+18.5}" x2="{W}" y2="{y+18.5}" stroke="{t["g200"]}" stroke-dasharray="2 4"/>')
    s.end()
    save("about", theme, s)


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
    cw, chh, gap, top = (W - 16) / 2, 168, 16, 74
    H = top + 2 * chh + gap + 8
    s = Svg(H, "Selected work — TutorMatch, eQuest, The Final Compilation, NutriX")
    section_header(s, t, "02", "projects", "selected work · 04 shipped ↗")
    for i, (idx, name, tags, desc) in enumerate(PROJECTS):
        x = (i % 2) * (cw + gap)
        y = top + (i // 2) * (chh + gap)
        s.rise()
        card(s, t, x, y, cw, chh, fill=t["g50"], inset=True)
        s.text(x + 24, y + 38, idx, "pixel", 13, t["g400"])
        px = x + cw - 24
        for tag in reversed(tags):
            tw = measure(tag.upper(), "mono-med", 9.5, 1) + 18
            px -= tw
            pill(s, t, px, y + 24, tag, inverted=(tag == "live"))
            px -= 6
        s.text(x + 24, y + 82, name, "sans-semi", 20, t["ink"], tracking=-0.4)
        for j, l in enumerate(wrap(desc, "sans", 13.5, cw - 48)):
            s.text(x + 24, y + 110 + j * 20, l, "sans", 13.5, t["g500"])
        s.end()
    save("showcase", theme, s)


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
    row_h = 44
    top = 76
    certs_top = top + len(STACK) * row_h + 40
    H = certs_top + 40 + len(CERTS) * 32
    s = Svg(H, "Kel's stack — languages, frameworks, data, tooling, design, collaboration — and certifications")
    section_header(s, t, "03", "stack", "25 tools · daily drivers")
    for i, (lab, items) in enumerate(STACK):
        y = top + i * row_h
        s.rise()
        s.text(0, y + 20, f"{i+1:02d}", "mono", 10, t["g400"], tracking=1)
        s.text(32, y + 20, lab, "mono", 10, t["g500"], tracking=1, upper=True)
        x = 190
        for it in items:
            tw = measure(it, "sans", 13.5)
            w = tw + 26
            s.add(f'<rect x="{x+.5:.1f}" y="{y+3.5}" width="{w-1:.1f}" height="27" rx="8" '
                  f'fill="{t["g50"]}" stroke="{t["g200"]}"/>')
            s.text(x + 13, y + 21.5, it, "sans", 13.5, t["ink"])
            x += w + 8
        s.add(f'<line x1="0" y1="{y+row_h-.5}" x2="{W}" y2="{y+row_h-.5}" stroke="{t["g200"]}" '
              f'stroke-dasharray="2 4"/>')
        s.end()
    s.rise()
    s.text(0, certs_top + 4, "certifications", "pixel", 15, t["g400"])
    s.text(W, certs_top + 4, "13 total · verified on credly", "mono", 10, t["g400"], anchor="end",
           tracking=1, upper=True)
    for i, (yr, name, issuer) in enumerate(CERTS):
        y = certs_top + 40 + i * 32
        s.text(0, y, yr, "mono", 10, t["g400"], tracking=1)
        s.text(190, y, name, "sans", 14, t["ink"])
        s.text(W, y, issuer, "mono", 10, t["g500"], anchor="end", tracking=1, upper=True)
    s.end()
    save("skills-matrix", theme, s)


def header_only(name, num, label, right, sub, theme, t):
    H = 96 if sub else 64
    s = Svg(H, f"{num} — {label}")
    section_header(s, t, num, label, right)
    if sub:
        s.rise()
        s.text(0, 84, sub, "sans", 15, t["g500"])
        s.end()
    save(name, theme, s)


def connect_portfolio(t, theme):
    H = 120
    s = Svg(H, "Visit Kel's full portfolio at zarcz.vercel.app")
    card(s, t, 0, 0, W, H, fill=t["g50"], inset=True)
    halftone(s, t, "cp", 1, 1, W - 2, H - 2, cell=6, cx=1.0, cy=0.5, r=0.45)
    s.rise()
    s.text(32, 46, "portfolio", "mono", 10, t["g400"], tracking=1, upper=True)
    s.text(30, 88, "zarcz.vercel.app ↗", "pixel", 34, t["ink"])
    s.end()
    save("connect-portfolio", theme, s)


BUTTONS = [
    ("email", "Email", "jmarcenal646@gmail.com", "→"),
    ("linkedin", "LinkedIn", "john-michael-arcenal", "↗"),
    ("resume", "Resume", "download the pdf", "↓"),
    ("credly", "Credly", "verified badges", "↗"),
    ("github", "GitHub", "@Zarczx", "↗"),
    ("facebook", "Facebook", "jm.arcenal.969", "↗"),
]


def connect_button(t, theme, key, label, value, arrow):
    global W
    saved, W = W, 410
    H = 84
    s = Svg(H, f"{label} — {value}")
    card(s, t, 0, 0, W, H, r=12, fill=t["g50"])
    s.text(24, 34, label, "mono", 10, t["g400"], tracking=1, upper=True)
    s.text(24, 62, value, "sans-semi", 17, t["ink"], tracking=-0.2)
    s.text(W - 24, 62, arrow, "mono", 18, t["g500"], anchor="end")
    out = s.render()
    W = saved
    (OUT / f"connect-{key}-{theme}.svg").write_text(out)
    print(f"connect-{key}-{theme}.svg  {len(out)/1024:.1f} KB")


def footer(t, theme):
    H = 200
    s = Svg(H, "Kel Arcenal — building on the web, on mobile and with generative AI, from Cebu City")
    s.add(f'<line x1="0" y1=".5" x2="{W}" y2=".5" stroke="{t["g200"]}"/>')
    halftone(s, t, "ft", 0, 132, W, 68, fade="linear")
    s.rise()
    s.text(W / 2, 64, "kel arcenal", "pixel", 30, t["ink"], anchor="middle")
    s.text(W / 2, 94, "thanks for scrolling — let's build something", "mono", 11, t["g500"],
           anchor="middle", tracking=1, upper=True)
    s.text(W / 2, 120, "zarcz.vercel.app ↗  ·  cebu city, ph  ·  © 2026", "mono", 10, t["g400"],
           anchor="middle", tracking=1, upper=True)
    s.end()
    save("footer", theme, s)


def main():
    for theme, t in THEMES.items():
        hero(t, theme)
        profile_pill(t, theme)
        about(t, theme)
        showcase(t, theme)
        skills(t, theme)
        header_only("metrics-header", "04", "telemetry", "contribution velocity · streak",
                    None, theme, t)
        header_only("contribution-header", "05", "contributions", "the last twelve months",
                    None, theme, t)
        header_only("connect-header", "06", "connect", "email · linkedin · resume",
                    "Say hi — email is the fastest way to reach me.", theme, t)
        connect_portfolio(t, theme)
        for key, label, value, arrow in BUTTONS:
            connect_button(t, theme, key, label, value, arrow)
        footer(t, theme)


if __name__ == "__main__":
    main()
