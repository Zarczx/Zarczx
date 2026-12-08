#!/usr/bin/env python3
"""Draw Kel's contribution-velocity graph (last 31 days) as animated SVGs.

Runs in the `contribution graphs` workflow. Reads the public contribution
calendar through the GitHub GraphQL API (GITHUB_TOKEN) and writes
<out>/activity-graph-dark.svg and <out>/activity-graph-light.svg in the
same monochrome, pure-black style as the hand-authored README assets.

Usage: GITHUB_TOKEN=... python3 activity_graph.py <login> <out_dir>
       python3 activity_graph.py --sample <out_dir>   # offline preview
"""
import base64
import datetime as dt
import json
import os
import random
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
MONO = base64.b64encode((HERE / "geist-mono-subset.woff2").read_bytes()).decode()
PIXEL = base64.b64encode((HERE / "geist-pixel-subset.woff2").read_bytes()).decode()

THEMES = {
    "dark": dict(card="#0a0a0a", ink="#f4f4f5", g200="#232327", g300="#34343a",
                 g400="#8a8a92", g500="#a0a0a8", area=0.16),
    "light": dict(card="#ffffff", ink="#0a0a0a", g200="#e9e9e9", g300="#d4d4d4",
                  g400="#a3a3a3", g500="#737373", area=0.08),
}
W, H = 840, 330
L, R, T, B = 64, 32, 96, 52  # plot margins
DAYS = 31

QUERY = """query($login:String!){user(login:$login){contributionsCollection{
contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}"""


def fetch(login):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}",
                 "Content-Type": "application/json", "User-Agent": "profile-readme"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(f"GraphQL error: {data['errors']}")
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    days = [(d["date"], d["contributionCount"]) for w in weeks for d in w["contributionDays"]]
    return days[-DAYS:]


def sample():
    today = dt.date.today()
    rnd = random.Random(7)
    return [((today - dt.timedelta(days=DAYS - 1 - i)).isoformat(), max(0, int(rnd.gauss(3, 3))))
            for i in range(DAYS)]


def nice_max(v):
    for m in (4, 8, 12, 16, 20, 30, 40, 60, 80, 100, 150, 200):
        if v <= m:
            return m
    return v


def render(days, t):
    counts = [c for _, c in days]
    ymax = nice_max(max(counts + [1]))
    pw, ph = W - L - R, H - T - B
    pts = [(L + i * pw / (len(days) - 1), T + ph - c / ymax * ph) for i, c in enumerate(counts)]
    line = " ".join(f"{'M' if i == 0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y) in enumerate(pts))
    area = line + f" L{pts[-1][0]:.1f},{T+ph} L{pts[0][0]:.1f},{T+ph} Z"
    total = sum(counts)
    peak = max(counts)
    o = []
    o.append(f'<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="16" fill="{t["card"]}" stroke="{t["g200"]}"/>')
    o.append(f'<text x="32" y="44" class="px" font-size="20" fill="{t["ink"]}">Contribution velocity</text>')
    o.append(f'<text x="{W-32}" y="44" class="mono up" font-size="10" fill="{t["g400"]}" text-anchor="end">'
             f'last {DAYS} days · {total} contributions · peak {peak}</text>')
    o.append(f'<line x1="32" y1="64.5" x2="{W-32}" y2="64.5" stroke="{t["g200"]}"/>')
    for k in range(5):
        v = ymax * k / 4
        y = T + ph - ph * k / 4
        o.append(f'<line x1="{L}" y1="{y:.1f}" x2="{W-R}" y2="{y:.1f}" stroke="{t["g200"]}" '
                 f'stroke-dasharray="{"0" if k == 0 else "2 4"}"/>')
        o.append(f'<text x="{L-12}" y="{y+3.5:.1f}" class="mono" font-size="10" fill="{t["g400"]}" '
                 f'text-anchor="end">{v:g}</text>')
    for i, (d, _) in enumerate(days):
        if i % 5 == 0 or i == len(days) - 1:
            day = dt.date.fromisoformat(d)
            o.append(f'<text x="{pts[i][0]:.1f}" y="{T+ph+24}" class="mono up" font-size="9.5" '
                     f'fill="{t["g400"]}" text-anchor="{"end" if i == len(days) - 1 else "middle"}">{day.strftime("%b %d")}</text>')
    o.append(f'<defs><linearGradient id="ag" x1="0" y1="0" x2="0" y2="1">'
             f'<stop offset="0" stop-color="{t["ink"]}" stop-opacity="{t["area"]*2}"/>'
             f'<stop offset="1" stop-color="{t["ink"]}" stop-opacity="0"/></linearGradient></defs>')
    o.append(f'<path class="area" d="{area}" fill="url(#ag)"/>')
    o.append(f'<path class="line" d="{line}" pathLength="1" fill="none" stroke="{t["ink"]}" '
             f'stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round"/>')
    for i, (x, y) in enumerate(pts):
        delay = 0.3 + 1.6 * i / len(pts)
        o.append(f'<circle class="pt" style="animation-delay:{delay:.2f}s" cx="{x:.1f}" cy="{y:.1f}" r="2.6" '
                 f'fill="{t["card"]}" stroke="{t["ink"]}" stroke-width="1.4"/>')
    # pulsing marker on today
    x, y = pts[-1]
    o.append(f'<circle class="pulse" cx="{x:.1f}" cy="{y:.1f}" r="7" fill="none" stroke="{t["ink"]}" stroke-opacity=".4"/>')
    css = f"""
@font-face{{font-family:'Geist Mono';src:url(data:font/woff2;base64,{MONO}) format('woff2');}}
@font-face{{font-family:'Geist Pixel';src:url(data:font/woff2;base64,{PIXEL}) format('woff2');}}
.mono{{font-family:'Geist Mono',ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}}
.px{{font-family:'Geist Pixel','Geist Mono',ui-monospace,monospace}}
.up{{text-transform:uppercase;letter-spacing:1px}}
.line{{stroke-dasharray:1;stroke-dashoffset:1;animation:draw 2s cubic-bezier(.16,1,.3,1) .2s forwards}}
@keyframes draw{{to{{stroke-dashoffset:0}}}}
.area{{opacity:0;animation:fade 1.2s ease-out 1s forwards}}
@keyframes fade{{to{{opacity:1}}}}
.pt{{opacity:0;animation:fade .4s ease-out forwards}}
.pulse{{animation:pulse 1.8s ease-in-out infinite}}
@keyframes pulse{{0%,100%{{opacity:1}}50%{{opacity:.15}}}}
@media (prefers-reduced-motion: reduce){{.line,.area,.pt,.pulse{{animation:none;opacity:1;stroke-dashoffset:0}}}}
"""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
            f'role="img" aria-label="Contribution velocity, last {DAYS} days: {total} contributions">'
            f'<title>Contribution velocity — last {DAYS} days</title><style>{css}</style>'
            + "".join(o) + "</svg>\n")


def main():
    if sys.argv[1] == "--sample":
        days, out = sample(), Path(sys.argv[2])
    else:
        days, out = fetch(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    for name, t in THEMES.items():
        (out / f"activity-graph-{name}.svg").write_text(render(days, t))
    print(f"wrote {len(days)} days, {sum(c for _, c in days)} contributions to {out}")


if __name__ == "__main__":
    main()
