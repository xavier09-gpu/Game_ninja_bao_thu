import json
import os

SAVE_FILE = "ninja_progress.json"
VALID_SKILLS = (3, 4, 5, 6)

DEFAULT_DATA = {
    "unlocked": 1,
    "player_name": "",
    "unlocked_skills": [3, 4],
    "show_camera": True,
    "sensitivity": 1,
    "music": 2,
    "sfx": 2
}


def _normalize_data(data):
    if not isinstance(data, dict):
        data = {}

    try:
        unlocked = max(1, min(3, int(data.get("unlocked", 1))))
    except (TypeError, ValueError):
        unlocked = 1

    name = str(data.get("player_name", "")).strip()[:16]
    saved_skills = data.get("unlocked_skills", [3, 4])
    if not isinstance(saved_skills, list):
        saved_skills = []

    skills = {3, 4}
    for skill in saved_skills:
        try:
            slot = int(skill)
        except (TypeError, ValueError):
            continue
        if slot in VALID_SKILLS:
            skills.add(slot)

    try:
        sensitivity = max(0, min(2, int(data.get("sensitivity", 1))))
    except (TypeError, ValueError):
        sensitivity = 1

    try:
        music = max(0, min(3, int(data.get("music", 2))))
    except (TypeError, ValueError):
        music = 2

    try:
        sfx = max(0, min(3, int(data.get("sfx", 2))))
    except (TypeError, ValueError):
        sfx = 2

    return {
        "unlocked": unlocked,
        "player_name": name,
        "unlocked_skills": sorted(skills),
        "show_camera": bool(data.get("show_camera", True)),
        "sensitivity": sensitivity,
        "music": music,
        "sfx": sfx
    }


def load_progress():
    if not os.path.exists(SAVE_FILE):
        return _normalize_data(DEFAULT_DATA)

    try:
        with open(SAVE_FILE, "r", encoding="utf-8") as file:
            return _normalize_data(json.load(file))
    except FileNotFoundError:
        return _normalize_data(DEFAULT_DATA)
    except (json.JSONDecodeError, OSError) as error:
        print("Khong the doc tien do:", error)
        return _normalize_data(DEFAULT_DATA)


def save_progress(data):
    try:
        with open(SAVE_FILE, "w", encoding="utf-8") as file:
            json.dump(_normalize_data(data), file, ensure_ascii=False, indent=2)
        return True
    except OSError as error:
        print("Khong the luu tien trinh:", error)
        return False


def unlock_skill(data, skill_slot):
    slot = int(skill_slot)
    if slot not in VALID_SKILLS:
        raise ValueError("Skill slot must be between 3 and 6.")

    normalized = _normalize_data(data)
    if slot not in normalized["unlocked_skills"]:
        normalized["unlocked_skills"].append(slot)
        normalized["unlocked_skills"].sort()
    data.update(normalized)
    return save_progress(data)


def unlock_stage(data, stage):
    normalized = _normalize_data(data)
    normalized["unlocked"] = max(
        normalized["unlocked"],
        max(1, min(3, int(stage)))
    )
    data.update(normalized)
    return save_progress(data)
