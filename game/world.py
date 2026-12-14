import random
from dataclasses import dataclass

from game.audio import sfx
from game.progression import CROP_CATALOG, Progression


@dataclass
class Tile:
    tilled: bool = True
    water: float = 0.0          # 0.0..1.0
    crop: str = None            # crop_id or None
    growth: float = 0.0         # 0.0..1.0 (ripe when >= 1.0)
    fertility: float = 1.0      # 0.5..1.5
    last_crop: str = None
    weed: bool = False
    golden: bool = False        # 5x Jackpot crop!
    golden_timer: float = 0.0


@dataclass
class Particle:
    gx: float
    gy: float
    z: float
    vx: float
    vy: float
    vz: float
    color: tuple
    size: float
    life: float
    max_life: float


@dataclass
class FloatingText:
    gx: float
    gy: float
    z: float
    text: str
    color: tuple
    life: float
    max_life: float


@dataclass
class TileRipple:
    gx: int
    gy: int
    color: tuple
    life: float
    max_life: float


@dataclass
class FlyingCoin:
    gx: float
    gy: float
    progress: float = 0.0   # 0.0 (tile) -> 1.0 (HUD gold counter)
    duration: float = 0.55


@dataclass
class HelperDrone:
    id: int
    x: float
    y: float
    tx: int
    ty: int
    speed: float = 2.6
    cooldown: float = 0.0
    beam_timer: float = 0.0
    beam_color: tuple = (110, 224, 255)


@dataclass
class CrowRaid:
    x: int
    y: int
    timer: float = 11.0     # steals crop if timer hits 0
    hop_phase: float = 0.0


class World:
    """Living 3D isometric farmland with weather, 5x golden crops, crow raids, drones, and juicy FX."""

    WATER_DURATION = 18.0
    WATER_GROWTH_MULT = 2.5

    def __init__(self, progression=None, seed=None):
        self.progression = progression if progression is not None else Progression()
        self.rng = random.Random(seed)
        self.size = self.progression.farm_size
        self.tiles = {}
        self.particles = []
        self.popups = []
        self.ripples = []
        self.flying_coins = []
        self.drones = []
        self.crow = None
        self.weather = "sunny"       # "sunny", "rain", "dusk", "heatwave", "storm"
        self.weather_timer = 32.0
        self.lightning_flash = 0.0
        self.merchant_timer = 0.0
        self._merchant_cd = 48.0
        self._neighbor_timer = 4.5
        self.time = 0.0
        self.expand_flash = 0.0
        self.shake = 0.0
        self._weed_timer = 11.0
        self._golden_timer = 14.0
        self._crow_timer = 22.0
        self.event_banner = ""       # short toast banner text
        self.event_banner_timer = 0.0
        self.reset_tiles()
        self.sync_drones()

    def announce(self, text, duration=3.5):
        self.event_banner = text
        self.event_banner_timer = duration

    def sync_drones(self):
        target = self.progression.drone_count
        while len(self.drones) < target:
            idx = len(self.drones)
            sx = float(self.size - 1) if idx == 0 else 0.0
            sy = 0.0 if idx == 0 else float(self.size - 1)
            self.drones.append(HelperDrone(
                id=idx + 1, x=sx, y=sy, tx=int(sx), ty=int(sy),
                speed=2.6 + idx * 0.7,
                beam_color=(102, 224, 255) if idx == 0 else (255, 206, 98),
            ))
        if len(self.drones) > target:
            self.drones = self.drones[:target]

    def reset_tiles(self):
        self.size = self.progression.farm_size
        self.tiles = {}
        unlocked = self.progression.unlocked_crops
        for y in range(self.size):
            for x in range(self.size):
                roll = self.rng.random()
                if roll < 0.58:
                    crop = self.rng.choice(unlocked)
                    growth = 1.0 if self.rng.random() < 0.7 else self.rng.uniform(0.35, 0.85)
                    self.tiles[(x, y)] = Tile(tilled=True, crop=crop, growth=growth, fertility=1.0)
                else:
                    self.tiles[(x, y)] = Tile(tilled=True, crop=None, growth=0.0, fertility=1.0)
        self.particles.clear()
        self.popups.clear()
        self.ripples.clear()
        self.flying_coins.clear()
        self.crow = None
        self.sync_drones()

    def expand(self, new_size):
        if new_size <= self.size:
            return
        self.size = new_size
        unlocked = self.progression.unlocked_crops
        for y in range(new_size):
            for x in range(new_size):
                if (x, y) not in self.tiles:
                    if self.rng.random() < 0.35:
                        crop = self.rng.choice(unlocked)
                        self.tiles[(x, y)] = Tile(tilled=True, crop=crop, growth=self.rng.uniform(0.45, 0.95), fertility=1.15)
                    else:
                        self.tiles[(x, y)] = Tile(tilled=True, crop=None, growth=0.0, fertility=1.15)
                    self._spawn_burst(x, y, (140, 215, 110), count=5)
        self.expand_flash = 1.0
        self.shake = 0.28
        self.announce(f"Island expanded to {new_size}x{new_size}!", 3.2)
        self.popups.append(FloatingText(
            new_size / 2.0, new_size / 2.0, 30.0,
            f"ISLAND {new_size}x{new_size}!", (255, 224, 110), 1.8, 1.8
        ))

    def in_bounds(self, x, y):
        return 0 <= x < self.size and 0 <= y < self.size

    def tile_at(self, x, y):
        return self.tiles.get((x, y))

    def is_ripe(self, x, y):
        t = self.tiles.get((x, y))
        return bool(t and ((t.crop and t.growth >= 1.0) or t.weed))

    def has_weed(self, x, y):
        t = self.tiles.get((x, y))
        return bool(t and t.weed)

    def crop_at(self, x, y):
        t = self.tiles.get((x, y))
        return t.crop if t else None

    def find_golden(self):
        for (x, y), t in self.tiles.items():
            if t.crop and t.golden:
                return (x, y)
        return None

    def count_crops(self):
        return sum(1 for t in self.tiles.values() if t.crop is not None)

    def count_ripe(self):
        return sum(1 for t in self.tiles.values() if t.crop is not None and t.growth >= 1.0)

    def _has_same_neighbor(self, x, y, crop_id):
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nt = self.tiles.get((x + dx, y + dy))
            if nt and nt.crop == crop_id:
                return True
        return False

    def shoo_crow(self):
        if self.crow is None:
            return False
        cx, cy = self.crow.x, self.crow.y
        self.crow = None
        self.progression.gold += 15
        self.progression.total_gold += 15
        self.progression._record_gold_gain(15)
        sfx.play("crow")
        self._spawn_burst(cx, cy, (140, 154, 184), count=10)
        self.flying_coins.append(FlyingCoin(cx, cy))
        self.popups.append(FloatingText(cx, cy, 24.0, "+15g Shoo!", (166, 224, 255), 1.0, 1.0))
        return True

    def till_at(self, x, y):
        t = self.tiles.get((x, y))
        if not t:
            return False
        if t.weed:
            return self.clear_at(x, y)
        if not t.tilled:
            t.tilled = True
            self._spawn_burst(x, y, (132, 88, 52), count=6)
            return True
        return False

    def clear_at(self, x, y):
        t = self.tiles.get((x, y))
        if not t or not t.weed:
            return False
        t.weed = False
        t.fertility = min(1.5, t.fertility + 0.15)
        self.progression.gold += 2
        self.progression.total_gold += 2
        sfx.play("weed")
        self._spawn_burst(x, y, (112, 184, 82), count=7)
        self.ripples.append(TileRipple(x, y, (132, 210, 96), 0.35, 0.35))
        self.popups.append(FloatingText(x, y, 20.0, "+2g Weed!", (158, 224, 124), 0.85, 0.85))
        return True

    def water_at(self, x, y):
        t = self.tiles.get((x, y))
        if not t:
            return False
        t.water = 1.0
        t.fertility = min(1.5, t.fertility + 0.04)
        self.progression.total_watered += 1
        sfx.play("water")
        self._spawn_burst(x, y, (96, 192, 248), count=7)
        self.ripples.append(TileRipple(x, y, (96, 192, 248), 0.42, 0.42))
        return True

    def plant_at(self, x, y, crop_id=None):
        t = self.tiles.get((x, y))
        if not t or t.crop is not None or t.weed:
            return False
        if crop_id is None or crop_id == "best":
            crop_id = self.progression.best_crop()
        if crop_id not in self.progression.unlocked_crops:
            raise ValueError(f"Crop '{crop_id}' is locked or unknown. Unlocked: {self.progression.unlocked_crops}")
        t.tilled = True
        t.crop = crop_id
        t.growth = 0.05
        t.golden = False
        t.golden_timer = 0.0
        sfx.play("plant")
        self._spawn_burst(x, y, (120, 188, 86), count=5)
        self.ripples.append(TileRipple(x, y, (152, 216, 114), 0.32, 0.32))
        return True

    def harvest_at(self, x, y):
        t = self.tiles.get((x, y))
        if not t:
            return False
        if self.crow and self.crow.x == x and self.crow.y == y:
            self.shoo_crow()
        if t.weed:
            return self.clear_at(x, y)
        if not t.crop or (t.growth < 1.0 and not t.golden):
            return False

        crop_id = t.crop
        spec = CROP_CATALOG[crop_id]
        was_golden = t.golden
        live_price = self.progression.get_price(crop_id)

        mult = t.fertility
        if spec.trait == "rich":
            mult = 1.0 + (t.fertility - 1.0) * 1.6
        if spec.trait == "thirsty" and t.water > 0.05:
            mult *= 1.30
        if self.weather == "heatwave" and t.water > 0.05 and crop_id in ("chili", "corn"):
            mult *= 1.80
        if self.progression.has_ability("compost"):
            mult *= 1.15
        if was_golden:
            mult *= 5.0

        payout = max(1, int(round(live_price * mult)))

        fert_gain = 0.30 if self.progression.has_ability("compost") else 0.18
        if t.last_crop is not None and t.last_crop == crop_id:
            t.fertility = max(0.55, round(t.fertility - 0.16, 2))
        else:
            t.fertility = min(1.50, round(t.fertility + fert_gain, 2))

        if spec.trait == "booster":
            boost_amt = 0.28 if self.weather == "dusk" else 0.14
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nt = self.tiles.get((x + dx, y + dy))
                if nt:
                    nt.fertility = min(1.50, round(nt.fertility + boost_amt, 2))

        t.last_crop = crop_id
        t.crop = None
        t.growth = 0.0
        t.golden = False
        t.golden_timer = 0.0

        earned, order_done, server_done = self.progression.record_harvest(crop_id, payout_override=payout)
        sfx.play("golden" if was_golden else "harvest")

        accent = (255, 224, 96) if was_golden else spec.accent
        self._spawn_burst(x, y, accent, count=18 if was_golden else 9)
        self._spawn_burst(x, y, (255, 224, 96), count=10 if was_golden else 4)
        self.ripples.append(TileRipple(x, y, (255, 232, 110), 0.48 if was_golden else 0.38, 0.48))

        # Launch flying gold coins straight toward HUD counter!
        coin_count = 4 if was_golden else (2 if earned >= 40 else 1)
        for i in range(coin_count):
            self.flying_coins.append(FlyingCoin(
                x + self.rng.uniform(-0.18, 0.18),
                y + self.rng.uniform(-0.18, 0.18),
                progress=-i * 0.10,
                duration=0.52,
            ))

        if was_golden:
            self.shake = 0.22
            label = f"GOLDEN +{earned}g!"
            col = (255, 238, 118)
        else:
            tag = " HOT!" if crop_id == self.progression.hot_crop else ("!" if mult >= 1.25 else "")
            label = f"+{earned}g{tag}"
            col = (255, 224, 96)
        self.popups.append(FloatingText(x, y, 22.0, label, col, 1.05, 1.05))

        if order_done is not None:
            oid, bonus = order_done
            self.expand_flash = 0.78
            self.shake = 0.26
            self._spawn_burst(self.size / 2.0, self.size / 2.0, (255, 220, 92), count=24)
            self.popups.append(FloatingText(
                self.size / 2.0, self.size / 2.0, 34.0,
                f"ORDER #{oid} DONE! +{bonus}g", (142, 246, 178), 2.1, 2.1
            ))
        if server_done is not None:
            sid, sbonus = server_done
            self.expand_flash = 1.0
            self.shake = 0.30
            self.announce(f"SERVER TASK #{sid} COMPLETE! +{sbonus}g & 30s 2x HARVEST FESTIVAL!", 5.0)
        return True

    def _spawn_burst(self, gx, gy, color, count=6):
        for _ in range(count):
            self.particles.append(Particle(
                gx=gx + self.rng.uniform(-0.22, 0.22),
                gy=gy + self.rng.uniform(-0.22, 0.22),
                z=self.rng.uniform(4.0, 12.0),
                vx=self.rng.uniform(-1.1, 1.1),
                vy=self.rng.uniform(-1.1, 1.1),
                vz=self.rng.uniform(22.0, 52.0),
                color=color,
                size=self.rng.uniform(2.2, 4.4),
                life=self.rng.uniform(0.35, 0.65),
                max_life=0.65,
            ))

    def update(self, dt):
        self.time += dt
        if self.expand_flash > 0:
            self.expand_flash = max(0.0, self.expand_flash - dt * 1.3)
        if self.shake > 0:
            self.shake = max(0.0, self.shake - dt)
        if self.event_banner_timer > 0:
            self.event_banner_timer = max(0.0, self.event_banner_timer - dt)
        if self.lightning_flash > 0:
            self.lightning_flash = max(0.0, self.lightning_flash - dt * 2.4)

        # Travelling Merchant Boat event (at 5x5+)
        if self.merchant_timer > 0:
            self.merchant_timer = max(0.0, self.merchant_timer - dt)
        elif self.size >= 5:
            self._merchant_cd -= dt
            if self._merchant_cd <= 0:
                self._merchant_cd = self.rng.uniform(55.0, 85.0)
                self.merchant_timer = 35.0
                self.announce("Travelling Merchant Boat docked at your pier! Check Shop!", 4.5)

        # Simulated lakeside server neighbors gently helping the Server Task
        self._neighbor_timer -= dt
        if self._neighbor_timer <= 0:
            self._neighbor_timer = self.rng.uniform(4.5, 8.5)
            st = self.progression.server_task
            if st["progress"] < st["target"] - 1:
                st["progress"] += 1

        # 5-Weather Cycle: sunny, rain, dusk, heatwave, storm
        self.weather_timer -= dt
        if self.weather_timer <= 0:
            prev_w = self.weather
            if prev_w == "heatwave":
                self.progression.heatwaves_survived += 1
            nxt = self.rng.choice([w for w in ("sunny", "rain", "dusk", "heatwave", "storm") if w != prev_w])
            self.weather = nxt
            self.weather_timer = self.rng.uniform(28.0, 44.0)
            if nxt == "rain":
                self.announce("Rainstorm! All plots auto-watered & Thirsty crops 3x!", 4.0)
            elif nxt == "dusk":
                self.announce("Golden Dusk — 2x Golden Crop chance & glowing lanterns!", 3.6)
            elif nxt == "heatwave":
                self.announce("Heatwave! Water dries 2.5x faster — watered Chili/Corn 1.8x!", 4.4)
            elif nxt == "storm":
                self.lightning_flash = 1.0
                self.shake = 0.25
                # Supercharge 2 random tiles into 1.5x fertility + instant ripen!
                cands = list(self.tiles.keys())
                for lx, ly in self.rng.sample(cands, min(2, len(cands))):
                    lt = self.tiles[(lx, ly)]
                    lt.fertility = 1.50
                    if lt.crop:
                        lt.growth = 1.0
                    self._spawn_burst(lx, ly, (150, 232, 255), count=12)
                self.announce("Thunderstorm! Lightning supercharged plots to 1.5x!", 4.2)
            else:
                self.announce("Sunny skies over Alpine Lake!", 2.8)

        # Live Market price boom rotation
        new_hot = self.progression.update_market(dt)
        if new_hot is not None:
            lbl = CROP_CATALOG[new_hot].label
            self.announce(f"MARKET BOOM: {lbl} surging at 2.2x Gold!", 4.0)

        # Occasional wild weed
        self._weed_timer -= dt
        if self._weed_timer <= 0:
            self._weed_timer = self.rng.uniform(13.0, 22.0)
            empties = [pos for pos, t in self.tiles.items() if t.crop is None and not t.weed and t.water <= 0.05]
            if empties and sum(1 for t in self.tiles.values() if t.weed) < max(2, self.size // 2):
                wx, wy = self.rng.choice(empties)
                self.tiles[(wx, wy)].weed = True
                self._spawn_burst(wx, wy, (96, 148, 66), count=4)

        # Occasional 5x Golden Crop jackpot!
        self._golden_timer -= dt
        if self._golden_timer <= 0:
            base_cd = 10.0 if self.progression.has_ability("golden_luck") else 20.0
            self._golden_timer = self.rng.uniform(base_cd, base_cd + 10.0)
            if self.find_golden() is None:
                cands = [pos for pos, t in self.tiles.items() if t.crop and not t.golden]
                if cands:
                    gx, gy = self.rng.choice(cands)
                    gt = self.tiles[(gx, gy)]
                    gt.golden = True
                    gt.growth = 1.0
                    gt.golden_timer = 20.0
                    sfx.play("golden")
                    self._spawn_burst(gx, gy, (255, 232, 110), count=14)
                    self.announce(f"5x GOLDEN {CROP_CATALOG[gt.crop].label.upper()} at ({gx}, {gy})! Click or code it!", 4.5)

        # Occasional Crow Raid (prevented by Scarecrow upgrade!)
        if self.crow is not None:
            self.crow.hop_phase += dt * 7.0
            self.crow.timer -= dt
            if self.crow.timer <= 0:
                ct = self.tiles.get((self.crow.x, self.crow.y))
                if ct and ct.crop:
                    ct.crop = None
                    ct.growth = 0.0
                    ct.golden = False
                    self.popups.append(FloatingText(self.crow.x, self.crow.y, 22.0, "Crow stole it!", (248, 128, 128), 1.2, 1.2))
                self.crow = None
        else:
            self._crow_timer -= dt
            if self._crow_timer <= 0:
                self._crow_timer = self.rng.uniform(24.0, 38.0)
                if not self.progression.has_ability("scarecrow"):
                    ripes = [pos for pos, t in self.tiles.items() if t.crop and t.growth >= 1.0 and not t.golden]
                    if ripes:
                        cx, cy = self.rng.choice(ripes)
                        self.crow = CrowRaid(cx, cy, timer=12.0)
                        sfx.play("crow")
                        self.announce(f"Crow raiding ({cx}, {cy})! Click it or call api.shoo()!", 4.0)

        for (x, y), t in self.tiles.items():
            if self.weather in ("rain", "storm"):
                t.water = min(1.0, t.water + dt * 0.6)
            elif t.water > 0:
                evap = 2.5 if self.weather == "heatwave" else 1.0
                t.water = max(0.0, t.water - (dt * evap) / self.WATER_DURATION)

            if t.golden:
                t.golden_timer -= dt
                if t.golden_timer <= 0:
                    t.golden = False

            if t.crop and t.growth < 1.0:
                spec = CROP_CATALOG[t.crop]
                mult = 1.0
                if self.progression.festival_timer > 0:
                    mult *= 1.5
                if self.weather == "heatwave" and t.water <= 0.05:
                    mult *= 0.6
                if t.water > 0.05:
                    mult *= 3.0 if spec.trait == "thirsty" else self.WATER_GROWTH_MULT
                if spec.trait == "row" and self._has_same_neighbor(x, y, t.crop):
                    mult *= 1.5
                if self.weather == "sunny" and spec.trait == "row":
                    mult *= 1.15
                mult *= (0.8 + 0.25 * t.fertility)
                t.growth = min(1.0, t.growth + (dt * mult) / spec.grow_time)

        # Particles, popups, ripples, flying coins
        alive_particles = []
        for p in self.particles:
            p.life -= dt
            if p.life > 0:
                p.gx += p.vx * dt
                p.gy += p.vy * dt
                p.z = max(0.0, p.z + p.vz * dt)
                p.vz -= 125.0 * dt
                alive_particles.append(p)
        self.particles = alive_particles

        self.popups = [pop for pop in self.popups if (setattr(pop, "life", pop.life - dt) or True) and pop.life > 0]
        for pop in self.popups:
            pop.z += 28.0 * dt

        self.ripples = [r for r in self.ripples if (setattr(r, "life", r.life - dt) or True) and r.life > 0]

        alive_coins = []
        for fc in self.flying_coins:
            fc.progress += dt / fc.duration
            if fc.progress < 1.0:
                alive_coins.append(fc)
            else:
                sfx.play("coin")
        self.flying_coins = alive_coins

        self._update_drones(dt)

    def _pick_drone_target(self, drone):
        best = None
        best_score = -1e9
        has_water = self.progression.has_ability("irrigation") and self.weather != "rain"
        for (x, y), t in self.tiles.items():
            dist = abs(x - drone.x) + abs(y - drone.y)
            prio = None
            if t.crop and t.golden:
                prio = 500.0 - dist * 4.0
            elif (t.crop and t.growth >= 1.0) or t.weed:
                prio = 300.0 - dist * 4.0
            elif t.crop is None:
                prio = 200.0 - dist * 4.0
            elif has_water and t.water < 0.25:
                prio = 100.0 - dist * 4.0
            if prio is not None and prio > best_score:
                best_score = prio
                best = (x, y)
        if best is None:
            return (self.rng.randrange(self.size), self.rng.randrange(self.size))
        return best

    def _update_drones(self, dt):
        if not self.drones or dt <= 0:
            return
        for d in self.drones:
            if d.beam_timer > 0:
                d.beam_timer = max(0.0, d.beam_timer - dt)
            if d.cooldown > 0:
                d.cooldown = max(0.0, d.cooldown - dt)
            d.tx = max(0, min(self.size - 1, d.tx))
            d.ty = max(0, min(self.size - 1, d.ty))
            dx = d.tx - d.x
            dy = d.ty - d.y
            dist = (dx * dx + dy * dy) ** 0.5
            if dist > 0.06:
                step = min(dist, d.speed * dt)
                d.x += (dx / dist) * step
                d.y += (dy / dist) * step
            elif d.cooldown <= 0:
                t = self.tile_at(d.tx, d.ty)
                acted = False
                if t:
                    if (t.crop and (t.growth >= 1.0 or t.golden)) or t.weed:
                        acted = self.harvest_at(d.tx, d.ty)
                    if t.crop is None and not t.weed:
                        order = self.progression.active_order
                        seed_pick = None
                        for cid, need in order["requirements"].items():
                            if order["progress"].get(cid, 0) < need:
                                seed_pick = cid
                                break
                        acted = self.plant_at(d.tx, d.ty, seed_pick) or acted
                    if self.progression.has_ability("irrigation") and self.weather != "rain" and t.water < 0.25:
                        acted = self.water_at(d.tx, d.ty) or acted
                if acted:
                    d.beam_timer = 0.28
                    d.cooldown = 0.30
                d.tx, d.ty = self._pick_drone_target(d)

    def to_dict(self):
        tiles_list = []
        for (x, y), t in self.tiles.items():
            tiles_list.append({
                "x": x, "y": y,
                "tilled": t.tilled,
                "water": round(t.water, 3),
                "crop": t.crop,
                "growth": round(t.growth, 3),
                "fertility": round(t.fertility, 2),
                "last_crop": t.last_crop,
                "weed": t.weed,
            })
        return {"size": self.size, "tiles": tiles_list}

    def from_dict(self, data):
        self.size = self.progression.farm_size
        self.tiles = {}
        for item in data.get("tiles", []):
            x, y = int(item["x"]), int(item["y"])
            if 0 <= x < self.size and 0 <= y < self.size:
                crop = item.get("crop")
                if crop is not None and crop not in CROP_CATALOG:
                    crop = None
                self.tiles[(x, y)] = Tile(
                    tilled=bool(item.get("tilled", True)),
                    water=float(item.get("water", 0.0)),
                    crop=crop,
                    growth=float(item.get("growth", 0.0)),
                    fertility=float(item.get("fertility", 1.0)),
                    last_crop=item.get("last_crop"),
                    weed=bool(item.get("weed", False)),
                )
        for y in range(self.size):
            for x in range(self.size):
                if (x, y) not in self.tiles:
                    self.tiles[(x, y)] = Tile()
        self.particles.clear()
        self.popups.clear()
        self.ripples.clear()
        self.flying_coins.clear()
        self.crow = None
        self.sync_drones()
