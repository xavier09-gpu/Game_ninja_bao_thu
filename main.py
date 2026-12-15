import math
import sys

import cv2
import pygame

import ui
from audio import AudioManager, pre_init
from entities import Player
from gesture import GestureController
from level import Level
from save_system import load_progress, save_progress
from settings import *

STAGE_NAMES = {1: "RỪNG TRE", 2: "LÀNG TUYẾT", 3: "NÚI LỬA"}
SENS_LABELS = ("THẤP", "VỪA", "CAO")
LEVEL_LABELS = ("TẮT", "THẤP", "VỪA", "CAO")
SKILL_SFX = {3: "heal", 4: "dash", 5: "clone", 6: "fireball"}

# Cac doan hoi thoai ngan giua cac man (co dau day du, font Times New Roman).
STORY = {
    1: {
        "title": "CHƯƠNG 1 – TRO TÀN",
        "lines": [
            ["Đêm đen, gia tộc ninja của bạn bị tàn sát.",
             "Ngôi làng chỉ còn lại tro tàn và ký ức.",
             "Trước khi gục ngã, sư phụ tiết lộ dấu mối:"],
            ["Kẻ chủ mưu mang dấu ấn của Hắc Trúc.",
             "Hắc Trúc Kiếm Sĩ đang ẩn mình trong rừng trúc.",
             "Hãy vượt qua toàn bộ canh vệ để tìm ra hắn."],
            ["MỤC TIÊU: TIÊU DIỆT HẮC TRÚC KIẾM SĨ",
             "Phần thưởng: Kỹ năng PHÂN THÂN.",
             "Hành trình báo thù bắt đầu từ đây."],
        ],
    },
    2: {
        "title": "CHƯƠNG 2 – HÀNH TRÌNH",
        "lines": [
            ["Dấu vết của Hắc Trúc dẫn đến làng tuyết.",
             "Tại đây, bạn tìm thấy mật lệnh của kẻ chủ mưu.",
             "Nó nhắc đến một nữ pháp sư đang canh giữ."],
            ["Tuyết Nữ Pháp Sư dùng băng thuật để chặn đường.",
             "Ảo thuật của bà ta có thể đánh lạc hướng ninja.",
             "Hãy phá giải bằng cách đánh đúng thời điểm."],
            ["MỤC TIÊU: TIÊU DIỆT TUYẾT NỮ PHÁP SƯ",
             "Phần thưởng: Kỹ năng HỎA CẦU.",
             "Bí mật về kẻ chủ mưu sắp được phơi bày."],
        ],
    },
    3: {
        "title": "CHƯƠNG 3 – BÁO THÙ",
        "lines": [
            ["Mật lệnh đưa bạn đến miền núi lửa.",
             "Kẻ đứng sau thảm kịch đang chờ bạn tại đây.",
             "Sức nóng và dung nham bao phủ chiến trường."],
            ["Hỏa Sơn Quái Thú là vật canh cuối cùng.",
             "Nó được tạo ra để bảo vệ căn cứ của kẻ thù.",
             "Hãy đánh bại nó và kết thúc mọi thứ."],
            ["MỤC TIÊU: TIÊU DIỆT HỎA SƠN QUÁI THÚ",
             "Đối mặt kẻ chủ mưu và đòi lại công lý.",
             "Trận chiến cuối cùng bắt đầu!"],
        ],
    },
}

TYPE_SPEED = 55.0   # ky tu / giay trong man cot truyen


def keyboard_controls():
    return {
        "move": 0, "move_x": 0, "move_y": 0, "attack": False, "attack_dx": 0.0, "attack_dy": 0.0,
        "aim_active": False, "block": False, "jump": False, "crouch": False, "skill": False,
        "change_skill": 0, "gesture_event": "", "hand_seen": False, "left_hand_seen": False,
        "right_hand_seen": False, "joy_origin": None, "joy_pos": None, "aim_origin": None, "aim_pos": None,
    }


def main():
    pre_init()
    pygame.init()
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.display.set_caption(TITLE)
    clock = pygame.time.Clock()

    arena_canvas = pygame.Surface((WORLD_WIDTH, WORLD_HEIGHT))
    scaled_screen = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))

    screen.fill((13, 18, 32))
    ui.draw_text(screen, "NINJA BÁO THÙ – ĐANG TẢI...", SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2, 32,
                 (235, 65, 65), "center")
    pygame.display.flip()

    print("Dang khoi tao MediaPipe va webcam...")
    controller = GestureController(CAMERA_INDEX)
    print("Khoi tao webcam hoan tat.")

    data = load_progress()
    unlocked_stage = data["unlocked"]
    player_name = data["player_name"]
    unlocked_skills = list(data["unlocked_skills"])
    show_camera = data["show_camera"] and SHOW_CAMERA_PREVIEW
    sensitivity = data["sensitivity"]
    music_level = data["music"]
    sfx_level = data["sfx"]
    controller.sensitivity = SENSITIVITY_LEVELS[sensitivity]
    audio = AudioManager(music_level, sfx_level)

    def persist():
        data.update({"unlocked": unlocked_stage, "player_name": player_name,
                     "unlocked_skills": unlocked_skills, "show_camera": show_camera,
                     "sensitivity": sensitivity, "music": music_level, "sfx": sfx_level})
        save_progress(data)

    bg = ui.MenuBackground()
    mid = SCREEN_WIDTH // 2

    main_menu = ui.MenuList(["BẮT ĐẦU", "CHỌN MÀN", "HƯỚNG DẪN", "CÀI ĐẶT", "ĐỔI TÊN", "THOÁT"],
                            cx=mid, top=190, w=340, h=42, gap=8)
    pause_menu = ui.MenuList(["TIẾP TỤC", "CHƠI LẠI MÀN", "HƯỚNG DẪN", "VỀ MENU CHÍNH"],
                             cx=mid, top=212, w=340, h=46, gap=10)
    settings_menu = ui.MenuList(["", "", "", "", "QUAY LẠI"], cx=mid, top=146, w=420, h=46, gap=10)
    win_menu = ui.MenuList(["", "CHỌN MÀN", "CHƠI LẠI"], cx=mid, top=262, w=340, h=46, gap=10)
    over_menu = ui.MenuList(["CHƠI LẠI MÀN NÀY", "CHỌN MÀN KHÁC", "VỀ MENU CHÍNH"], cx=mid, top=262,
                            w=340, h=46, gap=10)

    def refresh_settings_labels():
        settings_menu.labels[0] = f"HIỆN CAMERA:  {'BẬT' if show_camera else 'TẮT'}"
        settings_menu.labels[1] = f"ĐỘ NHẠY TAY:  {SENS_LABELS[sensitivity]}"
        settings_menu.labels[2] = f"NHẠC NỀN:  {LEVEL_LABELS[music_level]}"
        settings_menu.labels[3] = f"ÂM HIỆU ỨNG:  {LEVEL_LABELS[sfx_level]}"

    refresh_settings_labels()

    state = "menu"
    help_return = "menu"
    selected_stage = 1
    selected_skill = 3
    story_page = 0
    story_timer = 0.0
    name_input = player_name
    message_timer = 0
    last_skill = False
    last_keyboard_skill = False
    aim_dir = (1.0, 0.0)
    firing = False
    frozen = None
    preview_surface = None
    preview_counter = 0
    player, level = Player(), Level(selected_stage)
    controls = keyboard_controls()
    running = True

    def start_stage(stage):
        nonlocal player, level, last_skill, last_keyboard_skill, message_timer
        nonlocal story_page, story_timer, state, selected_stage, selected_skill, aim_dir
        selected_stage = stage
        player, level = Player(), Level(stage)
        last_skill = last_keyboard_skill = False
        message_timer = 0
        story_page = 0
        story_timer = 0.0
        selected_skill = 3
        aim_dir = (1.0, 0.0)
        state = "story"

    def next_label():
        return "MÀN TIẾP THEO" if selected_stage < 3 else "VỀ CHỌN MÀN"

    def toggle_setting(index, step=1):
        nonlocal show_camera, sensitivity, music_level, sfx_level
        if index == 0:
            show_camera = not show_camera
        elif index == 1:
            sensitivity = (sensitivity + step) % 3
            controller.sensitivity = SENSITIVITY_LEVELS[sensitivity]
        elif index == 2:
            music_level = (music_level + step) % len(LEVEL_LABELS)
            audio.set_levels(music=music_level)
        elif index == 3:
            sfx_level = (sfx_level + step) % len(LEVEL_LABELS)
            audio.set_levels(sfx=sfx_level)
            audio.play("menu_select")
        refresh_settings_labels()
        persist()

    def story_complete():
        lines = STORY[selected_stage]["lines"][story_page]
        return story_timer * TYPE_SPEED >= sum(len(x) for x in lines)

    def advance_story():
        nonlocal story_page, story_timer, state
        if not story_complete():
            story_timer = 999.0
            return
        story_page += 1
        story_timer = 0.0
        audio.play("menu_select")
        if story_page >= len(STORY[selected_stage]["lines"]):
            state = "play"

    def menu_ev(menu, event):
        """Nhu ui.menu_event nhung co tieng di chuyen / chon."""
        before = menu.index
        choice = ui.menu_event(menu, event)
        if choice is not None:
            audio.play("menu_select")
        elif menu.index != before:
            audio.play("menu_move")
        return choice

    def take_snapshot(lvl, plr):
        boss = next((e for e in lvl.enemies if e.boss and e.alive), None)
        return {
            "enemies": list(lvl.enemies),
            "hp": sum(max(0, e.health) for e in lvl.enemies if e.alive),
            "score": plr.score, "wave": lvl.wave, "boss_spawned": lvl.boss_spawned,
            "player_hp": plr.health, "boss": boss,
            "boss_timer": getattr(boss, "boss_skill_timer", 0) if boss else 0,
            "boss_phase": getattr(boss, "boss_phase", 1) if boss else 1,
        }

    def play_level_sfx(snap, lvl, plr):
        """So sanh truoc / sau level.update() de phat tieng danh trung, chet, boss..."""
        if plr.score > snap["score"]:
            boss_dead = snap["boss"] is not None and not snap["boss"].alive
            audio.play("boss_die" if boss_dead else "enemy_die")
        elif sum(max(0, e.health) for e in snap["enemies"]) < snap["hp"]:
            audio.play("hit")
        if plr.health < snap["player_hp"]:
            if plr.health <= 0:
                audio.play("player_die")
            else:
                audio.play("block" if plr.blocking else "hurt")
        if lvl.wave > snap["wave"]:
            audio.play("wave")
        if lvl.boss_spawned and not snap["boss_spawned"]:
            audio.play("boss_appear")
        boss = snap["boss"]
        if boss is not None and boss.alive:
            timer = getattr(boss, "boss_skill_timer", 0)
            if timer > 0 and snap["boss_timer"] == 0:
                audio.play("boss_warn")
            elif timer == 0 and snap["boss_timer"] > 0:
                audio.play("boss_skill")
            if getattr(boss, "boss_phase", 1) > snap["boss_phase"]:
                audio.play("boss_appear")
        if any(e.alive and e.pending_projectiles for e in lvl.enemies):
            audio.play("enemy_shoot")

    # =====================================================================
    while running:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        now = pygame.time.get_ticks() / 1000.0
        keys = pygame.key.get_pressed()

        camera_frame, controls = controller.read()
        if not controller.available:
            controls = keyboard_controls()

        # Mot ngon tro tay phai: chuyen lan luot cac ky nang da mo khoa.
        swipe = int(controls.get("change_skill", 0))
        if state == "play" and swipe:
            slots = sorted(unlocked_skills)
            if slots:
                idx = slots.index(selected_skill) if selected_skill in slots else 0
                selected_skill = slots[(idx + swipe) % len(slots)]
                player.select_skill(selected_skill)
                audio.play("menu_move")

        # ------------------------------------------------------------ su kien
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                continue

            if state == "name":
                if event.type == pygame.TEXTINPUT:
                    incoming = "".join(ch for ch in event.text if ch.isalnum() or ch in " _-")
                    name_input = (name_input + incoming)[:16]
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_BACKSPACE:
                        name_input = name_input[:-1]
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_ESCAPE):
                        player_name = name_input.strip() or "NINJA"
                        name_input = player_name
                        persist()
                        pygame.key.stop_text_input()
                        state = "menu"
                continue

            if event.type == pygame.KEYDOWN and event.key == pygame.K_m:
                audio.toggle_mute()

            if state == "menu":
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    running = False
                choice = menu_ev(main_menu, event)
                if choice == 0:
                    start_stage(selected_stage)
                elif choice == 1:
                    state = "select"
                elif choice == 2:
                    help_return, state = "menu", "help"
                elif choice == 3:
                    state = "settings"
                elif choice == 4:
                    name_input = player_name
                    pygame.key.start_text_input()
                    state = "name"
                elif choice == 5:
                    running = False

            elif state == "help":
                if (event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE)) \
                        or (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1):
                    state = help_return

            elif state == "settings":
                choice = menu_ev(settings_menu, event)
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        state = "menu"
                    elif event.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_a, pygame.K_d) \
                            and settings_menu.index in (0, 1, 2, 3):
                        toggle_setting(settings_menu.index,
                                       -1 if event.key in (pygame.K_LEFT, pygame.K_a) else 1)
                if choice in (0, 1, 2, 3):
                    toggle_setting(choice)
                elif choice == 4:
                    state = "menu"

            elif state == "select":
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        state = "menu"
                    elif event.key in (pygame.K_LEFT, pygame.K_a):
                        selected_stage = max(1, selected_stage - 1)
                        audio.play("menu_move")
                    elif event.key in (pygame.K_RIGHT, pygame.K_d):
                        selected_stage = min(unlocked_stage, selected_stage + 1)
                        audio.play("menu_move")
                    elif event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                        requested = event.key - pygame.K_0
                        if requested <= unlocked_stage:
                            selected_stage = requested
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        start_stage(selected_stage)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    for number, rect in ui.select_card_rects().items():
                        if rect.collidepoint(event.pos) and number <= unlocked_stage:
                            selected_stage = number
                    if ui.start_button_rect().collidepoint(event.pos):
                        start_stage(selected_stage)
                    elif ui.back_button_rect().collidepoint(event.pos):
                        state = "menu"

            elif state == "story":
                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        advance_story()
                    elif event.key == pygame.K_ESCAPE:
                        state = "play"
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    advance_story()

            elif state == "play":
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        frozen = scaled_screen.copy()
                        pause_menu.index = 0
                        audio.play("menu_select")
                        state = "pause"
                    elif event.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5, pygame.K_6):
                        requested = event.key - pygame.K_0
                        if requested in unlocked_skills:
                            selected_skill = requested
                            player.select_skill(requested)
                            audio.play("menu_move")
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    for number, rect in ui.skill_card_rects(unlocked_skills).items():
                        if rect.collidepoint(event.pos):
                            selected_skill = number
                            player.select_skill(number)

            elif state == "pause":
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    state = "play"
                choice = menu_ev(pause_menu, event)
                if choice == 0:
                    state = "play"
                elif choice == 1:
                    start_stage(selected_stage)
                elif choice == 2:
                    help_return, state = "pause", "help"
                elif choice == 3:
                    state = "menu"

            elif state == "win":
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    state = "menu"
                choice = menu_ev(win_menu, event)
                if choice == 0:
                    if selected_stage < 3:
                        start_stage(selected_stage + 1)
                    else:
                        state = "select"
                elif choice == 1:
                    state = "select"
                elif choice == 2:
                    start_stage(selected_stage)

            elif state == "gameover":
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    state = "menu"
                choice = menu_ev(over_menu, event)
                if choice == 0:
                    start_stage(selected_stage)
                elif choice == 1:
                    state = "select"
                elif choice == 2:
                    state = "menu"

        # ------------------------------------------------------------ nhac nen
        audio.set_duck(state == "pause" or (state == "play" and player.health <= 0))
        if state in ("menu", "settings", "name", "select", "story"):
            audio.play_music("menu")
        elif state == "play":
            boss_alive = level.boss_spawned and any(e.boss and e.alive for e in level.enemies)
            audio.play_music(f"boss_{selected_stage}" if boss_alive else f"stage_{selected_stage}")
        elif state == "win":
            audio.play_music("win", loops=0)
        elif state == "gameover":
            audio.play_music("gameover", loops=0)

        # --------------------------------------------------------- cap nhat + ve
        if state == "menu":
            ui.draw_main_menu(screen, bg, now, main_menu, player_name,
                              f"MÀN {selected_stage}: {STAGE_NAMES[selected_stage]}")

        elif state == "help":
            ui.draw_help(screen, bg, now)

        elif state == "settings":
            ui.draw_settings(screen, bg, now, settings_menu)

        elif state == "name":
            ui.draw_name(screen, bg, now, name_input)

        elif state == "select":
            ui.draw_select(screen, bg, now, unlocked_stage, selected_stage, STAGE_NAMES)

        elif state == "story":
            story_timer += dt
            lines = STORY[selected_stage]["lines"][story_page]
            ui.draw_story(screen, bg, now, STORY[selected_stage]["title"], lines, story_timer * TYPE_SPEED,
                          story_page, len(STORY[selected_stage]["lines"]), player_name, selected_stage)

        elif state == "play":
            level.draw_background(arena_canvas)
            player.update(controls, keys, dt)

            # ---- huong tan cong: mui ten ban phim > nam tay phai dich > huong dang nhin
            ax = (1 if keys[pygame.K_RIGHT] else 0) - (1 if keys[pygame.K_LEFT] else 0)
            ay = (1 if keys[pygame.K_DOWN] else 0) - (1 if keys[pygame.K_UP] else 0)
            arrow_aim = bool(ax or ay)
            if arrow_aim:
                length = math.hypot(ax, ay)
                aim_dir = (ax / length, ay / length)
            elif controls.get("aim_active"):
                aim_dir = (float(controls["attack_dx"]), float(controls["attack_dy"]))
            else:
                aim_dir = (float(player.facing), 0.0)

            firing = bool(controls.get("attack", False) or keys[pygame.K_j] or arrow_aim)
            if firing and player.attack():
                if abs(aim_dir[0]) > 0.12:
                    player.facing = 1 if aim_dir[0] > 0 else -1
                level.shoot_basic_shuriken(player, aim_dir[0], aim_dir[1])
                audio.play("shuriken")

            skill_now = controls.get("skill", False)
            keyboard_skill = keys[pygame.K_k] and not last_keyboard_skill
            if (skill_now and not last_skill) or keyboard_skill:
                used = player.use_skill(selected_skill) if selected_skill >= 3 and selected_skill in unlocked_skills else 0
                if used:
                    level.activate_skill(player, used)
                    message_timer = 40
                    audio.play(SKILL_SFX.get(used, "menu_select"))
                else:
                    audio.play("deny")
            last_skill = skill_now
            last_keyboard_skill = keys[pygame.K_k]

            snap = take_snapshot(level, player)
            level.update(player)
            play_level_sfx(snap, level, player)
            level.draw_effects(arena_canvas)
            for enemy in level.enemies:
                enemy.draw(arena_canvas)
            player.draw(arena_canvas)
            pygame.transform.scale(arena_canvas, (SCREEN_WIDTH, SCREEN_HEIGHT), scaled_screen)
            screen.blit(scaled_screen, (0, 0))

            ui.draw_aim_indicator(screen, player, aim_dir, firing, now)
            ui.draw_hud(screen, {
                "player": player, "level": level, "stage_name": STAGE_NAMES[selected_stage],
                "player_name": player_name, "selected_skill": selected_skill,
                "unlocked_skills": unlocked_skills, "message_timer": message_timer,
                "controls": controls, "controller_available": controller.available,
                "preview": preview_surface, "show_camera": show_camera,
                "sens_value": SENSITIVITY_LEVELS[sensitivity],
            })
            if message_timer > 0:
                message_timer -= 1

            if player.health <= 0:
                if player.death_animation_done():
                    state = "gameover"
            elif level.finished:
                unlocked_stage = max(unlocked_stage, min(3, selected_stage + 1))
                if selected_stage >= 1 and 5 not in unlocked_skills:
                    unlocked_skills.append(5)
                if selected_stage >= 2 and 6 not in unlocked_skills:
                    unlocked_skills.append(6)
                unlocked_skills = sorted(set(unlocked_skills))
                persist()
                win_menu.labels[0] = next_label()
                state = "win"

        elif state == "pause":
            if frozen is not None:
                screen.blit(frozen, (0, 0))
            ui.dim(screen, 160)
            ui.draw_menu_panel(screen, "TẠM DỪNG", pause_menu)

        elif state == "gameover":
            screen.fill((25, 12, 22))
            ui.draw_text(screen, "BẠN ĐÃ BỊ ĐÁNH BẠI", mid, 96, 56, RED, "center")
            ui.draw_divider(screen, 134, 420)
            ui.draw_text(screen, f"MÀN {selected_stage}: {STAGE_NAMES[selected_stage]}", mid, 170, 26, WHITE, "center")
            ui.draw_text(screen, f"ĐIỂM: {player.score}", mid, 208, 30, ui.GOLD, "center")
            over_menu.draw(screen)

        elif state == "win":
            screen.fill((16, 30, 32))
            ui.draw_text(screen, "CHIẾN THẮNG!", mid, 86, 64, ui.GOLD, "center")
            ui.draw_divider(screen, 128, 420)
            ui.draw_text(screen, f"HOÀN THÀNH: {STAGE_NAMES[selected_stage]}", mid, 160, 28, WHITE, "center")
            reward = {1: "ĐÃ MỞ KHÓA: PHÂN THÂN", 2: "ĐÃ MỞ KHÓA: HỎA CẦU"}.get(selected_stage, "GIA TỘC ĐÃ ĐƯỢC BÁO THÙ")
            ui.draw_text(screen, reward, mid, 198, 24, (120, 220, 170), "center")
            ui.draw_text(screen, f"ĐIỂM: {player.score}", mid, 232, 28, ui.GOLD, "center")
            win_menu.draw(screen)

        # ---- anh webcam thu nho (cap nhat 1 lan / 3 khung hinh)
        preview_counter += 1
        if preview_counter >= 3:
            preview_counter = 0
            if camera_frame is not None and show_camera:
                try:
                    small = cv2.resize(camera_frame, (ui.w_cam, ui.h_cam), interpolation=cv2.INTER_AREA)
                    small = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
                    preview_surface = pygame.image.frombuffer(small.tobytes(), (ui.w_cam, ui.h_cam), "RGB")
                except (cv2.error, pygame.error, ValueError) as error:
                    print("Loi cap nhat webcam preview:", error)

        pygame.display.flip()

    controller.close()
    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
