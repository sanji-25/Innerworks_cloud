"""Reusable 3D scene engine, Roblox-inspired R6+ rig, expressive faces, and 1080x1920 captions."""
import math
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT_BOLD = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
FONT_COND = '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf'


def v(*a):
    return np.array(a, np.float32)


def norm(x):
    return x / (np.linalg.norm(x) + 1e-8)


def rgb(s):
    s = s.lstrip('#')
    return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)], np.float32)


def rx(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], np.float32)


def ry(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], np.float32)


def rz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], np.float32)


def smooth(x):
    x = float(np.clip(x, 0.0, 1.0))
    return x * x * (3.0 - 2.0 * x)


def ease_out(x):
    x = float(np.clip(x, 0.0, 1.0))
    return 1.0 - (1.0 - x) ** 3


def ease_in_out(x):
    x = float(np.clip(x, 0.0, 1.0))
    return 4 * x * x * x if x < 0.5 else 1 - ((-2 * x + 2) ** 3) / 2


def mix(a, b, t):
    return np.asarray(a, np.float32) * (1.0 - t) + np.asarray(b, np.float32) * t


def rig(lel, lhand, rel, rhand, lk, la, rk, ra, drop=0.0, lean=0.0, twist=0.0):
    return np.array([*lel, *lhand, *rel, *rhand, *lk, *la, *rk, *ra, drop, lean, twist], np.float32)


def trans(u, *keys):
    for (a, x), (b, y) in zip(keys, keys[1:]):
        if u <= b:
            return mix(x, y, smooth((u - a) / max(b - a, 1e-6)))
    return keys[-1][1]


@lru_cache(4096)
def rounded_box_mesh(dims, r):
    ext = np.array(dims, np.float32) / 2.0
    r = min(r, float(min(ext)) * 0.44)
    inner = ext - r
    ts, ns = [], []
    for axis in range(3):
        a, b = [k for k in range(3) if k != axis]
        for side in (-1, 1):
            aa = [-ext[a], -inner[a], inner[a], ext[a]] if r > 0 else [-ext[a], ext[a]]
            bb = [-ext[b], -inner[b], inner[b], ext[b]] if r > 0 else [-ext[b], ext[b]]
            grid = []
            for x in aa:
                row = []
                for y in bb:
                    p = np.zeros(3, np.float32)
                    p[axis] = side * ext[axis]
                    p[a] = x
                    p[b] = y
                    if r > 0:
                        q = np.clip(p, -inner, inner)
                        p = q + r * norm(p - q)
                    row.append(p)
                grid.append(row)
            for j in range(len(aa) - 1):
                for k in range(len(bb) - 1):
                    for tri in (
                        (grid[j][k], grid[j + 1][k], grid[j + 1][k + 1]),
                        (grid[j][k], grid[j + 1][k + 1], grid[j][k + 1]),
                    ):
                        t = np.array(tri, np.float32)
                        n = norm(np.cross(t[1] - t[0], t[2] - t[0]))
                        if n @ t.mean(0) < 0:
                            n = -n
                        if np.linalg.norm(n) > 0.4:
                            ts.append(t)
                            ns.append(n)
    return np.array(ts, np.float32), np.array(ns, np.float32)


class LitWorld:
    """Geometry builder with key, cool rim, hemisphere fill, and optional warm practical point lights."""

    def __init__(self, key_dir=None, rim_dir=None, ambient=0.40, key_col=(1.0, 0.94, 0.84),
                 rim_col=(0.48, 0.72, 1.0), fog_col=None, fog_start=12.0, fog_end=28.0):
        self.T = []
        self.C = []
        self.key_dir = norm(v(-0.85, -0.78, 0.92) if key_dir is None else key_dir)
        self.rim_dir = norm(v(0.55, 0.88, 0.58) if rim_dir is None else rim_dir)
        self.ambient = float(ambient)
        self.key_col = np.array(key_col, np.float32)
        self.rim_col = np.array(rim_col, np.float32)
        self.lights = []  # (pos, color_rgb, radius, intensity)
        self.fog_col = None if fog_col is None else np.array(fog_col, np.float32)
        self.fog_start = fog_start
        self.fog_end = fog_end

    def add_point_light(self, pos, color_hex, radius=4.5, intensity=0.9):
        self.lights.append((np.asarray(pos, np.float32), rgb(color_hex), float(radius), float(intensity)))

    def add(self, t, n, color_hex, emissive=0.0):
        base = rgb(color_hex)
        if emissive >= 0.99:
            cc = np.clip(np.broadcast_to(base, (len(t), 3)), 0, 255).astype(np.uint8)
            self.T.append(np.asarray(t, np.float32))
            self.C.append(cc)
            return
        k_term = np.maximum(0.0, n @ self.key_dir)[:, None] * self.key_col[None, :] * 0.78
        r_term = np.maximum(0.0, n @ self.rim_dir)[:, None] * self.rim_col[None, :] * 0.42
        hemi = (0.5 + 0.5 * n[:, 2])[:, None] * 0.14
        shade = self.ambient + k_term + r_term + hemi
        col = base[None, :] * shade

        # Practical point lights evaluated per triangle centroid
        if self.lights:
            centers = t.mean(axis=1)
            for lpos, lcol, lrad, lint in self.lights:
                dvec = lpos[None, :] - centers
                dist = np.linalg.norm(dvec, axis=1) + 1e-5
                att = np.clip(1.0 - dist / lrad, 0.0, 1.0) ** 2
                ndotl = np.maximum(0.18, np.sum(n * (dvec / dist[:, None]), axis=1))
                col += (base[None, :] * 0.55 + lcol[None, :] * 0.45) * (att * ndotl * lint)[:, None]

        if emissive > 0.0:
            col = col * (1.0 - emissive) + base[None, :] * emissive * 1.15
        if self.fog_col is not None:
            dist_cam = np.linalg.norm(t.mean(axis=1), axis=1)
            # Distance fog is applied gently via world-y depth proxy by caller if needed
            pass
        self.T.append(np.asarray(t, np.float32))
        self.C.append(np.clip(col + np.array([3.0, 4.0, 7.0]), 0, 255).astype(np.uint8))

    def box(self, p, d, c, r=0.024, R=None, emissive=0.0):
        dims = tuple(max(0.008, round(float(a), 3)) for a in d)
        t, n = rounded_box_mesh(dims, round(float(r), 3))
        R = np.eye(3, dtype=np.float32) if R is None else R
        self.add(t @ R.T + np.asarray(p, np.float32), n @ R.T, c, emissive=emissive)

    def beam(self, a, b, width, deep, c, r=0.018, emissive=0.0):
        a = np.asarray(a, np.float32)
        b = np.asarray(b, np.float32)
        delta = b - a
        ln = float(np.linalg.norm(delta))
        if ln < 0.01:
            return
        z = delta / ln
        x = norm(np.cross(v(0, 1, 0), z))
        if np.linalg.norm(x) < 0.2:
            x = norm(np.cross(v(1, 0, 0), z))
        y = norm(np.cross(z, x))
        self.box((a + b) / 2.0, (width, deep, max(0.04, round(ln / 0.03) * 0.03)), c, r,
                 np.stack([x, y, z], axis=1), emissive=emissive)

    def disc(self, p, rad, depth, c, nseg=24, emissive=0.0):
        t, n = [], []
        p = np.asarray(p, np.float32)
        for j in range(nseg):
            a, b = math.tau * j / nseg, math.tau * (j + 1) / nseg
            a0 = v(rad * math.cos(a), rad * math.sin(a), depth / 2)
            b0 = v(rad * math.cos(b), rad * math.sin(b), depth / 2)
            a1 = a0 - v(0, 0, depth)
            b1 = b0 - v(0, 0, depth)
            t.extend([
                np.array([v(0, 0, depth / 2), a0, b0]) + p,
                np.array([a0, a1, b1]) + p,
                np.array([a0, b1, b0]) + p,
            ])
            n.extend([
                v(0, 0, 1),
                norm(v(math.cos(a), math.sin(a), 0)),
                norm(v(math.cos(b), math.sin(b), 0)),
            ])
        self.add(np.array(t, np.float32), np.array(n, np.float32), c, emissive=emissive)

    def cylinder_y(self, p, rad, length, c, nseg=14, R=None, emissive=0.0):
        t, n = [], []
        p = np.asarray(p, np.float32)
        R = np.eye(3, dtype=np.float32) if R is None else R
        for j in range(nseg):
            a, b = math.tau * j / nseg, math.tau * (j + 1) / nseg
            ca, sa = math.cos(a), math.sin(a)
            cb, sb = math.cos(b), math.sin(b)
            a0 = v(rad * ca, -length / 2, rad * sa)
            b0 = v(rad * cb, -length / 2, rad * sb)
            a1 = v(rad * ca, length / 2, rad * sa)
            b1 = v(rad * cb, length / 2, rad * sb)
            tris = [
                np.array([v(0, -length / 2, 0), b0, a0]),
                np.array([v(0, length / 2, 0), a1, b1]),
                np.array([a0, b0, b1]),
                np.array([a0, b1, a1]),
            ]
            ns = [
                v(0, -1, 0),
                v(0, 1, 0),
                norm(v(ca + cb, 0, sa + sb)),
                norm(v(ca + cb, 0, sa + sb)),
            ]
            for tr, nn in zip(tris, ns):
                t.append(tr @ R.T + p)
                n.append(nn @ R.T)
        self.add(np.array(t, np.float32), np.array(n, np.float32), c, emissive=emissive)

    def arrays(self):
        if not self.T:
            return np.zeros((0, 3, 3), np.float32), np.zeros((0, 3), np.uint8)
        return np.concatenate(self.T), np.concatenate(self.C)


def contact_shadow(w: LitWorld, pos, height=0.0, base_r=0.48):
    """Soft layered grounded shadow that scales down and fades slightly when airborne."""
    sc = max(0.45, 1.0 - max(0.0, float(height)) * 0.28)
    for mult, col in [(1.0, '243043'), (0.72, '1B2536'), (0.46, '141D2C')]:
        w.disc((float(pos[0]), float(pos[1]), 0.032), base_r * sc * mult, 0.008, col, nseg=18)


def draw_face(box_fn, face: str, t: float, hair_col: str, kind: str = 'hero'):
    """Expressive stylized Roblox-inspired face with blinks and restrained emotion dosing."""
    blink = (int(t * 30 + (17 if kind == 'nori' else 0)) % 113 in (0, 1)) and face not in ('shock', 'angry')
    eye_col = '162235'
    for sd in (-1, 1):
        x = sd * 0.114
        y = -0.232
        if blink:
            box_fn((x, y, 1.715), (0.068, 0.022, 0.016), eye_col, 0.005, upper=True)
        elif face == 'relief':
            # Warm curved happy squint
            box_fn((x, y, 1.728), (0.064, 0.024, 0.024), eye_col, 0.007, ry(sd * -0.18), upper=True)
            box_fn((x, y - 0.010, 1.712), (0.048, 0.020, 0.016), 'E6B985', 0.005, upper=True)
        elif face == 'shock':
            box_fn((x, y, 1.725), (0.062, 0.024, 0.088), 'F5F8FF', 0.009, upper=True)
            box_fn((x, y - 0.016, 1.724), (0.030, 0.016, 0.036), eye_col, 0.005, upper=True)
        else:
            h_eye = 0.072 if face in ('worried', 'sad', 'determined') else 0.078
            w_eye = 0.056 if kind != 'vex' else 0.064
            e_col = 'FF5B7A' if kind == 'vex' else eye_col
            box_fn((x, y, 1.722), (w_eye, 0.026, h_eye), e_col, 0.007, upper=True, emissive=(0.85 if kind == 'vex' else 0.0))
            if kind != 'vex':
                box_fn((x - 0.011, y - 0.018, 1.742), (0.017, 0.012, 0.020), 'FFFFFF', 0.003, upper=True, emissive=0.9)
        # Brows carry 70% of acting read on a blocky head
        brow_z = 1.808
        if face == 'determined':
            ang = sd * -0.28
        elif face == 'angry':
            ang = sd * -0.44
            brow_z = 1.790
        elif face in ('worried', 'sad'):
            ang = sd * 0.34
            brow_z = 1.816
        elif face == 'shock':
            ang = sd * 0.22
            brow_z = 1.842
        elif face == 'smug':
            ang = -0.24 if sd == 1 else 0.14
        elif face == 'relief':
            ang = sd * 0.16
            brow_z = 1.820
        else:
            ang = sd * -0.10
        box_fn((x, y - 0.011, brow_z), (0.108, 0.026, 0.026), hair_col, 0.005, ry(ang), upper=True)

    # Mouth shapes (plus gentle animated lip-talk when talking)
    if face == 'shock':
        box_fn((0, -0.244, 1.592), (0.088, 0.026, 0.082), '4B2331', 0.012, upper=True)
    elif face == 'angry':
        box_fn((0, -0.244, 1.595), (0.118, 0.024, 0.044), '4A2230', 0.009, upper=True)
        box_fn((0, -0.252, 1.608), (0.098, 0.014, 0.014), 'F3EDE0', 0.003, upper=True)
    elif face == 'talk_open':
        talk = 0.028 + 0.026 * abs(math.sin(t * 17.5))
        box_fn((0, -0.244, 1.600), (0.094, 0.025, talk), '5A2F3A', 0.010, upper=True)
    elif face == 'relief':
        box_fn((0, -0.244, 1.604), (0.110, 0.022, 0.026), '522E37', 0.008, upper=True)
    elif face == 'sad':
        box_fn((0, -0.244, 1.590), (0.082, 0.022, 0.018), '472C35', 0.006, upper=True)
    elif face == 'smug':
        box_fn((0.016, -0.244, 1.604), (0.086, 0.022, 0.019), '2A3142', 0.006, ry(-0.14), upper=True)
    else:
        box_fn((0, -0.244, 1.602), (0.084, 0.022, 0.018), '232F42', 0.006, upper=True)


def draw_character(w: LitWorld, pos, yaw, pose, spec: dict, face: str, t: float, tilt=0.0):
    """Draw an original articulated Roblox-inspired character from a compact spec dict."""
    R = rz(yaw) @ rx(tilt)
    drop = float(pose[24])
    lean = float(pose[25])
    twist = float(pose[26]) if len(pose) > 26 else 0.0
    body_R = rz(twist) @ rx(lean)
    sc = float(spec.get('scale', 1.0))
    pos = np.asarray(pos, np.float32)

    skin = spec['skin']
    coat = spec['coat']
    trim = spec['trim']
    hair = spec['hair']
    pants = spec['pants']
    shirt = spec.get('shirt', 'EAE3D2')
    role = spec.get('role', 'hero')

    def q(a):
        return pos + R @ (np.asarray(a, np.float32) * sc)

    def up(a):
        return v(0, 0, 0.72 - drop) + body_R @ (np.asarray(a, np.float32) - v(0, 0, 0.72))

    def box(a, d, co, r=0.026, rot=None, upper=False, emissive=0.0):
        aa = up(a) if upper else np.asarray(a, np.float32)
        rr = (body_R if upper else np.eye(3, dtype=np.float32)) @ (np.eye(3, dtype=np.float32) if rot is None else rot)
        w.box(q(aa), tuple(np.asarray(d) * sc), co, r * sc, R @ rr, emissive=emissive)

    e0, h0, e1, h1, k0, a0, k1, a1 = pose[:24].reshape(8, 3)

    # Torso & pelvis
    box((0, 0, 0.72 - drop), (0.45, 0.33, 0.22), pants, 0.04)
    box((0, 0, 1.10), (0.56, 0.36, 0.64), coat, 0.055, upper=True)
    box((0, -0.188, 1.12), (0.21, 0.024, 0.44), shirt, 0.008, upper=True)
    box((0, -0.198, 0.875), (0.57, 0.036, 0.095), '283244', 0.006, upper=True)
    box((0, -0.220, 0.875), (0.125, 0.028, 0.088), trim, 0.014, upper=True)
    box((0, 0, 1.39), (0.57, 0.40, 0.12), trim, 0.024, upper=True)

    # Role-specific signature silhouettes (distinct InnerWorks cast!)
    if role == 'hero':
        # Taro: courier cross-strap, brass lantern chest emblem, flowing crimson-gold headband tail
        box((0, -0.200, 1.10), (0.068, 0.022, 0.64), '2CA9A6', 0.007, ry(0.48), upper=True)
        box((0, -0.205, 1.16), (0.11, 0.028, 0.11), 'FFC766', 0.014, upper=True, emissive=0.45)
        sway = 0.09 * math.sin(t * 7.2)
        box((-0.18, 0.23, 1.14), (0.15, 0.07, 0.46), 'D8484A', 0.018, rx(0.14 + sway), upper=True)
        box((0.18, 0.23, 1.16), (0.11, 0.06, 0.36), trim, 0.015, rx(0.10 - sway * 0.7), upper=True)
        # Messenger satchel on left hip
        box((-0.30, 0.04, 0.82), (0.16, 0.26, 0.28), '5C3C2E', 0.025, upper=True)
    elif role == 'nori':
        # Nori: warm marigold shawl, cream apron skirt, braided hair
        box((0, 0, 1.34), (0.64, 0.44, 0.16), 'EFA83B', 0.042, upper=True)
        box((0, -0.202, 0.90), (0.34, 0.032, 0.42), 'F2E8D5', 0.015, upper=True)
        box((0, 0.03, 0.62 - drop), (0.54, 0.38, 0.34), '285D68', 0.04)
    elif role == 'vex':
        # Vex: heavy gothic harbor coat, gilded shoulder pauldron, hooded crest & tattered cape
        box((0.34, 0, 1.36), (0.40, 0.44, 0.24), 'C89643', 0.042, ry(-0.15), upper=True)
        box((-0.33, 0, 1.36), (0.32, 0.42, 0.20), '473459', 0.038, upper=True)
        sway = 0.08 * math.sin(t * 5.0)
        box((0, 0.22, 0.98), (0.68, 0.09, 0.98), '231B33', 0.03, rx(-0.12 + sway), upper=True)
        box((0, -0.215, 1.44), (0.52, 0.05, 0.16), '3D2D4F', 0.018, upper=True)

    # Limbs (with rounded joints and boots)
    for j, (e, hand, k, ank) in enumerate(((e0, h0, k0, a0), (e1, h1, k1, a1))):
        sd = 2 * j - 1
        w.beam(q((sd * 0.13, 0, 0.72 - drop)), q(k), 0.21, 0.23, pants, 0.032)
        w.beam(q(k), q(ank), 0.19, 0.20, pants, 0.028)
        box((ank[0], ank[1] - 0.075, ank[2] - 0.01), (0.25, 0.35, 0.15), '1D2536', 0.034)
        sleeve = coat if role != 'nori' else 'EFA83B'
        w.beam(q(up((sd * 0.32, 0, 1.30))), q(up(e)), 0.21, 0.23, sleeve, 0.03)
        w.beam(q(up(e)), q(up(hand)), 0.175, 0.185, skin if role != 'vex' else '38294A', 0.024)
        box(hand, (0.185, 0.18, 0.185), skin if role != 'vex' else '2A2036', 0.035, upper=True)

    # Head & expressive hair
    box((0, 0, 1.69), (0.51, 0.45, 0.51), skin, 0.105, upper=True)
    if role == 'hero':
        box((0, 0.04, 1.93), (0.53, 0.47, 0.13), hair, 0.04, upper=True)
        for j in range(4):
            xx = -0.17 + j * 0.11
            box((xx, -0.12, 1.95 + 0.03 * (j % 2)), (0.14, 0.18, 0.15), hair, 0.028, ry(-0.32 + j * 0.21), upper=True)
        # Signature crimson-gold headband
        box((0, 0.0, 1.87), (0.54, 0.47, 0.068), 'D8484A', 0.014, upper=True)
        box((-0.18, -0.23, 1.87), (0.10, 0.04, 0.072), 'FFCA5B', 0.012, upper=True)
    elif role == 'nori':
        box((0, 0.04, 1.92), (0.53, 0.47, 0.14), hair, 0.045, upper=True)
        for side in (-1, 1):
            box((side * 0.25, 0.03, 1.68), (0.11, 0.26, 0.40), hair, 0.038, upper=True)
        # Marigold hairpin
        box((0.20, -0.18, 1.90), (0.10, 0.06, 0.09), 'FFBA38', 0.02, ry(0.25), upper=True)
    elif role == 'vex':
        # Pointed iron harbor hood
        box((0, 0.05, 1.92), (0.60, 0.56, 0.24), '29203A', 0.05, upper=True)
        box((0, -0.04, 2.04), (0.44, 0.44, 0.14), '35284A', 0.04, upper=True)
        box((0, -0.235, 1.89), (0.56, 0.06, 0.075), 'C89643', 0.014, upper=True)
    else:
        # Villager cap/hair
        box((0, 0.03, 1.93), (0.53, 0.47, 0.14), hair, 0.04, upper=True)
        if spec.get('hat'):
            box((0, 0.0, 2.00), (0.46, 0.42, 0.12), spec['hat'], 0.025, upper=True)

    draw_face(box, face, t, hair, kind=role)
    return q(up(h0)), q(up(h1)), q(up(v(0, 0, 1.72)))


def draw_paper_lantern(w: LitWorld, pos, scale=1.0, glow_hex='FFD270', frame_hex='3B2A22', dimmed=False):
    """Floating or carried sky-lantern with wooden top/bottom rims and warm glowing core."""
    p = np.asarray(pos, np.float32)
    core = '5B6678' if dimmed else glow_hex
    em = 0.0 if dimmed else 0.92
    w.box(p, (0.28 * scale, 0.28 * scale, 0.34 * scale), core, 0.055 * scale, emissive=em)
    w.box(p + v(0, 0, 0.19 * scale), (0.22 * scale, 0.22 * scale, 0.055 * scale), frame_hex, 0.01 * scale)
    w.box(p - v(0, 0, 0.19 * scale), (0.20 * scale, 0.20 * scale, 0.05 * scale), frame_hex, 0.01 * scale)
    if not dimmed:
        w.box(p - v(0, 0, 0.29 * scale), (0.045 * scale, 0.045 * scale, 0.14 * scale), 'D8484A', 0.008 * scale)


@lru_cache(64)
def get_font(path: str, size: int):
    return ImageFont.truetype(path, max(12, int(size)))


def draw_caption_overlay(im: Image.Image, text: str, start: float, end: float, ts: float,
                         accent_words=(), safe_y_frac=0.66, accent_hex='#FFD166', is_title=False):
    """Crisp native-resolution animated caption inside YouTube Shorts safe zones."""
    d = ImageDraw.Draw(im, 'RGBA')
    W, H = im.size
    if not text.strip():
        return
    scale_ref = H / 1920.0
    if is_title:
        f_sz = int(112 * scale_ref)
        f = get_font(FONT_COND, f_sz)
        while f.getlength(text) > W * 0.84 and f_sz > 28:
            f_sz -= 3
            f = get_font(FONT_COND, f_sz)
        d.text((W // 2, int(H * 0.61)), text, font=f, fill='#FFFDF7', anchor='mm',
               stroke_width=max(3, int(10 * scale_ref)), stroke_fill='#111524')
        return

    phase = max(0.0, ts - start)
    # Snappy spring pop-in (6 frames settle)
    pop = 1.0 + 0.14 * math.exp(-phase * 24.0) * math.cos(phase * 18.0)
    base_sz = int(104 * scale_ref * pop)
    f = get_font(FONT_BOLD, base_sz)
    display = text.strip('.,;:"\'“”')
    while f.getlength(display) > W * 0.76 and base_sz > 32:
        base_sz -= 3
        f = get_font(FONT_BOLD, base_sz)
    is_accent = display.lower().strip('"!?\'-') in accent_words
    fill = accent_hex if is_accent else '#FFFFFF'
    cy = int(H * safe_y_frac)
    sw = max(3, int(12 * scale_ref))
    # Soft dark drop shadow for guaranteed mobile readability
    d.text((W // 2, cy + int(7 * scale_ref)), display, font=f, fill=(8, 11, 20, 145), anchor='mm')
    d.text((W // 2, cy), display, font=f, fill=fill, anchor='mm', stroke_width=sw, stroke_fill='#0E1220')


@lru_cache(32)
def _gaussian_kernel(size: int) -> np.ndarray:
    """Normalized smooth radial Gaussian falloff (zero visible concentric ring edges)."""
    ax = np.linspace(-1.0, 1.0, size, dtype=np.float32)
    yy, xx = np.meshgrid(ax, ax, indexing='ij')
    r2 = xx * xx + yy * yy
    k = np.exp(-r2 * 4.2) * np.clip(1.0 - r2, 0.0, 1.0)
    return k


def add_radial_glow(arr_rgb: np.ndarray, cx: float, cy: float, radius: float, color_rgb, strength: float = 0.45):
    """Additive smooth radial lantern glow onto a float32 RGB image array with no hard circles."""
    H0, W0, _ = arr_rgb.shape
    r = max(8, int(round(radius)))
    x0, y0 = int(round(cx)) - r, int(round(cy)) - r
    x1, y1 = x0 + 2 * r, y0 + 2 * r
    if x1 <= 0 or y1 <= 0 or x0 >= W0 or y0 >= H0:
        return
    # Compute overlap bounds
    sx0 = max(0, x0); sy0 = max(0, y0)
    sx1 = min(W0, x1); sy1 = min(H0, y1)
    size = 2 * r
    ax = (np.arange(sx0, sx1, dtype=np.float32) - cx) / max(radius, 1.0)
    ay = (np.arange(sy0, sy1, dtype=np.float32) - cy) / max(radius, 1.0)
    r2 = ay[:, None] * ay[:, None] + ax[None, :] * ax[None, :]
    falloff = np.exp(-r2 * 3.8) * np.clip(1.0 - r2, 0.0, 1.0) * float(strength)
    col = np.array(color_rgb, dtype=np.float32)[None, None, :]
    arr_rgb[sy0:sy1, sx0:sx1] += falloff[:, :, None] * col


def draw_world_label(im: Image.Image, xy, label: str, sub: str = '', accent='#FFD166', w_scale=1.0):
    """Compact high-contrast badge positioned cleanly in the upper safe zone."""
    d = ImageDraw.Draw(im, 'RGBA')
    W, H = im.size
    sc = H / 1920.0 * w_scale
    f1 = get_font(FONT_COND, int(52 * sc))
    pad_x, pad_y = int(34 * sc), int(18 * sc)
    tw = int(f1.getlength(label))
    bw = tw + pad_x * 2
    bh = int(78 * sc) + (int(36 * sc) if sub else 0)
    x, y = int(xy[0]), int(xy[1])
    d.rounded_rectangle((x - bw // 2, y - bh // 2, x + bw // 2, y + bh // 2),
                        radius=int(20 * sc), fill=(12, 18, 34, 210), outline=accent, width=max(2, int(4 * sc)))
    ty = y - (int(16 * sc) if sub else 0)
    d.text((x, ty), label, font=f1, fill=accent, anchor='mm')
    if sub:
        f2 = get_font(FONT_BOLD, int(30 * sc))
        d.text((x, y + int(22 * sc)), sub, font=f2, fill='#E6ECF8', anchor='mm')
