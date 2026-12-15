# Ninja Báo Thù – bản cập nhật

## Chạy game
    pip install pygame opencv-python mediapipe
    python main.py
(Sprite đã được tạo sẵn trong assets/. Muốn vẽ lại: `python make_sprites.py`.)

## Điều khiển
Tay trái (webcam): joystick nổi – vị trí đưa tay vào là tâm, dịch tay để đi 8 hướng.
Tay phải: nắm = bắn (dịch nắm tay để chọn 1 trong 8 hướng), xòe = đỡ, 1 ngón = đổi kỹ năng, 2 ngón = dùng kỹ năng.
Bàn phím: WASD đi, ←↑↓→ chọn hướng và bắn, J bắn, Shift đỡ, Space lướt, K dùng kỹ năng, 1-6 chọn kỹ năng, M bật/tắt âm thanh, Esc tạm dừng.

## Chỉnh độ khó / độ nhạy (settings.py)
ENEMY_FIRE_DELAY, ENEMY_PROJECTILE_SPEED, JOY_RADIUS_X/Y, JOY_DEADZONE, AIM_RADIUS, AIM_DEADZONE
Trong game: Menu > CÀI ĐẶT > ĐỘ NHẠY TAY (thấp / vừa / cao).

## Nâng cấp đợt quái & boss (settings.py)
MAX_WAVES (số đợt, mặc định 8), BOSS_SCALE (độ to boss), BOSS_HP_MULT, BOSS_DAMAGE_MULT,
BOSS_SKILL_RATE (<1 = boss tung chiêu nhiều hơn), BOSS_FIRE_DELAY, BOSS_PROJECTILE_SPEED

## Âm thanh & nhạc nền
- Không cần file ngoài: lần chạy đầu game tự tổng hợp âm thanh vào `assets/audio/` (mất ~2 giây, cần `numpy` – đã có sẵn khi cài opencv/mediapipe). Muốn tạo lại: `python make_audio.py --force`.
- Nhạc nền theo ngữ cảnh: menu/cốt truyện, 3 bài riêng cho 3 màn, 3 bài boss, nhạc thắng / thua.
- Hiệu ứng: phi tiêu, trúng đòn, quái chết, bị thương, đỡ đòn, từng kỹ năng, quái bắn, đợt quái mới, boss xuất hiện / báo chiêu / tung chiêu / chết, menu.
- Chỉnh trong game: Menu > CÀI ĐẶT > NHẠC NỀN / ÂM HIỆU ỨNG (tắt / thấp / vừa / cao, ← → để đổi). Phím M tắt/bật nhanh. Nhạc tự nhỏ lại khi tạm dừng.
- Dùng âm thanh riêng: chép file .wav (hoặc .ogg) cùng tên vào `assets/audio/sfx/` hoặc `assets/audio/music/`; game sẽ dùng file đó thay vì tự tạo.
- Chỉnh mức âm lượng: MUSIC_VOLUMES, SFX_VOLUMES trong settings.py. Nếu máy không có thiết bị âm thanh, game vẫn chạy bình thường (không tiếng).

