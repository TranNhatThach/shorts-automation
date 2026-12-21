"""Kinetic slide & word-highlighted subtitle renderer for vertical YouTube Shorts (1080x1920)."""

from __future__ import annotations

import math
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from PIL import Image, ImageDraw, ImageFont

from config import FONT_BOLD, FONT_MONO, FONT_REGULAR, FPS, HEIGHT, THEME, WIDTH
from tts_engine import WordTiming


@dataclass
class TimelineScene:
    index: int
    data: Dict[str, Any]
    start: float           # scene start on master video timeline
    audio_start: float     # narration start on master video timeline
    audio_end: float       # narration end on master video timeline
    end: float             # scene end on master video timeline
    words: List[WordTiming]


@dataclass
class SubtitleChunk:
    start: float
    end: float
    words: List[WordTiming]


def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size=size)


def _ease_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def _ease_out_back(x: float) -> float:
    x = max(0.0, min(1.0, x))
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * (x - 1.0) ** 3 + c1 * (x - 1.0) ** 2


def _wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    max_width: int,
) -> List[str]:
    words = text.split()
    if not words:
        return []
    lines: List[str] = []
    current = words[0]
    for w in words[1:]:
        candidate = f"{current} {w}"
        bbox = draw.textbbox((0, 0), candidate, font=font)
        if bbox[2] - bbox[0] <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = w
    lines.append(current)
    return lines


def _text_size(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont) -> Tuple[int, int]:
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def build_base_background() -> Image.Image:
    """Create the static emerald-gradient + subtle engineering grid background once."""
    bg = Image.new("RGB", (WIDTH, HEIGHT), THEME["bg_top"])
    draw = ImageDraw.Draw(bg)

    top = THEME["bg_top"]
    bot = THEME["bg_bottom"]
    for y in range(HEIGHT):
        t = y / (HEIGHT - 1)
        r = int(top[0] + (bot[0] - top[0]) * t)
        g = int(top[1] + (bot[1] - top[1]) * t)
        b = int(top[2] + (bot[2] - top[2]) * t)
        draw.line([(0, y), (WIDTH, y)], fill=(r, g, b))

    # Crisp square grid
    grid_step = 64
    gc = THEME["grid_line"]
    for x in range(0, WIDTH, grid_step):
        draw.line([(x, 0), (x, HEIGHT)], fill=gc, width=1)
    for y in range(0, HEIGHT, grid_step):
        draw.line([(0, y), (WIDTH, y)], fill=gc, width=1)

    # Subtle diagonal ambient glow using RGBA overlay
    glow = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((-220, 80, 760, 1060), fill=(34, 197, 94, 24))
    gd.ellipse((420, 920, 1320, 1820), fill=(250, 204, 21, 14))
    bg = Image.alpha_composite(bg.convert("RGBA"), glow).convert("RGB")
    return bg


def build_subtitle_chunks(scene: TimelineScene, max_words: int = 6, max_chars: int = 30) -> List[SubtitleChunk]:
    """Group WordTiming items into compact 1-2 line chunks synced to absolute master time."""
    if not scene.words:
        return []

    abs_words = [
        WordTiming(
            text=w.text,
            start=scene.audio_start + w.start,
            end=scene.audio_start + w.end,
        )
        for w in scene.words
    ]

    chunks: List[SubtitleChunk] = []
    cur: List[WordTiming] = []
    cur_chars = 0

    for w in abs_words:
        add_len = len(w.text) + (1 if cur else 0)
        is_punct_break = bool(cur) and cur[-1].text.endswith((".", "!", "?", ";", ":", ",")) and len(cur) >= 3
        if cur and (len(cur) >= max_words or cur_chars + add_len > max_chars or is_punct_break):
            chunks.append(SubtitleChunk(start=cur[0].start, end=cur[-1].end, words=cur))
            cur = []
            cur_chars = 0
        cur.append(w)
        cur_chars += add_len

    if cur:
        chunks.append(SubtitleChunk(start=cur[0].start, end=cur[-1].end, words=cur))

    # Extend each chunk's end slightly to avoid flicker during tiny intra-sentence gaps
    for i in range(len(chunks) - 1):
        if chunks[i + 1].start - chunks[i].end < 0.35:
            chunks[i].end = chunks[i + 1].start
    chunks[-1].end = min(scene.end, chunks[-1].end + 0.25)
    return chunks


class VideoRenderer:
    """Renders animated Shorts frames and streams them into FFmpeg."""

    def __init__(self, channel_tag: str = "AI & CODE SHORTS") -> None:
        self.channel_tag = channel_tag
        self.base_bg = build_base_background()

        # Preload fonts
        self.f_tag = _font(FONT_BOLD, 28)
        self.f_hero = _font(FONT_BOLD, 80)
        self.f_title = _font(FONT_BOLD, 66)
        self.f_badge_num = _font(FONT_BOLD, 68)
        self.f_list_num = _font(FONT_BOLD, 42)
        self.f_list_text = _font(FONT_BOLD, 40)
        self.f_mono = _font(FONT_MONO, 30)
        self.f_card_title = _font(FONT_BOLD, 42)
        self.f_card_body = _font(FONT_REGULAR, 36)
        self.f_card_bullet = _font(FONT_BOLD, 34)
        self.f_metric = _font(FONT_BOLD, 38)
        self.f_pill = _font(FONT_BOLD, 31)
        self.f_sub = _font(FONT_BOLD, 56)
        self.f_cta = _font(FONT_BOLD, 40)
        self.f_small = _font(FONT_REGULAR, 28)

    def _draw_header(self, draw: ImageDraw.ImageDraw, progress: float, label: str) -> None:
        # Top progress bar
        margin = 64
        bar_w = WIDTH - margin * 2
        bar_h = 10
        bar_y = 66
        draw.rounded_rectangle(
            (margin, bar_y, margin + bar_w, bar_y + bar_h),
            radius=5,
            fill=(255, 255, 255, 45),
        )
        fill_w = max(bar_h, int(bar_w * max(0.0, min(1.0, progress))))
        draw.rounded_rectangle(
            (margin, bar_y, margin + fill_w, bar_y + bar_h),
            radius=5,
            fill=THEME["accent"],
        )

        # Channel tag pill + scene label
        tag_y = 102
        tw, th = _text_size(draw, self.channel_tag, self.f_tag)
        draw.rounded_rectangle(
            (margin, tag_y, margin + tw + 34, tag_y + 46),
            radius=10,
            fill=THEME["pill_bg"],
            outline=THEME["accent"],
            width=2,
        )
        draw.text((margin + 17, tag_y + 4), self.channel_tag, font=self.f_tag, fill=THEME["accent"])

        if label:
            lw, _ = _text_size(draw, label, self.f_tag)
            draw.text((WIDTH - margin - lw, tag_y + 4), label, font=self.f_tag, fill=THEME["muted"])

    def _draw_intro_scene(self, draw: ImageDraw.ImageDraw, scene: TimelineScene, t_local: float) -> None:
        data = scene.data
        margin = 68

        # Kicker badge
        kicker = data.get("kicker", "GÓC NHÌN AI")
        p0 = _ease_out_cubic(t_local / 0.35)
        ky = int(230 + (1 - p0) * 28)
        kw, _ = _text_size(draw, kicker, self.f_tag)
        draw.rounded_rectangle(
            (margin, ky, margin + kw + 40, ky + 54),
            radius=12,
            fill=THEME["accent"],
        )
        draw.text((margin + 20, ky + 8), kicker, font=self.f_tag, fill=THEME["badge_text"])

        # Hero headline
        headline = data.get("headline", "")
        hy = int(312 + (1 - p0) * 36)
        lines = _wrap_text(draw, headline, self.f_hero, WIDTH - margin * 2)
        for line in lines[:4]:
            draw.text((margin + 3, hy + 4), line, font=self.f_hero, fill=(0, 0, 0))
            draw.text((margin, hy), line, font=self.f_hero, fill=THEME["white"])
            hy += 96

        # Preview numbered items card list
        items: List[str] = data.get("items", [])
        list_y = max(hy + 44, 670)
        card_w = WIDTH - margin * 2
        row_h = 104
        row_gap = 24
        for idx, item_text in enumerate(items[:5]):
            delay = 0.25 + idx * 0.22
            p = _ease_out_back((t_local - delay) / 0.45)
            if t_local < delay:
                continue
            slide_x = int((1 - p) * -140)
            ry = list_y + idx * (row_h + row_gap)
            rx = margin + slide_x

            # Offset drop shadow
            draw.rounded_rectangle(
                (rx + 6, ry + 8, rx + card_w + 6, ry + row_h + 8),
                radius=16,
                fill=(0, 0, 0, 120),
            )
            # White card body
            draw.rounded_rectangle(
                (rx, ry, rx + card_w, ry + row_h),
                radius=16,
                fill=THEME["card_bg"],
            )
            # Left yellow number square
            draw.rounded_rectangle(
                (rx, ry, rx + 96, ry + row_h),
                radius=16,
                fill=THEME["accent"],
            )
            draw.rectangle((rx + 74, ry, rx + 96, ry + row_h), fill=THEME["accent"])

            num_s = str(idx + 1)
            nw, nh = _text_size(draw, num_s, self.f_list_num)
            draw.text((rx + (96 - nw) // 2, ry + (row_h - nh) // 2 - 4), num_s, font=self.f_list_num, fill=THEME["badge_text"])

            # Item title
            draw.text((rx + 124, ry + 26), item_text, font=self.f_list_text, fill=THEME["card_text"])

    def _draw_item_scene(self, draw: ImageDraw.ImageDraw, scene: TimelineScene, t_local: float) -> None:
        data = scene.data
        margin = 68
        p_head = _ease_out_cubic(t_local / 0.35)
        dy_head = int((1 - p_head) * 30)

        # Number square badge + Title + mono link
        num = str(data.get("number", scene.index))
        top_y = 228 + dy_head
        draw.rounded_rectangle(
            (margin + 5, top_y + 6, margin + 121, top_y + 122),
            radius=18,
            fill=(0, 0, 0, 120),
        )
        draw.rounded_rectangle(
            (margin, top_y, margin + 116, top_y + 116),
            radius=18,
            fill=THEME["accent"],
        )
        nw, nh = _text_size(draw, num, self.f_badge_num)
        draw.text((margin + (116 - nw) // 2, top_y + (116 - nh) // 2 - 8), num, font=self.f_badge_num, fill=THEME["badge_text"])

        title_x = margin + 144
        title_max_w = WIDTH - margin - title_x
        title_lines = _wrap_text(draw, data.get("title", ""), self.f_title, title_max_w)
        ty = top_y - 6 if len(title_lines) > 1 else top_y + 4
        for line in title_lines[:2]:
            draw.text((title_x + 3, ty + 4), line, font=self.f_title, fill=(0, 0, 0))
            draw.text((title_x, ty), line, font=self.f_title, fill=THEME["white"])
            ty += 74

        subtitle = data.get("subtitle", "")
        if subtitle:
            sy = max(ty + 14, top_y + 92)
            draw.text((title_x, sy), subtitle, font=self.f_mono, fill=THEME["muted"])

        # Main rounded white card
        p_card = _ease_out_cubic((t_local - 0.12) / 0.42)
        card_y = int(418 + (1 - p_card) * 48)
        card_h = 680
        card_w = WIDTH - margin * 2

        draw.rounded_rectangle(
            (margin + 10, card_y + 12, margin + card_w + 10, card_y + card_h + 12),
            radius=28,
            fill=(0, 0, 0, 125),
        )
        draw.rounded_rectangle(
            (margin, card_y, margin + card_w, card_y + card_h),
            radius=28,
            fill=THEME["card_bg"],
        )

        # Fake browser/window top strip inside card for tech polish
        draw.rounded_rectangle(
            (margin, card_y, margin + card_w, card_y + 62),
            radius=28,
            fill=(241, 245, 249),
        )
        draw.rectangle((margin, card_y + 34, margin + card_w, card_y + 62), fill=(241, 245, 249))
        for i, color in enumerate([(239, 68, 68), (245, 158, 11), (34, 197, 94)]):
            cx = margin + 32 + i * 28
            draw.ellipse((cx - 8, card_y + 23, cx + 8, card_y + 39), fill=color)
        card_header = data.get("card_header", "TÓM TẮT NHANH")
        draw.text((margin + 132, card_y + 15), card_header, font=self.f_mono, fill=(100, 116, 139))

        # Card headline
        cy = card_y + 94
        card_title = data.get("card_title", "")
        if card_title:
            for line in _wrap_text(draw, card_title, self.f_card_title, card_w - 84)[:2]:
                draw.text((margin + 42, cy), line, font=self.f_card_title, fill=THEME["card_text"])
                cy += 54
            cy += 14

        # Subtle accent divider
        draw.rounded_rectangle((margin + 42, cy, margin + 182, cy + 7), radius=4, fill=THEME["accent"])
        cy += 34

        # Bullets appear sequentially
        bullets: List[str] = data.get("bullets", [])
        for bi, btext in enumerate(bullets[:4]):
            b_delay = 0.25 + bi * 0.35
            bp = _ease_out_cubic((t_local - b_delay) / 0.32)
            if t_local < b_delay:
                continue
            bx = margin + 42 + int((1 - bp) * 26)
            # Small yellow bullet dot
            draw.ellipse((bx, cy + 14, bx + 18, cy + 32), fill=THEME["accent_dark"])
            for line in _wrap_text(draw, btext, self.f_card_body, card_w - 120)[:3]:
                draw.text((bx + 36, cy), line, font=self.f_card_body, fill=THEME["card_text"])
                cy += 48
            cy += 22

        # Bottom-right yellow sticker badge (metric/highlight)
        badge = data.get("badge", "")
        if badge:
            pb = _ease_out_back((t_local - 0.35) / 0.4)
            bw, _ = _text_size(draw, badge, self.f_metric)
            pw = bw + 56
            ph = 76
            px = WIDTH - margin - pw + 10
            py = card_y + card_h - ph + 28 + int((1 - pb) * 24)
            draw.rounded_rectangle((px + 5, py + 6, px + pw + 5, py + ph + 6), radius=16, fill=(0, 0, 0, 140))
            draw.rounded_rectangle((px, py, px + pw, py + ph), radius=16, fill=THEME["accent"])
            draw.text((px + 28, py + 14), badge, font=self.f_metric, fill=THEME["badge_text"])

        # Dark callout tag pills below card
        tags: List[str] = data.get("tags", [])
        if tags:
            py = card_y + card_h + 72
            px = margin
            for ti, tag in enumerate(tags[:3]):
                tp = _ease_out_cubic((t_local - (0.45 + ti * 0.16)) / 0.28)
                if t_local < 0.45 + ti * 0.16:
                    continue
                tw, _ = _text_size(draw, tag, self.f_pill)
                pw = tw + 44
                if px + pw > WIDTH - margin:
                    px = margin
                    py += 74
                oy = py + int((1 - tp) * 18)
                draw.rounded_rectangle(
                    (px, oy, px + pw, oy + 58),
                    radius=12,
                    fill=THEME["pill_bg"],
                    outline=(52, 211, 153),
                    width=2,
                )
                draw.text((px + 22, oy + 8), tag, font=self.f_pill, fill=THEME["pill_text"])
                px += pw + 18

    def _draw_outro_scene(self, draw: ImageDraw.ImageDraw, scene: TimelineScene, t_local: float) -> None:
        data = scene.data
        margin = 68
        p = _ease_out_cubic(t_local / 0.4)
        cy = int(280 + (1 - p) * 35)

        headline = data.get("headline", "ĐỪNG ĐỢI GIỎI MỚI BẮT ĐẦU")
        for line in _wrap_text(draw, headline, self.f_hero, WIDTH - margin * 2)[:3]:
            draw.text((margin + 3, cy + 4), line, font=self.f_hero, fill=(0, 0, 0))
            draw.text((margin, cy), line, font=self.f_hero, fill=THEME["white"])
            cy += 98

        # Summary takeaway card
        card_y = cy + 44
        card_w = WIDTH - margin * 2
        card_h = 360
        draw.rounded_rectangle(
            (margin + 8, card_y + 10, margin + card_w + 8, card_y + card_h + 10),
            radius=28,
            fill=(0, 0, 0, 120),
        )
        draw.rounded_rectangle(
            (margin, card_y, margin + card_w, card_y + card_h),
            radius=28,
            fill=THEME["card_bg"],
        )

        inner_y = card_y + 52
        for line in _wrap_text(draw, data.get("summary", ""), self.f_card_title, card_w - 84)[:4]:
            draw.text((margin + 42, inner_y), line, font=self.f_card_title, fill=THEME["card_text"])
            inner_y += 62

        # Pulsing yellow CTA button
        cta = data.get("cta", "Theo dõi để xem tập tiếp theo!")
        pulse = 1.0 + 0.025 * math.sin(t_local * 5.0)
        cta_y = card_y + card_h + 68
        cw, _ = _text_size(draw, cta, self.f_cta)
        btn_w = min(WIDTH - margin * 2, int((cw + 92) * pulse))
        btn_h = 104
        bx = (WIDTH - btn_w) // 2
        draw.rounded_rectangle((bx + 6, cta_y + 8, bx + btn_w + 6, cta_y + btn_h + 8), radius=22, fill=(0, 0, 0, 130))
        draw.rounded_rectangle((bx, cta_y, bx + btn_w, cta_y + btn_h), radius=22, fill=THEME["accent"])
        draw.text(((WIDTH - cw) // 2, cta_y + 24), cta, font=self.f_cta, fill=THEME["badge_text"])

        note = data.get("note", "Bình luận chủ đề bạn muốn làm tiếp ↓")
        nw, _ = _text_size(draw, note, self.f_small)
        draw.text(((WIDTH - nw) // 2, cta_y + btn_h + 36), note, font=self.f_small, fill=THEME["muted"])

    def _draw_subtitles(
        self,
        draw: ImageDraw.ImageDraw,
        chunks: Sequence[SubtitleChunk],
        t: float,
    ) -> None:
        active: Optional[SubtitleChunk] = None
        for ch in chunks:
            if ch.start <= t <= ch.end:
                active = ch
                break
        if active is None:
            return

        # Layout words across 1 or 2 centered lines
        max_w = WIDTH - 140
        space_w, _ = _text_size(draw, " ", self.f_sub)
        lines: List[List[WordTiming]] = []
        cur_line: List[WordTiming] = []
        cur_w = 0
        for w in active.words:
            ww, _ = _text_size(draw, w.text, self.f_sub)
            extra = ww + (space_w if cur_line else 0)
            if cur_line and cur_w + extra > max_w:
                lines.append(cur_line)
                cur_line = [w]
                cur_w = ww
            else:
                cur_line.append(w)
                cur_w += extra
        if cur_line:
            lines.append(cur_line)

        line_h = 74
        total_h = len(lines) * line_h
        base_y = 1490 - total_h // 2

        # Soft translucent pill backing behind captions for crisp legibility
        widest = 0
        line_widths: List[int] = []
        for ln in lines:
            txt = " ".join(w.text for w in ln)
            lw, _ = _text_size(draw, txt, self.f_sub)
            line_widths.append(lw)
            widest = max(widest, lw)

        pad_x, pad_y = 32, 18
        bg_left = (WIDTH - widest) // 2 - pad_x
        bg_right = (WIDTH + widest) // 2 + pad_x
        draw.rounded_rectangle(
            (bg_left, base_y - pad_y, bg_right, base_y + total_h + pad_y - 8),
            radius=22,
            fill=(0, 0, 0, 155),
        )

        # Draw each word, highlighting the active spoken word in bright yellow
        y = base_y
        for ln, lw in zip(lines, line_widths):
            x = (WIDTH - lw) // 2
            for w in ln:
                is_speaking = w.start <= t <= w.end + 0.08
                color = THEME["accent"] if is_speaking else THEME["white"]
                draw.text(
                    (x, y),
                    w.text,
                    font=self.f_sub,
                    fill=color,
                    stroke_width=3,
                    stroke_fill=(0, 0, 0),
                )
                ww, _ = _text_size(draw, w.text, self.f_sub)
                x += ww + space_w
            y += line_h

    def render_frame(
        self,
        scene: TimelineScene,
        chunks: Sequence[SubtitleChunk],
        t: float,
        total_duration: float,
        total_scenes: int,
    ) -> Image.Image:
        img = self.base_bg.copy()
        draw = ImageDraw.Draw(img, "RGBA")

        progress = t / total_duration if total_duration > 0 else 0.0
        label = f"{scene.index + 1}/{total_scenes}"
        self._draw_header(draw, progress=progress, label=label)

        t_local = max(0.0, t - scene.start)
        stype = scene.data.get("type", "item")
        if stype == "intro":
            self._draw_intro_scene(draw, scene, t_local)
        elif stype == "outro":
            self._draw_outro_scene(draw, scene, t_local)
        else:
            self._draw_item_scene(draw, scene, t_local)

        self._draw_subtitles(draw, chunks, t)
        return img


def encode_video(
    ffmpeg_exe: str,
    renderer: VideoRenderer,
    scenes: List[TimelineScene],
    audio_path: Path,
    output_mp4: Path,
    total_duration: float,
    preview_png: Optional[Path] = None,
) -> None:
    """Pipe all rendered RGB frames directly to FFmpeg and mux normalized voiceover audio."""
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    all_chunks = [build_subtitle_chunks(sc) for sc in scenes]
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
        "-crf", "20",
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
    num_scenes = len(scenes)
    preview_saved = False
    try:
        for frame_idx in range(total_frames):
            t = frame_idx / FPS
            while scene_ptr < num_scenes - 1 and t >= scenes[scene_ptr].end:
                scene_ptr += 1
            sc = scenes[scene_ptr]
            img = renderer.render_frame(
                scene=sc,
                chunks=all_chunks[scene_ptr],
                t=t,
                total_duration=total_duration,
                total_scenes=num_scenes,
            )
            if preview_png is not None and not preview_saved and sc.data.get("type") == "item" and (t - sc.start) >= 1.5:
                img.save(preview_png)
                preview_saved = True
            proc.stdin.write(img.tobytes())
        proc.stdin.close()
    except BrokenPipeError:
        pass

    stderr = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"FFmpeg encoding failed (rc={rc}):\n{stderr[-1500:]}")
