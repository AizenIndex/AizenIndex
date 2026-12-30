"""Build Tier 1 (assets/hero.svg) and Tier 2 (assets/profile-card.svg)."""

from base64 import b64encode
import io
import math
from pathlib import Path
import random
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

import theme as T  # noqa: E402


REPO_ROOT = SCRIPT_DIR.parent.parent
BANNER_SRC = REPO_ROOT / "aizen_banner_dark.png"
ASSETS_DIR = REPO_ROOT / "assets"


def encode_banner_data_uri(src: Path) -> tuple[str, int]:
    """Optimize the existing Aizen banner to compact WebP (PNG fallback)."""
    try:
        from PIL import Image

        with Image.open(src) as im:
            rgb = im.convert("RGB")
            buf = io.BytesIO()
            rgb.save(buf, format="WEBP", quality=92, method=6)
            raw = buf.getvalue()
            return "data:image/webp;base64," + b64encode(raw).decode("ascii"), len(raw)
    except Exception:
        raw = src.read_bytes()
        return "data:image/png;base64," + b64encode(raw).decode("ascii"), len(raw)


def generate_embers(width: float, height: float, count: int = 30) -> tuple[str, str]:
    """Generate deterministic drifting golden embers / reiatsu motes (pure CSS)."""
    rng = random.Random(20260620)
    css_rules = []
    elements = []

    for i in range(count):
        # Concentrate subtly near left ember field and right Aizen silhouette
        band = i % 3
        if band == 0:
            cx = rng.uniform(28, 390)
        elif band == 1:
            cx = rng.uniform(500, 825)
        else:
            cx = rng.uniform(45, 815)

        cy = rng.uniform(height * 0.56, height * 0.99)
        r = rng.choices([0.75, 1.05, 1.35, 1.75, 2.2], weights=[28, 30, 22, 13, 7])[0]
        rise = rng.uniform(95, 215)
        drift_x = rng.uniform(-22, 26)
        dur = rng.uniform(7.5, 15.5)
        delay = -rng.uniform(0, dur)
        peak_op = rng.uniform(0.50, 0.92) if r < 1.8 else rng.uniform(0.32, 0.65)
        color = rng.choices(
            [T.GOLD_PALE, T.GOLD_BRIGHT, T.GOLD_MID, "#DFB85A"],
            weights=[20, 38, 28, 14],
        )[0]
        soft = i % 5 == 0
        filt = ' filter="url(#hero-ember-glow)"' if soft else ""

        css_rules.append(
            f"@keyframes he{i} {{"
            f" 0% {{ transform: translate(0px, 0px) scale(0.75); opacity: 0; }}"
            f" 16% {{ opacity: {peak_op:.2f}; }}"
            f" 78% {{ opacity: {peak_op * 0.65:.2f}; }}"
            f" 100% {{ transform: translate({drift_x:.1f}px, -{rise:.1f}px) scale(0.35); opacity: 0; }}"
            f"}}"
            f" .he{i} {{ animation: he{i} {dur:.2f}s ease-in-out {delay:.2f}s infinite; "
            f"transform-box: fill-box; transform-origin: center; }}"
        )
        elements.append(
            f'<circle class="he{i}" cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.2f}" '
            f'fill="{color}" opacity="{peak_op * 0.55:.2f}"{filt}/>'
        )

    # Add 5 faint horizontal ambient reiatsu wisps drifting across the backdrop
    for j in range(5):
        wx = rng.uniform(80, 740)
        wy = rng.uniform(70, 225)
        wrx = rng.uniform(18, 38)
        wry = rng.uniform(0.6, 1.0)
        dur = rng.uniform(11, 18)
        delay = -rng.uniform(0, dur)
        css_rules.append(
            f"@keyframes hw{j} {{"
            f" 0% {{ transform: translateX(-18px); opacity: 0; }}"
            f" 35%, 65% {{ opacity: 0.16; }}"
            f" 100% {{ transform: translateX(30px); opacity: 0; }}"
            f"}}"
            f" .hw{j} {{ animation: hw{j} {dur:.2f}s ease-in-out {delay:.2f}s infinite; }}"
        )
        elements.append(
            f'<ellipse class="hw{j}" cx="{wx:.1f}" cy="{wy:.1f}" rx="{wrx:.1f}" ry="{wry:.2f}" '
            f'fill="{T.GOLD_BRIGHT}" opacity="0"/>'
        )

    return "\n    ".join(css_rules), "\n    ".join(elements)


def build_hero_svg(output_path: Path) -> None:
    """Render Tier 1 animated hero banner embedding aizen_banner_dark artwork."""
    w, h = T.FULL_WIDTH, 286.0
    data_uri, raw_bytes = encode_banner_data_uri(BANNER_SRC)

    # Rounded perimeter length for border sheen stroke-dasharray math
    # Approximate rectangle perimeter with rx=10: 2*(w-1) + 2*(h-1) - 8*r + 2*pi*r
    rx = T.CARD_RX
    perim = 2 * (w - 1) + 2 * (h - 1) - 8 * rx + 2 * math.pi * rx

    ember_css, ember_nodes = generate_embers(w, h, count=30)

    # Align subtle sheen brackets to the existing banner brackets (20px / 1500px * 860 = 11.47px)
    bx, by, b_arm = 11.5, 11.5, 16.0
    bracket_d = (
        f"M{bx} {by + b_arm}V{by}H{bx + b_arm}"
        f"M{w - bx - b_arm} {by}H{w - bx}V{by + b_arm}"
        f"M{w - bx} {h - by - b_arm}V{h - by}H{w - bx - b_arm}"
        f"M{bx + b_arm} {h - by}H{bx}V{h - by - b_arm}"
    )

    svg = f"""<svg xmlns="{T.SVG_NS}" width="{int(w)}" height="{int(h)}" viewBox="0 0 {int(w)} {int(h)}" role="img" aria-label="藍染 惣右介 · AizenIndex">
  <title>藍染 惣右介 · AizenIndex</title>
  <defs>
    <clipPath id="hero-clip">
      <rect x="0.5" y="0.5" width="{w - 1:.1f}" height="{h - 1:.1f}" rx="{rx}"/>
    </clipPath>

    <radialGradient id="hero-aura-kanji" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{T.GOLD_BRIGHT}" stop-opacity="0.34"/>
      <stop offset="45%" stop-color="{T.GOLD_MID}" stop-opacity="0.12"/>
      <stop offset="100%" stop-color="{T.GOLD_MID}" stop-opacity="0"/>
    </radialGradient>

    <radialGradient id="hero-aura-right" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{T.GOLD_MID}" stop-opacity="0.16"/>
      <stop offset="60%" stop-color="{T.GOLD_DEEP}" stop-opacity="0.05"/>
      <stop offset="100%" stop-color="{T.GOLD_DEEP}" stop-opacity="0"/>
    </radialGradient>

    <linearGradient id="hero-divider-glow" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{T.GOLD_PALE}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{T.GOLD_PALE}" stop-opacity="0.85"/>
      <stop offset="100%" stop-color="{T.GOLD_PALE}" stop-opacity="0"/>
    </linearGradient>

    <linearGradient id="hero-sheen-grad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{T.GOLD_MID}" stop-opacity="0.0"/>
      <stop offset="50%" stop-color="{T.GOLD_PALE}" stop-opacity="0.32"/>
      <stop offset="100%" stop-color="{T.GOLD_MID}" stop-opacity="0.0"/>
    </linearGradient>

    <linearGradient id="hero-bottom-vignette" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{T.BG}" stop-opacity="0"/>
      <stop offset="100%" stop-color="{T.BG}" stop-opacity="0.32"/>
    </linearGradient>

    <filter id="hero-ember-glow" x="-120%" y="-120%" width="340%" height="340%">
      <feGaussianBlur stdDeviation="1.4"/>
    </filter>
  </defs>

  <style>
    @keyframes hero-breathe {{
      0%, 100% {{ opacity: 0.34; transform: scale(0.96); }}
      50% {{ opacity: 0.72; transform: scale(1.06); }}
    }}
    @keyframes hero-right-breathe {{
      0%, 100% {{ opacity: 0.25; }}
      50% {{ opacity: 0.65; }}
    }}
    @keyframes hero-divider-travel {{
      0% {{ transform: translateY(-48px); opacity: 0; }}
      20% {{ opacity: 0.9; }}
      80% {{ opacity: 0.75; }}
      100% {{ transform: translateY(156px); opacity: 0; }}
    }}
    @keyframes hero-border-sheen {{
      0% {{ stroke-dashoffset: {perim:.1f}; opacity: 0; }}
      8% {{ opacity: 0.7; }}
      85% {{ opacity: 0.55; }}
      100% {{ stroke-dashoffset: 0; opacity: 0; }}
    }}
    @keyframes hero-bracket-pulse {{
      0%, 100% {{ stroke-opacity: 0.32; }}
      50% {{ stroke-opacity: 0.68; }}
    }}
    @keyframes hero-scan {{
      0% {{ transform: translateX(-220px); opacity: 0; }}
      18% {{ opacity: 0.22; }}
      50% {{ opacity: 0.14; }}
      82% {{ opacity: 0.22; }}
      100% {{ transform: translateX(1080px); opacity: 0; }}
    }}
    .hero-aura-l {{
      animation: hero-breathe 7.2s ease-in-out infinite;
      transform-origin: 242px 127px;
      mix-blend-mode: screen;
    }}
    .hero-aura-r {{
      animation: hero-right-breathe 9.4s ease-in-out -3.2s infinite;
      mix-blend-mode: screen;
    }}
    .hero-divider-glint {{
      animation: hero-divider-travel 6.4s ease-in-out infinite;
    }}
    .hero-sheen-ring {{
      stroke-dasharray: 210 {perim - 210:.1f};
      animation: hero-border-sheen 11s linear infinite;
    }}
    .hero-brackets {{
      animation: hero-bracket-pulse 6.5s ease-in-out infinite;
    }}
    .hero-sweep {{
      animation: hero-scan 14s ease-in-out -4s infinite;
      mix-blend-mode: screen;
    }}
    {ember_css}
    @media (prefers-reduced-motion: reduce) {{
      .hero-aura-l, .hero-aura-r, .hero-divider-glint,
      .hero-sheen-ring, .hero-brackets, .hero-sweep, circle, ellipse {{
        animation: none !important;
      }}
    }}
  </style>

  <!-- Base obsidian surface -->
  <rect x="0.5" y="0.5" width="{w - 1:.1f}" height="{h - 1:.1f}" rx="{rx}" fill="{T.BG}"/>

  <!-- Clipped artwork & animated atmospheric overlays -->
  <g clip-path="url(#hero-clip)">
    <image x="0" y="0" width="{int(w)}" height="{int(h)}" preserveAspectRatio="xMidYMid slice" href="{data_uri}"/>

    <!-- Subtle breathing golden aura behind 藍染 惣右介 kanji -->
    <ellipse class="hero-aura-l" cx="242" cy="127" rx="228" ry="66" fill="url(#hero-aura-kanji)" opacity="0.36"/>

    <!-- Faint atmospheric warmth behind right silhouette -->
    <ellipse class="hero-aura-r" cx="635" cy="195" rx="165" ry="95" fill="url(#hero-aura-right)" opacity="0.28"/>

    <!-- Ultra-subtle diagonal gold mist sweep -->
    <g transform="skewX(-18)">
      <rect class="hero-sweep" x="0" y="0" width="150" height="{int(h)}" fill="url(#hero-sheen-grad)" opacity="0"/>
    </g>

    <!-- Drifting golden embers / reiatsu motes -->
    <g aria-hidden="true">
    {ember_nodes}
    </g>

    <!-- Traveling glint along the banner's vertical gold divider (x=460.4, y=52..235) -->
    <g clip-path="url(#hero-clip)">
      <rect class="hero-divider-glint" x="459.7" y="54" width="1.4" height="58" rx="0.7" fill="url(#hero-divider-glow)" opacity="0"/>
    </g>

    <!-- Gentle obsidian bottom edge vignette to harmonize with Bento cards -->
    <rect x="0" y="242" width="{int(w)}" height="44" fill="url(#hero-bottom-vignette)"/>
  </g>

  <!-- Outer rounded border matching Tiers 2–4 -->
  <rect x="0.5" y="0.5" width="{w - 1:.1f}" height="{h - 1:.1f}" rx="{rx}" fill="none" stroke="{T.BORDER}" stroke-width="1"/>

  <!-- Periodic luminous gold border sheen -->
  <rect class="hero-sheen-ring" x="0.5" y="0.5" width="{w - 1:.1f}" height="{h - 1:.1f}" rx="{rx}" fill="none" stroke="{T.GOLD_BRIGHT}" stroke-opacity="0.75" stroke-width="1.1" opacity="0"/>

  <!-- Aligned corner-bracket highlight mirroring the banner's original frame -->
  <path class="hero-brackets" d="{bracket_d}" fill="none" stroke="{T.CORNER_GOLD}" stroke-opacity="{T.CORNER_OPACITY}" stroke-width="1.1" stroke-linecap="square"/>
</svg>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(svg, encoding="utf-8", newline="\n")
    print(
        f"Wrote {output_path} ({output_path.stat().st_size:,} bytes; "
        f"embedded banner {raw_bytes:,} bytes raw)"
    )


def build_profile_card(output_path: Path) -> None:
    """Render Tier 2 full-width Identity & Tech Stack card with calligraphy watermark."""
    w, h = T.FULL_WIDTH, 178

    # Subtle geometric grid lines on the right side fading cleanly left-to-right
    grid_lines = []
    for gx in range(476, w + 1, 24):
        grid_lines.append(f'<line x1="{gx}" y1="0" x2="{gx}" y2="{h}"/>')
    for gy in range(22, h, 24):
        grid_lines.append(f'<line x1="476" y1="{gy}" x2="{w}" y2="{gy}"/>')

    # Delicate diagonal hairline accent inside the right watermark region
    rows = [
        (T.ICON_CODE, "Languages", ("Kotlin", "Python", "JavaScript", "AutoHotkey")),
        (T.ICON_LAYERS, "Focus", ("Android", "Windows Utilities", "Web PWAs", "Fire TV")),
        (T.ICON_CPU, "Stack", ("HTML/CSS", "Cloudflare", "GitHub Actions", "AI Tooling")),
    ]

    row_parts = []
    for idx, (icon_path, key, values) in enumerate(rows):
        y = 109 + idx * 24
        # Build tspans with muted gold middot separators
        spans = []
        for vi, item in enumerate(values):
            if vi > 0:
                spans.append(f'<tspan fill="{T.GOLD_DEEP}" dx="2"> · </tspan>')
            spans.append(f'<tspan fill="{T.TEXT_PRIMARY}" dx="{2 if vi > 0 else 0}">{T.xml_escape(item)}</tspan>')
        row_parts.append(
            f'{T.icon_svg(28, y - 11.5, icon_path, size=14, stroke=T.GOLD_MID, stroke_width=1.7)}'
            f'<text x="51" y="{y}" class="meta-key">{T.xml_escape(key)}</text>'
            f'<text x="148" y="{y}" class="meta-val">{"".join(spans)}</text>'
        )

    svg = f"""<svg xmlns="{T.SVG_NS}" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="藍染 · Dev — @AizenIndex">
  <title>藍染 · Dev (@AizenIndex)</title>
  <defs>
    <clipPath id="prof-clip">
      <rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="{T.CARD_RX - 0.5}"/>
    </clipPath>
    <linearGradient id="prof-grid-fade" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#000000"/>
      <stop offset="28%" stop-color="#555555"/>
      <stop offset="100%" stop-color="#ffffff"/>
    </linearGradient>
    <mask id="prof-grid-mask">
      <rect x="476" y="0" width="{w - 476}" height="{h}" fill="url(#prof-grid-fade)"/>
    </mask>
    <radialGradient id="prof-watermark-glow" cx="76%" cy="54%" r="36%">
      <stop offset="0%" stop-color="{T.GOLD_MID}" stop-opacity="0.11"/>
      <stop offset="65%" stop-color="{T.GOLD_DEEP}" stop-opacity="0.03"/>
      <stop offset="100%" stop-color="{T.BG}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="prof-kanji-fade" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{T.GOLD_BRIGHT}" stop-opacity="0.12"/>
      <stop offset="55%" stop-color="{T.GOLD_MID}" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="{T.GOLD_DEEP}" stop-opacity="0.02"/>
    </linearGradient>
    <linearGradient id="prof-rule-fade" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{T.DIVIDER}" stop-opacity="0.28"/>
      <stop offset="78%" stop-color="{T.DIVIDER}" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="{T.DIVIDER}" stop-opacity="0"/>
    </linearGradient>
  </defs>

  <style>
    {T.base_css()}
    .prof-name {{
      fill: {T.TEXT_PRIMARY};
      font-size: 21px;
      font-weight: 650;
      letter-spacing: -0.35px;
    }}
    .prof-handle {{
      fill: {T.TEXT_MUTED};
      font-family: {T.FONT_MONO};
      font-size: 12.5px;
      font-weight: 400;
    }}
    .prof-tag {{
      fill: {T.TEXT_BODY};
      font-size: 13px;
      font-weight: 400;
      letter-spacing: 0.05px;
    }}
    .meta-key {{
      fill: {T.TEXT_MUTED};
      font-size: 12.2px;
      font-weight: 500;
      letter-spacing: 0.15px;
    }}
    .meta-val {{
      fill: {T.TEXT_PRIMARY};
      font-size: 12.4px;
      font-weight: 450;
    }}
    .watermark-kanji {{
      fill: url(#prof-kanji-fade);
      font-family: {T.FONT_CJK};
      font-size: 108px;
      font-weight: 700;
      letter-spacing: 10px;
    }}
    .stamp {{
      fill: {T.TEXT_MUTED};
      font-family: {T.FONT_MONO};
      font-size: 9px;
      letter-spacing: 1.8px;
      opacity: 0.48;
    }}
    @keyframes prof-dot {{
      0%, 100% {{ opacity: 0.45; }}
      50% {{ opacity: 1; }}
    }}
    .prof-pulse {{
      animation: prof-dot 3.4s ease-in-out infinite;
    }}
    @media (prefers-reduced-motion: reduce) {{
      .prof-pulse {{ animation: none !important; }}
    }}
  </style>

  <!-- Unified Obsidian & Gold Card Surface -->
  {T.card_frame(w, h)}

  <!-- Subtle Right-Side Texture & Calligraphy Watermark -->
  <g clip-path="url(#prof-clip)" aria-hidden="true">
    <rect x="440" y="0" width="420" height="{h}" fill="url(#prof-watermark-glow)"/>
    <g stroke="{T.GOLD_MID}" stroke-opacity="0.09" stroke-width="0.7" mask="url(#prof-grid-mask)">
      {''.join(grid_lines)}
    </g>
    <!-- Faint geometric diagonal axis -->
    <line x1="598" y1="0" x2="730" y2="{h}" stroke="{T.GOLD_MID}" stroke-opacity="0.09" stroke-width="0.8"/>
    <circle cx="678" cy="89" r="58" fill="none" stroke="{T.GOLD_MID}" stroke-opacity="0.065" stroke-width="0.8"/>
    <circle cx="678" cy="89" r="76" fill="none" stroke="{T.GOLD_MID}" stroke-opacity="0.035" stroke-width="0.8" stroke-dasharray="2 5"/>
    <!-- Low-opacity 藍染 calligraphy watermark -->
    <text x="688" y="128" text-anchor="middle" class="watermark-kanji">藍染</text>
    <text x="832" y="156" text-anchor="end" class="stamp">OBSIDIAN · INDEX</text>
  </g>

  <!-- Left Column: Identity -->
  <text x="28" y="42" class="prof-name">藍染 · Dev<tspan class="prof-handle" dx="12">@AizenIndex</tspan></text>
  <text x="28" y="65" class="prof-tag">Building tools from scratch <tspan fill="{T.GOLD_DEEP}">·</tspan> Everything works perfectly.</text>

  <!-- Subtle top-right active status pill (right-aligned to match footer stamp) -->
  <circle class="prof-pulse" cx="711" cy="34" r="2.5" fill="{T.GOLD_BRIGHT}"/>
  <text x="832" y="37" text-anchor="end" class="stamp" style="opacity:0.65">SYSTEMS · ACTIVE</text>

  <!-- Delicate gold fade divider -->
  <line x1="28" y1="81" x2="590" y2="81" stroke="url(#prof-rule-fade)" stroke-width="1"/>

  <!-- Aligned Tech Stack Rows -->
  {''.join(row_parts)}
</svg>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(svg, encoding="utf-8", newline="\n")
    print(f"Wrote {output_path} ({output_path.stat().st_size:,} bytes)")


def main() -> None:
    build_hero_svg(ASSETS_DIR / "hero.svg")
    build_profile_card(ASSETS_DIR / "profile-card.svg")


if __name__ == "__main__":
    main()
