"""Chuyen dong lien tuc cho nhan vat (Ninja Bao Thu).

Y tuong: cu chi tay chi dieu khien *y dinh* (intent) va *van toc*. Moi thu
nhin thay tren man hinh (nghieng nguoi, nhun, nhip chan, vung tay, quay mat,
giam toc ve IDLE...) duoc tinh lien tuc tu cac gia tri nay bang lo xo
(spring) va lam muot theo thoi gian, nen khong co khoanh khac nao nhan vat
"nhay tuc thoi" tu tu the nay sang tu the khac.

Module nay khong phu thuoc pygame khi tinh toan (chi import pygame trong
ham ve), nen co the kiem tra so hoc doc lap.
"""
import math

TAU = math.tau


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(t):
    t = clamp(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def approach(cur, target, rate, dt):
    """Lam muot theo ham mu, doc lap voi FPS."""
    return cur + (target - cur) * (1.0 - math.exp(-rate * dt))


def keyframe(t, frames):
    """Noi suy muot giua cac keyframe [(t, (v...)), ...]."""
    if t <= frames[0][0]:
        return frames[0][1]
    for (t0, v0), (t1, v1) in zip(frames, frames[1:]):
        if t <= t1:
            u = smooth((t - t0) / (t1 - t0))
            return tuple(lerp(a, b, u) for a, b in zip(v0, v1))
    return frames[-1][1]


class Spring:
    """Lo xo giam chan: tao do tre, do nay va qua da tu nhien."""

    def __init__(self, stiffness=140.0, damping=12.0):
        self.k = stiffness
        self.c = damping
        self.x = 0.0
        self.v = 0.0

    def kick(self, impulse):
        self.v += impulse

    def update(self, dt, target=0.0):
        steps = int(dt / 0.008) + 1
        h = dt / steps
        for _ in range(steps):
            self.v += (self.k * (target - self.x) - self.c * self.v) * h
            self.x += self.v * h
        return self.x


# Cac keyframe nem phi tieu (cho tay truoc): toa do tay so voi vai, theo
# huong nhin. t=0.3 la luc nhan vat phong ra.
ATTACK_HAND = [
    (0.00, (1.0, 10.0)),
    (0.30, (-5.0, -4.0)),    # co tay ra sau
    (0.50, (12.0, -1.0)),    # vung tay ra truoc
    (0.75, (9.0, 2.0)),      # theo da
    (1.00, (1.0, 10.0)),
]
ATTACK_TWIST = [(0.0, (0.0,)), (0.3, (-1.5,)), (0.5, (2.8,)), (1.0, (0.0,))]


class CharacterMotion:
    """Trang thai chuyen dong lien tuc cua mot nhan vat.

    max_speed : toc do toi da (pixel the gioi / giay), dung de chuan hoa.
    stride_len: quang duong cho moi buoc chan (pixel); nho hon = chan nhanh hon.
    scale     : ti le ve (boss to hon).
    """

    def __init__(self, max_speed=150.0, stride_len=30.0, scale=1.0):
        self.max_speed = max_speed
        self.stride_len = stride_len
        self.scale = scale
        self.t = 0.0
        self.prev_pos = None
        self.vx = 0.0
        self.vy = 0.0
        self.speed01 = 0.0
        self.run_w = 0.0
        self.gait_amp = 0.0
        self.gait_dir = 1.0
        self.phase = 0.0
        self.moving = False
        self.facing = 1
        self.facing_vis = 1.0
        self.lean_spring = Spring(90.0, 13.0)    # hoi qua da khi phanh
        self.squash = Spring(180.0, 15.0)        # nhun nguoi
        self.recoil = Spring(160.0, 11.0)        # giat lui khi trung don
        self.attack_w = 0.0
        self.attack_a = 0.0
        self._atk = None
        self._atk_dur = 0.25
        self.block_w = 0.0
        self.hurt_w = 0.0
        self.dash_w = 0.0
        self._hurt_prev = 0
        self.dead = False
        self.death_time = 0.0
        self.scarf = []
        self.pose = {}
        self._compute_pose()

    # ------------------------------------------------------------ su kien
    def fire(self, duration=0.25, start=0.3):
        """Bat dau mot don tan cong (nem/chem)."""
        self._atk = start
        self._atk_dur = max(0.05, duration)
        self.squash.kick(3.5)

    @property
    def anim_speed_scale(self):
        """He so toc do phat frame sprite theo toc do di chuyen thuc."""
        return clamp(0.55 + 0.9 * self.speed01, 0.55, 1.6)

    @property
    def death_t(self):
        return clamp(self.death_time / 0.6, 0.0, 1.0)

    @property
    def death_finished(self):
        return self.dead and self.death_time >= 1.1

    @property
    def lean(self):
        return self.lean_spring.x

    # ------------------------------------------------------------- cap nhat
    def update(self, dt, x, y, facing, intent=None, dodge=False, block=False,
               hurt_level=0, dead=False, windup=0.0):
        dt = clamp(dt, 1.0 / 240.0, 0.05)
        self.t += dt

        # --- van toc do duoc tu vi tri (dung cho nguoi choi, linh, boss, phan than)
        if self.prev_pos is None:
            self.prev_pos = (x, y)
        rvx = (x - self.prev_pos[0]) / dt
        rvy = (y - self.prev_pos[1]) / dt
        self.prev_pos = (x, y)
        if math.hypot(rvx, rvy) > self.max_speed * 4.0:   # dich chuyen / lao tuc thoi
            rvx = rvy = 0.0
            self.scarf = []
        self.vx = approach(self.vx, rvx, 18.0, dt)
        self.vy = approach(self.vy, rvy, 18.0, dt)

        spd = math.hypot(self.vx, self.vy) / self.max_speed
        self.speed01 = approach(self.speed01, min(spd, 1.4),
                                14.0 if spd > self.speed01 else 7.0, dt)

        # --- bat dau / dung: nhun nhe de "chuyen trong tam"
        was_moving = self.moving
        if not self.moving and self.speed01 > 0.14:
            self.moving = True
        elif self.moving and self.speed01 < 0.07:
            self.moving = False
        if self.moving and not was_moving:
            self.squash.kick(5.0)
        elif was_moving and not self.moving:
            self.squash.kick(6.0)

        self.run_w = smooth((self.speed01 - 0.45) / 0.4)
        fade_in = smooth(self.speed01 / 0.12)
        self.gait_amp = fade_in * (0.45 + 0.55 * clamp(self.speed01, 0, 1))

        # huong chan: di lui thi chan dao nguoc
        dot = (self.vx * self.facing) / self.max_speed
        gdir_target = -1.0 if dot < -0.35 * max(self.speed01, 1e-3) and self.speed01 > 0.1 else 1.0
        self.gait_dir = approach(self.gait_dir, gdir_target, 10.0, dt)

        # nhip chan gan voi quang duong thuc te
        speed_px = self.speed01 * self.max_speed
        self.phase = (self.phase + math.pi * speed_px * dt / self.stride_len) % TAU

        # --- nghieng nguoi: y dinh di truoc, van toc theo sau
        vx_n = clamp(self.vx / self.max_speed, -1.0, 1.0)
        if intent is not None:
            lean_target = clamp(0.6 * intent[0] + 0.4 * vx_n, -1.0, 1.0)
        else:
            lean_target = vx_n
        self.lean_spring.update(dt, lean_target)
        self.recoil.update(dt, 0.0)
        self.squash.update(dt, 0.0)

        # --- quay mat muot
        self.facing = 1 if facing >= 0 else -1
        self.facing_vis = approach(self.facing_vis, float(self.facing), 16.0, dt)

        # --- cac lop hanh dong (blend vao/ra)
        if self._atk is not None:
            self._atk += dt / self._atk_dur
            if self._atk >= 1.0:
                self._atk = None
        if self._atk is not None:
            self.attack_a = self._atk
            atk_target = 1.0
        elif windup > 0.0:
            self.attack_a = 0.3 * clamp(windup, 0.0, 1.0)
            atk_target = clamp(windup * 1.5, 0.0, 1.0)
        else:
            atk_target = 0.0
        self.attack_w = approach(self.attack_w, atk_target, 28.0, dt)
        self.block_w = approach(self.block_w, 1.0 if block else 0.0, 16.0, dt)
        self.dash_w = approach(self.dash_w, 1.0 if dodge else 0.0, 20.0, dt)

        if hurt_level > self._hurt_prev:
            self.hurt_w = 1.0
            self.recoil.kick(-self.facing * 34.0)
            self.squash.kick(5.0)
        self._hurt_prev = hurt_level
        self.hurt_w = approach(self.hurt_w, 0.0, 7.0, dt)

        if dead:
            if not self.dead:
                self.dead = True
                self.death_time = 0.0
            self.death_time += dt
        elif self.dead:
            self.dead = False
            self.death_time = 0.0

        self._compute_pose()
        self._update_scarf(dt, x, y)

    # ------------------------------------------------------------ tu the
    def _compute_pose(self):
        fv = self.facing_vis
        amp = self.gait_amp
        run = self.run_w
        sq = clamp(self.squash.x, -1.2, 1.6)
        atk = self.attack_w
        blk = self.block_w
        hurt = self.hurt_w
        dash = self.dash_w
        g = self.gait_dir

        lean_px = self.lean_spring.x * (3.0 + 2.5 * run) + self.recoil.x
        lean_px += dash * fv * 3.0
        twist = keyframe(self.attack_a, ATTACK_TWIST)[0] * atk
        lean_px += fv * twist - fv * hurt * 2.5

        hip_h = (13.0 - sq * 1.6 - blk * 1.5 - hurt * 1.2 - dash * 2.0 - run * 0.8)
        bob = abs(math.cos(self.phase)) * (1.0 + 1.4 * run) * amp
        breathe = math.sin(self.t * 2.4) * 0.45 * (1.0 - amp)

        hip = (lean_px * 0.25, -(hip_h + bob * 0.8))
        chest = (hip[0] + lean_px * 0.55, hip[1] - 9.5 + sq * 0.5 + breathe)
        neck = (chest[0] + lean_px * 0.35, chest[1] - 2.0)
        head = (neck[0] + fv * 1.0 + lean_px * 0.2 - fv * hurt * 1.8, neck[1] - 4.5 + hurt * 0.8)

        stride = (4.5 + 2.5 * run) * amp
        lift_h = (2.2 + 2.3 * run) * amp
        stance = 2.5 + blk * 1.5
        legs = []
        for i in (0, 1):
            ph = self.phase + i * math.pi
            swing = math.sin(ph)
            lift = max(0.0, math.cos(ph))
            fx = hip[0] + fv * g * swing * stride + (i - 0.5) * 2.0 * stance * (0.5 + 0.5 * abs(fv))
            fy = -lift * lift_h
            if dash > 0.01:
                tx = hip[0] - fv * (7.0 if i == 0 else 3.0)
                fx = lerp(fx, tx, dash * 0.7)
                fy = lerp(fy, -(1.5 if i else 0.0), dash)
            legs.append(((hip[0], hip[1]), (fx, fy)))

        arms = []
        for i in (0, 1):                      # 0 = tay truoc, 1 = tay sau
            sh = (chest[0] + fv * (1.5 if i == 0 else -1.5), chest[1] + 1.0)
            arm_ph = self.phase + math.pi * (i + 1)
            swing_a = (3.0 + 4.0 * run) * amp
            sway = math.sin(self.t * 2.4 + i) * 0.5 * (1.0 - amp)
            hx = sh[0] + fv * (1.0 + g * math.sin(arm_ph) * swing_a)
            hy = sh[1] + 10.0 - run * 2.5 - 1.5 * max(0.0, math.sin(arm_ph)) * run * amp + sway
            if i == 0:
                ax, ay = keyframe(self.attack_a, ATTACK_HAND)
                hx = lerp(hx, sh[0] + fv * ax, atk)
                hy = lerp(hy, sh[1] + ay, atk)
            bx = sh[0] + fv * (7.0 if i == 0 else 5.0)
            by = sh[1] + (3.0 if i == 0 else 6.0)
            hx, hy = lerp(hx, bx, blk), lerp(hy, by, blk)
            fx_, fy_ = (-fv * 5.0, 3.0) if i == 0 else (fv * 7.0, -1.0)
            hx, hy = lerp(hx, sh[0] + fx_, hurt * 0.8), lerp(hy, sh[1] + fy_, hurt * 0.8)
            arms.append((sh, (hx, hy)))

        self.pose = {"hip": hip, "chest": chest, "neck": neck, "head": head,
                     "legs": legs, "arms": arms, "lean_px": lean_px}

    def _update_scarf(self, dt, x, y):
        s = self.scale
        nx = x + self.pose["neck"][0] * s - self.facing_vis * 2.0 * s
        ny = y + self.pose["neck"][1] * s + 1.0 * s
        if not self.scarf:
            self.scarf = [[nx, ny] for _ in range(4)]
        self.scarf[0][0], self.scarf[0][1] = nx, ny
        wind = -self.vx / self.max_speed
        for i in range(1, len(self.scarf)):
            px, py = self.scarf[i - 1]
            tx = px + (wind * 4.0 - self.facing_vis * 1.5) * s
            ty = py + (1.6 + math.sin(self.t * 7.0 + i) * 0.5 * (0.4 + self.speed01)) * s
            self.scarf[i][0] = approach(self.scarf[i][0], tx, 22.0, dt)
            self.scarf[i][1] = approach(self.scarf[i][1], ty, 22.0, dt)

    # ---------------------------------------------------- bien doi sprite
    def sprite_transform(self):
        """(scale_x, scale_y, angle_do, dx, dy) ap dung len sprite co san."""
        sq = clamp(self.squash.x, -1.0, 1.5)
        breathe = math.sin(self.t * 2.4) * 0.012 * (1.0 - self.gait_amp)
        sy = 1.0 - 0.05 * sq + breathe
        sx = 1.0 + 0.04 * sq + 0.10 * self.dash_w
        angle = -self.lean_spring.x * 6.0 - self.recoil.x * 0.8
        return sx, sy, angle, 0.0, 0.0


# ====================================================================
# Bang mau
# ====================================================================
PALETTES = {
    "player": dict(cloth=(32, 52, 98), shine=(82, 175, 235), ink=(15, 18, 32),
                   accent=(205, 48, 65), skin=(238, 207, 177), mask=(240, 240, 248),
                   ears=True, glow=(90, 205, 255), blade=(150, 225, 255)),
    "clone": dict(cloth=(70, 45, 120), shine=(185, 135, 255), ink=(25, 15, 45),
                  accent=(150, 100, 230), skin=(205, 180, 235), mask=(225, 205, 255),
                  ears=True, glow=(185, 135, 255), blade=(200, 160, 255)),
    "guard": dict(cloth=(125, 40, 48), shine=(205, 75, 82), ink=(28, 22, 38),
                  accent=(240, 190, 70), skin=(245, 210, 175), mask=None,
                  ears=False, glow=(255, 120, 90), blade=(225, 225, 235), horns=True),
    "Hac Truc Kiem Si": dict(cloth=(58, 36, 104), shine=(157, 95, 225), ink=(20, 14, 34),
                             accent=(232, 191, 90), skin=(210, 190, 230), mask=None,
                             ears=False, glow=(170, 90, 240), blade=(200, 150, 255), horns=True),
    "Tuyet Nu Phap Su": dict(cloth=(50, 95, 170), shine=(170, 225, 255), ink=(22, 35, 68),
                             accent=(220, 245, 255), skin=(225, 238, 250), mask=None,
                             ears=False, glow=(140, 225, 255), blade=(190, 240, 255), horns=False),
    "Hoa Son Quai Thu": dict(cloth=(70, 36, 30), shine=(255, 140, 55), ink=(30, 16, 14),
                             accent=(255, 200, 80), skin=(230, 150, 90), mask=None,
                             ears=False, glow=(255, 125, 45), blade=(255, 190, 90), horns=True),
}
PALETTES["boss"] = PALETTES["Hac Truc Kiem Si"]


# ====================================================================
# Ve nhan vat bang khung xuong
# ====================================================================
def _ik(hip, foot, l1, l2, bend):
    """Hai khuc xuong: tra ve khop goi/khuyu."""
    dx, dy = foot[0] - hip[0], foot[1] - hip[1]
    dist = max(0.001, math.hypot(dx, dy))
    d = min(dist, l1 + l2 - 0.01)
    a = (l1 * l1 - l2 * l2 + d * d) / (2.0 * d)
    h = math.sqrt(max(0.0, l1 * l1 - a * a))
    ux, uy = dx / dist, dy / dist
    mx, my = hip[0] + ux * a, hip[1] + uy * a
    return (mx - uy * h * bend, my + ux * h * bend)


def _rotate_about(img, angle, pivot):
    import pygame
    w, h = img.get_size()
    rot = pygame.transform.rotate(img, angle)
    ox, oy = pivot[0] - w / 2.0, pivot[1] - h / 2.0
    th = math.radians(angle)
    nx = ox * math.cos(th) + oy * math.sin(th)
    ny = -ox * math.sin(th) + oy * math.cos(th)
    rw, rh = rot.get_size()
    return rot, (rw / 2.0 + nx, rh / 2.0 + ny)


_BUFFERS = {}


def draw_character(surface, motion, ox, oy, palette, alpha=255, flash=False,
                   weapon=True):
    """Ve nhan vat tai (ox, oy) = diem giua hai ban chan tren the gioi."""
    import pygame
    S = motion.scale
    pose = motion.pose
    fv = motion.facing_vis
    ox, oy = int(round(ox)), int(round(oy))

    # bong
    sw = int(19 * S)
    shadow = pygame.Rect(0, 0, max(8, sw), max(3, int(4 * S)))
    shadow.center = (ox, oy + 1)
    pygame.draw.ellipse(surface, (8, 12, 22), shadow)

    size = (int(72 * S), int(72 * S))
    buf = _BUFFERS.get(size)
    if buf is None:
        buf = pygame.Surface(size, pygame.SRCALPHA)
        _BUFFERS[size] = buf
    buf.fill((0, 0, 0, 0))
    pivot = (size[0] // 2, size[1] - int(8 * S))

    def P(pt):
        return (int(round(pivot[0] + pt[0] * S)), int(round(pivot[1] + pt[1] * S)))

    ink, cloth, shine = palette["ink"], palette["cloth"], palette["shine"]
    accent, skin = palette["accent"], palette["skin"]
    if flash:
        cloth, shine, accent = (245, 245, 255), (255, 255, 255), (255, 190, 190)
    w_leg = max(3, int(round(3.4 * S)))
    w_arm = max(2, int(round(2.8 * S)))
    bend = clamp(fv * 3.0, -1.0, 1.0)

    def limb(root, end, l1, l2, width, color, b):
        knee = _ik(root, end, l1, l2, b)
        pygame.draw.line(buf, color, P(root), P(knee), width)
        pygame.draw.line(buf, color, P(knee), P(end), width)

    # chan / tay phia sau
    limb(*pose["legs"][1], 7.5, 7.5, w_leg, ink, bend)
    limb(*pose["arms"][1], 6.0, 6.0, w_arm, cloth, -bend)
    bh = pose["arms"][1][1]
    pygame.draw.rect(buf, skin, (*P((bh[0] - 1, bh[1] - 1)), max(2, int(2 * S)), max(2, int(2 * S))))
    if weapon:
        ang = 0.9 - motion.run_w * 0.5 + motion.block_w * 0.4
        bx, by = bh[0] + math.cos(ang) * fv * 9.0, bh[1] - math.sin(ang) * 9.0
        pygame.draw.line(buf, palette["blade"], P(bh), P((bx, by)), max(1, int(S)))

    # than
    hip, chest, head = pose["hip"], pose["chest"], pose["head"]
    tw = 4.2 + 1.2 * abs(fv)
    torso = [P((hip[0] - tw, hip[1] + 1)), P((hip[0] + tw, hip[1] + 1)),
             P((chest[0] + tw + 0.5, chest[1])), P((chest[0] - tw - 0.5, chest[1]))]
    pygame.draw.polygon(buf, cloth, torso)
    pygame.draw.line(buf, accent, P((hip[0] - tw, hip[1] - 0.5)), P((hip[0] + tw, hip[1] - 0.5)), max(1, int(S)))
    pygame.draw.line(buf, shine, P((chest[0] - 2, chest[1] + 2)), P((chest[0] + 2, chest[1] + 2)), max(1, int(S)))

    # dau
    hw, hh = int(10 * S), int(9 * S)
    hc = P(head)
    if palette.get("ears"):
        for sgn in (-1, 1):
            ex = hc[0] + sgn * int(3.5 * S)
            pygame.draw.polygon(buf, ink, [(ex - int(2 * S), hc[1] - hh // 2 + 1),
                                           (ex + int(2 * S), hc[1] - hh // 2 + 1),
                                           (ex + sgn * int(1 * S), hc[1] - hh // 2 - int(4 * S))])
    pygame.draw.rect(buf, ink, (hc[0] - hw // 2, hc[1] - hh // 2, hw, hh), border_radius=2)
    face_x = hc[0] + int(round(fv * 2.0 * S)) - int(3 * S)
    if palette.get("mask"):
        pygame.draw.rect(buf, palette["mask"], (face_x, hc[1] - int(2 * S), int(6 * S), int(4 * S)))
        pygame.draw.rect(buf, shine, (face_x + int(round((1 + fv) * S)), hc[1] - int(S), max(1, int(S)), max(1, int(S))))
    else:
        pygame.draw.rect(buf, skin, (face_x, hc[1] - int(S), int(6 * S), int(2.5 * S)))
        pygame.draw.rect(buf, (250, 245, 225), (face_x + int(round((2 + 1.5 * fv) * S)), hc[1] - int(S), max(1, int(S)), max(1, int(S))))
    pygame.draw.rect(buf, accent, (hc[0] - hw // 2, hc[1] - int(3 * S), hw, max(1, int(S * 1.5))))
    if palette.get("horns"):
        for sgn in (-1, 1):
            tip = (hc[0] + sgn * int(6 * S), hc[1] - hh // 2 - int(4 * S))
            base = (hc[0] + sgn * int(3 * S), hc[1] - hh // 2 + 1)
            pygame.draw.line(buf, accent, base, tip, max(1, int(S)))

    # khan quang co (dung vi tri the gioi cua mat xich)
    if len(motion.scarf) > 1 and motion.prev_pos is not None:
        pts = [(int(round(pivot[0] + (sx - motion.prev_pos[0])))
                , int(round(pivot[1] + (sy - motion.prev_pos[1]))))
               for sx, sy in motion.scarf]
        pygame.draw.lines(buf, accent, False, pts, max(2, int(2 * S)))

    # chan / tay phia truoc
    limb(*pose["legs"][0], 7.5, 7.5, w_leg, ink, bend)
    limb(*pose["arms"][0], 6.0, 6.0, w_arm, cloth, -bend)
    fh = pose["arms"][0][1]
    pygame.draw.rect(buf, skin, (*P((fh[0] - 1, fh[1] - 1)), max(2, int(2 * S)), max(2, int(2 * S))))
    if 0.02 < motion.attack_a < 0.5 and motion.attack_w > 0.3:
        fp = P(fh)
        for k in (0, 1):
            a = motion.t * 18.0 + k * math.pi / 2
            pygame.draw.line(buf, (190, 235, 255), (fp[0] - int(math.cos(a) * 3), fp[1] - int(math.sin(a) * 3)),
                             (fp[0] + int(math.cos(a) * 3), fp[1] + int(math.sin(a) * 3)), 1)

    # khien khi phong thu
    if motion.block_w > 0.25:
        r = int((17 + 2 * math.sin(motion.t * 9.0)) * S)
        cx = P((chest[0] + fv * 5.0, chest[1] + 4))
        pygame.draw.circle(buf, palette["glow"], cx, r, 2)

    if flash:
        buf.fill((90, 90, 90, 0), special_flags=pygame.BLEND_RGB_ADD)

    img, piv = buf, pivot
    if motion.dead:
        t = smooth(motion.death_t)
        ang = -motion.facing * 90.0 * t
        img, piv = _rotate_about(buf, ang, pivot)
    if alpha < 255:
        img = img.copy()
        img.set_alpha(alpha)
    surface.blit(img, (ox - piv[0], oy - piv[1]))
