#!/usr/bin/env python3
"""Generate a rabbit-hopping GitHub contribution grid as animated SVGs.

Fetches the public contribution calendar through the GitHub GraphQL API and
writes a light and a dark SVG. A small rabbit hops over every cell, and cells
that have contributions fade out as it passes, then come back for the next loop.

Environment:
  GITHUB_TOKEN  token used for the GraphQL call (the Actions default works)
  GH_USER       GitHub login to read (default: tanisha162)
  OUT_DIR       output folder (default: dist)
  SAMPLE=1      skip the API and use made-up data (for local testing)
"""
import json
import os
import random
import sys
import urllib.request
from pathlib import Path

USER = os.environ.get("GH_USER", "tanisha162")
OUT = Path(os.environ.get("OUT_DIR", "dist"))

CELL, GAP = 12, 3
PITCH = CELL + GAP
LEFT, TOP, BOTTOM = 24, 46, 24
STEP = 0.07      # seconds the rabbit spends per cell
RUN = 0.93       # share of the loop spent hopping, the rest is a short rest

THEMES = {
    "rabbit-contribution-grid": dict(
        bg="#F4FAFF", border="#BAE6FD", text="#0A2A4A", sub="#0077B6",
        palette=["#E1EEF7", "#BAE6FD", "#7DD3FC", "#38BDF8", "#0077B6"],
    ),
    "rabbit-contribution-grid-dark": dict(
        bg="#06111F", border="#0F3A63", text="#E0F2FE", sub="#38BDF8",
        palette=["#0D2238", "#0A4F7C", "#0077B6", "#38BDF8", "#BAE6FD"],
    ),
}

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { contributionCount weekday } }
      }
    }
  }
}
"""


def fetch_calendar():
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("GITHUB_TOKEN is not set")
    body = json.dumps({"query": QUERY, "variables": {"login": USER}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "rabbit-contribution-grid",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.load(resp)
    if payload.get("errors") or not payload.get("data", {}).get("user"):
        sys.exit(f"GraphQL error: {payload.get('errors')}")
    cal = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return cal["weeks"], cal["totalContributions"]


def sample_calendar():
    rnd = random.Random(7)
    weeks, total = [], 0
    for w in range(53):
        days = []
        for d in range(7):
            if w == 52 and d > 2:
                break
            c = rnd.choice([0, 0, 0, 1, 2, 3, 5, 8])
            total += c
            days.append({"contributionCount": c, "weekday": d})
        weeks.append({"contributionDays": days})
    return weeks, total


def rabbit_shapes(stroke):
    return (
        f'<g stroke="{stroke}" stroke-width="1.2" fill="#FFFFFF">'
        '<ellipse cx="-3" cy="-12" rx="2.3" ry="6.5"/>'
        '<ellipse cx="3.2" cy="-12" rx="2.3" ry="6.5"/>'
        '<ellipse cx="0" cy="7" rx="7" ry="5"/>'
        '<ellipse cx="0" cy="0" rx="8" ry="7"/>'
        '</g>'
        '<ellipse cx="-3" cy="-11.5" rx="0.9" ry="4" fill="#7DD3FC"/>'
        '<ellipse cx="3.2" cy="-11.5" rx="0.9" ry="4" fill="#7DD3FC"/>'
        '<circle cx="-3" cy="-1" r="1.2" fill="#06111F"/>'
        '<circle cx="3" cy="-1" r="1.2" fill="#06111F"/>'
        '<ellipse cx="0" cy="2" rx="1.3" ry="0.9" fill="#0077B6"/>'
    )


def build_svg(weeks, total, t):
    by_pos = {}
    for ci, wk in enumerate(weeks):
        for d in wk["contributionDays"]:
            by_pos[(ci, d["weekday"])] = d["contributionCount"]
    cols = len(weeks)
    peak = max(by_pos.values(), default=0) or 1

    # zig-zag route: down one column, up the next
    order = []
    for ci in range(cols):
        rows = [r for r in range(7) if (ci, r) in by_pos]
        if ci % 2:
            rows.reverse()
        order += [(ci, r) for r in rows]
    n = len(order)
    loop = round(n * STEP / RUN, 2)

    def center(ci, ri):
        return LEFT + ci * PITCH + CELL / 2, TOP + ri * PITCH + CELL / 2

    width = LEFT * 2 + cols * PITCH - GAP
    height = TOP + 7 * PITCH - GAP + BOTTOM
    pal = t["palette"]

    cells = []
    for idx, (ci, ri) in enumerate(order):
        count = by_pos[(ci, ri)]
        level = 0 if count == 0 else min(4, -(-count * 4 // peak))
        x = LEFT + ci * PITCH
        y = TOP + ri * PITCH
        rect = f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2.5" fill="{pal[level]}"'
        if count == 0:
            cells.append(rect + "/>")
            continue
        f = idx / n * RUN
        kt = ";".join(f"{v:.4f}" for v in (0, f, f + 0.002, 0.97, 0.975, 1))
        cells.append(
            rect + ">"
            f'<animate attributeName="opacity" values="1;1;0.1;0.1;1;1" keyTimes="{kt}" dur="{loop}s" repeatCount="indefinite"/>'
            "</rect>"
        )

    pts = [center(ci, ri) for ci, ri in order]
    path = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)

    label = f"{total:,} contributions in the last year"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="r-t r-d">
  <title id="r-t">Contribution rabbit</title>
  <desc id="r-d">{label}. A rabbit hops across the contribution grid and nibbles the active days.</desc>
  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="16" fill="{t['bg']}" stroke="{t['border']}"/>
  <g font-family="'Segoe UI', Helvetica, Arial, sans-serif">
    <text x="{LEFT}" y="28" font-size="15" font-weight="700" fill="{t['text']}">Contribution Rabbit</text>
    <text x="{width - LEFT}" y="28" font-size="12" text-anchor="end" fill="{t['sub']}">{label}</text>
  </g>
  {''.join(cells)}
  <g>
    <animateMotion path="{path}" dur="{loop}s" repeatCount="indefinite" calcMode="linear" keyPoints="0;1;1" keyTimes="0;{RUN};1"/>
    <g>
      <animateTransform attributeName="transform" type="translate" values="0 0;0 -4;0 0" dur="0.28s" repeatCount="indefinite"/>
      {rabbit_shapes(t['sub'])}
    </g>
  </g>
</svg>
"""


def main():
    weeks, total = sample_calendar() if os.environ.get("SAMPLE") else fetch_calendar()
    OUT.mkdir(parents=True, exist_ok=True)
    for name, theme in THEMES.items():
        (OUT / f"{name}.svg").write_text(build_svg(weeks, total, theme), encoding="utf-8")
        print(f"wrote {OUT / (name + '.svg')}")


if __name__ == "__main__":
    main()
