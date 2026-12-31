"""Render a 1080x1920 100% Matrix-ASCII living rose & envelope MP4 video.

Sequence (17.0s @ 30 fps, 510 frames):
  0.0 -  2.2s : Obsidian night, drifting ASCII petals, woven silver ASCII envelope + 3D ruby ASCII heart seal
  2.2 -  3.5s : ASCII heart fractures into left/right halves + bursts into ASCII sparks; flap unfolds
  3.5 -  8.4s : Vintage cream card slides out & types the Turkish message in crisp monospace
  8.4 - 11.2s : Envelope & letter dissolve into a swirling Matrix-ASCII vortex -> ASCII rosebud
 11.2 - 13.8s : ASCII rosebud smoothly unfurls petal-by-petal into full-bloom 3D ASCII crimson rose
 13.8 - 17.0s : Living Matrix shimmer wave surging up the rose + drifting ASCII petals & glowing caption

Usage:
    python render_video.py                      # Renders for_you_rose.mp4
    python render_video.py --preview-frames dir # Renders 6 PNG keyframes for QA
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from typing import Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ---------------------------------------------------------------------------
# Output & timing constants
# ---------------------------------------------------------------------------

WIDTH = 1080
HEIGHT = 1920
FPS = 30
DURATION = 17.0
TOTAL_FRAMES = int(round(DURATION * FPS))

T_CRACK = 2.20
T_OPEN = 2.60
T_TYPE_START = 3.55
T_TYPE_END = 6.75
T_MORPH_START = 8.40
T_MORPH_END = 11.25
T_UNFURL_START = 11.25
T_UNFURL_END = 13.65

MESSAGE = "Sana tek bir şey verebilseydim,\nkendini benim gözümden\ngörmeni sağlardım."

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
ASCII_JSON = os.path.join(ASSETS_DIR, "rose_ascii.json")
DEFAULT_OUT = os.path.join(BASE_DIR, "for_you_rose.mp4")

ENV_W, ENV_H = 810, 502
ENV_X0 = (WIDTH - ENV_W) // 2
ENV_Y0 = 760
CARD_W, CARD_H = 728, 456
ROSE_BOX_W, ROSE_BOX_H = 864, 1152
ROSE_X0 = (WIDTH - ROSE_BOX_W) // 2
ROSE_Y0 = 200

FULL_CHARS = "0123456789@#%&*+=:;~-/\\<>?!$()[]^.,'\"abcdefghijklmnopqrstuvwxyz"
MATRIX_DIGITS = "0123456789@#%&*+=:;"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def ease_out_cubic(x: float) -> float:
    u = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - u) ** 3


def ease_in_out_cubic(x: float) -> float:
    u = max(0.0, min(1.0, x))
    return 4.0 * u * u * u if u < 0.5 else 1.0 - ((-2.0 * u + 2.0) ** 3) / 2.0


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def load_font(candidates: Sequence[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    win_fonts = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    for name in candidates:
        for path in (name, os.path.join(win_fonts, name)):
            if os.path.isfile(path):
                try:
                    return ImageFont.truetype(path, size)
                except OSError:
                    continue
    return ImageFont.load_default()


def build_glyph_atlas(chars: str, cell_w: int, cell_h: int, font_size: int) -> Dict[str, np.ndarray]:
    font = load_font(("consolab.ttf", "courbd.ttf", "consola.ttf", "lucon.ttf"), font_size)
    atlas: Dict[str, np.ndarray] = {}
    for ch in set(chars):
        im = Image.new("L", (cell_w, cell_h), 0)
        draw = ImageDraw.Draw(im)
        bb = draw.textbbox((0, 0), ch, font=font)
        gw = bb[2] - bb[0]
        gh = bb[3] - bb[1]
        draw.text(((cell_w - gw) * 0.5 - bb[0], (cell_h - gh) * 0.5 - bb[1]), ch, font=font, fill=255)
        atlas[ch] = np.asarray(im, dtype=np.float32) / 255.0
    return atlas


def stamp_glyph(dst: np.ndarray, mask: np.ndarray, cx: float, cy: float, r: float, g: float, b: float) -> None:
    """Fast additive stamp of a pre-rendered monospace glyph centered at (cx, cy)."""
    mh, mw = mask.shape
    x0 = int(round(cx - mw * 0.5))
    y0 = int(round(cy - mh * 0.5))
    if x0 < 0 or y0 < 0 or x0 + mw > WIDTH or y0 + mh > HEIGHT:
        cx0, cy0 = max(0, x0), max(0, y0)
        cx1, cy1 = min(WIDTH, x0 + mw), min(HEIGHT, y0 + mh)
        if cx1 <= cx0 or cy1 <= cy0:
            return
        sub = mask[cy0 - y0:cy1 - y0, cx0 - x0:cx1 - x0]
        roi = dst[cy0:cy1, cx0:cx1]
        roi[:, :, 0] += sub * r
        roi[:, :, 1] += sub * g
        roi[:, :, 2] += sub * b
        return
    roi = dst[y0:y0 + mh, x0:x0 + mw]
    roi[:, :, 0] += mask * r
    roi[:, :, 1] += mask * g
    roi[:, :, 2] += mask * b


def add_glow(dst: np.ndarray, cx: float, cy: float, radius: float, color: Tuple[float, float, float], power: float = 1.6) -> None:
    rad = max(4, int(round(radius)))
    x0, x1 = max(0, int(round(cx)) - rad), min(WIDTH, int(round(cx)) + rad + 1)
    y0, y1 = max(0, int(round(cy)) - rad), min(HEIGHT, int(round(cy)) + rad + 1)
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    d2 = ((xx - cx) ** 2 + (yy - cy) ** 2) / max(float(rad * rad), 1.0)
    win = np.clip(1.0 - d2, 0.0, 1.0)
    fall = np.exp(-d2 * power * 2.4) * (win * win)
    dst[y0:y1, x0:x1, 0] += fall * color[0]
    dst[y0:y1, x0:x1, 1] += fall * color[1]
    dst[y0:y1, x0:x1, 2] += fall * color[2]


# ---------------------------------------------------------------------------
# Precomputed ASCII Scene Assets
# ---------------------------------------------------------------------------

class AsciiVideoAssets:
    def __init__(self) -> None:
        with open(ASCII_JSON, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.cols = int(data["cols"])
        self.rows = int(data["rows"])
        self.tiers: List[str] = list(data["tiers"])
        self.pairs = np.array(data["pairs"], dtype=np.float32)

        all_chars = "".join(self.tiers) + FULL_CHARS
        # Crisp legible monospace glyph sprites
        self.atlas_rose = build_glyph_atlas(all_chars, 11, 12, 11)
        self.atlas_env = build_glyph_atlas(all_chars, 13, 15, 13)
        self.atlas_small = build_glyph_atlas(all_chars, 11, 12, 10)

        self.font_mono_card = load_font(("consolab.ttf", "courbd.ttf", "consola.ttf"), 30)
        self.font_eyebrow = load_font(("consola.ttf", "cour.ttf"), 20)
        self.font_caption = load_font(("consolab.ttf", "courbd.ttf", "consola.ttf"), 31)

        # Pure deep obsidian-burgundy radial backdrop
        yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
        nx = (xx - WIDTH * 0.5) / (WIDTH * 0.65)
        ny = (yy - HEIGHT * 0.42) / (HEIGHT * 0.55)
        glow = np.exp(-(nx * nx + ny * ny) * 1.4)
        self.bg_lin = np.stack([
            0.0005 + 0.0095 * glow,
            0.0002 + 0.0014 * glow,
            0.0007 + 0.0032 * glow,
        ], axis=-1).astype(np.float32)

        self.card_base = self._build_card_base()
        self.caption_layer = self._build_caption_layer()
        self._init_scene_grids()

        self.w2, self.h2 = WIDTH // 2, HEIGHT // 2
        self.w4, self.h4 = WIDTH // 4, HEIGHT // 4

        hdr_max = 4.2
        lut_s = np.linspace(0.0, 1.0, 256, dtype=np.float32)
        lin = (lut_s * lut_s) * hdr_max * 1.15
        aces = (lin * (2.51 * lin + 0.03)) / (lin * (2.43 * lin + 0.59) + 0.14)
        self.hdr_lut_scale = 255.0 / math.sqrt(hdr_max)
        self.tone_lut = np.clip(np.power(np.clip(aces, 0.0, 1.0), 1.0 / 2.2) * 255.0 + 0.5, 0.0, 255.0).astype(np.uint8)

    def _pick_char(self, tier: int, seed: int) -> str:
        s = self.tiers[max(0, min(len(self.tiers) - 1, tier))]
        return s[abs(seed) % len(s)]

    def _build_card_base(self) -> np.ndarray:
        im = Image.new("RGBA", (CARD_W, CARD_H), (246, 238, 222, 255))
        draw = ImageDraw.Draw(im)
        # Subtle vintage horizontal paper grain
        rng = np.random.default_rng(77)
        arr = np.asarray(im, dtype=np.float32)
        arr[:, :, :3] += rng.normal(0.0, 2.5, (CARD_H, CARD_W, 1))
        im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
        draw = ImageDraw.Draw(im)
        draw.rounded_rectangle((14, 14, CARD_W - 15, CARD_H - 15), radius=5, outline=(176, 134, 68, 190), width=2)
        draw.rounded_rectangle((24, 24, CARD_W - 25, CARD_H - 25), radius=3, outline=(176, 134, 68, 105), width=1)
        eb = "[ SANA ]"
        bb = draw.textbbox((0, 0), eb, font=self.font_eyebrow)
        draw.text(((CARD_W - (bb[2] - bb[0])) * 0.5 - bb[0], 62), eb, font=self.font_eyebrow, fill=(140, 96, 40, 230))
        dy = CARD_H - 68
        draw.line([(CARD_W * 0.22, dy), (CARD_W * 0.44, dy)], fill=(176, 134, 68, 128), width=1)
        draw.line([(CARD_W * 0.56, dy), (CARD_W * 0.78, dy)], fill=(176, 134, 68, 128), width=1)
        draw.polygon([(CARD_W * 0.5, dy - 7), (CARD_W * 0.5 + 7, dy), (CARD_W * 0.5, dy + 7), (CARD_W * 0.5 - 7, dy)],
                     fill=(172, 28, 52, 195))
        return np.asarray(im, dtype=np.uint8)

    def _build_caption_layer(self) -> np.ndarray:
        cw, ch = 980, 200
        im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        sh = Image.new("L", (cw, ch), 0)
        sd = ImageDraw.Draw(sh)
        td = ImageDraw.Draw(im)
        lines = [
            "“Sana tek bir şey verebilseydim,",
            "kendini benim gözümden görmeni sağlardım.”",
        ]
        y = 32
        for line in lines:
            bb = td.textbbox((0, 0), line, font=self.font_caption)
            lw = bb[2] - bb[0]
            tx = (cw - lw) * 0.5 - bb[0]
            sd.text((tx, y), line, font=self.font_caption, fill=230)
            td.text((tx, y), line, font=self.font_caption, fill=(248, 232, 196, 255))
            y += 58
        sh = sh.filter(ImageFilter.GaussianBlur(radius=7.0))
        gl = sh.filter(ImageFilter.GaussianBlur(radius=12.0))
        rgb = np.asarray(im, dtype=np.float32) / 255.0
        return np.stack([
            rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2], rgb[:, :, 3],
            np.asarray(sh, dtype=np.float32) / 255.0,
            np.asarray(gl, dtype=np.float32) / 255.0,
        ], axis=-1)

    def _init_scene_grids(self) -> None:
        rng = np.random.default_rng(2027)

        # 1. Background Matrix star-glyphs
        ns = 175
        self.bg_x = rng.uniform(16, WIDTH - 16, ns)
        self.bg_y = rng.uniform(16, HEIGHT - 16, ns)
        self.bg_p = rng.uniform(0, 2 * math.pi, ns)
        self.bg_f = rng.uniform(0.8, 2.2, ns)
        self.bg_a = rng.uniform(0.08, 0.34, ns)
        self.bg_gold = rng.random(ns) < 0.45
        self.bg_seed = rng.integers(0, 500, ns)

        # 2. Drifting crimson ASCII petals
        self.n_petals = 24
        self.pet_x0 = rng.uniform(20, WIDTH - 20, self.n_petals)
        self.pet_y0 = rng.uniform(-120, HEIGHT, self.n_petals)
        self.pet_vy = rng.uniform(46, 94, self.n_petals)
        self.pet_p = rng.uniform(0, 2 * math.pi, self.n_petals)
        self.pet_a = rng.uniform(0.28, 0.62, self.n_petals)

        # 3. Woven silver/platinum ASCII envelope grid
        e_cols, e_rows = 60, 35
        self.env_pocket = []
        self.env_flap = []
        for r in range(e_rows):
            v = r / (e_rows - 1)
            for c in range(e_cols):
                u = c / (e_cols - 1)
                seed = (r * 73 + c * 37) & 0xFF
                dist_l = abs(v - u * 1.05)
                dist_r = abs(v - (1 - u) * 1.05)
                dist_b = abs((1 - v) - (1 - abs(u - 0.5) * 2.0) * 0.56)
                is_edge = r == 0 or r == e_rows - 1 or c == 0 or c == e_cols - 1
                on_bot = v > 0.44 + abs(u - 0.5) * 1.12
                on_l = u < 0.5 and v > u * 0.92
                on_r = u >= 0.5 and v > (1 - u) * 0.92
                shade = 0.42
                if on_bot:
                    shade = 0.64 - (v - 0.44) * 0.22
                elif on_l:
                    shade = 0.52 - u * 0.14
                elif on_r:
                    shade = 0.48 - (1 - u) * 0.14
                if is_edge or dist_b < 0.032:
                    shade = 0.95
                elif dist_l < 0.025 or dist_r < 0.025:
                    shade = 0.80
                shade = max(0.18, min(1.0, shade + (0.06 if (c + r) % 2 else -0.04)))
                tier = min(9, max(1, int(round(shade * 8.4))))
                self.env_pocket.append((u, v, shade, tier, seed, is_edge or dist_b < 0.028))

                flap_half = (1.0 - v / 0.58) * 0.5
                if v <= 0.58 and abs(u - 0.5) <= flap_half + 0.012:
                    on_fe = v < 0.025 or abs(abs(u - 0.5) - flap_half) < 0.024
                    fs = 0.98 if on_fe else (0.70 - v * 0.34 + (0.06 if (c * 3 + r) % 3 == 0 else -0.04))
                    ft = min(9, max(2, int(round(fs * 8.6))))
                    self.env_flap.append((u, v, fs, ft, seed + 19, on_fe))

        # 4. 3D Sculpted Crimson ASCII Heart Seal
        self.heart = []
        h_cols, h_rows = 21, 17
        for r in range(h_rows):
            ny = 1.25 - (r / (h_rows - 1)) * 2.45
            for c in range(h_cols):
                nx = (c / (h_cols - 1)) * 2.6 - 1.3
                eq = (nx * nx + ny * ny - 1.0) ** 3 - nx * nx * (ny ** 3)
                if eq > 0.0:
                    continue
                r2 = min(1.0, nx * nx * 0.55 + ny * ny * 0.55)
                nz = math.sqrt(max(0.0, 1.0 - r2))
                diff = max(0.0, nx * -0.42 + ny * 0.48 + nz * 0.78)
                spec = max(0.0, nx * -0.35 + ny * 0.45 + nz * 0.85) ** 14
                lum = min(1.0, 0.28 + diff * 0.68 + spec * 0.85)
                tier = min(9, max(2, int(round(lum * 9.0))))
                seam_x = math.sin(r * 1.4) * 0.09
                side = -1.0 if nx < seam_x else 1.0
                self.heart.append((nx, ny, lum, tier, spec, side, r * 31 + c * 17))

        # 5. Wax-seal shatter ASCII sparks (140 ruby + gold)
        n_sp = 140
        ang = rng.uniform(0, 2 * math.pi, n_sp)
        spd = rng.uniform(120, 560, n_sp)
        self.sp_vx = np.cos(ang) * spd
        self.sp_vy = np.sin(ang) * spd - 90.0
        self.sp_life = rng.uniform(0.65, 1.25, n_sp)
        self.sp_gold = rng.random(n_sp) < 0.48
        self.sp_ch = [FULL_CHARS[int(i)] for i in rng.integers(0, len(FULL_CHARS), n_sp)]

        # 6. Precomputed morph source & swirl parameters for all ASCII rose cells
        n_r = self.pairs.shape[0]
        from_card = (np.arange(n_r) % 2 == 0)
        self.m_sx = np.where(
            from_card,
            WIDTH * 0.5 + rng.uniform(-CARD_W * 0.48, CARD_W * 0.48, n_r),
            WIDTH * 0.5 + rng.uniform(-ENV_W * 0.48, ENV_W * 0.48, n_r),
        )
        self.m_sy = np.where(
            from_card,
            (ENV_Y0 - 110) + rng.uniform(-CARD_H * 0.48, CARD_H * 0.48, n_r),
            (ENV_Y0 + ENV_H * 0.5) + rng.uniform(-ENV_H * 0.48, ENV_H * 0.48, n_r),
        )
        self.m_gold = np.where(from_card, rng.random(n_r) < 0.72, rng.random(n_r) < 0.32)
        self.m_swirl = np.where(np.arange(n_r) % 3 == 0, -1.0, 1.0) * rng.uniform(1.8, 4.2, n_r)
        self.m_spread = rng.uniform(55.0, 175.0, n_r)
        self.m_delay = rng.uniform(0.0, 0.38, n_r)
        self.m_dur = rng.uniform(1.55, 2.20, n_r)
        self.r_phase = rng.uniform(0.0, 2.0 * math.pi, n_r)
        self.r_flicker = rng.uniform(1.2, 3.6, n_r)
        dx = self.pairs[:, 6] - self.cols * 0.5
        dy = self.pairs[:, 7] - self.rows * 0.28
        dist = np.hypot(dx, dy)
        self.r_delay = np.clip(dist / (self.cols * 0.75) * 0.42, 0.0, 0.45) * np.where(self.pairs[:, 7] < self.rows * 0.52, 1.0, 0.15)


# ---------------------------------------------------------------------------
# Frame Renderer
# ---------------------------------------------------------------------------

def _blend_rgba_linear(dst: np.ndarray, rgba: np.ndarray, x: int, y: int, opacity: float = 1.0) -> None:
    if opacity <= 0.005:
        return
    sh, sw = rgba.shape[:2]
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(WIDTH, x + sw), min(HEIGHT, y + sh)
    if x1 <= x0 or y1 <= y0:
        return
    sub = rgba[y0 - y:y1 - y, x0 - x:x1 - x]
    a = (sub[:, :, 3:4].astype(np.float32) / 255.0) * opacity
    lin = np.power(sub[:, :, :3].astype(np.float32) / 255.0, 2.2)
    dst[y0:y1, x0:x1] = dst[y0:y1, x0:x1] * (1.0 - a) + lin * a


def render_frame(t: float, a: AsciiVideoAssets) -> np.ndarray:
    hdr = a.bg_lin.copy()

    # 1. Background Matrix star-glyphs
    tick_id = int(t * 2.5)
    for i in range(a.bg_x.size):
        alpha = float(a.bg_a[i] * (0.5 + 0.5 * math.sin(t * a.bg_f[i] + a.bg_p[i])))
        ch = MATRIX_DIGITS[(int(a.bg_seed[i]) + (tick_id if (i + tick_id) % 19 == 0 else 0)) % len(MATRIX_DIGITS)]
        mask = a.atlas_small[ch]
        if a.bg_gold[i]:
            stamp_glyph(hdr, mask, a.bg_x[i], a.bg_y[i], alpha * 0.95, alpha * 0.72, alpha * 0.34)
        else:
            stamp_glyph(hdr, mask, a.bg_x[i], a.bg_y[i], alpha * 0.85, alpha * 0.42, alpha * 0.52)

    # 2. Drifting crimson ASCII petals
    for i in range(a.n_petals):
        py = (a.pet_y0[i] + t * a.pet_vy[i]) % (HEIGHT + 120) - 60
        px = a.pet_x0[i] + math.sin(t * 0.9 + a.pet_p[i]) * 42.0
        al = float(a.pet_a[i])
        r, g, b = 0.78 * al, 0.04 * al, 0.14 * al
        stamp_glyph(hdr, a.atlas_small["@"], px, py - 9, r, g, b)
        stamp_glyph(hdr, a.atlas_small["#"], px - 8, py, r * 0.9, g, b)
        stamp_glyph(hdr, a.atlas_small["&"], px + 8, py, r * 0.9, g, b)
        stamp_glyph(hdr, a.atlas_small["*"], px, py + 9, r * 0.7, g, b)

    # 3. Shimmering Silver ASCII Envelope + 3D Crimson ASCII Heart + Cream Letter
    if t < T_MORPH_START:
        float_y = math.sin(t * 1.55) * 9.0 if t < T_CRACK else 0.0
        ey0 = ENV_Y0 + float_y
        add_glow(hdr, WIDTH * 0.5, ey0 + ENV_H * 0.5, 420, (0.12, 0.012, 0.028), power=1.5)

        flap_u = ease_in_out_cubic((t - T_OPEN) / 0.95) if t >= T_OPEN else 0.0
        cos_f = math.cos(flap_u * math.pi)
        env_tick = int(t * 3.0)

        # Open flap (behind letter)
        if cos_f < 0.0:
            for u, v, fs, ft, seed, is_gold in a.env_flap:
                px = ENV_X0 + u * ENV_W
                py = ey0 + (v * ENV_H) * cos_f
                ch = a._pick_char(ft, seed + (env_tick if (seed + env_tick) % 23 == 0 else 0))
                m = a.atlas_env[ch]
                if is_gold:
                    stamp_glyph(hdr, m, px, py, fs * 0.78, fs * 0.58, fs * 0.25)
                else:
                    s = fs * 0.34
                    stamp_glyph(hdr, m, px, py, s, s * 0.96, s * 0.94)

        # Rising cream letter card (starts cleanly after flap clears)
        if t >= T_OPEN + 0.35:
            slide_u = ease_out_cubic((t - (T_OPEN + 0.35)) / 1.00)
            card_x = (WIDTH - CARD_W) // 2
            card_y = int(round(ey0 + 24 - slide_u * 412.0))
            cim = Image.fromarray(a.card_base.copy())
            if t >= T_TYPE_START:
                tp = clamp01((t - T_TYPE_START) / (T_TYPE_END - T_TYPE_START))
                n_ch = int(round(tp * len(MESSAGE)))
                shown = MESSAGE[:n_ch]
                lines_now = shown.split("\n")
                cdraw = ImageDraw.Draw(cim)
                ly = 148
                for idx_l, ln in enumerate(lines_now):
                    bb = cdraw.textbbox((0, 0), ln, font=a.font_mono_card)
                    lw = bb[2] - bb[0]
                    tx = (CARD_W - lw) * 0.5 - bb[0]
                    cdraw.text((tx, ly), ln, font=a.font_mono_card, fill=(18, 8, 6, 255))
                    if idx_l == len(lines_now) - 1 and n_ch < len(MESSAGE) and (int(t * 3.4) % 2 == 0):
                        cdraw.rectangle((tx + lw + 4, ly + 3, tx + lw + 8, ly + 31), fill=(180, 22, 48, 255))
                    ly += 58
            _blend_rgba_linear(hdr, np.asarray(cim, dtype=np.uint8), card_x, card_y, 0.96)

        # Woven silver ASCII envelope pocket (dimmed slightly so gold seams & ruby heart pop)
        for u, v, shade, tier, seed, is_gold in a.env_pocket:
            px = ENV_X0 + u * ENV_W
            py = ey0 + v * ENV_H
            ch = a._pick_char(tier, seed + (env_tick if (seed + env_tick) % 29 == 0 else 0))
            m = a.atlas_env[ch]
            shimmer = 0.88 + 0.12 * math.sin(t * 2.5 + seed * 0.2)
            lum = shade * shimmer
            if is_gold:
                stamp_glyph(hdr, m, px, py, lum * 0.88, lum * 0.64, lum * 0.26)
            else:
                s = (lum ** 1.25) * 0.36
                stamp_glyph(hdr, m, px, py, s * 1.00, s * 0.96, s * 0.95)

        # Closed triangular ASCII flap
        if cos_f >= 0.0:
            for u, v, fs, ft, seed, is_gold in a.env_flap:
                px = ENV_X0 + u * ENV_W
                py = ey0 + (v * ENV_H) * cos_f
                ch = a._pick_char(ft, seed + (env_tick if (seed + env_tick) % 23 == 0 else 0))
                m = a.atlas_env[ch]
                shimmer = 0.90 + 0.10 * math.sin(t * 2.8 + seed * 0.17)
                lum = fs * shimmer
                if is_gold:
                    stamp_glyph(hdr, m, px, py, lum * 0.90, lum * 0.68, lum * 0.28)
                else:
                    s = (lum ** 1.20) * 0.42
                    stamp_glyph(hdr, m, px, py, s * 1.00, s * 0.97, s * 0.96)

        # 3D Ruby ASCII Heart Seal with dark backing cutout so ruby glyphs pop cleanly
        if t < T_CRACK + 0.65:
            crack_u = ease_out_cubic((t - T_CRACK) / 0.65) if t >= T_CRACK else 0.0
            pulse = 0.88 + 0.18 * math.sin(t * 2.8) if t < T_CRACK else 1.0
            scx = WIDTH * 0.5
            scy = ey0 + ENV_H * 0.55
            if t < T_CRACK + 0.15:
                cut_env = 1.0 - max(0.0, (t - T_CRACK) / 0.15)
                rad_c = 112
                x0c, x1c = max(0, int(scx) - rad_c), min(WIDTH, int(scx) + rad_c)
                y0c, y1c = max(0, int(scy) - rad_c), min(HEIGHT, int(scy) + rad_c)
                yyc, xxc = np.mgrid[y0c:y1c, x0c:x1c].astype(np.float32)
                d2c = ((xxc - scx) ** 2 + (yyc - scy) ** 2) / float(rad_c * rad_c)
                mask_c = np.exp(-d2c * 2.2) * (0.94 * cut_env)
                hdr[y0c:y1c, x0c:x1c] *= (1.0 - mask_c[:, :, None])
            add_glow(hdr, scx, scy, 134, (0.30 * (1 - crack_u) * pulse, 0.014 * (1 - crack_u), 0.036 * (1 - crack_u)), power=1.7)
            h_scale = 76.0
            for nx, ny, lum, tier, spec, side, seed in a.heart:
                sx = scx + nx * h_scale + side * crack_u * 135.0
                sy = scy - ny * h_scale + crack_u * 48.0
                fade = (1.0 - crack_u) * pulse
                if fade <= 0.02:
                    continue
                ch = a._pick_char(tier, seed + (env_tick if (seed + env_tick) % 13 == 0 else 0))
                r = (0.45 + lum * 1.10 + spec * 0.75) * fade
                g = (0.01 + lum * 0.04 + spec * 0.42) * fade
                b = (0.02 + lum * 0.08 + spec * 0.46) * fade
                stamp_glyph(hdr, a.atlas_env[ch], sx, sy, r, g, b)

    # 4. ASCII wax-seal crack sparks
    if T_CRACK <= t < T_CRACK + 1.25:
        ag = t - T_CRACK
        for i in range(a.sp_life.size):
            if ag >= a.sp_life[i]:
                continue
            sx = WIDTH * 0.5 + a.sp_vx[i] * ag
            sy = (ENV_Y0 + ENV_H * 0.55) + a.sp_vy[i] * ag + 210.0 * ag * ag
            fade = ((1.0 - ag / a.sp_life[i]) ** 1.45) * 1.45
            m = a.atlas_small[a.sp_ch[i]]
            if a.sp_gold[i]:
                stamp_glyph(hdr, m, sx, sy, fade * 1.2, fade * 0.85, fade * 0.35)
            else:
                stamp_glyph(hdr, m, sx, sy, fade * 1.2, fade * 0.14, fade * 0.24)

    # 5. Matrix-ASCII Vortex Morph (Envelope & Letter -> ASCII Rosebud)
    if T_MORPH_START <= t < T_UNFURL_START:
        local_t = t - T_MORPH_START
        u_arr = np.clip((local_t - a.m_delay) / a.m_dur, 0.0, 1.0)
        e_arr = np.where(u_arr < 0.5, 4.0 * u_arr ** 3, 1.0 - ((-2.0 * u_arr + 2.0) ** 3) / 2.0)
        arc_arr = np.sin(e_arr * math.pi)
        ang_arr = a.m_swirl * arc_arr
        p = a.pairs
        mt = int(t * 9.0)
        for i in range(p.shape[0]):
            e = float(e_arr[i])
            arc = float(arc_arr[i])
            ang = float(ang_arr[i])
            sx, sy = float(a.m_sx[i]), float(a.m_sy[i])
            tx = ROSE_X0 + (float(p[i, 0]) / (a.cols - 1)) * ROSE_BOX_W
            ty = ROSE_Y0 + (float(p[i, 1]) / (a.rows - 1)) * ROSE_BOX_H
            cx, cy = (sx + tx) * 0.5, (sy + ty) * 0.5
            bx, by = sx + (tx - sx) * e, sy + (ty - sy) * e
            ca, sa = math.cos(ang), math.sin(ang)
            x = (bx - cx) * ca - (by - cy) * sa + cx + math.sin(ang * 1.3) * float(a.m_spread[i]) * arc * 0.35
            y = (bx - cx) * sa + (by - cy) * ca + cy - arc * 48.0

            sr, sg, sb = (0.98, 0.78, 0.36) if a.m_gold[i] else (0.72, 0.60, 0.62)
            tr = (float(p[i, 2]) / 255.0) ** 2.1
            tg = (float(p[i, 3]) / 255.0) ** 2.1
            tb = (float(p[i, 4]) / 255.0) ** 2.1
            r = sr + (tr - sr) * e
            g = sg + (tg - sg) * e
            b = sb + (tb - sb) * e
            tier = int(p[i, 5])
            ch = a._pick_char(tier, i * 17 + (mt if u_arr[i] < 0.85 else 0))
            stamp_glyph(hdr, a.atlas_rose[ch], x, y, r * 1.15, g * 1.15, b * 1.15)

    # 6. ASCII Rosebud -> Full-Bloom Living Matrix Crimson Rose
    if t >= T_UNFURL_START:
        float_y = math.sin(t * 1.3) * 8.0
        pulse = 0.85 + 0.15 * math.sin(t * 1.9)
        add_glow(hdr, WIDTH * 0.5, ROSE_Y0 + ROSE_BOX_H * 0.30 + float_y, 440,
                 (0.14 * pulse, 0.012 * pulse, 0.032 * pulse), power=1.45)

        p = a.pairs
        mt = t * 1.8
        for i in range(p.shape[0]):
            if t < T_UNFURL_END:
                u = ease_in_out_cubic(((t - T_UNFURL_START) - float(a.r_delay[i])) / 1.85)
            else:
                u = 1.0
            gc = float(p[i, 0]) + (float(p[i, 6]) - float(p[i, 0])) * u
            gr = float(p[i, 1]) + (float(p[i, 7]) - float(p[i, 1])) * u
            x = ROSE_X0 + (gc / (a.cols - 1)) * ROSE_BOX_W
            y = ROSE_Y0 + (gr / (a.rows - 1)) * ROSE_BOX_H + float_y

            cr = float(p[i, 2]) + (float(p[i, 8]) - float(p[i, 2])) * u
            cg = float(p[i, 3]) + (float(p[i, 9]) - float(p[i, 3])) * u
            cb = float(p[i, 4]) + (float(p[i, 10]) - float(p[i, 4])) * u
            r = (cr / 255.0) ** 2.05
            g = (cg / 255.0) ** 2.05
            b = (cb / 255.0) ** 2.05

            # Upward Matrix shimmer wave breathing through the living code rose
            wave = math.sin((gr / a.rows) * 10.0 - t * 2.9 + float(a.r_phase[i]) * 0.15)
            wb = (wave - 0.70) / 0.30 if wave > 0.70 else 0.0
            tier = int(p[i, 11] if u > 0.5 else p[i, 5])
            shift = int(mt * float(a.r_flicker[i])) if (wb > 0.0 or (i + int(t * 10)) % 47 == 0) else 0
            ch = a._pick_char(tier, i * 13 + shift)

            gain = 1.18 + wb * 0.65
            stamp_glyph(hdr, a.atlas_rose[ch], x, y, r * gain + wb * 0.12, g * gain + wb * 0.03, b * gain + wb * 0.04)

        # Glowing whisper caption below the bloomed ASCII rose
        if t >= T_UNFURL_END - 0.35:
            cap_a = ease_out_cubic((t - (T_UNFURL_END - 0.35)) / 1.05)
            c = a.caption_layer
            cw, ch_c = c.shape[1], c.shape[0]
            cx0 = (WIDTH - cw) // 2
            cy0 = int(round(1405 + (1.0 - cap_a) * 24.0))
            hdr[cy0:cy0 + ch_c, cx0:cx0 + cw] *= (1.0 - c[:, :, 4:5] * (cap_a * 0.65))
            hdr[cy0:cy0 + ch_c, cx0:cx0 + cw] += c[:, :, 5:6] * (cap_a * 0.32) * np.array([1.0, 0.78, 0.42], dtype=np.float32)
            ga = c[:, :, 3:4] * cap_a
            hdr[cy0:cy0 + ch_c, cx0:cx0 + cw] = hdr[cy0:cy0 + ch_c, cx0:cx0 + cw] * (1.0 - ga) + c[:, :, :3] * ga * 1.25

    if t > DURATION - 0.85:
        hdr *= clamp01((DURATION - t) / 0.85)

    # Restrained optical bloom preserves razor-sharp ASCII & dark cream letter ink
    is_letter = (T_OPEN + 0.25 <= t < T_MORPH_START)
    bw1 = np.float32(0.11 if is_letter else 0.24)
    bw2 = np.float32(0.07 if is_letter else 0.15)
    half = cv2.resize(hdr, (a.w2, a.h2), interpolation=cv2.INTER_AREA)
    b1 = cv2.GaussianBlur(half, (0, 0), sigmaX=3.0)
    quarter = cv2.resize(half, (a.w4, a.h4), interpolation=cv2.INTER_AREA)
    b2 = cv2.GaussianBlur(quarter, (0, 0), sigmaX=5.8)
    np.add(hdr, cv2.resize(b1, (WIDTH, HEIGHT), interpolation=cv2.INTER_LINEAR) * bw1, out=hdr)
    np.add(hdr, cv2.resize(b2, (WIDTH, HEIGHT), interpolation=cv2.INTER_LINEAR) * bw2, out=hdr)

    np.clip(hdr, 0.0, 4.2, out=hdr)
    cv2.sqrt(hdr, dst=hdr)
    q_idx = cv2.convertScaleAbs(hdr, alpha=a.hdr_lut_scale)
    return cv2.LUT(q_idx, a.tone_lut)


def render_previews(out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    assets = AsciiVideoAssets()
    for ts in (1.0, 2.75, 7.2, 9.8, 12.2, 15.2):
        t0 = time.perf_counter()
        rgb = render_frame(ts, assets)
        ms = (time.perf_counter() - t0) * 1000.0
        path = os.path.join(out_dir, f"ascii_{ts:05.2f}s.png")
        cv2.imwrite(path, cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
        print(f"  t={ts:5.2f}s -> {path} ({ms:5.1f} ms)")


def render_video(out_path: str) -> None:
    assets = AsciiVideoAssets()
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(out_path, fourcc, float(FPS), (WIDTH, HEIGHT))
    if not writer.isOpened():
        raise RuntimeError(f"Could not open VideoWriter for: {out_path}")

    print(f"Rendering {TOTAL_FRAMES} frames ({WIDTH}x{HEIGHT} @ {FPS} fps) -> {out_path}")
    t0 = time.perf_counter()
    try:
        for i in range(TOTAL_FRAMES):
            rgb = render_frame(i / float(FPS), assets)
            writer.write(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
            if (i + 1) % 50 == 0 or i + 1 == TOTAL_FRAMES:
                elapsed = time.perf_counter() - t0
                pct = (i + 1) * 100.0 / TOTAL_FRAMES
                print(f"  {i + 1:3d}/{TOTAL_FRAMES} ({pct:5.1f}%)  elapsed={elapsed:4.1f}s")
    finally:
        writer.release()
    print(f"Finished: {out_path} ({os.path.getsize(out_path) / (1024 * 1024):.2f} MB)")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Render Matrix-ASCII velvet rose MP4 video.")
    parser.add_argument("--out", type=str, default=DEFAULT_OUT, help="Output MP4 path.")
    parser.add_argument("--preview-frames", type=str, default=None, help="Save 6 PNG keyframes instead of MP4.")
    args = parser.parse_args(argv)
    if args.preview_frames:
        render_previews(args.preview_frames)
    else:
        render_video(args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
