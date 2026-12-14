import threading


class StopExecution(Exception):
    """Raised inside the script thread to unwind it cleanly when stopped."""
    pass


class GameAPI:
    """
    Bridge between the player's script thread and the game's main thread.

    Every mutating action (move, harvest, plant, water, batch tools) is queued
    and applied on the main loop at the current unlocked tick rate so the player
    watches their bot work smoothly in real time.
    """

    WAIT_SLICE = 0.03

    def __init__(self, world, player):
        self.world = world
        self.player = player
        self._lock = threading.Lock()
        self._pending = None          # (action_fn, done_event, result_box)
        self._stop_requested = False

    # ---- lifecycle ----
    def request_stop(self):
        with self._lock:
            self._stop_requested = True
            self._discard_pending()

    def clear_stop(self):
        with self._lock:
            self._stop_requested = False
            self._discard_pending()

    @property
    def stop_requested(self):
        return self._stop_requested

    def _discard_pending(self):
        if self._pending:
            self._pending[1].set()
            self._pending = None

    def process_pending(self):
        """Call once per game tick from the MAIN thread. Returns True if an action ran."""
        with self._lock:
            pending, self._pending = self._pending, None
        if not pending:
            return False
        action, done, box = pending
        try:
            box["result"] = action()
        except Exception as e:
            box["error"] = e
        done.set()
        return True

    def _do_action(self, action_fn):
        if self._stop_requested:
            raise StopExecution()
        done, box = threading.Event(), {}
        with self._lock:
            self._pending = (action_fn, done, box)
        while not done.wait(self.WAIT_SLICE):
            if self._stop_requested:
                raise StopExecution()
        if self._stop_requested:
            raise StopExecution()
        if "error" in box:
            raise box["error"]
        return box.get("result")

    def _check_stop(self):
        if self._stop_requested:
            raise StopExecution()

    def _require(self, ability, label):
        self._check_stop()
        if not self.world.progression.has_ability(ability):
            raise PermissionError(f"Locked! Buy '{label}' in the Upgrades tab to use this command.")

    # ---- core commands ----
    def move(self, dx, dy):
        for name, v in (("dx", dx), ("dy", dy)):
            if isinstance(v, bool) or not isinstance(v, int) or v not in (-1, 0, 1):
                raise ValueError(f"move(): {name} must be -1, 0 or 1 (got {v!r})")
        return self._do_action(lambda: self.player.move(dx, dy, self.world))

    def harvest(self):
        def _act():
            ok = self.world.harvest_at(self.player.x, self.player.y)
            if ok:
                self.player.trigger_action("harvest", 0.24)
            return ok
        return self._do_action(_act)

    def plant(self, crop=None):
        def _act():
            ok = self.world.plant_at(self.player.x, self.player.y, crop)
            if ok:
                self.player.trigger_action("plant", 0.18)
            return ok
        return self._do_action(_act)

    def till(self):
        def _act():
            ok = self.world.till_at(self.player.x, self.player.y)
            if ok:
                self.player.trigger_action("till", 0.18)
            return ok
        return self._do_action(_act)

    def get_pos(self):
        self._check_stop()
        return self.player.x, self.player.y

    def can_harvest(self):
        self._check_stop()
        return self.world.is_ripe(self.player.x, self.player.y)

    def can_plant(self):
        self._check_stop()
        t = self.world.tile_at(self.player.x, self.player.y)
        return bool(t and t.crop is None and not t.weed)

    def has_weed(self):
        self._check_stop()
        return self.world.has_weed(self.player.x, self.player.y)

    def clear(self):
        def _act():
            ok = self.world.clear_at(self.player.x, self.player.y)
            if ok:
                self.player.trigger_action("harvest", 0.20)
            return ok
        return self._do_action(_act)

    def get_order(self):
        self._check_stop()
        return self.world.progression.get_order_snapshot()

    def get_world_size(self):
        self._check_stop()
        return self.world.size

    def crops_left(self):
        self._check_stop()
        return self.world.count_crops()

    def ripe_count(self):
        self._check_stop()
        return self.world.count_ripe()

    def get_gold(self):
        self._check_stop()
        return self.world.progression.gold

    def get_gpm(self):
        self._check_stop()
        return self.world.progression.get_gpm()

    def get_drone_count(self):
        self._check_stop()
        return self.world.progression.drone_count

    def get_price(self, crop):
        self._check_stop()
        return self.world.progression.get_price(crop)

    def get_hot_crop(self):
        self._check_stop()
        return self.world.progression.hot_crop

    def get_weather(self):
        self._check_stop()
        return self.world.weather

    def get_server_task(self):
        self._check_stop()
        return dict(self.world.progression.server_task)

    def find_golden(self):
        self._check_stop()
        return self.world.find_golden()

    def find_crow(self):
        self._check_stop()
        return (self.world.crow.x, self.world.crow.y) if self.world.crow else None

    def shoo(self):
        def _act():
            ok = self.world.shoo_crow()
            if ok:
                self.player.trigger_action("harvest", 0.22)
            return ok
        return self._do_action(_act)

    def get_unlocked_crops(self):
        self._check_stop()
        return list(self.world.progression.unlocked_crops)

    def get_best_crop(self):
        self._check_stop()
        return self.world.progression.best_crop()

    def get_inventory(self):
        self._check_stop()
        return dict(self.world.progression.inventory)

    def can_buy(self, upgrade_id):
        self._check_stop()
        return self.world.progression.can_buy(upgrade_id)

    def buy_upgrade(self, upgrade_id):
        def _act():
            ok, _msg = self.world.progression.buy(upgrade_id, self.world)
            return ok
        return self._do_action(_act)

    # ---- unlockable: irrigation ----
    def water(self):
        self._require("irrigation", "Irrigation Logic")
        def _act():
            ok = self.world.water_at(self.player.x, self.player.y)
            if ok:
                self.player.trigger_action("water", 0.2)
            return ok
        return self._do_action(_act)

    # ---- unlockable: smart sensors ----
    def get_crop(self):
        self._require("smart_sense", "Smart Sensors")
        return self.world.crop_at(self.player.x, self.player.y)

    def get_growth(self):
        self._require("smart_sense", "Smart Sensors")
        t = self.world.tile_at(self.player.x, self.player.y)
        return round(t.growth, 3) if (t and t.crop) else 0.0

    def is_watered(self):
        self._require("smart_sense", "Smart Sensors")
        t = self.world.tile_at(self.player.x, self.player.y)
        return bool(t and t.water > 0.05)

    def get_fertility(self):
        self._require("smart_sense", "Smart Sensors")
        t = self.world.tile_at(self.player.x, self.player.y)
        return round(t.fertility, 2) if t else 1.0

    def get_last_crop(self):
        self._require("smart_sense", "Smart Sensors")
        t = self.world.tile_at(self.player.x, self.player.y)
        return t.last_crop if t else None

    def scan_farm(self):
        self._require("smart_sense", "Smart Sensors")
        out = []
        for (x, y), t in self.world.tiles.items():
            out.append({
                "x": x, "y": y,
                "crop": t.crop,
                "growth": round(t.growth, 2),
                "ripe": bool(t.crop and t.growth >= 1.0),
                "watered": t.water > 0.05,
                "fertility": round(t.fertility, 2),
                "last_crop": t.last_crop,
                "weed": t.weed,
            })
        return out

    # ---- unlockable: auto-navigation ----
    def move_to(self, tx, ty):
        self._require("auto_nav", "Auto-Pathfinding")
        if isinstance(tx, bool) or isinstance(ty, bool) or not isinstance(tx, int) or not isinstance(ty, int):
            raise ValueError("move_to(x, y): x and y must be integers")
        tx = max(0, min(self.world.size - 1, tx))
        ty = max(0, min(self.world.size - 1, ty))
        while True:
            self._check_stop()
            px, py = self.player.x, self.player.y
            if px == tx and py == ty:
                return True
            dx = 1 if tx > px else (-1 if tx < px else 0)
            dy = 1 if ty > py else (-1 if ty < py else 0)
            self._do_action(lambda dx=dx, dy=dy: self.player.move(dx, dy, self.world))

    def find_ready(self):
        self._require("auto_nav", "Auto-Pathfinding")
        px, py = self.player.x, self.player.y
        best = None
        best_d = 10**9
        for (x, y), t in self.world.tiles.items():
            if t.crop and t.growth >= 1.0:
                d = max(abs(x - px), abs(y - py))
                if d < best_d:
                    best_d = d
                    best = (x, y)
        return best

    def find_empty(self):
        self._require("auto_nav", "Auto-Pathfinding")
        px, py = self.player.x, self.player.y
        best = None
        best_d = 10**9
        for (x, y), t in self.world.tiles.items():
            if t.crop is None:
                d = max(abs(x - px), abs(y - py))
                if d < best_d:
                    best_d = d
                    best = (x, y)
        return best

    # ---- unlockable: 3x3 batch commands ----
    def harvest_area(self):
        self._require("area_tools", "3x3 Batch Commands")
        def _act():
            count = 0
            px, py = self.player.x, self.player.y
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if self.world.harvest_at(px + dx, py + dy):
                        count += 1
            if count:
                self.player.trigger_action("harvest", 0.25)
            return count
        return self._do_action(_act)

    def plant_area(self, crop=None):
        self._require("area_tools", "3x3 Batch Commands")
        def _act():
            count = 0
            px, py = self.player.x, self.player.y
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if self.world.plant_at(px + dx, py + dy, crop):
                        count += 1
            if count:
                self.player.trigger_action("plant", 0.2)
            return count
        return self._do_action(_act)

    def water_area(self):
        self._require("area_tools", "3x3 Batch Commands")
        def _act():
            count = 0
            px, py = self.player.x, self.player.y
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if self.world.water_at(px + dx, py + dy):
                        count += 1
            if count:
                self.player.trigger_action("water", 0.2)
            return count
        return self._do_action(_act)


class PlayerAPI:
    """Public `api` object exposed to player scripts."""

    __slots__ = ("_game",)

    def __init__(self, game_api):
        self._game = game_api

    # Core
    def move(self, dx, dy):
        return self._game.move(dx, dy)

    def harvest(self):
        return self._game.harvest()

    def plant(self, crop=None):
        return self._game.plant(crop)

    def till(self):
        return self._game.till()

    def can_harvest(self):
        return self._game.can_harvest()

    def can_plant(self):
        return self._game.can_plant()

    def is_empty(self):
        return self._game.can_plant()

    def has_weed(self):
        return self._game.has_weed()

    def clear(self):
        return self._game.clear()

    def get_order(self):
        return self._game.get_order()

    def get_pos(self):
        return self._game.get_pos()

    def get_world_size(self):
        return self._game.get_world_size()

    def crops_left(self):
        return self._game.crops_left()

    def ripe_count(self):
        return self._game.ripe_count()

    def get_gold(self):
        return self._game.get_gold()

    def get_gpm(self):
        return self._game.get_gpm()

    def get_drone_count(self):
        return self._game.get_drone_count()

    def get_price(self, crop):
        return self._game.get_price(crop)

    def get_hot_crop(self):
        return self._game.get_hot_crop()

    def get_weather(self):
        return self._game.get_weather()

    def get_server_task(self):
        return self._game.get_server_task()

    def find_golden(self):
        return self._game.find_golden()

    def find_crow(self):
        return self._game.find_crow()

    def shoo(self):
        return self._game.shoo()

    def get_unlocked_crops(self):
        return self._game.get_unlocked_crops()

    def get_best_crop(self):
        return self._game.get_best_crop()

    def get_inventory(self):
        return self._game.get_inventory()

    def can_buy(self, upgrade_id):
        return self._game.can_buy(upgrade_id)

    def buy_upgrade(self, upgrade_id):
        return self._game.buy_upgrade(upgrade_id)

    # Irrigation
    def water(self):
        return self._game.water()

    # Smart Sensors
    def get_crop(self):
        return self._game.get_crop()

    def get_growth(self):
        return self._game.get_growth()

    def is_watered(self):
        return self._game.is_watered()

    def get_fertility(self):
        return self._game.get_fertility()

    def get_last_crop(self):
        return self._game.get_last_crop()

    def scan_farm(self):
        return self._game.scan_farm()

    # Auto-Navigation
    def move_to(self, x, y):
        return self._game.move_to(x, y)

    def find_ready(self):
        return self._game.find_ready()

    def find_empty(self):
        return self._game.find_empty()

    # 3x3 Batch Tools
    def harvest_area(self):
        return self._game.harvest_area()

    def plant_area(self, crop=None):
        return self._game.plant_area(crop)

    def water_area(self):
        return self._game.water_area()
