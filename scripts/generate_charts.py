#!/usr/bin/env python3
"""Generate the README charts (assets/*.svg) from public GitHub data.

Standard library only, no API key. Every number is fetched before anything is
written: if a request fails, the script stops and the current charts are kept.

Usage: python3 scripts/generate_charts.py
"""
import json
import math
import re
import urllib.parse
import urllib.request
from collections import Counter
from datetime import date
from html import escape
from pathlib import Path

USER = "Estemobs"
API = "https://api.github.com"
ASSETS = Path(__file__).resolve().parent.parent / "assets"
TOP_LANGUAGES = 6

WIDE, HALF, HALF_HEIGHT = 846, 415, 216
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
BLUE, GRAY = "#338ced", "#6e7681"
# One fixed colour per language, so that a change of rank never repaints them.
LANGUAGE_COLORS = {
    "Go": "#338ced", "Python": "#e76624", "HTML": "#00a888", "JavaScript": "#d28e05",
    "Rust": "#e24d8b", "Shell": "#0aac23", "Java": "#9887ef",
}
SPARE_COLOR = "#eb6263"
# Octicons (MIT), https://github.com/primer/octicons
ICONS = {
    "Commits": "M11.93 8.5a4.002 4.002 0 0 1-7.86 0H.75a.75.75 0 0 1 0-1.5h3.32a4.002 4.002 0 0 1 7.86 0h3.32a.75.75 0 0 1 0 1.5Zm-1.43-.75a2.5 2.5 0 1 0-5 0 2.5 2.5 0 0 0 5 0Z",
    "Pull requests": "M1.5 3.25a2.25 2.25 0 1 1 3 2.122v5.256a2.251 2.251 0 1 1-1.5 0V5.372A2.25 2.25 0 0 1 1.5 3.25Zm5.677-.177L9.573.677A.25.25 0 0 1 10 .854V2.5h1A2.5 2.5 0 0 1 13.5 5v5.628a2.251 2.251 0 1 1-1.5 0V5a1 1 0 0 0-1-1h-1v1.646a.25.25 0 0 1-.427.177L7.177 3.427a.25.25 0 0 1 0-.354ZM3.75 2.5a.75.75 0 1 0 0 1.5.75.75 0 0 0 0-1.5Zm0 9.5a.75.75 0 1 0 0 1.5.75.75 0 0 0 0-1.5Zm8.25.75a.75.75 0 1 0 1.5 0 .75.75 0 0 0-1.5 0Z",
    "Issues": "M8 9.5a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3Z M8 0a8 8 0 1 1 0 16A8 8 0 0 1 8 0ZM1.5 8a6.5 6.5 0 1 0 13 0 6.5 6.5 0 0 0-13 0Z",
    "Repositories": "M2 2.5A2.5 2.5 0 0 1 4.5 0h8.75a.75.75 0 0 1 .75.75v12.5a.75.75 0 0 1-.75.75h-2.5a.75.75 0 0 1 0-1.5h1.75v-2h-8a1 1 0 0 0-.714 1.7.75.75 0 1 1-1.072 1.05A2.495 2.495 0 0 1 2 11.5Zm10.5-1h-8a1 1 0 0 0-1 1v6.708A2.486 2.486 0 0 1 4.5 9h8ZM5 12.25a.25.25 0 0 1 .25-.25h3.5a.25.25 0 0 1 .25.25v3.25a.25.25 0 0 1-.4.2l-1.45-1.087a.249.249 0 0 0-.3 0L5.4 15.7a.25.25 0 0 1-.4-.2Z",
    "Stars": "M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279l-3.046 2.97.719 4.192a.751.751 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25Zm0 2.445L6.615 5.5a.75.75 0 0 1-.564.41l-3.097.45 2.24 2.184a.75.75 0 0 1 .216.664l-.528 3.084 2.769-1.456a.75.75 0 0 1 .698 0l2.77 1.456-.53-3.084a.75.75 0 0 1 .216-.664l2.24-2.183-3.096-.45a.75.75 0 0 1-.564-.41L8 2.694Z",
    "Followers": "M2 5.5a3.5 3.5 0 1 1 5.898 2.549 5.508 5.508 0 0 1 3.034 4.084.75.75 0 1 1-1.482.235 4 4 0 0 0-7.9 0 .75.75 0 0 1-1.482-.236A5.507 5.507 0 0 1 3.102 8.05 3.493 3.493 0 0 1 2 5.5ZM11 4a3.001 3.001 0 0 1 2.22 5.018 5.01 5.01 0 0 1 2.56 3.012.749.749 0 0 1-.885.954.752.752 0 0 1-.549-.514 3.507 3.507 0 0 0-2.522-2.372.75.75 0 0 1-.574-.73v-.352a.75.75 0 0 1 .416-.672A1.5 1.5 0 0 0 11 5.5.75.75 0 0 1 11 4Zm-5.5-.5a2 2 0 1 0-.001 3.999A2 2 0 0 0 5.5 3.5Z",
}
FONT = "-apple-system, 'Segoe UI', 'Noto Sans', Helvetica, Arial, sans-serif"
STYLE = f"""<style>
    text {{ font-family: {FONT}; }}
    .title {{ font-size: 16px; font-weight: 600; fill: #e6edf3; }}
    .value {{ font-size: 20px; font-weight: 600; fill: #e6edf3; }}
    .number {{ font-size: 13px; font-weight: 600; fill: #e6edf3; }}
    .tick {{ font-size: 11px; fill: #9198a1; }}
    .name {{ font-size: 13px; fill: #e6edf3; }}
    .label {{ font-size: 12px; fill: #9198a1; }}
  </style>"""


def get(path: str):
    req = urllib.request.Request(API + path, headers={
        "Accept": "application/vnd.github+json", "User-Agent": "readme-charts"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.load(resp)


def fetch_contributions() -> list[tuple[date, int]]:
    """Contributions per day over the last year, from the public profile calendar."""
    req = urllib.request.Request(f"https://github.com/users/{USER}/contributions",
                                 headers={"User-Agent": "readme-charts"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        html = resp.read().decode()
    days = dict(re.findall(r'data-date="([\d-]+)" id="([^"]+)"', html))
    tips = dict(re.findall(r'<tool-tip[^>]* for="([^"]+)"[^>]*>(No|[\d,]+) contribution', html))
    result = sorted((date.fromisoformat(day), 0 if tips[i] == "No" else int(tips[i].replace(",", "")))
                    for day, i in days.items() if i in tips)
    if len(result) < 364 or len(result) != len(days):
        raise RuntimeError("unexpected contribution calendar format")
    return result


def count(kind: str, query: str) -> int:
    result = get(f"/search/{kind}?q={urllib.parse.quote(query)}&per_page=1")
    if result.get("incomplete_results"):
        raise RuntimeError(f"incomplete search results for {query!r}")
    return result["total_count"]


def fetch_repos() -> list[dict]:
    """Public repositories, without forks."""
    repos, page = [], 1
    while True:
        batch = get(f"/users/{USER}/repos?per_page=100&page={page}")
        repos += [r for r in batch if not r["fork"]]
        if len(batch) < 100:
            return repos
        page += 1


def fetch_stats(repos: list[dict]) -> list[tuple[str, int]]:
    return [
        ("Commits", count("commits", f"author:{USER}")),
        ("Pull requests", count("issues", f"author:{USER} type:pr")),
        ("Issues", count("issues", f"author:{USER} type:issue")),
        ("Repositories", len(repos)),
        ("Stars", sum(r["stargazers_count"] for r in repos)),
        ("Followers", get(f"/users/{USER}")["followers"]),
    ]


def fetch_languages(repos: list[dict]) -> Counter:
    """Bytes of code per language."""
    total = Counter()
    for repo in repos:
        # No detected language: skip it, the API allows 60 requests per hour.
        if repo["language"]:
            total.update(get(f"/repos/{repo['full_name']}/languages"))
    return total


def language_shares(total: Counter) -> list[tuple[str, float]]:
    size = sum(total.values())
    if not size:
        raise RuntimeError("no language data")
    shares = [(name, 100 * n / size) for name, n in total.most_common(TOP_LANGUAGES)]
    rest = 100 - sum(share for _, share in shares)
    return shares + [("Other", rest)] if len(total) > TOP_LANGUAGES else shares


def card(title: str, width: int, height: int, summary: str, body: list[str]) -> str:
    lines = "\n  ".join(body)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(f'{title}: {summary}')}">
  {STYLE}
  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="6" fill="#0d1117" stroke="#30363d"/>
  <text x="24" y="34" class="title">{escape(title)}</text>
  {lines}
</svg>
"""


def render_stats(stats: list[tuple[str, int]]) -> str:
    body = []
    for i, (label, value) in enumerate(stats):
        y = 65 + i * 25
        body.append(f'<path transform="translate(24 {y - 12})" fill="{BLUE}" d="{ICONS[label]}"/>')
        body.append(f'<text x="52" y="{y}" class="name">{escape(label)}</text>')
        body.append(f'<text x="{HALF - 24}" y="{y}" class="number" text-anchor="end">{value:,}</text>')
        if i < len(stats) - 1:
            body.append(f'<path d="M52 {y + 8.5}H{HALF - 24}" stroke="#21262d"/>')
    return card("GitHub stats", HALF, HALF_HEIGHT,
                ", ".join(f"{v:,} {k.lower()}" for k, v in stats), body)


def render_languages(shares: list[tuple[str, float]]) -> str:
    cx, cy, radius, stroke, gap = 104, 124, 58, 13, 2
    length = 2 * math.pi * radius
    body, start = [], 0.0
    for i, (name, share) in enumerate(shares):
        color = GRAY if name == "Other" else LANGUAGE_COLORS.get(name, SPARE_COLOR)
        arc = length * share / 100
        body.append(f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="none" stroke="{color}" '
                    f'stroke-width="{stroke}" stroke-dasharray="{max(arc - gap, 1):.2f} {length:.2f}" '
                    f'stroke-dashoffset="{-start:.2f}" transform="rotate(-90 {cx} {cy})"/>')
        start += arc
        y = 65 + i * 22
        body.append(f'<rect x="206" y="{y - 10}" width="10" height="10" rx="2" fill="{color}"/>')
        body.append(f'<text x="224" y="{y}" class="name">{escape(name)}</text>')
        body.append(f'<text x="{HALF - 24}" y="{y}" class="label" text-anchor="end">{share:.1f}%</text>')
    top, share = shares[0]
    body.append(f'<text x="{cx}" y="{cy + 3}" class="value" text-anchor="middle">{share:.0f}%</text>')
    body.append(f'<text x="{cx}" y="{cy + 20}" class="label" text-anchor="middle">{escape(top)}</text>')
    return card("Most used languages", HALF, HALF_HEIGHT,
                ", ".join(f"{n} {s:.1f}%" for n, s in shares), body)


def longest_streak(days: list[tuple[date, int]]) -> int:
    best = run = 0
    for _, n in days:
        run = run + 1 if n else 0
        best = max(best, run)
    return best


def axis_step(peak: int) -> int:
    """Round step that puts the peak within four grid lines."""
    step = 1
    while True:
        for factor in (1, 2, 5):
            if step * factor * 4 >= peak:
                return step * factor
        step *= 10


def render_activity(days: list[tuple[date, int]]) -> str:
    # 52 full weeks ending today, so that the last point is not a partial week.
    recent = days[-364:]
    weeks = [recent[i:i + 7] for i in range(0, 364, 7)]
    totals = [sum(n for _, n in week) for week in weeks]
    step = axis_step(max(totals))
    top_value = step * max(1, math.ceil(max(totals) / step))
    left, right, top, bottom = 52, WIDE - 24, 112, 232

    def px(i: int) -> float:
        return left + i * (right - left) / (len(weeks) - 1)

    def py(value: float) -> float:
        return bottom - value * (bottom - top) / top_value

    figures = [
        ("Contributions", f"{sum(n for _, n in days):,}"),
        ("Active days", f"{sum(1 for _, n in days if n):,}"),
        ("Longest streak", f"{longest_streak(days)} days"),
        ("Best day", f"{max(n for _, n in days):,}"),
    ]
    body = []
    for i, (label, value) in enumerate(figures):
        x = 24 + i * 150
        body.append(f'<text x="{x}" y="66" class="value">{value}</text>')
        body.append(f'<text x="{x}" y="84" class="label">{label}</text>')
    for value in range(0, top_value + 1, step):
        y = py(value)
        body.append(f'<path d="M{left} {y:.1f}H{right}" stroke="{"#30363d" if value == 0 else "#21262d"}"/>')
        body.append(f'<text x="{left - 8}" y="{y + 4:.1f}" class="tick" text-anchor="end">{value}</text>')
    month = weeks[0][0][0].month
    for i, week in enumerate(weeks):
        if week[0][0].month != month:
            month = week[0][0].month
            if px(i) < right - 20:
                body.append(f'<text x="{px(i):.1f}" y="{bottom + 18}" class="tick" '
                            f'text-anchor="middle">{MONTHS[month - 1]}</text>')
    line = "L".join(f"{px(i):.1f} {py(v):.1f}" for i, v in enumerate(totals))
    body.append(f'<defs><linearGradient id="fill" x1="0" y1="0" x2="0" y2="1">'
                f'<stop offset="0" stop-color="{BLUE}" stop-opacity="0.35"/>'
                f'<stop offset="1" stop-color="{BLUE}" stop-opacity="0.02"/></linearGradient></defs>')
    body.append(f'<path d="M{line}L{right} {bottom}L{left} {bottom}Z" fill="url(#fill)"/>')
    body.append(f'<path d="M{line}" fill="none" stroke="{BLUE}" stroke-width="1.75" stroke-linejoin="round"/>')
    body.append(f'<text x="{right}" y="34" class="label" text-anchor="end">per week, last 12 months</text>')
    return card("Activity", WIDE, 268, ", ".join(f"{k.lower()} {v}" for k, v in figures), body)


def main() -> None:
    repos = fetch_repos()
    charts = {
        "activity.svg": render_activity(fetch_contributions()),
        "stats.svg": render_stats(fetch_stats(repos)),
        "languages.svg": render_languages(language_shares(fetch_languages(repos))),
    }
    ASSETS.mkdir(exist_ok=True)
    for name, svg in charts.items():
        (ASSETS / name).write_text(svg, encoding="utf-8")
        print(f"assets/{name} written")


if __name__ == "__main__":
    main()
