"""Draw recent earthquakes near Roorkee as a helicorder-style SVG card (light + dark).

Data: USGS FDSN event service (no API key). Run daily by .github/workflows/quakes.yml.
Usage: python scripts/quakes.py [path/to/saved.geojson]
"""
import json
import math
import random
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

LAT, LON, RADIUS_KM, MIN_MAG, DAYS = 29.87, 77.89, 700, 3.0, 30
IST = timezone(timedelta(hours=5, minutes=30))

THEMES = {
    "light": dict(bg="#fbf8f1", grid="#ece6d8", ink="#2b2b2b", soft="#8a8378", trace="#3a3a3a", hot="#c8553d"),
    "dark": dict(bg="#0d1117", grid="#1b2230", ink="#e6edf3", soft="#7d8590", trace="#9aa4b0", hot="#ff8a65"),
}


def fetch(path=None):
    if path:
        return json.load(open(path))
    start = (datetime.now(timezone.utc) - timedelta(days=DAYS)).strftime("%Y-%m-%d")
    url = ("https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson"
           f"&latitude={LAT}&longitude={LON}&maxradiuskm={RADIUS_KM}"
           f"&minmagnitude={MIN_MAG}&starttime={start}&orderby=time")
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.load(r)


def events(gj):
    out = []
    for f in gj.get("features", []):
        p = f["properties"]
        if p.get("mag") is None:
            continue
        out.append(dict(t=datetime.fromtimestamp(p["time"] / 1000, timezone.utc),
                        mag=float(p["mag"]), place=(p.get("place") or "unknown").strip()))
    return out


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def burst(x0, base, mag, rnd, px_per_s=0.9):
    """A small synthetic seismogram burst whose size grows with magnitude."""
    amp = 6 + (mag - MIN_MAG) * 16
    n = int(22 + mag * 6)
    pts = []
    for i in range(n):
        env = math.exp(-i / (n * 0.28)) * (1 - math.exp(-i / 2.0))
        pts.append(f"L{x0 + i * px_per_s:.1f},{base - amp * env * rnd.uniform(-1, 1):.1f}")
    return "".join(pts)


def render(evs, theme, now):
    c = THEMES[theme]
    W, H = 1000, 250
    x0, x1, base = 40, 960, 150
    t0 = now - timedelta(days=DAYS)
    rnd = random.Random(42)

    def xpos(t):
        return x0 + (x1 - x0) * (t - t0).total_seconds() / (DAYS * 86400)

    evs = sorted(evs, key=lambda e: e["t"])
    # background noise trace with bursts at each event
    d, x = [f"M{x0},{base}"], x0
    for e in evs:
        ex = xpos(e["t"])
        while x < ex:
            x += 3
            d.append(f"L{x:.1f},{base + rnd.uniform(-1.2, 1.2):.1f}")
        d.append(burst(x, base, e["mag"], rnd))
        x += int(22 + e["mag"] * 6) * 0.9
    while x < x1:
        x += 3
        d.append(f"L{min(x, x1):.1f},{base + rnd.uniform(-1.2, 1.2):.1f}")

    ticks = "".join(
        f'<line x1="{xpos(t0 + timedelta(days=k)):.1f}" y1="{base + 40}" x2="{xpos(t0 + timedelta(days=k)):.1f}" y2="{base + 46}" stroke="{c["soft"]}"/>'
        f'<text x="{xpos(t0 + timedelta(days=k)):.1f}" y="{base + 62}" class="s" text-anchor="middle">{(t0 + timedelta(days=k)).astimezone(IST):%d %b}</text>'
        for k in range(0, DAYS + 1, 5))

    top = sorted(evs, key=lambda e: -e["mag"])[:3]
    marks = ""
    for i, e in enumerate(top):
        ex = xpos(e["t"])
        ly = 66 + i * 16
        marks += (f'<line x1="{ex:.1f}" y1="{ly + 4}" x2="{ex:.1f}" y2="{base - 8}" stroke="{c["hot"]}" stroke-dasharray="2 3"/>'
                  f'<circle cx="{ex:.1f}" cy="{ly + 4}" r="2.5" fill="{c["hot"]}"/>'
                  f'<text x="{ex + 6 if ex < 640 else ex - 6:.1f}" y="{ly + 8}" class="lbl" text-anchor="{'start' if ex < 640 else 'end'}">M{e["mag"]:.1f} · {esc(e["place"][:42])}</text>')

    summary = (f"{len(evs)} events of M{MIN_MAG:g}+ within {RADIUS_KM} km of Roorkee in the last {DAYS} days"
               if evs else f"a quiet month: no M{MIN_MAG:g}+ events within {RADIUS_KM} km of Roorkee in {DAYS} days")

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<style>
.h{{font:700 18px Georgia,'Times New Roman',serif;fill:{c["ink"]}}}
.n{{font:italic 14px Georgia,'Times New Roman',serif;fill:{c["soft"]}}}
.s{{font:11px 'Courier New',monospace;fill:{c["soft"]}}}
.lbl{{font:12px 'Courier New',monospace;fill:{c["ink"]}}}
.tr{{fill:none;stroke:{c["trace"]};stroke-width:1;stroke-linejoin:round;
stroke-dasharray:9000;stroke-dashoffset:9000;animation:draw 4s ease-out forwards}}
@keyframes draw{{to{{stroke-dashoffset:0}}}}
</style>
<rect width="{W}" height="{H}" rx="12" fill="{c["bg"]}"/>
<text x="{x0}" y="34" class="h">What the ground did this month</text>
<text x="{x0}" y="54" class="n">{summary}</text>
<line x1="{x0}" y1="{base + 40}" x2="{x1}" y2="{base + 40}" stroke="{c["grid"]}"/>
{ticks}
<path class="tr" d="{"".join(d)}"/>
{marks}
<text x="{x1}" y="{H - 12}" class="s" text-anchor="end">USGS FDSN · updated {now.astimezone(IST):%d %b %Y, %H:%M} IST</text>
</svg>'''


def main():
    now = datetime.now(timezone.utc)
    evs = events(fetch(sys.argv[1] if len(sys.argv) > 1 else None))
    for theme in THEMES:
        with open(f"assets/quakes-{theme}.svg", "w") as f:
            f.write(render(evs, theme, now))
    print(f"{len(evs)} events")


if __name__ == "__main__":
    main()
