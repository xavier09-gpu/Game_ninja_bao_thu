"""Giao dien Ninja Bao Thu: ve o do phan giai man hinh that (960x540), font Times New Roman.

Moi thanh phan menu / cot truyen / HUD deu duoc can giua theo SCREEN_WIDTH, SCREEN_HEIGHT.
"""
import math
import os
import random

import pygame

from settings import *

GOLD = (236, 196, 92)
GOLD_DARK = (150, 112, 40)
INK = (10, 12, 22)
PANEL = (16, 20, 38)
CX = SCREEN_WIDTH // 2
CY = SCREEN_HEIGHT // 2

# ----------------------------------------------------------------------------- font
_FONT_NAMES = ("timesnewroman", "times new roman", "times", "liberationserif",
               "liberation serif", "dejavuserif", "freeserif")
_font_cache = {}


def get_font(size, bold=True):
    key = (int(size), bool(bold))
    font = _font_cache.get(key)
    if font is None:
        path = None
        for name in _FONT_NAMES:
            path = pygame.font.match_font(name, bold=bold) or pygame.font.match_font(name)
            if path:
                break
        font = pygame.font.Font(path, key[0]) if path else pygame.font.SysFont("serif", key[0], bold=bold)
        _font_cache[key] = font
    return font


def draw_text(surface, text, x, y, size=20, color=WHITE, anchor="topleft", bold=True,
              shadow=True, shadow_color=(6, 8, 16)):
    font = get_font(size, bold)
    img = font.render(str(text), True, color)
    rect = img.get_rect(**{anchor: (int(x), int(y))})
    if shadow:
        surface.blit(font.render(str(text), True, shadow_color), rect.move(2, 2))
    surface.blit(img, rect)
    return rect


def wrap_text(text, size, max_width, bold=True):
    font = get_font(size, bold)
    words, lines, cur = str(text).split(), [], ""
    for word in words:
        trial = (cur + " " + word).strip()
        if font.size(trial)[0] <= max_width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


# ----------------------------------------------------------------------------- khung
_panel_cache = {}


def draw_panel(surface, rect, alpha=230, border=GOLD, fill=PANEL, radius=10):
    rect = pygame.Rect(rect)
    key = (rect.size, alpha, border, fill, radius)
    panel = _panel_cache.get(key)
    if panel is None:
        panel = pygame.Surface(rect.size, pygame.SRCALPHA)
        for y in range(rect.h):
            k = y / max(1, rect.h - 1)
            c = tuple(min(255, int(v * (1.5 - 0.6 * k))) for v in fill)
            pygame.draw.line(panel, (*c, alpha), (0, y), (rect.w, y))
        mask = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=radius)
        panel.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        pygame.draw.rect(panel, border, panel.get_rect(), 2, border_radius=radius)
        pygame.draw.rect(panel, tuple(int(v * 0.55) for v in border), panel.get_rect().inflate(-10, -10), 1,
                         border_radius=max(2, radius - 4))
        for cx, cy in ((7, 7), (rect.w - 8, 7), (7, rect.h - 8), (rect.w - 8, rect.h - 8)):
            pygame.draw.polygon(panel, border, [(cx, cy - 4), (cx + 4, cy), (cx, cy + 4), (cx - 4, cy)])
        _panel_cache[key] = panel
    surface.blit(panel, rect.topleft)


def draw_bar(surface, rect, value, max_value, color, label=None, size=16):
    rect = pygame.Rect(rect)
    pygame.draw.rect(surface, (30, 26, 38), rect, border_radius=3)
    fill = int(rect.w * max(0.0, min(1.0, value / max(1, max_value))))
    if fill > 0:
        pygame.draw.rect(surface, color, (rect.x, rect.y, fill, rect.h), border_radius=3)
        pygame.draw.rect(surface, tuple(min(255, c + 60) for c in color), (rect.x, rect.y, fill, max(2, rect.h // 3)),
                         border_radius=3)
    pygame.draw.rect(surface, (225, 220, 210), rect, 1, border_radius=3)
    if label:
        draw_text(surface, label, rect.centerx, rect.centery, size, WHITE, "center")


def draw_button(surface, label, rect, selected=False, size=26, enabled=True):
    rect = pygame.Rect(rect)
    fill = (86, 62, 28) if selected else (30, 44, 70)
    border = GOLD if selected else (120, 150, 185)
    if not enabled:
        fill, border = (34, 34, 44), (90, 90, 100)
    pygame.draw.rect(surface, fill, rect, border_radius=8)
    pygame.draw.rect(surface, border, rect, 2, border_radius=8)
    if selected:
        pygame.draw.rect(surface, (255, 230, 150), rect.inflate(-8, -8), 1, border_radius=6)
        for sx in (-1, 1):
            px = rect.centerx + sx * (rect.w // 2 + 16)
            pygame.draw.polygon(surface, GOLD, [(px, rect.centery), (px - sx * 10, rect.centery - 7),
                                                (px - sx * 10, rect.centery + 7)])
    draw_text(surface, label, rect.centerx, rect.centery, size, WHITE if enabled else (140, 140, 150), "center")


class MenuList:
    """Danh sach nut doc, can giua man hinh. Dieu khien bang phim / chuot."""

    def __init__(self, labels, cx=CX, top=190, w=360, h=44, gap=10, size=26):
        self.labels = list(labels)
        self.cx, self.top, self.w, self.h, self.gap, self.size = cx, top, w, h, gap, size
        self.index = 0

    def rects(self):
        return [pygame.Rect(self.cx - self.w // 2, self.top + i * (self.h + self.gap), self.w, self.h)
                for i in range(len(self.labels))]

    def bounds(self):
        rs = self.rects()
        return rs[0].unionall(rs[1:]) if len(rs) > 1 else rs[0]

    def draw(self, surface):
        for i, rect in enumerate(self.rects()):
            draw_button(surface, self.labels[i], rect, i == self.index, self.size)


def menu_event(menu, event):
    """Tra ve chi so muc duoc chon (Enter / click) hoac None."""
    if event.type == pygame.MOUSEMOTION:
        for i, r in enumerate(menu.rects()):
            if r.collidepoint(event.pos):
                menu.index = i
    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
        for i, r in enumerate(menu.rects()):
            if r.collidepoint(event.pos):
                menu.index = i
                return i
    elif event.type == pygame.KEYDOWN:
        if event.key in (pygame.K_UP, pygame.K_w):
            menu.index = (menu.index - 1) % len(menu.labels)
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            menu.index = (menu.index + 1) % len(menu.labels)
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            return menu.index
    return None


# ----------------------------------------------------------------------------- nen menu
class MenuBackground:
    """Canh dem rung tre ve pixel-art (480x270, phong to x2) + hat sang bay."""

    def __init__(self):
        w, h = WORLD_WIDTH, WORLD_HEIGHT
        rnd = random.Random(7)
        art = pygame.Surface((w, h))
        for y in range(h):
            k = y / h
            pygame.draw.line(art, (int(10 + 52 * k), int(14 + 24 * k), int(34 + 40 * k)), (0, y), (w, y))
        for _ in range(70):
            art.set_at((rnd.randrange(w), rnd.randrange(int(h * 0.55))), (200 + rnd.randrange(55),) * 3)
        glow = pygame.Surface((w, h), pygame.SRCALPHA)
        for r, a in ((46, 22), (38, 30), (32, 45)):
            pygame.draw.circle(glow, (200, 210, 255, a), (350, 62), r)
        art.blit(glow, (0, 0))
        pygame.draw.circle(art, (238, 236, 214), (350, 62), 26)
        pygame.draw.circle(art, (214, 212, 192), (341, 56), 6)
        pygame.draw.circle(art, (214, 212, 192), (358, 72), 4)
        pygame.draw.polygon(art, (34, 40, 70), [(0, 170), (60, 110), (110, 150), (170, 96), (240, 160),
                                                (310, 118), (380, 160), (440, 112), (480, 150), (480, h), (0, h)])
        pygame.draw.polygon(art, (22, 28, 52), [(0, 196), (80, 150), (150, 190), (230, 146), (320, 190),
                                                (400, 156), (480, 192), (480, h), (0, h)])
        pygame.draw.rect(art, (10, 16, 24), (0, h - 44, w, 44))
        for x in range(0, w, 5):
            pygame.draw.line(art, (14, 24, 30), (x, h - 44), (x + rnd.randrange(-2, 3), h - 52 - rnd.randrange(5)), 1)
        for x, th, hh in ((14, 7, 270), (38, 5, 240), (64, 6, 210), (w - 18, 7, 270), (w - 46, 5, 245), (w - 74, 6, 215),
                          (118, 3, 170), (w - 124, 3, 175)):
            top = h - hh
            col = (16, 40, 36) if th > 4 else (22, 54, 46)
            pygame.draw.rect(art, col, (x - th // 2, top, th, hh))
            pygame.draw.rect(art, (36, 78, 62), (x - th // 2, top, 1, hh))
            for ny in range(top + 18, h, 26):
                pygame.draw.rect(art, (8, 22, 20), (x - th // 2 - 1, ny, th + 2, 2))
                if rnd.random() < 0.7:
                    d = rnd.choice((-1, 1))
                    pygame.draw.line(art, (26, 70, 56), (x, ny), (x + d * 14, ny - 5), 1)
                    pygame.draw.line(art, (26, 70, 56), (x + d * 14, ny - 5), (x + d * 20, ny - 3), 1)
        self.surface = pygame.transform.scale(art, (SCREEN_WIDTH, SCREEN_HEIGHT))
        shade = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        for y in range(SCREEN_HEIGHT):
            edge = abs(y - CY) / CY
            pygame.draw.line(shade, (0, 0, 8, int(110 * edge ** 2)), (0, y), (SCREEN_WIDTH, y))
        self.surface.blit(shade, (0, 0))
        self.particles = [[rnd.uniform(0, SCREEN_WIDTH), rnd.uniform(0, SCREEN_HEIGHT), rnd.uniform(8, 22),
                           rnd.uniform(0, 6.28), rnd.choice(((255, 226, 150), (190, 235, 220), (255, 190, 200)))]
                          for _ in range(34)]

    def draw(self, surface, t, dt=0.016):
        surface.blit(self.surface, (0, 0))
        for p in self.particles:
            p[1] += p[2] * dt
            p[0] += math.sin(t * 0.8 + p[3]) * 14 * dt
            if p[1] > SCREEN_HEIGHT + 6:
                p[0], p[1] = random.uniform(0, SCREEN_WIDTH), -6
            if int(t * 3 + p[3]) % 5:
                pygame.draw.rect(surface, p[4], (int(p[0]) // 2 * 2, int(p[1]) // 2 * 2, 3, 3))


def draw_title(surface, text, y, size=78):
    font = get_font(size, True)
    base = font.render(text, True, (255, 226, 130))
    rect = base.get_rect(center=(CX, y))
    outline = font.render(text, True, (96, 20, 28))
    for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3), (-2, -2), (2, 2), (-2, 2), (2, -2)):
        surface.blit(outline, rect.move(dx, dy))
    surface.blit(font.render(text, True, (8, 6, 14)), rect.move(5, 6))
    surface.blit(base, rect)
    shine = pygame.Surface(base.get_size(), pygame.SRCALPHA)
    pygame.draw.rect(shine, (255, 255, 255, 70), (0, 0, base.get_width(), base.get_height() // 2))
    shine.blit(base, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    surface.blit(shine, rect)


def draw_divider(surface, y, width=420):
    pygame.draw.line(surface, GOLD_DARK, (CX - width // 2, y), (CX - 14, y), 2)
    pygame.draw.line(surface, GOLD_DARK, (CX + 14, y), (CX + width // 2, y), 2)
    pygame.draw.polygon(surface, GOLD, [(CX, y - 6), (CX + 6, y), (CX, y + 6), (CX - 6, y)])


# ----------------------------------------------------------------------------- sprite minh hoa
_sprite_cache = {}


def sprite_frames(*parts):
    """Doc cac frame idle cua mot nhan vat de ve minh hoa (menu, cot truyen, chon man)."""
    path = os.path.join("assets", "characters", *parts, "idle")
    if path in _sprite_cache:
        return _sprite_cache[path]
    frames = []
    if os.path.isdir(path):
        for name in sorted(os.listdir(path)):
            if name.lower().endswith(".png"):
                try:
                    frames.append(pygame.image.load(os.path.join(path, name)).convert_alpha())
                except pygame.error:
                    pass
    _sprite_cache[path] = frames
    return frames


def draw_sprite(surface, frames, center_bottom, scale, t, flip=False, fps=6):
    if not frames:
        return None
    img = frames[int(t * fps) % len(frames)]
    img = pygame.transform.scale(img, (img.get_width() * scale, img.get_height() * scale))
    if flip:
        img = pygame.transform.flip(img, True, False)
    rect = img.get_rect(midbottom=center_bottom)
    surface.blit(img, rect)
    return rect


BOSS_FOLDERS = {1: "bamboo_samurai", 2: "ice_witch", 3: "lava_beast"}
BOSS_DISPLAY = {1: "Hắc Trúc Kiếm Sĩ", 2: "Tuyết Nữ Pháp Sư", 3: "Hỏa Sơn Quái Thú"}
BOSS_NAME_MAP = {"Hac Truc Kiem Si": "HẮC TRÚC KIẾM SĨ", "Tuyet Nu Phap Su": "TUYẾT NỮ PHÁP SƯ",
                 "Hoa Son Quai Thu": "HỎA SƠN QUÁI THÚ"}


# ----------------------------------------------------------------------------- man hinh
def draw_main_menu(surface, bg, t, menu, player_name, stage_label):
    bg.draw(surface, t)
    draw_title(surface, "NINJA BÁO THÙ", 78)
    draw_text(surface, "Điều khiển bằng cử chỉ bàn tay", CX, 132, 24, (230, 220, 200), "center", bold=False)
    panel = menu.bounds().inflate(90, 46)
    draw_panel(surface, panel, alpha=205)
    menu.draw(surface)
    draw_text(surface, f"{(player_name or 'NINJA').upper()}  ·  {stage_label}", CX, panel.bottom + 18, 20,
              (200, 215, 235), "center")
    # nhan vat minh hoa hai ben khung menu
    draw_sprite(surface, sprite_frames("player"), (150, 470), 6, t, flip=False)
    draw_sprite(surface, sprite_frames("bosses", "bamboo_samurai"), (SCREEN_WIDTH - 150, 470), 5, t, flip=True, fps=5)


def draw_help(surface, bg, t):
    bg.draw(surface, t)
    panel = pygame.Rect(0, 0, 840, 460)
    panel.center = (CX, CY)
    draw_panel(surface, panel, alpha=235)
    draw_text(surface, "HƯỚNG DẪN", CX, panel.y + 34, 40, GOLD, "center")
    draw_divider(surface, panel.y + 66, 360)
    colx = (panel.x + 40, CX + 20)
    left = [("TAY TRÁI – DI CHUYỂN", GOLD),
            ("Đưa tay trái vào khung hình: vị trí đó là tâm.", WHITE),
            ("Dịch tay lên / xuống / trái / phải để đi 8 hướng.", WHITE),
            ("Dịch càng xa, chạy càng nhanh. Không cần giữ đúng chỗ.", WHITE),
            ("Mỗi lần mất tay thoáng qua, nhân vật vẫn đi tiếp một chút.", (190, 205, 225)),
            ("", WHITE),
            ("BÀN PHÍM", GOLD),
            ("W A S D: di chuyển   ·   Shift: đỡ đòn", WHITE),
            ("← ↑ ↓ →: chọn hướng và bắn   ·   J: bắn", WHITE),
            ("Space: lướt   ·   K: dùng kỹ năng", WHITE),
            ("1–6: kỹ năng  ·  M: âm thanh  ·  Esc: dừng", WHITE)]
    right = [("TAY PHẢI – CHIẾN ĐẤU", GOLD),
             ("Nắm tay: tấn công liên tục.", WHITE),
             ("Giữ nắm tay rồi dịch lên / xuống / chéo để ngắm", WHITE),
             ("8 hướng; nắm yên thì bắn theo hướng đang nhìn.", WHITE),
             ("Mũi tên trên màn hình luôn cho biết hướng bắn.", (190, 205, 225)),
             ("Xòe bàn tay: đỡ đòn (giảm sát thương).", WHITE),
             ("Giơ 1 ngón: đổi kỹ năng.", WHITE),
             ("Giơ 2 ngón (chữ V): dùng kỹ năng đang chọn.", WHITE),
             ("", WHITE),
             ("PHÂN THÂN: tạo bản sao nhử quái, tự di chuyển", GOLD),
             ("và ném phi tiêu vào kẻ địch gần nhất (6 giây).", WHITE)]
    for x, block in zip(colx, (left, right)):
        yy = panel.y + 92
        for text, color in block:
            draw_text(surface, text, x, yy, 22 if color == GOLD else 20, color)
            yy += 30
    draw_text(surface, "ENTER / ESC: QUAY LẠI", CX, panel.bottom - 26, 20, (200, 215, 235), "center")


def select_card_rects():
    w, h, gap = 230, 300, 30
    total = 3 * w + 2 * gap
    x0 = CX - total // 2
    return {n: pygame.Rect(x0 + (n - 1) * (w + gap), 130, w, h) for n in (1, 2, 3)}


def back_button_rect():
    return pygame.Rect(CX - 270, 470, 200, 46)


def start_button_rect():
    return pygame.Rect(CX - 40, 470, 310, 46)


def draw_select(surface, bg, t, unlocked, selected, stage_names):
    bg.draw(surface, t)
    draw_text(surface, "CHỌN MÀN CHƠI", CX, 62, 48, GOLD, "center")
    draw_divider(surface, 96, 380)
    colors = {1: (36, 92, 72), 2: (60, 100, 150), 3: (150, 64, 40)}
    subs = {1: "Tro tàn", 2: "Hành trình", 3: "Báo thù"}
    for n, rect in select_card_rects().items():
        locked = n > unlocked
        draw_panel(surface, rect, alpha=235, border=GOLD if n == selected else (110, 130, 160),
                   fill=tuple(int(c * 0.35) for c in colors[n]) if not locked else (26, 26, 34))
        draw_text(surface, f"MÀN {n}", rect.centerx, rect.y + 26, 26, WHITE, "center")
        frames = sprite_frames("bosses", BOSS_FOLDERS[n])
        if frames:
            spr = draw_sprite(surface, frames, (rect.centerx, rect.y + 214), 3, t + n)
            if locked and spr:
                veil = pygame.Surface(spr.size, pygame.SRCALPHA)
                veil.fill((12, 12, 20, 200))
                surface.blit(veil, spr.topleft)
        draw_text(surface, stage_names[n], rect.centerx, rect.y + 232, 28, WHITE if not locked else (150, 150, 160), "center")
        draw_text(surface, BOSS_DISPLAY[n] if not locked else "???", rect.centerx, rect.y + 260, 19,
                  (230, 200, 150) if not locked else (140, 140, 150), "center", bold=False)
        draw_text(surface, "ĐÃ MỞ" if not locked else "KHÓA", rect.centerx, rect.y + 282, 17,
                  (130, 225, 170) if not locked else (200, 120, 120), "center")
    draw_button(surface, "QUAY LẠI", back_button_rect(), False, 24)
    draw_button(surface, "BẮT ĐẦU MÀN ĐÃ CHỌN", start_button_rect(), True, 24)
    draw_text(surface, "← → hoặc A/D: đổi màn   ·   1–3: chọn nhanh   ·   Enter: bắt đầu", CX, 452, 18,
              (200, 215, 235), "center", bold=False)


def draw_settings(surface, bg, t, menu):
    bg.draw(surface, t)
    draw_text(surface, "CÀI ĐẶT", CX, 70, 52, GOLD, "center")
    draw_divider(surface, 108, 320)
    panel = menu.bounds().inflate(110, 60)
    draw_panel(surface, panel, alpha=215)
    menu.draw(surface)
    draw_text(surface, "← → hoặc Enter: đổi giá trị   ·   Esc: quay lại", CX, panel.bottom + 22, 19,
              (200, 215, 235), "center", bold=False)
    draw_text(surface, "Độ nhạy cao: chỉ cần dịch tay một đoạn rất nhỏ để chạy / ngắm.", CX, panel.bottom + 48, 18,
              (170, 190, 215), "center", bold=False)


def draw_name(surface, bg, t, name_input):
    bg.draw(surface, t)
    panel = pygame.Rect(0, 0, 560, 270)
    panel.center = (CX, CY)
    draw_panel(surface, panel, alpha=235)
    draw_text(surface, "ĐẶT TÊN NINJA", CX, panel.y + 44, 40, GOLD, "center")
    draw_divider(surface, panel.y + 76, 300)
    draw_text(surface, "Nhập tên của bạn (tối đa 16 ký tự)", CX, panel.y + 104, 22, WHITE, "center", bold=False)
    box = pygame.Rect(0, 0, 400, 50)
    box.center = (CX, panel.y + 156)
    pygame.draw.rect(surface, (8, 12, 22), box, border_radius=6)
    pygame.draw.rect(surface, (130, 180, 220), box, 2, border_radius=6)
    shown = name_input + ("|" if int(t * 2) % 2 == 0 else "")
    if name_input or shown:
        draw_text(surface, shown if name_input else shown, box.x + 14, box.centery, 28, WHITE, "midleft")
    if not name_input:
        draw_text(surface, "Nhập tên...", box.x + 30, box.centery, 26, (120, 130, 150), "midleft", bold=False, shadow=False)
    draw_text(surface, "ENTER: xác nhận   ·   BACKSPACE: xóa", CX, panel.bottom - 40, 20, GOLD, "center")


def story_panel_rect():
    rect = pygame.Rect(0, 0, 780, 420)
    rect.center = (CX, CY)
    return rect


def draw_story(surface, bg, t, chapter_title, lines, shown_chars, page, pages, player_name, stage):
    bg.draw(surface, t)
    veil = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
    veil.fill((0, 0, 10, 110))
    surface.blit(veil, (0, 0))
    panel = story_panel_rect()
    draw_panel(surface, panel, alpha=240)
    draw_text(surface, chapter_title, CX, panel.y + 40, 38, GOLD, "center")
    draw_divider(surface, panel.y + 72, 460)
    # khung chan dung ben trai
    portrait = pygame.Rect(panel.x + 34, panel.y + 100, 200, 250)
    draw_panel(surface, portrait, alpha=240, fill=(8, 10, 20), border=GOLD_DARK, radius=6)
    if page == 0:
        frames, caption, flip = sprite_frames("player"), (player_name or "NINJA").upper(), False
    else:
        frames, caption, flip = sprite_frames("bosses", BOSS_FOLDERS[stage]), BOSS_DISPLAY[stage].upper(), True
    draw_sprite(surface, frames, (portrait.centerx, portrait.bottom - 38), 3 if page == 0 else 3, t, flip=flip)
    draw_text(surface, caption, portrait.centerx, portrait.bottom - 20, 17, GOLD, "center")
    # loi ke, hien dan tung ky tu (typewriter), can giua trong cot van ban
    text_rect = pygame.Rect(portrait.right + 30, panel.y + 100, panel.right - portrait.right - 64, 250)
    remaining = int(shown_chars)
    y = text_rect.y + 14
    for line in lines:
        part = line[:max(0, remaining)]
        remaining -= len(line)
        color = GOLD if line.startswith("MỤC TIÊU") else WHITE
        if part:
            font_size = 23
            for sub in wrap_text(line, font_size, text_rect.w):
                # chi ve phan da hien cua dong da ngat
                shown = part[:len(sub)]
                part = part[len(sub) + 1:]
                if shown:
                    draw_text(surface, shown, text_rect.centerx, y, font_size, color, "midtop", bold=(color == GOLD))
                y += 34
        else:
            y += 34 * len(wrap_text(line, 23, text_rect.w))
    draw_text(surface, f"Đoạn {page + 1}/{pages}", panel.x + 36, panel.bottom - 32, 19, (170, 195, 220), "midleft")
    blink = 255 if int(t * 2) % 2 == 0 else 150
    draw_text(surface, "ENTER / SPACE: tiếp tục   ·   ESC: bỏ qua", panel.right - 36, panel.bottom - 32, 19,
              (blink, int(blink * 0.82), int(blink * 0.4)), "midright")


def dim(surface, alpha=150):
    veil = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
    veil.fill((0, 0, 8, alpha))
    surface.blit(veil, (0, 0))


def draw_menu_panel(surface, title, menu, subtitle=None, title_color=GOLD):
    panel = menu.bounds().inflate(110, 150 if subtitle else 130)
    panel.top = menu.top - (92 if subtitle else 76)
    draw_panel(surface, panel, alpha=232)
    draw_text(surface, title, CX, panel.y + 40, 42, title_color, "center")
    draw_divider(surface, panel.y + 72, panel.w - 80)
    if subtitle:
        draw_text(surface, subtitle, CX, panel.y + 94, 21, (215, 225, 240), "center", bold=False)
    menu.draw(surface)


# ----------------------------------------------------------------------------- choi game (HUD)
SKILL_LABELS = {3: ("HỒI MÁU", "25 NL · CD 7s"), 4: ("LƯỚT", "20 NL · CD 1.5s"),
                5: ("PHÂN THÂN", "35 NL · CD 8s"), 6: ("HỎA CẦU", "50 NL · CD 2.5s")}
SKILL_DESC = {
    3: "HỒI MÁU: hồi 35% máu tối đa trong 2 giây.",
    4: "LƯỚT: lao nhanh theo hướng đi, tạm thời miễn nhiễm sát thương.",
    5: "PHÂN THÂN: bản sao 6 giây nhử quái, tự đuổi theo và ném phi tiêu.",
    6: "HỎA CẦU: gây sát thương và tạo vùng lửa trong 1.5 giây.",
}
BOSS_SKILLS = {
    "charge": "TRẢM PHONG", "afterimage": "ẢNH TRẢM", "sword_wave": "KIẾM KHÍ", "bamboo": "TRÚC LAO",
    "ice_arrows": "BĂNG TIỄN", "ice_zone": "HÀN BĂNG", "ice_shield": "BĂNG KÍNH", "snow_vortex": "TUYẾT LỐC",
    "quake": "ĐỊA CHẤN", "fireball": "HỎA CẦU", "lava": "DUNG NHAM", "ultimate": "CHIÊU CUỐI",
}


def skill_card_rects(unlocked_skills):
    slots = sorted({int(s) for s in unlocked_skills if int(s) in (3, 4, 5, 6)})
    w, h, gap = 124, 58, 10
    total = len(slots) * w + max(0, len(slots) - 1) * gap
    x0 = CX - total // 2
    return {slot: pygame.Rect(x0 + i * (w + gap), SCREEN_HEIGHT - 96, w, h) for i, slot in enumerate(slots)}


def draw_aim_indicator(surface, player, aim_dir, firing, t):
    """Vong 8 huong quanh ninja; mui ten chi huong dang ngam / ban."""
    cx, cy = int((player.x + 13) * PIXEL_SCALE), int((player.y + 17) * PIXEL_SCALE)
    ax, ay = aim_dir
    length = math.hypot(ax, ay) or 1.0
    ax, ay = ax / length, ay / length
    active = (255, 120, 70) if firing else (120, 225, 255)
    layer = pygame.Surface((180, 180), pygame.SRCALPHA)
    c = (90, 90)
    pygame.draw.circle(layer, (255, 255, 255, 40), c, 56, 1)
    for k in range(8):
        a = k * math.pi / 4
        on = abs(math.cos(a) - ax) + abs(math.sin(a) - ay) < 0.2
        px, py = c[0] + math.cos(a) * 56, c[1] + math.sin(a) * 56
        pygame.draw.circle(layer, (*active, 235) if on else (255, 255, 255, 70), (int(px), int(py)), 5 if on else 2)
    sx, sy = c[0] + ax * 46, c[1] + ay * 46
    ex, ey = c[0] + ax * 76, c[1] + ay * 76
    pulse = 3 if firing else 0
    pygame.draw.line(layer, (*active, 230), (sx, sy), (ex, ey), 4)
    px_, py_ = -ay, ax
    pygame.draw.polygon(layer, (*active, 245), [(ex + ax * (10 + pulse), ey + ay * (10 + pulse)),
                                                (ex + px_ * 8, ey + py_ * 8), (ex - px_ * 8, ey - py_ * 8)])
    surface.blit(layer, (cx - 90, cy - 90))


def draw_camera_panel(surface, preview, controls, controller_available, sens_value):
    x, y, w, h = SCREEN_WIDTH - w_cam - 14, 14, w_cam, h_cam
    draw_panel(surface, (x - 8, y - 8, w + 16, h + 112), alpha=190, radius=8)
    if preview is not None:
        surface.blit(preview, (x, y))
        # Overlay joystick tay trai + vong ngam tay phai de nhin thay tam va pham vi.
        jo = controls.get("joy_origin")
        if jo:
            rx = JOY_RADIUS_X / sens_value * w
            ry = JOY_RADIUS_Y / sens_value * h
            rect = pygame.Rect(0, 0, rx * 2, ry * 2)
            rect.center = (x + jo[0] * w, y + jo[1] * h)
            pygame.draw.ellipse(surface, (90, 220, 255), rect, 2)
            jp = controls.get("joy_pos")
            if jp:
                pygame.draw.line(surface, (90, 220, 255), rect.center, (x + jp[0] * w, y + jp[1] * h), 2)
                pygame.draw.circle(surface, (255, 235, 120), (int(x + jp[0] * w), int(y + jp[1] * h)), 5)
        ao = controls.get("aim_origin")
        if ao:
            rr = AIM_RADIUS / sens_value * w
            pygame.draw.circle(surface, (255, 140, 90), (int(x + ao[0] * w), int(y + ao[1] * h)), int(rr), 2)
            ap = controls.get("aim_pos")
            if ap:
                pygame.draw.circle(surface, (255, 235, 120), (int(x + ap[0] * w), int(y + ap[1] * h)), 5)
    else:
        pygame.draw.rect(surface, (14, 16, 26), (x, y, w, h))
        draw_text(surface, "Không có webcam", x + w // 2, y + h // 2, 20, (200, 200, 210), "center")
    ok_l, ok_r = controls.get("left_hand_seen"), controls.get("right_hand_seen")
    pygame.draw.rect(surface, (110, 220, 140) if (ok_l or ok_r) else (200, 200, 210), (x, y, w, h), 2)
    ty = y + h + 8
    if controller_available:
        draw_text(surface, "Tay trái: di chuyển ✓" if ok_l else "Đưa tay trái vào khung hình", x, ty, 16,
                  (130, 235, 170) if ok_l else (250, 210, 90), bold=False)
        draw_text(surface, "Tay phải: nắm = đánh ✓" if ok_r else "Tay phải: nắm = đánh", x, ty + 22, 16,
                  (130, 235, 170) if ok_r else (250, 210, 90), bold=False)
        draw_text(surface, "Xòe = đỡ · 1 ngón = đổi · 2 ngón = dùng", x, ty + 44, 15, (200, 215, 235), bold=False)
    else:
        draw_text(surface, "Webcam tắt – dùng bàn phím", x, ty, 16, (250, 210, 90), bold=False)
        draw_text(surface, "WASD đi · ←↑↓→ bắn · J bắn", x, ty + 22, 16, (200, 215, 235), bold=False)


w_cam, h_cam = 192, 144


def draw_hud(surface, ctx):
    p, level = ctx["player"], ctx["level"]
    # --- trai tren: man + dot + diem
    draw_panel(surface, (12, 12, 250, 70), alpha=215, radius=8)
    draw_text(surface, f"{ctx['stage_name']}", 28, 22, 22, GOLD)
    draw_text(surface, f"Đợt {min(level.wave, level.max_waves)}/{level.max_waves}", 232, 24, 19, WHITE, "topright")
    draw_text(surface, f"Điểm: {p.score}", 28, 50, 21, WHITE)
    # --- giua tren: ten + HP + NL
    box = pygame.Rect(0, 12, 330, 84)
    box.centerx = CX - 60
    draw_panel(surface, box, alpha=215, radius=8)
    draw_text(surface, (ctx["player_name"] or "NINJA").upper()[:16], box.centerx, box.y + 14, 20, WHITE, "center")
    draw_bar(surface, (box.x + 56, box.y + 30, 258, 18), p.health, 100, (70, 210, 105), f"{int(p.health)}/100", 15)
    draw_bar(surface, (box.x + 56, box.y + 54, 258, 16), p.energy, 100, (65, 155, 235), f"{int(p.energy)}", 14)
    draw_text(surface, "HP", box.x + 14, box.y + 39, 17, (170, 240, 190), "midleft")
    draw_text(surface, "NL", box.x + 14, box.y + 62, 17, (150, 205, 255), "midleft")
    # --- boss
    if level.boss_spawned and level.enemies:
        boss = level.enemies[0]
        by = box.bottom + 10
        name = BOSS_NAME_MAP.get(boss.name, boss.name.upper())
        draw_text(surface, name, box.centerx, by, 20, (255, 160, 160), "midtop")
        draw_bar(surface, (box.centerx - 170, by + 26, 340, 12), boss.health, boss.max_health, RED)
        if boss.boss_weakened > 0:
            status, col = "BOSS SUY YẾU – HÃY TẤN CÔNG!", (130, 235, 160)
        elif boss.boss_skill_timer > 0:
            status, col = f"CẢNH BÁO: {BOSS_SKILLS.get(boss.boss_skill_name, 'KỸ NĂNG')}", (255, 185, 90)
        else:
            status = f"Pha {boss.boss_phase}" + ("  ·  CUỒNG NỘ" if boss.enraged else "")
            col = (210, 220, 235)
        draw_text(surface, status, box.centerx, by + 42, 18, col, "midtop")
    # --- camera
    if ctx["show_camera"]:
        draw_camera_panel(surface, ctx["preview"], ctx["controls"], ctx["controller_available"], ctx["sens_value"])
    # --- ky nang
    sel = ctx["selected_skill"]
    desc = SKILL_DESC.get(sel)
    if desc:
        draw_text(surface, desc, CX, SCREEN_HEIGHT - 112, 19, (190, 220, 245), "center", bold=False)
    for slot, rect in skill_card_rects(ctx["unlocked_skills"]).items():
        label, cost = SKILL_LABELS[slot]
        chosen = slot == sel
        draw_panel(surface, rect, alpha=225, border=GOLD if chosen else (100, 130, 160),
                   fill=(46, 56, 90) if chosen else (20, 28, 46), radius=7)
        draw_text(surface, label, rect.centerx, rect.y + 17, 21, WHITE, "center")
        draw_text(surface, cost, rect.centerx, rect.y + 41, 15, (110, 215, 255), "center", bold=False)
        badge = pygame.Rect(rect.x - 6, rect.y - 8, 22, 22)
        pygame.draw.rect(surface, GOLD if chosen else (80, 100, 130), badge, border_radius=5)
        draw_text(surface, str(slot), badge.centerx, badge.centery, 16, INK, "center", shadow=False)
        cd = p.skill_cooldowns.get(slot, 0)
        if cd > 0:
            total = {3: 7 * FPS, 4: 90, 5: 8 * FPS, 6: 150}[slot]
            veil = pygame.Surface((rect.w - 4, int((rect.h - 4) * min(1.0, cd / total))), pygame.SRCALPHA)
            veil.fill((0, 0, 0, 150))
            surface.blit(veil, (rect.x + 2, rect.bottom - 2 - veil.get_height()))
            draw_text(surface, f"{(cd + FPS - 1) // FPS}s", rect.centerx, rect.centery, 24, (255, 170, 110), "center")
    draw_text(surface, "WASD đi  ·  ←↑↓→ / J bắn  ·  Shift đỡ  ·  Space lướt  ·  K kỹ năng  ·  Esc tạm dừng",
              CX, SCREEN_HEIGHT - 20, 16, (205, 212, 225), "center", bold=False)
    if ctx["message_timer"] > 0:
        draw_text(surface, p.skill_name or "KỸ NĂNG!", CX, 190, 40, GOLD, "center")
