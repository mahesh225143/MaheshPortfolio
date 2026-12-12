#!/usr/bin/env python3
"""Generate animated SVG profile cards for GitHub profile README.

Produces 18 self-contained SVG cards in ``profile/cards/`` that work inside
GitHub's ``<img>`` sandbox (no JavaScript, inline ``<style>`` + SMIL only,
WOFF fonts subsetted per card with fontTools and embedded as base64 data URIs,
exact layout measured via ``hmtx``, simple-icons paths from ``profile/icons.json``,
all ``&`` escaped, ``prefers-reduced-motion`` support, and ``STATIC=1`` mode).
"""

from __future__ import annotations

import base64
import datetime as dt
import hashlib
import html
import io
import json
import math
import os
import random
import re
import ssl
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw

# ---------------------------------------------------------------------------
# Paths & Environment
# ---------------------------------------------------------------------------

ROOT_DIR = Path(__file__).resolve().parent
REPO_DIR = ROOT_DIR.parent
FONTS_DIR = ROOT_DIR / "fonts"
ASSETS_DIR = ROOT_DIR / "assets"
CARDS_DIR = ROOT_DIR / "cards"
ICONS_PATH = ROOT_DIR / "icons.json"

STATIC = os.environ.get("STATIC", "0").strip() == "1"
USERNAME = os.environ.get("GITHUB_USERNAME", "mahesh225143").strip() or "mahesh225143"
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()

# ---------------------------------------------------------------------------
# Color Palette (Charcoal + Warm Earth/Fruit Accents — Zero Purple/Cyan Neon)
# ---------------------------------------------------------------------------

BG = "#0F1012"
BORDER = "#26292E"
SURFACE = "#16181C"
SURFACE_ALT = "#1C1E22"
TEXT = "#F3EEE6"
MUTED = "#A29C94"

TANGERINE = "#FF8A3D"
BUTTER = "#FFD45C"
SAGE = "#8FD694"
BLUSH = "#FF9EB1"

HEAT = ["#1C1E22", "#2E4429", "#4C7A38", "#8FD694", "#FFD45C", "#FF8A3D"]
CARD_RADIUS = 18

# ---------------------------------------------------------------------------
# Personal Profile Configuration
# ---------------------------------------------------------------------------

PROFILE = {
    "username": USERNAME,
    "name": "Mahesh Kumar Pallagani",
    "name_lines": ["Mahesh Kumar", "Pallagani"],
    "roles": [
        "Full Stack MERN Developer",
        "Adobe Workfront & Fusion Dev",
        "REST API & Integration Engineer",
        "Enterprise Automation Specialist",
    ],
    "location": "Hyderabad, India",
    "experience": "2.6+ yrs · Summer Solutions & Deloitte",
    "college": "Bharath University, Chennai · B.Tech CSE (2018–2022)",
    "learning": "GraphQL, AWS & AI Workflow Automation",
    "status": "Believe it! · Building",
    "email": "maheshjob1234@gmail.com",
    "linkedin": "https://www.linkedin.com/in/mahesh225",
    "github": f"https://github.com/{USERNAME}",
    "leetcode": f"https://leetcode.com/u/{USERNAME}/",
    "geeksforgeeks": "https://www.geeksforgeeks.org/profile/maheshpallt19w?from=explore",
    "codechef": f"https://www.codechef.com/users/{USERNAME}",
    "hackerrank": f"https://www.hackerrank.com/profile/{USERNAME}",
}

# 36 tools across 3 tilted 3D rings (12 per ring)
TECH_RINGS = [
    {
        "title": "FRONTEND & LANGUAGES",
        "color": TANGERINE,
        "tilt": -13,
        "dir": 1,
        "dur": 26,
        "items": [
            ("javascript", "JS"),
            ("typescript", "TS"),
            ("python", "Python"),
            ("openjdk", "Java"),
            ("html5", "HTML5"),
            ("css", "CSS3"),
            ("react", "React"),
            ("redux", "Redux"),
            ("nextdotjs", "Next.js"),
            ("tailwindcss", "Tailwind"),
            ("vite", "Vite"),
            ("webpack", "Webpack"),
        ],
    },
    {
        "title": "BACKEND, APIS & DATA",
        "color": BUTTER,
        "tilt": 11,
        "dir": -1,
        "dur": 28,
        "items": [
            ("nodedotjs", "Node.js"),
            ("express", "Express"),
            ("mongodb", "MongoDB"),
            ("mysql", "MySQL"),
            ("postgresql", "Postgres"),
            ("redis", "Redis"),
            ("graphql", "GraphQL"),
            ("json", "JSON"),
            ("jsonwebtokens", "JWT"),
            ("openapiinitiative", "REST API"),
            ("swagger", "Swagger"),
            ("razorpay", "Razorpay"),
        ],
    },
    {
        "title": "ENTERPRISE, CLOUD & DEVOPS",
        "color": SAGE,
        "tilt": -13,
        "dir": 1,
        "dur": 25,
        "items": [
            ("adobe", "Workfront"),
            ("salesforce", "Salesforce"),
            ("mulesoft", "MuleSoft"),
            ("amazonaws", "AWS"),
            ("docker", "Docker"),
            ("git", "Git"),
            ("github", "GitHub"),
            ("githubactions", "CI/CD"),
            ("postman", "Postman"),
            ("jira", "Jira"),
            ("confluence", "Confluence"),
            ("linux", "Linux"),
        ],
    },
]

PROJECTS = [
    {
        "file": "11a-project-1.svg",
        "name": "MangoBarProject",
        "visibility": "Public",
        "desc": "Full-stack React 19 + TypeScript application with Vite, Tailwind CSS, Framer Motion, and backend API services.",
        "lang": "TypeScript",
        "tech": ["react", "typescript", "tailwindcss", "vite"],
        "color": TANGERINE,
        "url": f"https://github.com/{USERNAME}/MangoBarProject",
    },
    {
        "file": "11b-project-2.svg",
        "name": "Ecommerce",
        "visibility": "Public",
        "desc": "Full-stack MERN store with Redux cart, role-based admin dashboard, product filters, and Razorpay integration.",
        "lang": "JavaScript",
        "tech": ["react", "redux", "nodedotjs", "mongodb", "razorpay"],
        "color": BLUSH,
        "url": f"https://github.com/{USERNAME}/Ecommerce",
    },
    {
        "file": "11c-project-3.svg",
        "name": "VoiceAuth-CCP-Module",
        "visibility": "Public",
        "desc": "TypeScript API module for voice authentication workflows and contact center platform (CCP) integration.",
        "lang": "TypeScript",
        "tech": ["typescript", "openapiinitiative", "json", "html5"],
        "color": SAGE,
        "url": f"https://github.com/{USERNAME}/VoiceAuth-CCP-Module",
    },
    {
        "file": "11d-project-4.svg",
        "name": "studentTracker",
        "visibility": "Public",
        "desc": "University student tracking platform engineered in TypeScript with structured academic records and views.",
        "lang": "TypeScript",
        "tech": ["typescript", "javascript", "css", "git"],
        "color": BUTTER,
        "url": f"https://github.com/{USERNAME}/studentTracker",
    },
    {
        "file": "11e-project-5.svg",
        "name": "Task-Manager-MERN",
        "visibility": "MERN App",
        "desc": "Secure MERN task manager with JWT auth, real-time updates, pagination, sorting, and optimized MongoDB queries.",
        "lang": "JavaScript",
        "tech": ["react", "nodedotjs", "express", "mongodb", "jsonwebtokens"],
        "color": TANGERINE,
        "url": f"https://github.com/{USERNAME}?tab=repositories",
    },
    {
        "file": "11f-project-6.svg",
        "name": "Workfront-Salesforce-Sync",
        "visibility": "Enterprise",
        "desc": "Adobe Workfront Fusion scenarios pushing new project data to Salesforce and syncing create, update, and delete flows.",
        "lang": "Fusion / REST",
        "tech": ["adobe", "salesforce", "openapiinitiative", "json"],
        "color": BLUSH,
        "url": f"https://github.com/{USERNAME}",
    },
    {
        "file": "11g-project-7.svg",
        "name": "WBS-Code-Automation",
        "visibility": "Enterprise",
        "desc": "Workfront Fusion automation handling WBS code provisioning and automated closure across activation workflows.",
        "lang": "Automation",
        "tech": ["adobe", "mulesoft", "postman", "jira"],
        "color": SAGE,
        "url": f"https://github.com/{USERNAME}",
    },
    {
        "file": "11h-project-8.svg",
        "name": "Request-Ack-Multi-Sync",
        "visibility": "Enterprise",
        "desc": "Automated requester acknowledgements and multi-system Workfront CRM/DAM integration via REST APIs and error handling.",
        "lang": "REST API",
        "tech": ["adobe", "javascript", "openapiinitiative", "json"],
        "color": BUTTER,
        "url": f"https://github.com/{USERNAME}",
    },
]

MORE_REPOS = [
    ("RESUME-BUILDER", "JavaScript", "Interactive resume builder app", TANGERINE),
    ("voice_biometrics", "Python", "Voice biometrics processing", BUTTER),
    ("Text_to_video", "Python / ML", "Text-to-video generation notebook", SAGE),
    ("Hospital", "Web App", "Online appointment booking system", BLUSH),
    ("ProjectConsult", "JavaScript", "Consulting services web platform", TANGERINE),
    ("Selenium-Testing", "Automation", "Selenium browser testing suite", SAGE),
    ("Movieswebsite", "JavaScript", "Movie discovery web interface", BUTTER),
    ("APITestingStudentDetails", "REST API", "Student API testing collection", BLUSH),
]

ENTERPRISE_WORK = [
    ("Workfront-Salesforce Sync", "Fusion · REST · OAuth", "Bidirectional project create, update, and delete synchronization.", TANGERINE),
    ("WBS & Request Automation", "Workfront · MuleSoft", "Automated WBS code closure and instant ticket acknowledgements.", BUTTER),
    ("Task Manager (MERN)", "React · Node · MongoDB", "JWT-authenticated task manager with real-time updates & pagination.", SAGE),
]

COMPETITIVE_PLATFORMS = [
    {
        "name": "LeetCode",
        "slug": "leetcode",
        "handle": "@mahesh225143",
        "metric": "32 Solved",
        "sub": "16 Easy · 14 Med · 2 Hard",
        "pct": 0.42,
        "color": TANGERINE,
        "sample": False,
    },
    {
        "name": "CodeChef",
        "slug": "codechef",
        "handle": "@mahesh225143",
        "metric": "1420 Rating",
        "sub": "2-Star · Contest Coder",
        "pct": 0.56,
        "color": BLUSH,
        "sample": True,
    },
    {
        "name": "GeeksforGeeks",
        "slug": "geeksforgeeks",
        "handle": "@maheshpallt19w",
        "metric": "85+ Solved",
        "sub": "DSA & Problem Solving",
        "pct": 0.64,
        "color": SAGE,
        "sample": True,
    },
    {
        "name": "HackerRank",
        "slug": "hackerrank",
        "handle": "@mahesh225143",
        "metric": "5-Star SQL/JS",
        "sub": "Gold Problem Solving",
        "pct": 0.78,
        "color": BUTTER,
        "sample": True,
    },
]

LINK_BUTTONS = [
    ("12a-btn-email.svg", "gmail", "Email", f"mailto:{PROFILE['email']}", TANGERINE),
    ("12b-btn-linkedin.svg", "linkedin", "LinkedIn", PROFILE["linkedin"], BUTTER),
    ("12c-btn-github.svg", "github", "GitHub", PROFILE["github"], SAGE),
    ("12d-btn-leetcode.svg", "leetcode", "LeetCode", PROFILE["leetcode"], BLUSH),
    ("12e-btn-geeksforgeeks.svg", "geeksforgeeks", "GFG", PROFILE["geeksforgeeks"], SAGE),
    ("12f-btn-codechef.svg", "codechef", "CodeChef", PROFILE["codechef"], BUTTER),
    ("12g-btn-hackerrank.svg", "hackerrank", "HackerRank", PROFILE["hackerrank"], TANGERINE),
]

# ---------------------------------------------------------------------------
# Font Registry (hmtx measurement + per-card WOFF subsetting)
# ---------------------------------------------------------------------------

FONT_SPECS = {
    "b500": {
        "file": FONTS_DIR / "bricolage-grotesque-latin-500-normal.woff",
        "family": "Bricolage Grotesque",
        "weight": 500,
    },
    "b700": {
        "file": FONTS_DIR / "bricolage-grotesque-latin-700-normal.woff",
        "family": "Bricolage Grotesque",
        "weight": 700,
    },
    "b800": {
        "file": FONTS_DIR / "bricolage-grotesque-latin-800-normal.woff",
        "family": "Bricolage Grotesque",
        "weight": 800,
    },
    "mono": {
        "file": FONTS_DIR / "fragment-mono-latin-400-normal.woff",
        "family": "Fragment Mono",
        "weight": 400,
    },
}


class FontRegistry:
    """Loads source WOFF fonts, measures text via hmtx, and builds subset WOFF data URIs."""

    def __init__(self) -> None:
        self._metrics: dict[str, dict[str, Any]] = {}
        for key, spec in FONT_SPECS.items():
            tt = TTFont(str(spec["file"]))
            self._metrics[key] = {
                "path": spec["file"],
                "family": spec["family"],
                "weight": spec["weight"],
                "cmap": tt.getBestCmap() or {},
                "hmtx": tt["hmtx"],
                "upem": tt["head"].unitsPerEm,
            }

    def measure(self, text: str, font_key: str, size: float) -> float:
        m = self._metrics[font_key]
        cmap = m["cmap"]
        hmtx = m["hmtx"]
        upem = m["upem"]
        space_glyph = cmap.get(32)
        fallback = hmtx[space_glyph][0] if space_glyph else upem * 0.5
        total = 0.0
        for ch in text:
            g = cmap.get(ord(ch))
            if g and g in hmtx.metrics:
                total += hmtx[g][0]
            else:
                total += fallback
        return total * size / upem

    def wrap(self, text: str, font_key: str, size: float, max_width: float) -> list[str]:
        words = text.split()
        if not words:
            return []
        lines: list[str] = []
        current = words[0]
        for word in words[1:]:
            candidate = f"{current} {word}"
            if self.measure(candidate, font_key, size) <= max_width:
                current = candidate
            else:
                lines.append(current)
                current = word
        lines.append(current)
        return lines

    def subset_data_uri(self, font_key: str, chars: set[str]) -> str:
        spec = FONT_SPECS[font_key]
        tt = TTFont(str(spec["file"]))
        opts = Options()
        opts.layout_features = ["*"]
        opts.hinting = False
        opts.desubroutinize = True
        subsetter = Subsetter(opts)
        text = "".join(sorted(chars | {" "}))
        subsetter.populate(text=text)
        subsetter.subset(tt)
        tt.flavor = "woff"
        buf = io.BytesIO()
        tt.save(buf)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:font/woff;base64,{b64}"

    def css_for(self, font_chars: dict[str, set[str]]) -> str:
        blocks: list[str] = []
        for key in ("b500", "b700", "b800", "mono"):
            chars = font_chars.get(key)
            if not chars:
                continue
            spec = FONT_SPECS[key]
            uri = self.subset_data_uri(key, chars)
            blocks.append(
                f"@font-face {{\n"
                f"  font-family: '{spec['family']}';\n"
                f"  font-style: normal;\n"
                f"  font-weight: {spec['weight']};\n"
                f"  src: url('{uri}') format('woff');\n"
                f"}}"
            )
        return "\n".join(blocks)


FONTS = FontRegistry()


def load_icons() -> dict[str, dict[str, str]]:
    with ICONS_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


ICONS = load_icons()


# ---------------------------------------------------------------------------
# Color & XML Utilities
# ---------------------------------------------------------------------------

def esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgb_to_hex(r: int, g: int, b: int) -> str:
    return f"#{max(0, min(255, r)):02X}{max(0, min(255, g)):02X}{max(0, min(255, b)):02X}"


def darken_for_cream(hex_color: str, max_luma: float = 0.42) -> str:
    """Darken bright brand colors (like JS yellow or pure white) so they read sharply on cream 3D balls."""
    r, g, b = hex_to_rgb(hex_color)
    # Relative luminance approximation
    luma = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
    if luma <= max_luma:
        # Very near-black stays rich charcoal
        if luma < 0.05:
            return "#18191D"
        return f"#{hex_color.lstrip('#').upper()}"
    scale = max_luma / max(luma, 1e-4)
    # Keep saturation by scaling RGB slightly below target luma
    return rgb_to_hex(int(r * scale * 0.9), int(g * scale * 0.9), int(b * scale * 0.9))


def mix_hex(c1: str, c2: str, t: float) -> str:
    r1, g1, b1 = hex_to_rgb(c1)
    r2, g2, b2 = hex_to_rgb(c2)
    t = max(0.0, min(1.0, t))
    return rgb_to_hex(
        int(r1 + (r2 - r1) * t),
        int(g1 + (g2 - g1) * t),
        int(b1 + (b2 - b1) * t),
    )


def fmt_num(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 10_000:
        return f"{n / 1_000:.1f}K"
    return f"{n:,}"


# ---------------------------------------------------------------------------
# SVG Card Builder
# ---------------------------------------------------------------------------

class Card:
    """Declarative SVG card builder tracking per-font characters for exact WOFF subsetting."""

    def __init__(
        self,
        width: int,
        height: int,
        *,
        bg: str = BG,
        border: str = BORDER,
        radius: int = CARD_RADIUS,
    ) -> None:
        self.w = width
        self.h = height
        self.bg = bg
        self.border = border
        self.radius = radius
        self.defs: list[str] = []
        self.styles: list[str] = []
        self.body: list[str] = []
        self.font_chars: dict[str, set[str]] = {}

    def use_text(self, text: str, font_key: str) -> None:
        s = self.font_chars.setdefault(font_key, set())
        s.update(text)

    def add_def(self, xml: str) -> None:
        self.defs.append(xml)

    def add_style(self, css: str) -> None:
        self.styles.append(css)

    def add(self, xml: str) -> None:
        self.body.append(xml)

    def text(
        self,
        x: float,
        y: float,
        content: str,
        *,
        font: str = "b500",
        size: float = 14,
        fill: str = TEXT,
        anchor: str = "start",
        extra: str = "",
        letter_spacing: float | None = None,
    ) -> str:
        self.use_text(content, font)
        spec = FONT_SPECS[font]
        ls = f' letter-spacing="{letter_spacing}"' if letter_spacing is not None else ""
        return (
            f'<text x="{x:.1f}" y="{y:.1f}" '
            f'font-family="\'{spec["family"]}\', sans-serif" '
            f'font-weight="{spec["weight"]}" font-size="{size}" '
            f'fill="{fill}" text-anchor="{anchor}"{ls} {extra}>{esc(content)}</text>'
        )

    def mono(
        self,
        x: float,
        y: float,
        content: str,
        *,
        size: float = 13,
        fill: str = MUTED,
        anchor: str = "start",
        extra: str = "",
        letter_spacing: float | None = None,
    ) -> str:
        self.use_text(content, "mono")
        spec = FONT_SPECS["mono"]
        ls = f' letter-spacing="{letter_spacing}"' if letter_spacing is not None else ""
        return (
            f'<text x="{x:.1f}" y="{y:.1f}" '
            f'font-family="\'{spec["family"]}\', monospace" '
            f'font-weight="400" font-size="{size}" '
            f'fill="{fill}" text-anchor="{anchor}"{ls} {extra}>{esc(content)}</text>'
        )

    def pill(
        self,
        x: float,
        y: float,
        label: str,
        *,
        font: str = "mono",
        size: float = 11,
        fg: str = MUTED,
        bg: str = SURFACE,
        stroke: str = BORDER,
        pad_x: float = 10,
        height: float = 24,
        dot: str | None = None,
    ) -> tuple[str, float]:
        tw = FONTS.measure(label, font, size)
        dot_w = 12 if dot else 0
        pw = tw + pad_x * 2 + dot_w
        parts = [
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{pw:.1f}" height="{height:.1f}" '
            f'rx="{height / 2:.1f}" fill="{bg}" stroke="{stroke}" stroke-width="1"/>'
        ]
        tx = x + pad_x
        if dot:
            parts.append(
                f'<circle cx="{x + pad_x + 3:.1f}" cy="{y + height / 2:.1f}" r="3.5" fill="{dot}"/>'
            )
            tx += dot_w
        ty = y + height / 2 + size * 0.35
        if font == "mono":
            parts.append(self.mono(tx, ty, label, size=size, fill=fg))
        else:
            parts.append(self.text(tx, ty, label, font=font, size=size, fill=fg))
        return "\n".join(parts), pw

    def icon(
        self,
        slug: str,
        x: float,
        y: float,
        size: float,
        color: str | None = None,
        opacity: float = 1.0,
    ) -> str:
        ic = ICONS.get(slug)
        if not ic:
            return ""
        fill = color or ic["hex"]
        scale = size / 24.0
        op = f' opacity="{opacity:.3f}"' if opacity < 0.999 else ""
        return (
            f'<g transform="translate({x:.2f},{y:.2f}) scale({scale:.4f})"{op}>'
            f'<path d="{esc(ic["path"])}" fill="{fill}"/>'
            f"</g>"
        )

    def render(self) -> str:
        font_css = FONTS.css_for(self.font_chars)
        reduced_css = (
            "@media (prefers-reduced-motion: reduce) {\n"
            "  *, *::before, *::after {\n"
            "    animation-duration: 0.001ms !important;\n"
            "    animation-iteration-count: 1 !important;\n"
            "    transition: none !important;\n"
            "  }\n"
            "  .rm-show { opacity: 1 !important; transform: none !important; }\n"
            "  .rm-hide { opacity: 0 !important; }\n"
            "}"
        )
        style_blocks = [b for b in [font_css, *self.styles, reduced_css] if b.strip()]
        defs_xml = "\n".join(self.defs)
        body_xml = "\n".join(self.body)
        return (
            f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
            f'viewBox="0 0 {self.w} {self.h}" fill="none" role="img">\n'
            f"<defs>\n"
            f'  <clipPath id="cardClip"><rect x="0.75" y="0.75" width="{self.w - 1.5}" '
            f'height="{self.h - 1.5}" rx="{self.radius}"/></clipPath>\n'
            f"{defs_xml}\n"
            f"</defs>\n"
            f"<style>\n"
            + "\n".join(style_blocks)
            + "\n</style>\n"
            f'<rect x="0.75" y="0.75" width="{self.w - 1.5}" height="{self.h - 1.5}" '
            f'rx="{self.radius}" fill="{self.bg}" stroke="{self.border}" stroke-width="1.5"/>\n'
            f'<g clip-path="url(#cardClip)">\n'
            f"{body_xml}\n"
            f"</g>\n"
            f"</svg>\n"
        )


# ---------------------------------------------------------------------------
# GitHub & External Data Fetching + Sample Fallback
# ---------------------------------------------------------------------------

def _http_bytes(url: str, *, headers: dict[str, str] | None = None, data: bytes | None = None) -> bytes:
    hdrs = {"User-Agent": "MaheshProfileRenderer/1.0"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdrs)
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=12, context=ctx) as resp:
        return resp.read()


def _sample_calendar() -> list[dict[str, Any]]:
    """Deterministic 371-day (53x7) realistic contribution calendar starting on a Sunday."""
    rng = random.Random(225143)
    today = dt.date.today()
    # Align start to Sunday 52 weeks ago
    days_since_sun = (today.weekday() + 1) % 7
    end_sun = today - dt.timedelta(days=days_since_sun)
    start = end_sun - dt.timedelta(weeks=52)
    days: list[dict[str, Any]] = []
    cur = start
    while cur <= today:
        wd = (cur.weekday() + 1) % 7  # 0=Sun..6=Sat
        # Higher weekday activity + realistic wave
        wave = 0.55 + 0.45 * math.sin((cur - start).days / 19.0)
        base_prob = 0.72 if 1 <= wd <= 5 else 0.40
        if rng.random() < base_prob * wave + 0.12:
            count = rng.choices([1, 2, 3, 5, 7, 10, 14], weights=[24, 22, 18, 15, 10, 7, 4])[0]
        else:
            count = 0
        days.append({"date": cur.isoformat(), "count": count, "weekday": wd})
        cur += dt.timedelta(days=1)
    # Force an active recent streak ending today for visual clarity
    for i in range(1, 9):
        if len(days) >= i and days[-i]["count"] == 0:
            days[-i]["count"] = (i % 4) + 2
    return days


def _sample_languages() -> list[tuple[str, int, str]]:
    return [
        ("JavaScript", 428000, TANGERINE),
        ("TypeScript", 214000, BUTTER),
        ("Python", 136000, SAGE),
        ("HTML", 94000, BLUSH),
        ("CSS", 72000, "#D99B66"),
        ("Java", 56000, "#A9C47F"),
    ]


def _sample_achievements() -> list[dict[str, Any]]:
    return [
        {"slug": "pull-shark", "name": "Pull Shark", "tier": "x2", "color": TANGERINE},
        {"slug": "quickdraw", "name": "Quickdraw", "tier": "x1", "color": BUTTER},
        {"slug": "yolo", "name": "YOLO", "tier": "x1", "color": BLUSH},
        {"slug": "starstruck", "name": "Starstruck", "tier": "x2", "color": BUTTER},
        {"slug": "pair-extraordinaire", "name": "Pair Extraordinaire", "tier": "x2", "color": SAGE},
        {"slug": "galaxy-brain", "name": "Galaxy Brain", "tier": "x3", "color": TANGERINE},
    ]


def _fallback_avatar_image() -> Image.Image:
    """Create a warm charcoal/tangerine/butter geometric monogram avatar if offline."""
    img = Image.new("RGB", (240, 240), (22, 24, 28))
    draw = ImageDraw.Draw(img)
    for y in range(240):
        t = y / 239.0
        c = (
            int(28 + 38 * (1 - t)),
            int(24 + 22 * math.sin(t * math.pi)),
            int(28 + 14 * t),
        )
        draw.line([(0, y), (240, y)], fill=c)
    draw.ellipse([26, 26, 214, 214], fill=(35, 38, 45), outline=(255, 138, 61), width=6)
    draw.pieslice([42, 42, 198, 198], 200, 340, fill=(255, 138, 61))
    draw.pieslice([42, 42, 198, 198], 20, 160, fill=(143, 214, 148))
    draw.ellipse([72, 72, 168, 168], fill=(243, 238, 230))
    draw.ellipse([96, 96, 144, 144], fill=(255, 212, 92))
    return img


def fetch_avatar_assets(avatar_url: str) -> tuple[str, str, list[dict[str, Any]], bool]:
    """Return (circular PNG base64 URI, square portrait PNG URI, ~450 mosaic tiles, is_sample)."""
    is_sample = False
    naruto_portrait = ASSETS_DIR / "naruto-portrait.png"
    if naruto_portrait.exists():
        img = Image.open(naruto_portrait).convert("RGB").resize((240, 240), Image.Resampling.LANCZOS)
    else:
        try:
            raw = _http_bytes(avatar_url)
            img = Image.open(io.BytesIO(raw)).convert("RGB").resize((240, 240), Image.Resampling.LANCZOS)
        except Exception:
            img = _fallback_avatar_image()
            is_sample = True

    # Square portrait PNG for ID badge frame
    sq_buf = io.BytesIO()
    img.resize((200, 200), Image.Resampling.LANCZOS).save(sq_buf, format="PNG", optimize=True)
    square_uri = "data:image/png;base64," + base64.b64encode(sq_buf.getvalue()).decode("ascii")

    # Circular masked 200x200 PNG
    circ = img.resize((200, 200), Image.Resampling.LANCZOS).convert("RGBA")
    mask = Image.new("L", (200, 200), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, 199, 199), fill=255)
    circ.putalpha(mask)
    buf = io.BytesIO()
    circ.save(buf, format="PNG", optimize=True)
    photo_uri = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")

    # Sample ~450 tiles on a 24x24 grid masked to circle
    grid = 24
    radius_cells = 11.95
    tile_img = img.resize((grid, grid), Image.Resampling.BOX)
    rng = random.Random(450)
    tiles: list[dict[str, Any]] = []
    avatar_r = 86.0
    cell_size = (avatar_r * 2) / grid
    for gy in range(grid):
        for gx in range(grid):
            dx_c = (gx + 0.5) - grid / 2.0
            dy_c = (gy + 0.5) - grid / 2.0
            if dx_c * dx_c + dy_c * dy_c <= radius_cells * radius_cells:
                r, g, b = tile_img.getpixel((gx, gy))
                angle = rng.uniform(0, 2 * math.pi)
                dist = rng.uniform(95, 210)
                tiles.append(
                    {
                        "x": -avatar_r + gx * cell_size,
                        "y": -avatar_r + gy * cell_size,
                        "s": cell_size + 0.35,
                        "color": rgb_to_hex(r, g, b),
                        "dx": round(math.cos(angle) * dist, 1),
                        "dy": round(math.sin(angle) * dist, 1),
                        "rot": round(rng.uniform(-160, 160), 1),
                        "delay": round(rng.uniform(0.0, 1.35), 2),
                    }
                )
    return photo_uri, square_uri, tiles, is_sample


def scrape_achievements(username: str) -> tuple[list[dict[str, Any]], bool]:
    """Scrape github.com/USERNAME?tab=achievements; fall back to sample badges if unavailable."""
    known_colors = {
        "pull-shark": TANGERINE,
        "quickdraw": BUTTER,
        "yolo": BLUSH,
        "starstruck": BUTTER,
        "pair-extraordinaire": SAGE,
        "galaxy-brain": TANGERINE,
        "arctic-code-vault-contributor": SAGE,
        "public-sponsor": BLUSH,
        "heart-on-your-sleeve": BLUSH,
        "open-sourcerer": SAGE,
    }
    try:
        page = _http_bytes(f"https://github.com/{username}?tab=achievements").decode("utf-8", "ignore")
        blocks = re.findall(
            r'alt="Achievement:\s*([^"]+)"(.*?)(?=alt="Achievement:|</details>|</div>\s*</div>\s*</div>)',
            page,
            flags=re.S,
        )
        found: list[dict[str, Any]] = []
        seen: set[str] = set()
        for name, tail in blocks:
            name_clean = name.strip()
            slug = re.sub(r"[^a-z0-9]+", "-", name_clean.lower()).strip("-")
            if slug in seen:
                continue
            seen.add(slug)
            tier_m = re.search(r"achievement-tier-label[^>]*>\s*(x\d+)\s*<", tail)
            tier = tier_m.group(1) if tier_m else "x1"
            found.append(
                {
                    "slug": slug,
                    "name": name_clean,
                    "tier": tier,
                    "color": known_colors.get(slug, TANGERINE),
                }
            )
        if found:
            return found[:6], False
    except Exception:
        pass
    return _sample_achievements(), True


def fetch_leetcode_count(username: str) -> dict[str, Any] | None:
    try:
        payload = json.dumps(
            {
                "query": (
                    'query($u: String!) { matchedUser(username: $u) { '
                    "submitStats { acSubmissionNum { difficulty count } } } }"
                ),
                "variables": {"u": username},
            }
        ).encode("utf-8")
        raw = _http_bytes(
            "https://leetcode.com/graphql",
            headers={"Content-Type": "application/json"},
            data=payload,
        )
        parsed = json.loads(raw.decode("utf-8"))
        nums = parsed["data"]["matchedUser"]["submitStats"]["acSubmissionNum"]
        by_diff = {item["difficulty"]: int(item["count"]) for item in nums}
        return {
            "all": by_diff.get("All", 0),
            "easy": by_diff.get("Easy", 0),
            "medium": by_diff.get("Medium", 0),
            "hard": by_diff.get("Hard", 0),
        }
    except Exception:
        return None


def fetch_github_data() -> dict[str, Any]:
    """Fetch GitHub GraphQL stats + calendar + languages, REST fallback, and clearly labelled sample data."""
    now = dt.datetime.now(dt.timezone.utc)
    data: dict[str, Any] = {
        "username": USERNAME,
        "avatar_url": f"https://avatars.githubusercontent.com/{USERNAME}?s=240",
        "followers": 14,
        "repos": 18,
        "stars": 26,
        "commits": 412,
        "prs": 38,
        "issues": 19,
        "contributed_to": 7,
        "account_years": 6,
        "yearly_contributions": 486,
        "calendar": _sample_calendar(),
        "languages": _sample_languages(),
        "is_sample_github": True,
        "is_sample_langs": True,
        "is_sample_calendar": True,
    }

    if GITHUB_TOKEN:
        query = """
        query($login: String!) {
          user(login: $login) {
            avatarUrl
            createdAt
            followers { totalCount }
            repositoriesContributedTo(contributionTypes: [COMMIT, PULL_REQUEST, ISSUE, REPOSITORY]) {
              totalCount
            }
            pullRequests { totalCount }
            issues { totalCount }
            repositories(first: 100, ownerAffiliations: OWNER, isFork: false, orderBy: {field: STARGAZERS, direction: DESC}) {
              totalCount
              nodes {
                stargazerCount
                languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
                  edges {
                    size
                    node { name }
                  }
                }
              }
            }
            contributionsCollection {
              totalCommitContributions
              restrictedContributionsCount
              totalPullRequestContributions
              totalIssueContributions
              contributionCalendar {
                totalContributions
                weeks {
                  contributionDays {
                    date
                    contributionCount
                    weekday
                  }
                }
              }
            }
          }
        }
        """
        try:
            body = json.dumps({"query": query, "variables": {"login": USERNAME}}).encode("utf-8")
            raw = _http_bytes(
                "https://api.github.com/graphql",
                headers={"Authorization": f"bearer {GITHUB_TOKEN}", "Content-Type": "application/json"},
                data=body,
            )
            res = json.loads(raw.decode("utf-8"))
            u = res["data"]["user"]
            if u:
                created = dt.datetime.fromisoformat(u["createdAt"].replace("Z", "+00:00"))
                years = max(1, round((now - created).days / 365.25))
                repo_nodes = u["repositories"]["nodes"] or []
                stars = sum(int(r.get("stargazerCount", 0)) for r in repo_nodes)
                lang_bytes: dict[str, int] = {}
                for r in repo_nodes:
                    for edge in (r.get("languages") or {}).get("edges") or []:
                        name = edge["node"]["name"]
                        lang_bytes[name] = lang_bytes.get(name, 0) + int(edge["size"])
                palette = [TANGERINE, BUTTER, SAGE, BLUSH, "#D99B66", "#A9C47F"]
                sorted_langs = sorted(lang_bytes.items(), key=lambda x: x[1], reverse=True)[:6]
                langs = [
                    (name, size, palette[i % len(palette)]) for i, (name, size) in enumerate(sorted_langs)
                ]
                cc = u["contributionsCollection"]
                cal_weeks = cc["contributionCalendar"]["weeks"]
                cal_days = [
                    {
                        "date": d["date"],
                        "count": int(d["contributionCount"]),
                        "weekday": int(d["weekday"]),
                    }
                    for w in cal_weeks
                    for d in w["contributionDays"]
                ]
                data.update(
                    {
                        "avatar_url": u.get("avatarUrl") or data["avatar_url"],
                        "followers": int(u["followers"]["totalCount"]),
                        "repos": int(u["repositories"]["totalCount"]),
                        "stars": stars,
                        "commits": int(cc["totalCommitContributions"]) + int(cc["restrictedContributionsCount"]),
                        "prs": max(int(u["pullRequests"]["totalCount"]), int(cc["totalPullRequestContributions"])),
                        "issues": max(int(u["issues"]["totalCount"]), int(cc["totalIssueContributions"])),
                        "contributed_to": int(u["repositoriesContributedTo"]["totalCount"]),
                        "account_years": years,
                        "yearly_contributions": int(cc["contributionCalendar"]["totalContributions"]),
                        "calendar": cal_days if cal_days else data["calendar"],
                        "languages": langs if langs else data["languages"],
                        "is_sample_github": False,
                        "is_sample_langs": not bool(langs),
                        "is_sample_calendar": not bool(cal_days),
                    }
                )
        except Exception as exc:
            print(f"[warn] GitHub GraphQL failed ({exc}); using fallback data")
    else:
        # Public REST API enrichment when no GITHUB_TOKEN is provided
        try:
            u = json.loads(_http_bytes(f"https://api.github.com/users/{USERNAME}").decode("utf-8"))
            created = dt.datetime.fromisoformat(u["created_at"].replace("Z", "+00:00"))
            data["followers"] = int(u.get("followers", data["followers"]))
            data["repos"] = int(u.get("public_repos", data["repos"]))
            data["account_years"] = max(1, round((now - created).days / 365.25))
            data["avatar_url"] = u.get("avatar_url") or data["avatar_url"]
            repos = json.loads(
                _http_bytes(f"https://api.github.com/users/{USERNAME}/repos?per_page=100").decode("utf-8")
            )
            data["stars"] = sum(int(r.get("stargazers_count", 0)) for r in repos)
            lang_counts: dict[str, int] = {}
            for r in repos:
                lg = r.get("language")
                if lg:
                    lang_counts[lg] = lang_counts.get(lg, 0) + max(100, int(r.get("size", 100)))
            if lang_counts:
                palette = [TANGERINE, BUTTER, SAGE, BLUSH, "#D99B66", "#A9C47F"]
                sorted_l = sorted(lang_counts.items(), key=lambda x: x[1], reverse=True)[:6]
                data["languages"] = [
                    (name, sz, palette[i % len(palette)]) for i, (name, sz) in enumerate(sorted_l)
                ]
                data["is_sample_langs"] = False
        except Exception:
            pass

    # Derive calendar stats (total, current streak, longest streak, weekly buckets)
    cal = data["calendar"]
    total_cal = sum(d["count"] for d in cal)
    if data["is_sample_calendar"]:
        data["yearly_contributions"] = total_cal

    # Current streak (ending today or yesterday if today is 0)
    cur_streak = 0
    cur_end = None
    cur_start = None
    idx = len(cal) - 1
    if idx >= 0 and cal[idx]["count"] == 0 and idx > 0 and cal[idx - 1]["count"] > 0:
        idx -= 1
    while idx >= 0 and cal[idx]["count"] > 0:
        if cur_end is None:
            cur_end = cal[idx]["date"]
        cur_start = cal[idx]["date"]
        cur_streak += 1
        idx -= 1

    # Longest streak
    best_streak = 0
    best_start = cal[0]["date"] if cal else ""
    best_end = best_start
    run = 0
    run_start = ""
    for d in cal:
        if d["count"] > 0:
            if run == 0:
                run_start = d["date"]
            run += 1
            if run > best_streak:
                best_streak = run
                best_start = run_start
                best_end = d["date"]
        else:
            run = 0

    # Group into 52 weekly totals for header halo
    weeks: list[int] = []
    for i in range(0, len(cal), 7):
        weeks.append(sum(x["count"] for x in cal[i : i + 7]))
    weeks = weeks[-52:]
    while len(weeks) < 52:
        weeks.insert(0, 0)

    data["streak"] = {
        "total": data["yearly_contributions"],
        "total_range": (cal[0]["date"], cal[-1]["date"]) if cal else ("2025-12-06", "2026-12-06"),
        "current": cur_streak,
        "current_range": (cur_start or cal[-1]["date"], cur_end or cal[-1]["date"]),
        "longest": best_streak,
        "longest_range": (best_start, best_end),
    }
    data["weekly_totals"] = weeks

    photo_uri, square_uri, tiles, avatar_sample = fetch_avatar_assets(data["avatar_url"])
    data["avatar_uri"] = photo_uri
    data["id_portrait_uri"] = square_uri
    data["avatar_tiles"] = tiles
    data["is_sample_avatar"] = avatar_sample

    ach, ach_sample = scrape_achievements(USERNAME)
    data["achievements"] = ach
    data["is_sample_achievements"] = ach_sample

    lc = fetch_leetcode_count(USERNAME)
    if lc and lc["all"] > 0:
        COMPETITIVE_PLATFORMS[0]["metric"] = f"{lc['all']} Solved"
        COMPETITIVE_PLATFORMS[0]["sub"] = f"{lc['easy']} Easy · {lc['medium']} Med · {lc['hard']} Hard"
        COMPETITIVE_PLATFORMS[0]["pct"] = min(1.0, max(0.18, lc["all"] / 150.0))
        COMPETITIVE_PLATFORMS[0]["sample"] = False

    return data


def heat_color(count: int, max_count: int) -> str:
    if count <= 0:
        return HEAT[0]
    ratio = count / max(1, max_count)
    if ratio < 0.18:
        return HEAT[1]
    if ratio < 0.38:
        return HEAT[2]
    if ratio < 0.62:
        return HEAT[3]
    if ratio < 0.82:
        return HEAT[4]
    return HEAT[5]


def fmt_date_short(iso: str) -> str:
    try:
        d = dt.date.fromisoformat(iso)
        return d.strftime("%b %d, %Y")
    except Exception:
        return iso


# ---------------------------------------------------------------------------
# Card 1: Hero Viewfinder Banner (1280 x 470 — Shinobi HUD + Naruto Boy)
# ---------------------------------------------------------------------------

def build_header(data: dict[str, Any]) -> str:
    card = Card(1280, 470)

    # Subtle dot texture
    card.add_def(
        '<pattern id="hdrDots" width="22" height="22" patternUnits="userSpaceOnUse">'
        f'<circle cx="2" cy="2" r="1" fill="{BORDER}" opacity="0.65"/>'
        "</pattern>"
    )
    card.add('<rect x="1" y="1" width="1278" height="468" fill="url(#hdrDots)" opacity="0.45"/>')

    # Gradients for hero name, ambient glow, viewfinder scan, and edge fade mask
    card.add_def(
        '<linearGradient id="nameGrad1" x1="0%" y1="0%" x2="100%" y2="0%">'
        f'<stop offset="0%" stop-color="{BUTTER}"/>'
        f'<stop offset="55%" stop-color="{TANGERINE}"/>'
        '<stop offset="100%" stop-color="#FF6B2B"/>'
        "</linearGradient>"
    )
    card.add_def(
        '<linearGradient id="nameGrad2" x1="0%" y1="0%" x2="100%" y2="0%">'
        f'<stop offset="0%" stop-color="{TANGERINE}"/>'
        f'<stop offset="60%" stop-color="{BUTTER}"/>'
        f'<stop offset="100%" stop-color="{TANGERINE}"/>'
        "</linearGradient>"
    )
    card.add_def(
        '<radialGradient id="hdrGlow" cx="50%" cy="50%" r="50%">'
        f'<stop offset="0%" stop-color="{TANGERINE}" stop-opacity="0.22"/>'
        f'<stop offset="55%" stop-color="{BUTTER}" stop-opacity="0.06"/>'
        f'<stop offset="100%" stop-color="{BG}" stop-opacity="0"/>'
        "</radialGradient>"
    )
    card.add_def(
        '<radialGradient id="edgeFade" cx="50%" cy="48%" r="50%">'
        '<stop offset="0%" stop-color="#FFFFFF" stop-opacity="1"/>'
        '<stop offset="72%" stop-color="#FFFFFF" stop-opacity="0.96"/>'
        '<stop offset="92%" stop-color="#FFFFFF" stop-opacity="0.35"/>'
        '<stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>'
        "</radialGradient>"
    )
    card.add_def('<mask id="heroPortraitMask"><rect x="772" y="34" width="424" height="398" rx="22" fill="url(#edgeFade)"/></mask>')
    card.add_def(
        '<linearGradient id="scanGrad" x1="0%" y1="0%" x2="100%" y2="100%">'
        '<stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>'
        '<stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.35"/>'
        '<stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>'
        "</linearGradient>"
    )

    # Background subtle giant Konoha swirl watermark in center
    card.add(
        '<path d="M510 285 c12 -18 38 -18 44 2 c6 24 -20 48 -50 48 c-36 0 -60 -30 -54 -66 '
        'c6 -42 48 -66 90 -54" stroke="#FF8A3D" stroke-opacity="0.055" stroke-width="18" '
        'stroke-linecap="round" fill="none"/>'
    )

    # ---- LEFT COLUMN (lx = 48..690) ----
    lx = 48.0
    p1 = "shinobi@konoha:~$ "
    p2 = "summon --profile"
    w_p1 = FONTS.measure(p1, "mono", 14)
    w_p2 = FONTS.measure(p2, "mono", 14)
    card.add(card.mono(lx, 46, p1, size=14, fill=SAGE))
    card.add(card.mono(lx + w_p1, 46, p2, size=14, fill=TANGERINE))
    cur_blink = "" if STATIC else '<animate attributeName="opacity" values="1;1;0.15;1" dur="1.1s" repeatCount="indefinite"/>'
    card.add(f'<rect x="{lx + w_p1 + w_p2 + 8:.1f}" y="34" width="8" height="15" rx="1.5" fill="#2FD48A">{cur_blink}</rect>')

    if data["is_sample_github"] or data["is_sample_calendar"]:
        sp_w = FONTS.measure("SAMPLE DATA", "mono", 10) + 18
        sp_xml, _ = card.pill(716 - sp_w, 28, "SAMPLE DATA", size=10, fg=BUTTER, bg=SURFACE_ALT, stroke=BORDER, height=22)
        card.add(sp_xml)

    # Greeting + Large Gradient Name (rising mask reveal with fill-mode: both)
    card.add(card.text(lx, 90, "Hi, I'm", font="b700", size=22, fill=TEXT))
    if STATIC:
        card.add(card.text(lx, 150, PROFILE["name_lines"][0], font="b800", size=60, fill="url(#nameGrad1)", letter_spacing=-1.4))
        card.add(card.text(lx, 210, PROFILE["name_lines"][1], font="b800", size=60, fill="url(#nameGrad2)", letter_spacing=-1.4))
    else:
        card.add_def('<clipPath id="nameRevealClip"><rect x="40" y="92" width="680" height="140"/></clipPath>')
        card.add(
            '<g clip-path="url(#nameRevealClip)">'
            '<g class="hdr-rise rm-show">'
            + card.text(lx, 150, PROFILE["name_lines"][0], font="b800", size=60, fill="url(#nameGrad1)", letter_spacing=-1.4)
            + card.text(lx, 210, PROFILE["name_lines"][1], font="b800", size=60, fill="url(#nameGrad2)", letter_spacing=-1.4)
            + "</g></g>"
        )

    # Accent underline below name (clear of descenders)
    ul_cls = "rm-show" if STATIC else "hdr-ul rm-show"
    card.add(
        f'<g class="{ul_cls}">'
        f'<rect x="{lx}" y="232" width="128" height="4" rx="2" fill="{TANGERINE}"/>'
        f'<rect x="{lx + 134}" y="232" width="54" height="4" rx="2" fill="{BUTTER}"/>'
        f"</g>"
    )

    # Konoha swirl icon + cycling role subtitle
    sw_y = 268.0
    card.add(
        f'<g transform="translate({lx + 9},{sw_y - 6})">'
        f'<path d="M0 0 c2 -3 6 -3 7 0 c1 4 -3 8 -8 8 c-6 0 -10 -5 -9 -11 c1 -7 8 -11 15 -9" '
        f'stroke="{TANGERINE}" stroke-width="2" stroke-linecap="round" fill="none"/>'
        f"</g>"
    )
    roles = PROFILE["roles"]
    role_x = lx + 26.0
    if STATIC:
        card.add(card.text(role_x, sw_y, roles[0], font="b700", size=19, fill=TEXT))
    else:
        cycle_dur = 16.0
        for idx, role in enumerate(roles):
            rw = FONTS.measure(role, "b700", 19)
            clip_id = f"heroRoleClip{idx}"
            card.add_def(
                f'<clipPath id="{clip_id}"><rect x="{role_x}" y="{sw_y - 22}" width="0" height="28">'
                f'<animate attributeName="width" dur="{cycle_dur}s" repeatCount="indefinite" '
                f'keyTimes="0;{idx*0.25:.3f};{idx*0.25+0.06:.3f};{idx*0.25+0.20:.3f};{idx*0.25+0.24:.3f};1" '
                f'values="0;0;{rw + 6:.1f};{rw + 6:.1f};0;0"/>'
                f"</rect></clipPath>"
            )
            card.add(f'<g clip-path="url(#{clip_id})">' + card.text(role_x, sw_y, role, font="b700", size=19, fill=TEXT) + "</g>")

    # Tagline + location/college meta line
    card.add(card.text(lx, 302, "Turning anime energy into scalable MERN apps & enterprise workflows —", font="b500", size=14.5, fill=MUTED))
    card.add(card.text(lx, 322, "one commit at a time.", font="b500", size=14.5, fill=MUTED))
    card.add(card.mono(lx, 344, f"{PROFILE['location']} · Deloitte · B.Tech CSE (2018–2022)", size=11.5, fill=SAGE))

    # 4 Glassmorphic Stat Pills (REPOS, CONTR., LC SOLVED, OPEN TO COLLAB)
    lc_solved = COMPETITIVE_PLATFORMS[0]["metric"].split()[0]
    pills = [
        (fmt_num(data["repos"]), "REPOS", TANGERINE),
        (fmt_num(data["yearly_contributions"]), "CONTR.", BUTTER),
        (lc_solved, "LC SOLVED", BLUSH),
    ]
    px = lx
    py = 362.0
    for val, lbl, col in pills:
        pw = 114.0
        card.add(f'<rect x="{px}" y="{py}" width="{pw}" height="52" rx="11" fill="{SURFACE}" stroke="{BORDER}" stroke-width="1"/>')
        card.add(card.text(px + 14, py + 26, val, font="b800", size=19, fill=TEXT))
        card.add(card.mono(px + 14, py + 43, lbl, size=9.5, fill=col))
        px += pw + 12.0

    # Green-bordered OPEN TO COLLAB pill with pulsing live dot
    dot_pulse = "" if STATIC else '<animate attributeName="r" values="4;8;4" dur="1.8s" repeatCount="indefinite"/><animate attributeName="opacity" values="0.7;0.1;0.7" dur="1.8s" repeatCount="indefinite"/>'
    card.add(f'<rect x="{px}" y="{py}" width="172" height="52" rx="11" fill="#10221A" stroke="#2FD48A" stroke-opacity="0.55" stroke-width="1.2"/>')
    card.add(f'<circle cx="{px + 20}" cy="{py + 26}" r="6" fill="#2FD48A" opacity="0.35">{dot_pulse}</circle>')
    card.add(f'<circle cx="{px + 20}" cy="{py + 26}" r="4" fill="#2FD48A"/>')
    card.add(card.mono(px + 34, py + 23, "OPEN TO", size=10.5, fill="#2FD48A"))
    card.add(card.mono(px + 34, py + 39, "COLLAB", size=10.5, fill="#2FD48A"))

    # Bottom NINDO quote strip
    card.add(card.mono(lx, 442, "NINDO  ·", size=11, fill=MUTED))
    card.add(card.mono(lx + 70, 442, '"I don\'t just watch anime. I summon workflows."', size=11, fill=TANGERINE))

    # ---- RIGHT COLUMN: HUD Camera Viewfinder + Animated Naruto Boy Portrait ----
    cx, cy = 984.0, 232.0
    glow_anim = "" if STATIC else '<animate attributeName="opacity" values="0.7;1;0.7" dur="3.5s" repeatCount="indefinite"/>'
    card.add(f'<circle cx="{cx}" cy="{cy}" r="220" fill="url(#hdrGlow)">{glow_anim}</circle>')

    # Subtle spinning dashed chakra ring behind portrait
    ring_spin = "" if STATIC else '<animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="18s" repeatCount="indefinite"/>'
    card.add(
        f'<g transform="translate({cx},{cy})">'
        f'<circle cx="0" cy="0" r="182" stroke="{TANGERINE}" stroke-opacity="0.22" stroke-width="1.5" stroke-dasharray="10 14">{ring_spin}</circle>'
        f"</g>"
    )

    # ~450-tile mosaic assembly + portrait crossfade + scan sweep + HUD laser line
    portrait_uri = data.get("id_portrait_uri", data["avatar_uri"])
    tiles_xml: list[str] = []
    # Map circular tile coordinates (-86..86) to viewfinder portrait box centered at (cx, cy)
    tile_scale = 2.25
    for t in data["avatar_tiles"]:
        if STATIC:
            break
        tx = t["x"] * tile_scale
        ty = t["y"] * tile_scale
        ts = t["s"] * tile_scale + 0.5
        tiles_xml.append(
            f'<rect x="{tx:.1f}" y="{ty:.1f}" width="{ts:.1f}" height="{ts:.1f}" rx="1.5" '
            f'fill="{t["color"]}" class="av-tile" '
            f'style="--dx:{t["dx"]}px;--dy:{t["dy"]}px;--r:{t["rot"]}deg;animation-delay:{t["delay"]}s"/>'
        )

    photo_cls = "rm-show" if STATIC else "av-photo rm-show"
    photo_op = "1" if STATIC else "0"
    scan_el = "" if STATIC else (
        '<rect x="740" y="34" width="110" height="400" fill="url(#scanGrad)" class="av-scan"/>'
    )
    hud_laser = "" if STATIC else (
        '<g opacity="0.75">'
        '<line x1="772" y1="60" x2="1196" y2="60" stroke="#FFD45C" stroke-width="1.6" stroke-opacity="0.65">'
        '<animate attributeName="y1" values="54;402;54" dur="4.8s" repeatCount="indefinite"/>'
        '<animate attributeName="y2" values="54;402;54" dur="4.8s" repeatCount="indefinite"/>'
        '</line>'
        '</g>'
    )
    float_g_start = "" if STATIC else '<g><animateTransform attributeName="transform" type="translate" values="0 0;0 -5;0 0" dur="4.2s" repeatCount="indefinite"/>'
    float_g_end = "" if STATIC else "</g>"

    card.add(
        f'<g mask="url(#heroPortraitMask)">'
        f"{float_g_start}"
        f'<g transform="translate({cx},{cy})">'
        + "\n".join(tiles_xml)
        + f'</g>'
        f'<image href="{portrait_uri}" x="772" y="34" width="424" height="398" preserveAspectRatio="xMidYMid slice" '
        f'opacity="{photo_op}" class="{photo_cls}"/>'
        + scan_el
        + hud_laser
        + f"{float_g_end}"
        f"</g>"
    )

    # Rising chakra energy embers around Naruto & laptop
    if not STATIC:
        embers = [
            (832, 370, 2.5, TANGERINE, "0s", "3.2s"),
            (876, 390, 2.0, BUTTER, "0.6s", "2.8s"),
            (920, 360, 2.8, TANGERINE, "1.1s", "3.5s"),
            (1048, 375, 2.2, BUTTER, "0.3s", "3.0s"),
            (1096, 355, 2.6, TANGERINE, "1.4s", "3.4s"),
            (1134, 385, 1.9, BUTTER, "0.9s", "2.7s"),
            (812, 280, 2.1, TANGERINE, "1.8s", "3.1s"),
            (1152, 260, 2.3, BUTTER, "0.4s", "3.3s"),
        ]
        for ex, ey, er, ecol, eb, ed in embers:
            card.add(
                f'<circle cx="{ex}" cy="{ey}" r="{er}" fill="{ecol}">'
                f'<animate attributeName="cy" values="{ey};{ey - 85}" dur="{ed}" begin="{eb}" repeatCount="indefinite"/>'
                f'<animate attributeName="opacity" values="0;0.9;0" dur="{ed}" begin="{eb}" repeatCount="indefinite"/>'
                f"</circle>"
            )

    if not STATIC:
        card.add_style(
            """
@keyframes hdrRise {
  0%   { opacity: 0.35; transform: translateY(16px); }
  100% { opacity: 1; transform: translateY(0px); }
}
@keyframes hdrUl {
  0%   { opacity: 0; transform: scaleX(0.1); }
  100% { opacity: 1; transform: scaleX(1); }
}
@keyframes tileLoop {
  0%   { opacity: 0; transform: translate(var(--dx), var(--dy)) rotate(var(--r)) scale(0.35); }
  10%  { opacity: 1; transform: translate(0px, 0px) rotate(0deg) scale(1); }
  26%  { opacity: 1; transform: translate(0px, 0px) rotate(0deg) scale(1); }
  74%  { opacity: 1; transform: translate(0px, 0px) rotate(0deg) scale(1); }
  88%  { opacity: 0.9; transform: translate(calc(var(--dx) * 0.8), calc(var(--dy) * 0.8)) rotate(var(--r)) scale(0.45); }
  100% { opacity: 0; transform: translate(var(--dx), var(--dy)) rotate(var(--r)) scale(0.35); }
}
@keyframes photoFade {
  0%, 16% { opacity: 0; }
  28%, 70% { opacity: 1; }
  82%, 100% { opacity: 0; }
}
@keyframes scanSweep {
  0%, 28% { opacity: 0; transform: translateX(-180px) skewX(-20deg); }
  38%     { opacity: 1; }
  54%     { opacity: 0; transform: translateX(520px) skewX(-20deg); }
  100%    { opacity: 0; transform: translateX(520px) skewX(-20deg); }
}
.hdr-rise { animation: hdrRise 0.85s cubic-bezier(.2,.8,.2,1) both; }
.hdr-ul { transform-box: fill-box; transform-origin: left center; animation: hdrUl 0.9s 0.2s cubic-bezier(.2,.8,.2,1) both; }
.av-tile { transform-box: fill-box; transform-origin: center; animation: tileLoop 14s cubic-bezier(.22,.8,.36,1) infinite; }
.av-photo { animation: photoFade 14s ease-in-out infinite; }
.av-scan { animation: scanSweep 14s ease-in-out infinite; }
"""
        )

    # HUD Viewfinder corner brackets (draw-in animation)
    vx0, vy0, vx1, vy1 = 744.0, 32.0, 1226.0, 434.0
    bk = 26.0
    bk_anim = "" if STATIC else '<animate attributeName="stroke-dashoffset" from="60" to="0" dur="0.9s" fill="freeze"/>'
    card.add(
        f'<path d="M{vx0} {vy0+bk} V{vy0} H{vx0+bk} '
        f'M{vx1-bk} {vy0} H{vx1} V{vy0+bk} '
        f'M{vx0} {vy1-bk} V{vy1} H{vx0+bk} '
        f'M{vx1-bk} {vy1} H{vx1} V{vy1-bk}" '
        f'stroke="{TANGERINE}" stroke-opacity="0.85" stroke-width="2.2" stroke-linecap="round" '
        f'stroke-dasharray="60" fill="none">{bk_anim}</path>'
    )

    # Subtle rotating shuriken icon in top-right corner of viewfinder
    shuriken_anim = "" if STATIC else '<animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="8s" repeatCount="indefinite"/>'
    card.add(
        f'<g transform="translate({vx1 - 28},{vy0 + 28})"><g>'
        f'{shuriken_anim}'
        f'<path d="M0 -11 L3 -3 L11 0 L3 3 L0 11 L-3 3 L-11 0 L-3 -3 Z" stroke="{SAGE}" stroke-opacity="0.65" stroke-width="1.4" fill="none"/>'
        f'<circle cx="0" cy="0" r="2.2" fill="{BUTTER}"/>'
        f'</g></g>'
    )

    # Bottom HUD overlay inside viewfinder: REC dot + SHINOBI.SVG + KONOHA · 12FPS · LOOP + scrubber bar
    hud_y = vy1 - 24.0
    rec_anim = "" if STATIC else '<animate attributeName="opacity" values="1;0.15;1" dur="1.1s" repeatCount="indefinite"/>'
    card.add(f'<circle cx="{vx0 + 22}" cy="{hud_y - 4}" r="4" fill="#E2383F">{rec_anim}</circle>')
    card.add(card.mono(vx0 + 34, hud_y, "SHINOBI.SVG", size=11, fill=TEXT))
    card.add(card.mono(vx1 - 18, hud_y, "KONOHA · 12FPS · LOOP", size=10.5, fill=MUTED, anchor="end"))

    # Scrubber progress bar along bottom edge of viewfinder
    scrub_w = vx1 - vx0 - 44.0
    card.add(f'<rect x="{vx0 + 22}" y="{vy1 - 12}" width="{scrub_w:.1f}" height="2.5" rx="1.25" fill="{BORDER}"/>')
    scrub_anim = "" if STATIC else (
        f'<animate attributeName="width" values="18;{scrub_w:.1f};18" keyTimes="0;0.92;1" dur="6s" repeatCount="indefinite"/>'
    )
    card.add(f'<rect x="{vx0 + 22}" y="{vy1 - 12}" width="{scrub_w * 0.65:.1f}" height="2.5" rx="1.25" fill="{TANGERINE}">{scrub_anim}</rect>')

    return card.render()


# ---------------------------------------------------------------------------
# Card 1b: Ninja Registration ID Card + Mission Dashboard (1280 x 460)
# ---------------------------------------------------------------------------

def build_id_badge(data: dict[str, Any]) -> str:
    card = Card(1280, 460)

    card.add_def(
        '<linearGradient id="metalClasp" x1="0%" y1="0%" x2="100%" y2="0%">'
        '<stop offset="0%" stop-color="#525866"/>'
        '<stop offset="45%" stop-color="#E5E7EB"/>'
        '<stop offset="100%" stop-color="#4B5563"/>'
        "</linearGradient>"
    )
    card.add_def(
        '<linearGradient id="goldChip" x1="0%" y1="0%" x2="100%" y2="100%">'
        '<stop offset="0%" stop-color="#FFF2B8"/>'
        f'<stop offset="50%" stop-color="{BUTTER}"/>'
        '<stop offset="100%" stop-color="#C88719"/>'
        "</linearGradient>"
    )
    card.add_def(
        '<linearGradient id="holoFoil" x1="0%" y1="0%" x2="100%" y2="100%">'
        '<stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>'
        f'<stop offset="32%" stop-color="{TANGERINE}" stop-opacity="0.16"/>'
        f'<stop offset="48%" stop-color="{BUTTER}" stop-opacity="0.22"/>'
        f'<stop offset="64%" stop-color="{SAGE}" stop-opacity="0.16"/>'
        f'<stop offset="78%" stop-color="{BLUSH}" stop-opacity="0.14"/>'
        '<stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>'
        "</linearGradient>"
    )
    card.add_def(
        '<linearGradient id="travelGlow" x1="0%" y1="0%" x2="100%" y2="100%">'
        f'<stop offset="0%" stop-color="{TANGERINE}"/>'
        f'<stop offset="50%" stop-color="{BUTTER}"/>'
        f'<stop offset="100%" stop-color="{SAGE}"/>'
        "</linearGradient>"
    )
    card.add_def('<clipPath id="idCardClip"><rect x="-126" y="88" width="252" height="334" rx="16"/></clipPath>')
    card.add_def('<clipPath id="idPhotoClip"><rect x="-98" y="132" width="92" height="92" rx="13"/></clipPath>')
    card.add_def(
        '<pattern id="dotGrid" width="22" height="22" patternUnits="userSpaceOnUse">'
        f'<circle cx="2" cy="2" r="1" fill="{BORDER}" opacity="0.65"/>'
        "</pattern>"
    )
    card.add('<rect x="1" y="1" width="1278" height="458" fill="url(#dotGrid)" opacity="0.45"/>')

    # Left panel container behind lanyard
    card.add(f'<rect x="26" y="22" width="332" height="416" rx="16" fill="{SURFACE}" stroke="{BORDER}" stroke-width="1"/>')
    card.add(f'<circle cx="192" cy="18" r="7" fill="{SURFACE_ALT}" stroke="{TANGERINE}" stroke-width="2"/>')

    swing_anim = "" if STATIC else (
        '<animateTransform attributeName="transform" type="rotate" '
        'values="-5.5 0 0;4.2 0 0;-2.8 0 0;1.6 0 0;-0.6 0 0;0 0;0 0;-3 0 0;2 0 0;-1 0 0;0 0" '
        'keyTimes="0;0.10;0.20;0.30;0.40;0.50;0.66;0.74;0.82;0.91;1" '
        'dur="10s" repeatCount="indefinite"/>'
    )
    drop_anim = "" if STATIC else (
        '<animateTransform attributeName="transform" type="translate" additive="sum" '
        'values="0 -40;0 0;0 0" keyTimes="0;0.09;1" dur="10s" repeatCount="indefinite"/>'
    )

    # Barcode bars
    bars_xml: list[str] = []
    bx = -96.0
    widths = [2, 4, 1.5, 3, 2, 5, 1.5, 2.5, 4, 2, 1.5, 3.5, 2, 4.5, 1.5, 3, 2, 2.5, 4, 1.5, 3, 2, 4, 2, 1.5, 3, 2.5, 4, 2, 3, 1.5, 2, 3, 2]
    for i, bw in enumerate(widths):
        if bx + bw > 96.0:
            break
        if i % 2 == 0 or bw >= 3:
            bars_xml.append(f'<rect x="{bx:.1f}" y="352" width="{bw:.1f}" height="22" fill="{TEXT}" opacity="0.88"/>')
        bx += bw + 2.1

    perim_anim = "" if STATIC else '<animate attributeName="stroke-dashoffset" from="0" to="-360" dur="3.6s" repeatCount="indefinite"/>'
    foil_anim = "" if STATIC else '<animateTransform attributeName="transform" type="translate" values="-280 -80;280 80;-280 -80" dur="6.5s" repeatCount="indefinite"/>'

    score = data["commits"] * 0.45 + data["prs"] * 4.5 + data["issues"] * 2.0 + data["stars"] * 5.0 + data["repos"] * 4.0
    ninja_rank = "S" if score >= 900 else ("A+" if score >= 620 else "A")

    card.add(
        f'<g transform="translate(192, 18)">'
        f"<g>"
        f"{swing_anim}{drop_anim}"
        # Red/orange SHINOBI lanyard strap
        f'<rect x="-17" y="0" width="34" height="72" rx="5" fill="#2A1612" stroke="{TANGERINE}" stroke-width="1.2"/>'
        f'<line x1="-11" y1="4" x2="-11" y2="68" stroke="{TANGERINE}" stroke-width="2" stroke-opacity="0.8"/>'
        f'<line x1="11" y1="4" x2="11" y2="68" stroke="{TANGERINE}" stroke-width="2" stroke-opacity="0.8"/>'
        + card.mono(0, 39, "SHINOBI", size=7.5, fill=TEXT, anchor="middle", extra='transform="rotate(-90 0 39)"')
        # Clasp
        + f'<rect x="-12" y="66" width="24" height="14" rx="4" fill="url(#metalClasp)"/>'
        f'<rect x="-6" y="76" width="12" height="16" rx="4" fill="none" stroke="url(#metalClasp)" stroke-width="3"/>'
        # ID Card body
        f'<g clip-path="url(#idCardClip)">'
        f'<rect x="-126" y="88" width="252" height="334" rx="16" fill="#13151A"/>'
        f'<rect x="-126" y="88" width="252" height="5" fill="{TANGERINE}"/>'
        f'<rect x="-22" y="97" width="44" height="5.5" rx="2.75" fill="{BG}" stroke="{BORDER}" stroke-width="1"/>'
        + card.mono(-106, 117, "NINJA REG · No. 225143", size=9, fill=MUTED)
        # Portrait + traveling light
        + f'<image href="{data.get("id_portrait_uri", data["avatar_uri"])}" x="-98" y="132" width="92" height="92" '
        f'clip-path="url(#idPhotoClip)" preserveAspectRatio="xMidYMid slice"/>'
        f'<rect x="-98" y="132" width="92" height="92" rx="13" stroke="{BORDER}" stroke-width="1.5"/>'
        f'<rect x="-98" y="132" width="92" height="92" rx="13" stroke="url(#travelGlow)" stroke-width="2.4" '
        f'stroke-dasharray="72 288" stroke-linecap="round">{perim_anim}</rect>'
        # Red circular RANK seal beside portrait
        + f'<circle cx="54" cy="176" r="34" fill="#291214" stroke="#E2383F" stroke-width="2" stroke-dasharray="5 3"/>'
        + card.mono(54, 165, "RANK", size=9, fill="#FF9EB1", anchor="middle", letter_spacing=1.2)
        + card.text(54, 192, ninja_rank, font="b800", size=24, fill=TEXT, anchor="middle")
        # Gold EMV chip + Name/Role
        + f'<rect x="-102" y="238" width="30" height="20" rx="4" fill="url(#goldChip)" stroke="#8A5A08" stroke-width="0.8"/>'
        f'<line x1="-102" y1="248" x2="-72" y2="248" stroke="#7A4F06" stroke-width="0.8"/>'
        f'<line x1="-87" y1="238" x2="-87" y2="258" stroke="#7A4F06" stroke-width="0.8"/>'
        + card.text(-62, 249, "Mahesh Kumar P.", font="b700", size=16.5, fill=TEXT)
        + card.mono(-62, 265, "MERN & FUSION SHINOBI", size=9.5, fill=TANGERINE)
        # 2x2 Ninja metadata grid
        + card.mono(-102, 290, "VILLAGE", size=8.5, fill=MUTED)
        + card.mono(-102, 303, "Konoha.dev", size=10.5, fill=TEXT)
        + card.mono(10, 290, "BASE", size=8.5, fill=MUTED)
        + card.mono(10, 303, "Hyderabad, IN", size=10.5, fill=TEXT)
        + card.mono(-102, 324, "SQUAD", size=8.5, fill=MUTED)
        + card.mono(-102, 337, "Deloitte", size=10.5, fill=BUTTER)
        + card.mono(10, 324, "SINCE", size=8.5, fill=MUTED)
        + card.mono(10, 337, "2020", size=10.5, fill=SAGE)
        # Barcode + footer line
        + "".join(bars_xml)
        + f'<circle cx="-94" cy="396" r="3.5" fill="{SAGE}"/>'
        + card.mono(-84, 399.5, "ACTIVE DUTY", size=9, fill=SAGE)
        + card.mono(102, 399.5, f"@{USERNAME}", size=9, fill=MUTED, anchor="end")
        + f'<rect x="-150" y="60" width="160" height="390" transform="rotate(22)" fill="url(#holoFoil)">{foil_anim}</rect>'
        + "</g>"
        f'<rect x="-126" y="88" width="252" height="334" rx="16" stroke="{BORDER}" stroke-width="1.5"/>'
        f"</g></g>"
    )

    # Right column: // MISSION DASHBOARD — Stats from the field
    rx = 382.0
    card.add(card.mono(rx, 42, "// MISSION DASHBOARD", size=11.5, fill=TANGERINE, letter_spacing=1.1))
    card.add(card.text(rx, 72, "Stats from the field", font="b800", size=26, fill=TEXT))
    live_lbl = "LIVE · DEC 2026"
    lw = FONTS.measure(live_lbl, "mono", 10.5) + 28
    live_xml, _ = card.pill(1248 - lw, 30, live_lbl, size=10.5, fg=SAGE, bg=SURFACE, stroke=SAGE, height=24, dot=SAGE)
    card.add(live_xml)

    # 4 KPI Tiles across top
    kpis = [
        ("PUBLIC REPOS", str(data["repos"]), TANGERINE),
        ("COMMITS", fmt_num(data["commits"]), BUTTER),
        ("PRs & ISSUES", fmt_num(data["prs"] + data["issues"]), SAGE),
        ("LEETCODE SOLVED", COMPETITIVE_PLATFORMS[0]["metric"].split()[0], BLUSH),
    ]
    kw = 205.0
    kgap = 15.0
    ky = 92.0
    for idx, (klbl, kval, kcol) in enumerate(kpis):
        kx = rx + idx * (kw + kgap)
        card.add(f'<rect x="{kx}" y="{ky}" width="{kw}" height="74" rx="13" fill="{SURFACE}" stroke="{BORDER}" stroke-width="1"/>')
        card.add(f'<rect x="{kx + 14}" y="{ky + 14}" width="26" height="3.5" rx="1.75" fill="{kcol}"/>')
        card.add(card.text(kx + 14, ky + 44, kval, font="b800", size=26, fill=TEXT))
        card.add(card.mono(kx + 14, ky + 62, klbl, size=9.5, fill=MUTED))

    # Bottom-left panel: Horizontal Bar Chart (TOP MISSIONS · CODE KB)
    bx0, by0, bw0, bh0 = rx, 184.0, 514.0, 254.0
    card.add(f'<rect x="{bx0}" y="{by0}" width="{bw0}" height="{bh0}" rx="14" fill="{SURFACE}" stroke="{BORDER}" stroke-width="1"/>')
    card.add(card.mono(bx0 + 18, by0 + 26, "TOP MISSIONS · CODE VOLUME (KB)", size=10.5, fill=MUTED))

    missions = [
        ("studentTracker", 203, TANGERINE),
        ("MangoBarProject", 112, "#FF9D4D"),
        ("Ecommerce", 106, BUTTER),
        ("RESUME-BUILDER", 64, "#F5B841"),
        ("VoiceAuth-CCP", 33, SAGE),
    ]
    max_kb = 203.0
    bar_max_w = 240.0
    my = by0 + 50.0
    for idx, (mname, mkb, mcol) in enumerate(missions):
        card.add(card.mono(bx0 + 18, my + 14, mname, size=11.5, fill=TEXT))
        track_x = bx0 + 178.0
        fill_w = max(24.0, (mkb / max_kb) * bar_max_w)
        card.add(f'<rect x="{track_x}" y="{my + 2}" width="{bar_max_w}" height="16" rx="8" fill="{SURFACE_ALT}"/>')
        bar_anim = "" if STATIC else (
            f'<animate attributeName="width" values="12;{fill_w:.1f};{fill_w:.1f}" '
            f'keyTimes="0;0.35;1" dur="7s" begin="{idx * 0.14:.2f}s" repeatCount="indefinite"/>'
        )
        card.add(f'<rect x="{track_x}" y="{my + 2}" width="{fill_w:.1f}" height="16" rx="8" fill="{mcol}">{bar_anim}</rect>')
        card.add(card.mono(track_x + bar_max_w + 12, my + 14, f"{mkb} KB", size=10.5, fill=mcol))
        my += 38.0

    # Bottom-right panel: CHAKRA NATURES
    cx0, cy0, cw0, ch0 = rx + 532.0, 184.0, 334.0, 254.0
    card.add(f'<rect x="{cx0}" y="{cy0}" width="{cw0}" height="{ch0}" rx="14" fill="{SURFACE}" stroke="{BORDER}" stroke-width="1"/>')
    card.add(card.mono(cx0 + 18, cy0 + 26, "CHAKRA NATURES", size=10.5, fill=MUTED))

    natures = [
        ("TAIJUTSU", "React · TypeScript · Redux · Vite", TANGERINE),
        ("GENJUTSU", "Workfront Fusion · Salesforce · WBS", SAGE),
        ("NINJUTSU", "Node.js · MongoDB · JWT · Docker", BUTTER),
    ]
    ny = cy0 + 46.0
    for ntitle, ndesc, ncol in natures:
        card.add(f'<rect x="{cx0 + 16}" y="{ny}" width="{cw0 - 32}" height="56" rx="11" fill="{SURFACE_ALT}" stroke="{BORDER}" stroke-width="1"/>')
        card.add(f'<rect x="{cx0 + 16}" y="{ny + 12}" width="3.5" height="32" rx="1.75" fill="{ncol}"/>')
        card.add(card.mono(cx0 + 30, ny + 22, ntitle, size=11, fill=ncol, letter_spacing=1.0))
        card.add(card.text(cx0 + 30, ny + 42, ndesc, font="b500", size=12.5, fill=TEXT))
        ny += 66.0

    return card.render()


# ---------------------------------------------------------------------------
# Card 1c: My Ninja Way — Naruto Arms-Crossed + Capabilities (1280 x 390)
# ---------------------------------------------------------------------------

def build_ninja_way() -> str:
    card = Card(1280, 390)
    card.add_def(
        '<radialGradient id="nwGlow" cx="50%" cy="50%" r="50%">'
        f'<stop offset="0%" stop-color="{TANGERINE}" stop-opacity="0.28"/>'
        f'<stop offset="65%" stop-color="{BUTTER}" stop-opacity="0.06"/>'
        f'<stop offset="100%" stop-color="{BG}" stop-opacity="0"/>'
        "</radialGradient>"
    )
    card.add_def(
        '<pattern id="nwDots" width="22" height="22" patternUnits="userSpaceOnUse">'
        f'<circle cx="2" cy="2" r="1" fill="{BORDER}" opacity="0.65"/>'
        "</pattern>"
    )
    card.add('<rect x="1" y="1" width="1278" height="388" fill="url(#nwDots)" opacity="0.45"/>')

    # Left: Dual anime boy shinobi arms-crossed panel (matching reference layout)
    card.add_def('<clipPath id="nwDuoClip"><rect x="28" y="24" width="428" height="342" rx="16"/></clipPath>')
    duo_path = ASSETS_DIR / "naruto-duo.jpg"
    if duo_path.exists():
        d_b64 = base64.b64encode(duo_path.read_bytes()).decode("ascii")
        d_uri = f"data:image/jpeg;base64,{d_b64}"
        card.add(
            f'<g clip-path="url(#nwDuoClip)">'
            f'<image href="{d_uri}" x="28" y="24" width="428" height="342" preserveAspectRatio="xMidYMid slice"/>'
            f"</g>"
        )
        card.add(f'<rect x="28" y="24" width="428" height="342" rx="16" stroke="{BORDER}" stroke-width="1.2"/>')

    # Konoha-inspired swirl accent badge in top-left of art box
    card.add(f'<circle cx="56" cy="52" r="15" fill="{SURFACE_ALT}" stroke="{TANGERINE}" stroke-width="1.3"/>')
    card.add(
        '<path d="M56 52 c2 -3 6 -3 7 0 c1 4 -3 8 -8 8 c-6 0 -10 -5 -9 -11 c1 -7 8 -11 15 -9" '
        f'stroke="{TANGERINE}" stroke-width="1.8" stroke-linecap="round" fill="none"/>'
    )

    # Right column
    rx = 486.0
    rw_col = 762.0
    card.add(card.mono(rx, 46, "// MY NINJA WAY", size=12, fill=TANGERINE, letter_spacing=1.2))
    card.add(card.text(rx, 82, "Believe it — then ship it", font="b800", size=32, fill=TEXT))
    card.add(
        card.text(
            rx,
            110,
            "Adobe Workfront & Fusion Developer at Deloitte · Full Stack MERN Engineer",
            font="b500",
            size=14.5,
            fill=MUTED,
        )
    )

    rows = [
        ("react", "Interfaces that feel alive", "React.js, Redux, TypeScript, Tailwind CSS & Framer Motion", TANGERINE),
        ("adobe", "Enterprise-grade automation", "Adobe Workfront, Fusion scenarios, Salesforce sync & WBS pipelines", BUTTER),
        ("nodedotjs", "Scalable backend plumbing", "Node.js, Express, MongoDB, JWT RBAC, REST APIs & Razorpay", SAGE),
    ]
    ry = 132.0
    for slug, title, desc, col in rows:
        card.add(f'<rect x="{rx}" y="{ry}" width="{rw_col}" height="58" rx="12" fill="{SURFACE}" stroke="{BORDER}" stroke-width="1"/>')
        card.add(f'<rect x="{rx + 12}" y="{ry + 11}" width="36" height="36" rx="9" fill="{SURFACE_ALT}" stroke="{col}" stroke-opacity="0.55" stroke-width="1.1"/>')
        card.add(card.icon(slug, rx + 20, ry + 19, 20, color=col))
        card.add(card.text(rx + 62, ry + 26, title, font="b700", size=15, fill=TEXT))
        card.add(card.mono(rx + 62, ry + 45, desc, size=11.5, fill=MUTED))
        ry += 68.0

    # Bottom bordered quote strip
    card.add(f'<rect x="{rx}" y="338" width="{rw_col}" height="30" rx="15" fill="{SURFACE_ALT}" stroke="{TANGERINE}" stroke-opacity="0.45" stroke-width="1"/>')
    card.add(card.mono(rx + 18, 357, '"Write clean code and automate every repeatable workflow."', size=11.5, fill=TEXT))
    card.add(card.mono(rx + rw_col - 16, 357, "NINDO · B.TECH CSE 8.85", size=10.5, fill=BUTTER, anchor="end"))

    return card.render()


# ---------------------------------------------------------------------------
# Card 2b: Jutsu Arsenal — Naruto Chakra Orb + 20 Skill Tiles (1280 x 405)
# ---------------------------------------------------------------------------

def build_jutsu_stack() -> str:
    card = Card(1280, 405)
    card.add_def(
        '<radialGradient id="chakraOrb" cx="50%" cy="50%" r="50%">'
        '<stop offset="0%" stop-color="#FFFFFF"/>'
        f'<stop offset="30%" stop-color="{BUTTER}"/>'
        f'<stop offset="65%" stop-color="{TANGERINE}" stop-opacity="0.75"/>'
        f'<stop offset="100%" stop-color="{TANGERINE}" stop-opacity="0"/>'
        "</radialGradient>"
    )
    card.add_def(
        '<linearGradient id="chakraBeam" x1="0%" y1="50%" x2="100%" y2="50%">'
        f'<stop offset="0%" stop-color="{BUTTER}" stop-opacity="0.34"/>'
        f'<stop offset="55%" stop-color="{TANGERINE}" stop-opacity="0.09"/>'
        f'<stop offset="100%" stop-color="{BG}" stop-opacity="0"/>'
        "</linearGradient>"
    )
    card.add_def(
        '<pattern id="jtDots" width="22" height="22" patternUnits="userSpaceOnUse">'
        f'<circle cx="2" cy="2" r="1" fill="{BORDER}" opacity="0.65"/>'
        "</pattern>"
    )
    card.add('<rect x="1" y="1" width="1278" height="403" fill="url(#jtDots)" opacity="0.45"/>')

    # Light beam from chakra orb illuminating the skill grid
    card.add('<polygon points="278,136 1246,74 1246,374 278,154" fill="url(#chakraBeam)"/>')

    # Left: Naruto pointing / channeling chakra orb
    pointing_path = ASSETS_DIR / "naruto-pointing.png"
    if pointing_path.exists():
        p_b64 = base64.b64encode(pointing_path.read_bytes()).decode("ascii")
        p_uri = f"data:image/png;base64,{p_b64}"
        card.add(f'<image href="{p_uri}" x="36" y="42" width="249" height="330" preserveAspectRatio="xMidYMid meet"/>')

    orb_pulse = "" if STATIC else '<animate attributeName="r" values="28;38;28" dur="2.2s" repeatCount="indefinite"/>'
    card.add(f'<circle cx="268" cy="144" r="32" fill="url(#chakraOrb)">{orb_pulse}</circle>')
    card.add(f'<circle cx="268" cy="144" r="10" fill="#FFFFFF" opacity="0.9"/>')

    # Right: // JUTSU ARSENAL + 4x5 grid of 20 glassmorphic skill tiles
    rx = 344.0
    card.add(card.mono(rx, 42, "// JUTSU ARSENAL", size=12, fill=TANGERINE, letter_spacing=1.2))
    card.add(card.text(rx, 72, "Techniques Mastered", font="b800", size=24, fill=TEXT))
    cnt_xml, _ = card.pill(1042, 32, "20 TECHNIQUES MASTERED", size=10.5, fg=BUTTER, bg=SURFACE, stroke=BORDER, height=24, dot=TANGERINE)
    card.add(cnt_xml)

    skills = [
        ("html5", "HTML5"), ("css", "CSS3"), ("javascript", "JavaScript"), ("typescript", "TypeScript"), ("react", "React.js"),
        ("redux", "Redux"), ("tailwindcss", "Tailwind"), ("vite", "Vite"), ("nodedotjs", "Node.js"), ("express", "Express.js"),
        ("mongodb", "MongoDB"), ("mysql", "MySQL"), ("python", "Python"), ("openjdk", "Java"), ("graphql", "GraphQL"),
        ("adobe", "Workfront"), ("salesforce", "Salesforce"), ("mulesoft", "MuleSoft"), ("docker", "Docker"), ("git", "Git"),
    ]

    if not STATIC:
        card.add_style(
            """
@keyframes tileGlow {
  0%, 75%, 100% { stroke-opacity: 0.35; }
  88%           { stroke-opacity: 1; }
}
.jt-tile { animation: tileGlow 5s ease-in-out infinite; }
"""
        )

    tw, th = 166.0, 62.0
    gx, gy = 16.0, 14.0
    start_x, start_y = rx, 94.0
    accents = [TANGERINE, BUTTER, SAGE, BLUSH]

    for idx, (slug, lbl) in enumerate(skills):
        col_i = idx % 5
        row_i = idx // 5
        tx = start_x + col_i * (tw + gx)
        ty = start_y + row_i * (th + gy)
        ic = ICONS[slug]
        ic_col = ic["hex"]
        if slug in ("express", "openjdk", "github", "json"):
            ic_col = TEXT
        accent = accents[idx % len(accents)]
        delay = f"{(idx * 0.25) % 5.0:.2f}s"
        cls = "" if STATIC else 'class="jt-tile"'

        card.add(
            f'<rect x="{tx}" y="{ty}" width="{tw}" height="{th}" rx="12" '
            f'fill="{SURFACE}" stroke="{accent}" stroke-opacity="0.35" stroke-width="1.2" {cls} style="animation-delay:{delay}"/>'
        )
        card.add(card.icon(slug, tx + 16, ty + 19, 24, color=ic_col))
        card.add(card.text(tx + 50, ty + 36, lbl, font="b700", size=13.5, fill=TEXT))

    return card.render()


# ---------------------------------------------------------------------------
# Card 2: About as a Chat App (1280 x 590)
# ---------------------------------------------------------------------------

def build_about(data: dict[str, Any]) -> str:
    card = Card(1280, 610)

    # Chat app top header bar
    card.add(f'<rect x="1.5" y="1.5" width="1277" height="68" fill="{SURFACE}"/>')
    card.add(f'<line x1="0" y1="70" x2="1280" y2="70" stroke="{BORDER}" stroke-width="1.2"/>')
    card.add_def('<clipPath id="miniAvClip"><circle cx="48" cy="36" r="20"/></clipPath>')
    card.add(
        f'<image href="{data["avatar_uri"]}" x="28" y="16" width="40" height="40" '
        f'clip-path="url(#miniAvClip)" preserveAspectRatio="xMidYMid slice"/>'
    )
    card.add(f'<circle cx="48" cy="36" r="20" stroke="{TANGERINE}" stroke-width="1.5"/>')
    # Online green dot
    card.add(f'<circle cx="62" cy="50" r="6" fill="{SURFACE}"/>')
    card.add(f'<circle cx="62" cy="50" r="4.5" fill="{SAGE}"/>')

    card.add(card.text(82, 32, PROFILE["name"], font="b700", size=16, fill=TEXT))
    card.add(card.mono(82, 51, "online · usually replies in a commit", size=12, fill=SAGE))
    tag_xml, _ = card.pill(1126, 23, "~/about.chat", size=11, fg=MUTED, bg=SURFACE_ALT, stroke=BORDER, dot=TANGERINE)
    card.add(tag_xml)

    # 8 alternating bubbles (grey questions left, tangerine answers right) on a 22s loop
    messages = [
        ("L", "Hey Mahesh! What do you build and specialize in?"),
        ("R", "Full Stack MERN apps & Adobe Workfront Fusion enterprise automation."),
        ("L", "Where have you been working recently?"),
        ("R", "Deloitte (Workfront & Fusion) and Summer Solutions (MERN & Integration)."),
        ("L", "What backend and integration work do you enjoy most?"),
        ("R", "JWT/RBAC APIs, MongoDB query tuning, Salesforce sync & Razorpay flows."),
        ("L", "Any certifications or academic highlights?"),
        ("R", "Adobe Workfront Core & Fusion Certified · B.Tech CSE 8.85 CGPA."),
    ]

    cur_y = 92.0
    max_bw = 690.0
    loop_s = 22.0
    step_s = 2.25  # 8 messages * 2.25s = 18s reveal + 4s hold

    css_rules: list[str] = []
    for idx, (side, msg) in enumerate(messages):
        tw = FONTS.measure(msg, "b500", 14.5)
        bw = min(max_bw, tw + 34)
        bh = 42.0
        bx = 34.0 if side == "L" else (1246.0 - bw)
        bg = SURFACE_ALT if side == "L" else TANGERINE
        fg = TEXT if side == "L" else BG
        stroke = BORDER if side == "L" else TANGERINE
        tail_x = bx - 5 if side == "L" else bx + bw - 5

        t_start = idx * step_s
        t_type_end = t_start + 0.85
        # Typing indicator appears right before each bubble
        if not STATIC:
            dot_x = bx + 12
            dot_y = cur_y + bh / 2
            p_s = (t_start / loop_s) * 100.0
            p_e = (t_type_end / loop_s) * 100.0
            p_s1 = min(99.5, p_s + 0.6)
            p_e1 = max(p_s1 + 0.1, p_e - 0.5)
            css_rules.append(
                f"@keyframes typ{idx} {{"
                f" 0%, {p_s:.2f}% {{ opacity: 0; }}"
                f" {p_s1:.2f}%, {p_e1:.2f}% {{ opacity: 1; }}"
                f" {p_e:.2f}%, 100% {{ opacity: 0; }}"
                f"}}"
                f" .typ-{idx} {{ opacity: 0; animation: typ{idx} {loop_s}s linear infinite; }}"
            )
            dots = []
            for d_i in range(3):
                dots.append(
                    f'<circle cx="{dot_x + 14 + d_i * 11:.1f}" cy="{dot_y:.1f}" r="3.2" fill="{MUTED}">'
                    f'<animate attributeName="cy" values="{dot_y:.1f};{dot_y - 4:.1f};{dot_y:.1f}" '
                    f'dur="0.6s" begin="{d_i * 0.14:.2f}s" repeatCount="indefinite"/>'
                    f"</circle>"
                )
            card.add(
                f'<g class="typ-{idx} rm-hide">'
                f'<rect x="{bx:.1f}" y="{cur_y + 4:.1f}" width="66" height="34" rx="17" '
                f'fill="{SURFACE_ALT}" stroke="{BORDER}" stroke-width="1"/>'
                + "".join(dots)
                + "</g>"
            )

            # Bubble reveal keyframe
            b_show = min(99.0, p_e + 1.2)
            css_rules.append(
                f"@keyframes msg{idx} {{"
                f" 0%, {p_e:.2f}% {{ opacity: 0; transform: translateY(8px) scale(0.97); }}"
                f" {b_show:.2f}%, 92% {{ opacity: 1; transform: translateY(0px) scale(1); }}"
                f" 97%, 100% {{ opacity: 0; transform: translateY(0px) scale(1); }}"
                f"}}"
                f" .msg-{idx} {{ opacity: 0; transform-box: fill-box; transform-origin: {'left' if side == 'L' else 'right'} center; "
                f"animation: msg{idx} {loop_s}s cubic-bezier(.2,.8,.2,1) infinite; }}"
            )
            cls_attr = f'class="msg-{idx} rm-show"'
        else:
            cls_attr = 'class="rm-show"'

        card.add(
            f"<g {cls_attr}>"
            f'<rect x="{bx:.1f}" y="{cur_y:.1f}" width="{bw:.1f}" height="{bh:.1f}" '
            f'rx="16" fill="{bg}" stroke="{stroke}" stroke-width="1"/>'
            f'<circle cx="{tail_x + (5 if side == "L" else 0):.1f}" cy="{cur_y + bh - 6:.1f}" r="4" fill="{bg}"/>'
            + card.text(bx + 17, cur_y + 26, msg, font="b500" if side == "L" else "b700", size=14.5, fill=fg)
            + "</g>"
        )
        cur_y += bh + 20.0

    if css_rules:
        card.add_style("\n".join(css_rules))

    return card.render()


# ---------------------------------------------------------------------------
# Card 3: Tech Stack — 36 Tools on 3 Tilted 3D Rings (1280 x 520)
# ---------------------------------------------------------------------------

def build_tech_stack() -> str:
    card = Card(1280, 520)

    # Header
    card.add(card.mono(36, 40, "~/stack", size=12, fill=TANGERINE))
    card.add(card.text(36, 70, "Tech Stack in 3D Orbit", font="b800", size=28, fill=TEXT))
    cnt_xml, _ = card.pill(1110, 38, "36 TOOLS · 3 RINGS", size=11, fg=MUTED, bg=SURFACE, stroke=BORDER, dot=SAGE)
    card.add(cnt_xml)

    # Glossy cream 3D ball radial gradient + inner rim + drop shadow
    card.add_def(
        '<radialGradient id="creamBall" cx="32%" cy="28%" r="72%">'
        '<stop offset="0%" stop-color="#FFFFFF"/>'
        '<stop offset="35%" stop-color="#F7F3EC"/>'
        '<stop offset="76%" stop-color="#DCD3C4"/>'
        '<stop offset="100%" stop-color="#B7AD9E"/>'
        "</radialGradient>"
    )
    card.add_def(
        '<radialGradient id="ballShadow" cx="50%" cy="50%" r="50%">'
        '<stop offset="0%" stop-color="#000000" stop-opacity="0.55"/>'
        '<stop offset="100%" stop-color="#000000" stop-opacity="0"/>'
        "</radialGradient>"
    )
    # Back half and front half clipPaths in ring-local coords
    card.add_def('<clipPath id="ringBackHalf"><rect x="-260" y="-260" width="520" height="260"/></clipPath>')
    card.add_def('<clipPath id="ringFrontHalf"><rect x="-260" y="0" width="520" height="260"/></clipPath>')

    ring_centers = [232.0, 640.0, 1048.0]
    cy = 310.0
    rx = 166.0
    ry = 58.0
    steps = 36

    for r_idx, ring in enumerate(TECH_RINGS):
        cx = ring_centers[r_idx]
        tilt = ring["tilt"]
        col = ring["color"]
        direction = ring["dir"]
        dur = ring["dur"]

        # Colored mono ring title above each ring
        card.add(card.mono(cx, 134, ring["title"], size=12, fill=col, anchor="middle", letter_spacing=1.2))
        card.add(
            f'<line x1="{cx - 56:.1f}" y1="146" x2="{cx + 56:.1f}" y2="146" '
            f'stroke="{col}" stroke-width="2" stroke-opacity="0.45" stroke-linecap="round"/>'
        )

        # Build back-layer & front-layer orbiting balls
        def build_orbit_items() -> str:
            out: list[str] = []
            items = ring["items"]
            n = len(items)
            for idx, (slug, label) in enumerate(items):
                ic = ICONS[slug]
                icon_col = darken_for_cream(ic["hex"], max_luma=0.44)
                phase = idx / n
                if STATIC:
                    ang = phase * 2 * math.pi
                    px = rx * math.cos(ang)
                    py = ry * math.sin(ang)
                    depth = (math.sin(ang) + 1.0) / 2.0  # 0 back -> 1 front
                    sc = 0.66 + 0.44 * depth
                    op = 0.52 + 0.48 * depth
                    ball_xml = (
                        f'<g transform="translate({px:.2f},{py:.2f}) scale({sc:.3f})" opacity="{op:.3f}">'
                        f'<g transform="rotate({-tilt})">'
                        f'<ellipse cx="0" cy="18" rx="16" ry="5" fill="url(#ballShadow)"/>'
                        f'<circle cx="0" cy="0" r="18.5" fill="url(#creamBall)" stroke="#9D9385" stroke-width="0.9"/>'
                        f'<ellipse cx="-5.5" cy="-7.5" rx="7" ry="4" transform="rotate(-24 -5.5 -7.5)" fill="#FFFFFF" opacity="0.72"/>'
                        f'{card.icon(slug, -10.5, -10.5, 21, color=icon_col)}'
                        f"</g></g>"
                    )
                    out.append(ball_xml)
                else:
                    # SMIL translate, scale, and opacity along tilted ellipse
                    t_vals = []
                    s_vals = []
                    o_vals = []
                    for s_i in range(steps + 1):
                        u = (s_i / steps) * direction + phase
                        ang = u * 2 * math.pi
                        px = rx * math.cos(ang)
                        py = ry * math.sin(ang)
                        depth = (math.sin(ang) + 1.0) / 2.0
                        sc = 0.66 + 0.44 * depth
                        op = 0.50 + 0.50 * depth
                        t_vals.append(f"{px:.1f} {py:.1f}")
                        s_vals.append(f"{sc:.3f}")
                        o_vals.append(f"{op:.3f}")
                    ball_xml = (
                        f"<g>"
                        f'<animateTransform attributeName="transform" type="translate" '
                        f'values="{";".join(t_vals)}" dur="{dur}s" repeatCount="indefinite"/>'
                        f'<animateTransform attributeName="transform" type="scale" additive="sum" '
                        f'values="{";".join(s_vals)}" dur="{dur}s" repeatCount="indefinite"/>'
                        f'<animate attributeName="opacity" values="{";".join(o_vals)}" '
                        f'dur="{dur}s" repeatCount="indefinite"/>'
                        f'<g transform="rotate({-tilt})">'
                        f'<ellipse cx="0" cy="18" rx="16" ry="5" fill="url(#ballShadow)"/>'
                        f'<circle cx="0" cy="0" r="18.5" fill="url(#creamBall)" stroke="#9D9385" stroke-width="0.9"/>'
                        f'<ellipse cx="-5.5" cy="-7.5" rx="7" ry="4" transform="rotate(-24 -5.5 -7.5)" fill="#FFFFFF" opacity="0.72"/>'
                        f'{card.icon(slug, -10.5, -10.5, 21, color=icon_col)}'
                        f"</g></g>"
                    )
                    out.append(ball_xml)
            return "\n".join(out)

        orbit_items_xml = build_orbit_items()

        # Center hub + back/front clipped halves
        card.add(
            f'<g transform="translate({cx},{cy}) rotate({tilt})">\n'
            # Back ellipse track
            f'  <path d="M {-rx} 0 A {rx} {ry} 0 0 1 {rx} 0" stroke="{BORDER}" stroke-width="2" fill="none"/>\n'
            f'  <path d="M {-rx + 12} 0 A {rx - 12} {ry - 6} 0 0 1 {rx - 12} 0" stroke="{col}" stroke-opacity="0.25" stroke-width="1" stroke-dasharray="3 5" fill="none"/>\n'
            # Back half items clipped behind center core
            f'  <g clip-path="url(#ringBackHalf)">\n{orbit_items_xml}\n  </g>\n'
            # Center 3D hub core (upright)
            f'  <g transform="rotate({-tilt})">\n'
            f'    <circle cx="0" cy="0" r="40" fill="{SURFACE}" stroke="{col}" stroke-width="2" stroke-opacity="0.75"/>\n'
            f'    <circle cx="0" cy="0" r="32" fill="{SURFACE_ALT}" stroke="{BORDER}" stroke-width="1"/>\n'
            f'    {card.text(0, -1, str(len(ring["items"])), font="b800", size=22, fill=col, anchor="middle")}\n'
            f'    {card.mono(0, 14, "TOOLS", size=9.5, fill=MUTED, anchor="middle")}\n'
            f'  </g>\n'
            # Front ellipse track
            f'  <path d="M {-rx} 0 A {rx} {ry} 0 0 0 {rx} 0" stroke="{col}" stroke-opacity="0.55" stroke-width="2" fill="none"/>\n'
            # Front half items drawn in front
            f'  <g clip-path="url(#ringFrontHalf)">\n{orbit_items_xml}\n  </g>\n'
            f"</g>"
        )

        # Compact legend pill list below each ring (2 rows of 6 tool names)
        names = [lbl for _, lbl in ring["items"]]
        row1 = " · ".join(names[:6])
        row2 = " · ".join(names[6:])
        card.add(card.mono(cx, 446, row1, size=10.5, fill=MUTED, anchor="middle"))
        card.add(card.mono(cx, 466, row2, size=10.5, fill=MUTED, anchor="middle"))

    return card.render()


# ---------------------------------------------------------------------------
# Card 4a: GitHub Stats — Isometric 3D Bars + Flipping Gold Rank Coin (630 x 340)
# ---------------------------------------------------------------------------

def build_stats(data: dict[str, Any]) -> str:
    card = Card(630, 340)
    card.add(card.mono(28, 36, "~/stats", size=11.5, fill=TANGERINE))
    card.add(card.text(28, 64, "GitHub Stats", font="b800", size=24, fill=TEXT))
    if data["is_sample_github"]:
        sp, _ = card.pill(512, 24, "SAMPLE", size=10, fg=BUTTER, bg=SURFACE_ALT, stroke=BORDER, height=22)
        card.add(sp)

    # Isometric floor grid
    floor_y = 266.0
    card.add(
        f'<polygon points="34,{floor_y - 12} 224,{floor_y - 68} 418,{floor_y - 12} 224,{floor_y + 44}" '
        f'fill="{SURFACE}" stroke="{BORDER}" stroke-width="1"/>'
    )

    metrics = [
        ("Commits", data["commits"], TANGERINE),
        ("PRs", data["prs"], BUTTER),
        ("Issues", data["issues"], SAGE),
        ("Stars", data["stars"], BLUSH),
        ("Repos", data["repos"], "#E6A96E"),
    ]
    max_log = max(math.log10(max(1, v) + 1) for _, v, _ in metrics)
    max_h = 128.0
    bar_w = 24.0
    dx = 19.0
    dy = -10.0

    for idx, (label, val, col) in enumerate(metrics):
        bx = 52.0 + idx * 72.0
        by = floor_y - 8.0 + (idx % 2) * 8.0
        h = max(18.0, (math.log10(max(0, val) + 1) / max(0.5, max_log)) * max_h)
        top_col = mix_hex(col, "#FFFFFF", 0.24)
        right_col = mix_hex(col, "#000000", 0.34)
        left_col = col

        if STATIC:
            y_top = by - h
            card.add(
                f"<g>"
                f'<polygon points="{bx},{by} {bx + bar_w},{by} {bx + bar_w},{y_top} {bx},{y_top}" fill="{left_col}"/>'
                f'<polygon points="{bx + bar_w},{by} {bx + bar_w + dx},{by + dy} {bx + bar_w + dx},{y_top + dy} {bx + bar_w},{y_top}" fill="{right_col}"/>'
                f'<polygon points="{bx},{y_top} {bx + bar_w},{y_top} {bx + bar_w + dx},{y_top + dy} {bx + dx},{y_top + dy}" fill="{top_col}"/>'
                + card.text(bx + bar_w / 2 + 6, y_top - 14, fmt_num(val), font="b700", size=13, fill=TEXT, anchor="middle")
                + card.mono(bx + bar_w / 2 + 4, by + 22, label, size=10.5, fill=MUTED, anchor="middle")
                + "</g>"
            )
        else:
            # Grow bar smoothly using SMIL polygon points interpolation
            y_top = by - h
            delay = f"{idx * 0.14:.2f}s"
            l_bot = f"{bx},{by} {bx + bar_w},{by} {bx + bar_w},{by - 4} {bx},{by - 4}"
            l_top = f"{bx},{by} {bx + bar_w},{by} {bx + bar_w},{y_top} {bx},{y_top}"
            r_bot = f"{bx + bar_w},{by} {bx + bar_w + dx},{by + dy} {bx + bar_w + dx},{by + dy - 4} {bx + bar_w},{by - 4}"
            r_top = f"{bx + bar_w},{by} {bx + bar_w + dx},{by + dy} {bx + bar_w + dx},{y_top + dy} {bx + bar_w},{y_top}"
            t_bot = f"{bx},{by - 4} {bx + bar_w},{by - 4} {bx + bar_w + dx},{by + dy - 4} {bx + dx},{by + dy - 4}"
            t_top = f"{bx},{y_top} {bx + bar_w},{y_top} {bx + bar_w + dx},{y_top + dy} {bx + dx},{y_top + dy}"
            card.add(
                f"<g>"
                f'<polygon points="{l_top}" fill="{left_col}">'
                f'<animate attributeName="points" values="{l_bot};{l_top};{l_top}" keyTimes="0;0.18;1" dur="8s" begin="{delay}" repeatCount="indefinite"/>'
                f"</polygon>"
                f'<polygon points="{r_top}" fill="{right_col}">'
                f'<animate attributeName="points" values="{r_bot};{r_top};{r_top}" keyTimes="0;0.18;1" dur="8s" begin="{delay}" repeatCount="indefinite"/>'
                f"</polygon>"
                f'<polygon points="{t_top}" fill="{top_col}">'
                f'<animate attributeName="points" values="{t_bot};{t_top};{t_top}" keyTimes="0;0.18;1" dur="8s" begin="{delay}" repeatCount="indefinite"/>'
                f"</polygon>"
                f'<g opacity="1">'
                f'<animate attributeName="opacity" values="0;0;1;1" keyTimes="0;0.16;0.24;1" dur="8s" begin="{delay}" repeatCount="indefinite"/>'
                + card.text(bx + bar_w / 2 + 6, y_top - 14, fmt_num(val), font="b700", size=13, fill=TEXT, anchor="middle")
                + "</g>"
                + card.mono(bx + bar_w / 2 + 4, by + 22, label, size=10.5, fill=MUTED, anchor="middle")
                + "</g>"
            )

    # Gold 3D Rank Coin (S, A+, A, A-, B+, B) flipping every 6s
    score = (
        data["commits"] * 0.45
        + data["prs"] * 4.5
        + data["issues"] * 2.0
        + data["stars"] * 5.0
        + data["followers"] * 3.0
        + data["repos"] * 4.0
    )
    if score >= 900:
        rank = "S"
    elif score >= 620:
        rank = "A+"
    elif score >= 400:
        rank = "A"
    elif score >= 240:
        rank = "A-"
    elif score >= 120:
        rank = "B+"
    else:
        rank = "B"

    coin_cx, coin_cy = 515.0, 176.0
    card.add_def(
        '<radialGradient id="goldFace" cx="35%" cy="30%" r="72%">'
        '<stop offset="0%" stop-color="#FFF5CC"/>'
        f'<stop offset="45%" stop-color="{BUTTER}"/>'
        '<stop offset="85%" stop-color="#D79922"/>'
        '<stop offset="100%" stop-color="#9A670E"/>'
        "</radialGradient>"
    )
    card.add_def(
        '<linearGradient id="goldEdge" x1="0%" y1="0%" x2="0%" y2="100%">'
        '<stop offset="0%" stop-color="#8A5A08"/>'
        f'<stop offset="50%" stop-color="{BUTTER}"/>'
        '<stop offset="100%" stop-color="#6E4604"/>'
        "</linearGradient>"
    )
    if not STATIC:
        card.add_style(
            """
@keyframes coinFlip {
  0%, 74% { transform: scaleX(1); }
  84%     { transform: scaleX(0.08); }
  94%, 100% { transform: scaleX(1); }
}
@keyframes coinRim {
  0%, 74% { opacity: 0; }
  80%, 88% { opacity: 1; }
  94%, 100% { opacity: 0; }
}
.gold-coin { transform-box: fill-box; transform-origin: center; animation: coinFlip 6s ease-in-out infinite; }
.gold-rim { animation: coinRim 6s ease-in-out infinite; }
"""
        )

    coin_cls = "rm-show" if STATIC else "gold-coin rm-show"
    card.add(
        f'<g transform="translate({coin_cx},{coin_cy})">'
        f'<ellipse cx="0" cy="78" rx="48" ry="11" fill="#000000" opacity="0.45"/>'
        + ("" if STATIC else f'<rect x="-7" y="-58" width="14" height="116" rx="6" fill="url(#goldEdge)" class="gold-rim rm-hide"/>')
        + f'<g class="{coin_cls}">'
        f'<circle cx="4" cy="4" r="58" fill="#8A5A08"/>'
        f'<circle cx="0" cy="0" r="58" fill="url(#goldFace)" stroke="#FFF0B3" stroke-width="2"/>'
        f'<circle cx="0" cy="0" r="47" fill="none" stroke="#9A670E" stroke-width="1.5" stroke-dasharray="4 3"/>'
        + card.text(0, 16, rank, font="b800", size=46, fill="#3D2602", anchor="middle")
        + card.mono(0, 34, "RANK", size=9.5, fill="#5E3C05", anchor="middle", letter_spacing=1.5)
        + "</g>"
        + card.mono(0, 108, f"SCORE {int(score)}", size=11, fill=BUTTER, anchor="middle")
        + "</g>"
    )

    return card.render()


# ---------------------------------------------------------------------------
# Card 4b: Most Used Languages — Tilted 3D Donut (630 x 340)
# ---------------------------------------------------------------------------

def build_languages(data: dict[str, Any]) -> str:
    card = Card(630, 340)
    card.add(card.mono(28, 36, "~/languages", size=11.5, fill=SAGE))
    card.add(card.text(28, 64, "Most Used Languages", font="b800", size=24, fill=TEXT))
    if data["is_sample_langs"]:
        sp, _ = card.pill(512, 24, "SAMPLE", size=10, fg=BUTTER, bg=SURFACE_ALT, stroke=BORDER, height=22)
        card.add(sp)

    langs = data["languages"]
    total = max(1, sum(sz for _, sz, _ in langs))

    cx, cy = 190.0, 184.0
    rx, ry = 122.0, 72.0
    inner_rx, inner_ry = 58.0, 34.0
    depth = 26.0

    def ellipse_pt(a: float, rx_: float, ry_: float) -> tuple[float, float]:
        return cx + rx_ * math.cos(a), cy + ry_ * math.sin(a)

    # Compute slice angles starting from -pi/2
    slices: list[dict[str, Any]] = []
    cur_a = -math.pi * 0.5
    for idx, (name, sz, col) in enumerate(langs):
        frac = sz / total
        span = frac * 2 * math.pi
        slices.append(
            {
                "idx": idx,
                "name": name,
                "pct": frac * 100.0,
                "color": col,
                "a0": cur_a,
                "a1": cur_a + span,
            }
        )
        cur_a += span

    if not STATIC:
        card.add_style(
            """
@keyframes topSliceLift {
  0%, 24% { transform: translateY(0px); }
  45%, 72% { transform: translateY(-13px); }
  92%, 100% { transform: translateY(0px); }
}
.top-slice { animation: topSliceLift 5.5s ease-in-out infinite; }
"""
        )

    # Shadow under donut
    card.add(f'<ellipse cx="{cx}" cy="{cy + depth + 16}" rx="{rx + 6}" ry="{ry + 4}" fill="#000000" opacity="0.42"/>')

    # Draw extruded front walls (segments passing through front hemisphere sin(a) > 0)
    # Plus inner back wall where sin(a) < 0 (inner hole visible side)
    def build_slice_group(sl: dict[str, Any]) -> str:
        a0, a1 = sl["a0"], sl["a1"]
        col = sl["color"]
        wall_col = mix_hex(col, "#000000", 0.36)
        inner_wall_col = mix_hex(col, "#000000", 0.48)
        top_col = col

        parts: list[str] = []
        # Subdivide arc into small chunks to render front outer wall accurately
        segs = max(8, int((a1 - a0) / 0.14))
        da = (a1 - a0) / segs
        for s_i in range(segs):
            sa = a0 + s_i * da
            sb = sa + da
            mid = 0.5 * (sa + sb)
            if math.sin(mid) > -0.02:
                x0, y0 = ellipse_pt(sa, rx, ry)
                x1, y1 = ellipse_pt(sb, rx, ry)
                parts.append(
                    f'<polygon points="{x0:.2f},{y0:.2f} {x1:.2f},{y1:.2f} '
                    f'{x1:.2f},{y1 + depth:.2f} {x0:.2f},{y0 + depth:.2f}" fill="{wall_col}"/>'
                )
            if math.sin(mid) < 0.02:
                ix0, iy0 = ellipse_pt(sa, inner_rx, inner_ry)
                ix1, iy1 = ellipse_pt(sb, inner_rx, inner_ry)
                parts.append(
                    f'<polygon points="{ix0:.2f},{iy0:.2f} {ix1:.2f},{iy1:.2f} '
                    f'{ix1:.2f},{iy1 + depth:.2f} {ix0:.2f},{iy0 + depth:.2f}" fill="{inner_wall_col}"/>'
                )

        # Top ring sector path
        ox0, oy0 = ellipse_pt(a0, rx, ry)
        ox1, oy1 = ellipse_pt(a1, rx, ry)
        ix1, iy1 = ellipse_pt(a1, inner_rx, inner_ry)
        ix0, iy0 = ellipse_pt(a0, inner_rx, inner_ry)
        large = 1 if (a1 - a0) > math.pi else 0
        d = (
            f"M {ox0:.2f} {oy0:.2f} "
            f"A {rx:.2f} {ry:.2f} 0 {large} 1 {ox1:.2f} {oy1:.2f} "
            f"L {ix1:.2f} {iy1:.2f} "
            f"A {inner_rx:.2f} {inner_ry:.2f} 0 {large} 0 {ix0:.2f} {iy0:.2f} Z"
        )
        parts.append(f'<path d="{d}" fill="{top_col}" stroke="{BG}" stroke-width="1.2"/>')

        is_top = sl["idx"] == 0
        cls = 'class="top-slice rm-show"' if (is_top and not STATIC) else 'class="rm-show"'
        if STATIC:
            lift = " transform=\"translate(0,-10)\"" if is_top else ""
            return f"<g{lift}>\n" + "\n".join(parts) + "\n</g>"
        drop_delay = f"{sl['idx'] * 0.12:.2f}s"
        return (
            f'<g {cls}>'
            f'<animateTransform attributeName="transform" type="translate" '
            f'values="0 -28;0 0;0 0" keyTimes="0;0.14;1" dur="9s" begin="{drop_delay}" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0;1;1" keyTimes="0;0.10;1" dur="9s" begin="{drop_delay}" repeatCount="indefinite"/>'
            + "\n".join(parts)
            + "</g>"
        )

    # Sort back slices before front slices so top slice overlaps naturally
    ordered = sorted(slices, key=lambda s: math.sin(0.5 * (s["a0"] + s["a1"])))
    for sl in ordered:
        card.add(build_slice_group(sl))

    # Percentage legend on right
    lx = 358.0
    ly = 114.0
    for sl in slices:
        col = sl["color"]
        card.add(
            f'<rect x="{lx}" y="{ly}" width="242" height="28" rx="8" fill="{SURFACE}" stroke="{BORDER}" stroke-width="1"/>'
        )
        card.add(f'<circle cx="{lx + 16}" cy="{ly + 14}" r="4.5" fill="{col}"/>')
        card.add(card.text(lx + 28, ly + 19, sl["name"], font="b700", size=13, fill=TEXT))
        card.add(card.mono(lx + 228, ly + 18, f"{sl['pct']:.1f}%", size=12, fill=col, anchor="end"))
        ly += 35.0

    return card.render()


# ---------------------------------------------------------------------------
# Card 5: Streak Card (1280 x 235)
# ---------------------------------------------------------------------------

def build_streak(data: dict[str, Any]) -> str:
    card = Card(1280, 235)
    st = data["streak"]

    if data["is_sample_calendar"]:
        sp, _ = card.pill(1162, 16, "SAMPLE", size=10, fg=BUTTER, bg=SURFACE_ALT, stroke=BORDER, height=22)
        card.add(sp)

    # Dividers between 3 columns
    card.add(f'<line x1="426" y1="32" x2="426" y2="203" stroke="{BORDER}" stroke-width="1.2"/>')
    card.add(f'<line x1="854" y1="32" x2="854" y2="203" stroke="{BORDER}" stroke-width="1.2"/>')

    # Column 1: Total Contributions
    c1x = 213.0
    card.add(card.mono(c1x, 54, "TOTAL CONTRIBUTIONS", size=12, fill=MUTED, anchor="middle", letter_spacing=1.2))
    card.add(card.text(c1x, 128, fmt_num(st["total"]), font="b800", size=58, fill=TEXT, anchor="middle"))
    r1 = f"{fmt_date_short(st['total_range'][0])} – {fmt_date_short(st['total_range'][1])}"
    card.add(card.mono(c1x, 166, r1, size=12, fill=MUTED, anchor="middle"))
    card.add(f'<rect x="{c1x - 44:.1f}" y="186" width="88" height="4" rx="2" fill="{SAGE}"/>')

    # Column 2: Current Streak with animated flame & progress ring
    c2x = 640.0
    card.add(card.mono(c2x, 42, "CURRENT STREAK", size=12, fill=TANGERINE, anchor="middle", letter_spacing=1.2))
    ring_cx, ring_cy, ring_r = c2x, 114.0, 50.0
    circ = 2 * math.pi * ring_r
    milestone = max(14, ((st["current"] // 14) + 1) * 14)
    pct = min(1.0, max(0.08, st["current"] / milestone))
    dash_target = circ * (1.0 - pct)

    card.add(f'<circle cx="{ring_cx}" cy="{ring_cy}" r="{ring_r}" stroke="{SURFACE_ALT}" stroke-width="6"/>')
    dash_anim = "" if STATIC else (
        f'<animate attributeName="stroke-dashoffset" from="{circ:.1f}" to="{dash_target:.1f}" '
        f'dur="1.4s" fill="freeze"/>'
    )
    card.add(
        f'<circle cx="{ring_cx}" cy="{ring_cy}" r="{ring_r}" stroke="{TANGERINE}" stroke-width="6" '
        f'stroke-linecap="round" stroke-dasharray="{circ:.1f}" stroke-dashoffset="{dash_target:.1f}" '
        f'transform="rotate(-90 {ring_cx} {ring_cy})">{dash_anim}</circle>'
    )

    # Animated flame above count inside ring
    if not STATIC:
        card.add_style(
            """
@keyframes flameFlicker {
  0%, 100% { transform: scale(1) translateY(0px); }
  50% { transform: scale(1.08, 1.14) translateY(-1.5px); }
}
.flame { transform-box: fill-box; transform-origin: center bottom; animation: flameFlicker 1.5s ease-in-out infinite; }
"""
        )
    fl_cls = "rm-show" if STATIC else "flame rm-show"
    card.add(
        f'<g transform="translate({ring_cx},{ring_cy - 18})">'
        f'<g class="{fl_cls}">'
        f'<path d="M0 -16 C6 -9 9 -2 7 4 C5 9 -5 9 -7 4 C-9 -2 -5 -6 -2.5 -9 C-2.5 -5 0 -4 0 -16 Z" fill="{TANGERINE}"/>'
        f'<path d="M0 -7 C3 -3 4 1 3 4.5 C1.5 7 -1.5 7 -3 4.5 C-4 1 -1.5 -3.5 0 -7 Z" fill="{BUTTER}"/>'
        f"</g></g>"
    )
    card.add(card.text(c2x, ring_cy + 19, str(st["current"]), font="b800", size=38, fill=TEXT, anchor="middle"))
    card.add(card.mono(c2x, ring_cy + 36, "DAYS", size=10.5, fill=BUTTER, anchor="middle"))
    r2 = f"{fmt_date_short(st['current_range'][0])} – {fmt_date_short(st['current_range'][1])}"
    card.add(card.mono(c2x, 198, r2, size=12, fill=MUTED, anchor="middle"))

    # Column 3: Longest Streak
    c3x = 1067.0
    card.add(card.mono(c3x, 54, "LONGEST STREAK", size=12, fill=MUTED, anchor="middle", letter_spacing=1.2))
    card.add(card.text(c3x, 128, f"{st['longest']}d", font="b800", size=58, fill=SAGE, anchor="middle"))
    r3 = f"{fmt_date_short(st['longest_range'][0])} – {fmt_date_short(st['longest_range'][1])}"
    card.add(card.mono(c3x, 166, r3, size=12, fill=MUTED, anchor="middle"))
    card.add(f'<rect x="{c3x - 44:.1f}" y="186" width="88" height="4" rx="2" fill="{BUTTER}"/>')

    return card.render()


# ---------------------------------------------------------------------------
# Card 6: Contribution Tetris (1280 x 335)
# ---------------------------------------------------------------------------

def build_tetris(data: dict[str, Any]) -> str:
    card = Card(1280, 335)
    cal = data["calendar"]
    max_c = max(1, max(d["count"] for d in cal))

    card.add(card.mono(36, 36, "~/contributions", size=11.5, fill=TANGERINE))
    card.add(card.text(36, 64, "Contribution Tetris", font="b800", size=24, fill=TEXT))

    # Less-to-More legend in top right
    leg_x = 1030.0
    card.add(card.mono(leg_x - 36, 56, "Less", size=11, fill=MUTED))
    for i, col in enumerate(HEAT):
        card.add(f'<rect x="{leg_x + i * 20}" y="44" width="15" height="15" rx="3.5" fill="{col}" stroke="{BORDER}" stroke-width="0.6"/>')
    card.add(card.mono(leg_x + len(HEAT) * 20 + 6, 56, "More", size=11, fill=MUTED))
    if data["is_sample_calendar"]:
        sp, _ = card.pill(860, 39, "SAMPLE DATA", size=10, fg=BUTTER, bg=SURFACE_ALT, stroke=BORDER, height=22)
        card.add(sp)

    # Grid geometry: 53 columns x 7 rows
    gx0 = 96.0
    gy0 = 138.0
    cell = 16.0
    gap = 5.0
    step = cell + gap  # 21px -> 53 * 21 = 1113px -> ends at 1209px

    # Organize calendar into 53 columns
    cols: list[list[dict[str, Any]]] = []
    if cal:
        # Pad initial week if first day isn't Sunday (weekday 0)
        padded = [None] * cal[0]["weekday"] + cal
        for i in range(0, len(padded), 7):
            cols.append(padded[i : i + 7])
        cols = cols[-53:]
    n_cols = len(cols)

    # Weekday labels
    for wd, lbl in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        card.add(card.mono(gx0 - 14, gy0 + wd * step + 12, lbl, size=10.5, fill=MUTED, anchor="end"))

    # Month labels along top
    last_month = ""
    for c_i, week in enumerate(cols):
        first_real = next((d for d in week if d is not None), None)
        if first_real:
            mon = dt.date.fromisoformat(first_real["date"]).strftime("%b")
            if mon != last_month and c_i < n_cols - 1:
                card.add(card.mono(gx0 + c_i * step, gy0 - 12, mon, size=10.5, fill=MUTED))
                last_month = mon

    # Busiest day & today
    busiest = max(cal, key=lambda d: d["count"]) if cal else {"date": "", "count": 0}
    today_date = cal[-1]["date"] if cal else ""
    busiest_pos = (0.0, 0.0)
    today_pos = (0.0, 0.0)

    # Gantry crane rail above grid
    rail_y = 78.0
    card.add(f'<rect x="{gx0 - 10}" y="{rail_y}" width="{n_cols * step + 14}" height="4" rx="2" fill="{BORDER}"/>')

    # Light sweep gradient + mask over active cells
    card.add_def(
        '<linearGradient id="tetrisSweep" x1="0%" y1="0%" x2="100%" y2="0%">'
        '<stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>'
        '<stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.48"/>'
        '<stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>'
        "</linearGradient>"
    )

    mask_rects: list[str] = []
    cells_xml: list[str] = []
    loop_s = 16.0

    for c_i, week in enumerate(cols):
        # Column drop time across 0.4s..9.4s
        t_col = 0.4 + (c_i / max(1, n_cols - 1)) * 9.0
        for r_i, day in enumerate(week):
            if day is None:
                continue
            x = gx0 + c_i * step
            y = gy0 + r_i * step
            col = heat_color(day["count"], max_c)
            if day["date"] == busiest["date"]:
                busiest_pos = (x, y)
            if day["date"] == today_date:
                today_pos = (x, y)

            mask_rects.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="3.5" fill="#FFFFFF"/>')

            if STATIC:
                cells_xml.append(
                    f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="3.5" '
                    f'fill="{col}" stroke="{BORDER}" stroke-width="0.6"/>'
                )
            else:
                t_drop = t_col + r_i * 0.055
                p0 = (t_drop / loop_s)
                p1 = min(0.80, p0 + 0.030)
                p2 = min(0.81, p1 + 0.012)
                drop_dy = -(y - (rail_y + 18))
                # Clear cells at 0.84..0.94 with slight swell
                cells_xml.append(
                    f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="3.5" '
                    f'fill="{col}" stroke="{BORDER}" stroke-width="0.6">'
                    f'<animateTransform attributeName="transform" type="translate" '
                    f'values="0 {drop_dy:.1f};0 {drop_dy:.1f};0 3;0 0;0 0;0 0" '
                    f'keyTimes="0;{p0:.4f};{p1:.4f};{p2:.4f};0.88;1" dur="{loop_s}s" repeatCount="indefinite"/>'
                    f'<animate attributeName="opacity" '
                    f'values="0;0;1;1;0;0" '
                    f'keyTimes="0;{p0:.4f};{min(0.83, p0 + 0.012):.4f};0.85;0.94;1" '
                    f'dur="{loop_s}s" repeatCount="indefinite"/>'
                    f"</rect>"
                )

    card.add_def('<mask id="tetrisCellMask">\n' + "\n".join(mask_rects) + "\n</mask>")
    card.add("\n".join(cells_xml))

    # Light sweep masked by cells
    if not STATIC:
        card.add(
            f'<g mask="url(#tetrisCellMask)">'
            f'<rect x="{gx0 - 140}" y="{gy0 - 10}" width="120" height="{7 * step + 20}" fill="url(#tetrisSweep)">'
            f'<animate attributeName="x" values="{gx0 - 140};{gx0 - 140};{gx0 + n_cols * step + 40};{gx0 + n_cols * step + 40}" '
            f'keyTimes="0;0.60;0.82;1" dur="{loop_s}s" repeatCount="indefinite"/>'
            f"</rect></g>"
        )

    # Gantry crane (yellow trolley, cable, claw holding block) synced to columns
    crane_x_start = gx0 + 8
    crane_x_end = gx0 + (n_cols - 1) * step + 8
    crane_anim = "" if STATIC else (
        f'<animateTransform attributeName="transform" type="translate" '
        f'values="{crane_x_start:.1f} 0;{crane_x_start:.1f} 0;{crane_x_end:.1f} 0;{crane_x_end:.1f} 0;{crane_x_start:.1f} 0" '
        f'keyTimes="0;0.025;0.59;0.88;1" dur="{loop_s}s" repeatCount="indefinite"/>'
    )
    crane_static_x = f' transform="translate({crane_x_end:.1f},0)"' if STATIC else ""
    card.add(
        f'<g{crane_static_x}>'
        f"{crane_anim}"
        f'<rect x="-14" y="{rail_y - 7}" width="28" height="12" rx="3" fill="{BUTTER}" stroke="{BG}" stroke-width="1"/>'
        f'<circle cx="-7" cy="{rail_y + 2}" r="2.5" fill="{BG}"/>'
        f'<circle cx="7" cy="{rail_y + 2}" r="2.5" fill="{BG}"/>'
        f'<line x1="0" y1="{rail_y + 5}" x2="0" y2="{rail_y + 22}" stroke="{MUTED}" stroke-width="1.6"/>'
        f'<path d="M-7 {rail_y + 22} L0 {rail_y + 18} L7 {rail_y + 22} M-7 {rail_y + 22} L-5 {rail_y + 29} M7 {rail_y + 22} L5 {rail_y + 29}" '
        f'stroke="{BUTTER}" stroke-width="1.8" stroke-linecap="round" fill="none"/>'
        f'<rect x="-5" y="{rail_y + 23}" width="10" height="10" rx="2" fill="{TANGERINE}"/>'
        f"</g>"
    )

    # Today pulsing highlight ring
    tx, ty = today_pos
    pulse_anim = "" if STATIC else (
        '<animate attributeName="r" values="9;13;9" dur="1.8s" repeatCount="indefinite"/>'
        '<animate attributeName="opacity" values="0.95;0.2;0.95" dur="1.8s" repeatCount="indefinite"/>'
    )
    card.add(
        f'<circle cx="{tx + cell / 2:.1f}" cy="{ty + cell / 2:.1f}" r="10.5" '
        f'stroke="{BUTTER}" stroke-width="1.8" fill="none">{pulse_anim}</circle>'
    )

    # Busiest day tooltip (auto-clamped so it never overflows card edges)
    bx, by = busiest_pos
    tip_txt = f"Peak: {busiest['count']} · {fmt_date_short(busiest['date'])}"
    tip_w = FONTS.measure(tip_txt, "mono", 10.5) + 18
    tip_x = max(24.0, min(1256.0 - tip_w, bx + cell / 2 - tip_w / 2))
    tip_y = gy0 + 7 * step + 10
    card.add(
        f'<line x1="{bx + cell / 2:.1f}" y1="{by + cell + 2:.1f}" '
        f'x2="{bx + cell / 2:.1f}" y2="{tip_y}" stroke="{TANGERINE}" stroke-width="1.2" stroke-dasharray="2 2"/>'
    )
    card.add(
        f'<rect x="{tip_x:.1f}" y="{tip_y:.1f}" width="{tip_w:.1f}" height="24" rx="7" '
        f'fill="{SURFACE}" stroke="{TANGERINE}" stroke-width="1.1"/>'
    )
    card.add(card.mono(tip_x + tip_w / 2, tip_y + 15.5, tip_txt, size=10.5, fill=TEXT, anchor="middle"))

    return card.render()


# ---------------------------------------------------------------------------
# Card 7: Contribution Activity — 60-Day 3D Extruded Ribbon (1280 x 330)
# ---------------------------------------------------------------------------

def build_activity(data: dict[str, Any]) -> str:
    card = Card(1280, 330)
    pts = data["calendar"][-60:]
    n = len(pts)
    max_v = max(1, max(p["count"] for p in pts))

    card.add(card.mono(36, 36, "~/activity", size=11.5, fill=TANGERINE))
    card.add(card.text(36, 64, "Contribution Activity · Last 60 Days", font="b800", size=24, fill=TEXT))
    if data["is_sample_calendar"]:
        sp, _ = card.pill(1134, 24, "SAMPLE DATA", size=10, fg=BUTTER, bg=SURFACE_ALT, stroke=BORDER, height=22)
        card.add(sp)

    # Isometric ribbon coordinates
    x_start = 84.0
    x_end = 1146.0
    y_floor_start = 286.0
    y_floor_end = 262.0
    dx_depth = 44.0
    dy_depth = -22.0
    max_h = 132.0

    # Isometric floor grid
    grid_lines: list[str] = []
    for f_i in range(5):
        t = f_i / 4.0
        gx0 = x_start + t * dx_depth
        gy0 = y_floor_start + t * dy_depth
        gx1 = x_end + t * dx_depth
        gy1 = y_floor_end + t * dy_depth
        grid_lines.append(
            f'<line x1="{gx0:.1f}" y1="{gy0:.1f}" x2="{gx1:.1f}" y2="{gy1:.1f}" '
            f'stroke="{BORDER}" stroke-width="1" stroke-opacity="0.7"/>'
        )
    for c_i in range(0, n, 6):
        u = c_i / max(1, n - 1)
        fx = x_start + u * (x_end - x_start)
        fy = y_floor_start + u * (y_floor_end - y_floor_start)
        grid_lines.append(
            f'<line x1="{fx:.1f}" y1="{fy:.1f}" x2="{fx + dx_depth:.1f}" y2="{fy + dy_depth:.1f}" '
            f'stroke="{BORDER}" stroke-width="1" stroke-opacity="0.55"/>'
        )
    card.add("\n".join(grid_lines))

    # Front face gradient
    card.add_def(
        '<linearGradient id="ribbonFront" x1="0%" y1="0%" x2="0%" y2="100%">'
        f'<stop offset="0%" stop-color="{TANGERINE}" stop-opacity="0.88"/>'
        f'<stop offset="55%" stop-color="{TANGERINE}" stop-opacity="0.28"/>'
        f'<stop offset="100%" stop-color="{BG}" stop-opacity="0.05"/>'
        "</linearGradient>"
    )

    front_pts: list[tuple[float, float]] = []
    back_pts: list[tuple[float, float]] = []
    floor_pts: list[tuple[float, float]] = []
    heights: list[float] = []
    peak_idx = 0

    for i, p in enumerate(pts):
        u = i / max(1, n - 1)
        fx = x_start + u * (x_end - x_start)
        fy_floor = y_floor_start + u * (y_floor_end - y_floor_start)
        h = 6.0 + (p["count"] / max_v) * max_h
        heights.append(h)
        front_pts.append((fx, fy_floor - h))
        back_pts.append((fx + dx_depth, fy_floor + dy_depth - h))
        floor_pts.append((fx, fy_floor))
        if p["count"] >= pts[peak_idx]["count"]:
            peak_idx = i

    # Build ribbon SVG elements inside a group that rises from the floor
    ribbon_parts: list[str] = []

    # Roof quads shaded butter -> tangerine by height
    for i in range(n - 1):
        avg_h = 0.5 * (heights[i] + heights[i + 1])
        ht_t = (avg_h - 6.0) / max_h
        quad_col = mix_hex(BUTTER, TANGERINE, ht_t)
        p0 = front_pts[i]
        p1 = front_pts[i + 1]
        b1 = back_pts[i + 1]
        b0 = back_pts[i]
        ribbon_parts.append(
            f'<polygon points="{p0[0]:.1f},{p0[1]:.1f} {p1[0]:.1f},{p1[1]:.1f} '
            f'{b1[0]:.1f},{b1[1]:.1f} {b0[0]:.1f},{b0[1]:.1f}" '
            f'fill="{quad_col}" stroke="{quad_col}" stroke-width="0.5"/>'
        )

    # Front extruded face
    poly_pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in front_pts) + " " + " ".join(
        f"{x:.1f},{y:.1f}" for x, y in reversed(floor_pts)
    )
    ribbon_parts.append(f'<polygon points="{poly_pts}" fill="url(#ribbonFront)"/>')

    # Crisp ridge path
    ridge_d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in front_pts)
    ribbon_parts.append(f'<path d="{ridge_d}" stroke="{BUTTER}" stroke-width="2.2" fill="none" stroke-linejoin="round"/>')

    # Animated dot riding the ridge via animateMotion
    if not STATIC:
        ribbon_parts.append(
            f'<circle r="6" fill="{BUTTER}" opacity="0.35">'
            f'<animateMotion dur="7s" repeatCount="indefinite" path="{ridge_d}"/>'
            f"</circle>"
            f'<circle r="3.6" fill="{TEXT}" stroke="{TANGERINE}" stroke-width="2">'
            f'<animateMotion dur="7s" repeatCount="indefinite" path="{ridge_d}"/>'
            f"</circle>"
        )

    # Peak tag above highest point (placed outside scaleY ribbon-rise so text never squashes)
    px, py = front_pts[peak_idx]
    peak_txt = f"PEAK · {pts[peak_idx]['count']} ({fmt_date_short(pts[peak_idx]['date'])})"
    pw = FONTS.measure(peak_txt, "mono", 10.5) + 18
    tag_x = max(24.0, min(1240.0 - pw, px - pw / 2))
    tag_y = max(72.0, py - 56.0)

    if not STATIC:
        card.add_style(
            """
@keyframes ribbonRise {
  0%   { transform: scaleY(0.12); opacity: 0.25; }
  100% { transform: scaleY(1); opacity: 1; }
}
@keyframes peakFade {
  0%, 60% { opacity: 0; }
  100%    { opacity: 1; }
}
.ribbon-rise { transform-box: fill-box; transform-origin: center bottom; animation: ribbonRise 1.2s cubic-bezier(.2,.8,.2,1) forwards; }
.peak-tag { animation: peakFade 1.5s ease-out forwards; }
"""
        )
    r_cls = "rm-show" if STATIC else "ribbon-rise rm-show"
    card.add(f'<g class="{r_cls}">\n' + "\n".join(ribbon_parts) + "\n</g>")
    pt_cls = "rm-show" if STATIC else "peak-tag rm-show"
    card.add(
        f'<g class="{pt_cls}">'
        f'<line x1="{px:.1f}" y1="{py - 4:.1f}" x2="{px:.1f}" y2="{tag_y + 24:.1f}" '
        f'stroke="{BUTTER}" stroke-width="1.2" stroke-dasharray="2 2"/>'
        f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4" fill="{TANGERINE}" stroke="{TEXT}" stroke-width="1.5"/>'
        f'<rect x="{tag_x:.1f}" y="{tag_y:.1f}" width="{pw:.1f}" height="24" rx="7" '
        f'fill="{SURFACE}" stroke="{BUTTER}" stroke-width="1"/>'
        + card.mono(tag_x + pw / 2, tag_y + 15.5, peak_txt, size=10.5, fill=TEXT, anchor="middle")
        + "</g>"
    )

    # Bottom axis date labels
    if pts:
        card.add(card.mono(x_start, 305, fmt_date_short(pts[0]["date"]), size=10.5, fill=MUTED))
        card.add(card.mono((x_start + x_end) / 2, 294, fmt_date_short(pts[n // 2]["date"]), size=10.5, fill=MUTED, anchor="middle"))
        card.add(card.mono(x_end, 282, fmt_date_short(pts[-1]["date"]), size=10.5, fill=MUTED, anchor="end"))

    return card.render()


# ---------------------------------------------------------------------------
# Card 8: Trophy Cabinet — 7 Auto-Ranked 3D Metal Trophies (1280 x 320)
# ---------------------------------------------------------------------------

def build_trophies(data: dict[str, Any]) -> str:
    card = Card(1280, 320)
    card.add(card.mono(36, 36, "~/trophies", size=11.5, fill=BUTTER))
    card.add(card.text(36, 64, "Trophy Cabinet", font="b800", size=24, fill=TEXT))
    if data["is_sample_github"]:
        sp, _ = card.pill(1134, 24, "SAMPLE DATA", size=10, fg=BUTTER, bg=SURFACE_ALT, stroke=BORDER, height=22)
        card.add(sp)

    # 7 auto-ranked categories
    specs = [
        ("Commits", data["commits"], 250, 750, 1000, fmt_num(data["commits"])),
        ("Stars", data["stars"], 15, 75, 100, fmt_num(data["stars"])),
        ("PRs", data["prs"], 20, 60, 100, fmt_num(data["prs"])),
        ("Repos", data["repos"], 10, 25, 35, fmt_num(data["repos"])),
        ("Followers", data["followers"], 15, 50, 100, fmt_num(data["followers"])),
        ("Issues", data["issues"], 10, 35, 50, fmt_num(data["issues"])),
        ("Years", data["account_years"], 3, 5, 8, f"{data['account_years']}y"),
    ]

    tier_styles = {
        "GOLD": {
            "stops": ["#9E6B0B", "#FFD45C", "#FFF6CC", "#E8AA2C", "#7A4F06"],
            "accent": BUTTER,
            "code": "G",
            "engraved": "#3D2602",
        },
        "SILVER": {
            "stops": ["#5E646E", "#D2D7E0", "#FFFFFF", "#9CA3AF", "#4B5058"],
            "accent": TEXT,
            "code": "S",
            "engraved": "#1F2227",
        },
        "BRONZE": {
            "stops": ["#6D3D22", "#E69564", "#FFD5BA", "#B56439", "#522A14"],
            "accent": TANGERINE,
            "code": "B",
            "engraved": "#311608",
        },
    }

    # Define spotlight + cylindrical turntable gradients for each tier
    card.add_def(
        '<linearGradient id="spotBeam" x1="0%" y1="0%" x2="0%" y2="100%">'
        '<stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.13"/>'
        '<stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>'
        "</linearGradient>"
    )
    for t_name, st in tier_styles.items():
        cols = st["stops"]
        anim = "" if STATIC else (
            '<animateTransform attributeName="gradientTransform" type="translate" '
            'values="-0.6 0;0.6 0;-0.6 0" dur="5.5s" repeatCount="indefinite"/>'
        )
        card.add_def(
            f'<linearGradient id="cyl{t_name}" x1="-40%" y1="0%" x2="140%" y2="0%">'
            f'<stop offset="0%" stop-color="{cols[0]}"/>'
            f'<stop offset="28%" stop-color="{cols[1]}"/>'
            f'<stop offset="48%" stop-color="{cols[2]}"/>'
            f'<stop offset="70%" stop-color="{cols[3]}"/>'
            f'<stop offset="100%" stop-color="{cols[4]}"/>'
            f"{anim}"
            f"</linearGradient>"
        )

    if not STATIC:
        card.add_style(
            """
@keyframes trophyFloat {
  0%, 100% { transform: translateY(0px); }
  50%      { transform: translateY(-6px); }
}
.trophy-float { animation: trophyFloat 3.6s ease-in-out infinite; }
"""
        )

    col_w = 164.0
    gap = 12.0
    start_x = 30.0
    for idx, (label, val, s_th, g_th, max_th, disp_val) in enumerate(specs):
        if val >= g_th:
            tier = "GOLD"
        elif val >= s_th:
            tier = "SILVER"
        else:
            tier = "BRONZE"
        st = tier_styles[tier]
        cx = start_x + idx * (col_w + gap) + col_w / 2.0
        bx = start_x + idx * (col_w + gap)

        # Panel + spotlight cone
        card.add(
            f'<rect x="{bx:.1f}" y="86" width="{col_w}" height="210" rx="14" '
            f'fill="{SURFACE}" stroke="{BORDER}" stroke-width="1"/>'
        )
        card.add(
            f'<polygon points="{cx - 24:.1f},86 {cx + 24:.1f},86 {cx + 58:.1f},230 {cx - 58:.1f},230" '
            f'fill="url(#spotBeam)"/>'
        )

        # 3D Pedestal
        ped_y = 212.0
        card.add(
            f'<path d="M {cx - 34:.1f} {ped_y} L {cx - 34:.1f} {ped_y + 14} '
            f'A 34 9 0 0 0 {cx + 34:.1f} {ped_y + 14} L {cx + 34:.1f} {ped_y} Z" '
            f'fill="{SURFACE_ALT}" stroke="{BORDER}" stroke-width="1"/>'
        )
        card.add(
            f'<ellipse cx="{cx:.1f}" cy="{ped_y:.1f}" rx="34" ry="9" '
            f'fill="#252830" stroke="{st["accent"]}" stroke-opacity="0.55" stroke-width="1.2"/>'
        )

        # Floating 3D metal trophy cup
        delay = f"{idx * 0.25:.2f}s"
        float_cls = "rm-show" if STATIC else "trophy-float rm-show"
        ty = 148.0
        card.add(
            f'<g class="{float_cls}" style="animation-delay:{delay}">'
            # Handles
            f'<path d="M {cx - 21:.1f} {ty - 18:.1f} C {cx - 35:.1f} {ty - 18:.1f} {cx - 34:.1f} {ty + 4:.1f} {cx - 17:.1f} {ty + 4:.1f}" '
            f'stroke="url(#cyl{tier})" stroke-width="4" fill="none" stroke-linecap="round"/>'
            f'<path d="M {cx + 21:.1f} {ty - 18:.1f} C {cx + 35:.1f} {ty - 18:.1f} {cx + 34:.1f} {ty + 4:.1f} {cx + 17:.1f} {ty + 4:.1f}" '
            f'stroke="url(#cyl{tier})" stroke-width="4" fill="none" stroke-linecap="round"/>'
            # Cup body
            f'<path d="M {cx - 22:.1f} {ty - 24:.1f} L {cx + 22:.1f} {ty - 24:.1f} '
            f'C {cx + 22:.1f} {ty + 6:.1f} {cx + 12:.1f} {ty + 18:.1f} {cx + 5:.1f} {ty + 22:.1f} '
            f'L {cx + 5:.1f} {ty + 34:.1f} L {cx + 16:.1f} {ty + 42:.1f} L {cx - 16:.1f} {ty + 42:.1f} '
            f'L {cx - 5:.1f} {ty + 34:.1f} L {cx - 5:.1f} {ty + 22:.1f} '
            f'C {cx - 12:.1f} {ty + 18:.1f} {cx - 22:.1f} {ty + 6:.1f} {cx - 22:.1f} {ty - 24:.1f} Z" '
            f'fill="url(#cyl{tier})"/>'
            # Top rim ellipse
            f'<ellipse cx="{cx:.1f}" cy="{ty - 24:.1f}" rx="22" ry="5" fill="{st["stops"][2]}" stroke="{st["stops"][0]}" stroke-width="1"/>'
            # Engraved rank letter
            + card.text(cx, ty + 3, st["code"], font="b800", size=18, fill=st["engraved"], anchor="middle")
            + "</g>"
        )

        # Title, value, tier & progress bar
        card.add(card.text(cx, 248, label, font="b700", size=13, fill=TEXT, anchor="middle"))
        card.add(card.mono(cx, 265, f"{disp_val} · {tier}", size=10.5, fill=st["accent"], anchor="middle"))
        pb_w = 120.0
        pct = min(1.0, max(0.08, val / max(1, max_th)))
        card.add(f'<rect x="{cx - pb_w / 2:.1f}" y="276" width="{pb_w}" height="6" rx="3" fill="{SURFACE_ALT}"/>')
        card.add(f'<rect x="{cx - pb_w / 2:.1f}" y="276" width="{pb_w * pct:.1f}" height="6" rx="3" fill="{st["accent"]}"/>')

    return card.render()


# ---------------------------------------------------------------------------
# Card 9: GitHub Achievements — Hexagon Badges (1280 x 285)
# ---------------------------------------------------------------------------

def _hex_points(cx: float, cy: float, r: float) -> str:
    pts = []
    for i in range(6):
        ang = math.radians(60 * i - 90)
        pts.append(f"{cx + r * math.cos(ang):.2f},{cy + r * math.sin(ang):.2f}")
    return " ".join(pts)


def _achievement_glyph(slug: str, cx: float, cy: float, color: str) -> str:
    if "shark" in slug:
        # Shark fin emerging from wave
        return (
            f'<g transform="translate({cx},{cy})">'
            f'<path d="M-18 10 C-6 -6 4 -18 12 -20 C9 -6 11 4 16 10 Z" fill="{color}"/>'
            f'<path d="M-20 14 Q-10 9 0 14 T20 14" stroke="{TEXT}" stroke-width="2.5" stroke-linecap="round" fill="none"/>'
            f"</g>"
        )
    if "quickdraw" in slug:
        # Lightning bolt
        return (
            f'<g transform="translate({cx},{cy})">'
            f'<path d="M4 -20 L-12 2 H-1 L-5 20 L13 -3 H2 Z" fill="{color}"/>'
            f"</g>"
        )
    if "yolo" in slug:
        # Flame / rocket spark
        return (
            f'<g transform="translate({cx},{cy})">'
            f'<path d="M0 -20 C11 -9 14 2 8 12 C4 18 -4 18 -8 12 C-14 2 -11 -9 0 -20 Z" fill="{color}"/>'
            f'<circle cx="0" cy="4" r="5" fill="{BG}"/>'
            f"</g>"
        )
    if "star" in slug:
        # Crisp 5-point star
        return (
            f'<g transform="translate({cx},{cy})">'
            f'<path d="M0 -20 L5.8 -6.5 L20 -5.2 L9 4.5 L12.4 18.5 L0 11 L-12.4 18.5 L-9 4.5 L-20 -5.2 L-5.8 -6.5 Z" fill="{color}"/>'
            f"</g>"
        )
    if "pair" in slug:
        # Twin linked nodes
        return (
            f'<g transform="translate({cx},{cy})">'
            f'<line x1="-10" y1="0" x2="10" y2="0" stroke="{TEXT}" stroke-width="3"/>'
            f'<circle cx="-11" cy="0" r="8" fill="{color}"/>'
            f'<circle cx="11" cy="0" r="8" fill="{BUTTER}"/>'
            f"</g>"
        )
    # Galaxy Brain / default neural starburst
    return (
        f'<g transform="translate({cx},{cy})">'
        f'<circle cx="0" cy="0" r="9" fill="{color}"/>'
        f'<path d="M0 -20 V-12 M0 12 V20 M-20 0 H-12 M12 0 H20 M-14 -14 L-8 -8 M8 8 L14 14 M14 -14 L8 -8 M-8 8 L-14 14" '
        f'stroke="{color}" stroke-width="2.8" stroke-linecap="round"/>'
        f"</g>"
    )


def build_achievements(data: dict[str, Any]) -> str:
    card = Card(1280, 285)
    card.add(card.mono(36, 36, "~/achievements", size=11.5, fill=BLUSH))
    card.add(card.text(36, 64, "GitHub Achievements", font="b800", size=24, fill=TEXT))
    if data["is_sample_achievements"]:
        sp, _ = card.pill(1134, 24, "SAMPLE DATA", size=10, fg=BUTTER, bg=SURFACE_ALT, stroke=BORDER, height=22)
        card.add(sp)

    badges = data["achievements"][:6]
    if not STATIC:
        card.add_style(
            """
@keyframes hexFlip {
  0%, 72%  { transform: scaleX(1) rotate(0deg); }
  82%      { transform: scaleX(0.12) rotate(6deg); }
  92%, 100% { transform: scaleX(1) rotate(0deg); }
}
.hex-badge { transform-box: fill-box; transform-origin: center; animation: hexFlip 7.5s ease-in-out infinite; }
"""
        )

    slot_w = 186.0
    gap = 18.0
    start_x = 36.0
    for idx, b in enumerate(badges):
        cx = start_x + idx * (slot_w + gap) + slot_w / 2.0
        cy = 158.0
        col = b["color"]
        delay = f"{idx * 0.65:.2f}s"
        cls = "rm-show" if STATIC else "hex-badge rm-show"

        card.add(
            f'<rect x="{start_x + idx * (slot_w + gap):.1f}" y="86" width="{slot_w}" height="174" rx="14" '
            f'fill="{SURFACE}" stroke="{BORDER}" stroke-width="1"/>'
        )
        card.add(
            f'<g class="{cls}" style="animation-delay:{delay}">'
            f'<polygon points="{_hex_points(cx, cy, 52)}" fill="{SURFACE_ALT}" stroke="{col}" stroke-width="2.5"/>'
            f'<polygon points="{_hex_points(cx, cy, 44)}" fill="none" stroke="{BORDER}" stroke-width="1"/>'
            + _achievement_glyph(b["slug"], cx, cy - 2, col)
            + "</g>"
        )
        # Tier chip (x2 / x3)
        tier = b["tier"]
        tw = FONTS.measure(tier, "mono", 10.5) + 14
        card.add(
            f'<rect x="{cx + 24:.1f}" y="{cy + 26:.1f}" width="{tw:.1f}" height="20" rx="10" '
            f'fill="{col}" stroke="{BG}" stroke-width="2"/>'
        )
        card.add(card.mono(cx + 24 + tw / 2, cy + 39.5, tier, size=10.5, fill=BG, anchor="middle"))

        # Badge title
        card.add(card.text(cx, 236, b["name"], font="b700", size=13, fill=TEXT, anchor="middle"))

    return card.render()


# ---------------------------------------------------------------------------
# Card 10: Competitive Programming — 4 Solid-Color Cards (1280 x 275)
# ---------------------------------------------------------------------------

def build_competitive() -> str:
    card = Card(1280, 275)
    card.add(card.mono(36, 36, "~/competitive", size=11.5, fill=SAGE))
    card.add(card.text(36, 64, "Competitive Programming", font="b800", size=24, fill=TEXT))

    card.add_def(
        '<linearGradient id="shineSweep" x1="0%" y1="0%" x2="100%" y2="100%">'
        '<stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>'
        '<stop offset="45%" stop-color="#FFFFFF" stop-opacity="0"/>'
        '<stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.34"/>'
        '<stop offset="55%" stop-color="#FFFFFF" stop-opacity="0"/>'
        '<stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>'
        "</linearGradient>"
    )
    if not STATIC:
        card.add_style(
            """
@keyframes cpFloat {
  0%, 100% { transform: translateY(0px); }
  50%      { transform: translateY(-5px); }
}
@keyframes cpShine {
  0%   { transform: translateX(-280px); }
  35%, 100% { transform: translateX(340px); }
}
.cp-card { animation: cpFloat 4.4s ease-in-out infinite; }
.cp-shine { animation: cpShine 5.5s ease-in-out infinite; }
"""
        )

    cw = 288.0
    ch = 162.0
    gap = 18.0
    x0 = 36.0
    y0 = 88.0

    for idx, cp in enumerate(COMPETITIVE_PLATFORMS):
        x = x0 + idx * (cw + gap)
        col = cp["color"]
        clip_id = f"cpClip{idx}"
        card.add_def(f'<clipPath id="{clip_id}"><rect x="0" y="0" width="{cw}" height="{ch}" rx="15"/></clipPath>')
        cls = "rm-show" if STATIC else "cp-card rm-show"
        delay = f"{idx * 0.35:.2f}s"

        shine_xml = "" if STATIC else (
            f'<rect x="-90" y="-20" width="120" height="{ch + 40}" fill="url(#shineSweep)" '
            f'class="cp-shine" style="animation-delay:{delay}"/>'
        )
        sample_chip = ""
        if cp["sample"]:
            sw = FONTS.measure("SAMPLE", "mono", 9.5) + 12
            sample_chip = (
                f'<rect x="{cw - sw - 14:.1f}" y="14" width="{sw:.1f}" height="18" rx="9" fill="#0F1012" fill-opacity="0.16"/>'
                + card.mono(cw - 14 - sw / 2, 26.5, "SAMPLE", size=9.5, fill=BG, anchor="middle")
            )

        card.add(
            f'<g transform="translate({x:.1f},{y0:.1f})">'
            f'<g class="{cls}" style="animation-delay:{delay}">'
            f'<g clip-path="url(#{clip_id})">'
            f'<rect x="0" y="0" width="{cw}" height="{ch}" rx="15" fill="{col}"/>'
            # Big faded logo watermark
            + card.icon(cp["slug"], cw - 112, 34, 126, color=BG, opacity=0.11)
            + shine_xml
            + card.mono(18, 28, cp["handle"], size=11, fill=BG)
            + sample_chip
            + card.text(18, 60, cp["name"], font="b800", size=22, fill=BG)
            + card.text(18, 96, cp["metric"], font="b800", size=28, fill=BG)
            + card.mono(18, 120, cp["sub"], size=11, fill=BG)
            # Dark-track progress bar
            + f'<rect x="18" y="136" width="{cw - 36}" height="8" rx="4" fill="#0F1012" fill-opacity="0.20"/>'
            + f'<rect x="18" y="136" width="{(cw - 36) * cp["pct"]:.1f}" height="8" rx="4" fill="{BG}"/>'
            + "</g></g></g>"
        )

    return card.render()


# ---------------------------------------------------------------------------
# Card 11: 4 Pinned-Repo Style Project Cards (630 x 235 each)
# ---------------------------------------------------------------------------

def build_project_card(proj: dict[str, Any]) -> str:
    card = Card(630, 235, bg=proj["color"], border=proj["color"])

    # Repo icon + title + Public chip
    card.add(
        f'<g transform="translate(26, 26)">'
        f'<path d="M2 2.5A2.5 2.5 0 0 1 4.5 0h8.75a.75.75 0 0 1 .75.75v12.5a.75.75 0 0 1-.75.75h-2.5a.75.75 0 0 1 0-1.5h1.75v-2h-8a1 1 0 0 0-.714 1.7.75.75 0 1 1-1.072 1.05A2.495 2.495 0 0 1 2 11.5v-9zm10.5-1h-8a1 1 0 0 0-1 1v6.708A2.486 2.486 0 0 1 4.5 9h8V1.5z" fill="{BG}"/>'
        f"</g>"
    )
    title_x = 50.0
    title_size = 21.0
    # Ensure long repo names never collide with Public chip
    while FONTS.measure(proj["name"], "b800", title_size) > 420 and title_size > 16:
        title_size -= 1.0
    card.add(card.text(title_x, 40, proj["name"], font="b800", size=title_size, fill=BG))

    pub_w = FONTS.measure(proj["visibility"], "mono", 10.5) + 18
    card.add(
        f'<rect x="{604 - pub_w:.1f}" y="22" width="{pub_w:.1f}" height="22" rx="11" '
        f'fill="#0F1012" fill-opacity="0.14" stroke="#0F1012" stroke-opacity="0.35" stroke-width="1"/>'
    )
    card.add(card.mono(604 - pub_w / 2, 36.5, proj["visibility"], size=10.5, fill=BG, anchor="middle"))

    # Two-line wrapped description measured via hmtx
    lines = FONTS.wrap(proj["desc"], "b500", 14.5, 578.0)[:2]
    desc_y = 82.0
    for ln in lines:
        card.add(card.text(26, desc_y, ln, font="b500", size=14.5, fill=BG))
        desc_y += 23.0

    # Bottom bar: language pill + tech-logo chips
    chip_y = 178.0
    lang_lbl = proj["lang"]
    lw = FONTS.measure(lang_lbl, "mono", 11) + 28
    card.add(f'<rect x="26" y="{chip_y}" width="{lw:.1f}" height="28" rx="14" fill="{BG}"/>')
    card.add(f'<circle cx="40" cy="{chip_y + 14}" r="4" fill="{proj["color"]}"/>')
    card.add(card.mono(50, chip_y + 18, lang_lbl, size=11, fill=TEXT))

    cx = 26.0 + lw + 10.0
    for slug in proj["tech"]:
        ic = ICONS.get(slug)
        if not ic:
            continue
        short_name = ic["title"].replace("Adobe ", "").replace("JSON Web Tokens", "JWT").replace("OpenAPI Initiative", "REST API")
        cw = FONTS.measure(short_name, "mono", 10.5) + 34
        if cx + cw > 604:
            break
        ic_col = ic["hex"]
        if slug in ("express", "github", "json", "jsonwebtokens", "razorpay", "nextdotjs", "openjdk"):
            ic_col = TEXT if slug != "razorpay" else "#8FB8FF"
        card.add(
            f'<rect x="{cx:.1f}" y="{chip_y}" width="{cw:.1f}" height="28" rx="14" '
            f'fill="#0F1012" fill-opacity="0.86"/>'
        )
        card.add(card.icon(slug, cx + 9, chip_y + 6.5, 15, color=ic_col))
        card.add(card.mono(cx + 28, chip_y + 17.5, short_name, size=10.5, fill=TEXT))
        cx += cw + 8.0

    return card.render()


def build_more_projects() -> str:
    card = Card(1280, 340)
    card.add(card.mono(36, 36, "~/repositories", size=11.5, fill=TANGERINE))
    card.add(card.text(36, 64, "More GitHub Repositories & Enterprise Builds", font="b800", size=24, fill=TEXT))
    cnt_xml, _ = card.pill(1106, 34, "20 PUBLIC REPOS", size=10.5, fg=SAGE, bg=SURFACE, stroke=BORDER, height=24, dot=SAGE)
    card.add(cnt_xml)

    # Top row: 3 Enterprise & Flagship MERN Projects
    ew_w = 392.0
    ew_gap = 16.0
    for idx, (title, stack, desc, col) in enumerate(ENTERPRISE_WORK):
        bx = 36.0 + idx * (ew_w + ew_gap)
        by = 86.0
        card.add(f'<rect x="{bx}" y="{by}" width="{ew_w}" height="96" rx="13" fill="{SURFACE}" stroke="{BORDER}" stroke-width="1"/>')
        card.add(f'<rect x="{bx}" y="{by + 16}" width="3.5" height="64" rx="1.75" fill="{col}"/>')
        card.add(card.text(bx + 16, by + 28, title, font="b700", size=15.5, fill=TEXT))
        card.add(card.mono(bx + 16, by + 46, stack, size=10.5, fill=col))
        lines = FONTS.wrap(desc, "b500", 12.5, ew_w - 30)[:2]
        dy = by + 66.0
        for ln in lines:
            card.add(card.text(bx + 16, dy, ln, font="b500", size=12.5, fill=MUTED))
            dy += 17.0

    # Bottom 2x4 grid: 8 More Real GitHub Repositories
    rw = 290.0
    rgap = 16.0
    for idx, (rname, rlang, rdesc, col) in enumerate(MORE_REPOS):
        col_i = idx % 4
        row_i = idx // 4
        rx = 36.0 + col_i * (rw + rgap)
        ry = 198.0 + row_i * 62.0
        card.add(f'<rect x="{rx}" y="{ry}" width="{rw}" height="52" rx="11" fill="{SURFACE}" stroke="{BORDER}" stroke-width="1"/>')
        card.add(f'<circle cx="{rx + 16}" cy="{ry + 18}" r="4" fill="{col}"/>')
        name_lbl = rname if FONTS.measure(rname, "b700", 13) <= 170 else rname[:17] + "..."
        card.add(card.text(rx + 28, ry + 22, name_lbl, font="b700", size=13, fill=TEXT))
        card.add(card.mono(rx + rw - 12, ry + 21, rlang, size=10, fill=col, anchor="end"))
        card.add(card.mono(rx + 28, ry + 40, rdesc, size=10.5, fill=MUTED))

    return card.render()


def build_connect() -> str:
    card = Card(1280, 355)
    card.add_def(
        '<pattern id="connDots" width="22" height="22" patternUnits="userSpaceOnUse">'
        f'<circle cx="2" cy="2" r="1" fill="{BORDER}" opacity="0.65"/>'
        "</pattern>"
    )
    card.add('<rect x="1" y="1" width="1278" height="353" fill="url(#connDots)" opacity="0.45"/>')

def build_connect() -> str:
    card = Card(1280, 355)
    card.add_def(
        '<pattern id="connDots" width="22" height="22" patternUnits="userSpaceOnUse">'
        f'<circle cx="2" cy="2" r="1" fill="{BORDER}" opacity="0.65"/>'
        "</pattern>"
    )
    card.add_def(
        '<radialGradient id="itachiEyeGlow" cx="50%" cy="50%" r="50%">'
        '<stop offset="0%" stop-color="#FF3B47" stop-opacity="0.95"/>'
        '<stop offset="45%" stop-color="#E2383F" stop-opacity="0.45"/>'
        '<stop offset="100%" stop-color="#E2383F" stop-opacity="0"/>'
        "</radialGradient>"
    )
    card.add_def(
        '<radialGradient id="itachiLantern" cx="50%" cy="50%" r="50%">'
        f'<stop offset="0%" stop-color="{BUTTER}" stop-opacity="0.48"/>'
        f'<stop offset="50%" stop-color="{TANGERINE}" stop-opacity="0.18"/>'
        f'<stop offset="100%" stop-color="{TANGERINE}" stop-opacity="0"/>'
        "</radialGradient>"
    )
    card.add_def(
        '<linearGradient id="itachiBeam" x1="0%" y1="0%" x2="100%" y2="0%">'
        '<stop offset="0%" stop-color="#E2383F"/>'
        f'<stop offset="55%" stop-color="{TANGERINE}"/>'
        f'<stop offset="100%" stop-color="{BUTTER}"/>'
        "</linearGradient>"
    )
    card.add_def(
        '<linearGradient id="itachiScrim" x1="0%" y1="0%" x2="0%" y2="100%">'
        '<stop offset="0%" stop-color="#0F1012" stop-opacity="0.45"/>'
        '<stop offset="18%" stop-color="#0F1012" stop-opacity="0"/>'
        '<stop offset="82%" stop-color="#0F1012" stop-opacity="0"/>'
        '<stop offset="100%" stop-color="#0F1012" stop-opacity="0.78"/>'
        "</linearGradient>"
    )
    card.add('<rect x="1" y="1" width="1278" height="353" fill="url(#connDots)" opacity="0.45"/>')

    if not STATIC:
        card.add_style(
            """
@keyframes itachiBreath {
  0%, 100% { transform: scale(1) translate(0px, 0px); }
  50%      { transform: scale(1.032) translate(-10px, -6px); }
}
@keyframes itachiSkillBob {
  0%, 100% { transform: translateY(0px); opacity: 0.86; }
  50%      { transform: translateY(-5px); opacity: 1; }
}
@keyframes itachiSkillPulse {
  0%, 70%, 100% { stroke-opacity: 0.42; }
  85%           { stroke-opacity: 1; }
}
.itachi-cam { transform-origin: 330px 160px; animation: itachiBreath 7s ease-in-out infinite; }
.itachi-skill-bob { animation: itachiSkillBob 3.6s ease-in-out infinite; }
.itachi-skill-ring { animation: itachiSkillPulse 4.8s ease-in-out infinite; }
@media (prefers-reduced-motion: reduce) {
  .itachi-cam, .itachi-skill-bob, .itachi-skill-ring { animation: none !important; }
}
"""
        )

    # Left: Iconic animated Itachi "video" scene (660x380 viewBox mapped to 532x307)
    card.add_def('<clipPath id="itachiClip"><rect x="30" y="24" width="532" height="307" rx="16"/></clipPath>')
    itachi_path = ASSETS_DIR / "itachi-throne.jpg"
    if itachi_path.exists():
        i_b64 = base64.b64encode(itachi_path.read_bytes()).decode("ascii")
        i_uri = f"data:image/jpeg;base64,{i_b64}"

        inner: list[str] = []
        cam_cls = "" if STATIC else ' class="itachi-cam"'

        # 1. Base artwork + rotating Sharingan moon ring + glowing eyes + lantern flicker
        inner.append(f'<g{cam_cls}>')
        inner.append(f'<image href="{i_uri}" x="0" y="0" width="660" height="380" preserveAspectRatio="xMidYMid slice"/>')

        # Rotating Sharingan tomoe overlay on the crimson moon (center 330, 86)
        moon_rot = (
            ""
            if STATIC
            else '<animateTransform attributeName="transform" type="rotate" from="0 330 86" to="360 330 86" dur="16s" repeatCount="indefinite"/>'
        )
        inner.append(
            f'<g opacity="0.28">'
            f'<circle cx="330" cy="86" r="96" fill="none" stroke="#FF2A38" stroke-width="1.4" stroke-dasharray="14 8 4 8"/>'
            f'<circle cx="330" cy="86" r="68" fill="none" stroke="#FF2A38" stroke-width="1.1" stroke-dasharray="8 12"/>'
            f'<circle cx="330" cy="22" r="5" fill="#FF2A38"/>'
            f'<circle cx="275" cy="118" r="5" fill="#FF2A38"/>'
            f'<circle cx="385" cy="118" r="5" fill="#FF2A38"/>'
            f'{moon_rot}</g>'
        )

        # Glowing Sharingan eyes (324, 86) & (343, 84) + expanding Tsukuyomi pulse ring
        eye_anim = (
            ""
            if STATIC
            else '<animate attributeName="opacity" values="0.35;1;0.45;0.95;0.35" keyTimes="0;0.2;0.45;0.7;1" dur="4.5s" repeatCount="indefinite"/>'
        )
        inner.append(
            f'<g opacity="0.75">{eye_anim}'
            '<circle cx="324" cy="86" r="6" fill="url(#itachiEyeGlow)"/>'
            '<circle cx="343" cy="84" r="6" fill="url(#itachiEyeGlow)"/>'
            '<circle cx="324" cy="86" r="1.8" fill="#FF4D58"/>'
            '<circle cx="343" cy="84" r="1.8" fill="#FF4D58"/>'
            '</g>'
        )
        if not STATIC:
            inner.append(
                '<circle cx="334" cy="85" r="12" fill="none" stroke="#FF3B47" stroke-width="1.6" opacity="0">'
                '<animate attributeName="r" values="10;155" dur="4.5s" repeatCount="indefinite"/>'
                '<animate attributeName="opacity" values="0;0.65;0" keyTimes="0;0.18;1" dur="4.5s" repeatCount="indefinite"/>'
                '</circle>'
            )

        # Lantern flicker glow at (227, 326)
        l_anim = "" if STATIC else '<animate attributeName="r" values="36;48;39;46;36" dur="2.6s" repeatCount="indefinite"/>'
        inner.append(f'<circle cx="227" cy="326" r="42" fill="url(#itachiLantern)">{l_anim}</circle>')

        # Energy streams flowing from Itachi's hands (320,114 & 368,224) outward to skills
        flow_paths = [
            ("M 320,114 Q 235,88 158,110", "#E2383F", "0s"),
            ("M 320,122 Q 210,165 88,162", TANGERINE, "0.6s"),
            ("M 320,128 Q 200,228 88,246", BUTTER, "1.2s"),
            ("M 368,224 Q 445,175 502,110", BUTTER, "0.3s"),
            ("M 368,224 Q 475,200 572,162", "#E2383F", "0.9s"),
            ("M 368,224 Q 475,252 572,246", TANGERINE, "1.5s"),
        ]
        for idx_p, (d_str, p_col, p_delay) in enumerate(flow_paths):
            dash_anim = (
                ""
                if STATIC
                else f'<animate attributeName="stroke-dashoffset" from="60" to="0" dur="2.2s" begin="{p_delay}" repeatCount="indefinite"/>'
            )
            inner.append(
                f'<path id="itPath{idx_p}" d="{d_str}" fill="none" stroke="{p_col}" '
                f'stroke-width="1.6" stroke-opacity="0.48" stroke-dasharray="6 9">{dash_anim}</path>'
            )
            if not STATIC:
                inner.append(
                    f'<circle r="3.2" fill="{p_col}" opacity="0.9">'
                    f'<animateMotion dur="2.2s" begin="{p_delay}" repeatCount="indefinite" path="{d_str}"/>'
                    '</circle>'
                )

        inner.append("</g>")

        # 2. Flying Karasu (crow silhouettes) across the crimson moon
        if not STATIC:
            crow_specs = [
                ("M 260,115 Q 335,45 430,85", "4.8s", "0s", "0.95"),
                ("M 420,120 Q 340,62 230,92", "5.4s", "1.1s", "0.85"),
                ("M 290,140 Q 360,70 465,130", "4.2s", "2.3s", "0.75"),
                ("M 390,95 Q 315,28 210,75", "5.8s", "0.5s", "0.70"),
            ]
            for c_path, c_dur, c_beg, c_sc in crow_specs:
                inner.append(
                    f'<g transform="scale({c_sc})">'
                    '<path d="M-10,2 Q-4,-6 0,-1 Q4,-6 10,2 Q4,0 0,3 Q-4,0 -10,2 Z" fill="#0B0C0E" opacity="0.88">'
                    '<animateTransform attributeName="transform" type="scale" values="1 1;1 0.35;1 1" dur="0.38s" repeatCount="indefinite"/>'
                    '</path>'
                    f'<animateMotion dur="{c_dur}" begin="{c_beg}" repeatCount="indefinite" rotate="auto" path="{c_path}"/>'
                    '</g>'
                )

        # 3. Floating skill chips on left & right flanks (showing hands to skills!)
        side_skills = [
            (46, 54, "typescript", "TS", BUTTER, "0s"),
            (46, 138, "tailwindcss", "Tailwind", TANGERINE, "0.6s"),
            (46, 222, "nodedotjs", "Node.js", SAGE, "1.2s"),
            (544, 54, "python", "Python", BUTTER, "0.3s"),
            (544, 138, "docker", "Docker", TANGERINE, "0.9s"),
            (544, 222, "graphql", "GraphQL", BLUSH, "1.5s"),
        ]
        for sx, sy, s_slug, s_lbl, s_col, s_delay in side_skills:
            bob_cls = "" if STATIC else ' class="itachi-skill-bob"'
            ring_cls = "" if STATIC else ' class="itachi-skill-ring"'
            ic_col = ICONS[s_slug]["hex"]
            inner.append(f'<g{bob_cls} style="animation-delay:{s_delay}">')
            inner.append(
                f'<rect x="{sx}" y="{sy}" width="70" height="44" rx="10" fill="#121418" fill-opacity="0.88" '
                f'stroke="{s_col}" stroke-width="1.2" stroke-opacity="0.45"{ring_cls} style="animation-delay:{s_delay}"/>'
            )
            inner.append(card.icon(s_slug, sx + 26, sy + 7, 18, color=ic_col))
            inner.append(card.mono(sx + 35, sy + 37, s_lbl, size=9, fill=TEXT, anchor="middle"))
            inner.append("</g>")

        # 4. Rising crimson/amber embers
        if not STATIC:
            ember_pts = [
                (110, 340, 2.0, TANGERINE, "3.2s", "0.0s"),
                (165, 360, 1.6, "#E2383F", "3.8s", "0.7s"),
                (275, 355, 2.2, BUTTER, "2.9s", "1.4s"),
                (395, 350, 1.8, "#E2383F", "3.5s", "0.3s"),
                (470, 345, 2.0, TANGERINE, "3.1s", "1.9s"),
                (555, 358, 1.5, BUTTER, "3.6s", "1.1s"),
            ]
            for ex, ey, er, ecol, edur, ebeg in ember_pts:
                inner.append(
                    f'<circle cx="{ex}" cy="{ey}" r="{er}" fill="{ecol}" opacity="0">'
                    f'<animateTransform attributeName="transform" type="translate" from="0 0" to="14 -160" dur="{edur}" begin="{ebeg}" repeatCount="indefinite"/>'
                    f'<animate attributeName="opacity" values="0;0.9;0.75;0" keyTimes="0;0.2;0.75;1" dur="{edur}" begin="{ebeg}" repeatCount="indefinite"/>'
                    '</circle>'
                )

        # 5. Subtle top/bottom gradient scrim + Video Player HUD overlay
        inner.append('<rect x="0" y="0" width="660" height="380" fill="url(#itachiScrim)"/>')

        # Corner viewfinder brackets
        for b_path in [
            "M18,32 L18,16 L34,16",
            "M642,32 L642,16 L626,16",
            "M18,348 L18,364 L34,364",
            "M642,348 L642,364 L626,364",
        ]:
            inner.append(f'<path d="{b_path}" fill="none" stroke="#E2383F" stroke-width="2" stroke-opacity="0.82"/>')

        # REC badge + timeline bar
        rec_anim = "" if STATIC else '<animate attributeName="opacity" values="1;0.25;1" dur="1.4s" repeatCount="indefinite"/>'
        inner.append(f'<circle cx="34" cy="27" r="4" fill="#FF3B47">{rec_anim}</circle>')
        inner.append(card.mono(45, 31, "REC · TSUKUYOMI.MP4", size=10.5, fill=TEXT, letter_spacing=0.9))
        inner.append(card.mono(628, 31, "60FPS · GENJUTSU", size=10, fill=MUTED, anchor="end", letter_spacing=0.8))

        inner.append(card.mono(28, 350, "SHINOBI.VID", size=9.5, fill=MUTED, letter_spacing=0.8))
        inner.append(card.mono(632, 350, "HANDS → SKILLS", size=9.5, fill=BUTTER, anchor="end", letter_spacing=0.8))
        inner.append('<rect x="28" y="357" width="604" height="3.2" rx="1.6" fill="#26292E"/>')
        bar_anim = "" if STATIC else '<animate attributeName="width" values="0;604" dur="6s" repeatCount="indefinite"/>'
        inner.append(f'<rect x="28" y="357" width="380" height="3.2" rx="1.6" fill="url(#itachiBeam)">{bar_anim}</rect>')

        card.add(
            f'<g clip-path="url(#itachiClip)">'
            f'<svg x="30" y="24" width="532" height="307" viewBox="0 0 660 380" preserveAspectRatio="xMidYMid slice">'
            + "".join(inner)
            + "</svg></g>"
        )

        pulse_op = "" if STATIC else '<animate attributeName="stroke-opacity" values="0.35;0.9;0.35" dur="4s" repeatCount="indefinite"/>'
        card.add(
            f'<rect x="30" y="24" width="532" height="307" rx="16" stroke="#E2383F" stroke-opacity="0.45" stroke-width="1.4">{pulse_op}</rect>'
        )

    # Right side: // JOIN THE SQUAD + 2x2 glassmorphic contact cards (matching attached Itachi card)
    rx = 594.0
    card.add(card.mono(rx, 58, "// JOIN THE SQUAD", size=11.5, fill="#E2383F", letter_spacing=1.2))
    card.add(card.text(rx, 96, "Let's build something legendary", font="b800", size=31, fill=TEXT))

    highlights = [
        ("github", "GitHub", f"github.com/{USERNAME}", BORDER),
        ("gmail", "Email", PROFILE["email"], "#E2383F"),
        ("linkedin", "LinkedIn", "linkedin.com/in/mahesh225", BUTTER),
        ("leetcode", "LeetCode", "leetcode.com/u/mahesh225143", SAGE),
    ]
    cw = 316.0
    ch = 74.0
    gap_x = 18.0
    gap_y = 16.0
    hy0 = 122.0
    for idx, (slug, title, sub, col) in enumerate(highlights):
        col_i = idx % 2
        row_i = idx // 2
        hx = rx + col_i * (cw + gap_x)
        hy = hy0 + row_i * (ch + gap_y)
        stroke_op = "0.55" if col != BORDER else "1"
        card.add(f'<rect x="{hx}" y="{hy}" width="{cw}" height="{ch}" rx="13" fill="{SURFACE}" stroke="{col}" stroke-opacity="{stroke_op}" stroke-width="1.2"/>')
        ic_col = TEXT if slug == "github" else ICONS[slug]["hex"]
        card.add(f'<rect x="{hx + 16}" y="{hy + 17}" width="40" height="40" rx="11" fill="{SURFACE_ALT}" stroke="{BORDER}" stroke-width="1"/>')
        card.add(card.icon(slug, hx + 25, hy + 26, 22, color=ic_col))
        card.add(card.text(hx + 68, hy + 34, title, font="b700", size=15, fill=TEXT))
        card.add(card.mono(hx + 68, hy + 53, sub, size=11, fill=MUTED))

    card.add(f'<polygon points="{rx+5},{320} {rx+10},{325} {rx+5},{330} {rx},{325}" fill="{TANGERINE}"/>')
    card.add(card.mono(rx + 18, 329, "Open to freelance, collabs and full-time roles", size=11.5, fill=MUTED))

    return card.render()


# ---------------------------------------------------------------------------
# Card 12: 7 Link Buttons (172 x 74 each) + Monospace Footer (1280 x 88)
# ---------------------------------------------------------------------------

def build_link_button(slug: str, label: str, accent: str) -> str:
    card = Card(172, 74)
    ic = ICONS[slug]
    ic_col = accent if slug in ("github", "codechef") else ic["hex"]

    card.add_def(
        f'<linearGradient id="glowLine" x1="0%" y1="0%" x2="100%" y2="0%">'
        f'<stop offset="0%" stop-color="{accent}" stop-opacity="0"/>'
        f'<stop offset="50%" stop-color="{accent}" stop-opacity="1"/>'
        f'<stop offset="100%" stop-color="{accent}" stop-opacity="0"/>'
        f"</linearGradient>"
    )

    # Center icon + label precisely via hmtx
    txt_w = FONTS.measure(label, "b700", 14.5)
    icon_sz = 20.0
    gap = 9.0
    total_w = icon_sz + gap + txt_w
    start_x = (172.0 - total_w) / 2.0

    card.add(card.icon(slug, start_x, 24, icon_sz, color=ic_col))
    card.add(card.text(start_x + icon_sz + gap, 39.5, label, font="b700", size=14.5, fill=TEXT))

    # Glowing animated underline
    ul_anim = "" if STATIC else (
        '<animate attributeName="opacity" values="0.45;1;0.45" dur="2.6s" repeatCount="indefinite"/>'
    )
    card.add(
        f'<rect x="22" y="57" width="128" height="3.5" rx="1.75" fill="url(#glowLine)">{ul_anim}</rect>'
    )
    return card.render()


def build_footer() -> str:
    card = Card(1280, 88)
    msg = "Dattebayo — Thanks for stopping by, keep coding, keep growing."
    prompt = "~/mahesh225143 $ "
    pw = FONTS.measure(prompt, "mono", 15)
    mw = FONTS.measure(msg, "mono", 15)
    total_w = pw + mw + 14
    sx = (1280.0 - total_w) / 2.0
    y = 50.0

    card.add(card.mono(sx, y, prompt, size=15, fill=TANGERINE))
    tx = sx + pw
    if STATIC:
        card.add(card.mono(tx, y, msg, size=15, fill=TEXT))
        card.add(f'<rect x="{tx + mw + 5:.1f}" y="{y - 13:.1f}" width="9" height="17" rx="1.5" fill="{TANGERINE}"/>')
    else:
        card.add_def(
            f'<clipPath id="ftrClip"><rect x="{tx:.1f}" y="{y - 20:.1f}" width="0" height="28">'
            f'<animate attributeName="width" dur="9s" repeatCount="indefinite" '
            f'keyTimes="0;0.42;0.88;0.96;1" values="0;{mw + 4:.1f};{mw + 4:.1f};0;0"/>'
            f"</rect></clipPath>"
        )
        card.add(f'<g clip-path="url(#ftrClip)">' + card.mono(tx, y, msg, size=15, fill=TEXT) + "</g>")
        card.add(
            f'<rect x="{tx:.1f}" y="{y - 13:.1f}" width="9" height="17" rx="1.5" fill="{TANGERINE}">'
            f'<animate attributeName="x" dur="9s" repeatCount="indefinite" '
            f'keyTimes="0;0.42;0.88;0.96;1" values="{tx:.1f};{tx + mw + 5:.1f};{tx + mw + 5:.1f};{tx:.1f};{tx:.1f}"/>'
            f'<animate attributeName="opacity" dur="0.9s" repeatCount="indefinite" values="1;1;0.15;1"/>'
            f"</rect>"
        )
    return card.render()


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------

def write_card(filename: str, svg: str) -> None:
    out = CARDS_DIR / filename
    out.write_text(svg, encoding="utf-8")


def main() -> None:
    CARDS_DIR.mkdir(parents=True, exist_ok=True)
    data = fetch_github_data()

    write_card("01-header.svg", build_header(data))
    write_card("01b-id-badge.svg", build_id_badge(data))
    write_card("01c-ninja-way.svg", build_ninja_way())
    write_card("02-about.svg", build_about(data))
    write_card("02b-jutsu-stack.svg", build_jutsu_stack())
    write_card("03-tech-stack.svg", build_tech_stack())
    write_card("04a-stats.svg", build_stats(data))
    write_card("04b-languages.svg", build_languages(data))
    write_card("05-streak.svg", build_streak(data))
    write_card("06-tetris.svg", build_tetris(data))
    write_card("07-activity.svg", build_activity(data))
    write_card("08-trophy.svg", build_trophies(data))
    write_card("09-achievements.svg", build_achievements(data))
    write_card("10-competitive.svg", build_competitive())

    for proj in PROJECTS:
        write_card(proj["file"], build_project_card(proj))

    write_card("12-connect.svg", build_connect())

    for filename, slug, label, _, accent in LINK_BUTTONS:
        write_card(filename, build_link_button(slug, label, accent))

    write_card("13-footer.svg", build_footer())
    print(f"Rendered {len(list(CARDS_DIR.glob('*.svg')))} SVG cards into {CARDS_DIR} (STATIC={int(STATIC)})")


if __name__ == "__main__":
    main()
