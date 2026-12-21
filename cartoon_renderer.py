"""Animated 9:16 cartoon storybook renderer for YouTube Shorts (family-friendly).

Features:
- Full-bleed 9:16 artwork with smooth Ken Burns camera motion (zoom/pan).
- Smooth crossfade transitions between scenes.
- Gentle floating bokeh sparkles drifting across the frame for lively storybook motion.
- Cheerful rounded pastel header pill + thick-outlined word-highlighted Vietnamese captions.
"""

from __future__ import annotations

import math
import random
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from PIL import Image, ImageDraw, ImageFont

from config import FONT_BOLD, FPS, HEIGHT, WIDTH
from tts_engine import WordTiming

# Cheerful storybook color palette
CARTOON_PALETTE = [
    ((56, 189, 248), (15, 23, 42)),    # Sky blue pill
    ((251, 146, 60), (255, 255, 255)), # Sunny coral-orange pill
    ((16, 185, 129), (255, 255, 255)), # Mint green pill
    ((250, 204, 21), (15, 23, 42)),    # Bright lemon yellow pill
]
SUB_YELLOW = (254, 240, 138)
SUB_ACTIVE = (250, 204, 21)
SUB_WHITE = (255, 255, 255)
SUB_STROKE = (15, 23, 42)
CROSSFADE_SEC = 0.38


@dataclass
class CartoonScene:
    index: int
    data: Dict[str, Any]
    image_path: Path
    start: float
    audio_start: float
    audio_end: float
    end: float
    words: List[WordTiming]


@dataclass
class SubChunk:
    start: float
    end: float
    words: List[WordTiming]


def _font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_BOLD, size=size)


def _ease_in_out(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 0.5 - 0.5 * math.cos(math.pi * x)


def _ease_out_back(x: float) -> float:
    x = max(0.0, min(1.0, x))
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * (x - 1.0) ** 3 + c1 * (x - 1.0) ** 2


def _text_size(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont) -> Tuple[int, int]:
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> List[str]:
    words = text.split()
    if not words:
        return []
    lines: List[str] = []
    cur = words[0]
    for w in words[1:]:
        cand = f"{cur} {w}"
        if _text_size(draw, cand, font)[0] <= max_w:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def load_and_oversize(image_path: Path, scale: float = 1.18) -> Image.Image:
    """Cover-crop image to 9:16 oversized canvas so Ken Burns zoom/pan never shows black edges."""
    img = Image.open(image_path).convert("RGB")
    target_w = int(WIDTH * scale)
    target_h = int(HEIGHT * scale)
    src_ratio = img.width / img.height
    dst_ratio = target_w / target_h
    if src_ratio > dst_ratio:
        new_h = target_h
        new_w = int(round(new_h * src_ratio))
    else:
        new_w = target_w
        new_h = int(round(new_w / src_ratio))
    img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
    left = (new_w - target_w) // 2
    top = (new_h - target_h) // 2
    return img.crop((left, top, left + target_w, top + target_h))


def ken_burns_crop(big: Image.Image, progress: float, mode: int) -> Image.Image:
    """Sample a smooth 1080x1920 window from the oversized artwork."""
    p = _ease_in_out(progress)
    bw, bh = big.size
    m = mode % 4
    if m == 0:
        # Gentle zoom in toward center
        zoom = 1.0 + 0.10 * p
        cx, cy = 0.50, 0.48
    elif m == 1:
        # Gentle pan right while slightly zoomed
        zoom = 1.07
        cx = 0.44 + 0.12 * p
        cy = 0.50
    elif m == 2:
        # Gentle zoom out
        zoom = 1.11 - 0.10 * p
        cx, cy = 0.50, 0.50
    else:
        # Gentle pan left while slightly zoomed
        zoom = 1.07
        cx = 0.56 - 0.12 * p
        cy = 0.48

    crop_w = int(bw / zoom)
    crop_h = int(bh / zoom)
    # Enforce exact 9:16 aspect
    if crop_w / crop_h > WIDTH / HEIGHT:
        crop_w = int(crop_h * WIDTH / HEIGHT)
    else:
        crop_h = int(crop_w * HEIGHT / WIDTH)

    max_x = max(0, bw - crop_w)
    max_y = max(0, bh - crop_h)
    x0 = int(max(0, min(max_x, bw * cx - crop_w / 2)))
    y0 = int(max(0, min(max_y, bh * cy - crop_h / 2)))
    return big.crop((x0, y0, x0 + crop_w, y0 + crop_h)).resize((WIDTH, HEIGHT), Image.Resampling.BILINEAR)


def build_sub_chunks(scene: CartoonScene, max_words: int = 5, max_chars: int = 24) -> List[SubChunk]:
    if not scene.words:
        return []
    abs_words = [
        WordTiming(text=w.text, start=scene.audio_start + w.start, end=scene.audio_start + w.end)
        for w in scene.words
    ]
    chunks: List[SubChunk] = []
    cur: List[WordTiming] = []
    cur_len = 0
    for w in abs_words:
        add_len = len(w.text) + (1 if cur else 0)
        punct_break = bool(cur) and cur[-1].text.endswith((".", "!", "?", ";", ":", ",")) and len(cur) >= 2
        if cur and (len(cur) >= max_words or cur_len + add_len > max_chars or punct_break):
            chunks.append(SubChunk(start=cur[0].start, end=cur[-1].end, words=cur))
            cur = []
            cur_len = 0
        cur.append(w)
        cur_len += add_len
    if cur:
        chunks.append(SubChunk(start=cur[0].start, end=cur[-1].end, words=cur))

    for i in range(len(chunks) - 1):
        if chunks[i + 1].start - chunks[i].end < 0.35:
            chunks[i].end = chunks[i + 1].start
    chunks[-1].end = min(scene.end, chunks[-1].end + 0.25)
    return chunks


class CartoonRenderer:
    def __init__(self, scenes: List[CartoonScene], channel_tag: str = "KHÁM PHÁ NHÍ") -> None:
        self.channel_tag = channel_tag
        self.scenes = scenes
        self.artworks = [load_and_oversize(sc.image_path) for sc in scenes]
        self.chunks_by_scene = [build_sub_chunks(sc) for sc in scenes]

        self.f_tag = _font(30)
        self.f_badge = _font(44)
        self.f_sub = _font(68)

        # Deterministic floating sparkle particles
        rng = random.Random(42)
        self.sparkles = [
            {
                "x": rng.uniform(0.06, 0.94) * WIDTH,
                "y0": rng.uniform(0.0, 1.0) * HEIGHT,
                "speed": rng.uniform(28.0, 62.0),
                "radius": rng.uniform(5.0, 14.0),
                "phase": rng.uniform(0.0, math.tau),
                "wobble": rng.uniform(10.0, 26.0),
            }
            for _ in range(22)
        ]

        # Subtle top & bottom gradient scrims so captions pop cleanly on any bright cartoon scene
        self.scrim = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        sd = ImageDraw.Draw(self.scrim)
        for y in range(360):
            alpha = int(105 * ((1 - y / 360) ** 1.6))
            sd.line([(0, y), (WIDTH, y)], fill=(15, 23, 42, alpha))
        for y in range(HEIGHT - 560, HEIGHT):
            ratio = (y - (HEIGHT - 560)) / 560
            alpha = int(145 * (ratio ** 1.4))
            sd.line([(0, y), (WIDTH, y)], fill=(15, 23, 42, alpha))

    def _draw_sparkles(self, draw: ImageDraw.ImageDraw, t: float) -> None:
        for sp in self.sparkles:
            y = (sp["y0"] - sp["speed"] * t) % (HEIGHT + 80) - 40
            x = sp["x"] + math.sin(t * 1.6 + sp["phase"]) * sp["wobble"]
            pulse = 0.65 + 0.35 * math.sin(t * 3.2 + sp["phase"])
            r = sp["radius"] * pulse
            alpha = int(155 * pulse)
            draw.ellipse((x - r, y - r, x + r, y + r), fill=(255, 252, 220, alpha))

    def _draw_top_ui(self, draw: ImageDraw.ImageDraw, scene: CartoonScene, t: float, total_duration: float) -> None:
        # Thin sunny progress bar at top
        margin = 52
        bw = WIDTH - margin * 2
        draw.rounded_rectangle((margin, 52, margin + bw, 64), radius=6, fill=(255, 255, 255, 110))
        fw = max(12, int(bw * max(0.0, min(1.0, t / total_duration if total_duration > 0 else 0.0))))
        draw.rounded_rectangle((margin, 52, margin + fw, 64), radius=6, fill=(250, 204, 21, 255))

        # Cute channel pill
        tw, _ = _text_size(draw, self.channel_tag, self.f_tag)
        draw.rounded_rectangle((margin, 86, margin + tw + 40, 140), radius=26, fill=(15, 23, 42, 185), outline=(255, 255, 255, 220), width=3)
        draw.text((margin + 20, 94), self.channel_tag, font=self.f_tag, fill=(254, 240, 138))

        # Playful scene title sticker pill (bouncy pop-in)
        label = scene.data.get("label", "").strip()
        if label:
            t_local = max(0.0, t - scene.start)
            pop = _ease_out_back(t_local / 0.42)
            bg_col, fg_col = CARTOON_PALETTE[scene.index % len(CARTOON_PALETTE)]
            lines = _wrap(draw, label, self.f_badge, WIDTH - 140)[:2]
            widths = [_text_size(draw, ln, self.f_badge)[0] for ln in lines]
            pill_w = max(widths) + 72
            pill_h = len(lines) * 56 + 34
            y_base = 178 - int((1 - pop) * 28)
            x0 = (WIDTH - pill_w) // 2
            draw.rounded_rectangle((x0 + 4, y_base + 7, x0 + pill_w + 4, y_base + pill_h + 7), radius=34, fill=(15, 23, 42, 110))
            draw.rounded_rectangle((x0, y_base, x0 + pill_w, y_base + pill_h), radius=34, fill=bg_col, outline=(255, 255, 255), width=5)
            ly = y_base + 14
            for ln, lw in zip(lines, widths):
                draw.text(((WIDTH - lw) // 2, ly), ln, font=self.f_badge, fill=fg_col)
                ly += 56

    def _draw_captions(self, draw: ImageDraw.ImageDraw, scene_idx: int, t: float) -> None:
        chunks = self.chunks_by_scene[scene_idx]
        active: Optional[SubChunk] = None
        for ch in chunks:
            if ch.start <= t <= ch.end:
                active = ch
                break
        if active is None:
            return

        max_w = WIDTH - 120
        space_w, _ = _text_size(draw, " ", self.f_sub)
        lines: List[List[WordTiming]] = []
        cur: List[WordTiming] = []
        cur_w = 0
        for w in active.words:
            ww, _ = _text_size(draw, w.text, self.f_sub)
            add = ww + (space_w if cur else 0)
            if cur and cur_w + add > max_w:
                lines.append(cur)
                cur = [w]
                cur_w = ww
            else:
                cur.append(w)
                cur_w += add
        if cur:
            lines.append(cur)

        line_h = 88
        base_y = 1490 - (len(lines) * line_h) // 2
        y = base_y
        for ln in lines:
            full_txt = " ".join(w.text for w in ln)
            lw, _ = _text_size(draw, full_txt, self.f_sub)
            x = (WIDTH - lw) // 2
            for w in ln:
                speaking = w.start <= t <= w.end + 0.08
                col = SUB_ACTIVE if speaking else SUB_WHITE
                dy = -5 if speaking else 0
                draw.text(
                    (x, y + dy),
                    w.text,
                    font=self.f_sub,
                    fill=col,
                    stroke_width=7,
                    stroke_fill=SUB_STROKE,
                )
                ww, _ = _text_size(draw, w.text, self.f_sub)
                x += ww + space_w
            y += line_h

    def render_frame(self, scene_idx: int, t: float, total_duration: float) -> Image.Image:
        sc = self.scenes[scene_idx]
        dur = max(0.1, sc.end - sc.start)
        p = max(0.0, min(1.0, (t - sc.start) / dur))
        frame = ken_burns_crop(self.artworks[scene_idx], p, sc.index)

        # Smooth crossfade with next scene during final CROSSFADE_SEC
        if scene_idx < len(self.scenes) - 1:
            time_left = sc.end - t
            if 0.0 <= time_left < CROSSFADE_SEC:
                alpha = 1.0 - (time_left / CROSSFADE_SEC)
                next_frame = ken_burns_crop(self.artworks[scene_idx + 1], 0.0, sc.index + 1)
                frame = Image.blend(frame, next_frame, alpha)

        rgba = Image.alpha_composite(frame.convert("RGBA"), self.scrim)
        draw = ImageDraw.Draw(rgba, "RGBA")
        self._draw_sparkles(draw, t)
        self._draw_top_ui(draw, sc, t, total_duration)
        self._draw_captions(draw, scene_idx, t)
        return rgba.convert("RGB")


def encode_cartoon_video(
    ffmpeg_exe: str,
    renderer: CartoonRenderer,
    audio_path: Path,
    output_mp4: Path,
    total_duration: float,
    preview_png: Optional[Path] = None,
) -> None:
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    total_frames = int(math.ceil(total_duration * FPS))
    cmd = [
        ffmpeg_exe,
        "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{WIDTH}x{HEIGHT}",
        "-r", str(FPS),
        "-i", "-",
        "-i", str(audio_path),
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "19",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        "-movflags", "+faststart",
        str(output_mp4),
    ]

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    scene_ptr = 0
    num_scenes = len(renderer.scenes)
    saved_preview = False
    try:
        for fi in range(total_frames):
            t = fi / FPS
            while scene_ptr < num_scenes - 1 and t >= renderer.scenes[scene_ptr].end:
                scene_ptr += 1
            img = renderer.render_frame(scene_ptr, t, total_duration)
            if preview_png is not None and not saved_preview and t >= 2.2:
                img.save(preview_png)
                saved_preview = True
            proc.stdin.write(img.tobytes())
        proc.stdin.close()
    except BrokenPipeError:
        pass

    stderr = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"FFmpeg cartoon encode failed (rc={rc}):\n{stderr[-1500:]}")
