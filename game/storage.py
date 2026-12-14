import json
import os
import sys

if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAVE_PATH = os.path.join(BASE_DIR, "save.json")


def save_game(progression, world, code_text, path=SAVE_PATH):
    data = {
        "version": 2,
        "code": code_text,
        "progression": progression.to_dict(),
        "world": world.to_dict(),
    }
    try:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, path)
        return True
    except Exception:
        return False


def load_game(progression, world, path=SAVE_PATH):
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if data.get("version") not in (2, 3, 4):
            return None
        progression.from_dict(data.get("progression", {}))
        world.from_dict(data.get("world", {}))
        return data.get("code")
    except Exception:
        return None


def delete_save(path=SAVE_PATH):
    try:
        if os.path.exists(path):
            os.remove(path)
        return True
    except Exception:
        return False
