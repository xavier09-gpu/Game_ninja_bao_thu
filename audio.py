"""Quan ly am thanh + nhac nen cho Ninja Bao Thu.

- Tu tao file .wav (make_audio.py) vao assets/audio neu con thieu.
- Neu may khong co thiet bi am thanh, moi lenh play() thanh no-op, game van chay binh thuong.
"""
import os
import time

import pygame

from settings import MUSIC_VOLUMES, SFX_VOLUMES

AUDIO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "audio")

# Thoi gian toi thieu (giay) giua hai lan phat cung mot am thanh, tranh "chong" tieng.
COOLDOWNS = {
    "hit": 0.07, "enemy_shoot": 0.12, "menu_move": 0.04, "menu_select": 0.08,
    "shuriken": 0.05, "deny": 0.25, "hurt": 0.1, "block": 0.1,
}
# He so am luong rieng tung hieu ung (tinh tren am luong hieu ung chung).
GAINS = {"enemy_shoot": 0.6, "hit": 0.8, "shuriken": 0.8}
DUCK_FACTOR = 0.35


def pre_init():
    """Goi truoc pygame.init() de dat bo dem nho -> do tre am thanh thap."""
    try:
        pygame.mixer.pre_init(22050, -16, 2, 512)
    except pygame.error:
        pass


class AudioManager:
    def __init__(self, music_level=2, sfx_level=2, folder=AUDIO_DIR):
        self.folder = folder
        self.enabled = False
        self.muted = False
        self.ducked = False
        self.music_level = int(music_level)
        self.sfx_level = int(sfx_level)
        self.sounds = {}
        self.current_music = None
        self._last_play = {}

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(22050, -16, 2, 512)
            pygame.mixer.set_num_channels(20)
        except pygame.error as error:
            print("[Audio] Khong mo duoc thiet bi am thanh, game se chay khong tieng:", error)
            return

        self._ensure_files()
        self._load_sounds()
        self.enabled = True
        self._apply_music_volume()

    # ------------------------------------------------------------ khoi tao
    def _ensure_files(self):
        try:
            import make_audio
            if make_audio.missing_files(self.folder):
                print("[Audio] Dang tao am thanh lan dau (mat vai giay)...")
                make_audio.generate_all(self.folder, verbose=False)
        except Exception as error:   # numpy thieu, khong ghi duoc o dia...
            print("[Audio] Khong tao duoc am thanh:", error)

    def _load_sounds(self):
        sfx_dir = os.path.join(self.folder, "sfx")
        if not os.path.isdir(sfx_dir):
            return
        for name in os.listdir(sfx_dir):
            if name.lower().endswith((".wav", ".ogg", ".mp3")):
                try:
                    self.sounds[os.path.splitext(name)[0]] = pygame.mixer.Sound(os.path.join(sfx_dir, name))
                except pygame.error as error:
                    print(f"[Audio] Khong tai duoc {name}: {error}")

    # ------------------------------------------------------------ am luong
    @property
    def sfx_volume(self):
        return 0.0 if self.muted else SFX_VOLUMES[self.sfx_level]

    @property
    def music_volume(self):
        if self.muted:
            return 0.0
        return MUSIC_VOLUMES[self.music_level] * (DUCK_FACTOR if self.ducked else 1.0)

    def _apply_music_volume(self):
        if self.enabled:
            pygame.mixer.music.set_volume(self.music_volume)

    def set_levels(self, music=None, sfx=None):
        if music is not None:
            self.music_level = max(0, min(len(MUSIC_VOLUMES) - 1, int(music)))
        if sfx is not None:
            self.sfx_level = max(0, min(len(SFX_VOLUMES) - 1, int(sfx)))
        self._apply_music_volume()

    def toggle_mute(self):
        self.muted = not self.muted
        self._apply_music_volume()
        return self.muted

    def set_duck(self, flag):
        """Ha nho nhac nen (khi tam dung / nhan vat chet)."""
        flag = bool(flag)
        if flag != self.ducked:
            self.ducked = flag
            self._apply_music_volume()

    # ------------------------------------------------------------ phat
    def play(self, name, volume=1.0):
        if not self.enabled:
            return
        sound = self.sounds.get(name)
        vol = self.sfx_volume * volume * GAINS.get(name, 1.0)
        if sound is None or vol <= 0.0:
            return
        now = time.monotonic()
        gap = COOLDOWNS.get(name, 0.0)
        if gap and now - self._last_play.get(name, 0.0) < gap:
            return
        self._last_play[name] = now
        sound.set_volume(min(1.0, vol))
        sound.play()

    def play_music(self, track, loops=-1, fade_ms=700):
        """Doi bai nhac. Neu dang phat dung bai do roi thi khong lam gi."""
        if not self.enabled or track == self.current_music:
            return
        path = os.path.join(self.folder, "music", f"{track}.wav")
        if not os.path.isfile(path):
            path = os.path.join(self.folder, "music", f"{track}.ogg")
        if not os.path.isfile(path):
            return
        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.set_volume(self.music_volume)
            pygame.mixer.music.play(loops=loops, fade_ms=fade_ms)
            self.current_music = track
        except pygame.error as error:
            print(f"[Audio] Khong phat duoc nhac {track}: {error}")

    def stop_music(self):
        if self.enabled:
            pygame.mixer.music.stop()
            self.current_music = None
