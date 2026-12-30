"""Generate AizenIndex's dynamic Obsidian & Gold bento SVG cards from GitHub's API.

Outputs (written into --out-dir, default: assets/generated):
  - snake-card.svg      (wraps Platane/snk/svg-only@v3 output when --snake is given)
  - languages-card.svg  (Top languages, per-repo capped so vendored trees don't skew)
  - activity-card.svg   (Live public GitHub activity stats)
  - spotlight-card.svg  (Most recently updated public repository)

Privacy:
  - Always queries strictly PUBLIC repositories (`privacy: PUBLIC`).
  - Never lists, counts, or exposes private repo names, descriptions, or languages.
  - Only adds private commit counts (`restrictedContributionsCount`) when the user
    explicitly supplies a `METRICS_TOKEN` secret.

Optional Last.fm swap for Card 3:
  - Uncomment the LASTFM_* helper functions below, set `LASTFM_USERNAME` and
    `LASTFM_API_KEY` secrets in GitHub Actions, and swap `render_spotlight_card`
    with `render_lastfm_card`.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

import theme as T  # noqa: E402

ET.register_namespace("", T.SVG_NS)

GRAPHQL_URL = "https://api.github.com/graphql"
USER_AGENT = "AizenIndex-Profile-Dashboard/1.0"

# Cap each repository's total byte weight when computing Top Languages so a single
# imported upstream tree (e.g. Apple XNU source in j2-xnu) cannot drown out the
# author's Kotlin, Java, Python, and AutoHotkey projects.
REPO_LANG_CAP = int(os.environ.get("REPO_LANG_CAP", "250000"))

# Subtle gold/amber/stone dots for the Spotlight language badge (zero neon).
LANG_DOT_COLORS = {
    "Kotlin": "#F0CE75",
    "Java": "#D4AF37",
    "Python": "#C8A24B",
    "AutoHotkey": "#B5903B",
    "JavaScript": "#E5C573",
    "TypeScript": "#E5C573",
    "C": "#A88332",
    "C++": "#9A7A3A",
    "HTML": "#C8A24B",
    "CSS": "#8A8478",
    "Shell": "#8C6F2E",
}


# ---------------------------------------------------------------------------
# GitHub GraphQL Client
# ---------------------------------------------------------------------------

def graphql_query(query: str, variables: dict, token: str) -> dict:
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/vnd.github+json",
        "User-Agent": USER_AGENT,
        "Authorization": f"Bearer {token}",
    }
    body = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = Request(GRAPHQL_URL, data=body, headers=headers, method="POST")
    try:
        with urlopen(req, timeout=25) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:400]
        raise RuntimeError(f"GitHub GraphQL HTTP {exc.code}: {detail}") from exc
    except URLError as exc:
        raise RuntimeError(f"GitHub GraphQL network error: {exc}") from exc

    if payload.get("errors"):
        raise RuntimeError(f"GitHub GraphQL errors: {payload['errors']}")
    return payload["data"]


def fetch_github_profile(username: str, token: str, include_private_commits: bool) -> dict:
    """Fetch public repos, language breakdown, and activity stats for username."""
    base_query = """
    query($login: String!) {
      user(login: $login) {
        createdAt
        contributionsCollection {
          contributionCalendar {
            totalContributions
          }
        }
        repositories(
          first: 100
          privacy: PUBLIC
          ownerAffiliations: OWNER
          orderBy: { field: PUSHED_AT, direction: DESC }
        ) {
          totalCount
          nodes {
            name
            description
            isFork
            isArchived
            stargazerCount
            pushedAt
            primaryLanguage { name }
            languages(first: 12, orderBy: { field: SIZE, direction: DESC }) {
              edges {
                size
                node { name }
              }
            }
          }
        }
      }
    }
    """
    data = graphql_query(base_query, {"login": username}, token)
    user = data["user"]
    if not user:
        raise RuntimeError(f"GitHub user '{username}' not found")

    created_year = int(user["createdAt"][:4])
    current_year = datetime.now(timezone.utc).year
    year_fields = "\n".join(
        f'y{yr}: contributionsCollection('
        f'from: "{yr}-01-01T00:00:00Z", to: "{yr}-12-31T23:59:59Z") {{'
        f" totalCommitContributions"
        f" restrictedContributionsCount"
        f" totalPullRequestContributions"
        f" totalIssueContributions"
        f" }}"
        for yr in range(created_year, current_year + 1)
    )
    contrib_query = f"query($login: String!) {{ user(login: $login) {{ {year_fields} }} }}"
    contrib_data = graphql_query(contrib_query, {"login": username}, token)["user"]

    total_commits = 0
    total_prs = 0
    total_issues = 0
    for yr in range(created_year, current_year + 1):
        bucket = contrib_data.get(f"y{yr}") or {}
        total_commits += int(bucket.get("totalCommitContributions", 0))
        if include_private_commits:
            total_commits += int(bucket.get("restrictedContributionsCount", 0))
        total_prs += int(bucket.get("totalPullRequestContributions", 0))
        total_issues += int(bucket.get("totalIssueContributions", 0))

    repos = user["repositories"]["nodes"] or []
    public_repo_count = int(user["repositories"]["totalCount"])
    total_stars = sum(int(r.get("stargazerCount", 0)) for r in repos)
    year_contribs = int(
        user["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    )

    # Compute weighted Top Languages across non-fork public repos (skip profile README repo)
    lang_totals: dict[str, float] = {}
    lang_repo_count = 0
    for repo in repos:
        if repo.get("isFork"):
            continue
        if repo["name"].casefold() == username.casefold():
            continue
        edges = (repo.get("languages") or {}).get("edges") or []
        if not edges:
            continue
        repo_total = sum(int(e["size"]) for e in edges if int(e["size"]) > 0)
        if repo_total <= 0:
            continue
        lang_repo_count += 1
        scale = min(repo_total, REPO_LANG_CAP) / repo_total
        for edge in edges:
            name = edge["node"]["name"]
            size = int(edge["size"]) * scale
            lang_totals[name] = lang_totals.get(name, 0.0) + size

    sorted_langs = sorted(lang_totals.items(), key=lambda item: item[1], reverse=True)[:6]
    top_langs = normalize_percentages(sorted_langs)

    # Most recently pushed public non-archived repo (skip profile README repo)
    latest_repo = None
    for repo in repos:
        if repo["name"].casefold() == username.casefold():
            continue
        if repo.get("isArchived"):
            continue
        latest_repo = repo
        break
    if latest_repo is None and repos:
        latest_repo = repos[0]

    return {
        "username": username,
        "stars": total_stars,
        "commits": total_commits,
        "prs": total_prs,
        "issues": total_issues,
        "public_repos": public_repo_count,
        "year_contributions": year_contribs,
        "languages": top_langs,
        "lang_repo_count": lang_repo_count,
        "latest_repo": latest_repo,
        "include_private_commits": include_private_commits,
    }


def normalize_percentages(items: list[tuple[str, float]]) -> list[tuple[str, float]]:
    """Convert raw language weights to percentages rounded to 0.1% summing to 100.0%."""
    total = sum(val for _, val in items)
    if total <= 0 or not items:
        return []
    rounded = [[name, round(val / total * 100.0, 1)] for name, val in items]
    diff = round(100.0 - sum(p for _, p in rounded), 1)
    if rounded and diff != 0:
        rounded[0][1] = round(max(0.0, rounded[0][1] + diff), 1)
    return [(name, pct) for name, pct in rounded]


# ---------------------------------------------------------------------------
# Formatting Helpers
# ---------------------------------------------------------------------------

def format_count(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 10_000:
        return f"{n / 1_000:.1f}k"
    return f"{n:,}"


def relative_time(iso_ts: str | None) -> str:
    if not iso_ts:
        return "recently"
    try:
        dt = datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
    except ValueError:
        return "recently"
    delta = datetime.now(timezone.utc) - dt
    secs = max(0, int(delta.total_seconds()))
    if secs < 60:
        return "just now"
    if secs < 3600:
        return f"{secs // 60}m ago"
    if secs < 86400:
        return f"{secs // 3600}h ago"
    days = secs // 86400
    if days < 30:
        return f"{days}d ago"
    months = days // 30
    if months < 12:
        return f"{months}mo ago"
    return f"{days // 365}y ago"


def est_text_width(text: str, font_size: float) -> float:
    units = 0.0
    for ch in text:
        if ch in "ilItfj r.,:!'|-":
            units += 0.34
        elif ch in "MWmw@%&":
            units += 0.88
        elif ord(ch) > 0x2FF:
            units += 1.0
        elif ch.isupper():
            units += 0.68
        else:
            units += 0.55
    return units * font_size


def wrap_lines(text: str, max_px: float, font_size: float, max_lines: int = 3) -> list[str]:
    clean = " ".join((text or "").split())
    if not clean:
        return [""]
    words = clean.split(" ")
    lines: list[str] = []
    cur = ""
    truncated = False

    for idx, word in enumerate(words):
        candidate = word if not cur else f"{cur} {word}"
        if est_text_width(candidate, font_size) <= max_px:
            cur = candidate
        else:
            if cur:
                lines.append(cur)
                if len(lines) == max_lines:
                    truncated = True
                    break
                cur = word
                # Handle single extra-long token
                if est_text_width(cur, font_size) > max_px:
                    while len(cur) > 1 and est_text_width(cur + "…", font_size) > max_px:
                        cur = cur[:-1]
                    lines.append(cur + "…")
                    return lines
            else:
                part = word
                while len(part) > 1 and est_text_width(part + "…", font_size) > max_px:
                    part = part[:-1]
                lines.append(part + "…")
                if len(lines) == max_lines:
                    return lines
                cur = ""
                if idx < len(words) - 1:
                    truncated = True
    if cur and len(lines) < max_lines:
        lines.append(cur)
    if truncated and lines:
        last = lines[-1].rstrip(".,;:— ")
        while len(last) > 1 and est_text_width(last + "…", font_size) > max_px:
            last = last[:-1].rstrip()
        lines[-1] = last + "…"
    return lines[:max_lines]


def truncate_single(text: str, max_px: float, font_size: float) -> str:
    return wrap_lines(text, max_px, font_size, max_lines=1)[0]


# ---------------------------------------------------------------------------
# Card 0 (Tier 3): Contribution Snake Card
# ---------------------------------------------------------------------------

def render_snake_card(snake_path: Path, year_contributions: int | None, out_path: Path) -> None:
    """Wrap Platane/snk/svg-only@v3 inside the Obsidian & Gold card container."""
    w, h = T.FULL_WIDTH, 206
    pad_x = 28

    raw_xml = snake_path.read_text(encoding="utf-8")
    snake_root = ET.fromstring(raw_xml)

    # Locate the <style> block and validate animation survived intact
    style_el = None
    for elem in snake_root.iter():
        if elem.tag.endswith("}style") or elem.tag == "style":
            style_el = elem
            break
    has_smil = any(
        elem.tag.endswith("}animate") or elem.tag.endswith("}animateTransform")
        or elem.tag in ("animate", "animateTransform")
        for elem in snake_root.iter()
    )
    if (style_el is None or not (style_el.text and "@keyframes" in style_el.text)) and not has_smil:
        raise ValueError(
            f"Snake SVG '{snake_path}' is missing CSS @keyframes / SMIL animation!"
        )

    # Override Platane/snk's CSS palette variables with exact Obsidian & Gold values
    # while leaving EVERY @keyframes rule and selector animation untouched.
    if style_el is not None and style_el.text:
        cleaned = re.sub(r":root\s*\{[^}]*\}", "", style_el.text, count=1)
        cleaned += (
            "\n.s{filter:drop-shadow(0 0 2.2px rgba(255,243,196,0.55))}"
        )
        style_el.text = cleaned

    palette_vars = {
        "cb": "transparent",
        "cs": T.SNAKE_COLOR,
        "ce": T.SNAKE_DOTS[0],
        "c0": T.SNAKE_DOTS[0],
        "c1": T.SNAKE_DOTS[1],
        "c2": T.SNAKE_DOTS[2],
        "c3": T.SNAKE_DOTS[3],
        "c4": T.SNAKE_DOTS[4],
    }
    theme_style = ";".join(f"--{k}:{v}" for k, v in palette_vars.items())

    # Fit nested SVG preserving natural square cell proportions
    inner_x, inner_y = pad_x, 54
    inner_w, inner_h = w - pad_x * 2, 138
    existing_vb = snake_root.get("viewBox", "-16 -16 880 192")
    snake_root.attrib.update({
        "x": str(inner_x),
        "y": str(inner_y),
        "width": str(inner_w),
        "height": str(inner_h),
        "viewBox": existing_vb,
        "preserveAspectRatio": "xMidYMid meet",
        "style": theme_style,
    })
    # Remove explicit background rects if Platane emits one
    for child in list(snake_root):
        if (child.tag.endswith("}rect") or child.tag == "rect") and child.get("class") is None:
            fill = (child.get("fill") or "").lower()
            if fill in ("#fff", "#ffffff", "#0d1117", "#000", "#000000", "var(--cb)"):
                snake_root.remove(child)

    snake_markup = ET.tostring(snake_root, encoding="unicode")

    # Right-side subtle Less [palette swatches] More legend + optional 1y count
    legend_x = w - pad_x - 102
    swatches = "".join(
        f'<rect x="{legend_x + 29 + i * 11.5:.1f}" y="20.5" width="8.5" height="8.5" '
        f'rx="2" fill="{col}"/>'
        for i, col in enumerate(T.SNAKE_DOTS)
    )
    count_label = ""
    if year_contributions is not None:
        count_label = (
            f'<text x="{legend_x - 14:.1f}" y="28.5" text-anchor="end" '
            f'class="legend-txt mono">{format_count(year_contributions)} contributions (1y)</text>'
        )
    right_html = (
        f"{count_label}"
        f'<text x="{legend_x + 24:.1f}" y="28.5" text-anchor="end" class="legend-txt">Less</text>'
        f"{swatches}"
        f'<text x="{legend_x + 90:.1f}" y="28.5" text-anchor="start" class="legend-txt">More</text>'
    )

    svg = f"""<svg xmlns="{T.SVG_NS}" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Contribution snake for AizenIndex">
  <title>Contribution snake</title>
  <style>
    {T.base_css()}
    .legend-txt {{
      fill: {T.TEXT_MUTED};
      font-size: 10px;
      font-weight: 450;
    }}
  </style>
  {T.card_frame(w, h)}
  {T.card_header(w, pad_x, "Contribution snake", T.ICON_CALENDAR, right_html=right_html)}
  {snake_markup}
</svg>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8", newline="\n")
    print(f"Wrote {out_path} ({out_path.stat().st_size:,} bytes)")


# ---------------------------------------------------------------------------
# Card 1 (Tier 4): Top Languages
# ---------------------------------------------------------------------------

def render_languages_card(data: dict, out_path: Path) -> None:
    w, h = T.COL_WIDTH, T.COL_HEIGHT
    pad_x = 20
    bar_w = w - pad_x * 2
    langs: list[tuple[str, float]] = data["languages"]

    if not langs:
        langs = [("No public code", 100.0)]

    # Build horizontal multi-segment bar
    bar_segments = []
    cursor = float(pad_x)
    total_pct = sum(p for _, p in langs) or 100.0
    for idx, (_, pct) in enumerate(langs):
        seg_w = (pct / total_pct) * bar_w
        color = T.LANG_COLORS[idx % len(T.LANG_COLORS)]
        # Small 1px hairline separator effect via slight overlap eliminated by stroke
        bar_segments.append(
            f'<rect x="{cursor:.2f}" y="66" width="{max(seg_w, 1.5):.2f}" height="10" fill="{color}"/>'
        )
        cursor += seg_w

    # 2-column breakdown (max 6 languages, 3 rows x 2 cols)
    col_gap = 12
    col_w = (bar_w - col_gap) / 2
    legend_parts = []
    for idx, (name, pct) in enumerate(langs[:6]):
        col = idx // 3
        row = idx % 3
        lx = pad_x + col * (col_w + col_gap)
        ly = 108 + row * 28
        color = T.LANG_COLORS[idx % len(T.LANG_COLORS)]
        disp_name = truncate_single(name, col_w - 42, 10.6)
        pct_str = f"{pct:.1f}%"
        val_fill = T.TEXT_PRIMARY if idx == 0 else T.TEXT_MUTED
        legend_parts.append(
            f'<circle cx="{lx + 3.5:.1f}" cy="{ly - 3.5:.1f}" r="3.4" fill="{color}"/>'
            f'<text x="{lx + 11.5:.1f}" y="{ly:.1f}" class="lang-name">{T.xml_escape(disp_name)}</text>'
            f'<text x="{lx + col_w:.1f}" y="{ly:.1f}" text-anchor="end" '
            f'class="lang-pct mono" fill="{val_fill}">{pct_str}</text>'
        )

    repo_n = int(data.get("lang_repo_count", 0))
    footer_txt = f"{repo_n} PUBLIC REPO{'S' if repo_n != 1 else ''} · WEIGHTED"

    svg = f"""<svg xmlns="{T.SVG_NS}" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Top languages for {T.xml_escape(data['username'])}">
  <title>Top languages</title>
  <defs>
    <clipPath id="lang-bar-clip">
      <rect x="{pad_x}" y="66" width="{bar_w}" height="10" rx="5"/>
    </clipPath>
  </defs>
  <style>
    {T.base_css()}
    .lang-name {{
      fill: {T.TEXT_BODY};
      font-size: 10.6px;
      font-weight: 450;
    }}
    .lang-pct {{
      font-size: 10.0px;
      font-weight: 500;
    }}
    .card-foot {{
      fill: {T.TEXT_DIM};
      font-size: 8.8px;
      letter-spacing: 0.9px;
    }}
    @keyframes lang-reveal {{
      from {{ transform: scaleX(0); }}
      to {{ transform: scaleX(1); }}
    }}
    .lang-bar-anim {{
      transform-origin: {pad_x}px 71px;
      animation: lang-reveal 0.95s cubic-bezier(0.22, 1, 0.36, 1) forwards;
    }}
    @media (prefers-reduced-motion: reduce) {{
      .lang-bar-anim {{ animation: none !important; transform: scaleX(1); }}
    }}
  </style>
  {T.card_frame(w, h)}
  {T.card_header(w, pad_x, "Top languages", T.ICON_CODE)}
  <rect x="{pad_x}" y="66" width="{bar_w}" height="10" rx="5" fill="{T.CELL_EMPTY}"/>
  <g clip-path="url(#lang-bar-clip)">
    <g class="lang-bar-anim">
      {''.join(bar_segments)}
    </g>
  </g>
  {''.join(legend_parts)}
  <text x="{pad_x}" y="191" class="card-foot mono">{footer_txt}</text>
</svg>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8", newline="\n")
    print(f"Wrote {out_path} ({out_path.stat().st_size:,} bytes)")


# ---------------------------------------------------------------------------
# Card 2 (Tier 4): GitHub Activity
# ---------------------------------------------------------------------------

def render_activity_card(data: dict, out_path: Path) -> None:
    w, h = T.COL_WIDTH, T.COL_HEIGHT
    pad_x = 20

    rows = [
        (T.ICON_STAR, "Total stars", format_count(int(data["stars"])), True),
        (T.ICON_COMMIT, "Total commits", format_count(int(data["commits"])), True),
        (T.ICON_PR, "Pull requests", format_count(int(data["prs"])), False),
        (T.ICON_ISSUE, "Issues", format_count(int(data["issues"])), False),
        (T.ICON_REPO, "Public repos", format_count(int(data["public_repos"])), False),
    ]

    row_parts = []
    for idx, (icon_path, label_text, val_text, highlight) in enumerate(rows):
        y = 74 + idx * 24.5
        val_color = T.GOLD_BRIGHT if highlight else T.TEXT_PRIMARY
        row_parts.append(
            f'{T.icon_svg(pad_x, y - 10.8, icon_path, size=13, stroke=T.GOLD_MID, stroke_width=1.75)}'
            f'<text x="{pad_x + 21}" y="{y:.1f}" class="act-label">{T.xml_escape(label_text)}</text>'
            f'<text x="{w - pad_x}" y="{y:.1f}" text-anchor="end" '
            f'class="act-val mono" fill="{val_color}">{T.xml_escape(val_text)}</text>'
        )

    scope_note = "PUBLIC + PRIVATE COMMITS" if data.get("include_private_commits") else "PUBLIC ACTIVITY · LIVE"

    svg = f"""<svg xmlns="{T.SVG_NS}" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="GitHub activity for {T.xml_escape(data['username'])}">
  <title>GitHub activity</title>
  <style>
    {T.base_css()}
    .act-label {{
      fill: {T.TEXT_BODY};
      font-size: 11.8px;
      font-weight: 450;
    }}
    .act-val {{
      font-size: 12.6px;
      font-weight: 600;
    }}
    .card-foot {{
      fill: {T.TEXT_DIM};
      font-size: 8.8px;
      letter-spacing: 0.9px;
    }}
  </style>
  {T.card_frame(w, h)}
  {T.card_header(w, pad_x, "GitHub activity", T.ICON_ACTIVITY)}
  {''.join(row_parts)}
  <text x="{pad_x}" y="191" class="card-foot mono">{scope_note}</text>
</svg>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8", newline="\n")
    print(f"Wrote {out_path} ({out_path.stat().st_size:,} bytes)")


# ---------------------------------------------------------------------------
# Card 3 (Tier 4): Spotlight / Latest Build Card
# ---------------------------------------------------------------------------

def render_spotlight_card(data: dict, out_path: Path) -> None:
    w, h = T.COL_WIDTH, T.COL_HEIGHT
    pad_x = 20
    inner_w = w - pad_x * 2

    repo = data.get("latest_repo") or {}
    repo_name = repo.get("name") or data["username"]
    desc = repo.get("description") or "Active public build under @AizenIndex."
    lang = ((repo.get("primaryLanguage") or {}).get("name")) or "Code"
    stars = int(repo.get("stargazerCount", 0))
    updated = relative_time(repo.get("pushedAt"))
    dot_color = LANG_DOT_COLORS.get(lang, T.GOLD_MID)

    title_txt = truncate_single(repo_name, inner_w, 15.5)
    desc_lines = wrap_lines(desc, inner_w, 11.2, max_lines=3)
    desc_nodes = "".join(
        f'<text x="{pad_x}" y="{115 + idx * 15.5:.1f}" class="spot-desc">{T.xml_escape(line)}</text>'
        for idx, line in enumerate(desc_lines)
    )

    # Pulsing gold status indicator in header top-right
    status_dot = (
        f'<circle class="spot-ring" cx="{w - pad_x - 3}" cy="24.5" r="3" fill="none" stroke="{T.GOLD_BRIGHT}" stroke-width="1"/>'
        f'<circle class="spot-dot" cx="{w - pad_x - 3}" cy="24.5" r="2.7" fill="{T.GOLD_BRIGHT}"/>'
    )

    # Estimate language name width so star icon hugs neatly after it
    lang_label_w = est_text_width(lang, 10.8)
    star_x = pad_x + 12 + lang_label_w + 11

    svg = f"""<svg xmlns="{T.SVG_NS}" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Latest build: {T.xml_escape(repo_name)}">
  <title>Latest build</title>
  <style>
    {T.base_css()}
    .spot-kicker {{
      fill: {T.TEXT_MUTED};
      font-size: 9px;
      letter-spacing: 1.1px;
      font-weight: 500;
    }}
    .spot-name {{
      fill: {T.TEXT_PRIMARY};
      font-size: 15.5px;
      font-weight: 650;
      letter-spacing: -0.25px;
    }}
    .spot-desc {{
      fill: {T.TEXT_BODY};
      font-size: 11.1px;
      font-weight: 400;
    }}
    .spot-meta {{
      fill: {T.TEXT_MUTED};
      font-size: 10.6px;
      font-weight: 500;
    }}
    @keyframes spot-pulse {{
      0%, 100% {{ opacity: 0.65; }}
      50% {{ opacity: 1; }}
    }}
    @keyframes spot-ripple {{
      0% {{ r: 2.8px; opacity: 0.65; }}
      100% {{ r: 8px; opacity: 0; }}
    }}
    .spot-dot {{
      animation: spot-pulse 2.8s ease-in-out infinite;
    }}
    .spot-ring {{
      animation: spot-ripple 2.8s ease-out infinite;
    }}
    @media (prefers-reduced-motion: reduce) {{
      .spot-dot, .spot-ring {{ animation: none !important; }}
    }}
  </style>
  {T.card_frame(w, h)}
  {T.card_header(w, pad_x, "Latest build", T.ICON_SPARK, right_html=status_dot)}

  <text x="{pad_x}" y="69" class="spot-kicker mono">RECENTLY UPDATED</text>
  <text x="{pad_x}" y="92" class="spot-name">{T.xml_escape(title_txt)}</text>
  {desc_nodes}

  <line x1="{pad_x}" y1="168" x2="{w - pad_x}" y2="168" stroke="{T.DIVIDER}" stroke-opacity="0.16" stroke-width="1"/>
  <circle cx="{pad_x + 3.5}" cy="187.2" r="3.4" fill="{dot_color}"/>
  <text x="{pad_x + 12}" y="191" class="spot-meta">{T.xml_escape(lang)}</text>
  {T.icon_svg(star_x, 181.2, T.ICON_STAR, size=11, stroke=T.GOLD_MID, stroke_width=1.8)}
  <text x="{star_x + 14.5:.1f}" y="191" class="spot-meta mono">{format_count(stars)}</text>
  <text x="{w - pad_x}" y="191" text-anchor="end" class="spot-meta mono">{T.xml_escape(updated)}</text>
</svg>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8", newline="\n")
    print(f"Wrote {out_path} ({out_path.stat().st_size:,} bytes)")


# ---------------------------------------------------------------------------
# Optional Card 3 Swap: Last.fm "Last played" Card (disabled by default)
# ---------------------------------------------------------------------------
# To enable:
#   1. Add repository secrets `LASTFM_USERNAME` and `LASTFM_API_KEY`.
#   2. Pass them in `.github/workflows/update-profile.yml` env block.
#   3. Uncomment the two functions below and the swap block in `main()`.
#
# def fetch_lastfm_recent(username: str, api_key: str) -> dict | None:
#     from urllib.parse import urlencode
#     params = urlencode({
#         "method": "user.getrecenttracks",
#         "user": username,
#         "api_key": api_key,
#         "format": "json",
#         "limit": 2,
#     })
#     req = Request(
#         f"https://ws.audioscrobbler.com/2.0/?{params}",
#         headers={"User-Agent": USER_AGENT},
#     )
#     with urlopen(req, timeout=15) as resp:
#         tracks = json.loads(resp.read().decode("utf-8"))["recenttracks"]["track"]
#     if not tracks:
#         return None
#     current = tracks[0]
#     prev = tracks[1] if len(tracks) > 1 else None
#     return {
#         "title": current.get("name", "Unknown track"),
#         "artist": (current.get("artist") or {}).get("#text", "Unknown artist"),
#         "album": (current.get("album") or {}).get("#text", ""),
#         "now_playing": (current.get("@attr") or {}).get("nowplaying") == "true",
#         "prev": (
#             f"{prev.get('name', '')} · {(prev.get('artist') or {}).get('#text', '')}"
#             if prev else ""
#         ),
#     }
#
# def render_lastfm_card(track: dict, out_path: Path) -> None:
#     w, h, pad_x = T.COL_WIDTH, T.COL_HEIGHT, 20
#     inner_w = w - pad_x * 2
#     status = "NOW PLAYING" if track.get("now_playing") else "LAST PLAYED"
#     title_lines = wrap_lines(track["title"], inner_w, 15.5, max_lines=2)
#     artist_txt = truncate_single(track["artist"], inner_w, 11.5)
#     prev_txt = truncate_single(track.get("prev") or "Last.fm scrobble", inner_w - 50, 10)
#     title_svg = "".join(
#         f'<text x="{pad_x}" y="{95 + i * 20}" class="spot-name">{T.xml_escape(ln)}</text>'
#         for i, ln in enumerate(title_lines)
#     )
#     artist_y = 95 + len(title_lines) * 20 + 2
#     svg = f"""<svg xmlns="{T.SVG_NS}" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Last played">
#   <title>Last played</title>
#   <style>
#     {T.base_css()}
#     .spot-kicker {{ fill: {T.TEXT_MUTED}; font-size: 9px; letter-spacing: 1.1px; }}
#     .spot-name {{ fill: {T.TEXT_PRIMARY}; font-size: 15.5px; font-weight: 650; }}
#     .spot-meta {{ fill: {T.TEXT_MUTED}; font-size: 10.6px; }}
#   </style>
#   {T.card_frame(w, h)}
#   {T.card_header(w, pad_x, "Last played", T.ICON_MUSIC)}
#   <text x="{pad_x}" y="69" class="spot-kicker mono">{status}</text>
#   {title_svg}
#   <text x="{pad_x}" y="{artist_y}" fill="{T.GOLD_BRIGHT}" font-size="11.5">{T.xml_escape(artist_txt)}</text>
#   <line x1="{pad_x}" y1="168" x2="{w - pad_x}" y2="168" stroke="{T.DIVIDER}" stroke-opacity="0.16" stroke-width="1"/>
#   <text x="{pad_x}" y="191" class="spot-meta mono">PREV</text>
#   <text x="{pad_x + 36}" y="191" fill="{T.TEXT_BODY}" font-size="10.4">{T.xml_escape(prev_txt)}</text>
# </svg>
# """
#     out_path.parent.mkdir(parents=True, exist_ok=True)
#     out_path.write_text(svg, encoding="utf-8", newline="\n")
#     print(f"Wrote {out_path} ({out_path.stat().st_size:,} bytes)")


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--user", default="AizenIndex", help="GitHub username")
    parser.add_argument("--snake", type=Path, default=None, help="Path to raw Platane/snk SVG")
    parser.add_argument("--out-dir", type=Path, default=Path("assets/generated"), help="Output directory")
    parser.add_argument("--data-json", type=Path, default=None, help="Optional cached profile JSON (for offline testing)")
    args = parser.parse_args()

    if args.data_json:
        profile = json.loads(args.data_json.read_text(encoding="utf-8"))
    else:
        metrics_token = (os.environ.get("METRICS_TOKEN") or "").strip()
        github_token = (os.environ.get("GITHUB_TOKEN") or "").strip()
        token = metrics_token or github_token
        if not token:
            raise SystemExit(
                "Error: GITHUB_TOKEN or METRICS_TOKEN must be set (or pass --data-json)."
            )
        profile = fetch_github_profile(
            username=args.user,
            token=token,
            include_private_commits=bool(metrics_token),
        )

    out_dir: Path = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    render_languages_card(profile, out_dir / "languages-card.svg")
    render_activity_card(profile, out_dir / "activity-card.svg")

    # Optional Last.fm swap (uncomment after adding LASTFM_USERNAME + LASTFM_API_KEY secrets):
    # lfm_user = (os.environ.get("LASTFM_USERNAME") or "").strip()
    # lfm_key = (os.environ.get("LASTFM_API_KEY") or "").strip()
    # if lfm_user and lfm_key:
    #     track = fetch_lastfm_recent(lfm_user, lfm_key)
    #     if track:
    #         render_lastfm_card(track, out_dir / "spotlight-card.svg")
    #     else:
    #         render_spotlight_card(profile, out_dir / "spotlight-card.svg")
    # else:
    render_spotlight_card(profile, out_dir / "spotlight-card.svg")

    if args.snake is not None:
        if not args.snake.exists():
            raise SystemExit(f"Error: snake SVG not found at {args.snake}")
        render_snake_card(
            args.snake,
            profile.get("year_contributions"),
            out_dir / "snake-card.svg",
        )


if __name__ == "__main__":
    main()
