#!/usr/bin/env python3
"""Generate the README charts (assets/*.svg) from the public GitHub API.

Standard library only, no API key. Every number is fetched before anything is
written: if a request fails, the script stops and the current charts are kept.

Usage: python3 scripts/generate_charts.py
"""
import json
import urllib.parse
import urllib.request
from collections import Counter
from html import escape
from pathlib import Path

USER = "Estemobs"
API = "https://api.github.com"
ASSETS = Path(__file__).resolve().parent.parent / "assets"
TOP_LANGUAGES = 6

WIDTH = 495
FONT = "-apple-system, 'Segoe UI', 'Noto Sans', Helvetica, Arial, sans-serif"
STYLE = f"""<style>
    text {{ font-family: {FONT}; }}
    .title {{ font-size: 16px; font-weight: 600; fill: #e6edf3; }}
    .value {{ font-size: 22px; font-weight: 600; fill: #e6edf3; }}
    .name {{ font-size: 13px; fill: #e6edf3; }}
    .label {{ font-size: 12px; fill: #9198a1; }}
  </style>"""


def get(path: str):
    req = urllib.request.Request(API + path, headers={
        "Accept": "application/vnd.github+json", "User-Agent": "readme-charts"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.load(resp)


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


def card(title: str, height: int, summary: str, body: list[str]) -> str:
    lines = "\n  ".join(body)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" viewBox="0 0 {WIDTH} {height}" role="img" aria-label="{escape(f'{title}: {summary}')}">
  {STYLE}
  <rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{height - 1}" rx="6" fill="#0d1117" stroke="#30363d"/>
  <text x="24" y="34" class="title">{escape(title)}</text>
  {lines}
</svg>
"""


def render_stats(stats: list[tuple[str, int]]) -> str:
    body = []
    for i, (label, value) in enumerate(stats):
        x, y = 24 + (i % 3) * 155, 74 + (i // 3) * 58
        body.append(f'<text x="{x}" y="{y}" class="value">{value:,}</text>')
        body.append(f'<text x="{x}" y="{y + 19}" class="label">{escape(label)}</text>')
    return card("GitHub stats", 172, ", ".join(f"{v:,} {k.lower()}" for k, v in stats), body)


def render_languages(shares: list[tuple[str, float]]) -> str:
    left, right = 124, 424
    scale = (right - left) / max(share for _, share in shares)
    body = []
    for i, (name, share) in enumerate(shares):
        y = 64 + i * 24
        color = "#6e7681" if name == "Other" else "#338ced"
        # Square on the baseline, rounded at the data end.
        w = max(share * scale, 2)
        r = min(4, w / 2)
        body.append(f'<text x="24" y="{y}" class="name">{escape(name)}</text>')
        body.append(f'<path d="M{left} {y - 10}h{w - r:.1f}a{r:.1f} {r:.1f} 0 0 1 {r:.1f} {r:.1f}'
                    f'v{12 - 2 * r:.1f}a{r:.1f} {r:.1f} 0 0 1 -{r:.1f} {r:.1f}h-{w - r:.1f}z" fill="{color}"/>')
        body.append(f'<text x="471" y="{y}" class="label" text-anchor="end">{share:.1f}%</text>')
    return card("Most used languages", 64 + len(shares) * 24,
                ", ".join(f"{n} {s:.1f}%" for n, s in shares), body)


def main() -> None:
    repos = fetch_repos()
    charts = {
        "stats.svg": render_stats(fetch_stats(repos)),
        "languages.svg": render_languages(language_shares(fetch_languages(repos))),
    }
    ASSETS.mkdir(exist_ok=True)
    for name, svg in charts.items():
        (ASSETS / name).write_text(svg, encoding="utf-8")
        print(f"assets/{name} written")


if __name__ == "__main__":
    main()
