"""Original InnerWorks 3D Short: The Lantern Debt (Emberharbor Lantern Bridge).

Renders at exact 9:16 540x960 in C++ z-buffer rasterizer, then upscales to 1080x1920
with native-resolution vector captions, lantern bloom, brass tag reveal, and seamless loop.
"""
import ctypes
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from engine3d import (
    FONT_BOLD, FONT_COND, LitWorld, add_radial_glow, contact_shadow, draw_caption_overlay,
    draw_character, draw_paper_lantern, draw_world_label, ease_in_out,
    ease_out, get_font, mix, norm, rig, rx, ry, rz, smooth, trans, v,
)

ROOT = Path(__file__).resolve().parents[1]
W, H = 540, 960
OUT_W, OUT_H = 1080, 1920
FPS = 30

# Poses (24 limb coordinates + drop, lean, twist)
IDLE = rig((-.34, -.02, 1.13), (-.35, -.08, .90), (.34, -.02, 1.13), (.35, -.08, .90),
           (-.13, -.02, .42), (-.15, -.02, .09), (.13, .02, .42), (.15, .04, .09))
HOLD_LANTERN = rig((-.34, -.06, 1.14), (-.32, -.16, .94), (.46, -.22, 1.16), (.56, -.44, 1.24),
                   (-.14, -.04, .42), (-.16, -.05, .09), (.14, .04, .42), (.16, .06, .09), .01, .03)
HOLD_BOTH = rig((-.38, -.20, 1.12), (-.22, -.48, 1.06), (.38, -.20, 1.12), (.22, -.48, 1.06),
                (-.14, -.04, .42), (-.16, -.04, .09), (.14, .04, .42), (.16, .05, .09), .02, .05)
GUARD = rig((-.38, -.20, 1.24), (-.22, -.48, 1.48), (.38, -.22, 1.26), (.24, -.48, 1.40),
            (-.18, -.22, .38), (-.22, -.40, .09), (.17, .22, .39), (.21, .36, .09), .09, .08, -.12)
DUCK = rig((-.46, -.14, 1.04), (-.36, -.32, .98), (.46, -.16, 1.12), (.40, -.36, 1.18),
           (-.28, -.26, .24), (-.44, -.50, .09), (.24, .22, .26), (.38, .48, .09), .30, -.34, .18)
PARRY = rig((-.38, -.08, 1.16), (-.46, -.18, 1.06), (.30, -.44, 1.38), (.22, -.82, 1.50),
            (-.20, -.30, .34), (-.24, -.54, .09), (.18, .28, .40), (.24, .50, .09), .08, .24, .26)
WIND_POLE = rig((-.40, .08, 1.28), (-.46, -.10, 1.42), (.46, .24, 1.42), (.56, .30, 1.66),
                (-.17, -.22, .38), (-.22, -.42, .09), (.18, .26, .40), (.24, .48, .09), .07, -.10, -.28)
SWING_POLE = rig((-.36, -.20, 1.18), (-.24, -.50, 1.26), (.22, -.46, 1.36), (-.14, -.82, 1.34),
                 (-.18, -.30, .34), (-.22, -.52, .09), (.18, .28, .40), (.24, .50, .09), .12, .26, .34)
RAISE_POLE = rig((-.36, -.18, 1.18), (-.26, -.44, 1.30), (.42, -.22, 1.46), (.36, -.44, 1.78),
                 (-.16, -.16, .40), (-.19, -.30, .09), (.16, .18, .40), (.20, .30, .09), .03, -.04, -.10)
RECOIL = rig((-.48, .08, 1.36), (-.62, .20, 1.52), (.48, .04, 1.38), (.66, .18, 1.58),
             (-.19, .20, .38), (-.29, .46, .09), (.22, -.14, .42), (.30, -.34, .09), .05, -.28, -.10)
CHEER = rig((-.40, -.12, 1.36), (-.46, -.28, 1.68), (.40, -.12, 1.36), (.46, -.28, 1.68),
            (-.14, -.04, .42), (-.16, -.05, .09), (.14, .04, .42), (.16, .05, .09), .0, -.05, 0.0)


def walk_pose(t, phase=0.0):
    a = math.sin(t * 6.8 + phase)
    p = IDLE.copy()
    p[24] = 0.02 * abs(math.cos(t * 6.8 + phase))
    p[13] = -0.22 * a; p[16] = -0.34 * a
    p[19] = 0.22 * a; p[22] = 0.34 * a
    p[17] = 0.09 + 0.08 * max(0.0, -a)
    p[23] = 0.09 + 0.08 * max(0.0, a)
    p[1] = 0.14 * a; p[4] = 0.22 * a
    p[7] = -0.14 * a; p[10] = -0.22 * a
    return p


# Original InnerWorks Cast
TARO = {'role': 'hero', 'skin': 'E5B982', 'coat': '27486B', 'trim': 'F4BF5F', 'hair': '3F281E', 'pants': '222D3F', 'shirt': 'EFE7D6', 'scale': 0.96}
NORI = {'role': 'nori', 'skin': 'ECC595', 'coat': 'E8A63C', 'trim': 'FCE0A2', 'hair': '262338', 'pants': '234C57', 'shirt': 'F6EFE1', 'scale': 0.80}
VEX = {'role': 'vex', 'skin': 'B79EB0', 'coat': '35264A', 'trim': 'C89643', 'hair': '221830', 'pants': '1D1629', 'shirt': '4A385E', 'scale': 1.15}
VILLAGERS = [
    {'role': 'villager', 'skin': 'D8A677', 'coat': '5D6F7E', 'trim': 'C9B899', 'hair': '2D2420', 'pants': '2B3340', 'hat': '7B4B3A', 'scale': 0.92},
    {'role': 'villager', 'skin': 'C48863', 'coat': '6D4D57', 'trim': 'DFC39D', 'hair': '1E1C28', 'pants': '2B2838', 'scale': 0.95},
    {'role': 'villager', 'skin': 'ECC8A0', 'coat': '4A6E69', 'trim': 'E5C98E', 'hair': '4B3326', 'pants': '25323A', 'hat': '3E4E5E', 'scale': 0.88},
    {'role': 'villager', 'skin': 'A87050', 'coat': '7B634A', 'trim': 'F0CFA0', 'hair': '19181E', 'pants': '2B2B36', 'scale': 0.98},
]

# Color treatments (all preserve warm readable skin tones!)
PALETTES = {
    'amber_dusk': {
        'sky_top': [24, 38, 72], 'sky_mid': [72, 74, 118], 'sky_bot': [224, 134, 88],
        'key_col': (1.06, 0.90, 0.72), 'rim_col': (0.45, 0.72, 1.05), 'ambient': 0.36,
        'water': '1E334F', 'moon': 'FFF1CE', 'lantern': 'FFD06A', 'grade': (1.03, 0.99, 0.96),
        'fog_tint': (38, 44, 72), 'accent': '#FFD166', 'stars': True,
    },
    'moonlit_jade': {
        'sky_top': [16, 40, 56], 'sky_mid': [38, 92, 108], 'sky_bot': [124, 186, 178],
        'key_col': (0.94, 1.00, 0.94), 'rim_col': (0.44, 0.92, 0.94), 'ambient': 0.37,
        'water': '143640', 'moon': 'E8FFF6', 'lantern': 'FFC45C', 'grade': (0.94, 1.02, 1.00),
        'fog_tint': (22, 54, 62), 'accent': '#8FF7E4', 'stars': True,
    },
    'crimson_ember': {
        'sky_top': [34, 20, 52], 'sky_mid': [116, 52, 82], 'sky_bot': [242, 128, 76],
        'key_col': (1.08, 0.84, 0.74), 'rim_col': (0.58, 0.62, 1.04), 'ambient': 0.35,
        'water': '2C203D', 'moon': 'FFE0B8', 'lantern': 'FFBE5C', 'grade': (1.04, 0.96, 0.96),
        'fog_tint': (54, 28, 48), 'accent': '#FFBE66', 'stars': True,
    },
}

# Alias legacy names if user passes sunset/ice/jade
PALETTE_ALIAS = {'sunset': 'amber_dusk', 'ice': 'moonlit_jade', 'jade': 'crimson_ember'}


def _pal(name: str) -> dict:
    key = PALETTE_ALIAS.get(name, name)
    return PALETTES.get(key, PALETTES['amber_dusk'])


def build_emberharbor(pal_name: str):
    """Static architecture: arched cobblestone bridge, parapets, canal water, stalls, terraced town, belltower."""
    p = _pal(pal_name)
    w = LitWorld(ambient=p['ambient'], key_col=p['key_col'], rim_col=p['rim_col'])
    # Warm practical lights from street lantern posts
    for side in (-1, 1):
        for y in (-1.4, 2.2, 5.8):
            w.add_point_light((side * 2.55, y, 2.2), p['lantern'], radius=5.2, intensity=0.52)

    # Canal water below bridge
    w.box((0, 4.0, -1.65), (28.0, 28.0, 0.25), p['water'], 0.0)
    # Subtle water shimmer planks / highlights
    rng = np.random.default_rng(7)
    for k in range(36):
        wx = float(rng.uniform(-9.0, 9.0))
        wy = float(rng.uniform(2.5, 16.0))
        ww = float(rng.uniform(0.6, 1.8))
        w.box((wx, wy, -1.50), (ww, 0.14, 0.02), '88A8BE' if pal_name == 'moonlit_jade' else 'B48C78', 0.0, emissive=0.22)

    # Solid mortar under-deck slab prevents water/horizon peeking through cobblestone seams
    w.box((0, 2.8, -0.105), (6.3, 15.2, 0.16), '2B3445', 0.0)
    # Cobblestone bridge deck (clean flat play space y=-4.2..9.5, x=-3.1..3.1)
    stone_cols = ['566376', '4E5A6C', '606D80', '535F70']
    for ix in range(-4, 5):
        for iy in range(-6, 13):
            c = stone_cols[(ix * 3 + iy * 5) % len(stone_cols)]
            w.box((ix * 0.72, iy * 0.76, -0.065), (0.695, 0.735, 0.13), c, 0.012)

    # Bridge stone curbs & low parapets on sides (clear camera foreground!)
    for side in (-1, 1):
        w.box((side * 3.12, 2.8, 0.28), (0.42, 14.5, 0.62), '485263', 0.03)
        w.box((side * 3.12, 2.8, 0.62), (0.50, 14.6, 0.10), '7A808D', 0.018)
        for y in (-1.4, 2.2, 5.8, 9.4):
            # Carved wooden lantern pylon + hanging warm lantern
            w.box((side * 2.98, y, 0.68), (0.48, 0.48, 1.36), '525C6E', 0.03)
            w.box((side * 2.98, y, 2.05), (0.16, 0.16, 2.10), '442E26', 0.02)
            w.beam((side * 2.98, y, 3.00), (side * 2.18, y, 2.86), 0.12, 0.12, '54382C', 0.015)
            draw_paper_lantern(w, (side * 2.18, y, 2.52), scale=1.05, glow_hex=p['lantern'])

    # Overhead hanging festoon arches spanning the bridge (rich depth & silhouette!)
    for y in (2.2, 5.8):
        w.beam((-2.98, y, 3.12), (2.98, y, 3.12), 0.11, 0.14, '3E2822', 0.015)
        for dx in (-1.8, -0.9, 0.0, 0.9, 1.8):
            sag = -0.22 * (1.0 - (dx / 2.2) ** 2)
            draw_paper_lantern(w, (dx, y, 2.82 + sag), scale=0.68, glow_hex=p['lantern'])

    # Cozy harbor market stall (left-mid, pulled slightly back for open sightlines)
    w.box((-2.55, 3.25, 0.50), (1.08, 2.15, 1.00), '5A3F32', 0.025)
    w.box((-2.55, 3.25, 1.02), (1.20, 2.28, 0.08), '845E46', 0.015)
    w.box((-2.48, 3.25, 2.26), (1.48, 2.46, 0.14), 'A64B3C', 0.02, ry(0.18))
    for sy in (2.22, 4.28):
        w.box((-2.06, sy, 1.62), (0.10, 0.10, 1.24), '4A3228', 0.01)
    # Lantern wares on stall counter
    for idx, ly in enumerate((2.65, 3.15, 3.70)):
        draw_paper_lantern(w, (-2.22, ly, 1.24), scale=0.44, glow_hex='FFD88A' if idx != 1 else 'FFAA66')
    # Right-side stacked crates & barrel
    w.box((2.32, 3.5, 0.34), (0.68, 0.68, 0.68), '694A36', 0.02)
    w.box((2.22, 4.1, 0.28), (0.56, 0.56, 0.56), '573D2D', 0.02)
    w.box((2.28, 3.6, 0.90), (0.48, 0.48, 0.48), '7B583E', 0.02)

    # Grand wooden harbor gate at far end of bridge
    for side in (-1, 1):
        w.box((side * 2.15, 8.9, 2.15), (0.64, 0.68, 4.30), '422D28', 0.04)
    w.box((0, 8.9, 3.85), (5.5, 0.85, 0.52), '7A3A35', 0.04)
    w.box((0, 8.9, 4.35), (6.1, 1.15, 0.24), '2E3548', 0.03)
    w.box((0, 8.46, 3.85), (2.2, 0.06, 0.34), '2B2028', 0.01)
    w.box((0, 8.42, 3.85), (1.7, 0.04, 0.14), 'FFD166', 0.008, emissive=0.9)

    # Distant terraced harbor houses with warm amber lit windows (depth + silhouettes!)
    house_cols = ['394158', '45475C', '334354', '4A3F52']
    for k in range(13):
        hx = -10.5 + k * 1.75
        if -2.3 < hx < 2.3:
            continue
        hy = 12.0 + (k % 3) * 1.9
        hh = 3.2 + (k * 7 % 5) * 0.95
        w.box((hx, hy, hh / 2.0 - 0.8), (1.55, 1.8, hh), house_cols[k % len(house_cols)], 0.02)
        w.box((hx, hy, hh - 0.72), (1.82, 2.05, 0.26), '262B3D', 0.02)
        for z in (1.2, 2.3, 3.4, 4.5):
            if z < hh - 1.1:
                for dx in (-0.36, 0.36):
                    lit = (k + int(z)) % 2 == 0
                    w.box((hx + dx, hy - 0.91, z - 0.4), (0.30, 0.04, 0.40),
                          'FFD27D' if lit else '232D42', 0.008, emissive=(0.88 if lit else 0.0))

    # Iconic harbor belltower landmark right-of-center in background
    bx, by = 4.6, 15.8
    w.box((bx, by, 3.2), (2.2, 2.2, 7.6), '2E3548', 0.04)
    w.box((bx, by, 7.3), (2.7, 2.7, 0.45), '4A3C48', 0.03)
    w.box((bx, by, 8.6), (1.8, 1.8, 2.2), 'FFD17A', 0.05, emissive=0.85)
    w.box((bx, by, 10.1), (2.9, 2.9, 0.55), '25293A', 0.03)
    w.box((bx, by, 10.9), (1.5, 1.5, 1.1), '25293A', 0.03)
    w.box((bx, by, 11.9), (0.4, 0.4, 1.2), 'D4A054', 0.02)

    return w.arrays()


def make_sky_bg(pal_name: str):
    p = _pal(pal_name)
    a = np.zeros((H, W, 3), np.uint8)
    for y in range(H):
        t = y / max(1, H - 1)
        if t < 0.48:
            c = mix(p['sky_top'], p['sky_mid'], t / 0.48)
        else:
            c = mix(p['sky_mid'], p['sky_bot'], (t - 0.48) / 0.52)
        a[y] = np.clip(c, 0, 255).astype(np.uint8)
    im = Image.fromarray(a)
    d = ImageDraw.Draw(im, 'RGBA')
    rng = np.random.default_rng(19)
    if p['stars']:
        for _ in range(110):
            sx = int(rng.uniform(0, W))
            sy = int(rng.uniform(0, H * 0.42))
            rad = int(rng.choice([1, 1, 2]))
            alpha = int(rng.uniform(110, 235))
            d.ellipse((sx - rad, sy - rad, sx + rad, sy + rad), fill=(255, 250, 235, alpha))
    # Soft crescent moon & subtle cloud streaks
    mx, my, mr = int(W * 0.24), int(H * 0.17), 44
    mcol = tuple(int(p['moon'][i:i + 2], 16) for i in (0, 2, 4))
    d.ellipse((mx - mr * 1.9, my - mr * 1.9, mx + mr * 1.9, my + mr * 1.9), fill=(*mcol, 24))
    d.ellipse((mx - mr, my - mr, mx + mr, my + mr), fill=(*mcol, 235))
    d.ellipse((mx - mr + 16, my - mr - 8, mx + mr + 16, my + mr - 8), fill=(*p['sky_top'], 255))
    # Drifting twilight cloud ribbons
    for cy, cw, ox, al in [(0.26, 310, 0.68, 36), (0.34, 380, 0.25, 42), (0.43, 440, 0.72, 48)]:
        cx = int(W * ox); py = int(H * cy)
        d.rounded_rectangle((cx - cw // 2, py - 14, cx + cw // 2, py + 14), radius=14, fill=(255, 215, 185, al))
    return np.asarray(im.convert('RGB')).copy()


def _draw_iron_snuffer_and_cage(w: LitWorld, vex_hand, swing_rot, cage_pos, cracked=False, glow_hex='FFD888'):
    """Vex's hooked iron snuffer pole and hanging iron cage lantern filled with trapped sparks."""
    p = np.asarray(vex_hand, np.float32)
    tip = p + swing_rot @ v(0.0, -1.65, 0.55)
    butt = p + swing_rot @ v(0.0, 0.78, -0.45)
    w.beam(butt, tip, 0.085, 0.085, '2C2838', 0.015)
    # Hooked iron blade at end of snuffer pole
    hook_end = tip + swing_rot @ v(-0.22, -0.28, -0.26)
    w.beam(tip, hook_end, 0.12, 0.06, '9CA6BA', 0.012)
    # Brass collar
    w.box(tip, (0.14, 0.14, 0.14), 'C89643', 0.02)

    if cage_pos is not None:
        cp = np.asarray(cage_pos, np.float32)
        if not cracked:
            w.beam(tip, cp + v(0, 0, 0.28), 0.035, 0.035, '5A6276', 0.008)
        # Trapped golden ember cluster inside cage
        w.box(cp, (0.28, 0.28, 0.34), glow_hex, 0.06, emissive=0.96)
        # Iron cage bars
        for dx in (-0.18, 0.18):
            for dy in (-0.18, 0.18):
                off = v(dx, dy, 0) * (1.25 if cracked else 1.0)
                w.beam(cp + off - v(0, 0, 0.22), cp + off + v(0, 0, 0.22), 0.04, 0.04, '232433', 0.006)
        w.box(cp + v(0, 0, 0.24), (0.44, 0.44, 0.06), '3A3D4F', 0.01)
        w.box(cp - v(0, 0, 0.24), (0.44, 0.44, 0.06), '3A3D4F', 0.01)


def _draw_brass_tag_card(im: Image.Image, alpha: float, text: str = 'NEVER LEAVE'):
    """Crisp vector brass lantern-tag reveal framed cleanly below Taro's face & lantern."""
    if alpha <= 0.01:
        return
    W0, H0 = im.size
    overlay = Image.new('RGBA', (W0, H0), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay, 'RGBA')
    cx, cy = int(W0 * 0.50), int(H0 * 0.575)
    bw, bh = 560, 158
    a = int(255 * np.clip(alpha, 0.0, 1.0))
    # Subtle hanging cord from lantern down to plaque
    d.line((cx, cy - 115, cx, cy - bh // 2), fill=(224, 180, 102, a), width=6)
    # Antique brass plaque
    d.rounded_rectangle((cx - bw // 2, cy - bh // 2, cx + bw // 2, cy + bh // 2),
                        radius=24, fill=(214, 158, 68, int(a * 0.97)), outline=(255, 234, 170, a), width=7)
    d.rounded_rectangle((cx - bw // 2 + 16, cy - bh // 2 + 16, cx + bw // 2 - 16, cy + bh // 2 - 16),
                        radius=14, outline=(104, 68, 22, a), width=4)
    for rx_s in (-1, 1):
        d.ellipse((cx + rx_s * (bw // 2 - 38) - 7, cy - 7, cx + rx_s * (bw // 2 - 38) + 7, cy + 7),
                  fill=(108, 70, 22, a))
    f_lbl = get_font(FONT_BOLD, 26)
    f_main = get_font(FONT_COND, 66)
    d.text((cx, cy - 30), "TARO'S PROMISE", font=f_lbl, fill=(68, 40, 12, a), anchor='mm')
    d.text((cx, cy + 20), text, font=f_main, fill=(32, 18, 5, a), anchor='mm')
    im.paste(Image.alpha_composite(im.convert('RGBA'), overlay).convert('RGB'))


def _draw_padlock_glyph(im: Image.Image, cx: float, cy: float, scale: float = 1.0):
    """Compact unmistakable padlock glyph over the dimmed stone promise-lantern."""
    ov = Image.new('RGBA', im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov, 'RGBA')
    s = scale
    # Shackle
    d.arc((cx - 18 * s, cy - 40 * s, cx + 18 * s, cy - 4 * s), start=180, end=0, fill=(224, 232, 248, 245), width=max(3, int(7 * s)))
    # Body
    d.rounded_rectangle((cx - 24 * s, cy - 18 * s, cx + 24 * s, cy + 24 * s),
                        radius=int(8 * s), fill=(42, 52, 72, 240), outline=(224, 232, 248, 245), width=max(2, int(4 * s)))
    d.ellipse((cx - 6 * s, cy - 6 * s, cx + 6 * s, cy + 6 * s), fill=(255, 209, 102, 250))
    im.paste(Image.alpha_composite(im.convert('RGBA'), ov).convert('RGB'))


class LanternDebtRenderer:
    def __init__(self, tim: dict):
        self.tim = tim
        self.lib = ctypes.CDLL(str(ROOT / '.cache/raster.so'))
        self.lib.raster.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        self.lib.raster_keep.argtypes = self.lib.raster.argtypes
        self.D = tim['durations']
        self.B = np.cumsum([0.0] + self.D)
        self.total = float(self.B[-1])
        self.pass_rev = int(tim.get('pass_rev', 2))
        self.accent_words = {
            w.lower() for w in tim.get('accent_words', [
                'promise', 'steals', 'lantern', 'last', 'debt', 'pay', 'cracks', 'stolen', 'soar', 'glow', 'never', 'leave', 'broken'
            ])
        }
        self._set_palette(tim.get('palette', 'amber_dusk'))

    def _set_palette(self, pal_name: str):
        self.pal_name = PALETTE_ALIAS.get(pal_name, pal_name)
        if self.pal_name not in PALETTES:
            self.pal_name = 'amber_dusk'
        self.p = PALETTES[self.pal_name]
        self.static = build_emberharbor(self.pal_name)
        self.base_bg = make_sky_bg(self.pal_name)
        self._cache = {}

    def _render_raw(self, ts: float, show_caption: bool = True) -> Image.Image:
        # Resolve beat & normalized local time u
        beat = min(len(self.D) - 1, int(np.searchsorted(self.B[1:], ts, side='right')))
        u = float(np.clip((ts - self.B[beat]) / max(self.D[beat], 1e-6), 0.0, 1.0))

        # Character defaults (all oriented toward camera -Y side at three-quarter angles!)
        taro_pos = v(-0.55, 0.0, 0.0)
        taro_yaw = 0.26
        taro_pose = HOLD_LANTERN
        taro_face = 'determined'
        taro_tilt = 0.0

        nori_pos = v(-1.72, 1.15, 0.0)
        nori_yaw = 0.22
        nori_pose = HOLD_BOTH
        nori_face = 'neutral'

        vex_pos = v(4.2, 1.8, 0.0)  # Offscreen until conflict
        vex_yaw = -0.58
        vex_pose = RAISE_POLE
        vex_face = 'angry'
        vex_show = False
        vex_swing_R = np.eye(3, dtype=np.float32)
        cage_pos = None
        cage_cracked = False

        # Camera baseline (Frame 0 = player-camera bridge shot, Taro front-3/4, visible floating lanterns!)
        cam_c = v(0.32, -5.15, 2.30)
        cam_t = v(-0.22, 0.65, 1.48)
        fov = 48.0
        shake = 0.0
        flash = 0.0
        show_speedlines = False
        show_tag_card = 0.0
        swarm_u = -1.0
        hook_stone_u = 0.0
        drop_final_u = -1.0
        outro_alpha = 0.0
        glow_points = []  # (world_pos, power, rgb_tuple)

        if beat == 0:
            # Rule hook: Frame 0 readable immediately! Overhead promise lantern turns to grey stone
            hook_stone_u = smooth((u - 0.30) / 0.34)
            taro_pos = v(-0.55, 0.0, 0.0)
            taro_yaw = 0.26
            taro_pose = HOLD_LANTERN
            taro_face = 'worried' if u > 0.45 else 'determined'
            cam_c = mix(v(0.32, -5.15, 2.30), v(0.14, -4.35, 2.08), ease_in_out(u))
            cam_t = mix(v(-0.22, 0.65, 1.48), v(-0.32, 0.35, 1.56), ease_in_out(u))
            fov = 48.0 - 2.5 * smooth(u)
            if self.pass_rev == 1:
                cam_c = v(0.30, -5.6, 2.65); cam_t = v(-0.15, 0.8, 1.4); fov = 51.0
        elif beat == 1:
            # World & hero: Taro shields Nori's flickering golden flame
            taro_pos = v(-0.42, 0.12, 0.0); taro_yaw = -0.30; taro_pose = HOLD_LANTERN; taro_face = 'determined'
            nori_pos = v(-1.42, 0.40, 0.0); nori_yaw = 0.38; nori_pose = HOLD_BOTH; nori_face = 'worried'
            cam_c = mix(v(0.42, -4.35, 2.05), v(0.05, -3.72, 1.92), ease_in_out(u))
            cam_t = mix(v(-0.88, 0.28, 1.42), v(-0.92, 0.24, 1.46), ease_in_out(u))
            fov = 44.0
        elif beat == 2:
            # Conflict: Vex steps out of harbor fog with iron snuffer pole & speaks dialogue line
            vex_show = True
            vex_pos = mix(v(2.15, 1.65, 0.0), v(1.18, 0.18, 0.0), ease_out(min(1.0, u * 1.45)))
            vex_yaw = -0.58
            vex_pose = walk_pose(ts) if u < 0.45 else RAISE_POLE
            # Distinct voiced dialogue line roughly inside u=0.35..0.70
            vex_face = 'talk_open' if 0.32 < u < 0.72 else 'angry'
            taro_pos = v(-0.82, 0.04, 0.0); taro_yaw = 0.56; taro_pose = GUARD; taro_face = 'determined'
            nori_pos = v(-1.90, 0.88, 0.0); nori_yaw = 0.45; nori_pose = HOLD_BOTH; nori_face = 'worried'
            cam_c = mix(v(0.18, -5.05, 2.22), v(0.38, -4.25, 2.02), ease_in_out(u))
            cam_t = mix(v(0.05, 0.35, 1.48), v(0.28, 0.20, 1.56), ease_in_out(u))
            fov = 46.0
        elif beat == 3:
            # Escalation & action: windup -> swing -> duck -> parry -> crack iron cage!
            vex_show = True
            taro_pos = trans(u, (0.0, v(-0.82, 0.04, 0.0)), (0.20, v(-0.88, 0.0, 0.0)),
                             (0.36, v(-1.12, -0.28, 0.0)), (0.52, v(-0.34, -0.06, 0.0)), (1.0, v(-0.56, -0.04, 0.0)))
            taro_pose = trans(u, (0.0, GUARD), (0.14, GUARD), (0.28, DUCK), (0.44, PARRY), (0.68, PARRY), (1.0, GUARD))
            taro_yaw = 0.62
            taro_face = 'angry' if 0.36 < u < 0.68 else 'determined'

            vex_pos = trans(u, (0.0, v(1.18, 0.18, 0.0)), (0.24, v(0.76, 0.04, 0.0)),
                            (0.56, v(0.84, 0.08, 0.0)), (0.85, v(1.42, 0.35, 0.0)), (1.0, v(1.52, 0.40, 0.0)))
            vex_pose = trans(u, (0.0, RAISE_POLE), (0.16, WIND_POLE), (0.31, SWING_POLE),
                             (0.54, SWING_POLE), (0.72, RECOIL), (1.0, RECOIL))
            vex_yaw = -0.62
            vex_face = 'shock' if u > 0.56 else 'angry'
            swing_ang = -1.2 * math.sin(np.clip((u - 0.16) / 0.25, 0.0, 1.0) * math.pi)
            vex_swing_R = rz(swing_ang) @ rx(0.35 * smooth((u - 0.12) / 0.2))
            cage_cracked = u > 0.54
            if 0.16 < u < 0.66:
                show_speedlines = True
            if 0.32 < u < 0.48:
                shake = 0.06 * math.exp(-16.0 * abs(u - 0.36))
            if u > 0.54:
                shake = max(shake, 0.11 * math.exp(-11.0 * (u - 0.54)))
                flash = 0.28 * math.exp(-20.0 * (u - 0.54))
            cam_c = mix(v(0.08, -5.35, 2.15), v(-0.18, -4.72, 1.98), ease_in_out(u))
            cam_t = mix(v(0.02, 0.15, 1.38), v(0.18, 0.18, 1.44), ease_in_out(u))
            fov = 49.0 - (3.5 * math.exp(-14.0 * (u - 0.54)) if u > 0.54 else 0.0)
        elif beat == 4:
            # Swarm reveal: cracked cage unleashes 28 soaring promise-lanterns!
            vex_show = True
            vex_pos = v(1.62, 0.62, 0.0); vex_yaw = -0.45; vex_pose = RECOIL; vex_face = 'shock'
            cage_cracked = True
            swarm_u = u
            taro_pos = v(-0.62, 0.0, 0.0); taro_yaw = 0.22; taro_pose = HOLD_LANTERN; taro_face = 'relief'
            nori_pos = v(-1.72, 0.85, 0.0); nori_yaw = 0.25; nori_pose = CHEER; nori_face = 'relief'
            cam_c = mix(v(0.22, -5.65, 1.92), v(-0.15, -6.25, 2.38), ease_in_out(u))
            cam_t = mix(v(0.0, 0.85, 1.75), v(0.0, 1.55, 2.45), ease_in_out(u))
            fov = 53.0
        elif beat == 5:
            # Emotional payoff: warm glow returns to Nori; final lantern descends cleanly to chest height
            swarm_u = 1.0 + u
            drop_final_u = u
            taro_pos = v(-0.55, 0.0, 0.0); taro_yaw = 0.24; taro_pose = HOLD_BOTH; taro_face = 'relief' if u < 0.62 else 'neutral'
            nori_pos = v(-1.60, 0.65, 0.0); nori_yaw = 0.36; nori_pose = CHEER if u < 0.6 else HOLD_BOTH; nori_face = 'relief'
            cam_c = mix(v(0.22, -4.55, 2.12), v(-0.08, -3.75, 1.92), ease_in_out(u))
            cam_t = mix(v(-0.88, 0.30, 1.48), v(-0.58, 0.08, 1.48), ease_in_out(u))
            fov = 45.0
        elif beat == 6:
            # Twist: brass tag reveals "NEVER LEAVE" cleanly below chest lantern; Taro's face 100% clear!
            taro_pos = v(-0.55, 0.0, 0.0); taro_yaw = 0.14; taro_pose = HOLD_BOTH
            taro_face = 'shock' if u < 0.26 else 'sad'
            nori_pos = v(-1.70, 1.15, 0.0); nori_yaw = 0.24; nori_pose = HOLD_BOTH; nori_face = 'relief'
            drop_final_u = 1.0
            show_tag_card = smooth(u / 0.20) * (1.0 - smooth((u - 0.88) / 0.12))
            cam_c = mix(v(-0.18, -3.65, 1.98), v(-0.05, -4.05, 2.08), ease_in_out(u))
            cam_t = v(-0.55, 0.0, 1.48)
            fov = 43.0
        else:
            # Outro / Seamless loop return to exact Frame 0 framing (ZERO overlapping caption!)
            k = ease_in_out(u)
            taro_pos = v(-0.55, 0.0, 0.0); taro_yaw = mix(0.14, 0.26, k)
            taro_pose = mix(HOLD_BOTH, HOLD_LANTERN, k)
            taro_face = 'determined'
            nori_pos = v(-1.72, 1.15, 0.0); nori_yaw = 0.22; nori_pose = HOLD_BOTH; nori_face = 'neutral'
            cam_c = mix(v(-0.05, -4.05, 2.08), v(0.32, -5.15, 2.30), k)
            cam_t = mix(v(-0.55, 0.0, 1.48), v(-0.22, 0.65, 1.48), k)
            fov = 43.0 + (48.0 - 43.0) * k
            outro_alpha = smooth(u / 0.18) * (1.0 - smooth((u - 0.62) / 0.20))

        # Apply subtle decaying camera shake on impact
        if shake > 0.002:
            cam_c = cam_c + v(shake * math.sin(ts * 68.0), 0.0, shake * 0.7 * math.cos(ts * 53.0))

        # Dynamic world actors & props
        w = LitWorld(ambient=self.p['ambient'], key_col=self.p['key_col'], rim_col=self.p['rim_col'])
        w.add_point_light(taro_pos + v(0.28, -0.5, 1.35), self.p['lantern'], radius=3.8, intensity=0.58)
        if nori_pos[1] < 2.5:
            w.add_point_light(nori_pos + v(0.0, -0.4, 1.25), 'FFBA5C', radius=3.2, intensity=0.45)

        # Contact shadows grounded on bridge deck
        contact_shadow(w, taro_pos, float(taro_pos[2]))
        contact_shadow(w, nori_pos, float(nori_pos[2]), base_r=0.40)
        if vex_show:
            contact_shadow(w, vex_pos, float(vex_pos[2]), base_r=0.54)

        # Draw main cast
        tl, tr, th = draw_character(w, taro_pos, taro_yaw, taro_pose, TARO, taro_face, ts, taro_tilt)
        nl, nr, nh = draw_character(w, nori_pos, nori_yaw, nori_pose, NORI, nori_face, ts)

        # Held lanterns positioned cleanly beside/below face (never obscuring eyes/mouth!)
        taro_lantern_pos = tr + v(0.06, -0.05, 0.04)
        if beat in (5, 6):
            l_drop_z = 2.85 - 1.72 * ease_out(min(1.0, max(0.0, drop_final_u))) if beat == 5 else 1.13
            taro_lantern_pos = (tl + tr) * 0.5 + v(0.0, -0.18, l_drop_z - 1.06)
        draw_paper_lantern(w, taro_lantern_pos, scale=0.72, glow_hex=self.p['lantern'])
        glow_points.append((taro_lantern_pos, 0.78 if beat >= 5 else 0.62, (255, 198, 92)))

        nori_lantern_pos = (nl + nr) * 0.5 + v(0.0, -0.08, 0.05)
        nori_bright = 0.42 if beat < 5 else 0.78
        draw_paper_lantern(w, nori_lantern_pos, scale=0.56, glow_hex='FFE08E' if beat >= 5 else 'FF9B5A')
        glow_points.append((nori_lantern_pos, nori_bright, (255, 192, 86)))

        # Vex & snuffer pole / iron cage
        if vex_show:
            vl, vr, vh = draw_character(w, vex_pos, vex_yaw, vex_pose, VEX, vex_face, ts)
            cpos = None
            if not cage_cracked:
                cpos = vr + vex_swing_R @ v(0.0, -1.55, 0.18)
                glow_points.append((cpos, 0.68, (150, 232, 255)))
            elif beat == 3:
                cpos = mix(vr + v(-0.2, -1.2, 0.2), v(0.22, -0.25, 1.48), smooth((u - 0.54) / 0.45))
                glow_points.append((cpos, 0.88, (255, 224, 130)))
            _draw_iron_snuffer_and_cage(w, vr, vex_swing_R, cpos, cracked=cage_cracked)

        # Beat 0 overhead promise-lantern dimming into cold grey stone
        hook_pos = v(-0.18, 0.55, 2.75 - 0.18 * hook_stone_u + 0.06 * math.sin(ts * 2.2))
        is_dim = hook_stone_u > 0.50
        draw_paper_lantern(w, hook_pos, scale=0.92, glow_hex='FFD270', dimmed=is_dim)
        if not is_dim:
            glow_points.append((hook_pos, 0.72 * (1.0 - hook_stone_u), (255, 206, 102)))

        # Rising swarm of 28 freed promise-lanterns (beats 4–5)
        if swarm_u >= 0.0:
            for k in range(28):
                ang = k * 2.39996 + swarm_u * 0.65
                rad = (0.35 + (k % 7) * 0.38) * (0.4 + 0.9 * min(1.0, swarm_u))
                hgt = 1.2 + swarm_u * (2.6 + (k % 5) * 0.72) + (k % 4) * 0.35
                lx = 0.0 + rad * math.cos(ang)
                ly = 0.8 + rad * math.sin(ang) * 0.85 + (k % 3) * 0.9
                if hgt < 9.5:
                    draw_paper_lantern(w, (lx, ly, hgt), scale=0.46 + 0.14 * (k % 2), glow_hex='FFE086')
                    if k % 3 == 0:
                        glow_points.append((v(lx, ly, hgt), 0.54, (255, 212, 110)))

        # Bustling bridge villagers (open theatrical horseshoe around Taro & Nori)
        villager_slots = [
            (v(1.62, 2.45, 0.0), -0.35, 0),
            (v(-1.45, 3.85, 0.0), 0.25, 1),
            (v(1.18, 5.10, 0.0), -0.22, 2),
            (v(-0.42, 6.20, 0.0), 0.12, 3),
        ]
        for idx, (vp, vyaw, spec_i) in enumerate(villager_slots):
            contact_shadow(w, vp, 0.0, base_r=0.42)
            vpose = CHEER if beat in (4, 5) and idx % 2 == 0 else walk_pose(ts * 0.35, phase=idx * 1.4)
            vface = 'relief' if beat in (4, 5) else ('worried' if beat in (2, 3) else 'neutral')
            if idx == 0 and beat == 0:
                vpos_dyn = vp + v(0.0, -0.35 * math.sin(ts * 0.8), 0.0)
            else:
                vpos_dyn = vp
            draw_character(w, vpos_dyn, vyaw, vpose, VILLAGERS[spec_i], vface, ts + idx * 0.7)

        # Projection & C++ z-buffer rasterization
        fw = norm(cam_t - cam_c)
        rtv = norm(np.cross(fw, v(0, 0, 1)))
        upv = norm(np.cross(rtv, fw))
        f = H * 0.5 / math.tan(math.radians(fov) / 2.0)

        def project(tris, cols):
            q = tris - cam_c
            z = q @ fw
            x = q @ rtv
            y = q @ upv
            pp = np.stack((W * 0.5 + f * x / np.maximum(z, 0.05), H * 0.5 - f * y / np.maximum(z, 0.05), z), axis=-1).astype(np.float32)
            m = (z.min(1) > 0.08) & (pp[:, :, 0].min(1) < W) & (pp[:, :, 0].max(1) >= 0) & (pp[:, :, 1].min(1) < H) & (pp[:, :, 1].max(1) >= 0)
            return np.ascontiguousarray(pp[m]), np.ascontiguousarray(cols[m])

        def pt_out(p3):
            q = np.asarray(p3, np.float32) - cam_c
            z = max(0.06, float(q @ fw))
            sx = (W * 0.5 + f * float(q @ rtv) / z) * (OUT_W / W)
            sy = (H * 0.5 - f * float(q @ upv) / z) * (OUT_H / H)
            sf = (f / z) * (OUT_W / W)
            return sx, sy, sf

        # Static bridge cache keyed on rounded camera position, target, and FOV (prevents subtle background drift/loop mismatch)
        ck = (
            round(float(cam_c[0]), 3), round(float(cam_c[1]), 3), round(float(cam_c[2]), 3),
            round(float(cam_t[0]), 3), round(float(cam_t[1]), 3), round(float(cam_t[2]), 3),
            round(fov, 2),
        )
        if ck not in self._cache:
            if len(self._cache) > 12:
                self._cache.clear()
            pix = self.base_bg.copy()
            dep = np.empty((H, W), np.float32)
            pp, cc = project(*self.static)
            self.lib.raster(W, H, len(pp), pp.ctypes.data, cc.ctypes.data, pix.ctypes.data, dep.ctypes.data)
            self._cache[ck] = (pix, dep)
        pix, dep = self._cache[ck][0].copy(), self._cache[ck][1].copy()
        pp, cc = project(*w.arrays())
        self.lib.raster_keep(W, H, len(pp), pp.ctypes.data, cc.ctypes.data, pix.ctypes.data, dep.ctypes.data)

        # Gentle atmospheric twilight depth haze (NEVER blurs foreground heroes!)
        arr = pix.astype(np.float32)
        if self.pass_rev >= 2:
            fog_amt = np.clip((dep - 10.5) / 14.0, 0.0, 0.42)[:, :, None]
            fog_rgb = np.array(self.p['fog_tint'], np.float32)[None, None, :]
            arr = arr * (1.0 - fog_amt) + fog_rgb * fog_amt

        # Subtle grade protecting warm skin hues
        g_rgb = np.array(self.p['grade'], np.float32)[None, None, :]
        arr = arr * g_rgb
        yy, xx = np.mgrid[:H, :W].astype(np.float32)
        vig = np.clip(1.04 - 0.24 * (((xx / W - 0.5) * 2.0) ** 2 + ((yy / H - 0.44) * 1.8) ** 2), 0.68, 1.0)[:, :, None]
        arr = np.clip(arr * vig, 0, 255).astype(np.uint8)
        im = Image.fromarray(arr, 'RGB').resize((OUT_W, OUT_H), Image.Resampling.LANCZOS)

        # Smooth true radial Gaussian lantern blooms (zero concentric circle rings!)
        out_arr = np.asarray(im, dtype=np.float32)
        for gpos, gpow, gcol in glow_points:
            gx, gy, gsf = pt_out(gpos)
            if not (-200 < gx < OUT_W + 200 and -200 < gy < OUT_H + 200):
                continue
            rad = max(36.0, min(220.0, gsf * 0.48 * gpow))
            add_radial_glow(out_arr, gx, gy, rad, gcol, strength=0.38 * gpow)
        im = Image.fromarray(np.clip(out_arr, 0, 255).astype(np.uint8), 'RGB')

        # Native 1080x1920 crisp FX layer (speed lines, sparks, golden motes)
        fx_layer = Image.new('RGBA', (OUT_W, OUT_H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(fx_layer, 'RGBA')
        if show_speedlines:
            for j in range(18):
                ang = j * math.tau / 18.0 + ts * 1.6
                r0 = 260 + 50 * math.sin(j * 2 + ts * 20)
                r1 = 560 + 70 * math.cos(j + ts * 15)
                cx_s, cy_s = OUT_W * 0.50, OUT_H * 0.44
                gd.line((cx_s + math.cos(ang) * r0, cy_s + math.sin(ang) * r0,
                         cx_s + math.cos(ang) * r1, cy_s + math.sin(ang) * r1),
                        fill=(255, 240, 196, 125), width=4)
        if beat == 3 and u > 0.52:
            sp_u = (u - 0.52) / 0.48
            sx0, sy0, ssf = pt_out(v(0.22, -0.25, 1.48))
            for k in range(22):
                ang = k * math.tau / 22.0 + 0.3
                dist = sp_u * (140 + (k % 4) * 95)
                px = sx0 + math.cos(ang) * dist
                py = sy0 + math.sin(ang) * dist - sp_u * sp_u * 40
                r_s = max(2, int(11 * (1.0 - sp_u)))
                gd.ellipse((px - r_s, py - r_s, px + r_s, py + r_s), fill=(255, 232, 135, int(240 * (1.0 - sp_u))))
                gd.line((sx0 + math.cos(ang) * dist * 0.72, sy0 + math.sin(ang) * dist * 0.72, px, py),
                        fill=(255, 210, 95, int(190 * (1.0 - sp_u))), width=3)

        if self.pass_rev >= 2:
            for j in range(28):
                mx = (j * 211.7 + ts * 28.0 + 28 * math.sin(j + ts * 0.9)) % OUT_W
                my = (j * 319.3 - ts * (18.0 + (j % 5) * 9.0)) % OUT_H
                mr = 3 + (j % 4)
                gd.ellipse((mx - mr, my - mr, mx + mr, my + mr), fill=(255, 224, 152, 48 + (j % 4) * 16))
        im = Image.alpha_composite(im.convert('RGBA'), fx_layer).convert('RGB')

        if flash > 0.01:
            im = Image.blend(im, Image.new('RGB', im.size, '#FFF3CC'), min(0.32, flash))

        # Beat 0 unmistakable padlock cue on the dimmed stone lantern
        if beat == 0 and is_dim:
            lx, ly, lsf = pt_out(hook_pos)
            _draw_padlock_glyph(im, lx, ly, scale=max(0.85, min(1.35, lsf / 235.0)))

        # World badge in upper safe zone for the impossible rule (Beat 0 only)
        if beat == 0 and u > 0.25 and show_caption:
            draw_world_label(im, (OUT_W // 2, int(OUT_H * 0.115)),
                             'PROMISE BROKEN' if is_dim else 'LANTERN RULE',
                             '1 BROKEN PROMISE = 1 STOLEN LIGHT', accent=self.p['accent'])

        # Brass tag reveal card cleanly positioned below Taro's face & chest lantern
        if show_tag_card > 0.01:
            _draw_brass_tag_card(im, show_tag_card, text='NEVER LEAVE')

        # Native razor-sharp animated captions inside YouTube Shorts safe zones (below faces/brass tag!)
        if show_caption:
            if beat < 7:
                wlist = self.tim.get('word_timings', [])
                if beat < len(wlist):
                    for wi in wlist[beat]:
                        if wi['start'] - 0.04 <= ts <= wi['end'] + 0.06:
                            draw_caption_overlay(im, wi['word'], wi['start'], wi['end'], ts,
                                                 accent_words=self.accent_words, safe_y_frac=0.72,
                                                 accent_hex=self.p['accent'])
                            break
            elif outro_alpha > 0.05:
                ov = Image.new('RGBA', (OUT_W, OUT_H), (0, 0, 0, 0))
                od = ImageDraw.Draw(ov, 'RGBA')
                a = int(255 * outro_alpha)
                f_end = get_font(FONT_COND, 96)
                f_sub = get_font(FONT_BOLD, 42)
                od.text((OUT_W // 2, int(OUT_H * 0.70)), self.tim.get('ending', 'PROMISE KEPT').upper(),
                        font=f_end, fill=(255, 253, 245, a), anchor='mm',
                        stroke_width=10, stroke_fill=(14, 18, 32, a))
                od.text((OUT_W // 2, int(OUT_H * 0.748)), 'INNERWORKS ORIGINALS',
                        font=f_sub, fill=(255, 209, 102, a), anchor='mm',
                        stroke_width=6, stroke_fill=(14, 18, 32, a))
                im = Image.alpha_composite(im.convert('RGBA'), ov).convert('RGB')

        return im

    def frame(self, ts: float, show_caption: bool = True) -> Image.Image:
        im = self._render_raw(ts, show_caption=show_caption)
        # Clean seamless loop transition AFTER outro title has faded out (no double-exposure!)
        if show_caption and ts > 29.45:
            base0 = self._render_raw(0.0, show_caption=False)
            if ts >= 29.96:
                return base0
            alpha = smooth((ts - 29.45) / 0.51)
            return Image.blend(im, base0, alpha)
        return im
