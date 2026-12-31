"""Build Tier 1 animated hero banners for desktop (hero.svg) and mobile (hero-mobile.svg)."""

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


def clean_inner_brackets(im):
    """Remove only the original 1px corner L-brackets in memory so outer SVG brackets stand alone."""
    import numpy as np
    from PIL import Image

    arr = np.array(im.convert("RGB"), dtype=np.int16)
    h, w, _ = arr.shape
    regions = (
        (0, 70, 0, 70),
        (0, 70, w - 70, w),
        (h - 70, h, 0, 70),
        (h - 70, h, w - 70, w),
    )
    for y0, y1, x0, x1 in regions:
        sub = arr[y0:y1, x0:x1]
        # Exact gold bracket tone RGB (130, 105, 58) with tight tolerance
        mask = (
            (np.abs(sub[:, :, 0] - 130) < 22)
            & (np.abs(sub[:, :, 1] - 105) < 22)
            & (np.abs(sub[:, :, 2] - 58) < 22)
        )
        ys, xs = np.where(mask)
        for ry, rx in zip(ys, xs):
            ay, ax = y0 + ry, x0 + rx
            # Sample clean adjacent dark pixels (offset by 2px away from the 1px arm)
            samples = []
            for dy, dx in ((-2, 0), (2, 0), (0, -2), (0, 2)):
                ny, nx = ay + dy, ax + dx
                if 0 <= ny < h and 0 <= nx < w:
                    px = arr[ny, nx]
                    if not (
                        abs(int(px[0]) - 130) < 22
                        and abs(int(px[1]) - 105) < 22
                        and abs(int(px[2]) - 58) < 22
                    ):
                        samples.append(px)
            if samples:
                arr[ay, ax] = np.mean(samples, axis=0).astype(np.int16)
            else:
                arr[ay, ax] = [0, 0, 0]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def encode_banner_data_uri(src: Path, target_width: int | None = None,
                           quality: int = 92) -> tuple[str, int]:
    """Optimize the existing Aizen banner (brackets cleaned in memory) to compact WebP."""
    try:
        from PIL import Image

        with Image.open(src) as im:
            rgb = clean_inner_brackets(im)
            if target_width and rgb.width > target_width:
                target_height = round(rgb.height * (target_width / rgb.width))
                rgb = rgb.resize((target_width, target_height), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            rgb.save(buf, format="WEBP", quality=quality, method=6)
            raw = buf.getvalue()
            return "data:image/webp;base64," + b64encode(raw).decode("ascii"), len(raw)
    except Exception as exc:
        print(f"Warning: WebP optimization unavailable ({exc}); embedding original PNG.")
        raw = src.read_bytes()
        return "data:image/png;base64," + b64encode(raw).decode("ascii"), len(raw)


def generate_embers(width: float, height: float, count: int, prefix: str,
                    seed: int, scale: float = 1.0) -> tuple[str, str]:
    """Generate deterministic drifting golden embers / reiatsu motes (pure CSS)."""
    rng = random.Random(seed)
    css_rules = []
    elements = []

    for i in range(count):
        band = i % 3
        if band == 0:
            cx = rng.uniform(width * 0.03, width * 0.46)
        elif band == 1:
            cx = rng.uniform(width * 0.57, width * 0.96)
        else:
            cx = rng.uniform(width * 0.05, width * 0.95)

        cy = rng.uniform(height * 0.54, height * 0.99)
        r = rng.choices([0.8, 1.15, 1.5, 1.9, 2.3], weights=[28, 30, 22, 13, 7])[0] * scale
        rise = rng.uniform(height * 0.36, height * 0.80)
        drift_x = rng.uniform(-24 * scale, 28 * scale)
        dur = rng.uniform(7.5, 15.0)
        delay = -rng.uniform(0, dur)
        peak_op = rng.uniform(0.50, 0.92) if r < 1.85 * scale else rng.uniform(0.32, 0.65)
        color = rng.choices(
            [T.GOLD_PALE, T.GOLD_BRIGHT, T.GOLD_MID, "#DFB85A"],
            weights=[22, 38, 26, 14],
        )[0]
        soft = i % 5 == 0
        filt = f' filter="url(#{prefix}-ember-glow)"' if soft else ""

        css_rules.append(
            f"@keyframes {prefix}e{i} {{"
            f" 0% {{ transform: translate(0px, 0px) scale(0.75); opacity: 0; }}"
            f" 16% {{ opacity: {peak_op:.2f}; }}"
            f" 78% {{ opacity: {peak_op * 0.65:.2f}; }}"
            f" 100% {{ transform: translate({drift_x:.1f}px, -{rise:.1f}px) scale(0.35); opacity: 0; }}"
            f"}}"
            f" .{prefix}e{i} {{ animation: {prefix}e{i} {dur:.2f}s ease-in-out {delay:.2f}s infinite; "
            f"transform-box: fill-box; transform-origin: center; }}"
        )
        elements.append(
            f'<circle class="{prefix}e{i}" cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.2f}" '
            f'fill="{color}" opacity="{peak_op * 0.55:.2f}"{filt}/>'
        )

    for j in range(5):
        wx = rng.uniform(width * 0.09, width * 0.87)
        wy = rng.uniform(height * 0.18, height * 0.82)
        wrx = rng.uniform(18, 38) * scale
        wry = rng.uniform(0.6, 1.0) * scale
        dur = rng.uniform(11, 18)
        delay = -rng.uniform(0, dur)
        css_rules.append(
            f"@keyframes {prefix}w{j} {{"
            f" 0% {{ transform: translateX({-18 * scale:.1f}px); opacity: 0; }}"
            f" 35%, 65% {{ opacity: 0.18; }}"
            f" 100% {{ transform: translateX({30 * scale:.1f}px); opacity: 0; }}"
            f"}}"
            f" .{prefix}w{j} {{ animation: {prefix}w{j} {dur:.2f}s ease-in-out {delay:.2f}s infinite; }}"
        )
        elements.append(
            f'<ellipse class="{prefix}w{j}" cx="{wx:.1f}" cy="{wy:.1f}" rx="{wrx:.1f}" ry="{wry:.2f}" '
            f'fill="{T.GOLD_BRIGHT}" opacity="0"/>'
        )

    return "\n    ".join(css_rules), "\n    ".join(elements)


def build_hero_variant(output_path: Path, width: int, height: int,
                       prefix: str, target_img_w: int | None,
                       ember_count: int, seed: int, mobile: bool = False) -> None:
    """Render an animated Obsidian & Gold hero banner framed taller around aizen_banner_dark."""
    data_uri, raw_bytes = encode_banner_data_uri(BANNER_SRC, target_width=target_img_w)

    # Preserve exact 3:1 aspect ratio of aizen_banner_dark.png centered in the bolder frame
    img_w = float(width)
    img_h = img_w / 3.0
    img_y = (height - img_h) / 2.0

    # Key focal positions scaled from the 1500x500 artwork
    kanji_cx = img_w * (422.0 / 1500.0)
    kanji_cy = img_y + img_h * (222.0 / 500.0)
    right_cx = img_w * (1110.0 / 1500.0)
    right_cy = img_y + img_h * (340.0 / 500.0)
    div_x = img_w * (803.0 / 1500.0)
    div_y0 = img_y + img_h * (90.0 / 500.0)
    div_y1 = img_y + img_h * (410.0 / 500.0)

    rx = T.OUTER_RX
    perim = 2 * (width - 1) + 2 * (height - 1) - 8 * rx + 2 * math.pi * rx
    scale = 0.72 if mobile else 1.0
    ember_css, ember_nodes = generate_embers(
        width, height, count=ember_count, prefix=prefix, seed=seed, scale=scale
    )

    bx, by, b_arm = (8.5, 8.5, 13.0) if mobile else (11.0, 11.0, 18.0)
    bracket_d = (
        f"M{bx} {by + b_arm}V{by}H{bx + b_arm}"
        f"M{width - bx - b_arm} {by}H{width - bx}V{by + b_arm}"
        f"M{width - bx} {height - by - b_arm}V{height - by}H{width - bx - b_arm}"
        f"M{bx + b_arm} {height - by}H{bx}V{height - by - b_arm}"
    )

    # Subtle ambient top & bottom hairline bands so the taller frame feels intentional
    band_top_y = max(14.0, img_y * 0.55)
    band_bot_y = height - band_top_y
    stamp_size = 7.5 if mobile else 8.8
    grid_step = 24

    svg = f"""<svg xmlns="{T.SVG_NS}" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="藍染 惣右介 · AizenIndex">
  <title>藍染 惣右介 · AizenIndex</title>
  <defs>
    <clipPath id="{prefix}-clip">
      <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="{rx}"/>
    </clipPath>

    <pattern id="{prefix}-micro-grid" width="{grid_step}" height="{grid_step}" patternUnits="userSpaceOnUse">
      <path d="M {grid_step} 0 L 0 0 0 {grid_step}" fill="none" stroke="{T.GOLD_MID}" stroke-opacity="0.055" stroke-width="0.6"/>
    </pattern>

    <radialGradient id="{prefix}-aura-kanji" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{T.GOLD_BRIGHT}" stop-opacity="0.34"/>
      <stop offset="48%" stop-color="{T.GOLD_MID}" stop-opacity="0.12"/>
      <stop offset="100%" stop-color="{T.GOLD_MID}" stop-opacity="0"/>
    </radialGradient>

    <radialGradient id="{prefix}-aura-right" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{T.GOLD_MID}" stop-opacity="0.17"/>
      <stop offset="60%" stop-color="{T.GOLD_DEEP}" stop-opacity="0.05"/>
      <stop offset="100%" stop-color="{T.GOLD_DEEP}" stop-opacity="0"/>
    </radialGradient>

    <radialGradient id="{prefix}-stage-glow" cx="50%" cy="52%" r="60%">
      <stop offset="0%" stop-color="{T.GOLD_DEEP}" stop-opacity="0.11"/>
      <stop offset="100%" stop-color="#020203" stop-opacity="0"/>
    </radialGradient>

    <linearGradient id="{prefix}-edge-top" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#020203" stop-opacity="0.96"/>
      <stop offset="45%" stop-color="#020203" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="#000000" stop-opacity="0"/>
    </linearGradient>

    <linearGradient id="{prefix}-edge-bot" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#000000" stop-opacity="0"/>
      <stop offset="58%" stop-color="#040507" stop-opacity="0.58"/>
      <stop offset="100%" stop-color="{T.CANVAS_BG}" stop-opacity="0.96"/>
    </linearGradient>

    <linearGradient id="{prefix}-div-ext" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{T.GOLD_MID}" stop-opacity="0"/>
      <stop offset="25%" stop-color="{T.GOLD_MID}" stop-opacity="0.22"/>
      <stop offset="75%" stop-color="{T.GOLD_MID}" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="{T.GOLD_MID}" stop-opacity="0"/>
    </linearGradient>

    <linearGradient id="{prefix}-divider-glow" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{T.GOLD_PALE}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{T.GOLD_PALE}" stop-opacity="0.88"/>
      <stop offset="100%" stop-color="{T.GOLD_PALE}" stop-opacity="0"/>
    </linearGradient>

    <linearGradient id="{prefix}-sheen-grad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{T.GOLD_MID}" stop-opacity="0.0"/>
      <stop offset="50%" stop-color="{T.GOLD_PALE}" stop-opacity="0.30"/>
      <stop offset="100%" stop-color="{T.GOLD_MID}" stop-opacity="0.0"/>
    </linearGradient>

    <filter id="{prefix}-ember-glow" x="-120%" y="-120%" width="340%" height="340%">
      <feGaussianBlur stdDeviation="1.4"/>
    </filter>
  </defs>

  <style>
    @keyframes {prefix}-breathe {{
      0%, 100% {{ opacity: 0.36; transform: scale(0.96); }}
      50% {{ opacity: 0.74; transform: scale(1.06); }}
    }}
    @keyframes {prefix}-right-breathe {{
      0%, 100% {{ opacity: 0.25; }}
      50% {{ opacity: 0.65; }}
    }}
    @keyframes {prefix}-divider-travel {{
      0% {{ transform: translateY({-42 * scale:.1f}px); opacity: 0; }}
      20% {{ opacity: 0.9; }}
      80% {{ opacity: 0.75; }}
      100% {{ transform: translateY({div_y1 - div_y0 - 30 * scale:.1f}px); opacity: 0; }}
    }}
    @keyframes {prefix}-border-sheen {{
      0% {{ stroke-dashoffset: {perim:.1f}; opacity: 0; }}
      8% {{ opacity: 0.72; }}
      85% {{ opacity: 0.55; }}
      100% {{ stroke-dashoffset: 0; opacity: 0; }}
    }}
    @keyframes {prefix}-bracket-pulse {{
      0%, 100% {{ stroke-opacity: 0.36; }}
      50% {{ stroke-opacity: 0.72; }}
    }}
    @keyframes {prefix}-scan {{
      0% {{ transform: translateX({-220 * scale:.1f}px); opacity: 0; }}
      18% {{ opacity: 0.22; }}
      50% {{ opacity: 0.14; }}
      82% {{ opacity: 0.22; }}
      100% {{ transform: translateX({width + 220 * scale:.1f}px); opacity: 0; }}
    }}
    .{prefix}-aura-l {{
      animation: {prefix}-breathe 7.2s ease-in-out infinite;
      transform-origin: {kanji_cx:.1f}px {kanji_cy:.1f}px;
      mix-blend-mode: screen;
    }}
    .{prefix}-aura-r {{
      animation: {prefix}-right-breathe 9.4s ease-in-out -3.2s infinite;
      mix-blend-mode: screen;
    }}
    .{prefix}-divider-glint {{
      animation: {prefix}-divider-travel 6.4s ease-in-out infinite;
    }}
    .{prefix}-sheen-ring {{
      stroke-dasharray: {200 * scale:.1f} {perim - 200 * scale:.1f};
      animation: {prefix}-border-sheen 11s linear infinite;
    }}
    .{prefix}-brackets {{
      animation: {prefix}-bracket-pulse 6.5s ease-in-out infinite;
    }}
    .{prefix}-sweep {{
      animation: {prefix}-scan 14s ease-in-out -4s infinite;
      mix-blend-mode: screen;
    }}
    .{prefix}-stamp {{
      font-family: {T.FONT_MONO};
      font-size: {stamp_size:.1f}px;
      letter-spacing: 2.2px;
      fill: {T.TEXT_MUTED};
      opacity: 0.56;
    }}
    {ember_css}
    @media (prefers-reduced-motion: reduce) {{
      .{prefix}-aura-l, .{prefix}-aura-r, .{prefix}-divider-glint,
      .{prefix}-sheen-ring, .{prefix}-brackets, .{prefix}-sweep, circle, ellipse {{
        animation: none !important;
      }}
    }}
  </style>

  <!-- Deep obsidian stage -->
  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="{rx}" fill="#020203"/>

  <!-- Clipped artwork & continuous atmospheric layers -->
  <g clip-path="url(#{prefix}-clip)">
    <!-- Subtle texture in the expanded top & bottom frame margins -->
    <rect width="{width}" height="{height}" fill="url(#{prefix}-micro-grid)"/>
    <rect width="{width}" height="{height}" fill="url(#{prefix}-stage-glow)"/>

    <!-- Original AizenIndex banner centered uncropped with inner brackets removed -->
    <image x="0" y="{img_y:.1f}" width="{img_w:.1f}" height="{img_h:.1f}" preserveAspectRatio="xMidYMid meet" href="{data_uri}"/>

    <!-- Feather top & bottom seams into the obsidian frame -->
    <rect x="0" y="0" width="{width}" height="{img_y + 24:.1f}" fill="url(#{prefix}-edge-top)"/>
    <rect x="0" y="{img_y + img_h - 28:.1f}" width="{width}" height="{img_y + 28:.1f}" fill="url(#{prefix}-edge-bot)"/>

    <!-- Subtle vertical divider extension tying artwork into taller frame -->
    <line x1="{div_x:.1f}" y1="{band_top_y + 8:.1f}" x2="{div_x:.1f}" y2="{band_bot_y - 8:.1f}" stroke="url(#{prefix}-div-ext)" stroke-width="0.9"/>

    <!-- Minimal frame typography inside the top breathing margin -->
    <text x="{bx + 18:.1f}" y="{band_top_y + 4:.1f}" class="{prefix}-stamp">AIZENINDEX · ARCHIVE</text>
    <text x="{width - bx - 18:.1f}" y="{band_top_y + 4:.1f}" text-anchor="end" class="{prefix}-stamp">OBSIDIAN · GOLD</text>

    <!-- Subtle bottom hairline tying smoothly into the unified dashboard directly beneath -->
    <line x1="{bx + 18:.1f}" y1="{band_bot_y:.1f}" x2="{width - bx - 18:.1f}" y2="{band_bot_y:.1f}" stroke="{T.GOLD_MID}" stroke-opacity="0.11" stroke-width="0.8"/>

    <!-- Breathing golden aura behind 藍染 惣右介 kanji -->
    <ellipse class="{prefix}-aura-l" cx="{kanji_cx:.1f}" cy="{kanji_cy:.1f}" rx="{222 * scale:.1f}" ry="{64 * scale:.1f}" fill="url(#{prefix}-aura-kanji)" opacity="0.38"/>

    <!-- Faint atmospheric warmth behind right silhouette -->
    <ellipse class="{prefix}-aura-r" cx="{right_cx:.1f}" cy="{right_cy:.1f}" rx="{162 * scale:.1f}" ry="{92 * scale:.1f}" fill="url(#{prefix}-aura-right)" opacity="0.28"/>

    <!-- Ultra-subtle diagonal gold mist sweep -->
    <g transform="skewX(-18)">
      <rect class="{prefix}-sweep" x="0" y="0" width="{145 * scale:.1f}" height="{height}" fill="url(#{prefix}-sheen-grad)" opacity="0"/>
    </g>

    <!-- Drifting golden embers / reiatsu motes across full taller canvas -->
    <g aria-hidden="true">
    {ember_nodes}
    </g>

    <!-- Traveling glint along the banner's vertical gold divider -->
    <rect class="{prefix}-divider-glint" x="{div_x - 0.7:.1f}" y="{div_y0 + 4:.1f}" width="1.4" height="{56 * scale:.1f}" rx="0.7" fill="url(#{prefix}-divider-glow)" opacity="0"/>
  </g>

  <!-- Outer rounded border matching the unified dashboard -->
  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="{rx}" fill="none" stroke="{T.OUTER_BORDER}" stroke-width="1"/>

  <!-- Periodic luminous gold border sheen -->
  <rect class="{prefix}-sheen-ring" x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="{rx}" fill="none" stroke="{T.GOLD_BRIGHT}" stroke-opacity="0.72" stroke-width="1.1" opacity="0"/>

  <!-- Single unified animated corner-bracket frame -->
  <path class="{prefix}-brackets" d="{bracket_d}" fill="none" stroke="{T.CORNER_GOLD}" stroke-opacity="{T.CORNER_OPACITY}" stroke-width="1.15" stroke-linecap="square"/>
</svg>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(svg, encoding="utf-8", newline="\n")
    print(
        f"Wrote {output_path} ({output_path.stat().st_size:,} bytes; "
        f"embedded banner {raw_bytes:,} bytes raw)"
    )


def main() -> None:
    build_hero_variant(
        ASSETS_DIR / "hero.svg",
        width=T.DESKTOP_WIDTH,
        height=T.DESKTOP_HERO_HEIGHT,
        prefix="hd",
        target_img_w=None,
        ember_count=34,
        seed=20260620,
        mobile=False,
    )
    build_hero_variant(
        ASSETS_DIR / "hero-mobile.svg",
        width=T.MOBILE_WIDTH,
        height=T.MOBILE_HERO_HEIGHT,
        prefix="hm",
        target_img_w=840,
        ember_count=20,
        seed=20260621,
        mobile=True,
    )


if __name__ == "__main__":
    main()
