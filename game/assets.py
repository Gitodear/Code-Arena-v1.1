import os
import sys
import pygame

if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    BASE_DIR = sys._MEIPASS
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPRITE_DIR = os.path.join(BASE_DIR, "assets", "sprites")

CROP_NAMES = [
    "garlic", "scallion", "onion", "cabbage", "cucumber",
    "tomato", "potato", "corn", "chili", "eggplant",
]

FARMER_POSES = ["up", "down", "left", "right", "down_step"]


class AssetStore:
    """Loads and caches crisp scaled versions of the user's pixel-art sprites."""

    def __init__(self):
        self._raw_crops = {}
        self._raw_farmer = {}
        self._scaled_cache = {}
        self._loaded = False

    def load(self):
        if self._loaded:
            return
        for name in CROP_NAMES:
            path = os.path.join(SPRITE_DIR, "crops", f"{name}.png")
            if os.path.exists(path):
                self._raw_crops[name] = pygame.image.load(path).convert_alpha()
        for pose in FARMER_POSES:
            path = os.path.join(SPRITE_DIR, "farmer", f"{pose}.png")
            if os.path.exists(path):
                self._raw_farmer[pose] = pygame.image.load(path).convert_alpha()
        self._loaded = True

    def get_crop(self, name, target_height):
        self.load()
        target_height = max(12, int(target_height))
        key = ("crop", name, target_height)
        surf = self._scaled_cache.get(key)
        if surf is not None:
            return surf
        raw = self._raw_crops.get(name)
        if raw is None:
            return None
        rw, rh = raw.get_size()
        w = max(10, int(round(rw * target_height / rh)))
        surf = pygame.transform.smoothscale(raw, (w, target_height))
        self._scaled_cache[key] = surf
        return surf

    def get_farmer(self, pose, target_height):
        self.load()
        target_height = max(18, int(target_height))
        key = ("farmer", pose, target_height)
        surf = self._scaled_cache.get(key)
        if surf is not None:
            return surf
        raw = self._raw_farmer.get(pose) or self._raw_farmer.get("down")
        if raw is None:
            return None
        rw, rh = raw.get_size()
        w = max(12, int(round(rw * target_height / rh)))
        surf = pygame.transform.smoothscale(raw, (w, target_height))
        self._scaled_cache[key] = surf
        return surf


assets = AssetStore()
