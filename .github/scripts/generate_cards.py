"""Generate AizenIndex's unified composite Obsidian & Gold dashboard SVGs.

Outputs (written into --out-dir, default: assets/generated):
  - dashboard-desktop.svg  (840x620 — Identity + Snake + 3-col Tier 4 over one backdrop)
  - dashboard-mobile.svg   (420x1148 — 1-per-row stacked mobile dashboard over one backdrop)

Privacy:
  - Always queries strictly PUBLIC repositories (`privacy: PUBLIC`).
  - Never lists, counts, or exposes private repo names, descriptions, or languages.
  - Only adds private commit counts (`restrictedContributionsCount`) when the user
    explicitly supplies a `METRICS_TOKEN` secret.

Optional Last.fm swap for Card 5 (Latest build):
  - Uncomment the LASTFM_* helper functions below, set `LASTFM_USERNAME` and
    `LASTFM_API_KEY` secrets in GitHub Actions, and swap `spotlight_panel`
    with `lastfm_panel`.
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
USER_AGENT = "AizenIndex-Profile-Dashboard/2.0"

# Cap each repository's total byte weight when computing Top Languages so a single
# imported upstream tree (e.g. Apple XNU source in j2-xnu) cannot drown out the
# author's Kotlin, Java, Python, and AutoHotkey projects.
REPO_LANG_CAP = int(os.environ.get("REPO_LANG_CAP", "250000"))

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


def join_middot_tspans(items: tuple[str, ...]) -> str:
    parts = []
    for idx, item in enumerate(items):
        if idx > 0:
            parts.append(f'<tspan fill="{T.GOLD_DEEP}" dx="2"> · </tspan>')
        parts.append(
            f'<tspan fill="{T.TEXT_PRIMARY}" dx="{2 if idx > 0 else 0}">{T.xml_escape(item)}</tspan>'
        )
    return "".join(parts)


# ---------------------------------------------------------------------------
# Contribution Snake Scoper (prevents any class / ID / @keyframes collisions)
# ---------------------------------------------------------------------------

def scope_snake_svg(raw_xml: str, prefix: str = "snk-") -> tuple[str, str]:
    """Return (scoped_inner_svg_markup, theme_css_vars_attr) with isolated CSS/IDs."""
    root = ET.fromstring(raw_xml)

    # Locate <style> block and verify animation survived
    style_el = None
    for elem in root.iter():
        if elem.tag.endswith("}style") or elem.tag == "style":
            style_el = elem
            break
    has_smil = any(
        elem.tag.endswith("}animate") or elem.tag.endswith("}animateTransform")
        or elem.tag in ("animate", "animateTransform")
        for elem in root.iter()
    )
    if (style_el is None or not (style_el.text and "@keyframes" in style_el.text)) and not has_smil:
        raise ValueError("Snake SVG is missing CSS @keyframes / SMIL animation!")

    # Collect IDs, classes, and @keyframes names inside the snake SVG
    id_map: dict[str, str] = {}
    class_map: dict[str, str] = {}
    kf_map: dict[str, str] = {}

    for elem in root.iter():
        eid = elem.get("id")
        if eid and not eid.startswith(prefix):
            id_map[eid] = f"{prefix}{eid}"
        cls = elem.get("class")
        if cls:
            for tok in cls.split():
                if tok and not tok.startswith(prefix):
                    class_map[tok] = f"{prefix}{tok}"

    if style_el is not None and style_el.text:
        st = style_el.text
        # Strip :root{...} so snake vars never leak to the composite SVG document
        st = re.sub(r":root\s*\{[^}]*\}", "", st)

        for name in re.findall(r"@keyframes\s+([A-Za-z_][\w-]*)", st):
            if not name.startswith(prefix):
                kf_map[name] = f"{prefix}{name}"
        # Also catch any class selectors that appear only in CSS
        for cname in re.findall(r"\.([A-Za-z_][\w-]*)", st):
            if not cname.startswith(prefix) and not re.fullmatch(r"\d+", cname):
                class_map.setdefault(cname, f"{prefix}{cname}")

        # Rename CSS variables (--cb, --cs, --ce, --c0..--c4 -> --snk-*)
        st = re.sub(
            r"--(cb|cs|ce|c[0-4])(?![\w-])",
            lambda m: f"--{prefix}{m.group(1)}",
            st,
        )

        # Rename @keyframes definitions (longest first to avoid partial overlap)
        if kf_map:
            kf_pat = "|".join(re.escape(k) for k in sorted(kf_map, key=len, reverse=True))
            st = re.sub(
                rf"(@keyframes\s+)({kf_pat})(?![\w-])",
                lambda m: m.group(1) + kf_map[m.group(2)],
                st,
            )
            st = re.sub(
                rf"(animation-name\s*:\s*)({kf_pat})(?![\w-])",
                lambda m: m.group(1) + kf_map[m.group(2)],
                st,
            )
            # Scope shorthand `animation: <name> ...` (leaves `animation: none ...` intact)
            st = re.sub(
                rf"(animation\s*:\s*)({kf_pat})(?![\w-])",
                lambda m: m.group(1) + kf_map[m.group(2)],
                st,
            )

        # Rename class selectors inside CSS (handles chained selectors like `.c.c0`,
        # `.s.s0`, `.u.u0` safely by replacing only outside property values).
        if class_map:
            cls_pat = "|".join(re.escape(c) for c in sorted(class_map, key=len, reverse=True))
            # Only match `.ident` in selector position (outside `{ ... }` declaration bodies)
            # — also skips `@keyframes` blocks whose inner braces hold percentages.
            out_parts: list[str] = []
            depth = 0
            i = 0
            n = len(st)
            while i < n:
                ch = st[i]
                if ch == "{":
                    depth += 1
                    out_parts.append(ch)
                    i += 1
                elif ch == "}":
                    depth = max(0, depth - 1)
                    out_parts.append(ch)
                    i += 1
                elif depth == 0:
                    j = st.find("{", i)
                    if j == -1:
                        seg = st[i:]
                        i = n
                    else:
                        seg = st[i:j]
                        i = j
                    seg = re.sub(
                        rf"\.({cls_pat})(?![\w-])",
                        lambda m: "." + class_map[m.group(1)],
                        seg,
                    )
                    out_parts.append(seg)
                else:
                    out_parts.append(ch)
                    i += 1
            st = "".join(out_parts)

        # Rename url(#id) references inside CSS
        if id_map:
            id_pat = "|".join(re.escape(i) for i in sorted(id_map, key=len, reverse=True))
            st = re.sub(
                rf"(url\(\s*#)({id_pat})(\s*\))",
                lambda m: m.group(1) + id_map[m.group(2)] + m.group(3),
                st,
            )

        # Subtle pale-gold reiatsu glow on the moving snake segments
        st += f"\n.{prefix}s{{filter:drop-shadow(0 0 2.0px rgba(255,243,196,0.55))}}"
        style_el.text = st

    # Update IDs, classes, and local fragment references on XML nodes
    for elem in root.iter():
        eid = elem.get("id")
        if eid in id_map:
            elem.set("id", id_map[eid])
        cls = elem.get("class")
        if cls:
            elem.set("class", " ".join(class_map.get(tok, tok) for tok in cls.split()))
        for attr, val in list(elem.attrib.items()):
            if id_map:
                if attr.endswith("href") and val.startswith("#") and val[1:] in id_map:
                    elem.set(attr, "#" + id_map[val[1:]])
                elif "url(#" in val:
                    id_pat = "|".join(re.escape(i) for i in sorted(id_map, key=len, reverse=True))
                    elem.set(
                        attr,
                        re.sub(rf"(url\(\s*#)({id_pat})(\s*\))", lambda m: m.group(1) + id_map[m.group(2)] + m.group(3), val),
                    )

    # Remove opaque background rect if Platane emits one
    for child in list(root):
        if (child.tag.endswith("}rect") or child.tag == "rect") and child.get("class") is None:
            fill = (child.get("fill") or "").lower()
            if fill in ("#fff", "#ffffff", "#0d1117", "#000", "#000000", "var(--cb)", f"var(--{prefix}cb)"):
                root.remove(child)

    palette_vars = {
        f"{prefix}cb": "transparent",
        f"{prefix}cs": T.SNAKE_COLOR,
        f"{prefix}ce": T.SNAKE_DOTS[0],
        f"{prefix}c0": T.SNAKE_DOTS[0],
        f"{prefix}c1": T.SNAKE_DOTS[1],
        f"{prefix}c2": T.SNAKE_DOTS[2],
        f"{prefix}c3": T.SNAKE_DOTS[3],
        f"{prefix}c4": T.SNAKE_DOTS[4],
    }
    theme_style = ";".join(f"--{k}:{v}" for k, v in palette_vars.items())

    # Remove root id/class collisions if any; return root element ready to place
    return root, theme_style


def embed_snake_markup(snake_xml: str, x: float, y: float, width: float, height: float,
                       prefix: str = "snk-") -> str:
    root, theme_style = scope_snake_svg(snake_xml, prefix=prefix)
    existing_vb = root.get("viewBox", "-16 -16 880 192")
    root.attrib.update({
        "x": f"{x:.1f}",
        "y": f"{y:.1f}",
        "width": f"{width:.1f}",
        "height": f"{height:.1f}",
        "viewBox": existing_vb,
        "preserveAspectRatio": "xMidYMid meet",
        "overflow": "visible",
        "style": theme_style,
    })
    return ET.tostring(root, encoding="unicode")


# ---------------------------------------------------------------------------
# Panel Builders (shared by Desktop & Mobile composite SVGs)
# ---------------------------------------------------------------------------

def wrap_card(x: float, y: float, enter_index: int, inner_html: str) -> str:
    """Wrap card markup so positioning translate() never collides with entrance translateY()."""
    return (
        f'<g transform="translate({x:.1f} {y:.1f})">\n'
        f'  <g class="enter-card enter-{enter_index}">\n'
        f'    {inner_html}\n'
        f'  </g>\n'
        f'</g>'
    )


def identity_panel(w: float, h: float, mobile: bool, prefix: str) -> str:
    if mobile:
        pad_x = 18
        rows = [
            (T.ICON_CODE, "Languages", (("Kotlin", "Java", "Python"), ("JavaScript", "AutoHotkey"))),
            (T.ICON_LAYERS, "Focus", (("Android", "Windows Utilities"), ("Web PWAs", "Fire TV"))),
            (T.ICON_CPU, "Stack", (("HTML/CSS", "Cloudflare"), ("GitHub Actions", "AI Tooling"))),
        ]
        row_svg = []
        cursor_y = 97
        for icon_path, key, line_groups in rows:
            row_svg.append(
                f'{T.icon_svg(pad_x, cursor_y - 12.2, icon_path, size=15, stroke=T.GOLD_MID, stroke_width=1.8)}'
                f'<text x="{pad_x + 22}" y="{cursor_y:.1f}" class="m-meta-key">{T.xml_escape(key)}</text>'
            )
            for li, grp in enumerate(line_groups):
                ly = cursor_y + li * 17.5
                row_svg.append(
                    f'<text x="116" y="{ly:.1f}" class="m-meta-val">{join_middot_tspans(grp)}</text>'
                )
            cursor_y += 42.5

        body = f"""{T.card_frame(w, h)}
    <g clip-path="url(#{prefix}-id-clip)" aria-hidden="true">
      <text x="{w - 18}" y="148" text-anchor="end" class="cjk" font-size="88" font-weight="700"
            fill="{T.GOLD_MID}" fill-opacity="0.065" letter-spacing="6">藍染</text>
    </g>
    <text x="{pad_x}" y="35" class="m-prof-name">藍染 · Dev</text>
    <text x="{w - pad_x}" y="33" text-anchor="end" class="m-prof-handle">@AizenIndex</text>
    <text x="{pad_x}" y="58" class="m-prof-tag">Building tools from scratch <tspan fill="{T.GOLD_DEEP}">·</tspan> Everything works perfectly.</text>
    <line x1="{pad_x}" y1="73" x2="{w - pad_x}" y2="73" stroke="{T.DIVIDER}" stroke-opacity="0.22" stroke-width="1"/>
    {''.join(row_svg)}"""
        return body

    # Desktop (810 x 164)
    pad_x = 24
    rows = [
        (T.ICON_CODE, "Languages", ("Kotlin", "Java", "Python", "JavaScript", "AutoHotkey")),
        (T.ICON_LAYERS, "Focus", ("Android", "Windows Utilities", "Web PWAs", "Fire TV")),
        (T.ICON_CPU, "Stack", ("HTML/CSS", "Cloudflare", "GitHub Actions", "AI Tooling")),
    ]
    row_parts = []
    for idx, (icon_path, key, values) in enumerate(rows):
        y = 99 + idx * 23.5
        row_parts.append(
            f'{T.icon_svg(pad_x, y - 11.8, icon_path, size=14.5, stroke=T.GOLD_MID, stroke_width=1.8)}'
            f'<text x="{pad_x + 23}" y="{y:.1f}" class="d-meta-key">{T.xml_escape(key)}</text>'
            f'<text x="144" y="{y:.1f}" class="d-meta-val">{join_middot_tspans(values)}</text>'
        )

    return f"""{T.card_frame(w, h)}
    <g clip-path="url(#{prefix}-id-clip)" aria-hidden="true">
      <line x1="590" y1="0" x2="704" y2="{h}" stroke="{T.GOLD_MID}" stroke-opacity="0.08" stroke-width="0.9"/>
      <circle cx="662" cy="{h / 2:.1f}" r="52" fill="none" stroke="{T.GOLD_MID}" stroke-opacity="0.065" stroke-width="0.9"/>
      <text x="668" y="121" text-anchor="middle" class="cjk" font-size="98" font-weight="700"
            letter-spacing="10" fill="{T.GOLD_BRIGHT}" fill-opacity="0.08">藍染</text>
      <text x="{w - pad_x}" y="146" text-anchor="end" class="stamp">OBSIDIAN · INDEX</text>
    </g>
    <text x="{pad_x}" y="39" class="d-prof-name">藍染 · Dev<tspan class="d-prof-handle" dx="12">@AizenIndex</tspan></text>
    <text x="{pad_x}" y="61" class="d-prof-tag">Building tools from scratch <tspan fill="{T.GOLD_DEEP}">·</tspan> Everything works perfectly.</text>
    <circle class="status-pulse" cx="{w - pad_x - 122}" cy="31.5" r="2.6" fill="{T.GOLD_BRIGHT}"/>
    <text x="{w - pad_x}" y="34.5" text-anchor="end" class="stamp" style="opacity:0.72">SYSTEMS · ACTIVE</text>
    <line x1="{pad_x}" y1="74" x2="555" y2="74" stroke="{T.DIVIDER}" stroke-opacity="0.22" stroke-width="1"/>
    {''.join(row_parts)}"""


def snake_panel(w: float, h: float, snake_xml: str, year_contributions: int | None,
                mobile: bool, prefix: str) -> str:
    if mobile:
        pad_x = 18
        sw_x = w - pad_x - 58
        swatches = "".join(
            f'<rect x="{sw_x + i * 11:.1f}" y="22.5" width="8.5" height="8.5" rx="2" fill="{col}"/>'
            for i, col in enumerate(T.SNAKE_DOTS)
        )
        right_html = swatches
        header = T.card_header(
            w, pad_x, "Contribution snake", T.ICON_CALENDAR,
            right_html=right_html, title_y=32, line_y=48, icon_size=18, title_size=17.5,
        )
        snake_node = embed_snake_markup(snake_xml, pad_x - 2, 55, w - pad_x * 2 + 4, 80, prefix=f"{prefix}-snk-")
        foot = ""
        if year_contributions is not None:
            foot = (
                f'<text x="{pad_x + 2}" y="{h - 14}" class="m-foot mono">'
                f'{format_count(year_contributions)} CONTRIBUTIONS (1Y)</text>'
                f'<text x="{w - pad_x - 2}" y="{h - 14}" text-anchor="end" class="m-foot mono">LESS → MORE</text>'
            )
        return f"""{T.card_frame(w, h)}
    {header}
    {snake_node}
    {foot}"""

    # Desktop (810 x 198)
    pad_x = 24
    legend_x = w - pad_x - 104
    swatches = "".join(
        f'<rect x="{legend_x + 30 + i * 11.5:.1f}" y="20.5" width="8.5" height="8.5" rx="2" fill="{col}"/>'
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
        f'<text x="{legend_x + 25:.1f}" y="28.5" text-anchor="end" class="legend-txt">Less</text>'
        f"{swatches}"
        f'<text x="{legend_x + 92:.1f}" y="28.5" text-anchor="start" class="legend-txt">More</text>'
    )
    header = T.card_header(
        w, pad_x, "Contribution snake", T.ICON_CALENDAR,
        right_html=right_html, title_y=29, line_y=45, icon_size=16, title_size=14.5,
    )
    snake_node = embed_snake_markup(snake_xml, pad_x, 51, w - pad_x * 2, 136, prefix=f"{prefix}-snk-")
    return f"""{T.card_frame(w, h)}
    {header}
    {snake_node}"""


def languages_panel(w: float, h: float, data: dict, mobile: bool, prefix: str) -> str:
    langs: list[tuple[str, float]] = data["languages"] or [("No public code", 100.0)]
    total_pct = sum(p for _, p in langs) or 100.0
    repo_n = int(data.get("lang_repo_count", 0))
    footer_txt = f"{repo_n} PUBLIC REPO{'S' if repo_n != 1 else ''} · WEIGHTED"

    if mobile:
        pad_x = 18
        bar_y, bar_h = 68, 14
        title_y, line_y, icon_sz, title_sz = 32, 48, 18, 17.5
        name_sz, pct_sz, dot_r = 14.0, 13.0, 4.4
        row_start, row_step, col_gap = 114, 34, 22
        foot_y = h - 16
    else:
        pad_x = 16
        bar_y, bar_h = 62, 11
        title_y, line_y, icon_sz, title_sz = 29, 45, 16, 14.5
        name_sz, pct_sz, dot_r = 10.2, 9.5, 3.2
        row_start, row_step, col_gap = 105, 28, 14
        foot_y = h - 16

    bar_w = w - pad_x * 2
    cursor = float(pad_x)
    segments = []
    for idx, (_, pct) in enumerate(langs):
        seg_w = (pct / total_pct) * bar_w
        color = T.LANG_COLORS[idx % len(T.LANG_COLORS)]
        segments.append(
            f'<rect x="{cursor:.2f}" y="{bar_y}" width="{max(seg_w, 1.5):.2f}" height="{bar_h}" fill="{color}"/>'
        )
        cursor += seg_w

    col_w = (bar_w - col_gap) / 2
    legend_parts = []
    for idx, (name, pct) in enumerate(langs[:6]):
        col = idx // 3
        row = idx % 3
        lx = pad_x + col * (col_w + col_gap)
        ly = row_start + row * row_step
        color = T.LANG_COLORS[idx % len(T.LANG_COLORS)]
        allow = col_w - (46 if mobile else 37)
        disp_name = truncate_single(name, allow, name_sz)
        val_fill = T.TEXT_PRIMARY if idx == 0 else T.TEXT_MUTED
        legend_parts.append(
            f'<circle cx="{lx + dot_r:.1f}" cy="{ly - (dot_r + 0.2):.1f}" r="{dot_r:.1f}" fill="{color}"/>'
            f'<text x="{lx + dot_r * 2 + (7 if mobile else 4.2):.1f}" y="{ly:.1f}" '
            f'class="{"m" if mobile else "d"}-lang-name">{T.xml_escape(disp_name)}</text>'
            f'<text x="{lx + col_w:.1f}" y="{ly:.1f}" text-anchor="end" '
            f'class="{"m" if mobile else "d"}-lang-pct mono" fill="{val_fill}">{pct:.1f}%</text>'
        )

    header = T.card_header(
        w, pad_x, "Top languages", T.ICON_CODE,
        title_y=title_y, line_y=line_y, icon_size=icon_sz, title_size=title_sz,
    )
    cls_foot = "m-foot" if mobile else "d-foot"
    return f"""{T.card_frame(w, h)}
    {header}
    <rect x="{pad_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="{bar_h / 2:.1f}" fill="{T.CELL_EMPTY}"/>
    <g clip-path="url(#{prefix}-lang-clip)">
      <g class="lang-bar-anim" style="transform-origin:{pad_x}px {bar_y + bar_h / 2:.1f}px">
        {''.join(segments)}
      </g>
    </g>
    {''.join(legend_parts)}
    <text x="{pad_x + 2}" y="{foot_y}" class="{cls_foot} mono">{footer_txt}</text>"""


def activity_panel(w: float, h: float, data: dict, mobile: bool) -> str:
    rows = [
        (T.ICON_STAR, "Total stars", format_count(int(data["stars"])), True),
        (T.ICON_COMMIT, "Total commits", format_count(int(data["commits"])), True),
        (T.ICON_PR, "Pull requests", format_count(int(data["prs"])), False),
        (T.ICON_ISSUE, "Issues", format_count(int(data["issues"])), False),
        (T.ICON_REPO, "Public repos", format_count(int(data["public_repos"])), False),
    ]
    if mobile:
        pad_x = 18
        title_y, line_y, icon_sz, title_sz = 32, 48, 18, 17.5
        row_start, row_step, r_icon_sz, label_dx = 82, 31.5, 16, 26
        cls_lbl, cls_val, cls_foot = "m-act-label", "m-act-val", "m-foot"
        foot_y = h - 16
    else:
        pad_x = 16
        title_y, line_y, icon_sz, title_sz = 29, 45, 16, 14.5
        row_start, row_step, r_icon_sz, label_dx = 73, 24.5, 13.5, 22
        cls_lbl, cls_val, cls_foot = "d-act-label", "d-act-val", "d-foot"
        foot_y = h - 16

    row_parts = []
    for idx, (icon_path, label_text, val_text, highlight) in enumerate(rows):
        y = row_start + idx * row_step
        val_color = T.GOLD_BRIGHT if highlight else T.TEXT_PRIMARY
        row_parts.append(
            f'{T.icon_svg(pad_x, y - r_icon_sz + 2.5, icon_path, size=r_icon_sz, stroke=T.GOLD_MID, stroke_width=1.8)}'
            f'<text x="{pad_x + label_dx}" y="{y:.1f}" class="{cls_lbl}">{T.xml_escape(label_text)}</text>'
            f'<text x="{w - pad_x}" y="{y:.1f}" text-anchor="end" '
            f'class="{cls_val} mono" fill="{val_color}">{T.xml_escape(val_text)}</text>'
        )

    scope_note = "PUBLIC + PRIVATE COMMITS" if data.get("include_private_commits") else "PUBLIC ACTIVITY · LIVE"
    header = T.card_header(
        w, pad_x, "GitHub activity", T.ICON_ACTIVITY,
        title_y=title_y, line_y=line_y, icon_size=icon_sz, title_size=title_sz,
    )
    return f"""{T.card_frame(w, h)}
    {header}
    {''.join(row_parts)}
    <text x="{pad_x + 2}" y="{foot_y}" class="{cls_foot} mono">{scope_note}</text>"""


def spotlight_panel(w: float, h: float, data: dict, mobile: bool) -> str:
    repo = data.get("latest_repo") or {}
    repo_name = repo.get("name") or data["username"]
    desc = repo.get("description") or "Active public build under @AizenIndex."
    lang = ((repo.get("primaryLanguage") or {}).get("name")) or "Code"
    stars = int(repo.get("stargazerCount", 0))
    updated = relative_time(repo.get("pushedAt"))
    dot_color = LANG_DOT_COLORS.get(lang, T.GOLD_MID)

    if mobile:
        pad_x = 18
        title_y, line_y, icon_sz, title_sz = 32, 48, 18, 17.5
        dot_cy = 27.5
        kick_y, name_y, name_sz = 72, 100, 20.0
        desc_y, desc_step, desc_sz = 126, 19.5, 13.8
        div_y, meta_y, meta_sz, m_dot_r, star_sz = h - 42, h - 16, 13.2, 4.2, 13
        cls_k, cls_n, cls_d, cls_m = "m-spot-kicker", "m-spot-name", "m-spot-desc", "m-spot-meta"
    else:
        pad_x = 16
        title_y, line_y, icon_sz, title_sz = 29, 45, 16, 14.5
        dot_cy = 24.5
        kick_y, name_y, name_sz = 67, 90, 16.5
        desc_y, desc_step, desc_sz = 113, 15.8, 11.4
        div_y, meta_y, meta_sz, m_dot_r, star_sz = h - 38, h - 16, 10.8, 3.4, 11.5
        cls_k, cls_n, cls_d, cls_m = "d-spot-kicker", "d-spot-name", "d-spot-desc", "d-spot-meta"

    inner_w = w - pad_x * 2
    title_txt = truncate_single(repo_name, inner_w, name_sz)
    desc_lines = wrap_lines(desc, inner_w, desc_sz, max_lines=3)
    desc_nodes = "".join(
        f'<text x="{pad_x}" y="{desc_y + idx * desc_step:.1f}" class="{cls_d}">{T.xml_escape(line)}</text>'
        for idx, line in enumerate(desc_lines)
    )
    status_dot = (
        f'<circle class="spot-ring" cx="{w - pad_x - 3.5:.1f}" cy="{dot_cy:.1f}" r="3" fill="none" stroke="{T.GOLD_BRIGHT}" stroke-width="1"/>'
        f'<circle class="spot-dot" cx="{w - pad_x - 3.5:.1f}" cy="{dot_cy:.1f}" r="2.8" fill="{T.GOLD_BRIGHT}"/>'
    )
    lang_label_w = est_text_width(lang, meta_sz)
    star_x = pad_x + (m_dot_r * 2 + 6) + lang_label_w + (14 if mobile else 10)
    header = T.card_header(
        w, pad_x, "Latest build", T.ICON_SPARK, right_html=status_dot,
        title_y=title_y, line_y=line_y, icon_size=icon_sz, title_size=title_sz,
    )
    return f"""{T.card_frame(w, h)}
    {header}
    <text x="{pad_x}" y="{kick_y}" class="{cls_k} mono">RECENTLY UPDATED</text>
    <text x="{pad_x}" y="{name_y}" class="{cls_n}">{T.xml_escape(title_txt)}</text>
    {desc_nodes}
    <line x1="{pad_x}" y1="{div_y}" x2="{w - pad_x}" y2="{div_y}" stroke="{T.DIVIDER}" stroke-opacity="0.18" stroke-width="1"/>
    <circle cx="{pad_x + 2 + m_dot_r:.1f}" cy="{meta_y - m_dot_r + 0.2:.1f}" r="{m_dot_r:.1f}" fill="{dot_color}"/>
    <text x="{pad_x + 2 + m_dot_r * 2 + 6:.1f}" y="{meta_y}" class="{cls_m}">{T.xml_escape(lang)}</text>
    {T.icon_svg(star_x + 2, meta_y - star_sz + 1.8, T.ICON_STAR, size=star_sz, stroke=T.GOLD_MID, stroke_width=1.8)}
    <text x="{star_x + star_sz + 6:.1f}" y="{meta_y}" class="{cls_m} mono">{format_count(stars)}</text>
    <text x="{w - pad_x - 2}" y="{meta_y}" text-anchor="end" class="{cls_m} mono">{T.xml_escape(updated)}</text>"""


# ---------------------------------------------------------------------------
# Shared Dashboard Styles (including fast staggered entrance animation)
# ---------------------------------------------------------------------------

def shared_dashboard_css() -> str:
    return f"""
    {T.base_css()}
    /* Desktop typography */
    .d-prof-name {{ fill: {T.TEXT_PRIMARY}; font-size: 22px; font-weight: 660; letter-spacing: -0.35px; }}
    .d-prof-handle {{ fill: {T.TEXT_MUTED}; font-family: {T.FONT_MONO}; font-size: 13px; font-weight: 400; }}
    .d-prof-tag {{ fill: {T.TEXT_BODY}; font-size: 13.4px; font-weight: 400; }}
    .d-meta-key {{ fill: {T.TEXT_MUTED}; font-size: 12.6px; font-weight: 500; letter-spacing: 0.1px; }}
    .d-meta-val {{ fill: {T.TEXT_PRIMARY}; font-size: 12.8px; font-weight: 450; }}
    .d-lang-name {{ fill: {T.TEXT_BODY}; font-size: 10.2px; font-weight: 450; }}
    .d-lang-pct {{ font-size: 9.5px; font-weight: 520; }}
    .d-act-label {{ fill: {T.TEXT_BODY}; font-size: 12.4px; font-weight: 450; }}
    .d-act-val {{ font-size: 13.2px; font-weight: 620; }}
    .d-spot-kicker {{ fill: {T.TEXT_MUTED}; font-size: 9.2px; letter-spacing: 1.1px; font-weight: 500; }}
    .d-spot-name {{ fill: {T.TEXT_PRIMARY}; font-size: 16.5px; font-weight: 660; letter-spacing: -0.25px; }}
    .d-spot-desc {{ fill: {T.TEXT_BODY}; font-size: 11.4px; font-weight: 400; }}
    .d-spot-meta {{ fill: {T.TEXT_MUTED}; font-size: 10.8px; font-weight: 500; }}
    .d-foot {{ fill: {T.TEXT_DIM}; font-size: 8.8px; letter-spacing: 0.9px; }}
    .legend-txt {{ fill: {T.TEXT_MUTED}; font-size: 10.2px; font-weight: 450; }}
    .stamp {{ fill: {T.TEXT_MUTED}; font-family: {T.FONT_MONO}; font-size: 9px; letter-spacing: 1.8px; opacity: 0.50; }}

    /* Mobile typography (bold and crisp for smartphone viewports) */
    .m-prof-name {{ fill: {T.TEXT_PRIMARY}; font-size: 22px; font-weight: 660; letter-spacing: -0.35px; }}
    .m-prof-handle {{ fill: {T.TEXT_MUTED}; font-family: {T.FONT_MONO}; font-size: 12.8px; font-weight: 400; }}
    .m-prof-tag {{ fill: {T.TEXT_BODY}; font-size: 12.1px; font-weight: 400; }}
    .m-meta-key {{ fill: {T.TEXT_MUTED}; font-size: 13.2px; font-weight: 500; }}
    .m-meta-val {{ fill: {T.TEXT_PRIMARY}; font-size: 13.4px; font-weight: 450; }}
    .m-lang-name {{ fill: {T.TEXT_BODY}; font-size: 14.0px; font-weight: 450; }}
    .m-lang-pct {{ font-size: 13.0px; font-weight: 560; }}
    .m-act-label {{ fill: {T.TEXT_BODY}; font-size: 14.4px; font-weight: 450; }}
    .m-act-val {{ font-size: 15.2px; font-weight: 620; }}
    .m-spot-kicker {{ fill: {T.TEXT_MUTED}; font-size: 10.5px; letter-spacing: 1.2px; font-weight: 500; }}
    .m-spot-name {{ fill: {T.TEXT_PRIMARY}; font-size: 20.0px; font-weight: 660; letter-spacing: -0.3px; }}
    .m-spot-desc {{ fill: {T.TEXT_BODY}; font-size: 13.8px; font-weight: 400; }}
    .m-spot-meta {{ fill: {T.TEXT_MUTED}; font-size: 13.2px; font-weight: 500; }}
    .m-foot {{ fill: {T.TEXT_DIM}; font-size: 10.2px; letter-spacing: 0.9px; }}

    /* Smooth staggered entrance (under 0.5s total: max delay 240ms + 240ms duration = 480ms) */
    @keyframes card-enter {{
      from {{ opacity: 0; transform: translateY(6px); }}
      to {{ opacity: 1; transform: translateY(0); }}
    }}
    .enter-card {{
      animation: card-enter 0.24s cubic-bezier(0.22, 1, 0.36, 1) both;
    }}
    .enter-0 {{ animation-delay: 0ms; }}
    .enter-1 {{ animation-delay: 60ms; }}
    .enter-2 {{ animation-delay: 120ms; }}
    .enter-3 {{ animation-delay: 180ms; }}
    .enter-4 {{ animation-delay: 240ms; }}

    @keyframes lang-reveal {{
      from {{ transform: scaleX(0); }}
      to {{ transform: scaleX(1); }}
    }}
    .lang-bar-anim {{
      animation: lang-reveal 0.72s cubic-bezier(0.22, 1, 0.36, 1) 140ms both;
    }}

    @keyframes status-dot-pulse {{
      0%, 100% {{ opacity: 0.50; }}
      50% {{ opacity: 1; }}
    }}
    .status-pulse, .spot-dot {{
      animation: status-dot-pulse 2.8s ease-in-out infinite;
    }}

    @keyframes spot-ripple {{
      0% {{ r: 2.8px; opacity: 0.65; }}
      100% {{ r: 8.2px; opacity: 0; }}
    }}
    .spot-ring {{
      animation: spot-ripple 2.8s ease-out infinite;
    }}

    @media (prefers-reduced-motion: reduce) {{
      .enter-card, .lang-bar-anim, .status-pulse, .spot-dot, .spot-ring {{
        animation: none !important;
      }}
      .enter-card {{
        opacity: 1 !important;
        transform: none !important;
      }}
      .lang-bar-anim {{
        transform: scaleX(1) !important;
      }}
    }}
    """


# ---------------------------------------------------------------------------
# Composite Dashboard Builders
# ---------------------------------------------------------------------------

def render_desktop_dashboard(data: dict, snake_xml: str, out_path: Path) -> None:
    prefix = "desk"
    w = T.DESKTOP_WIDTH        # 840
    pad = T.DESKTOP_PAD        # 15
    gap = T.DESKTOP_GAP        # 12
    full_w = T.DESKTOP_INNER_W # 810
    col_w = T.DESKTOP_COL_W    # 262

    id_y, id_h = pad, 164
    snk_y, snk_h = id_y + id_h + gap, 198
    row3_y, row3_h = snk_y + snk_h + gap, 204
    h = row3_y + row3_h + pad  # 620 exact

    c1_x = pad
    c2_x = pad + col_w + gap
    c3_x = pad + (col_w + gap) * 2

    panels = "\n  ".join((
        wrap_card(pad, id_y, 0, identity_panel(full_w, id_h, mobile=False, prefix=prefix)),
        wrap_card(pad, snk_y, 1, snake_panel(full_w, snk_h, snake_xml, data.get("year_contributions"), mobile=False, prefix=prefix)),
        wrap_card(c1_x, row3_y, 2, languages_panel(col_w, row3_h, data, mobile=False, prefix=prefix)),
        wrap_card(c2_x, row3_y, 3, activity_panel(col_w, row3_h, data, mobile=False)),
        wrap_card(c3_x, row3_y, 4, spotlight_panel(col_w, row3_h, data, mobile=False)),
    ))

    svg = f"""<svg xmlns="{T.SVG_NS}" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="AizenIndex Obsidian &amp; Gold dashboard">
  <title>藍染 · Dev (@AizenIndex) — Dashboard</title>
  <defs>
    {T.canvas_backdrop_defs(prefix, w, h)}
    <clipPath id="{prefix}-id-clip">
      <rect x="1" y="1" width="{full_w - 2}" height="{id_h - 2}" rx="{T.CARD_RX - 0.5}"/>
    </clipPath>
    <clipPath id="{prefix}-lang-clip">
      <rect x="16" y="62" width="{col_w - 32}" height="11" rx="5.5"/>
    </clipPath>
  </defs>
  <style>
    {shared_dashboard_css()}
  </style>
  {T.canvas_backdrop_layers(prefix, w, h, mobile=False)}
  {panels}
  <!-- Outer unified Obsidian & Gold frame -->
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="{T.OUTER_RX}" fill="none" stroke="{T.OUTER_BORDER}" stroke-width="1"/>
  {T.corner_brackets(w, h, inset=6.5, arm=11.0, opacity="0.48", stroke_width=1.15)}
</svg>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8", newline="\n")
    print(f"Wrote {out_path} ({w}x{h}, {out_path.stat().st_size:,} bytes)")


def render_mobile_dashboard(data: dict, snake_xml: str, out_path: Path) -> None:
    prefix = "mob"
    w = T.MOBILE_WIDTH        # 420
    pad = T.MOBILE_PAD        # 12
    gap = T.MOBILE_GAP        # 12
    inner_w = T.MOBILE_INNER_W  # 396

    id_y, id_h = pad, 224
    snk_y, snk_h = id_y + id_h + gap, 168
    lang_y, lang_h = snk_y + snk_h + gap, 232
    act_y, act_h = lang_y + lang_h + gap, 248
    spot_y, spot_h = act_y + act_h + gap, 222
    h = spot_y + spot_h + pad  # 1148 exact

    panels = "\n  ".join((
        wrap_card(pad, id_y, 0, identity_panel(inner_w, id_h, mobile=True, prefix=prefix)),
        wrap_card(pad, snk_y, 1, snake_panel(inner_w, snk_h, snake_xml, data.get("year_contributions"), mobile=True, prefix=prefix)),
        wrap_card(pad, lang_y, 2, languages_panel(inner_w, lang_h, data, mobile=True, prefix=prefix)),
        wrap_card(pad, act_y, 3, activity_panel(inner_w, act_h, data, mobile=True)),
        wrap_card(pad, spot_y, 4, spotlight_panel(inner_w, spot_h, data, mobile=True)),
    ))

    svg = f"""<svg xmlns="{T.SVG_NS}" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="AizenIndex Obsidian &amp; Gold mobile dashboard">
  <title>藍染 · Dev (@AizenIndex) — Mobile Dashboard</title>
  <defs>
    {T.canvas_backdrop_defs(prefix, w, h)}
    <clipPath id="{prefix}-id-clip">
      <rect x="1" y="1" width="{inner_w - 2}" height="{id_h - 2}" rx="{T.CARD_RX - 0.5}"/>
    </clipPath>
    <clipPath id="{prefix}-lang-clip">
      <rect x="18" y="68" width="{inner_w - 36}" height="14" rx="7"/>
    </clipPath>
  </defs>
  <style>
    {shared_dashboard_css()}
  </style>
  {T.canvas_backdrop_layers(prefix, w, h, mobile=True)}
  {panels}
  <!-- Outer unified Obsidian & Gold frame -->
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="{T.OUTER_RX}" fill="none" stroke="{T.OUTER_BORDER}" stroke-width="1"/>
  {T.corner_brackets(w, h, inset=6.0, arm=10.0, opacity="0.48", stroke_width=1.1)}
</svg>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8", newline="\n")
    print(f"Wrote {out_path} ({w}x{h}, {out_path.stat().st_size:,} bytes)")


# ---------------------------------------------------------------------------
# Optional Card 5 Swap: Last.fm "Last played" Panel (disabled by default)
# ---------------------------------------------------------------------------
# To enable:
#   1. Add repository secrets `LASTFM_USERNAME` and `LASTFM_API_KEY`.
#   2. Pass them in `.github/workflows/update-profile.yml` env block.
#   3. Uncomment `fetch_lastfm_recent` and `lastfm_panel` below and wire into
#      `render_desktop_dashboard` / `render_mobile_dashboard`.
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
#         "now_playing": (current.get("@attr") or {}).get("nowplaying") == "true",
#         "prev": (
#             f"{prev.get('name', '')} · {(prev.get('artist') or {}).get('#text', '')}"
#             if prev else ""
#         ),
#     }
#
# def lastfm_panel(w: float, h: float, track: dict, mobile: bool) -> str:
#     pad_x = 18 if mobile else 16
#     inner_w = w - pad_x * 2
#     status = "NOW PLAYING" if track.get("now_playing") else "LAST PLAYED"
#     name_sz = 20.0 if mobile else 16.5
#     title_lines = wrap_lines(track["title"], inner_w, name_sz, max_lines=2)
#     artist_txt = truncate_single(track["artist"], inner_w, 13.8 if mobile else 11.4)
#     prev_txt = truncate_single(track.get("prev") or "Last.fm scrobble", inner_w - 44, 12.2 if mobile else 10.2)
#     title_svg = "".join(
#         f'<text x="{pad_x}" y="{(96 if mobile else 90) + i * (23 if mobile else 19)}" '
#         f'class="{"m" if mobile else "d"}-spot-name">{T.xml_escape(ln)}</text>'
#         for i, ln in enumerate(title_lines)
#     )
#     header = T.card_header(
#         w, pad_x, "Last played", T.ICON_MUSIC,
#         title_y=32 if mobile else 29, line_y=48 if mobile else 45,
#         icon_size=18 if mobile else 16, title_size=17.5 if mobile else 14.5,
#     )
#     return f"""{T.card_frame(w, h)}
#     {header}
#     <text x="{pad_x}" y="{72 if mobile else 67}" class="{"m" if mobile else "d"}-spot-kicker mono">{status}</text>
#     {title_svg}
#     <text x="{pad_x}" y="{(100 if mobile else 94) + len(title_lines) * (23 if mobile else 19)}" fill="{T.GOLD_BRIGHT}" font-size="{13.8 if mobile else 11.4}">{T.xml_escape(artist_txt)}</text>
#     <line x1="{pad_x}" y1="{h - (42 if mobile else 36)}" x2="{w - pad_x}" y2="{h - (42 if mobile else 36)}" stroke="{T.DIVIDER}" stroke-opacity="0.18" stroke-width="1"/>
#     <text x="{pad_x}" y="{h - (16 if mobile else 14)}" class="{"m" if mobile else "d"}-spot-meta mono">PREV</text>
#     <text x="{pad_x + 40}" y="{h - (16 if mobile else 14)}" fill="{T.TEXT_BODY}" font-size="{12.4 if mobile else 10.4}">{T.xml_escape(prev_txt)}</text>"""


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--user", default="AizenIndex", help="GitHub username")
    parser.add_argument("--snake", type=Path, required=True, help="Path to raw Platane/snk SVG")
    parser.add_argument("--out-dir", type=Path, default=Path("assets/generated"), help="Output directory")
    parser.add_argument("--data-json", type=Path, default=None, help="Optional cached profile JSON (for offline testing)")
    args = parser.parse_args()

    if not args.snake.exists():
        raise SystemExit(f"Error: snake SVG not found at {args.snake}")
    snake_xml = args.snake.read_text(encoding="utf-8")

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

    render_desktop_dashboard(profile, snake_xml, out_dir / "dashboard-desktop.svg")
    render_mobile_dashboard(profile, snake_xml, out_dir / "dashboard-mobile.svg")


if __name__ == "__main__":
    main()
