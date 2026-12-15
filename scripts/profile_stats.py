"""Generate both GitHub profile charts using authenticated gh and the standard library."""

from datetime import date, datetime, timedelta, timezone
from html import escape
import json
import math
from pathlib import Path
import random
import subprocess
from xml.etree import ElementTree

USER = "Dregen-Yor"
ASSETS = Path(__file__).resolve().parents[1] / "assets"
DAYS = 30

THEMES = {
    "dark": {
        "bg": "#070b12",
        "border": "#1c2636",
        "muted": "#b3bfd0",
        "value": "#fffaf2",
        "gold": "#ffdaa1",
        "label": "#ffdaa1",
        "leader": "#cdad85",
        "amber_glow": "#ffac5f",
        "ice_glow": "#92badf",
        "core_glow": "#fff1be",
        "amber_outer_opacity": ".25",
        "amber_inner_opacity": ".5",
        "core_opacity": "1",
        "star_halo_scale": 1.72,
        "dust_layers": [
            ("#bedaff", 1, 0.5),
            ("#f6b771", 1.6, 0.5),
            ("#fff1c6", 1.2, 0.72),
            ("#f8c287", 2, 0.3),
        ],
        "star_top": "#fff6d6",
        "star_other": "#d3ebff",
        "star_core": "#fff",
        "grid": "#94a5b2",
        "grid_opacity": ".32",
        "area_top": "#edbd80",
        "area_bottom": "#131c27",
        "area_opacity": ".52",
        "line": "#ffcd8d",
        "trace": "white",
        "dot": "#ffdaa1",
        "peak_halo": "#ffcd8d",
        "peak_opacity": ".28",
    },
    "light": {
        "bg": "#faf9f6",
        "border": "#dadde4",
        "muted": "#546072",
        "value": "#141b26",
        "gold": "#945616",
        "label": "#7a430d",
        "leader": "#b88a52",
        "amber_glow": "#d49448",
        "ice_glow": "#5a80a8",
        "core_glow": "#e2b06b",
        "amber_outer_opacity": ".11",
        "amber_inner_opacity": ".20",
        "core_opacity": ".36",
        "star_halo_scale": 1.28,
        "dust_layers": [
            ("#567498", 0.75, 0.34),
            ("#a66724", 1.0, 0.38),
            ("#cfa064", 0.85, 0.44),
            ("#3b2d26", 1.15, 0.18),
        ],
        "star_top": "#8c4c0e",
        "star_other": "#254b75",
        "star_core": "#fffcf7",
        "grid": "#9aa4b2",
        "grid_opacity": ".36",
        "area_top": "#c8863c",
        "area_bottom": "#faf9f6",
        "area_opacity": ".30",
        "line": "#945616",
        "trace": "#e8ae58",
        "dot": "#945616",
        "peak_halo": "#c8863c",
        "peak_opacity": ".26",
    },
}


def query(fields):
    document = f'query {{user(login:"{USER}") {{ {fields} }} }}'
    data = subprocess.check_output(["gh", "api", "graphql", "-f", f"query={document}"])
    return json.loads(data)["data"]["user"]


def fetch(today):
    # The default calendar covers the last year, including the previous December in January.
    user = query("""
        contributionsCollection {
          contributionYears
          contributionCalendar { weeks { contributionDays { date contributionCount } } }
        }
        pullRequests { totalCount }
        issues { totalCount }
    """)
    collection = user["contributionsCollection"]
    counts = {
        date.fromisoformat(day["date"]): day["contributionCount"]
        for week in collection["contributionCalendar"]["weeks"]
        for day in week["contributionDays"]
    }
    # Fail on missing dates instead of publishing zeroes after a partial API response.
    recent = [(d, counts[d]) for d in (today - timedelta(days=i) for i in reversed(range(DAYS)))]
    years = collection["contributionYears"]
    # Use the calendar's credited commits rather than the commit search index.
    by_year = [
        f'y{year}: contributionsCollection(from:"{year}-01-01T00:00:00Z", '
        f'to:"{year}-12-31T23:59:59Z") {{ totalCommitContributions }}'
        for year in years
    ]
    totals = query("\n".join(by_year)) if years else {}
    repos = []
    cursor = None
    while True:
        page = query(f"""
            repositories(first:100, after:{json.dumps(cursor)}, privacy:PUBLIC,
                         ownerAffiliations:[OWNER], isFork:false) {{
              nodes {{ name stargazerCount }}
              pageInfo {{ hasNextPage endCursor }}
            }}
        """)["repositories"]
        repos.extend((repo["name"], repo["stargazerCount"]) for repo in page["nodes"])
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]

    repos.sort(key=lambda repo: (-repo[1], repo[0].lower()))
    stats = [
        ("Commits", sum(totals[f"y{year}"]["totalCommitContributions"] for year in years)),
        ("Stars", sum(stars for _, stars in repos)),
        ("Pull requests", user["pullRequests"]["totalCount"]),
        ("Issues", user["issues"]["totalCount"]),
    ]
    active = sum(value > 0 for day, value in counts.items() if day.year == today.year and day <= today)
    return repos, stats, active, recent


def svg(height, title, body, theme):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
     viewBox="0 0 960 {height}" width="960" height="{height}" role="img" aria-labelledby="title">
<title id="title">{escape(title)}</title>
<style>
  text {{ font-family: "Times New Roman", Times, "Liberation Serif", serif; fill: {theme["muted"]} }}
  .value {{ fill: {theme["value"]} }}
  .gold {{ fill: {theme["gold"]} }}
  .label {{ fill: {theme["label"]}; stroke: {theme["bg"]}; stroke-width: 4; paint-order: stroke }}
  @media (prefers-reduced-motion: no-preference) {{
    .pulse {{ animation: shine 3s ease-in-out infinite alternate }}
    .slow {{ animation: shine 4.5s ease-in-out -2s infinite alternate }}
    .orbit {{ animation: drift 120s linear infinite; transform-origin: 0 0 }}
    .trace {{ animation: glide 9s linear infinite }}
  }}
  @keyframes shine {{ from {{opacity:.46}} to {{opacity:1}} }}
  @keyframes drift {{ to {{transform:rotate(360deg)}} }}
  @keyframes glide {{ to {{stroke-dashoffset:-1000}} }}
</style>
<defs>
  <clipPath id="card"><rect width="960" height="{height}" rx="10"/></clipPath>
</defs>
<g clip-path="url(#card)">
<rect width="960" height="{height}" rx="10" fill="{theme["bg"]}"/>
{body}
</g>
<rect x="0.5" y="0.5" width="959" height="{height - 1}" rx="10" fill="none" stroke="{theme["border"]}"/>
</svg>
"""


def text(x, y, value, size=21, style="", anchor="start"):
    return (f'<text x="{x:g}" y="{y:g}" font-size="{size}" text-anchor="{anchor}" '
            f'class="{style}">{escape(str(value))}</text>\n')


def halo(name, color):
    return (f'<radialGradient id="{name}"><stop stop-color="{color}"/>'
            f'<stop offset="1" stop-color="{color}" stop-opacity="0"/></radialGradient>\n')


def dust(theme):
    # Fixed seed keeps the sky still between updates. Reuse one arm five times.
    rng = random.Random(3903)
    result = '<g id="arm">\n'
    for color, width, opacity in theme["dust_layers"]:
        d = []
        for _ in range(340):
            r = 18 + rng.random() ** 1.45 * 211
            theta = math.log(r / 25) * 1.3 + rng.triangular(-.7, .7)
            d.append(f"M{r * math.cos(theta):.1f} {r * math.sin(theta):.1f}h{rng.uniform(.6, 2.3):.1f}")
        result += (f'<path stroke="{color}" stroke-width="{width}" opacity="{opacity}" '
                   f'd="{"".join(d)}"/>\n')
    return result + "</g>\n"


def galaxy(repos, stats, active, year, theme):
    s = (
        "<defs>"
        + halo("amber", theme["amber_glow"])
        + halo("ice", theme["ice_glow"])
        + halo("core", theme["core_glow"])
    )
    s += dust(theme) + """<path id="spark" d="M0 -1Q.05 -.07 .92 0Q.05 .07 0 1Q-.05 .07 -.92 0Q-.05 -.07 0 -1"/>
</defs>
<g transform="translate(687 160) rotate(-17) scale(1 .51)">
<circle r="210" fill="url(#amber)" opacity="{amber_outer}"/>
<circle r="97" fill="url(#amber)" opacity="{amber_inner}"/>
<circle r="46" fill="url(#core)" opacity="{core_opacity}"/>
<circle r="14" fill="url(#core)" opacity="{core_opacity}"/>
<g class="orbit">
""".format(
        amber_outer=theme["amber_outer_opacity"],
        amber_inner=theme["amber_inner_opacity"],
        core_opacity=theme["core_opacity"],
    )
    for angle in range(0, 360, 72):
        s += f'<use xlink:href="#arm" transform="rotate({angle})"/>\n'
    s += "</g></g>\n"
    # Reserve four readable label positions for the most starred repositories.
    labels = [
        (765, 90, "L795 52H909", 909, 43, "end"),
        (567, 180, "L534 229H461", 360, 248, "start"),
        (776, 203, "L803 239H910", 908, 259, "end"),
        (632, 121, "L609 72H535", 534, 63, "start"),
    ]
    captions = ""
    placed = []
    for i, (name, stars) in enumerate(repos):
        if i < len(labels):
            x, y, path, tx, ty, anchor = labels[i]
            captions += f'<path d="M{x} {y}{path}" stroke="{theme["leader"]}" fill="none"/>\n'
            captions += text(tx, ty, name if len(name) <= 19 else name[:18] + "…", 19, "label", anchor)
            color, glow = theme["star_top"], "amber"
        else:
            r = 47 + 157 * i / len(repos)
            # Keep faint stars clear of the bright markers and their labels.
            for attempt in range(18):
                theta = i * 2.4 + attempt * .38
                x = 687 + r * math.cos(theta)
                y = 160 + r * (.52 * math.sin(theta) - .25 * math.cos(theta))
                if 66 < y < 228 and all(math.hypot(x - a, y - b) > 26 for a, b in placed):
                    break
            color, glow = theme["star_other"], "ice"
        placed.append((x, y))
        size = min(15, 2.6 + math.sqrt(stars) * 1.9)
        pulse = "pulse" if i % 2 else "slow"
        s += f"""<g transform="translate({x:.1f} {y:.1f})" class="{pulse}">
<title>{escape(name)} · {stars} stars</title>
<circle r="{size * theme['star_halo_scale']:.1f}" fill="url(#{glow})"/>
<use xlink:href="#spark" transform="scale({size:.1f})" fill="{color}"/>
<circle r="{.85 + size / 10:.1f}" fill="{theme["star_core"]}"/>
</g>
"""
    s += captions + text(39, 49, USER, 31, "value gold")
    for i, (label, count) in enumerate(stats):
        x, y = 39 + i % 2 * 179, 115 + i // 2 * 107
        s += text(x, y, count, 56 if count < 100000 else 39, "value") + text(x, y + 30, label)
    s += text(40, 302, f"{active} active day{'s' if active != 1 else ''} in {year}", 20, "gold")
    s += text(911, 302, f"{len(repos)} public repos  /  one star per repo", 19, anchor="end")
    return svg(330, USER + " · " + ", ".join(f"{n} {k}" for k, n in stats), s, theme)


def contributions(days, theme):
    total = sum(n for _, n in days)
    active = sum(n > 0 for _, n in days)
    peak = max(n for _, n in days)
    scale = max(2, peak)
    s = f"""<defs>
<linearGradient id="copper" x2="0" y2="1">
  <stop stop-color="{theme["area_top"]}"/><stop offset="1" stop-color="{theme["area_bottom"]}"/>
</linearGradient>
</defs>
"""
    s += text(39, 43, f"{total} contribution{'s' if total != 1 else ''} in the last {len(days)} days", 31, "value")
    s += text(920, 43, f"{active} active day{'s' if active != 1 else ''}", 21, "gold", "end")
    for y in (98, 148, 198):
        s += (f'<path d="M48 {y}H912" stroke="{theme["grid"]}" '
              f'stroke-dasharray="2 5" opacity="{theme["grid_opacity"]}"/>\n')

    line, marks = "", ""
    dx = 864 / (len(days) - 1)
    for i, (day, count) in enumerate(days):
        x, y = 48 + i * dx, 198 - 100 * count / scale
        if not i:
            line = f"M{x:.1f} {y:.1f}"
        else:
            # Horizontal tangents interpolate each pair without inventing negative values.
            mid = x - dx / 2
            line += f"C{mid:.1f} {prev:.1f} {mid:.1f} {y:.1f} {x:.1f} {y:.1f}"
        prev = y
        radius = 4 if count else 2
        marks += (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius}" fill="{theme["dot"]}">'
                  f'<title>{day}: {count}</title></circle>\n')
        if count == peak and peak:
            marks += (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="10" fill="{theme["peak_halo"]}" '
                      f'fill-opacity="{theme["peak_opacity"]}" class="pulse"/>\n')
        if count and (active <= 8 or count == peak):
            marks += text(x, y - 15, count, 19, "value", "middle")
        if i in (0, 7, 14, 21, len(days) - 1):
            marks += text(x, 236, f"{day:%b} {day.day}", 19, anchor="middle")
    s += f"""<path d="{line}V200H48Z" fill="url(#copper)" opacity="{theme["area_opacity"]}"/>
<path d="{line}" fill="none" stroke="{theme["line"]}" stroke-width="2.4"/>
<path d="{line}" fill="none" stroke="{theme["trace"]}" stroke-width="3" pathLength="1000"
      stroke-dasharray="25 975" class="trace"/>
"""
    return svg(260, f"Daily GitHub contributions from {days[0][0]} to {days[-1][0]}", s + marks, theme)


if __name__ == "__main__":
    today = datetime.now(timezone.utc).date()
    repos, stats, active, recent = fetch(today)
    charts = {}
    for name, theme in THEMES.items():
        suffix = "" if name == "dark" else f"-{name}"
        charts[f"galaxy{suffix}.svg"] = galaxy(repos, stats, active, today.year, theme)
        charts[f"contributions{suffix}.svg"] = contributions(recent, theme)
    for content in charts.values():
        ElementTree.fromstring(content)
    for name, content in charts.items():
        (ASSETS / name).write_text(content, encoding="utf-8")
