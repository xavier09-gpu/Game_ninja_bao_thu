"""Low-latency, two-hand gesture controller for Ninja Bao Thu.

Public API is intentionally compatible with main.py:
    controller = GestureController(camera_index)
    frame, controls = controller.read()
    controller.sensitivity = ...
    controller.available
    controller.close()

Gesture contract (right hand):
    fist       -> attack (held)
    open palm  -> block (held)
    V sign     -> skill (one-shot on entry)
    index only -> change skill (one-shot, cooldown protected)

Left hand controls a continuous virtual joystick.  The game-facing controls
schema is unchanged so the rest of the game does not need to be rewritten.
"""

from __future__ import annotations

import math
import os
import threading
import time
import urllib.request
from collections import deque

import cv2
import numpy as np

try:
    from settings import JOY_RADIUS_X, JOY_RADIUS_Y, JOY_DEADZONE, AIM_RADIUS, AIM_DEADZONE
except ImportError:  # Safe defaults for isolated testing; project settings take priority.
    JOY_RADIUS_X, JOY_RADIUS_Y = 0.12, 0.12
    JOY_DEADZONE, AIM_RADIUS, AIM_DEADZONE = 0.16, 0.16, 0.18

# Python 3.13 chi cai duoc mediapipe >= 0.10.30. Ban nay DA BO API cu `mp.solutions.hands`,
# nen dung MediaPipe Tasks (HandLandmarker) + file model .task.
try:
    import mediapipe as mp
    from mediapipe.tasks.python import vision as mp_vision
    from mediapipe.tasks.python.core.base_options import BaseOptions as MpBaseOptions
except ImportError:
    mp = None
    mp_vision = None
    MpBaseOptions = None

MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
             "hand_landmarker/float16/1/hand_landmarker.task")
MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "assets", "hand_landmarker.task")


def _ensure_model():
    """Tra ve bytes cua model; tu tai ve assets/ neu chua co."""
    ok = os.path.isfile(MODEL_PATH) and os.path.getsize(MODEL_PATH) > 1_000_000
    if not ok:
        print("Dang tai model hand_landmarker.task (~7 MB)...")
        os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
        tmp = MODEL_PATH + ".part"
        urllib.request.urlretrieve(MODEL_URL, tmp)
        os.replace(tmp, MODEL_PATH)
    with open(MODEL_PATH, "rb") as f:
        return f.read()   # doc bytes de tranh loi duong dan co dau/Unicode tren Windows


class GestureController:
    """Camera controller with independent capture/processing workers."""

    # Landmark indices: (MCP, PIP, DIP, TIP)
    _FINGERS = ((5, 6, 7, 8), (9, 10, 11, 12),
                (13, 14, 15, 16), (17, 18, 19, 20))

    def __init__(self, camera_index=0):
        self.cap = None
        self.hands = None
        self._last_ts_ms = 0
        self.available = False
        self.sensitivity = 1.0

        self._stop_event = threading.Event()
        self._cache_lock = threading.Lock()
        self._raw_frame = None
        self._raw_sequence = 0
        self._latest_frame = None
        self._latest_controls = self._empty_controls()
        self._last_capture_time = 0.0
        self._last_processed_time = 0.0
        self._capture_worker = None
        self._worker = None

        self._hand_positions = {"left": None, "right": None}
        self._left_lost = 0
        self._right_lost = 0
        self._joy_origin = None
        self._joy_smooth = [0.0, 0.0]
        self._last_move = (0.0, 0.0)
        self._joy_active = False
        self._aim_origin = None
        self._aim_history = deque(maxlen=3)
        self._aim_direction = None
        self._right_state = "NONE"
        self._candidate_state = "NONE"
        self._candidate_count = 0
        self._change_cooldown_until = 0.0
        self._last_process_tick = time.perf_counter()

        self.initialize(camera_index)

    @staticmethod
    def _empty_controls():
        return {
            "move": 0.0, "move_x": 0.0, "move_y": 0.0,
            "attack": False, "attack_pressed": False, "block": False,
            "jump": False, "crouch": False, "skill": False,
            "hand_seen": False, "left_hand_seen": False,
            "right_hand_seen": False, "gesture_name": "NONE",
            "change_skill": 0, "gesture_event": "",
            "attack_dx": 0.0, "attack_dy": 0.0, "aim_active": False,
            "joy_origin": None, "joy_pos": None,
            "aim_origin": None, "aim_pos": None,
        }

    def initialize(self, camera_index):
        if mp is None or mp_vision is None:
            print("MediaPipe chua cai hoac qua cu. Chay: pip install -U \"mediapipe>=0.10.30\"")
            print("Dieu khien bang ban phim duoc giu nguyen.")
            return
        try:
            # 1) Tao bo nhan dien tay truoc: loi model thi khong mo webcam lam gi.
            model_bytes = _ensure_model()
            options = mp_vision.HandLandmarkerOptions(
                base_options=MpBaseOptions(model_asset_buffer=model_bytes),
                running_mode=mp_vision.RunningMode.VIDEO,
                num_hands=2,
                min_hand_detection_confidence=0.45,
                min_hand_presence_confidence=0.45,
                min_tracking_confidence=0.50,
            )
            self.hands = mp_vision.HandLandmarker.create_from_options(options)

            # 2) Mo webcam: thu DirectShow, Media Foundation, roi backend mac dinh (Windows).
            backends = (cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY)
            for backend in backends:
                cap = cv2.VideoCapture(camera_index, backend)
                if cap.isOpened():
                    self.cap = cap
                    break
                cap.release()
            if self.cap is None:
                print("Khong mo duoc webcam (thu doi CAMERA_INDEX trong settings.py).")
                self.close()
                return

            self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            self.cap.set(cv2.CAP_PROP_FPS, 30)
            self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            try:
                cv2.setNumThreads(1)
            except cv2.error:
                pass

            self.available = True
            self._capture_worker = threading.Thread(
                target=self._capture_loop, name="NinjaCameraCapture", daemon=True)
            self._worker = threading.Thread(
                target=self._process_loop, name="NinjaGestureProcess", daemon=True)
            self._capture_worker.start()
            self._worker.start()
            print("Da khoi tao Gesture Controller v3 (MediaPipe Tasks).")
        except Exception as exc:  # noqa: BLE001 - mang/ctypes/model deu co the loi; game van chay bang phim
            print("Loi khoi tao dieu khien cu chi:", repr(exc))
            self.close()

    @staticmethod
    def _distance(a, b):
        return math.sqrt((a.x-b.x)**2 + (a.y-b.y)**2 + (a.z-b.z)**2)

    @staticmethod
    def _angle(a, b, c):
        """Angle ABC in degrees; more robust to in-plane hand rotation than Y tests."""
        v1 = (a.x-b.x, a.y-b.y, a.z-b.z)
        v2 = (c.x-b.x, c.y-b.y, c.z-b.z)
        n1 = math.sqrt(sum(v*v for v in v1))
        n2 = math.sqrt(sum(v*v for v in v2))
        if n1 < 1e-6 or n2 < 1e-6:
            return 0.0
        cosine = sum(x*y for x, y in zip(v1, v2)) / (n1*n2)
        return math.degrees(math.acos(max(-1.0, min(1.0, cosine))))

    @classmethod
    def _finger_extension(cls, lm, indices, palm_scale):
        mcp, pip, dip, tip = indices
        pip_angle = cls._angle(lm[mcp], lm[pip], lm[dip])
        dip_angle = cls._angle(lm[pip], lm[dip], lm[tip])
        reach = cls._distance(lm[mcp], lm[tip]) / max(palm_scale, 1e-5)
        # Require both a relatively straight finger and meaningful reach.
        score = (0.55 * min(1.0, max(0.0, (pip_angle-125.0)/45.0)) +
                 0.30 * min(1.0, max(0.0, (dip_angle-125.0)/45.0)) +
                 0.15 * min(1.0, max(0.0, (reach-0.55)/0.65)))
        return score >= 0.52, score

    @classmethod
    def _classify_right_hand(cls, lm):
        """Return a conservative gesture label using 3-D joint geometry."""
        palm_scale = cls._distance(lm[0], lm[9])
        if palm_scale < 1e-4:
            return "NONE"
        states = [cls._finger_extension(lm, finger, palm_scale) for finger in cls._FINGERS]
        extended = [is_extended for is_extended, _ in states]
        count = sum(extended)

        # Explicit, mutually exclusive poses prevent attack/block/skill overlap.
        if count == 0:
            return "ATTACK"
        if count == 4:
            return "BLOCK"
        if extended == [True, True, False, False]:
            return "SKILL"
        if extended == [True, False, False, False]:
            return "CHANGE"
        return "NONE"

    def _identify_sides(self, result):
        landmarks = result.hand_landmarks or []
        handedness = result.handedness or []
        sides = [None] * len(landmarks)
        used = set()
        for i, hand in enumerate(landmarks):
            if i >= len(handedness) or not handedness[i]:
                continue
            label = (handedness[i][0].category_name or "").lower()
            if label in ("left", "right") and label not in used:
                sides[i] = label
                used.add(label)

        unknown = [i for i, side in enumerate(sides) if side is None]
        available = [side for side in ("left", "right") if side not in used]

        def wrist(i):
            p = landmarks[i][0]
            return (p.x, p.y)

        # Assign both hands together when handedness is unavailable. A greedy
        # nearest-hand choice can swap identities when the hands cross.
        if len(unknown) == 2 and len(available) == 2:
            previous = [self._hand_positions.get(side) for side in available]
            if all(point is not None for point in previous):
                direct = (math.dist(wrist(unknown[0]), previous[0]) +
                          math.dist(wrist(unknown[1]), previous[1]))
                swapped = (math.dist(wrist(unknown[0]), previous[1]) +
                           math.dist(wrist(unknown[1]), previous[0]))
                assignment = available if direct <= swapped else available[::-1]
            else:
                ordered = sorted(unknown, key=lambda i: wrist(i)[0])
                sides[ordered[0]], sides[ordered[1]] = "left", "right"
                assignment = None
            if assignment is not None:
                for index, side in zip(unknown, assignment):
                    sides[index] = side
        else:
            for i in unknown:
                if not available:
                    break
                p = wrist(i)
                prior = {side: self._hand_positions[side] for side in available
                         if self._hand_positions[side] is not None}
                side = min(prior, key=lambda candidate: math.dist(p, prior[candidate])) if prior else (
                    "left" if p[0] < 0.5 else "right")
                sides[i] = side
                available.remove(side)

        for i, side in enumerate(sides):
            if side:
                self._hand_positions[side] = wrist(i)
        return sides

    @staticmethod
    def _palm(lm):
        ids = (0, 5, 9, 13, 17)
        return (sum(lm[i].x for i in ids)/len(ids),
                sum(lm[i].y for i in ids)/len(ids))

    def _update_joystick(self, lm, controls, dt):
        px, py = self._palm(lm)
        # Scale the virtual stick to the user's apparent palm size, not camera pixels.
        palm_width = max(self._distance(lm[5], lm[17]), 0.035)
        radius_x = max(JOY_RADIUS_X, palm_width * 2.25) / max(0.65, self.sensitivity)
        radius_y = max(JOY_RADIUS_Y, palm_width * 2.25) / max(0.65, self.sensitivity)
        if self._joy_origin is None:
            self._joy_origin = [px, py]
            self._joy_smooth = [0.0, 0.0]
        ox, oy = self._joy_origin
        nx, ny = (px-ox)/radius_x, (py-oy)/radius_y
        magnitude = math.hypot(nx, ny)
        leash = 1.45
        if magnitude > leash:
            scale = leash / magnitude
            self._joy_origin[0] += (px-ox) * (1.0-scale)
            self._joy_origin[1] += (py-oy) * (1.0-scale)
            nx, ny = nx*scale, ny*scale
            magnitude = leash

        # Hysteresis: slightly larger threshold to start than to stop.
        start_deadzone = max(float(JOY_DEADZONE), 0.13)
        stop_deadzone = start_deadzone * 0.72
        if magnitude < (stop_deadzone if self._joy_active else start_deadzone):
            tx = ty = 0.0
            self._joy_active = False
        else:
            self._joy_active = True
            strength = min(1.0, (magnitude-start_deadzone)/(1.0-start_deadzone)) ** 1.10
            tx, ty = nx/magnitude*strength, ny/magnitude*strength

        # Adaptive low-pass: fast response on intentional movement, stronger damping
        # for small jitter. The game already applies its own frame-time smoothing.
        target_speed = math.hypot(tx-self._joy_smooth[0], ty-self._joy_smooth[1])
        alpha = 0.72 if target_speed > 0.20 else 0.42
        alpha = 1.0 - (1.0-alpha) ** max(0.5, dt*30.0)
        self._joy_smooth[0] += (tx-self._joy_smooth[0]) * alpha
        self._joy_smooth[1] += (ty-self._joy_smooth[1]) * alpha
        if abs(self._joy_smooth[0]) < 0.025: self._joy_smooth[0] = 0.0
        if abs(self._joy_smooth[1]) < 0.025: self._joy_smooth[1] = 0.0
        self._last_move = tuple(self._joy_smooth)
        controls["move_x"], controls["move_y"] = self._last_move
        controls["move"] = controls["move_x"]
        controls["joy_origin"] = tuple(self._joy_origin)
        controls["joy_pos"] = (px, py)

    def _update_aim(self, lm, controls):
        px, py = self._palm(lm)
        if self._aim_origin is None:
            self._aim_origin = [px, py]
            self._aim_history.clear()
            self._aim_direction = None
        radius = max(float(AIM_RADIUS), 0.08) / max(0.65, self.sensitivity)
        nx, ny = (px-self._aim_origin[0])/radius, (py-self._aim_origin[1])/radius
        magnitude = math.hypot(nx, ny)
        if magnitude > 1.5:
            scale = 1.5/magnitude
            self._aim_origin[0] += (px-self._aim_origin[0])*(1-scale)
            self._aim_origin[1] += (py-self._aim_origin[1])*(1-scale)
            nx, ny = nx*scale, ny*scale
        self._aim_history.append((nx, ny))
        ax = sum(p[0] for p in self._aim_history)/len(self._aim_history)
        ay = sum(p[1] for p in self._aim_history)/len(self._aim_history)
        controls["aim_origin"] = tuple(self._aim_origin)
        controls["aim_pos"] = (px, py)
        if math.hypot(ax, ay) < max(float(AIM_DEADZONE), 0.15):
            controls["aim_active"] = False
            controls["attack_dx"] = controls["attack_dy"] = 0.0
            return
        angle = math.atan2(ay, ax)
        idx = int(round(angle/(math.pi/4))) % 8
        if self._aim_direction is not None:
            old_angle = self._aim_direction * math.pi/4
            diff = abs((angle-old_angle+math.pi) % math.tau-math.pi)
            if diff < math.radians(25):
                idx = self._aim_direction
        self._aim_direction = idx
        controls["attack_dx"] = math.cos(idx*math.pi/4)
        controls["attack_dy"] = math.sin(idx*math.pi/4)
        controls["aim_active"] = True

    def _stabilize_gesture(self, raw):
        if raw == self._candidate_state:
            self._candidate_count += 1
        else:
            self._candidate_state = raw
            self._candidate_count = 1
        # Two consecutive observations for discrete poses; no four-frame wait.
        if self._candidate_count >= 2:
            self._right_state = raw
        return self._right_state

    def _read_once(self, frame):
        controls = self._empty_controls()
        if not self.available:
            return None, controls
        frame = cv2.flip(frame, 1)
        h, w = frame.shape[:2]
        if w > 480:
            scale = 480.0 / w
            frame = cv2.resize(frame, (480, max(1, int(h*scale))), interpolation=cv2.INTER_AREA)
        rgb = np.ascontiguousarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        # VIDEO mode can timestamp tang dan nghiem ngat (ms).
        ts = int(time.perf_counter() * 1000)
        if ts <= self._last_ts_ms:
            ts = self._last_ts_ms + 1
        self._last_ts_ms = ts
        result = self.hands.detect_for_video(mp_image, ts)
        now = time.perf_counter()
        dt = max(1/60, min(0.10, now-self._last_process_tick))
        self._last_process_tick = now
        left_found = right_found = False

        if result.hand_landmarks:
            sides = self._identify_sides(result)
            for i, lm in enumerate(result.hand_landmarks):
                side = sides[i]
                controls["hand_seen"] = True
                if side == "left" and not left_found:
                    left_found = True
                    controls["left_hand_seen"] = True
                    self._update_joystick(lm, controls, dt)
                elif side == "right" and not right_found:
                    right_found = True
                    controls["right_hand_seen"] = True
                    raw = self._classify_right_hand(lm)
                    previous_gesture = self._right_state
                    gesture = self._stabilize_gesture(raw)
                    entered = gesture != previous_gesture
                    controls["gesture_name"] = gesture

                    # The right-hand command states are exclusive by construction.
                    controls["attack"] = gesture == "ATTACK"
                    controls["block"] = gesture == "BLOCK"
                    controls["attack_pressed"] = entered and gesture == "ATTACK"
                    if gesture == "ATTACK":
                        self._update_aim(lm, controls)
                    else:
                        self._aim_origin = None
                        self._aim_history.clear()
                        self._aim_direction = None

                    if entered and gesture == "SKILL":
                        controls["skill"] = True
                        controls["gesture_event"] = "SKILL"
                    if entered and gesture == "CHANGE" and now >= self._change_cooldown_until:
                        controls["change_skill"] = 1
                        controls["gesture_event"] = "CHANGE"
                        self._change_cooldown_until = now + 0.55

        if left_found:
            self._left_lost = 0
        else:
            self._left_lost += 1
            # Short grace period prevents a one-frame tracking dropout from jerking
            # the avatar, then decay rapidly to neutral for safety.
            if self._left_lost <= 3 and self._joy_origin is not None:
                decay = 1.0 - self._left_lost/4.0
                controls["move_x"] = self._last_move[0]*decay
                controls["move_y"] = self._last_move[1]*decay
                controls["move"] = controls["move_x"]
                controls["left_hand_seen"] = True
                controls["joy_origin"] = tuple(self._joy_origin)
            else:
                self._joy_smooth = [0.0, 0.0]
                self._last_move = (0.0, 0.0)
                if self._left_lost > 8:
                    self._joy_origin = None
                    self._joy_active = False

        if right_found:
            self._right_lost = 0
        else:
            self._right_lost += 1
            # Do not leave attack/block active when the hand is no longer visible.
            if self._right_lost >= 2:
                self._right_state = "NONE"
                self._candidate_state = "NONE"
                self._candidate_count = 0
                self._aim_origin = None
                self._aim_history.clear()
                self._aim_direction = None

        return frame, controls

    def _capture_loop(self):
        failures = 0
        while not self._stop_event.is_set() and self.available:
            try:
                ok, frame = self.cap.read()
            except cv2.error as exc:
                print("Loi doc webcam:", exc)
                self.available = False
                break
            if not ok:
                failures += 1
                if failures >= 45:
                    print("Webcam mat ket noi; chuyen sang ban phim.")
                    self.available = False
                    break
                self._stop_event.wait(0.008)
                continue
            failures = 0
            with self._cache_lock:
                self._raw_frame = frame
                self._raw_sequence += 1
                self._last_capture_time = time.perf_counter()

    def _process_loop(self):
        processed_sequence = -1
        while not self._stop_event.is_set() and self.available:
            with self._cache_lock:
                sequence = self._raw_sequence
                frame = self._raw_frame if sequence != processed_sequence else None
            if frame is None:
                self._stop_event.wait(0.002)
                continue
            processed_sequence = sequence
            try:
                processed, controls = self._read_once(frame)
                with self._cache_lock:
                    self._latest_frame = processed
                    self._latest_controls = controls
                    self._last_processed_time = time.perf_counter()
            except (cv2.error, RuntimeError, TypeError, ValueError, OSError) as exc:
                print("Loi xu ly webcam:", exc)
                self._stop_event.wait(0.01)

    def read(self):
        with self._cache_lock:
            frame = self._latest_frame
            controls = dict(self._latest_controls)
            capture_time = self._last_capture_time
            processed_time = self._last_processed_time
        now = time.perf_counter()
        if not self.available:
            return None, self._empty_controls()
        if (not capture_time or now-capture_time > 0.25 or
                not processed_time or now-processed_time > 0.25):
            return frame, self._empty_controls()
        return frame, controls

    def close(self):
        self._stop_event.set()
        for worker in (self._capture_worker, self._worker):
            if worker is not None and worker.is_alive():
                worker.join(timeout=1.0)
        if self.cap is not None:
            self.cap.release()
            self.cap = None
        if self.hands is not None:
            self.hands.close()
            self.hands = None
        self.available = False
        try:
            cv2.destroyAllWindows()
        except cv2.error:
            pass