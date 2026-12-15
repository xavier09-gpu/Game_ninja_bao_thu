# Cau hinh chung cua game Ninja Bao Thu

SCREEN_WIDTH = 960
SCREEN_HEIGHT = 540
FPS = 60
TITLE = "NINJA BAO THU - Pixel Art"

# Game duoc ve tren canvas nho roi phong to de tao phong cach pixel.
# Canvas game lon hon de cung dan tam xa va nhieu khong gian di chuyen.
PIXEL_SCALE = 2
WORLD_WIDTH = SCREEN_WIDTH // PIXEL_SCALE
WORLD_HEIGHT = SCREEN_HEIGHT // PIXEL_SCALE

GROUND_Y = 145
PLAYER_SPEED = 2.1
ENEMY_SPEED = 0.55

# Webcam
CAMERA_INDEX = 0 
CAMERA_WIDTH = 640
CAMERA_HEIGHT = 480
SHOW_CAMERA_PREVIEW = True

# Mau sac
BLACK = (12, 14, 24)
WHITE = (240, 240, 230)
RED = (220, 55, 65)
GREEN = (75, 220, 120)
BLUE = (65, 135, 235)
YELLOW = (250, 210, 80)
PURPLE = (170, 90, 220)

# --- Do kho: it quai hon, danh cham hon
ENEMY_FIRE_DELAY = 1.7        # nhan thoi gian hoi chieu ban cua quai (>1 = ban thua hon)
ENEMY_PROJECTILE_SPEED = 0.88 # nhan toc do dan cua quai (<1 = cham hon, de ne)

# --- Dieu khien tay (khung hinh webcam chuan hoa 0..1)
JOY_RADIUS_X = 0.11           # tay trai dich bao nhieu thi dat toc do toi da (ngang)
JOY_RADIUS_Y = 0.10           # (doc)
JOY_DEADZONE = 0.16
AIM_RADIUS = 0.075            # nam tay phai dich bao nhieu thi chon het huong ngam
AIM_DEADZONE = 0.30
SENSITIVITY_LEVELS = (0.75, 1.0, 1.35)   # thap / vua / cao

# --- Nang cap: dot quai & boss
MAX_WAVES = 8                 # so dot quai thuong truoc khi gap boss (truoc day: 5)
BOSS_SCALE = 1.7              # kich thuoc boss (1.0 = ban cu)
BOSS_HP_MULT = 1.6            # nhan mau boss
BOSS_DAMAGE_MULT = 1.3        # nhan sat thuong moi don cua boss
BOSS_SKILL_RATE = 1.0         # nhan thoi gian hoi chieu: <1 = boss tung chieu nhieu hon, >1 = it hon
BOSS_FIRE_DELAY = 1.15        # thoi gian hoi chieu ban thuong cua boss (rieng, khong dung ENEMY_FIRE_DELAY)
BOSS_PROJECTILE_SPEED = 1.0   # toc do dan cua boss

# --- Am thanh (muc 0..3 = TAT / THAP / VUA / CAO, chon trong Menu > CAI DAT)
MUSIC_VOLUMES = (0.0, 0.25, 0.5, 0.8)
SFX_VOLUMES = (0.0, 0.35, 0.7, 1.0)
