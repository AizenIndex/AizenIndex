"""Shared Obsidian & Gold design system tokens and SVG primitives for AizenIndex."""

from html import escape

SVG_NS = "http://www.w3.org/2000/svg"

# Unified Obsidian & Gold Palette
CANVAS_BG = "#060709"
BG = "#0A0B0E"
CARD_BG_OPACITY = "0.88"
CELL_EMPTY = "#141310"
BORDER = "#242018"
OUTER_BORDER = "#2A241A"
DIVIDER = "#C8A24B"
DIVIDER_OPACITY = "0.20"
CORNER_GOLD = "#D4AF37"
CORNER_OPACITY = "0.42"

TEXT_PRIMARY = "#F2EDE2"
TEXT_BODY = "#C9C2B4"
TEXT_MUTED = "#8A8478"
TEXT_DIM = "#686257"

GOLD_PALE = "#FFF3C4"
GOLD_BRIGHT = "#E5C573"
GOLD_MID = "#C8A24B"
GOLD_DEEP = "#8C6F2E"

# Contribution snake palette (Obsidian & Gold)
SNAKE_DOTS = ("#141310", "#3D3219", "#735C26", "#B5903B", "#F0CE75")
SNAKE_COLOR = "#FFF3C4"

# Language bar tones (gold / amber / stone — zero neon)
LANG_COLORS = (
    "#F0CE75",  # Luminous pale gold
    "#D4AF37",  # Imperial gold
    "#A88332",  # Antique bronze
    "#78612C",  # Burnished brass
    "#8A8478",  # Warm stone
    "#4D473C",  # Dark obsidian-stone
)

# Unified 2-image layout geometry tokens
OUTER_RX = 12
CARD_RX = 10

DESKTOP_WIDTH = 840
DESKTOP_HERO_HEIGHT = 352
DESKTOP_PAD = 15
DESKTOP_GAP = 12
DESKTOP_COL_W = 262  # 3 * 262 + 2 * 12 = 810; 15 + 810 + 15 = 840 exact
DESKTOP_INNER_W = DESKTOP_WIDTH - DESKTOP_PAD * 2  # 810

MOBILE_WIDTH = 420
MOBILE_HERO_HEIGHT = 216
MOBILE_PAD = 12
MOBILE_GAP = 12
MOBILE_INNER_W = MOBILE_WIDTH - MOBILE_PAD * 2  # 396

# Self-contained system typography (zero external font URLs)
FONT_SANS = (
    'ui-sans-serif, -apple-system, BlinkMacSystemFont, "Segoe UI", '
    'system-ui, sans-serif'
)
FONT_MONO = (
    'ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, monospace'
)
FONT_CJK = (
    '"Yu Mincho", "Hiragino Mincho ProN", "Noto Serif JP", '
    '"MS PMincho", Georgia, serif'
)

# Monochrome 24x24 Lucide-style vector icon paths
ICON_CODE = "m7 6-6 6 6 6m10-12 6 6-6 6M14 3l-4 18"
ICON_LAYERS = "M12 2 2 7l10 5 10-5-10-5ZM2 17l10 5 10-5M2 12l10 5 10-5"
ICON_CPU = (
    "M6 6h12v12H6zM9 1v3m6-3v3M9 20v3m6-3v3M20 9h3m-3 6h3M1 9h3m-3 6h3"
)
ICON_CALENDAR = (
    "M5 5h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2Z"
    "M8 3v4m8-4v4M3 10h18"
)
ICON_ACTIVITY = "M2 12h5l3-9 4 18 3-9h5"
ICON_STAR = (
    "M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77"
    "l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2Z"
)
ICON_COMMIT = "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM2 12h7m6 0h7"
ICON_PR = (
    "M6 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM6 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z"
    "M18 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM6 9v6M18 15V9a3 3 0 0 0-3-3h-3"
    "m3-3-3 3 3 3"
)
ICON_ISSUE = "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20ZM12 8v4m0 4h.01"
ICON_REPO = (
    "M4 19.5V5a2.5 2.5 0 0 1 2.5-2.5H20v15H6.5a2.5 2.5 0 0 0-2.5 2.5Z"
    "M6.5 17.5a2.5 2.5 0 0 0 0 5H20M9 7h7"
)
ICON_SPARK = (
    "M12 2l2.1 6.4L20.5 10.5l-6.4 2.1L12 19l-2.1-6.4L3.5 10.5l6.4-2.1L12 2Z"
)
ICON_MUSIC = (
    "M9 18V5l12-2v13M9 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z"
    "M21 16a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z"
)


def icon_svg(x: float, y: float, path: str, size: float = 14,
             stroke: str = GOLD_MID, stroke_width: float = 1.75,
             opacity: float = 1.0) -> str:
    """Render a crisp monochrome inline SVG stroke icon."""
    scale = size / 24.0
    op = f' opacity="{opacity:.2f}"' if opacity < 1.0 else ""
    return (
        f'<path d="{path}" fill="none" stroke="{stroke}" '
        f'stroke-width="{stroke_width:.2f}" stroke-linecap="round" '
        f'stroke-linejoin="round"{op} '
        f'transform="translate({x:.2f} {y:.2f}) scale({scale:.4f})"/>'
    )


def corner_brackets(width: float, height: float, inset: float = 7.0,
                    arm: float = 9.0, color: str = CORNER_GOLD,
                    opacity: str = CORNER_OPACITY,
                    stroke_width: float = 1.1) -> str:
    """Render minimal L-shaped gold corner-bracket accents matching the hero banner."""
    x0, y0 = inset, inset
    x1, y1 = width - inset, height - inset
    d = (
        f"M{x0:.1f} {y0 + arm:.1f}V{y0:.1f}H{x0 + arm:.1f}"
        f"M{x1 - arm:.1f} {y0:.1f}H{x1:.1f}V{y0 + arm:.1f}"
        f"M{x1:.1f} {y1 - arm:.1f}V{y1:.1f}H{x1 - arm:.1f}"
        f"M{x0 + arm:.1f} {y1:.1f}H{x0:.1f}V{y1 - arm:.1f}"
    )
    return (
        f'<path d="{d}" fill="none" stroke="{color}" '
        f'stroke-opacity="{opacity}" stroke-width="{stroke_width:.2f}" '
        f'stroke-linecap="square"/>'
    )


def card_frame(width: float, height: float, rx: int = CARD_RX,
               bg: str = BG, bg_opacity: str = CARD_BG_OPACITY,
               border: str = BORDER, brackets: bool = True,
               inset: float = 7.0, arm: float = 9.0) -> str:
    """Render the shared semi-transparent Obsidian & Gold glass panel container."""
    parts = [
        f'<rect x="0.5" y="0.5" width="{width - 1:.1f}" height="{height - 1:.1f}" '
        f'rx="{rx}" fill="{bg}" fill-opacity="{bg_opacity}" stroke="{border}" stroke-width="1"/>',
        f'<line x1="{rx}" y1="1.1" x2="{width - rx:.1f}" y2="1.1" '
        f'stroke="{GOLD_BRIGHT}" stroke-opacity="0.09" stroke-width="0.8"/>',
    ]
    if brackets:
        parts.append(corner_brackets(width, height, inset=inset, arm=arm))
    return "\n    ".join(parts)


def card_header(width: float, pad_x: float, title: str, icon_path: str,
                right_html: str = "", title_y: float = 29,
                line_y: float = 46, icon_size: float = 16,
                title_size: float = 14.5) -> str:
    """Render a consistent header bar (icon + title + faint gold hairline)."""
    icon_y = title_y - icon_size + 2.4
    return (
        f'{icon_svg(pad_x, icon_y, icon_path, size=icon_size, stroke=GOLD_MID, stroke_width=1.8)}'
        f'<text x="{pad_x + icon_size + 8:.1f}" y="{title_y:.1f}" '
        f'class="card-title" font-size="{title_size:.1f}">{escape(title)}</text>'
        f'{right_html}'
        f'<line x1="{pad_x:.1f}" y1="{line_y:.1f}" x2="{width - pad_x:.1f}" y2="{line_y:.1f}" '
        f'stroke="{DIVIDER}" stroke-opacity="{DIVIDER_OPACITY}" stroke-width="1"/>'
    )


def canvas_backdrop_defs(prefix: str, width: int, height: int) -> str:
    """Shared gradients, grid pattern, and clip mask for the unified dashboard canvas."""
    return f"""
    <clipPath id="{prefix}-canvas-clip">
      <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="{OUTER_RX}"/>
    </clipPath>
    <pattern id="{prefix}-grid-minor" width="24" height="24" patternUnits="userSpaceOnUse">
      <path d="M 24 0 L 0 0 0 24" fill="none" stroke="{GOLD_MID}" stroke-opacity="0.09" stroke-width="0.6"/>
    </pattern>
    <pattern id="{prefix}-grid-major" width="96" height="96" patternUnits="userSpaceOnUse">
      <path d="M 96 0 L 0 0 0 96" fill="none" stroke="{GOLD_BRIGHT}" stroke-opacity="0.14" stroke-width="0.8"/>
      <circle cx="0" cy="0" r="1.2" fill="{GOLD_BRIGHT}" fill-opacity="0.22"/>
    </pattern>
    <radialGradient id="{prefix}-glow-tr" cx="84%" cy="18%" r="54%">
      <stop offset="0%" stop-color="{GOLD_MID}" stop-opacity="0.16"/>
      <stop offset="55%" stop-color="{GOLD_DEEP}" stop-opacity="0.05"/>
      <stop offset="100%" stop-color="{CANVAS_BG}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="{prefix}-glow-bl" cx="16%" cy="82%" r="58%">
      <stop offset="0%" stop-color="{GOLD_MID}" stop-opacity="0.13"/>
      <stop offset="55%" stop-color="{GOLD_DEEP}" stop-opacity="0.04"/>
      <stop offset="100%" stop-color="{CANVAS_BG}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="{prefix}-glow-mid" cx="50%" cy="46%" r="48%">
      <stop offset="0%" stop-color="{GOLD_BRIGHT}" stop-opacity="0.07"/>
      <stop offset="100%" stop-color="{CANVAS_BG}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="{prefix}-diag-wash" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{GOLD_BRIGHT}" stop-opacity="0.05"/>
      <stop offset="48%" stop-color="{GOLD_MID}" stop-opacity="0.0"/>
      <stop offset="100%" stop-color="{GOLD_DEEP}" stop-opacity="0.06"/>
    </linearGradient>
    <radialGradient id="{prefix}-vignette" cx="50%" cy="50%" r="68%">
      <stop offset="55%" stop-color="{CANVAS_BG}" stop-opacity="0"/>
      <stop offset="100%" stop-color="#020203" stop-opacity="0.58"/>
    </radialGradient>
    <linearGradient id="{prefix}-kanji-grad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{GOLD_BRIGHT}" stop-opacity="0.12"/>
      <stop offset="55%" stop-color="{GOLD_MID}" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="{GOLD_DEEP}" stop-opacity="0.03"/>
    </linearGradient>"""


def canvas_backdrop_layers(prefix: str, width: int, height: int,
                           mobile: bool = False) -> str:
    """Render one continuous atmospheric Obsidian & Gold backdrop behind all cards."""
    if mobile:
        arc_cx, arc_cy, r1, r2 = width * 0.72, height * 0.34, 150, 218
        k_main = (
            f'<text x="{width * 0.50:.0f}" y="295" text-anchor="middle" '
            f'class="cjk" font-size="164" font-weight="700" letter-spacing="14" '
            f'fill="url(#{prefix}-kanji-grad)">藍染</text>'
        )
        k_sub = (
            f'<text x="{width * 0.50:.0f}" y="780" text-anchor="middle" '
            f'class="cjk" font-size="122" font-weight="700" letter-spacing="10" '
            f'fill="url(#{prefix}-kanji-grad)" opacity="0.78">惣右介</text>'
        )
    else:
        arc_cx, arc_cy, r1, r2 = width * 0.78, height * 0.32, 220, 315
        k_main = (
            f'<text x="{width - 178}" y="268" text-anchor="middle" '
            f'class="cjk" font-size="192" font-weight="700" letter-spacing="16" '
            f'fill="url(#{prefix}-kanji-grad)">藍染</text>'
        )
        k_sub = (
            f'<text x="195" y="{height - 62}" text-anchor="middle" '
            f'class="cjk" font-size="136" font-weight="700" letter-spacing="12" '
            f'fill="url(#{prefix}-kanji-grad)" opacity="0.72">惣右介</text>'
        )

    # Sparse subtle gold dust motes across the canvas (visible in gutters & margins)
    motes = (
        (0.08, 0.04, 1.1), (0.31, 0.02, 0.9), (0.64, 0.03, 1.2), (0.93, 0.06, 1.0),
        (0.03, 0.31, 1.0), (0.97, 0.29, 1.2), (0.50, 0.30, 0.9), (0.04, 0.64, 1.1),
        (0.96, 0.66, 0.9), (0.33, 0.645, 1.15), (0.67, 0.645, 1.0), (0.12, 0.97, 1.0),
        (0.52, 0.98, 1.1), (0.89, 0.97, 0.95),
    )
    mote_svg = "".join(
        f'<circle cx="{mx * width:.1f}" cy="{my * height:.1f}" r="{mr:.2f}" '
        f'fill="{GOLD_BRIGHT}" fill-opacity="0.28"/>'
        for mx, my, mr in motes
    )

    return f"""
  <g clip-path="url(#{prefix}-canvas-clip)" aria-hidden="true">
    <rect width="{width}" height="{height}" fill="{CANVAS_BG}"/>
    <rect width="{width}" height="{height}" fill="url(#{prefix}-glow-tr)"/>
    <rect width="{width}" height="{height}" fill="url(#{prefix}-glow-bl)"/>
    <rect width="{width}" height="{height}" fill="url(#{prefix}-glow-mid)"/>
    <rect width="{width}" height="{height}" fill="url(#{prefix}-diag-wash)"/>
    <rect width="{width}" height="{height}" fill="url(#{prefix}-grid-minor)"/>
    <rect width="{width}" height="{height}" fill="url(#{prefix}-grid-major)"/>
    <!-- Delicate drafting lines & astrolabe rings -->
    <line x1="0" y1="{height * 0.28:.1f}" x2="{width}" y2="{height * 0.12:.1f}" stroke="{GOLD_MID}" stroke-opacity="0.09" stroke-width="0.9"/>
    <line x1="0" y1="{height * 0.72:.1f}" x2="{width}" y2="{height * 0.88:.1f}" stroke="{GOLD_MID}" stroke-opacity="0.075" stroke-width="0.9"/>
    <circle cx="{arc_cx:.1f}" cy="{arc_cy:.1f}" r="{r1}" fill="none" stroke="{GOLD_MID}" stroke-opacity="0.11" stroke-width="0.9"/>
    <circle cx="{arc_cx:.1f}" cy="{arc_cy:.1f}" r="{r2}" fill="none" stroke="{GOLD_BRIGHT}" stroke-opacity="0.07" stroke-width="0.9" stroke-dasharray="3 7"/>
    <!-- Low-opacity Japanese kanji watermark calligraphy -->
    {k_main}
    {k_sub}
    {mote_svg}
    <rect width="{width}" height="{height}" fill="url(#{prefix}-vignette)"/>
  </g>"""


def base_css() -> str:
    """Base shared SVG stylesheet (zero external URLs)."""
    return f"""
    text {{
      font-family: {FONT_SANS};
      -webkit-font-smoothing: antialiased;
    }}
    .card-title {{
      fill: {TEXT_PRIMARY};
      font-weight: 620;
      letter-spacing: -0.25px;
    }}
    .mono {{
      font-family: {FONT_MONO};
      font-variant-numeric: tabular-nums;
    }}
    .cjk {{
      font-family: {FONT_CJK};
    }}
    """


def xml_escape(text: str) -> str:
    return escape(str(text), quote=True)
