"""Core configuration, paths, and cross-platform font helpers for Shorts Studio v2."""

from __future__ import annotations

import os
import re
from pathlib import Path

# Repo root (d:\btl_orcale apex\youtube_ai_mvp)
BASE_DIR = Path(__file__).resolve().parents[3]
DATA_DIR = BASE_DIR / "data"
DB_PATH = Path(os.environ.get("STUDIO_DB_PATH", str(DATA_DIR / "studio.db")))
OUTPUT_DIR = BASE_DIR / "output"
ASSETS_DIR = BASE_DIR / "assets"
EPISODES_DIR = BASE_DIR / "episodes"
KIDS_EPISODES_DIR = BASE_DIR / "episodes_kids"
HF_CACHE_DIR = BASE_DIR / ".cache" / "hf"
FRONTEND_DIST_DIR = BASE_DIR / "frontend" / "dist"

# Video rendering defaults (9:16 vertical Shorts/TikTok)
WIDTH = 1080
HEIGHT = 1920
FPS = 30
SCENE_GAP_SEC = 0.22
INTRO_LEAD_IN_SEC = 0.12
OUTRO_TAIL_SEC = 0.50

# TTS defaults
DEFAULT_TTS_ENGINE = "vieneu"
DEFAULT_TECH_VOICE = "Hải Đăng"
DEFAULT_KIDS_VOICE = "Trúc Ly"
DEFAULT_TECH_TEMPO = 1.05
DEFAULT_KIDS_TEMPO = 1.02
DEFAULT_EDGE_VOICE = "vi-VN-NamMinhNeural"
DEFAULT_EDGE_RATE = "+8%"
GTTS_TEMPO = 1.15

VOICES_PRESET = [
    "Hải Đăng",
    "Trúc Ly",
    "Adam bựa",
    "Thiện Minh",
    "Mai Anh",
    "Ngọc Huyền",
    "Thùy Dung",
    "Minh Đức",
    "Quang Sơn",
    "Ngọc Trân",
]

SAFE_SLUG_RE = re.compile(r"^[A-Za-z0-9_\-]+$")
SAFE_MEDIA_RE = re.compile(r"^[A-Za-z0-9_\-]+\.(mp4|png|srt)$")


def _resolve_font(candidates: list[str]) -> str:
    for path in candidates:
        if Path(path).exists():
            return path
    return ""


FONT_BOLD = _resolve_font([
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
])
FONT_REGULAR = _resolve_font([
    r"C:\Windows\Fonts\segoeui.ttf",
    r"C:\Windows\Fonts\arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
])
FONT_MONO = _resolve_font([
    r"C:\Windows\Fonts\consolab.ttf",
    r"C:\Windows\Fonts\courbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
])

TECH_THEME = {
    "bg_top": (10, 48, 39),
    "bg_bottom": (8, 32, 27),
    "grid_line": (24, 78, 64),
    "accent": (250, 204, 21),
    "accent_dark": (202, 138, 4),
    "white": (248, 250, 252),
    "muted": (186, 214, 205),
    "card_bg": (255, 255, 255),
    "card_text": (17, 24, 39),
    "pill_bg": (15, 23, 42),
    "pill_text": (248, 250, 252),
    "badge_text": (15, 23, 42),
}
