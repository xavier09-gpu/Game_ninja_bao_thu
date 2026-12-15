"""Tao sprite pixel-art nhieu khung hinh cho Ninja Bao Thu.

Chay:  python make_sprites.py
Ket qua: assets/characters/<nhan vat>/<trang thai>/00.png, 01.png ...
         + assets/preview_sheet.png de xem nhanh.

Moi nhan vat duoc ve bang bo xuong (skeleton) tai do phan giai that (32x40 hoac
56x64), co vien toi + do sang/toi theo huong anh sang, nen nhin nhu pixel-art ve tay.
"""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw

OUT = os.path.join("assets", "characters")
TAU = math.tau


# ------------------------------------------------------------------ tien ich
def mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def light(c, t=0.25):
    return mix(c, (255, 255, 255), t)


def dark(c, t=0.35):
    return mix(c, (0, 0, 0), t)


def rgba(c, a=255):
    return (int(c[0]), int(c[1]), int(c[2]), a if len(c) == 3 else c[3])


class Layer:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    @staticmethod
    def _r(v):
        return int(math.floor(v + 0.5))

    def px(self, x, y, c):
        x, y = self._r(x), self._r(y)
        if 0 <= x < self.w and 0 <= y < self.h:
            self.im.putpixel((x, y), rgba(c))

    def rect(self, x0, y0, x1, y1, c):
        self.d.rectangle([self._r(x0), self._r(y0), self._r(x1), self._r(y1)], fill=rgba(c))

    def poly(self, pts, c):
        self.d.polygon([(self._r(x), self._r(y)) for x, y in pts], fill=rgba(c))

    def line(self, a, b, c, w=1):
        self.d.line([(self._r(a[0]), self._r(a[1])), (self._r(b[0]), self._r(b[1]))],
                    fill=rgba(c), width=max(1, int(round(w))))

    def ell(self, x0, y0, x1, y1, c):
        self.d.ellipse([self._r(x0), self._r(y0), self._r(x1), self._r(y1)], fill=rgba(c))

    def arc(self, box, a0, a1, c, w=1):
        self.d.arc([self._r(v) for v in box], a0, a1, fill=rgba(c), width=w)


def ik(a, b, l1, l2, sign):
    """Hai khuc xuong: tra ve khop giua (goi/khuyu)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    dist = max(1e-3, math.hypot(dx, dy))
    d = min(dist, l1 + l2 - 0.05)
    aa = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    h = math.sqrt(max(0.0, l1 * l1 - aa * aa))
    ux, uy = dx / dist, dy / dist
    mx, my = a[0] + ux * aa, a[1] + uy * aa
    return (mx - uy * h * sign, my + ux * h * sign)


def finish(base, fx, ink, flash=0.0, alpha=1.0):
    """Do sang/toi theo canh + vien + ghep lop hieu ung (glow) len tren."""
    a = np.array(base.im).astype(np.float32)
    o = a[..., 3] > 0
    p = np.pad(o, 1)
    top = ~p[:-2, 1:-1]
    left = ~p[1:-1, :-2]
    bot = ~p[2:, 1:-1]
    right = ~p[1:-1, 2:]
    lit = (top | left) & o
    shd = (bot | right) & o
    rgb = a[..., :3]
    rgb[lit] = rgb[lit] + (255 - rgb[lit]) * 0.16
    rgb[shd] = rgb[shd] * 0.70
    a[..., :3] = rgb
    # vien ngoai
    nb = np.pad(o, 1)
    edge = (~o) & (nb[:-2, 1:-1] | nb[2:, 1:-1] | nb[1:-1, :-2] | nb[1:-1, 2:])
    a[edge] = (*ink, 255)
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")
    im = Image.alpha_composite(im, fx.im)
    arr = np.array(im).astype(np.float32)
    if flash > 0:
        m = arr[..., 3] > 0
        arr[..., :3][m] = arr[..., :3][m] * (1 - flash) + 255 * flash
    arr[..., 3] *= alpha
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")


# ------------------------------------------------------------------- phong cach
PLAYER = dict(
    W=32, H=40, k=1.0, leg=11.0, torso=9.0, tw=3.4, legw=3, armw=2, head_r=4.0,
    coat=(30, 36, 58), coat_hi=(52, 70, 104), trim=(70, 200, 255), pants=(20, 24, 40),
    boot=(14, 16, 26), skin=(232, 200, 170), hair=(196, 206, 224), glow=(90, 205, 255),
    blade=(210, 232, 250), ink=(8, 10, 20), head="fox", weapon="katana", atk="slash",
    scarf=(70, 200, 255), aura="blue", cape=None, skirt=False)

CLONE = dict(PLAYER, coat=(52, 36, 92), coat_hi=(100, 72, 160), trim=(190, 140, 255),
             pants=(34, 22, 62), boot=(24, 16, 44), hair=(206, 190, 240), glow=(190, 140, 255),
             blade=(226, 208, 255), ink=(18, 8, 34), scarf=(190, 140, 255), aura="purple",
             ghost=True)

GUARD = dict(
    W=32, H=40, k=1.0, leg=10.5, torso=9.0, tw=3.7, legw=3, armw=2, head_r=4.6,
    coat=(118, 38, 44), coat_hi=(176, 64, 62), trim=(232, 184, 72), pants=(52, 22, 30),
    boot=(30, 16, 22), skin=(60, 36, 40), hair=(40, 20, 26), glow=(255, 200, 80),
    blade=(222, 224, 235), ink=(16, 8, 14), head="helm", weapon="scimitar", atk="slash",
    scarf=(200, 50, 50), aura=None, cape=None, skirt=False, helm=(86, 28, 34),
    horn=(236, 220, 190), pads=True)

SAMURAI = dict(
    W=56, H=64, k=1.55, leg=11.0, torso=9.0, tw=3.9, legw=3.4, armw=2.4, head_r=4.6,
    coat=(40, 28, 66), coat_hi=(86, 58, 140), trim=(176, 96, 240), pants=(22, 16, 40),
    boot=(16, 10, 28), skin=(60, 40, 70), hair=(60, 40, 90), glow=(176, 100, 255),
    blade=(214, 190, 255), ink=(10, 6, 20), head="kabuto", weapon="odachi", atk="slash",
    scarf=(176, 100, 255), aura="purple", cape=(34, 20, 58), skirt=False,
    helm=(30, 22, 50), horn=(200, 170, 240), pads=True)

WITCH = dict(
    W=56, H=64, k=1.5, leg=11.0, torso=8.5, tw=3.2, legw=2.6, armw=2.2, head_r=4.4,
    coat=(52, 100, 184), coat_hi=(130, 190, 245), trim=(226, 246, 255), pants=(40, 82, 160),
    boot=(40, 82, 160), skin=(232, 240, 252), hair=(170, 210, 245), glow=(150, 230, 255),
    blade=(200, 244, 255), ink=(14, 28, 62), head="crown", weapon="staff", atk="ice",
    scarf=(226, 246, 255), aura="ice", cape=(196, 226, 250), skirt=True)

BEAST = dict(
    W=56, H=64, k=1.5, leg=9.0, torso=10.0, tw=7.2, legw=5.2, armw=4.6, head_r=4.8,
    coat=(66, 40, 36), coat_hi=(110, 64, 50), trim=(255, 140, 50), pants=(46, 28, 26),
    boot=(36, 22, 20), skin=(86, 52, 44), hair=(40, 24, 22), glow=(255, 150, 50),
    blade=(255, 190, 90), ink=(16, 8, 8), head="hulk", weapon="fists", atk="smash",
    scarf=(255, 140, 50), aura="lava", cape=None, skirt=False, horn=(150, 70, 46),
    pads=True, hulk=True)


# --------------------------------------------------------------------- tu the
def pose_for(S, state, i, n):
    L = S["leg"]
    t = i / n
    br = math.sin(t * TAU)
    ph = t * TAU
    hulk = S.get("hulk", False)
    P = dict(hip=(0, -L + 1.0), lean=0.06, ff=(3.5, 0), fb=(-3.5, 0), hf=(6, -12), hb=(-2.5, -12.5),
             bang=-0.9, head_dx=0.8, sway=0.0, flash=0.0, fx=None, glow=1.0, lie=False,
             hand_open=False)
    if hulk:
        P.update(hf=(10, -6), hb=(-10, -6), ff=(5, 0), fb=(-5, 0), lean=0.18)
    if state == "idle":
        P["hip"] = (0, -L + 1.0 + 0.7 * br)
        P["hf"] = (P["hf"][0], P["hf"][1] + 0.5 * br)
        P["hb"] = (P["hb"][0], P["hb"][1] + 0.4 * br)
        P["sway"] = br
        P["glow"] = 0.75 + 0.25 * math.sin(t * TAU + 1)
        if hulk:
            P["hf"] = (10, -6 + 1.0 * br)
            P["hb"] = (-10, -6 + 1.0 * br)
    elif state == "walk":
        sw = math.sin(ph)
        stride = 5.0 if not hulk else 4.0
        lift = 3.0 if not hulk else 2.0
        P["ff"] = (stride * sw, -lift * max(0.0, math.cos(ph)))
        P["fb"] = (-stride * sw, -lift * max(0.0, -math.cos(ph)))
        P["hip"] = (0, -L + 1.2 - 0.9 * abs(math.cos(ph)))
        P["lean"] = 0.20 if not hulk else 0.3
        P["hf"] = (3.0 - 3.5 * sw, -11.5 + 0.8 * abs(sw)) if not hulk else (9 - 3 * sw, -6 + abs(sw))
        P["hb"] = (-2.0 + 4.0 * sw, -12.0 - 0.6 * math.cos(ph)) if not hulk else (-9 + 3 * sw, -6 + abs(sw))
        P["bang"] = 2.7
        P["sway"] = -1.0
        P["head_dx"] = 1.4
    elif state == "attack":
        f = [
            dict(lean=-0.16, hf=(-5.0, -19.0), hb=(-1.0, -16.0), bang=2.3, hip=(-0.5, -L + 1.0), ff=(4, 0), fb=(-5, 0), fx=("wind", 0)),
            dict(lean=0.40, hf=(11.5, -14.5), hb=(6.5, -13.0), bang=0.15, hip=(1.5, -L + 0.2), ff=(6, 0), fb=(-5, 0), fx=("slash", 1)),
            dict(lean=0.48, hf=(12.0, -9.0), hb=(7.5, -10.5), bang=-0.6, hip=(2.0, -L + 0.4), ff=(6.5, 0), fb=(-5, 0), fx=("slash", 2)),
            dict(lean=0.16, hf=(7.0, -12.0), hb=(2.0, -12.5), bang=-0.9, hip=(0.5, -L + 0.9), ff=(4, 0), fb=(-3.5, 0), fx=("fade", 3)),
        ][min(i, 3)]
        P.update(f)
        if hulk:
            hh = [dict(hf=(-6, -21), hb=(-9, -19)), dict(hf=(13, -7), hb=(11, -9)),
                  dict(hf=(14, -2), hb=(12, -4)), dict(hf=(9, -6), hb=(5, -7))][min(i, 3)]
            P.update(hh)
    elif state == "block":
        P["hip"] = (-0.5, -L + 2.6 + 0.3 * br)
        P["lean"] = -0.04
        P["hf"] = (7.0, -14.5)
        P["hb"] = (3.0, -13.0)
        P["bang"] = 1.4
        P["ff"], P["fb"] = (4.5, 0), (-4.5, 0)
        P["fx"] = ("shield", i)
        if hulk:
            P["hf"], P["hb"] = (8, -12), (4, -11)
    elif state == "hurt":
        if i == 0:
            P.update(lean=-0.45, hip=(-1.2, -L + 1.2), hf=(-5, -14), hb=(-8, -11), head_dx=-1.5,
                     ff=(5, 0), fb=(-5, 0), bang=2.0, flash=0.4)
        else:
            P.update(lean=-0.28, hip=(-0.8, -L + 2.0), hf=(1, -12), hb=(-5, -11), head_dx=-0.8,
                     ff=(4, 0), fb=(-3, 0), bang=1.2)
        P["glow"] = 0.5
    elif state == "death":
        seq = [
            dict(lean=-0.55, hip=(-1.5, -L + 1.6), ff=(4, 0), fb=(-3, -1), hf=(-3, -15), hb=(-8, -12), flash=0.35),
            dict(lean=-0.95, hip=(-3.0, -L + 5.0), ff=(5, -1), fb=(0, 0), hf=(-8, -12), hb=(-10, -8), head_dx=-1.5),
            dict(lean=-1.35, hip=(-4.0, -L + 8.0), ff=(8, -1), fb=(3, 0), hf=(-12, -6), hb=(-12, -3), head_dx=-1.5),
            dict(lean=-1.52, hip=(-1.0, -3.2), ff=(10, -1), fb=(8, 0), hf=(-11, -2), hb=(-9, -1), head_dx=-1.5, lie=True),
            dict(lean=-1.56, hip=(0.0, -2.6), ff=(10.5, -0.5), fb=(9, 0), hf=(-12, -1.5), hb=(-8, -1), head_dx=-1.2, lie=True),
        ][min(i, 4)]
        P.update(seq)
        P["glow"] = max(0.0, 1.0 - i * 0.35)
        P["bang"] = 0.0 if i >= 3 else 2.5
        P["sway"] = 0.0
    # tu the cam vu khi theo loai vu khi
    w = S["weapon"]
    if w == "odachi" and state in ("idle", "block"):
        P["bang"] = 1.0
    if w == "odachi" and state != "death":
        hf = P["hf"]
        ang = P["bang"]
        P["hb"] = (hf[0] - math.cos(ang) * 3.2, hf[1] + math.sin(ang) * 3.2 + 0.4)
    if w == "staff" and state not in ("death", "attack", "hurt"):
        P["hf"] = (7.0, -13.0 + 0.5 * br)
        P["hb"] = (-2.0, -12.5)
        P["bang"] = math.pi / 2 + 0.08
    if w == "staff" and state == "attack":
        P["bang"] = [math.pi / 2 - 0.2, 0.25, 0.05, 0.9][min(i, 3)]
        P["hb"] = (P["hf"][0] - 4, P["hf"][1] + 0.3)
    if S.get("skirt") and state == "walk":
        P["fx_float"] = 1
    return P


# ------------------------------------------------------------- ve nhan vat
def draw_char(S, state, i, n):
    W, H, k = S["W"], S["H"], S["k"]
    cx, gy = W // 2, H - 3
    pose = pose_for(S, state, i, n)
    base, fx = Layer(W, H), Layer(W, H)

    def P(x, y):
        return (cx + x * k, gy + y * k)

    th = pose["lean"]
    ax, ay = math.sin(th), -math.cos(th)         # truc than (huong len)
    px_, py_ = math.cos(th), math.sin(th)        # vuong goc (huong truoc)
    hip = P(*pose["hip"])
    Tl = S["torso"] * k
    tw = S["tw"] * k
    chest = (hip[0] + ax * Tl, hip[1] + ay * Tl)
    neck = (chest[0] + ax * 1.2 * k, chest[1] + ay * 1.2 * k)
    hr = S["head_r"] * k
    head = (neck[0] + ax * (hr * 0.85) + pose["head_dx"] * k * 0.6, neck[1] + ay * (hr * 0.85))
    shoulder = (chest[0] - ax * 1.4 * k, chest[1] - ay * 1.4 * k)
    sway = pose["sway"]
    glow = pose["glow"]
    GL = S["glow"]
    skirt = S.get("skirt", False)
    hulk = S.get("hulk", False)
    legl = S["leg"] * k * 0.54
    arml = (4.6 if not hulk else 5.2) * k

    def limb(a, b, l1, l2, wd, col, sign, hand=None, hand_col=None):
        m = ik(a, b, l1, l2, sign)
        base.line(a, m, col, wd)
        base.line(m, b, col, wd)
        if hand:
            base.rect(b[0] - hand / 2, b[1] - hand / 2, b[0] + hand / 2, b[1] + hand / 2, hand_col)

    ft_b, ft_f = P(*pose["fb"]), P(*pose["ff"])
    hand_b, hand_f = P(*pose["hb"]), P(*pose["hf"])
    hand_sz = max(2, int(round(2 * k)))

    # --- tay sau
    arm_dark = dark(S["coat"], 0.25)
    sh_b = (shoulder[0] - px_ * 1.3 * k, shoulder[1] - py_ * 1.3 * k)
    limb(sh_b, hand_b, arml, arml, S["armw"] * k, arm_dark, 1, hand_sz, S["skin"] if S["head"] in ("crown",) else S["pants"])

    # --- ao choang / cape phia sau
    if S.get("cape"):
        trail = 5 + 2.5 * (1 if state == "walk" else 0) + sway * 1.2
        trail = trail if not pose["lie"] else 3
        bot_y = hip[1] + (7 if S["head"] != "crown" else 12) * k
        pts = [(shoulder[0] - px_ * 1.2 * k, shoulder[1]),
               (shoulder[0] - (trail + 3) * k, shoulder[1] + 5 * k),
               (hip[0] - (trail + 4.5) * k + sway * k, bot_y),
               (hip[0] - 3.2 * k, hip[1] + 3 * k)]
        base.poly(pts, S["cape"])
        base.line(pts[1], pts[2], light(S["cape"], 0.2), 1)

    # --- chan sau + chan truoc (ve chan sau truoc)
    legs_sign = -1
    if not skirt:
        hb_ = (hip[0] - px_ * 1.0 * k, hip[1] + 1)
        limb(hb_, ft_b, legl, legl, S["legw"] * k, dark(S["pants"], 0.2), legs_sign)
        base.rect(ft_b[0] - 1.5 * k, ft_b[1] - 1 * k, ft_b[0] + 2.5 * k, ft_b[1], S["boot"])

    # --- toc / dai sau dau (hair, scarf)
    def tail(start, length, wd, col, wave, droop=1.0, steps=4):
        pts = [start]
        x, y = start
        for j in range(1, steps + 1):
            u = j / steps
            x = start[0] - (length * u) * k * (1.0 + (0.35 if state == "walk" else 0.0)) + wave * math.sin(u * 3 + sway) * k * 0.8
            y = start[1] + length * 0.35 * u * k * droop + abs(wave) * u * k * 0.5
            pts.append((x, y))
        for a, b in zip(pts, pts[1:]):
            base.line(a, b, col, wd)

    if S["head"] == "fox":
        tail((head[0] - 2.5 * k, head[1] - 0.5 * k), 9.0, 3 * k, dark(S["hair"], 0.15), 1.2, 1.4, 5)
        tail((head[0] - 2.0 * k, head[1] + 1.0 * k), 7.5, 2 * k, S["hair"], 1.0, 1.8, 5)
    elif S["head"] == "crown":
        tail((head[0] - 3.5 * k, head[1] - 1.0 * k), 13.0, 4.5 * k, S["hair"], 1.6, 2.6, 6)
        tail((head[0] - 3.0 * k, head[1] + 1.0 * k), 10.0, 3.0 * k, light(S["hair"], 0.3), 1.2, 3.2, 6)
    if S["head"] in ("fox", "helm", "kabuto") and S.get("scarf"):
        # khan quang co bay phia sau
        s0 = (neck[0] - 1.0 * k, neck[1] + 0.5 * k)
        wl = 7.0 + (4 if state == "walk" else 0) + (3 if state == "attack" else 0)
        tail(s0, wl, 2 * k, S["scarf"], 1.0, 0.6, 4)

    # --- than
    tw_h, tw_c = tw * 0.95, tw * 1.1
    quad = [(hip[0] - px_ * tw_h, hip[1] - py_ * tw_h), (hip[0] + px_ * tw_h, hip[1] + py_ * tw_h),
            (chest[0] + px_ * tw_c, chest[1] + py_ * tw_c), (chest[0] - px_ * tw_c, chest[1] - py_ * tw_c)]
    base.poly(quad, S["coat"])
    # vien ao + highlight
    mid_c = (chest[0] + px_ * tw_c * 0.2, chest[1] + py_ * tw_c * 0.2)
    base.line((chest[0] - px_ * tw_c * 0.7, chest[1] - py_ * tw_c * 0.7 + k), (hip[0] + px_ * tw_h * 0.6, hip[1] + py_ * tw_h * 0.6), S["coat_hi"], max(1, int(k)))
    base.line((chest[0] + px_ * tw_c * 0.85, chest[1] + py_ * tw_c * 0.85), (hip[0] + px_ * tw_h * 0.85, hip[1] + py_ * tw_h * 0.85), S["trim"], max(1, int(round(k * 0.8))))
    # that lung
    belt_a = (hip[0] - px_ * tw_h, hip[1] - py_ * tw_h - 0.5 * k)
    belt_b = (hip[0] + px_ * tw_h, hip[1] + py_ * tw_h - 0.5 * k)
    base.line(belt_a, belt_b, S["trim"] if not skirt else light(S["coat"], .4), max(1, int(round(1.4 * k))))
    if S.get("pads"):
        pr = 2.6 * k if not hulk else 4.2 * k
        sp = (shoulder[0] + px_ * 0.4 * k, shoulder[1] - 0.2 * k)
        base.ell(sp[0] - pr, sp[1] - pr * 0.7, sp[0] + pr, sp[1] + pr * 0.9, S["coat_hi"] if S["head"] != "helm" else S["trim"])
        base.line((sp[0] - pr, sp[1] + pr * 0.2), (sp[0] + pr, sp[1] + pr * 0.2), S["trim"], 1)
    # hakama / vay
    sway_hem = sway * 1.0 * k + (-pose["lean"] * 4 * k)
    if skirt:
        hem_y = gy - 0.5 * k + (-2 * k if pose.get("fx_float") else 0)
        flare = 6.8 * k + (1.0 * abs(sway) * k)
        sk = [(hip[0] - tw_h, hip[1]), (hip[0] + tw_h, hip[1]),
              (hip[0] + flare + 1.5 * k + (1.5 * k if state == "walk" else 0), hem_y),
              (hip[0] - flare - 2.5 * k + sway_hem * 0.5, hem_y)]
        base.poly(sk, S["coat"])
        base.line((hip[0] + 1 * k, hip[1] + 2 * k), (hip[0] + flare * 0.75, hem_y), S["coat_hi"], 1)
        base.line((hip[0] - 1.5 * k, hip[1] + 2 * k), (hip[0] - flare * 0.55 + sway_hem * 0.3, hem_y), dark(S["coat"], .2), 1)
        base.line((hip[0] - flare - 2.5 * k + sway_hem * 0.5, hem_y), (hip[0] + flare + 1.5 * k, hem_y), S["trim"], 1)
    elif not pose["lie"] and not hulk:
        hk = [(hip[0] - tw_h, hip[1] - 0.5), (hip[0] + tw_h, hip[1] - 0.5),
              (hip[0] + tw_h + 1.2 * k + sway_hem * 0.2, hip[1] + 5.5 * k),
              (hip[0] - tw_h - 1.0 * k + sway_hem, hip[1] + 5.8 * k)]
        base.poly(hk, S["coat"])
        base.line(hk[3], hk[2], S["trim"], 1)

    # --- chan truoc
    if not skirt:
        hf_ = (hip[0] + px_ * 1.0 * k, hip[1] + 1)
        limb(hf_, ft_f, legl, legl, S["legw"] * k, S["pants"], legs_sign)
        base.rect(ft_f[0] - 1.5 * k, ft_f[1] - 1 * k, ft_f[0] + 3.0 * k, ft_f[1], S["boot"])
        base.line((ft_f[0] - 1 * k, ft_f[1] - 1 * k), (ft_f[0] + 2.5 * k, ft_f[1] - 1 * k), S["trim"], 1)
    else:
        # giay nhon lo ra duoi vay
        for ft in (ft_b, ft_f):
            base.rect(ft[0] - 1 * k, gy - 0.6 * k - (2 * k if pose.get("fx_float") else 0), ft[0] + 2.5 * k,
                      gy - (2 * k if pose.get("fx_float") else 0), S["boot"])

    # --- dau
    draw_head(S, base, fx, head, hr, k, pose, state, i)

    # --- hulk: vet nut dung nham tren co the
    if hulk:
        for (a, b) in [((-3, 3), (0, 7)), ((2, 5), (4, 9)), ((-1, 8), (-3, 12))]:
            p0 = (chest[0] + a[0] * k, chest[1] + a[1] * k)
            p1 = (chest[0] + b[0] * k, chest[1] + b[1] * k)
            fx.line(p0, p1, rgba(S["trim"], int(255 * (0.55 + 0.45 * glow))), 1)

    # --- tay truoc + vu khi
    sh_f = (shoulder[0] + px_ * 1.0 * k, shoulder[1] + py_ * 1.0 * k)
    skin_hand = S["skin"] if S["head"] in ("crown",) else S["pants"]
    if S["weapon"] in ("fists",):
        skin_hand = dark(S["coat_hi"], 0.1)
    draw_weapon(S, base, fx, hand_f, hand_b, pose, state, i, k, glow)
    limb(sh_f, hand_f, arml, arml, S["armw"] * k, S["coat"], 1, hand_sz if not hulk else int(5 * k * 0.8), skin_hand)
    if S["weapon"] in ("odachi",):
        base.rect(hand_b[0] - 1, hand_b[1] - 1, hand_b[0] + 1, hand_b[1] + 1, S["pants"])

    # --- hieu ung
    draw_fx(S, fx, pose, state, i, n, k, cx, gy, hip, chest, hand_f, head, glow)
    if S.get("ghost"):
        pass
    img = finish(base, fx, S["ink"], flash=pose["flash"])
    if S.get("ghost"):
        # anh du: cac ban sao mo lui phia sau de tao cam giac phan than
        ghost = Image.new("RGBA", img.size, (0, 0, 0, 0))
        arr = np.array(img).astype(np.float32)
        for off, a in ((-5, 0.18), (-3, 0.30)):
            sh = np.roll(arr, off, axis=1)
            if off < 0:
                sh[:, off:, :] = 0
            sh[..., 3] *= a
            ghost = Image.alpha_composite(ghost, Image.fromarray(sh.astype(np.uint8), "RGBA"))
        img = Image.alpha_composite(ghost, img)
        arr = np.array(img).astype(np.float32)
        arr[..., 3] *= 0.92
        img = Image.fromarray(arr.astype(np.uint8), "RGBA")
    return img


def draw_head(S, base, fx, head, hr, k, pose, state, i):
    hx, hy = head
    kind = S["head"]
    GL = S["glow"]
    if kind == "fox":
        base.ell(hx - hr, hy - hr, hx + hr, hy + hr, S["coat"])            # mu trum dau
        base.ell(hx - hr * 1.0, hy - hr * 0.8, hx - hr * 0.1, hy + hr * 0.6, dark(S["hair"], 0.35))  # toc sau gay
        mask = [(hx - 2.6 * k, hy - 3.0 * k), (hx + 3.0 * k, hy - 3.2 * k), (hx + 5.6 * k, hy + 1.6 * k),
                (hx + 3.0 * k, hy + 3.8 * k), (hx - 2.6 * k, hy + 3.4 * k)]
        base.poly(mask, (240, 242, 248))
        for sgn, off in ((0, 0),):
            ear_b = (hx - 2.2 * k, hy - 3.0 * k)
            base.poly([(hx - 2.8 * k, hy - 2.6 * k), (hx - 0.4 * k, hy - 3.2 * k), (hx - 2.2 * k, hy - 7.6 * k)], (240, 242, 248))
            base.poly([(hx + 0.4 * k, hy - 3.2 * k), (hx + 3.0 * k, hy - 2.8 * k), (hx + 2.8 * k, hy - 7.4 * k)], (240, 242, 248))
            base.poly([(hx - 2.2 * k, hy - 3.2 * k), (hx - 1.0 * k, hy - 3.4 * k), (hx - 2.1 * k, hy - 5.8 * k)], S["coat"])
            base.poly([(hx + 1.2 * k, hy - 3.4 * k), (hx + 2.4 * k, hy - 3.2 * k), (hx + 2.5 * k, hy - 5.6 * k)], S["coat"])
        # vach xanh tren mat na
        base.line((hx + 0.5 * k, hy + 0.9 * k), (hx + 4.2 * k, hy + 1.6 * k), (60, 150, 230), 1)
        base.px(hx + 1.5 * k, hy + 3.0 * k, (60, 150, 230))
        # mat phat sang
        eye = (hx + 1.6 * k, hy - 0.8 * k)
        base.rect(eye[0], eye[1], eye[0] + 1.3 * k, eye[1] + 0.6 * k, (20, 30, 60))
        fx.px(eye[0] + 0.5 * k, eye[1], rgba(GL))
        fx.px(eye[0] + 1.0 * k, eye[1], rgba((255, 255, 255)))
    elif kind == "helm":
        base.ell(hx - hr, hy - hr, hx + hr, hy + hr, S["helm"])
        base.rect(hx - hr, hy - 0.6 * k, hx + hr * 1.0, hy + hr * 0.95, S["skin"])
        base.line((hx - hr, hy - 1.8 * k), (hx + hr, hy - 1.8 * k), (210, 50, 50), max(1, int(1.6 * k)))  # bang tran do
        base.line((hx - hr, hy - 1.8 * k), (hx - hr - 3 * k, hy - 0.5 * k + 1.2 * math.sin(i)), (210, 50, 50), 1)
        for dx, dy, tx, ty in ((-2.8, -3.3, -4.6, -7.6), (1.8, -3.6, 4.2, -7.8)):
            base.poly([(hx + dx * k, hy + dy * k), (hx + (dx + 2.0) * k, hy + (dy + 0.2) * k), (hx + tx * k, hy + ty * k)], S["horn"])
        fx.rect(hx + 1.2 * k, hy + 0.1 * k, hx + 3.2 * k, hy + 0.8 * k, rgba(GL))
    elif kind == "kabuto":
        base.ell(hx - hr, hy - hr, hx + hr, hy + hr, S["helm"])
        base.rect(hx - hr * 0.95, hy - 0.2 * k, hx + hr * 1.05, hy + hr * 0.95, (22, 14, 36))   # mat na
        base.poly([(hx - hr, hy - 0.5 * k), (hx - hr - 3 * k, hy + 3 * k), (hx - hr * 0.6, hy + 2 * k)], S["coat"])  # shikoro
        # sung/crest lon cong len
        base.poly([(hx - 2.2 * k, hy - 3.6 * k), (hx - 0.5 * k, hy - 3.8 * k), (hx - 6.2 * k, hy - 10.5 * k), (hx - 5.0 * k, hy - 6.5 * k)], S["horn"])
        base.poly([(hx + 0.5 * k, hy - 3.8 * k), (hx + 2.4 * k, hy - 3.4 * k), (hx + 6.4 * k, hy - 10.8 * k), (hx + 4.6 * k, hy - 6.4 * k)], S["horn"])
        base.line((hx - hr, hy - 3 * k), (hx + hr, hy - 3.2 * k), S["trim"], max(1, int(k)))
        fx.rect(hx + 1.2 * k, hy + 0.4 * k, hx + 3.4 * k, hy + 1.2 * k, rgba(S["glow"]))
        fx.px(hx + 2.4 * k, hy + 0.7 * k, rgba((255, 255, 255)))
    elif kind == "crown":
        base.ell(hx - hr * 1.0, hy - hr * 1.0, hx + hr * 0.95, hy + hr * 1.0, S["skin"])
        base.ell(hx - hr * 1.1, hy - hr * 1.1, hx + hr * 0.3, hy + hr * 0.3, S["hair"])  # mai toc
        base.rect(hx - hr * 0.8, hy - hr * 1.1, hx + hr * 0.8, hy - hr * 0.55, S["hair"])
        for dx, h_ in ((-2.5, 5.5), (-0.5, 7.2), (1.6, 5.8)):
            base.poly([(hx + dx * k - 1 * k, hy - 3.8 * k), (hx + dx * k + 1 * k, hy - 3.8 * k), (hx + dx * k, hy - h_ * k - 2 * k)], (210, 245, 255))
        eye = (hx + 1.5 * k, hy - 0.2 * k)
        base.rect(eye[0], eye[1], eye[0] + 1.5 * k, eye[1] + 0.7 * k, (40, 90, 170))
        fx.px(eye[0] + 0.6 * k, eye[1], rgba((190, 240, 255)))
        base.px(hx + 2.8 * k, hy + 2.0 * k, (210, 120, 140))   # moi
    elif kind == "hulk":
        base.ell(hx - hr * 1.1, hy - hr * 0.9, hx + hr * 1.1, hy + hr * 1.0, S["skin"])
        base.rect(hx - hr, hy + 0.5 * k, hx + hr * 1.1, hy + hr * 1.0, dark(S["skin"], 0.2))
        for dx, tx, ty in ((-3.5, -7.8, -9.5), (2.2, 6.4, -10.0)):
            base.poly([(hx + dx * k, hy - 2.5 * k), (hx + (dx + 3) * k, hy - 2.2 * k), (hx + tx * k, hy + ty * k * 0.9)], S["horn"])
            base.line((hx + (dx + 1.2) * k, hy - 2.5 * k), (hx + tx * k * 0.92, hy + ty * k * 0.78), S["trim"], 1)
        fx.rect(hx + 0.8 * k, hy - 0.8 * k, hx + 3.4 * k, hy + 0.2 * k, rgba(S["glow"]))
        for jx in (-2, 0, 2):   # rang
            base.px(hx + jx * k + 1.5 * k, hy + 3.0 * k, (250, 220, 150))


def draw_weapon(S, base, fx, hand_f, hand_b, pose, state, i, k, glow):
    w = S["weapon"]
    GL = S["glow"]
    ang = pose["bang"]
    dx, dy = math.cos(ang), -math.sin(ang)
    if w in ("katana", "odachi"):
        ln = (13.5 if w == "katana" else 14.0) * k
        tip = (hand_f[0] + dx * ln, hand_f[1] + dy * ln)
        back = (hand_f[0] - dx * 2.2 * k, hand_f[1] - dy * 2.2 * k)
        fx.line(hand_f, tip, rgba(GL, int(90 * glow)), 4)                       # quang sang quanh luoi
        base.line(back, hand_f, (50, 40, 60), 2)                                 # cán
        base.line(hand_f, tip, S["blade"], max(1, int(round(1.3 * k))))
        fx.line(hand_f, tip, rgba(light(GL, 0.7), int(255 * glow)), 1)           # loi sang
        gp = (hand_f[0] + dx * 1.0 * k, hand_f[1] + dy * 1.0 * k)
        base.line((gp[0] - dy * 1.6 * k, gp[1] + dx * 1.6 * k), (gp[0] + dy * 1.6 * k, gp[1] - dx * 1.6 * k), S["trim"], 1)  # tsuba
    elif w == "scimitar":
        ln = 12.0 * k
        mid = (hand_f[0] + dx * ln * 0.55, hand_f[1] + dy * ln * 0.55 - 1.0 * k)
        tip = (hand_f[0] + dx * ln, hand_f[1] + dy * ln + 1.2 * k)
        base.line((hand_f[0] - dx * 2 * k, hand_f[1] - dy * 2 * k), hand_f, (70, 40, 40), 2)
        base.line(hand_f, mid, S["blade"], max(1, int(1.4 * k)))
        base.line(mid, tip, light(S["blade"], 0.3), max(1, int(1.4 * k)))
        gp = (hand_f[0] + dx * 1.0 * k, hand_f[1] + dy * 1.0 * k)
        base.line((gp[0] - dy * 1.4 * k, gp[1] + dx * 1.4 * k), (gp[0] + dy * 1.4 * k, gp[1] - dx * 1.4 * k), S["trim"], 1)
    elif w == "staff":
        top = (hand_f[0] + dx * 12.5 * k, hand_f[1] + dy * 12.5 * k)
        bot = (hand_f[0] - dx * 11.0 * k, hand_f[1] - dy * 11.0 * k)
        base.line(bot, top, (150, 120, 90), max(1, int(round(1.4 * k))))
        # tinh the bang o dinh
        cx_, cy_ = top
        base.poly([(cx_, cy_ - 3.6 * k), (cx_ + 2.0 * k, cy_), (cx_, cy_ + 2.6 * k), (cx_ - 2.0 * k, cy_)], (190, 240, 255))
        base.line((cx_, cy_ - 3.6 * k), (cx_, cy_ + 2.6 * k), (240, 252, 255), 1)
        fx.ell(cx_ - 4 * k, cy_ - 4 * k, cx_ + 4 * k, cy_ + 4 * k, rgba(GL, int(60 * glow)))
    elif w == "fists":
        for h_, sz in ((hand_f, 2.6), (hand_b, 2.4)):
            r = sz * k
            base.ell(h_[0] - r, h_[1] - r, h_[0] + r, h_[1] + r, S["coat_hi"])
            fx.px(h_[0] - 1, h_[1], rgba(S["trim"]))
            fx.px(h_[0] + 1, h_[1] + 1, rgba(S["trim"]))


def sparkles(fx, seed, count, box, col, t, rise=6):
    rnd = random.Random(seed)
    x0, y0, x1, y1 = box
    for j in range(count):
        bx = rnd.uniform(x0, x1)
        by = rnd.uniform(y0, y1)
        ph = (t + rnd.random()) % 1.0
        fx.px(bx + math.sin(ph * 6 + j) * 1.2, by - ph * rise, rgba(col, int(230 * (1 - ph))))


def flames(fx, x0, x1, gy, t, cols, height, seed=3, count=7):
    rnd = random.Random(seed)
    for j in range(count):
        bx = rnd.uniform(x0, x1)
        ph = (t + rnd.random()) % 1.0
        hgt = height * (0.5 + 0.5 * rnd.random()) * (1 - ph * 0.6)
        y = gy - ph * height * 0.8
        col = cols[j % len(cols)]
        fx.line((bx, y), (bx + math.sin(ph * 5 + j) * 1.2, y - hgt * 0.5), rgba(col, int(230 * (1 - ph * 0.7))), 1)


def draw_fx(S, fx, pose, state, i, n, k, cx, gy, hip, chest, hand_f, head, glow):
    GL = S["glow"]
    t = i / n
    kind = pose["fx"]
    atk = S["atk"]
    if state == "idle" and S.get("aura"):
        aura = S["aura"]
        if aura in ("blue", "purple"):
            flames(fx, cx - 7 * k, cx + 7 * k, gy, t, [GL, light(GL, .5), mix(GL, (255, 255, 255), .8)], 6 * k, seed=5, count=6)
        elif aura == "ice":
            sparkles(fx, 11, 7, (cx - 12 * k, gy - 30 * k, cx + 12 * k, gy), (220, 250, 255), t, 6)
        elif aura == "lava":
            sparkles(fx, 12, 8, (cx - 14 * k, gy - 22 * k, cx + 14 * k, gy), (255, 170, 60), t, 8)
    if state == "walk" and S.get("aura") in ("blue", "purple"):
        flames(fx, cx - 8 * k, cx + 2 * k, gy, t, [GL, light(GL, .4)], 4 * k, seed=7, count=5)
    if state == "walk" and S.get("aura") == "lava":
        sparkles(fx, 21, 5, (cx - 12 * k, gy - 8 * k, cx + 12 * k, gy), (255, 170, 60), t, 5)
    if state == "death" and glow > 0 and S.get("aura") in ("blue", "purple", "lava", "ice"):
        sparkles(fx, 30 + i, 10, (cx - 14 * k, gy - 6 * k, cx + 14 * k, gy), GL, t, 8)
    if not kind:
        return
    name, step = kind
    if name == "slash" and atk == "slash":
        r = (7.5 if step == 1 else 6.0) * k
        ccx, ccy = hand_f[0] - 5.5 * k, hand_f[1] + 1 * k
        a0, a1 = (-78, 78) if step == 1 else (-55, 60)
        for off, wdt, col in ((0, 3, rgba(GL, 200)), (-1, 2, rgba(light(GL, .6), 255)), (-2, 1, (255, 255, 255, 255))):
            rr = r + off
            fx.arc((ccx - rr, ccy - rr * 1.7, ccx + rr, ccy + rr * 1.7), a0, a1, col, wdt)
        # vet cong mo phia sau (cresent trail)
        fx.arc((ccx - r - 3 * k, ccy - r * 1.8, ccx + r - 3 * k, ccy + r * 1.8), a0 + 8, a1 - 8, rgba(GL, 90), 2)
        sparkles(fx, 40 + step, 5, (ccx + r * 0.3, ccy - r, ccx + r, ccy + r), light(GL, .6), t, 4)
    elif name == "wind":
        sparkles(fx, 44, 4, (hand_f[0] - 3, hand_f[1] - 3, hand_f[0] + 3, hand_f[1] + 3), light(GL, .6), 0.3, 3)
    elif name == "slash" and atk == "ice":
        # gai bang moc len truoc mat
        base_x = cx + 10 * k
        count = 3 if step == 1 else 4
        for j in range(count):
            bx = base_x + j * 5 * k
            hgt = (9 + 4 * math.sin(j + 1)) * k * (0.6 if step == 1 else 1.0) * (1.0 + j * 0.08)
            fx.poly([(bx - 2 * k, gy), (bx + 2 * k, gy), (bx + 0.5 * k, gy - hgt)], rgba((150, 220, 255), 235))
            fx.line((bx + 0.3 * k, gy), (bx + 0.5 * k, gy - hgt * 0.9), (240, 252, 255, 255), 1)
        sparkles(fx, 55, 8, (cx + 8 * k, gy - 18 * k, cx + 26 * k, gy), (230, 252, 255), t, 6)
    elif name == "slash" and atk == "smash":
        bx = cx + 12 * k + (2 * k if step == 2 else 0)
        for j in range(7):
            ang = -math.pi * (0.1 + 0.8 * j / 6)
            ln = (8 + 7 * math.sin(j * 1.7 + 1)) * k * (1.0 if step == 1 else 0.8)
            c = [(255, 220, 90), (255, 140, 50), (230, 70, 30)][j % 3]
            fx.line((bx, gy), (bx + math.cos(ang) * ln, gy + math.sin(ang) * ln), rgba(c, 240), 2)
        fx.ell(bx - 5 * k, gy - 4 * k, bx + 5 * k, gy + 1, rgba((255, 190, 80), 140))
        sparkles(fx, 66, 9, (bx - 8 * k, gy - 6 * k, bx + 14 * k, gy), (255, 200, 90), t, 10)
    elif name == "fade":
        sparkles(fx, 77, 4, (hand_f[0] - 2, hand_f[1] - 8, hand_f[0] + 10, hand_f[1]), light(GL, .6), 0.5, 4)
    elif name == "shield":
        scx, scy = chest[0] + 8 * k, chest[1] + 3 * k
        r = (11.5 + (0.9 if step % 2 else 0.0)) * k
        pts = [(scx + math.cos(a_) * r * 0.78, scy + math.sin(a_) * r) for a_ in [TAU * j / 6 + (0.2 if step % 2 else 0) for j in range(6)]]
        fx.poly(pts, rgba(GL, 70))
        for a_, b_ in zip(pts, pts[1:] + pts[:1]):
            fx.line(a_, b_, rgba(light(GL, .4), 255), 1)
        for a_ in pts[::2]:
            fx.line((scx, scy), a_, rgba(GL, 150), 1)
        fx.px(scx, scy, (255, 255, 255, 255))


# ------------------------------------------------------------------ xuat file
FRAMES = {"idle": 4, "walk": 6, "attack": 4, "block": 2, "hurt": 2, "death": 5}
CHARS = [
    ("player", PLAYER), ("clone", CLONE), ("guard", GUARD),
    (os.path.join("bosses", "bamboo_samurai"), SAMURAI),
    (os.path.join("bosses", "ice_witch"), WITCH),
    (os.path.join("bosses", "lava_beast"), BEAST),
]


def main():
    sheets = []
    for folder, style in CHARS:
        rows = []
        for state, n in FRAMES.items():
            d = os.path.join(OUT, folder, state)
            os.makedirs(d, exist_ok=True)
            for old in os.listdir(d):
                if old.lower().endswith(".png"):
                    os.remove(os.path.join(d, old))
            frames = []
            for i in range(n):
                img = draw_char(style, state, i, n)
                img.save(os.path.join(d, f"{i:02d}.png"))
                frames.append(img)
            rows.append(frames)
        sheets.append(rows)
    # anh xem truoc
    scale = 3
    pad = 4
    total_w = 0
    row_h = []
    for rows in sheets:
        w = sum(len(r) for r in rows) * (rows[0][0].width + pad) + pad * 8
        total_w = max(total_w, w)
    total_w = int(total_w * scale)
    heights = [rows[0][0].height * scale + pad * 2 for rows in sheets]
    sheet = Image.new("RGBA", (total_w, sum(heights)), (22, 26, 40, 255))
    y = 0
    for rows, hh in zip(sheets, heights):
        x = pad * scale
        for frames in rows:
            for img in frames:
                big = img.resize((img.width * scale, img.height * scale), Image.NEAREST)
                sheet.alpha_composite(big, (x, y + pad))
                x += (img.width + pad) * scale
            x += pad * scale * 2
        y += hh
    sheet.save(os.path.join("assets", "preview_sheet.png"))
    print("Da tao sprite trong", OUT)


if __name__ == "__main__":
    main()
