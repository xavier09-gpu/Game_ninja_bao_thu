import math
import os
import pygame


_FRAME_CACHE = {}


class SpriteAnimation:
    """Loads pre-sliced PNG frames once and advances them using delta time."""

    DEFAULT_FPS = {
        "idle": 8, "walk": 12, "attack": 14,
        "block": 10, "hurt": 12, "death": 9,
    }

    def __init__(self, character_folder, frame_size=None, fps_overrides=None):
        self.character_folder = character_folder
        self.frame_size = frame_size
        self.fps = dict(self.DEFAULT_FPS)
        if fps_overrides:
            self.fps.update(fps_overrides)

        self.animations = {}
        self.state = None
        self.frame_index = 0
        self.elapsed = 0.0
        self.finished = False
        # Crossfade: giu frame cuoi cua trang thai truoc de hoa tan sang trang thai moi.
        self.fade_time = 0.14
        self.fade = 1.0
        self._prev_frame = None
        self._load_all()

    def _load_all(self):
        key = (os.path.abspath(self.character_folder), self.frame_size)
        cached = _FRAME_CACHE.get(key)
        if cached is not None:
            self.animations = {state: list(frames) for state, frames in cached.items()}
            return
        for state in self.DEFAULT_FPS:
            folder = os.path.join(self.character_folder, state)
            paths = []
            if os.path.isdir(folder):
                paths = sorted(
                    os.path.join(folder, name)
                    for name in os.listdir(folder)
                    if name.lower().endswith((".png", ".webp"))
                )
            if not paths:
                paths = [
                    os.path.join(self.character_folder, f"{state}{extension}")
                    for extension in (".png", ".webp")
                    if os.path.isfile(
                        os.path.join(self.character_folder, f"{state}{extension}")
                    )
                ][:1]
            frames = []
            for path in paths:
                try:
                    image = pygame.image.load(path).convert_alpha()
                    if self.frame_size:
                        image = pygame.transform.scale(image, self.frame_size)
                    frames.append(image)
                except (pygame.error, OSError) as error:
                    print(f"[Animation] Cannot load {path}: {error}")
            if frames:
                self.animations[state] = frames
        _FRAME_CACHE[key] = {state: list(frames) for state, frames in self.animations.items()}

    def has(self, state):
        return bool(self.animations.get(state))

    def play(self, state, dt, speed_scale=1.0):
        if not self.has(state):
            return None

        if state != self.state:
            if self.state is not None and self.has(self.state):
                prev_frames = self.animations[self.state]
                self._prev_frame = prev_frames[min(self.frame_index, len(prev_frames) - 1)]
                self.fade = 0.0
            self.state = state
            self.frame_index = 0
            self.elapsed = 0.0
            self.finished = False

        dt = max(0.0, min(float(dt), 0.1))
        if self.fade < 1.0:
            self.fade = min(1.0, self.fade + dt / self.fade_time)
            if self.fade >= 1.0:
                self._prev_frame = None

        frames = self.animations[state]
        if state == "death" and len(frames) == 1:
            self.finished = True
        if len(frames) > 1 and not self.finished:
            self.elapsed += dt * max(0.2, float(speed_scale))
            frame_duration = 1.0 / max(1, self.fps.get(state, 12))
            while self.elapsed >= frame_duration:
                self.elapsed -= frame_duration
                if state == "death":
                    self.frame_index = min(self.frame_index + 1, len(frames) - 1)
                    if self.frame_index == len(frames) - 1:
                        self.finished = True
                        break
                else:
                    self.frame_index = (self.frame_index + 1) % len(frames)

        return frames[self.frame_index]

    def _transform(self, image, rect, facing, motion):
        """Ap dung quay mat muot, nghieng nguoi, nhun len frame sprite."""
        w, h = rect.size
        if image.get_size() != (w, h):
            image = pygame.transform.scale(image, (w, h))
        face = facing
        sx = sy = 1.0
        angle = 0.0
        if motion is not None:
            face = motion.facing_vis
            sx, sy, angle, _, _ = motion.sprite_transform()
        turn = max(0.22, abs(face))          # quay mat: thu hep roi mo rong, khong lat tuc thoi
        flip = face < 0
        tw, th = max(1, int(round(w * sx * turn))), max(1, int(round(h * sy)))
        if (tw, th) != (w, h):
            image = pygame.transform.scale(image, (tw, th))
        if flip:
            image = pygame.transform.flip(image, True, False)
        if abs(angle) > 0.7:
            # Xoay quanh ban chan de nhan vat nghieng ve phia di chuyen.
            pivot = (image.get_width() / 2.0, image.get_height())
            rot = pygame.transform.rotate(image, angle)
            th_ = math.radians(angle)
            ox, oy = pivot[0] - image.get_width() / 2.0, pivot[1] - image.get_height() / 2.0
            nx = ox * math.cos(th_) + oy * math.sin(th_)
            ny = -ox * math.sin(th_) + oy * math.cos(th_)
            px, py = rot.get_width() / 2.0 + nx, rot.get_height() / 2.0 + ny
            return rot, (rect.centerx - px, rect.bottom - py)
        return image, (rect.centerx - image.get_width() / 2.0, rect.bottom - image.get_height())

    def draw(self, surface, state, rect, facing=1, motion=None, alpha=255):
        frame = self.play(state, 0.0)
        if frame is None:
            return False
        # Rect la khung co dinh chung cho moi frame, chan luon nam o rect.bottom.
        if self.fade < 1.0 and self._prev_frame is not None:
            old, pos = self._transform(self._prev_frame, rect, facing, motion)
            old = old.copy()
            old.set_alpha(int(alpha * (1.0 - self.fade)))
            surface.blit(old, pos)
        image, pos = self._transform(frame, rect, facing, motion)
        if alpha < 255 or self.fade < 1.0:
            image = image.copy()
            image.set_alpha(int(alpha * self.fade))
        surface.blit(image, pos)
        return True
