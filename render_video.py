"""Render a luxury 1080x1920 vertical MP4 video of the interactive rose gift.

Sequence (16.5s @ 30 fps, 495 frames):
  0.0 -  2.2s : Obsidian-burgundy night, velvet petals, sealed linen envelope + wax heart
  2.2 -  3.4s : Wax heart cracks apart with ruby/gold sparks; 3D flap unfolds
  3.4 -  8.4s : Gilded cream letter rises and types the Turkish message
  8.4 - 11.2s : Letter & envelope dissolve into a 14,000-particle stardust vortex
 11.2 - 16.5s : Studio velvet rosebud blooms into full crimson rose with diamond glints

Usage:
    python render_video.py                      # Renders for_you_rose.mp4
    python render_video.py --preview-frames dir # Renders 6 PNG keyframes for QA
"""

from __future__ import annotations

import argparse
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
DURATION = 16.5
TOTAL_FRAMES = int(round(DURATION * FPS))

T_CRACK = 2.20
T_OPEN = 2.55
T_TYPE_START = 3.55
T_TYPE_END = 6.75
T_MORPH_START = 8.40
T_MORPH_END = 11.35
T_BUD_START = 10.45
T_BLOOM_START = 11.45

MESSAGE_LINES = [
    "Sana tek bir şey verebilseydim,",
    "kendini benim gözümden",
    "görmeni sağlardım.",
]
MESSAGE_FULL = "\n".join(MESSAGE_LINES)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
DEFAULT_OUT = os.path.join(BASE_DIR, "for_you_rose.mp4")

# Geometry in 1080x1920 coordinates
ENV_W, ENV_H = 740, 474
ENV_CX, ENV_CY = WIDTH // 2, 960
CARD_W, CARD_H = 668, 444
ROSE_W, ROSE_H = 820, 1094
ROSE_X0 = (WIDTH - ROSE_W) // 2
ROSE_Y0 = 268


# ---------------------------------------------------------------------------
# Helpers: easing, fonts, vector ornaments
# ---------------------------------------------------------------------------

def ease_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def ease_in_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 4.0 * x * x * x if x < 0.5 else 1.0 - ((-2.0 * x + 2.0) ** 3) / 2.0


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


def heart_polygon(cx: float, cy: float, scale: float, samples: int = 96) -> List[Tuple[float, float]]:
    pts: List[Tuple[float, float]] = []
    for i in range(samples):
        t = (i / samples) * 2.0 * math.pi
        x = 16.0 * (math.sin(t) ** 3)
        y = -(13.0 * math.cos(t) - 5.0 * math.cos(2.0 * t) - 2.0 * math.cos(3.0 * t) - math.cos(4.0 * t))
        pts.append((cx + x * scale, cy + y * scale))
    return pts


def draw_corner_filigree(draw: ImageDraw.ImageDraw, x: int, y: int, sx: int, sy: int, color: Tuple[int, int, int, int]) -> None:
    size = 38
    pts_outer = [(x, y + sy * size), (x, y + sy * 14), (x + sx * 14, y), (x + sx * size, y)]
    pts_inner = [(x + sx * 8, y + sy * size), (x + sx * 8, y + sy * 18), (x + sx * 18, y + sy * 8), (x + sx * size, y + sy * 8)]
    draw.line(pts_outer, fill=color, width=2)
    draw.line(pts_inner, fill=(color[0], color[1], color[2], int(color[3] * 0.65)), width=1)
    cx = x + sx * 13
    cy = y + sy * 13
    draw.ellipse((cx - 3, cy - 3, cx + 3, cy + 3), fill=color)


# ---------------------------------------------------------------------------
# Precomputed high-craft scene assets
# ---------------------------------------------------------------------------

class VideoAssets:
    def __init__(self) -> None:
        self.w = WIDTH
        self.h = HEIGHT

        # Fonts supporting full Turkish character set (ğ, ş, ı, İ, ö, ü, ç)
        self.font_serif_it = load_font(("georgiai.ttf", "palai.ttf", "seguisbi.ttf", "ariali.ttf"), 39)
        self.font_eyebrow = load_font(("georgia.ttf", "pala.ttf", "segoeui.ttf"), 21)
        self.font_caption = load_font(("georgiai.ttf", "palai.ttf", "seguisbi.ttf", "ariali.ttf"), 41)

        # Deep obsidian-burgundy radial background in linear float32
        self.bg_lin = self._build_background()

        # Studio velvet rose images normalized & placed in 1080x1920 linear float32
        self.rose_bloom = self._load_rose_layer(os.path.join(ASSETS_DIR, "rose_bloom.png"))
        self.rose_bud = self._load_rose_layer(os.path.join(ASSETS_DIR, "rose_bud.png"))

        # Pre-rendered envelope components (RGBA uint8)
        self.env_back_img = self._build_env_back()
        self.env_front_img = self._build_env_front()
        self.flap_outer_img = self._build_flap(inner=False)
        self.flap_inner_img = self._build_flap(inner=True)
        self.seal_left_img, self.seal_right_img = self._build_wax_seal_halves()
        self.card_base_img = self._build_letter_card_base()
        self.caption_img = self._build_caption_layer()

        # Precomputed ambient stars, bokeh, petals, wax sparks, and morph particles
        self._init_particles()

        # Downsampled bloom dimensions
        self.w2, self.h2 = WIDTH // 2, HEIGHT // 2
        self.w4, self.h4 = WIDTH // 4, HEIGHT // 4

        # Fast sqrt-indexed ACES + sRGB gamma LUT
        hdr_max = 4.5
        lut_s = np.linspace(0.0, 1.0, 256, dtype=np.float32)
        lin = (lut_s * lut_s) * hdr_max * 1.12
        aces = (lin * (2.51 * lin + 0.03)) / (lin * (2.43 * lin + 0.59) + 0.14)
        self.hdr_lut_scale = 255.0 / math.sqrt(hdr_max)
        self.tone_lut = np.clip(np.power(np.clip(aces, 0.0, 1.0), 1.0 / 2.2) * 255.0 + 0.5, 0.0, 255.0).astype(np.uint8)

    def _build_background(self) -> np.ndarray:
        yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
        nx = (xx - WIDTH * 0.5) / (WIDTH * 0.65)
        ny = (yy - HEIGHT * 0.42) / (HEIGHT * 0.55)
        d2 = nx * nx + ny * ny
        glow = np.exp(-d2 * 1.25)
        r = 0.0008 + 0.0155 * glow
        g = 0.0003 + 0.0022 * glow
        b = 0.0010 + 0.0052 * glow
        return np.stack([r, g, b], axis=-1).astype(np.float32)

    def _load_rose_layer(self, path: str) -> np.ndarray:
        im = Image.open(path).convert("RGB").resize((ROSE_W, ROSE_H), Image.Resampling.LANCZOS)
        arr = np.asarray(im, dtype=np.float32) / 255.0
        lin = np.power(np.clip(arr, 0.0, 1.0), 2.2)
        full = np.zeros((HEIGHT, WIDTH, 3), dtype=np.float32)
        full[ROSE_Y0:ROSE_Y0 + ROSE_H, ROSE_X0:ROSE_X0 + ROSE_W] = lin
        return full

    def _build_linen_texture(self, w: int, h: int, base: Tuple[int, int, int], seed: int) -> np.ndarray:
        rng = np.random.default_rng(seed)
        arr = np.empty((h, w, 3), dtype=np.float32)
        arr[:, :, 0] = base[0]
        arr[:, :, 1] = base[1]
        arr[:, :, 2] = base[2]
        # Subtle woven diagonal linen crosshatch
        yy, xx = np.mgrid[0:h, 0:w]
        weave = ((xx + yy) % 4 == 0).astype(np.float32) * 3.2 + ((xx - yy) % 4 == 0).astype(np.float32) * 2.4
        noise = rng.normal(0.0, 2.2, (h, w)).astype(np.float32)
        arr += (weave + noise)[:, :, None]
        # Soft corner vignette for rich depth
        nx = (xx - w * 0.5) / (w * 0.62)
        ny = (yy - h * 0.5) / (h * 0.62)
        vig = np.clip(1.0 - 0.34 * (nx * nx + ny * ny), 0.55, 1.0)[:, :, None]
        return np.clip(arr * vig, 0, 255).astype(np.uint8)

    def _build_env_back(self) -> np.ndarray:
        tex = self._build_linen_texture(ENV_W, ENV_H, (36, 23, 26), 101)
        im = Image.fromarray(tex).convert("RGBA")
        draw = ImageDraw.Draw(im)
        draw.rounded_rectangle((1, 1, ENV_W - 2, ENV_H - 2), radius=10, outline=(228, 196, 130, 115), width=2)
        draw.rounded_rectangle((8, 8, ENV_W - 9, ENV_H - 9), radius=7, outline=(228, 196, 130, 42), width=1)
        return np.asarray(im, dtype=np.uint8)

    def _build_env_front(self) -> np.ndarray:
        base = Image.new("RGBA", (ENV_W, ENV_H), (0, 0, 0, 0))
        tex_l = Image.fromarray(self._build_linen_texture(ENV_W, ENV_H, (42, 27, 30), 102)).convert("RGBA")
        tex_r = Image.fromarray(self._build_linen_texture(ENV_W, ENV_H, (38, 24, 27), 103)).convert("RGBA")
        tex_b = Image.fromarray(self._build_linen_texture(ENV_W, ENV_H, (48, 30, 34), 104)).convert("RGBA")

        mid_x = ENV_W // 2
        fold_y = int(ENV_H * 0.45)

        m_l = Image.new("L", (ENV_W, ENV_H), 0)
        ImageDraw.Draw(m_l).polygon([(0, 0), (mid_x + 12, int(ENV_H * 0.52)), (0, ENV_H)], fill=255)
        base.paste(tex_l, (0, 0), m_l)

        m_r = Image.new("L", (ENV_W, ENV_H), 0)
        ImageDraw.Draw(m_r).polygon([(ENV_W, 0), (mid_x - 12, int(ENV_H * 0.52)), (ENV_W, ENV_H)], fill=255)
        base.paste(tex_r, (0, 0), m_r)

        m_b = Image.new("L", (ENV_W, ENV_H), 0)
        ImageDraw.Draw(m_b).polygon([(0, ENV_H), (mid_x, fold_y), (ENV_W, ENV_H)], fill=255)
        base.paste(tex_b, (0, 0), m_b)

        draw = ImageDraw.Draw(base)
        # Delicate gold foil crease seams
        draw.line([(4, ENV_H - 2), (mid_x, fold_y), (ENV_W - 4, ENV_H - 2)], fill=(232, 200, 134, 128), width=2)
        draw.line([(2, 2), (mid_x, int(ENV_H * 0.52)), (ENV_W - 2, 2)], fill=(232, 200, 134, 52), width=1)
        draw.rounded_rectangle((1, 1, ENV_W - 2, ENV_H - 2), radius=10, outline=(228, 196, 130, 120), width=2)
        return np.asarray(base, dtype=np.uint8)

    def _build_flap(self, inner: bool = False) -> np.ndarray:
        fh = int(ENV_H * 0.58)
        base_col = (34, 21, 24) if inner else (56, 35, 40)
        tex = Image.fromarray(self._build_linen_texture(ENV_W, fh, base_col, 106 if inner else 105)).convert("RGBA")
        mask = Image.new("L", (ENV_W, fh), 0)
        ImageDraw.Draw(mask).polygon([(0, 0), (ENV_W, 0), (ENV_W // 2, fh - 1)], fill=255)
        out = Image.new("RGBA", (ENV_W, fh), (0, 0, 0, 0))
        out.paste(tex, (0, 0), mask)
        draw = ImageDraw.Draw(out)
        alpha_gold = 95 if inner else 160
        draw.line([(2, 1), (ENV_W // 2, fh - 2), (ENV_W - 2, 1)], fill=(234, 202, 138, alpha_gold), width=2)
        return np.asarray(out, dtype=np.uint8)

    def _build_wax_seal_halves(self) -> Tuple[np.ndarray, np.ndarray]:
        sz = 220
        yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32)
        cx, cy = sz * 0.5, sz * 0.48
        pts = heart_polygon(cx, cy, 4.9, samples=120)
        mask_im = Image.new("L", (sz, sz), 0)
        ImageDraw.Draw(mask_im).polygon(pts, fill=255)
        mask_im = mask_im.filter(ImageFilter.GaussianBlur(radius=0.8))
        alpha = np.asarray(mask_im, dtype=np.float32) / 255.0

        # 3D spherical glossy ruby wax shading
        nx = (xx - cx) / 86.0
        ny = (yy - cy) / 82.0
        r2 = np.clip(nx * nx + ny * ny, 0.0, 1.0)
        nz = np.sqrt(np.clip(1.0 - r2 * 0.85, 0.0, 1.0))

        lx, ly, lz = -0.36, -0.44, 0.82
        diff = np.clip(nx * lx + ny * ly + nz * lz, 0.0, 1.0)
        hx, hy, hz = lx, ly, lz + 1.0
        hnorm = math.sqrt(hx * hx + hy * hy + hz * hz)
        spec = np.clip((nx * hx + ny * hy + nz * hz) / hnorm, 0.0, 1.0) ** 28

        r = np.clip(58.0 + diff * 165.0 + spec * 245.0, 0, 255)
        g = np.clip(4.0 + diff * 22.0 + spec * 205.0, 0, 255)
        b = np.clip(14.0 + diff * 42.0 + spec * 212.0, 0, 255)

        # Jagged vertical crack split seam
        seam_l = [(0, 0), (cx, 0), (cx - 6, sz * 0.22), (cx + 7, sz * 0.41),
                  (cx - 8, sz * 0.59), (cx + 6, sz * 0.78), (cx - 4, sz), (0, sz)]
        seam_r = [(cx, 0), (sz, 0), (sz, sz), (cx - 4, sz), (cx + 6, sz * 0.78),
                  (cx - 8, sz * 0.59), (cx + 7, sz * 0.41), (cx - 6, sz * 0.22)]

        ml = Image.new("L", (sz, sz), 0)
        ImageDraw.Draw(ml).polygon(seam_l, fill=255)
        mr = Image.new("L", (sz, sz), 0)
        ImageDraw.Draw(mr).polygon(seam_r, fill=255)

        full = np.stack([r, g, b, alpha * 255.0], axis=-1).astype(np.uint8)
        left = full.copy()
        left[:, :, 3] = (left[:, :, 3].astype(np.float32) * (np.asarray(ml, dtype=np.float32) / 255.0)).astype(np.uint8)
        right = full.copy()
        right[:, :, 3] = (right[:, :, 3].astype(np.float32) * (np.asarray(mr, dtype=np.float32) / 255.0)).astype(np.uint8)
        return left, right

    def _build_letter_card_base(self) -> np.ndarray:
        tex = self._build_linen_texture(CARD_W, CARD_H, (248, 240, 224), 201)
        im = Image.fromarray(tex).convert("RGBA")
        draw = ImageDraw.Draw(im)
        # Double antique-gold frame
        draw.rounded_rectangle((14, 14, CARD_W - 15, CARD_H - 15), radius=4, outline=(178, 138, 70, 175), width=2)
        draw.rounded_rectangle((24, 24, CARD_W - 25, CARD_H - 25), radius=2, outline=(178, 138, 70, 96), width=1)
        gold = (176, 136, 68, 190)
        draw_corner_filigree(draw, 24, 24, 1, 1, gold)
        draw_corner_filigree(draw, CARD_W - 25, 24, -1, 1, gold)
        draw_corner_filigree(draw, 24, CARD_H - 25, 1, -1, gold)
        draw_corner_filigree(draw, CARD_W - 25, CARD_H - 25, -1, -1, gold)

        # Eyebrow header with crisp drawn antique-gold diamonds (avoids missing font glyph)
        eb = "SANA"
        bb = draw.textbbox((0, 0), eb, font=self.font_eyebrow)
        ew = bb[2] - bb[0]
        eh = bb[3] - bb[1]
        ex_c = (CARD_W - ew) * 0.5 - bb[0]
        ey_c = 66
        draw.text((ex_c, ey_c), eb, font=self.font_eyebrow, fill=(132, 88, 32, 240))
        cy_d = ey_c + bb[1] + eh * 0.5
        for dx_d in (CARD_W * 0.5 - ew * 0.5 - 24, CARD_W * 0.5 + ew * 0.5 + 24):
            draw.polygon([(dx_d, cy_d - 6), (dx_d + 6, cy_d), (dx_d, cy_d + 6), (dx_d - 6, cy_d)],
                         fill=(164, 118, 48, 220))

        # Ornamental bottom divider
        dy = CARD_H - 78
        draw.line([(CARD_W * 0.24, dy), (CARD_W * 0.45, dy)], fill=(176, 136, 68, 128), width=1)
        draw.line([(CARD_W * 0.55, dy), (CARD_W * 0.76, dy)], fill=(176, 136, 68, 128), width=1)
        draw.polygon([(CARD_W * 0.5, dy - 7), (CARD_W * 0.5 + 7, dy), (CARD_W * 0.5, dy + 7), (CARD_W * 0.5 - 7, dy)],
                     fill=(168, 36, 58, 175))
        return np.asarray(im, dtype=np.uint8)

    def _build_caption_layer(self) -> np.ndarray:
        cw, ch = 960, 210
        im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        shadow = Image.new("L", (cw, ch), 0)
        sd = ImageDraw.Draw(shadow)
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
            sd.text((tx, y), line, font=self.font_caption, fill=220)
            td.text((tx, y), line, font=self.font_caption, fill=(250, 234, 200, 255))
            y += 62

        shadow = shadow.filter(ImageFilter.GaussianBlur(radius=8.0))
        glow = shadow.filter(ImageFilter.GaussianBlur(radius=14.0))
        out = np.asarray(im, dtype=np.float32) / 255.0
        sh_arr = np.asarray(shadow, dtype=np.float32) / 255.0
        gl_arr = np.asarray(glow, dtype=np.float32) / 255.0
        return np.stack([out[:, :, 0], out[:, :, 1], out[:, :, 2], out[:, :, 3], sh_arr, gl_arr], axis=-1)

    def _init_particles(self) -> None:
        rng = np.random.default_rng(2027)

        # Distant stars
        n_stars = 220
        self.star_x = rng.integers(0, WIDTH, size=n_stars)
        self.star_y = rng.integers(0, HEIGHT, size=n_stars)
        self.star_b = (rng.random(n_stars) ** 2.4 * 0.65 + 0.08).astype(np.float32)
        self.star_p = rng.uniform(0, 2 * math.pi, size=n_stars).astype(np.float32)
        self.star_f = rng.uniform(0.9, 2.4, size=n_stars).astype(np.float32)
        self.star_gold = (rng.random(n_stars) < 0.45)

        # Floating golden & crimson bokeh dust
        n_dust = 56
        self.dust_x0 = rng.uniform(0, WIDTH, n_dust).astype(np.float32)
        self.dust_y0 = rng.uniform(0, HEIGHT, n_dust).astype(np.float32)
        self.dust_vy = rng.uniform(18, 48, n_dust).astype(np.float32)
        self.dust_p = rng.uniform(0, 2 * math.pi, n_dust).astype(np.float32)
        self.dust_gold = rng.random(n_dust) < 0.68

        # Drifting velvet ruby petals
        self.n_petals = 22
        self.pet_x0 = rng.uniform(0, WIDTH, self.n_petals).astype(np.float32)
        self.pet_y0 = rng.uniform(-200, HEIGHT, self.n_petals).astype(np.float32)
        self.pet_vy = rng.uniform(44, 88, self.n_petals).astype(np.float32)
        self.pet_sz = rng.uniform(12, 23, self.n_petals).astype(np.float32)
        self.pet_rot = rng.uniform(0, 2 * math.pi, self.n_petals).astype(np.float32)
        self.pet_vrot = rng.uniform(-1.8, 1.8, self.n_petals).astype(np.float32)
        self.pet_flip = rng.uniform(0, 2 * math.pi, self.n_petals).astype(np.float32)

        # Wax-seal shatter sparks (140 ruby + gold)
        n_sp = 140
        ang = rng.uniform(0, 2 * math.pi, n_sp)
        spd = rng.uniform(110, 560, n_sp)
        self.sp_vx = (np.cos(ang) * spd).astype(np.float32)
        self.sp_vy = (np.sin(ang) * spd - 90.0).astype(np.float32)
        self.sp_life = rng.uniform(0.65, 1.25, n_sp).astype(np.float32)
        self.sp_gold = rng.random(n_sp) < 0.48

        # Stardust vortex morph particles sampled from real studio rose_bloom.png
        bloom_srgb = np.power(np.clip(self.rose_bloom[ROSE_Y0:ROSE_Y0 + ROSE_H, ROSE_X0:ROSE_X0 + ROSE_W], 0.0, 1.0), 1.0 / 2.2)
        lum = 0.299 * bloom_srgb[:, :, 0] + 0.587 * bloom_srgb[:, :, 1] + 0.114 * bloom_srgb[:, :, 2]
        ys, xs = np.where(lum > 0.065)
        w = lum[ys, xs].astype(np.float64)
        w /= w.sum()
        n_morph = min(14500, len(xs))
        pick = rng.choice(len(xs), size=n_morph, replace=False, p=w)

        self.m_tx = (ROSE_X0 + xs[pick]).astype(np.float32)
        self.m_ty = (ROSE_Y0 + ys[pick]).astype(np.float32)
        self.m_tr = self.rose_bloom[self.m_ty.astype(np.int32), self.m_tx.astype(np.int32), 0].astype(np.float32)
        self.m_tg = self.rose_bloom[self.m_ty.astype(np.int32), self.m_tx.astype(np.int32), 1].astype(np.float32)
        self.m_tb = self.rose_bloom[self.m_ty.astype(np.int32), self.m_tx.astype(np.int32), 2].astype(np.float32)

        # Source positions evenly spread across the open letter card & envelope body
        from_card = np.arange(n_morph) % 2 == 0
        self.m_sx = np.where(
            from_card,
            ENV_CX + rng.uniform(-CARD_W * 0.48, CARD_W * 0.48, n_morph),
            ENV_CX + rng.uniform(-ENV_W * 0.48, ENV_W * 0.48, n_morph),
        ).astype(np.float32)
        self.m_sy = np.where(
            from_card,
            (ENV_CY - 220) + rng.uniform(-CARD_H * 0.48, CARD_H * 0.48, n_morph),
            ENV_CY + rng.uniform(-ENV_H * 0.46, ENV_H * 0.46, n_morph),
        ).astype(np.float32)

        is_gold = np.where(from_card, rng.random(n_morph) < 0.72, rng.random(n_morph) < 0.36)
        self.m_sr = np.where(is_gold, 1.15, 0.75).astype(np.float32)
        self.m_sg = np.where(is_gold, 0.88, 0.32).astype(np.float32)
        self.m_sb = np.where(is_gold, 0.42, 0.36).astype(np.float32)

        self.m_cx = (self.m_sx + self.m_tx) * 0.5
        self.m_cy = (self.m_sy + self.m_ty) * 0.5
        self.m_ang = (np.where(np.arange(n_morph) % 3 == 0, -1.0, 1.0) * rng.uniform(1.8, 4.4, n_morph)).astype(np.float32)
        self.m_spread = rng.uniform(45.0, 185.0, n_morph).astype(np.float32)
        self.m_delay = rng.uniform(0.0, 0.38, n_morph).astype(np.float32)
        self.m_dur = rng.uniform(1.65, 2.30, n_morph).astype(np.float32)

        # Diamond dewdrop glint coordinates (normalized inside ROSE_W x ROSE_H)
        self.glints = [
            (0.46, 0.23, 0.2, 2.3),
            (0.55, 0.26, 1.7, 2.7),
            (0.39, 0.30, 3.1, 2.1),
            (0.60, 0.32, 4.5, 2.6),
            (0.48, 0.35, 0.9, 3.0),
            (0.53, 0.19, 2.4, 2.5),
            (0.33, 0.56, 5.2, 1.9),
            (0.66, 0.60, 1.1, 2.2),
            (0.43, 0.39, 3.8, 2.4),
            (0.57, 0.39, 0.5, 2.8),
        ]


# ---------------------------------------------------------------------------
# Frame composer
# ---------------------------------------------------------------------------

def _blend_rgba_linear(dst: np.ndarray, rgba: np.ndarray, x: int, y: int, opacity: float = 1.0) -> None:
    """Alpha-blend an RGBA uint8 sprite onto the linear float32 HDR buffer."""
    if opacity <= 0.005:
        return
    sh, sw = rgba.shape[:2]
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(dst.shape[1], x + sw), min(dst.shape[0], y + sh)
    if x1 <= x0 or y1 <= y0:
        return
    sub = rgba[y0 - y:y1 - y, x0 - x:x1 - x]
    a = (sub[:, :, 3:4].astype(np.float32) / 255.0) * opacity
    srgb = sub[:, :, :3].astype(np.float32) / 255.0
    lin = np.power(srgb, 2.2)
    dst[y0:y1, x0:x1] = dst[y0:y1, x0:x1] * (1.0 - a) + lin * a


def _add_glow(dst: np.ndarray, cx: float, cy: float, radius: float, color: Tuple[float, float, float], power: float = 2.0) -> None:
    rad = max(4, int(round(radius)))
    x0, x1 = max(0, int(round(cx)) - rad), min(dst.shape[1], int(round(cx)) + rad + 1)
    y0, y1 = max(0, int(round(cy)) - rad), min(dst.shape[0], int(round(cy)) + rad + 1)
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    d2 = ((xx - cx) ** 2 + (yy - cy) ** 2) / max(float(rad * rad), 1.0)
    win = np.clip(1.0 - d2, 0.0, 1.0)
    fall = np.exp(-d2 * power * 2.6) * (win * win)
    dst[y0:y1, x0:x1, 0] += fall * color[0]
    dst[y0:y1, x0:x1, 1] += fall * color[1]
    dst[y0:y1, x0:x1, 2] += fall * color[2]


def _draw_diamond(dst: np.ndarray, cx: float, cy: float, rad: float, gain: float, color: Tuple[float, float, float]) -> None:
    if gain <= 0.04 or rad < 2.0:
        return
    r = int(math.ceil(rad)) + 1
    x0, x1 = max(0, int(round(cx)) - r), min(dst.shape[1], int(round(cx)) + r + 1)
    y0, y1 = max(0, int(round(cy)) - r), min(dst.shape[0], int(round(cy)) + r + 1)
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    dx = np.abs(xx - cx)
    dy = np.abs(yy - cy)
    arm_h = np.exp(-dy * 0.85) * (np.clip(1.0 - dx / rad, 0.0, 1.0) ** 1.7)
    arm_v = np.exp(-dx * 0.85) * (np.clip(1.0 - dy / rad, 0.0, 1.0) ** 1.7)
    core = np.exp(-(dx * dx + dy * dy) / max(rad * 0.35, 1.5))
    f = (arm_h * 0.9 + arm_v * 0.9 + core * 1.4) * gain
    dst[y0:y1, x0:x1, 0] += f * color[0]
    dst[y0:y1, x0:x1, 1] += f * color[1]
    dst[y0:y1, x0:x1, 2] += f * color[2]


def _splat_points(dst: np.ndarray, xs: np.ndarray, ys: np.ndarray, r: np.ndarray, g: np.ndarray, b: np.ndarray) -> None:
    if xs.size == 0:
        return
    xi = np.rint(xs).astype(np.int32)
    yi = np.rint(ys).astype(np.int32)
    mask = (xi >= 1) & (xi < WIDTH - 1) & (yi >= 1) & (yi < HEIGHT - 1)
    if not np.any(mask):
        return
    idx = yi[mask] * WIDTH + xi[mask]
    flat = dst.reshape(-1, 3)
    rv, gv, bv = r[mask], g[mask], b[mask]
    np.add.at(flat[:, 0], idx, rv)
    np.add.at(flat[:, 1], idx, gv)
    np.add.at(flat[:, 2], idx, bv)
    # Soft 2px bloom cross for luminous stardust body
    for off in (-1, 1, -WIDTH, WIDTH):
        oidx = idx + off
        np.add.at(flat[:, 0], oidx, rv * 0.42)
        np.add.at(flat[:, 1], oidx, gv * 0.42)
        np.add.at(flat[:, 2], oidx, bv * 0.42)


def render_frame(t: float, a: VideoAssets) -> np.ndarray:
    hdr = a.bg_lin.copy()

    # 1. Breathing background stars & golden dust
    tw = 0.55 + 0.45 * np.sin(t * a.star_f + a.star_p)
    sb = a.star_b * tw
    hdr[a.star_y, a.star_x, 0] += sb * np.where(a.star_gold, 1.05, 0.96)
    hdr[a.star_y, a.star_x, 1] += sb * np.where(a.star_gold, 0.86, 0.92)
    hdr[a.star_y, a.star_x, 2] += sb * np.where(a.star_gold, 0.50, 0.96)

    dy = (a.dust_y0 - t * a.dust_vy) % HEIGHT
    dx = (a.dust_x0 + np.sin(t * 0.75 + a.dust_p) * 28.0) % WIDTH
    dg = 0.14 + 0.14 * np.sin(t * 1.6 + a.dust_p)
    _splat_points(
        hdr, dx, dy,
        dg * np.where(a.dust_gold, 1.15, 0.95),
        dg * np.where(a.dust_gold, 0.85, 0.14),
        dg * np.where(a.dust_gold, 0.36, 0.24),
    )

    # 2. Drifting organic velvet ruby petals (pinched teardrop silhouette)
    petal_layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    pdraw = ImageDraw.Draw(petal_layer)
    for i in range(a.n_petals):
        py = (a.pet_y0[i] + t * a.pet_vy[i]) % (HEIGHT + 120) - 60
        px = a.pet_x0[i] + math.sin(t * 0.9 + a.pet_flip[i]) * 48.0
        rot = a.pet_rot[i] + t * a.pet_vrot[i]
        flip = max(0.32, abs(math.cos(t * 1.2 + a.pet_flip[i])))
        sz = float(a.pet_sz[i]) * 1.15
        ca, sa = math.cos(rot), math.sin(rot)
        pts = []
        for ang_i in range(16):
            th = (ang_i / 16.0) * 2.0 * math.pi
            # Taper bottom point gently & broaden upper lobe like a real rose petal
            width_mod = 0.72 + 0.28 * math.cos(th)
            lx = math.sin(th) * sz * 0.68 * width_mod
            ly = math.cos(th) * sz * flip
            pts.append((px + lx * ca - ly * sa, py + lx * sa + ly * ca))
        col = (128, 10, 30, 152) if i % 2 == 0 else (84, 6, 20, 138)
        pdraw.polygon(pts, fill=col)
    _blend_rgba_linear(hdr, np.asarray(petal_layer, dtype=np.uint8), 0, 0, opacity=0.90)

    # 3. Envelope + Wax Heart Seal + Gilded Letter (t < T_MORPH_START + 0.65)
    if t < T_MORPH_START + 0.65:
        env_opacity = 1.0 if t < T_MORPH_START else clamp01(1.0 - (t - T_MORPH_START) / 0.55)
        float_y = math.sin(t * 1.45) * 10.0 if t < T_CRACK else 0.0
        ex = ENV_CX - ENV_W // 2
        ey = int(round(ENV_CY - ENV_H // 2 + float_y))

        # Soft ruby halo underneath envelope
        _add_glow(hdr, ENV_CX, ENV_CY + float_y + 40, 420, (0.14 * env_opacity, 0.015 * env_opacity, 0.036 * env_opacity), power=1.4)

        _blend_rgba_linear(hdr, a.env_back_img, ex, ey, env_opacity)

        # Hinged triangular flap angle
        flap_u = ease_in_out_cubic((t - T_OPEN) / 0.95) if t >= T_OPEN else 0.0
        flap_ang = flap_u * math.pi  # 0 = closed downward, pi = open upward
        cos_f = math.cos(flap_ang)
        fh = a.flap_outer_img.shape[0]
        if cos_f < 0.0:
            # Flap unfolded upward (drawn behind rising letter card)
            cur_h = max(2, int(round(fh * abs(cos_f))))
            flap_s = cv2.resize(a.flap_inner_img[::-1], (ENV_W, cur_h), interpolation=cv2.INTER_LINEAR)
            _blend_rgba_linear(hdr, flap_s, ex, ey - cur_h, env_opacity)

        # Rising gilded cream letter card with live Turkish typewriter
        if t >= T_OPEN + 0.15:
            slide_u = ease_out_cubic((t - (T_OPEN + 0.15)) / 1.05)
            card_x = ENV_CX - CARD_W // 2
            card_y = int(round(ey + 20 - slide_u * 388.0))
            card_rgba = a.card_base_img.copy()

            if t >= T_TYPE_START:
                tp = clamp01((t - T_TYPE_START) / (T_TYPE_END - T_TYPE_START))
                n_chars = int(round(tp * len(MESSAGE_FULL)))
                shown = MESSAGE_FULL[:n_chars]
                lines_now = shown.split("\n")
                cim = Image.fromarray(card_rgba)
                cdraw = ImageDraw.Draw(cim)
                ly = 136
                last_cx, last_cy = CARD_W * 0.5, ly
                for ln in lines_now:
                    bb = cdraw.textbbox((0, 0), ln, font=a.font_serif_it)
                    lw = bb[2] - bb[0]
                    tx = (CARD_W - lw) * 0.5 - bb[0]
                    cdraw.text((tx, ly), ln, font=a.font_serif_it, fill=(24, 11, 9, 255))
                    last_cx = tx + lw + 5
                    last_cy = ly + 6
                    ly += 58
                # Blinking glowing cursor while typing
                if n_chars < len(MESSAGE_FULL) and (int(t * 3.2) % 2 == 0):
                    cdraw.rectangle((last_cx, last_cy, last_cx + 3, last_cy + 36), fill=(168, 22, 46, 250))
                card_rgba = np.asarray(cim, dtype=np.uint8)

            _blend_rgba_linear(hdr, card_rgba, card_x, card_y, env_opacity)

        # Front woven linen pocket folds
        _blend_rgba_linear(hdr, a.env_front_img, ex, ey, env_opacity)

        # Closed downward flap
        if cos_f >= 0.0:
            cur_h = max(2, int(round(fh * cos_f)))
            flap_s = cv2.resize(a.flap_outer_img, (ENV_W, cur_h), interpolation=cv2.INTER_LINEAR)
            _blend_rgba_linear(hdr, flap_s, ex, ey, env_opacity)

        # Sculpted 3D Ruby Wax Heart Seal (intact -> splits cleanly apart)
        seal_y = ey + int(ENV_H * 0.55) - 110
        seal_x = ENV_CX - 110
        if t < T_CRACK:
            pulse = 0.72 + 0.28 * math.sin(t * 2.8)
            _add_glow(hdr, ENV_CX, seal_y + 110, 128, (0.34 * pulse, 0.03 * pulse, 0.06 * pulse), power=1.8)
            _blend_rgba_linear(hdr, a.seal_left_img, seal_x, seal_y, env_opacity)
            _blend_rgba_linear(hdr, a.seal_right_img, seal_x, seal_y, env_opacity)
        elif t < T_CRACK + 0.85:
            cu = ease_out_cubic((t - T_CRACK) / 0.85)
            alpha_s = (1.0 - cu) ** 1.15
            dx_s = int(round(cu * 115.0))
            dy_s = int(round(cu * 48.0))
            _blend_rgba_linear(hdr, a.seal_left_img, seal_x - dx_s, seal_y + dy_s, alpha_s)
            _blend_rgba_linear(hdr, a.seal_right_img, seal_x + dx_s, seal_y + dy_s, alpha_s)

    # 4. Ruby & gold wax-seal shatter sparks
    if T_CRACK <= t < T_CRACK + 1.35:
        age = t - T_CRACK
        alive = age < a.sp_life
        if np.any(alive):
            ag = age
            sx = ENV_CX + a.sp_vx[alive] * ag
            sy = (ENV_CY + 24) + a.sp_vy[alive] * ag + 160.0 * ag * ag
            fade = ((1.0 - ag / a.sp_life[alive]) ** 1.5) * 1.9
            gold = a.sp_gold[alive]
            _splat_points(
                hdr, sx, sy,
                fade * np.where(gold, 1.35, 1.25),
                fade * np.where(gold, 1.02, 0.16),
                fade * np.where(gold, 0.45, 0.28),
            )

    # 5. Stardust vortex morph (letter -> studio velvet rose)
    if T_MORPH_START <= t < T_BLOOM_START + 1.15:
        local_t = t - T_MORPH_START
        u = np.clip((local_t - a.m_delay) / a.m_dur, 0.0, 1.0)
        e = np.where(u < 0.5, 4.0 * u * u * u, 1.0 - ((-2.0 * u + 2.0) ** 3) / 2.0)
        arc = np.sin(e * math.pi)
        ang = a.m_ang * arc
        ca, sa = np.cos(ang), np.sin(ang)
        bx = a.m_sx + (a.m_tx - a.m_sx) * e
        by = a.m_sy + (a.m_ty - a.m_sy) * e
        ox = (bx - a.m_cx) * ca - (by - a.m_cy) * sa + a.m_cx
        oy = (bx - a.m_cx) * sa + (by - a.m_cy) * ca + a.m_cy
        px = ox + np.sin(ang * 1.3) * a.m_spread * arc * 0.35
        py = oy - arc * 52.0

        rr = a.m_sr + (a.m_tr - a.m_sr) * e
        gg = a.m_sg + (a.m_tg - a.m_sg) * e
        bb = a.m_sb + (a.m_tb - a.m_sb) * e

        fade_in = np.clip(u * 3.8, 0.0, 1.0)
        fade_out = 1.0 if t < T_BLOOM_START else max(0.0, 1.0 - (t - T_BLOOM_START) / 1.10)
        env = fade_in * (0.45 + 0.55 * (1.0 - np.clip((u - 0.72) / 0.28, 0.0, 1.0))) * fade_out * 0.92
        _splat_points(hdr, px, py, rr * env, gg * env, bb * env)

    # 6. Living Studio Velvet Rose (bud -> full bloom)
    if t >= T_BUD_START:
        bud_in = ease_out_cubic((t - T_BUD_START) / 0.95)
        bloom_mix = ease_in_out_cubic((t - T_BLOOM_START) / 1.35) if t >= T_BLOOM_START else 0.0

        # Subtle deep crimson halo behind the velvet rose (preserves rich dark-ruby shadows)
        aura_p = 0.85 + 0.15 * math.sin(t * 1.9)
        _add_glow(hdr, WIDTH * 0.5, ROSE_Y0 + ROSE_H * 0.34, 460, (0.095 * bud_in * aura_p, 0.008 * bud_in, 0.022 * bud_in), power=1.4)

        if bloom_mix < 1.0:
            hdr += a.rose_bud * (bud_in * (1.0 - bloom_mix) * 0.94)
        if bloom_mix > 0.0:
            hdr += a.rose_bloom * (bud_in * bloom_mix * 0.96)

        # Gentle golden-crimson bloom flash right as the rose unfurls
        if T_BLOOM_START <= t < T_BLOOM_START + 1.35:
            ft = (t - T_BLOOM_START) / 1.35
            fenv = math.exp(-ft * 3.6) * (1.0 - ft * 0.5)
            _add_glow(hdr, WIDTH * 0.5, ROSE_Y0 + ROSE_H * 0.30, 340, (0.28 * fenv, 0.10 * fenv, 0.08 * fenv), power=1.65)

        # Twinkling 4-point diamond dewdrop glints on the velvet rose
        if bloom_mix > 0.45:
            g_env = (bloom_mix - 0.45) / 0.55
            for nx, ny, phase, freq in a.glints:
                peak = max(0.0, math.sin(t * freq + phase)) ** 5.0
                if peak > 0.08:
                    gx = ROSE_X0 + nx * ROSE_W
                    gy = ROSE_Y0 + ny * ROSE_H
                    _draw_diamond(hdr, gx, gy, 10.0 + peak * 22.0, peak * g_env * 1.35, (1.15, 0.96, 0.68))

        # Tender whisper caption below the bloomed rose
        if t >= T_BLOOM_START + 0.55:
            cap_a = ease_out_cubic((t - (T_BLOOM_START + 0.55)) / 1.05)
            cw, ch = a.caption_img.shape[1], a.caption_img.shape[0]
            cx0 = (WIDTH - cw) // 2
            cy0 = int(round(1388 + (1.0 - cap_a) * 26.0))
            c = a.caption_img
            sh = c[:, :, 4:5] * (cap_a * 0.65)
            gl = c[:, :, 5:6] * (cap_a * 0.36)
            ga = c[:, :, 3:4] * cap_a
            rgb = c[:, :, :3]
            hdr[cy0:cy0 + ch, cx0:cx0 + cw] *= (1.0 - sh)
            hdr[cy0:cy0 + ch, cx0:cx0 + cw] += gl * np.array([1.0, 0.80, 0.44], dtype=np.float32)
            hdr[cy0:cy0 + ch, cx0:cx0 + cw] = (
                hdr[cy0:cy0 + ch, cx0:cx0 + cw] * (1.0 - ga) + rgb * ga * 1.15
            )

    # Gentle closing fade out for clean looping
    if t > DURATION - 0.85:
        hdr *= clamp01((DURATION - t) / 0.85)

    # Restrained optical HDR bloom keeps cream letter ink crisp and velvet rose deep ruby
    is_letter_scene = 1.0 if (T_OPEN + 0.1 <= t < T_MORPH_START) else 0.0
    b_tight_w = np.float32(0.14 if is_letter_scene else 0.26)
    b_wide_w = np.float32(0.10 if is_letter_scene else 0.18)

    half = cv2.resize(hdr, (a.w2, a.h2), interpolation=cv2.INTER_AREA)
    b1 = cv2.GaussianBlur(half, (0, 0), sigmaX=4.0)
    quarter = cv2.resize(half, (a.w4, a.h4), interpolation=cv2.INTER_AREA)
    b2 = cv2.GaussianBlur(quarter, (0, 0), sigmaX=7.0)
    np.add(hdr, cv2.resize(b1, (WIDTH, HEIGHT), interpolation=cv2.INTER_LINEAR) * b_tight_w, out=hdr)
    np.add(hdr, cv2.resize(b2, (WIDTH, HEIGHT), interpolation=cv2.INTER_LINEAR) * b_wide_w, out=hdr)

    np.clip(hdr, 0.0, 4.5, out=hdr)
    cv2.sqrt(hdr, dst=hdr)
    q_idx = cv2.convertScaleAbs(hdr, alpha=a.hdr_lut_scale)
    return cv2.LUT(q_idx, a.tone_lut)


def render_previews(out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    assets = VideoAssets()
    for ts in (1.0, 2.8, 7.2, 9.8, 12.2, 15.0):
        t0 = time.perf_counter()
        rgb = render_frame(ts, assets)
        ms = (time.perf_counter() - t0) * 1000.0
        path = os.path.join(out_dir, f"rose_{ts:05.2f}s.png")
        cv2.imwrite(path, cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
        print(f"  t={ts:5.2f}s -> {path} ({ms:5.1f} ms)")


def render_video(out_path: str) -> None:
    assets = VideoAssets()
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
            if (i + 1) % 45 == 0 or i + 1 == TOTAL_FRAMES:
                elapsed = time.perf_counter() - t0
                pct = (i + 1) * 100.0 / TOTAL_FRAMES
                print(f"  {i + 1:3d}/{TOTAL_FRAMES} ({pct:5.1f}%)  elapsed={elapsed:4.1f}s")
    finally:
        writer.release()
    print(f"Finished: {out_path} ({os.path.getsize(out_path) / (1024 * 1024):.2f} MB)")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Render luxury velvet rose MP4 video.")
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
