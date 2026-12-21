"""Central configuration for the YouTube Shorts Automation MVP (Tier 1)."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
EPISODES_DIR = BASE_DIR / "episodes"
OUTPUT_DIR = BASE_DIR / "output"
HF_CACHE_DIR = BASE_DIR / ".cache" / "hf"

# Video settings (YouTube Shorts 9:16 vertical)
WIDTH = 1080
HEIGHT = 1920
FPS = 30
SCENE_GAP_SEC = 0.22  # Natural breathing pause between scenes
INTRO_LEAD_IN_SEC = 0.12
OUTRO_TAIL_SEC = 0.50

# Default Vietnamese TTS engine ("vieneu", "auto", "edge", or "gtts")
# "vieneu" runs offline via VieNeu-TTS v3 Turbo (48 kHz ONNX, 25 preset voices).
DEFAULT_TTS_ENGINE = "vieneu"
DEFAULT_VIENEU_VOICE = "Hải Đăng"   # Natural male Northern voice (try: "Adam bựa", "Trúc Ly", "Thiện Minh", "Mai Anh")
DEFAULT_VIENEU_TEMPO = 1.05         # Subtle brisk Shorts pacing (1.0 = original)

# Fallback cloud TTS settings
DEFAULT_VOICE = "vi-VN-NamMinhNeural"
DEFAULT_RATE = "+8%"  # Slightly brisk Shorts pacing
GTTS_TEMPO = 1.15     # Slight speedup for gTTS Shorts pacing

# Windows fonts with crisp Vietnamese diacritics
FONTS_DIR = Path(r"C:\Windows\Fonts")
FONT_BOLD = str(FONTS_DIR / "segoeuib.ttf")
FONT_REGULAR = str(FONTS_DIR / "segoeui.ttf")
FONT_SEMILIGHT = str(FONTS_DIR / "segoeuisl.ttf")
FONT_MONO = str(FONTS_DIR / "consolab.ttf")

# Theme palette (clean emerald-grid tech aesthetic)
THEME = {
    "bg_top": (10, 48, 39),
    "bg_bottom": (8, 32, 27),
    "grid_line": (24, 78, 64),
    "accent": (250, 204, 21),       # Bold yellow (#facc15)
    "accent_dark": (202, 138, 4),   # Deep gold border/shadow
    "white": (248, 250, 252),
    "muted": (186, 214, 205),
    "card_bg": (255, 255, 255),
    "card_text": (17, 24, 39),
    "card_subtext": (71, 85, 105),
    "pill_bg": (15, 23, 42),
    "pill_text": (248, 250, 252),
    "badge_text": (15, 23, 42),
    "progress_bg": (255, 255, 255, 55),
    "sub_shadow": (0, 0, 0),
}
