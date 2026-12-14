import random
import time
from collections import deque
from dataclasses import dataclass

from game.audio import sfx


@dataclass(frozen=True)
class CropSpec:
    id: str
    label: str
    tier: int
    grow_time: float
    value: int
    unlock_cost: int
    milestone_text: str
    accent: tuple
    trait: str
    trait_desc: str


CROP_CATALOG = {
    "garlic":   CropSpec("garlic",   "Garlic",   1, 3.0,   6,    0, "Starter seed",                         (230, 224, 206), "booster", "Boosts adjacent soil fertility"),
    "scallion": CropSpec("scallion", "Scallion", 1, 4.0,  10,   20, "Harvest 5 Garlic",                     (124, 196, 102), "row",     "1.5x growth next to same crop"),
    "onion":    CropSpec("onion",    "Onion",    2, 5.2,  16,   65, "Complete Order #1",                    (186, 86, 128),  "booster", "Boosts adjacent soil fertility"),
    "cabbage":  CropSpec("cabbage",  "Cabbage",  2, 6.2,  24,  110, "Expand Island to 5x5",                 (122, 194, 88),  "rich",    "Scales 1.6x with soil fertility"),
    "cucumber": CropSpec("cucumber", "Cucumber", 3, 7.2,  36,  190, "Unlock Irrigation + Water 10 tiles",   (64, 168, 92),   "thirsty", "3x growth & +30%g when watered"),
    "tomato":   CropSpec("tomato",   "Tomato",   3, 8.2,  50,  280, "Complete 3 Market Orders",             (220, 74, 58),   "thirsty", "3x growth & +30%g when watered"),
    "potato":   CropSpec("potato",   "Potato",   4, 9.0,  68,  440, "Island 6x6 + 40 total harvests",       (188, 146, 92),  "rich",    "Huge payout on fertile soil"),
    "corn":     CropSpec("corn",     "Corn",     4, 10.2, 95,  620, "Hit 350+ Gold/min live GPM",           (242, 198, 62),  "row",     "1.5x in rows, 1.8x in Heatwave"),
    "chili":    CropSpec("chili",    "Chili",    5, 11.0, 130, 920, "6 Orders + Survive 1 Heatwave",        (232, 54, 48),   "thirsty", "1.8x watered Heatwave bonus!"),
    "eggplant": CropSpec("eggplant", "Eggplant", 5, 12.5, 185, 1450,"Island 8x8 + Silver Sprint Medal",      (142, 78, 182),  "rich",    "Royal jackpot on fertile soil!"),
}

CROP_ORDER = list(CROP_CATALOG.keys())

FARM_SIZES = [4, 5, 6, 7, 8, 10, 12]
FARM_EXPAND_COSTS = [60, 180, 420, 850, 1800, 3800]

SPEED_TIERS = [6, 10, 16, 24, 36, 55]
SPEED_COSTS = [35, 95, 220, 480, 950]

TECH_BRANCHES = [
    ("Land & Automation", "land", ["expand", "scarecrow", "drone_1", "drone_2"]),
    ("Botanical Mastery", "seeds", ["compost", "golden_luck"]),
    ("Algorithmic Power", "code", ["speed", "smart_sense", "irrigation", "auto_nav", "area_tools"]),
]

UPGRADE_ORDER = [uid for _, _, items in TECH_BRANCHES for uid in items]

BIOMES = [
    ("meadow",   "Alpine Meadow",  "Starter biome",             0),
    ("autumn",   "Autumn Valley",  "Unlock at 6x6 or 3 Orders", 1),
    ("twilight", "Twilight Lake",  "Unlock at 8x8 or 6 Orders", 2),
]

MISSIONS = [
    ("m_harvest5",  "Open the Shop",       "Run your bot & harvest 5 crops",     25),
    ("m_seed2",     "Unlock Scallion",     "Buy Scallion in the Seed Market",    35),
    ("m_order1",    "Contract Coder",      "Complete Market Order #1",           50),
    ("m_speed1",    "Overclock",           "Upgrade Code Clock speed once",      55),
    ("m_expand1",   "Lakeside Barn",       "Expand Island to 5x5",               75),
    ("m_water",     "Smart Irrigation",    "Unlock Irrigation & water 10 tiles", 110),
    ("m_drone",     "Automation Fleet",    "Deploy Helper Drone Mk.I",           160),
    ("m_gpm",       "Optimization Pro",    "Hit 400+ Gold/min live rate",        260),
]

SPRINT_MEDALS = [
    (4000, "PLATINUM", (180, 232, 255)),
    (1800, "GOLD",     (255, 214, 86)),
    (750,  "SILVER",   (208, 218, 230)),
    (250,  "BRONZE",   (216, 146, 92)),
]


def medal_for_score(score):
    for thresh, name, col in SPRINT_MEDALS:
        if score >= thresh:
            return name, col
    return "NONE", (130, 138, 152)


class Progression:
    """Tracks gold, 10-veggie milestones, live market, 3-branch tech tree, server tasks, missions, GPM, and medals."""

    MARKET_CYCLE = 40.0

    def __init__(self, seed=None):
        self._rng = random.Random(seed)
        self.reset()

    def reset(self):
        self.gold = 0
        self.total_gold = 0
        self.total_harvested = 0
        self.total_watered = 0
        self.orders_completed = 0
        self.heatwaves_survived = 0
        self.shop_unlocked = False
        self.seen_demo = False
        self.inventory = {cid: 0 for cid in CROP_ORDER}
        self.farm_level = 0
        self.speed_level = 0
        self.unlocked = set()
        self.unlocked_crops = ["garlic"]
        self.completed_missions = set()
        self.best_gpm = 0
        self.best_sprint = 0
        self.biome = "meadow"
        self.active_order = self._generate_order(1)
        self.server_task = self._generate_server_task(1)
        self._gold_events = deque()
        self._sprint_active = False
        self._sprint_left = 0.0
        self._sprint_gold = 0
        self.hot_crop = "garlic"
        self.market_mults = {cid: 1.0 for cid in CROP_ORDER}
        self.market_timer = self.MARKET_CYCLE
        self.festival_timer = 0.0
        self.overclock_elixir = 0.0
        self._roll_market()

    @property
    def farm_size(self):
        return FARM_SIZES[self.farm_level]

    @property
    def tick_rate(self):
        base = SPEED_TIERS[self.speed_level]
        return base * 2 if self.overclock_elixir > 0 else base

    @property
    def drone_count(self):
        return (1 if "drone_1" in self.unlocked else 0) + (1 if "drone_2" in self.unlocked else 0)

    def has_ability(self, ability):
        return ability in self.unlocked

    # ---- Individual 10-Vegetable Milestones & Unlocks ----
    def seed_milestone_status(self, crop_id):
        """Returns (met: bool, progress_str: str) for unlocking a specific vegetable."""
        if crop_id == "garlic":
            return True, "Starter"
        if crop_id == "scallion":
            c = self.inventory.get("garlic", 0)
            return c >= 5, f"Garlic {min(c, 5)}/5"
        if crop_id == "onion":
            return self.orders_completed >= 1, f"Orders {min(self.orders_completed, 1)}/1"
        if crop_id == "cabbage":
            return self.farm_size >= 5, f"Island {self.farm_size}x{self.farm_size} (need 5x5)"
        if crop_id == "cucumber":
            ok = self.has_ability("irrigation") and self.total_watered >= 10
            return ok, f"Watered {min(self.total_watered, 10)}/10"
        if crop_id == "tomato":
            return self.orders_completed >= 3, f"Orders {min(self.orders_completed, 3)}/3"
        if crop_id == "potato":
            ok = self.farm_size >= 6 and self.total_harvested >= 40
            return ok, f"6x6 & {min(self.total_harvested, 40)}/40 harvests"
        if crop_id == "corn":
            ok = self.best_gpm >= 350
            return ok, f"Best GPM {min(self.best_gpm, 350)}/350"
        if crop_id == "chili":
            ok = self.orders_completed >= 6 and self.heatwaves_survived >= 1
            return ok, f"Orders {min(self.orders_completed, 6)}/6, Heatwave {min(self.heatwaves_survived, 1)}/1"
        if crop_id == "eggplant":
            ok = self.farm_size >= 8 and self.best_sprint >= 750
            return ok, f"8x8 & Silver Sprint ({self.best_sprint}/750g)"
        return False, "Locked"

    def can_buy_seed(self, crop_id):
        if crop_id not in CROP_CATALOG or crop_id in self.unlocked_crops:
            return False
        met, _ = self.seed_milestone_status(crop_id)
        return met and self.gold >= CROP_CATALOG[crop_id].unlock_cost

    def buy_seed(self, crop_id):
        if crop_id not in CROP_CATALOG:
            return False, f"Unknown seed '{crop_id}'"
        if crop_id in self.unlocked_crops:
            return False, f"{CROP_CATALOG[crop_id].label} already unlocked."
        met, prog_txt = self.seed_milestone_status(crop_id)
        if not met:
            return False, f"Milestone not met: {prog_txt}"
        cost = CROP_CATALOG[crop_id].unlock_cost
        if self.gold < cost:
            return False, f"Need {cost}g (have {self.gold}g)."
        self.gold -= cost
        self.unlocked_crops.append(crop_id)
        sfx.play("upgrade")
        return True, f"Unlocked {CROP_CATALOG[crop_id].label} seeds!"

    def biome_unlocked(self, biome_id):
        if biome_id == "meadow":
            return True
        if biome_id == "autumn":
            return self.farm_size >= 6 or self.orders_completed >= 3
        if biome_id == "twilight":
            return self.farm_size >= 8 or self.orders_completed >= 6
        return False

    # ---- Live Market Economy ----
    def _roll_market(self):
        pool = list(self.unlocked_crops)
        choices = [c for c in pool if c != self.hot_crop] or pool
        self.hot_crop = self._rng.choice(choices)
        for cid in CROP_ORDER:
            if cid == self.hot_crop:
                self.market_mults[cid] = 2.2
            else:
                self.market_mults[cid] = round(self._rng.uniform(0.85, 1.25), 2)
        self.market_timer = self.MARKET_CYCLE

    def update_market(self, dt):
        if self.festival_timer > 0:
            self.festival_timer = max(0.0, self.festival_timer - dt)
        if self.overclock_elixir > 0:
            self.overclock_elixir = max(0.0, self.overclock_elixir - dt)
        self.market_timer -= dt
        if self.market_timer <= 0:
            self._roll_market()
            return self.hot_crop
        return None

    def get_price(self, crop_id):
        if crop_id not in CROP_CATALOG:
            raise ValueError(f"Unknown crop '{crop_id}'")
        base = CROP_CATALOG[crop_id].value
        mult = self.market_mults.get(crop_id, 1.0)
        return max(1, int(round(base * mult)))

    def best_crop(self):
        return max(self.unlocked_crops, key=lambda c: self.get_price(c))

    # ---- Shared Server Task (Co-op Goal) ----
    def _generate_server_task(self, num):
        crop = self._rng.choice(self.unlocked_crops)
        target = max(18, min(140, 14 + self.farm_size * 4 + num * 6))
        return {
            "id": num,
            "crop": crop,
            "progress": 0,
            "target": target,
            "reward_gold": max(60, target * CROP_CATALOG[crop].value // 2),
        }

    def contribute_server_task(self, crop_id, amount=1):
        """Returns (task_id, bonus_gold) if the Server Task completes, else None."""
        if crop_id != self.server_task["crop"]:
            return None
        self.server_task["progress"] += amount
        if self.server_task["progress"] >= self.server_task["target"]:
            tid = self.server_task["id"]
            bonus = self.server_task["reward_gold"]
            self.gold += bonus
            self.total_gold += bonus
            self._record_gold_gain(bonus)
            self.festival_timer = 30.0
            self.server_task = self._generate_server_task(tid + 1)
            sfx.play("order")
            return (tid, bonus)
        return None

    # ---- GPM & Sprint ----
    def _record_gold_gain(self, amount):
        now = time.monotonic()
        self._gold_events.append((now, amount))
        if self._sprint_active:
            self._sprint_gold += amount
        gpm = self.get_gpm()
        if gpm > self.best_gpm:
            self.best_gpm = gpm

    def get_gpm(self):
        now = time.monotonic()
        window = 30.0
        while self._gold_events and (now - self._gold_events[0][0]) > window:
            self._gold_events.popleft()
        if not self._gold_events:
            return 0
        total = sum(a for _, a in self._gold_events)
        elapsed = max(6.0, min(window, now - self._gold_events[0][0] + 1.0))
        return int(round(total * (60.0 / elapsed)))

    def start_sprint(self, duration=60.0):
        self._sprint_active = True
        self._sprint_left = duration
        self._sprint_gold = 0

    def update_sprint(self, dt):
        if not self._sprint_active:
            return None
        self._sprint_left = max(0.0, self._sprint_left - dt)
        if self._sprint_left <= 0.0:
            self._sprint_active = False
            score = self._sprint_gold
            is_record = score > self.best_sprint
            if is_record:
                self.best_sprint = score
            medal, _ = medal_for_score(score)
            sfx.play("order" if medal != "NONE" else "upgrade")
            return (score, medal, is_record)
        return None

    # ---- Guided Missions ----
    def current_mission(self):
        for mid, title, desc, reward in MISSIONS:
            if mid not in self.completed_missions:
                return {"id": mid, "title": title, "desc": desc, "reward": reward}
        return None

    def check_missions(self):
        checks = {
            "m_harvest5": self.total_harvested >= 5,
            "m_seed2":    "scallion" in self.unlocked_crops,
            "m_order1":   self.orders_completed >= 1,
            "m_speed1":   self.speed_level >= 1,
            "m_expand1":  self.farm_level >= 1,
            "m_water":    "irrigation" in self.unlocked and self.total_watered >= 10,
            "m_drone":    self.drone_count >= 1,
            "m_gpm":      self.get_gpm() >= 400,
        }
        newly_done = []
        for mid, title, _desc, reward in MISSIONS:
            if mid not in self.completed_missions and checks.get(mid, False):
                self.completed_missions.add(mid)
                if mid == "m_harvest5":
                    self.shop_unlocked = True
                self.gold += reward
                self.total_gold += reward
                sfx.play("order")
                newly_done.append((title, reward))
        if self.total_harvested >= 5 or self.gold >= 25:
            self.shop_unlocked = True
        return newly_done

    # ---- Market Orders ----
    def _generate_order(self, order_num):
        pool = list(self.unlocked_crops)
        if len(pool) >= 2:
            chosen = [pool[-1], self._rng.choice(pool[:-1])]
        else:
            chosen = pool[:1]

        scale = max(1, int(self.farm_size * 0.8 + order_num * 0.45))
        reqs = {}
        est_value = 0
        for idx, cid in enumerate(chosen):
            qty = max(3, min(28, scale + (2 if idx == 1 else 0)))
            reqs[cid] = qty
            est_value += qty * CROP_CATALOG[cid].value

        reward = max(35, int(round(est_value * 0.65 / 5.0) * 5))
        return {
            "id": order_num,
            "requirements": reqs,
            "progress": {cid: 0 for cid in reqs},
            "reward": reward,
        }

    def get_order_snapshot(self):
        return {
            "id": self.active_order["id"],
            "requirements": dict(self.active_order["requirements"]),
            "progress": dict(self.active_order["progress"]),
            "reward": self.active_order["reward"],
        }

    def record_harvest(self, crop_id, payout_override=None):
        earned = self.get_price(crop_id) if payout_override is None else int(payout_override)
        self.gold += earned
        self.total_gold += earned
        self.total_harvested += 1
        self.inventory[crop_id] = self.inventory.get(crop_id, 0) + 1
        self._record_gold_gain(earned)

        order_completed = None
        if crop_id in self.active_order["requirements"]:
            req = self.active_order["requirements"][crop_id]
            cur = self.active_order["progress"].get(crop_id, 0)
            if cur < req:
                self.active_order["progress"][crop_id] = cur + 1
            if all(self.active_order["progress"][c] >= r for c, r in self.active_order["requirements"].items()):
                mult = 2 if self.festival_timer > 0 else 1
                bonus = self.active_order["reward"] * mult
                completed_id = self.active_order["id"]
                self.gold += bonus
                self.total_gold += bonus
                self._record_gold_gain(bonus)
                self.orders_completed += 1
                self.active_order = self._generate_order(completed_id + 1)
                order_completed = (completed_id, bonus)
                sfx.play("order")

        server_done = self.contribute_server_task(crop_id, 1)
        return earned, order_completed, server_done

    # ---- Tech Tree Upgrades ----
    def get_upgrade_info(self, key):
        if key == "expand":
            maxed = self.farm_level >= len(FARM_SIZES) - 1
            nxt = FARM_SIZES[self.farm_level + 1] if not maxed else self.farm_size
            cost = FARM_EXPAND_COSTS[self.farm_level] if not maxed else 0
            return {
                "id": "expand",
                "title": f"Expand Island ({self.farm_size}x{self.farm_size}->{nxt}x{nxt})" if not maxed else f"Island Maxed ({self.farm_size}x{self.farm_size})",
                "desc": "Grow lakeside island & unlock Barn / Windmill.",
                "cost": cost,
                "maxed": maxed,
                "category": "land",
            }
        if key == "speed":
            maxed = self.speed_level >= len(SPEED_TIERS) - 1
            nxt = SPEED_TIERS[self.speed_level + 1] if not maxed else self.tick_rate
            cost = SPEED_COSTS[self.speed_level] if not maxed else 0
            return {
                "id": "speed",
                "title": f"Code Clock ({SPEED_TIERS[self.speed_level]}->{nxt} ops/s)" if not maxed else f"Code Clock Max ({SPEED_TIERS[self.speed_level]} ops/s)",
                "desc": "Execute bot commands faster.",
                "cost": cost,
                "maxed": maxed,
                "category": "code",
            }

        static_defs = {
            "scarecrow":   ("Scarecrow Sentinel", "Keeps cheeky Crows off your ripe crops!", 110, "land"),
            "drone_1":     ("Helper Drone Mk.I",  "Autonomous drone that harvests, plants & waters!", 240, "land"),
            "drone_2":     ("Helper Drone Mk.II", "Deploys a 2nd fast hover-drone for big islands!", 680, "land"),
            "compost":     ("Rich Compost",       "Soil recovers fertility 2x faster & +15% yield!", 125, "seeds"),
            "golden_luck": ("Golden Seed Luck",   "2.5x higher chance for 5x Jackpot Golden Crops!", 290, "seeds"),
            "smart_sense": ("Smart Sensors",      "get_crop(), get_growth(), get_fertility(), scan_farm().", 55, "code"),
            "irrigation":  ("Irrigation Logic",   "api.water() — 2.5x-3x growth + Thirsty bonus!", 90, "code"),
            "auto_nav":    ("Auto-Pathfinding",   "move_to(x, y), find_ready(), find_empty().", 160, "code"),
            "area_tools":  ("3x3 Batch Commands", "harvest_area(), plant_area(), water_area()!", 340, "code"),
        }
        title, desc, cost, cat = static_defs[key]
        return {
            "id": key,
            "title": title,
            "desc": desc,
            "cost": cost,
            "maxed": key in self.unlocked,
            "category": cat,
        }

    def list_upgrades(self):
        return [self.get_upgrade_info(k) for k in UPGRADE_ORDER]

    def can_buy(self, key):
        if key in CROP_CATALOG:
            return self.can_buy_seed(key)
        if key not in UPGRADE_ORDER:
            return False
        info = self.get_upgrade_info(key)
        return (not info["maxed"]) and self.gold >= info["cost"]

    def buy(self, key, world=None):
        if key in CROP_CATALOG:
            return self.buy_seed(key)
        if key not in UPGRADE_ORDER:
            return False, f"Unknown upgrade '{key}'"
        info = self.get_upgrade_info(key)
        if info["maxed"]:
            return False, f"'{key}' is already maxed."
        if self.gold < info["cost"]:
            return False, f"Need {info['cost']}g (have {self.gold}g)."

        self.gold -= info["cost"]
        sfx.play("upgrade")

        if key == "expand":
            self.farm_level += 1
            if world is not None:
                world.expand(self.farm_size)
            return True, f"Island expanded to {self.farm_size}x{self.farm_size}!"

        if key == "speed":
            self.speed_level += 1
            return True, f"Code speed upgraded to {SPEED_TIERS[self.speed_level]} ops/s!"

        self.unlocked.add(key)
        if key in ("drone_1", "drone_2") and world is not None:
            world.sync_drones()
        return True, f"Unlocked: {info['title']}!"

    def to_dict(self):
        return {
            "gold": self.gold,
            "total_gold": self.total_gold,
            "total_harvested": self.total_harvested,
            "total_watered": self.total_watered,
            "orders_completed": self.orders_completed,
            "heatwaves_survived": self.heatwaves_survived,
            "shop_unlocked": self.shop_unlocked,
            "seen_demo": self.seen_demo,
            "inventory": dict(self.inventory),
            "farm_level": self.farm_level,
            "speed_level": self.speed_level,
            "unlocked": sorted(self.unlocked),
            "unlocked_crops": list(self.unlocked_crops),
            "completed_missions": sorted(self.completed_missions),
            "best_gpm": self.best_gpm,
            "best_sprint": self.best_sprint,
            "biome": self.biome,
            "active_order": self.get_order_snapshot(),
            "server_task": dict(self.server_task),
        }

    def from_dict(self, data):
        self.gold = int(data.get("gold", 0))
        self.total_gold = int(data.get("total_gold", 0))
        self.total_harvested = int(data.get("total_harvested", 0))
        self.total_watered = int(data.get("total_watered", 0))
        self.orders_completed = int(data.get("orders_completed", 0))
        self.heatwaves_survived = int(data.get("heatwaves_survived", 0))
        self.shop_unlocked = bool(data.get("shop_unlocked", self.total_harvested >= 5))
        self.seen_demo = bool(data.get("seen_demo", True))
        inv = data.get("inventory", {})
        self.inventory = {cid: int(inv.get(cid, 0)) for cid in CROP_ORDER}
        self.farm_level = max(0, min(len(FARM_SIZES) - 1, int(data.get("farm_level", 0))))
        self.speed_level = max(0, min(len(SPEED_TIERS) - 1, int(data.get("speed_level", 0))))
        self.unlocked = set(data.get("unlocked", []))
        crops = [c for c in data.get("unlocked_crops", ["garlic"]) if c in CROP_CATALOG]
        self.unlocked_crops = crops or ["garlic"]
        self.completed_missions = set(data.get("completed_missions", []))
        self.best_gpm = int(data.get("best_gpm", 0))
        self.best_sprint = int(data.get("best_sprint", 0))
        b = data.get("biome", "meadow")
        self.biome = b if self.biome_unlocked(b) else "meadow"
        order = data.get("active_order")
        if isinstance(order, dict) and "requirements" in order and "progress" in order:
            self.active_order = {
                "id": int(order.get("id", 1)),
                "requirements": dict(order["requirements"]),
                "progress": dict(order["progress"]),
                "reward": int(order.get("reward", 50)),
            }
        else:
            self.active_order = self._generate_order(self.orders_completed + 1)
        st = data.get("server_task")
        if isinstance(st, dict) and "crop" in st and st["crop"] in CROP_CATALOG:
            self.server_task = dict(st)
        else:
            self.server_task = self._generate_server_task(1)
        self._roll_market()
