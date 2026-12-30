"""Shared Obsidian & Gold design system tokens and SVG primitives for AizenIndex."""

from html import escape

SVG_NS = "http://www.w3.org/2000/svg"

# Unified Obsidian & Gold Palette
BG = "#0A0B0E"
CELL_EMPTY = "#141310"
BORDER = "#242018"
DIVIDER = "#C8A24B"
DIVIDER_OPACITY = "0.18"
CORNER_GOLD = "#D4AF37"
CORNER_OPACITY = "0.40"

TEXT_PRIMARY = "#F2EDE2"
TEXT_BODY = "#C9C2B4"
TEXT_MUTED = "#8A8478"
TEXT_DIM = "#635E53"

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

# Geometry tokens
CARD_RX = 10
FULL_WIDTH = 860
COL_WIDTH = 276  # 3 * 276 + 2 * 16 = 860 exact match
COL_HEIGHT = 208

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


def corner_brackets(width: float, height: float, inset: float = 7.5,
                    arm: float = 9.5, color: str = CORNER_GOLD,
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
               bg: str = BG, border: str = BORDER,
               brackets: bool = True, inset: float = 7.5,
               arm: float = 9.5) -> str:
    """Render the shared Obsidian & Gold rounded card container and brackets."""
    parts = [
        f'<rect x="0.5" y="0.5" width="{width - 1:.1f}" height="{height - 1:.1f}" '
        f'rx="{rx}" fill="{bg}" stroke="{border}" stroke-width="1"/>'
    ]
    if brackets:
        parts.append(corner_brackets(width, height, inset=inset, arm=arm))
    return "\n  ".join(parts)


def card_header(width: float, pad_x: float, title: str, icon_path: str,
                right_html: str = "", title_y: float = 29,
                line_y: float = 46, icon_size: float = 15,
                title_size: float = 13.5) -> str:
    """Render a consistent header bar (icon + title + faint gold hairline)."""
    icon_y = title_y - icon_size + 2.2
    return (
        f'{icon_svg(pad_x, icon_y, icon_path, size=icon_size, stroke=GOLD_MID, stroke_width=1.75)}'
        f'<text x="{pad_x + icon_size + 8:.1f}" y="{title_y:.1f}" '
        f'class="card-title" font-size="{title_size}">{escape(title)}</text>'
        f'{right_html}'
        f'<line x1="{pad_x:.1f}" y1="{line_y:.1f}" x2="{width - pad_x:.1f}" y2="{line_y:.1f}" '
        f'stroke="{DIVIDER}" stroke-opacity="{DIVIDER_OPACITY}" stroke-width="1"/>'
    )


def base_css() -> str:
    """Base shared SVG stylesheet (zero external URLs)."""
    return f"""
    text {{
      font-family: {FONT_SANS};
      -webkit-font-smoothing: antialiased;
    }}
    .card-title {{
      fill: {TEXT_PRIMARY};
      font-weight: 600;
      letter-spacing: -0.2px;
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
