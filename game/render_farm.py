import math
import random
import pygame

from game.assets import assets
from game.progression import CROP_CATALOG

BIOME_PALETTES = {
    "meadow": {
        "grass": (122, 166, 72),
        "grass_hi": (146, 188, 88),
        "grass_rim": (68, 100, 42),
        "cliff_l": (74, 62, 54),
        "cliff_r": (54, 45, 40),
        "bush": ((52, 88, 36), (78, 128, 48), (108, 158, 64)),
    },
    "autumn": {
        "grass": (176, 126, 58),
        "grass_hi": (198, 148, 72),
        "grass_rim": (110, 74, 34),
        "cliff_l": (84, 58, 46),
        "cliff_r": (62, 42, 34),
        "bush": ((132, 62, 32), (178, 86, 38), (218, 134, 52)),
    },
    "twilight": {
        "grass": (68, 114, 108),
        "grass_hi": (84, 138, 130),
        "grass_rim": (38, 68, 66),
        "cliff_l": (56, 54, 72),
        "cliff_r": (40, 38, 54),
        "bush": ((44, 72, 86), (62, 104, 118), (94, 148, 158)),
    },
}

WEATHER_SKY = {
    "sunny":    ((68, 128, 186), (118, 174, 212), (34, 88, 134)),
    "rain":     ((42, 58, 78),   (66, 86, 108),   (28, 56, 84)),
    "dusk":     ((54, 40, 82),   (156, 92, 78),   (32, 42, 76)),
    "heatwave": ((142, 92, 48),  (204, 146, 78),  (48, 92, 118)),
    "storm":    ((24, 30, 48),   (44, 52, 74),    (20, 38, 64)),
}

CLIFF_LINE = (30, 24, 22)
CLIFF_SPECK = (96, 82, 72)

SOIL_DRY = (126, 90, 56)
SOIL_DRY_EDGE = (102, 70, 42)
SOIL_FURROW = (94, 64, 38)

SOIL_WET = (76, 54, 38)
SOIL_WET_EDGE = (60, 42, 30)
SOIL_WET_SHEEN = (108, 168, 212)

WOOD_POST = (126, 90, 56)
WOOD_RAIL = (152, 112, 72)
WOOD_DARK = (72, 48, 28)


class IsometricFarmRenderer:
    """Renders the 3D floating island with biomes, landmarks, weather/dusk, golden crops, crows, drones & flying coins."""

    def __init__(self):
        self._smooth_size = 4.0
        self._tile_jitter = {}
        self._backdrop_cache = {}
        self._popup_font = None
        self._tip_font = None
        self._tip_bold = None

        self.zoom = 1.0
        self.target_zoom = 1.0
        self.pan_x = 0.0
        self.pan_y = 0.0
        self._last_transform = None

        rng = random.Random(77)
        self._clouds = [
            {"x": rng.uniform(0, 760), "y": rng.uniform(100, 650), "w": rng.uniform(95, 180), "speed": rng.uniform(5.0, 13.0), "alpha": rng.randint(14, 28)}
            for _ in range(7)
        ]
        self._motes = [
            {"x": rng.uniform(40, 700), "y": rng.uniform(90, 660), "phase": rng.uniform(0, 6.28), "speed": rng.uniform(7.0, 16.0), "r": rng.choice((1, 2))}
            for _ in range(22)
        ]
        self._raindrops = [
            {"x": rng.uniform(0, 760), "y": rng.uniform(0, 760), "speed": rng.uniform(340, 520), "len": rng.uniform(10, 18)}
            for _ in range(55)
        ]

    def reset_camera(self):
        self.target_zoom = 1.0
        self.pan_x = 0.0
        self.pan_y = 0.0

    def adjust_zoom(self, delta):
        self.target_zoom = max(0.72, min(1.85, self.target_zoom + delta))

    def pan(self, dx, dy):
        self.pan_x = max(-260.0, min(260.0, self.pan_x + dx))
        self.pan_y = max(-220.0, min(220.0, self.pan_y + dy))

    def screen_to_grid(self, mx, my):
        if self._last_transform is None:
            return None
        origin_x, origin_y, tile_w, tile_h, size = self._last_transform
        rx = (mx - origin_x) / (tile_w * 0.5)
        ry = (my - origin_y) / (tile_h * 0.5)
        gx = int(math.floor((rx + ry) * 0.5))
        gy = int(math.floor((ry - rx) * 0.5))
        if 0 <= gx < size and 0 <= gy < size:
            return (gx, gy)
        return None

    def _get_fonts(self):
        if self._popup_font is None:
            self._popup_font = pygame.font.SysFont("segoeui,arial,sans-serif", 15, bold=True)
            self._tip_font = pygame.font.SysFont("segoeui,arial,sans-serif", 12)
            self._tip_bold = pygame.font.SysFont("segoeui,arial,sans-serif", 13, bold=True)
        return self._popup_font, self._tip_font, self._tip_bold

    def _ensure_backdrop(self, w, h, weather):
        key = (w, h, weather)
        cached = self._backdrop_cache.get(key)
        if cached is not None:
            return cached
        top, mid, lake_col = WEATHER_SKY.get(weather, WEATHER_SKY["sunny"])
        surf = pygame.Surface((w, h))
        horizon_y = int(h * 0.36)

        # 1. Sky gradient down to mountain horizon
        for y in range(horizon_y):
            t = y / max(1, horizon_y - 1)
            r = int(top[0] + (mid[0] - top[0]) * t)
            g = int(top[1] + (mid[1] - top[1]) * t)
            b = int(top[2] + (mid[2] - top[2]) * t)
            pygame.draw.line(surf, (r, g, b), (0, y), (w, y))

        # 2. Sparkling Alpine Lake filling below horizon
        lake_deep = (max(10, lake_col[0] - 14), max(14, lake_col[1] - 20), max(22, lake_col[2] - 24))
        for y in range(horizon_y, h):
            t = (y - horizon_y) / max(1, h - horizon_y)
            r = int(lake_col[0] + (lake_deep[0] - lake_col[0]) * t)
            g = int(lake_col[1] + (lake_deep[1] - lake_col[1]) * t)
            b = int(lake_col[2] + (lake_deep[2] - lake_col[2]) * t)
            pygame.draw.line(surf, (r, g, b), (0, y), (w, y))

        # 3. Layered 3D Mountain Range Silhouette with snow caps!
        back_col = (max(18, mid[0] - 58), max(22, mid[1] - 52), max(34, mid[2] - 32))
        front_col = (max(14, mid[0] - 78), max(20, mid[1] - 66), max(28, mid[2] - 46))
        back_peaks = [
            (0, horizon_y), (int(w * 0.14), horizon_y - 98), (int(w * 0.30), horizon_y - 42),
            (int(w * 0.48), horizon_y - 122), (int(w * 0.66), horizon_y - 54),
            (int(w * 0.84), horizon_y - 110), (w, horizon_y - 36), (w, horizon_y),
        ]
        pygame.draw.polygon(surf, back_col, back_peaks)

        front_peaks = [
            (0, horizon_y), (int(w * 0.08), horizon_y - 56), (int(w * 0.24), horizon_y - 78),
            (int(w * 0.40), horizon_y - 30), (int(w * 0.58), horizon_y - 84),
            (int(w * 0.76), horizon_y - 38), (int(w * 0.92), horizon_y - 72), (w, horizon_y),
        ]
        pygame.draw.polygon(surf, front_col, front_peaks)

        # Snow caps on tall peaks
        snow_col = (232, 238, 246) if weather != "dusk" else (244, 206, 194)
        for px, py in ((int(w * 0.14), horizon_y - 98), (int(w * 0.48), horizon_y - 122), (int(w * 0.84), horizon_y - 110)):
            pygame.draw.polygon(surf, snow_col, [(px, py), (px - 22, py + 26), (px - 6, py + 20), (px + 4, py + 28), (px + 22, py + 24)])

        # Pine tree treeline along the far lakeshore
        tree_col = (24, 52, 42) if weather != "dusk" else (32, 34, 52)
        for tx in range(12, w, 24):
            th = 16 + (tx * 7) % 14
            pygame.draw.polygon(surf, tree_col, [(tx, horizon_y - th), (tx - 9, horizon_y + 2), (tx + 9, horizon_y + 2)])

        self._backdrop_cache[key] = surf
        return surf

    def _jitter(self, gx, gy):
        key = (gx, gy)
        val = self._tile_jitter.get(key)
        if val is None:
            rng = random.Random(gx * 9173 + gy * 131 + 17)
            val = (rng.randint(-4, 4), rng.uniform(0.22, 0.78), rng.uniform(0.22, 0.78))
            self._tile_jitter[key] = val
        return val

    def _clamp_color(self, base, delta):
        return (
            max(0, min(255, int(base[0] + delta))),
            max(0, min(255, int(base[1] + delta))),
            max(0, min(255, int(base[2] + delta))),
        )

    def draw(self, screen, viewport, world, player, dt, hover_tile=None, mouse_pos=None):
        self._smooth_size += (world.size - self._smooth_size) * min(1.0, dt * 6.0)
        self.zoom += (self.target_zoom - self.zoom) * min(1.0, dt * 10.0)
        eff_size = self._smooth_size
        pal = BIOME_PALETTES.get(world.progression.biome, BIOME_PALETTES["meadow"])

        clip_prev = screen.get_clip()
        screen.set_clip(viewport)

        # 1. Scenic Alpine Lake, Mountains, Clouds & Animated Lake Ripples
        backdrop = self._ensure_backdrop(viewport.width, viewport.height, world.weather)
        screen.blit(backdrop, viewport.topleft)
        self._draw_lake_ripples(screen, viewport, world.time)
        self._draw_clouds(screen, viewport, dt)

        # Micro screen-shake offset for juicy moments
        sh_x = math.sin(world.time * 55.0) * world.shake * 14.0 if world.shake > 0 else 0.0
        sh_y = math.cos(world.time * 62.0) * world.shake * 10.0 if world.shake > 0 else 0.0

        # 2. Isometric transform
        margin = 0.65
        total_span = eff_size + margin * 2.0
        usable_w = viewport.width * 0.82
        usable_h = (viewport.height - 200) * 0.72
        base_tile_w = min(usable_w / total_span, (usable_h / total_span) / 0.52)
        tile_w = max(28.0, min(140.0, base_tile_w * self.zoom))
        tile_h = tile_w * 0.52

        float_bob = math.sin(world.time * 1.45) * 2.8
        origin_x = viewport.centerx + self.pan_x + sh_x
        origin_y = viewport.centery - (eff_size * tile_h) * 0.44 + 24.0 + float_bob + self.pan_y + sh_y
        cliff_depth = max(30.0, min(78.0, tile_w * 0.85))
        self._last_transform = (origin_x, origin_y, tile_w, tile_h, world.size)

        def iso(gx, gy, z=0.0):
            sx = origin_x + (gx - gy) * (tile_w * 0.5)
            sy = origin_y + (gx + gy) * (tile_h * 0.5) - z
            return (sx, sy)

        # 3. Floating drop shadow
        s = float(world.size)
        m = margin
        shadow_drop = cliff_depth + 28.0 - float_bob * 0.6
        shadow_pts = [
            iso(-m, -m, -shadow_drop),
            iso(s + m, -m, -shadow_drop),
            iso(s + m, s + m, -shadow_drop),
            iso(-m, s + m, -shadow_drop),
        ]
        shadow_surf = pygame.Surface(viewport.size, pygame.SRCALPHA)
        local_shadow = [(p[0] - viewport.x, p[1] - viewport.y) for p in shadow_pts]
        pygame.draw.polygon(shadow_surf, (8, 12, 20, 120), local_shadow)
        screen.blit(shadow_surf, viewport.topleft)

        # 4. 3D Earthen Cliff Sides
        p_top = iso(-m, -m)
        p_right = iso(s + m, -m)
        p_bottom = iso(s + m, s + m)
        p_left = iso(-m, s + m)
        self._draw_cliff_face(screen, p_left, p_bottom, cliff_depth, pal["cliff_l"], seed=11)
        self._draw_cliff_face(screen, p_bottom, p_right, cliff_depth, pal["cliff_r"], seed=29)

        # 5. Grassy Island Top Surface
        island_top = [p_top, p_right, p_bottom, p_left]
        pygame.draw.polygon(screen, pal["grass"], island_top)
        inner_top = [
            iso(-m * 0.72, -m * 0.72),
            iso(s + m * 0.72, -m * 0.72),
            iso(s + m * 0.72, s + m * 0.72),
            iso(-m * 0.72, s + m * 0.72),
        ]
        pygame.draw.polygon(screen, pal["grass_hi"], inner_top)
        pygame.draw.polygon(screen, pal["grass_rim"], island_top, 2)

        if world.expand_flash > 0:
            glow = pygame.Surface(viewport.size, pygame.SRCALPHA)
            local_top = [(p[0] - viewport.x, p[1] - viewport.y) for p in island_top]
            pygame.draw.polygon(glow, (255, 234, 130, int(92 * world.expand_flash)), local_top)
            screen.blit(glow, viewport.topleft)

        # 6. Back Fences + Cozy Lakeside Farmhouse, Wooden Pier, Merchant Boat & Landmarks
        self._draw_fence_line(screen, iso, -0.34, -0.34, s + 0.34, -0.34, posts=max(3, world.size))
        self._draw_fence_line(screen, iso, -0.34, -0.34, -0.34, s + 0.34, posts=max(3, world.size))
        self._draw_bush(screen, iso(-0.44, 0.35), tile_w * 0.16, pal["bush"])
        self._draw_rock(screen, iso(0.35, -0.44), tile_w * 0.15)
        self._draw_hay_bale(screen, iso(s * 0.52, -0.42), tile_w * 0.20)

        # Cozy Lakeside Farmhouse (always present!) + Pier + Merchant Boat
        self._draw_farmhouse(screen, iso(-0.48, -0.48), tile_w * 0.44, glow_on=(world.weather in ("dusk", "storm")))
        self._draw_pier(screen, iso, s + 0.62, s * 0.52, world.merchant_timer > 0, world.time)

        if world.size >= 5:
            self._draw_barn(screen, iso(0.15, -0.48), tile_w * 0.36)
        if world.size >= 6:
            self._draw_windmill(screen, iso(s * 0.85, -0.46), tile_w * 0.46, world.time)
        if world.progression.has_ability("scarecrow"):
            self._draw_scarecrow(screen, iso(-0.44, s * 0.55), tile_w * 0.32, world.time)

        # Warm glowing corner lanterns (glow brightly in Dusk / Twilight!)
        glow_on = (world.weather == "dusk" or world.progression.biome == "twilight")
        self._draw_lantern(screen, iso(-0.42, s + 0.38), glow_on, world.time)
        self._draw_lantern(screen, iso(s + 0.38, -0.42), glow_on, world.time + 1.1)

        # 7. Individual Textured 3D Isometric Farm Plots
        pad = 0.055
        for gy in range(world.size):
            for gx in range(world.size):
                tile = world.tile_at(gx, gy)
                if tile is None:
                    continue
                is_active = (gx == player.x and gy == player.y)
                is_hover = (hover_tile == (gx, gy))
                self._draw_farm_tile(screen, iso, gx, gy, pad, tile, is_active, is_hover)

        for r in world.ripples:
            prog = 1.0 - (r.life / r.max_life)
            p_inset = 0.45 * (1.0 - prog)
            rpts = [
                iso(r.gx + p_inset, r.gy + p_inset),
                iso(r.gx + 1 - p_inset, r.gy + p_inset),
                iso(r.gx + 1 - p_inset, r.gy + 1 - p_inset),
                iso(r.gx + p_inset, r.gy + 1 - p_inset),
            ]
            pygame.draw.polygon(screen, r.color, rpts, 2)

        # 8. Depth-sorted 3D Entities (Crops, Weeds, Crow, Farmer, Front Props)
        draw_list = [
            (s + 0.32 + s * 0.42, 0, "cart", (s + 0.32, s * 0.42)),
            (s + 0.34 + s * 0.68, 0, "hay", (s + 0.34, s * 0.68)),
            (0.45 + s + 0.36, 0, "rock", (0.45, s + 0.36)),
            (s * 0.72 + s + 0.36, 0, "bush", (s * 0.72, s + 0.36)),
        ]

        for gy in range(world.size):
            for gx in range(world.size):
                tile = world.tile_at(gx, gy)
                if not tile:
                    continue
                if tile.crop:
                    draw_list.append((gx + gy + 0.48, 1, "crop", (gx, gy, tile)))
                elif tile.weed:
                    draw_list.append((gx + gy + 0.46, 1, "weed", (gx, gy)))

        if world.crow is not None:
            draw_list.append((world.crow.x + world.crow.y + 0.58, 3, "crow", world.crow))

        draw_list.append((player.vis_x + player.vis_y + 0.55, 2, "player", player))
        draw_list.sort(key=lambda item: (item[0], item[1]))

        for _depth, _prio, kind, payload in draw_list:
            if kind == "crop":
                gx, gy, tile = payload
                self._draw_crop(screen, iso, gx + 0.5, gy + 0.5, tile, tile_w, world.time)
            elif kind == "weed":
                gx, gy = payload
                self._draw_weed(screen, iso(gx + 0.5, gy + 0.5), tile_w * 0.17, world.time + gx)
            elif kind == "crow":
                self._draw_crow(screen, iso, payload, tile_w)
            elif kind == "player":
                self._draw_farmer(screen, iso, payload, tile_w, world.time)
            elif kind == "cart":
                self._draw_cart(screen, iso(payload[0], payload[1]), tile_w * 0.28)
            elif kind == "hay":
                self._draw_hay_bale(screen, iso(payload[0], payload[1]), tile_w * 0.19)
            elif kind == "rock":
                self._draw_rock(screen, iso(payload[0], payload[1]), tile_w * 0.14)
            elif kind == "bush":
                self._draw_bush(screen, iso(payload[0], payload[1]), tile_w * 0.15, pal["bush"])

        # 9. Helper Drones
        for d in world.drones:
            self._draw_drone(screen, iso, d, tile_w, world.time)

        # 10. Particles, Weather FX (Rain / Fireflies) & Flying Gold Coins!
        for p in world.particles:
            sx, sy = iso(p.gx + 0.5, p.gy + 0.5, p.z)
            ratio = max(0.0, min(1.0, p.life / p.max_life))
            pygame.draw.circle(screen, p.color, (int(sx), int(sy)), max(1, int(p.size * ratio)))

        if world.weather in ("rain", "storm"):
            self._draw_rain(screen, viewport, dt)
        else:
            self._draw_motes(screen, viewport, dt, world.time, fireflies=glow_on)

        # Heatwave amber shimmer or Storm lightning flash overlay
        if world.weather == "heatwave":
            haze = pygame.Surface(viewport.size, pygame.SRCALPHA)
            haze.fill((255, 168, 62, 22))
            screen.blit(haze, viewport.topleft)
        if world.lightning_flash > 0:
            fl = pygame.Surface(viewport.size, pygame.SRCALPHA)
            fl.fill((215, 240, 255, int(145 * world.lightning_flash)))
            screen.blit(fl, viewport.topleft)

        # Flying Gold Coins arcing smoothly to top-left HUD Gold counter!
        target_x, target_y = 66.0, 34.0
        for fc in world.flying_coins:
            if fc.progress < 0:
                continue
            t = min(1.0, fc.progress)
            sx, sy = iso(fc.gx + 0.5, fc.gy + 0.5, 16.0)
            cx = sx + (target_x - sx) * t
            cy = sy + (target_y - sy) * t - math.sin(t * math.pi) * 68.0
            pygame.draw.circle(screen, (200, 146, 26), (int(cx), int(cy)), 6)
            pygame.draw.circle(screen, (255, 224, 92), (int(cx), int(cy)), 4)
            pygame.draw.circle(screen, (255, 248, 200), (int(cx - 1), int(cy - 1)), 1)

        # 11. Floating Gold / Order Popups
        pfont, tfont, tbold = self._get_fonts()
        for pop in world.popups:
            sx, sy = iso(pop.gx + 0.5, pop.gy + 0.5, pop.z)
            alpha = int(255 * max(0.0, min(1.0, pop.life / pop.max_life)))
            shadow = pfont.render(pop.text, True, (18, 16, 14))
            txt = pfont.render(pop.text, True, pop.color)
            shadow.set_alpha(alpha)
            txt.set_alpha(alpha)
            rect = txt.get_rect(center=(int(sx), int(sy)))
            screen.blit(shadow, (rect.x + 1, rect.y + 1))
            screen.blit(txt, rect)

        # 12. Hover Tile Inspector Tooltip
        if hover_tile is not None and mouse_pos is not None:
            tile = world.tile_at(hover_tile[0], hover_tile[1])
            if tile is not None:
                self._draw_tooltip(screen, viewport, mouse_pos, hover_tile, tile, world, tfont, tbold)

        screen.set_clip(clip_prev)

    def _draw_lake_ripples(self, screen, viewport, t):
        horizon_y = int(viewport.height * 0.36)
        rsurf = pygame.Surface(viewport.size, pygame.SRCALPHA)
        for i in range(18):
            ry = horizon_y + 18 + (i * 31) % max(40, viewport.height - horizon_y - 40)
            rx = ((i * 97 + int(t * (12 + (i % 4) * 4))) % (viewport.width + 60)) - 30
            rw = 28 + (i % 3) * 16
            pygame.draw.line(rsurf, (200, 232, 252, 46), (rx, ry), (rx + rw, ry), 2)
        screen.blit(rsurf, viewport.topleft)

    def _draw_farmhouse(self, screen, pos, s, glow_on=False):
        x, y = int(pos[0]), int(pos[1])
        w, h = max(24, int(s * 1.15)), max(20, int(s * 0.92))
        body = pygame.Rect(x - w // 2, y - h, w, h)
        pygame.draw.rect(screen, (228, 212, 184), body, border_radius=2)
        pygame.draw.rect(screen, (112, 92, 68), body, 1, border_radius=2)
        # Chimney + cozy smoke puff
        pygame.draw.rect(screen, (132, 76, 62), (x + w // 4, y - h - int(h * 0.52), 6, int(h * 0.48)))
        # Pitched roof
        roof = [(x - w // 2 - 5, y - h + 2), (x, y - h - int(h * 0.58)), (x + w // 2 + 5, y - h + 2)]
        pygame.draw.polygon(screen, (158, 66, 52), roof)
        pygame.draw.polygon(screen, (82, 34, 26), roof, 1)
        # Door + warm glowing window
        pygame.draw.rect(screen, (116, 78, 46), (x - 4, y - int(h * 0.52), 8, int(h * 0.52)))
        wcol = (255, 224, 118) if glow_on else (138, 192, 226)
        pygame.draw.rect(screen, wcol, (x - w // 2 + 5, y - int(h * 0.65), 7, 7))
        pygame.draw.rect(screen, wcol, (x + w // 2 - 12, y - int(h * 0.65), 7, 7))

    def _draw_pier(self, screen, iso, gx, gy, has_merchant, t):
        p1 = iso(gx, gy)
        p2 = iso(gx + 0.95, gy + 0.25)
        pygame.draw.line(screen, WOOD_DARK, (p1[0], p1[1] + 2), (p2[0], p2[1] + 2), 9)
        pygame.draw.line(screen, WOOD_RAIL, p1, p2, 6)
        if has_merchant:
            bx = int(p2[0] + 18)
            by = int(p2[1] + 6 + math.sin(t * 2.6) * 2.5)
            # Cute lakeside merchant boat with golden sail
            pygame.draw.polygon(screen, (124, 78, 44), [(bx - 16, by), (bx + 16, by), (bx + 11, by + 8), (bx - 11, by + 8)])
            pygame.draw.line(screen, WOOD_DARK, (bx, by), (bx, by - 20), 2)
            pygame.draw.polygon(screen, (252, 214, 96), [(bx, by - 20), (bx + 13, by - 6), (bx, by - 4)])

    def _draw_clouds(self, screen, viewport, dt):
        csurf = pygame.Surface(viewport.size, pygame.SRCALPHA)
        for c in self._clouds:
            c["x"] += c["speed"] * dt
            if c["x"] - c["w"] > viewport.width:
                c["x"] = -c["w"]
            x, y, w = int(c["x"]), int(c["y"]), int(c["w"])
            h = int(w * 0.34)
            col = (190, 206, 228, c["alpha"])
            pygame.draw.ellipse(csurf, col, (x, y, w, h))
            pygame.draw.ellipse(csurf, col, (x + w // 5, y - h // 3, int(w * 0.62), int(h * 0.95)))
        screen.blit(csurf, viewport.topleft)

    def _draw_rain(self, screen, viewport, dt):
        rsurf = pygame.Surface(viewport.size, pygame.SRCALPHA)
        for rd in self._raindrops:
            rd["y"] += rd["speed"] * dt
            rd["x"] -= rd["speed"] * 0.22 * dt
            if rd["y"] > viewport.height:
                rd["y"] = -20
                rd["x"] = random.uniform(0, viewport.width + 120)
            x, y, ln = rd["x"], rd["y"], rd["len"]
            pygame.draw.line(rsurf, (150, 206, 250, 115), (x, y), (x - ln * 0.22, y + ln), 1)
        screen.blit(rsurf, viewport.topleft)

    def _draw_motes(self, screen, viewport, dt, t, fireflies=False):
        msurf = pygame.Surface(viewport.size, pygame.SRCALPHA)
        for m in self._motes:
            m["y"] -= m["speed"] * dt
            m["x"] += math.sin(t * 0.8 + m["phase"]) * 7.0 * dt
            if m["y"] < 70:
                m["y"] = viewport.height - 70
            alpha = int((90 if fireflies else 42) + 45 * math.sin(t * 2.2 + m["phase"]))
            col = (255, 240, 120, max(12, min(200, alpha))) if fireflies else (255, 238, 170, max(10, alpha))
            pygame.draw.circle(msurf, col, (int(m["x"]), int(m["y"])), m["r"] + (1 if fireflies else 0))
        screen.blit(msurf, viewport.topleft)

    def _draw_tooltip(self, screen, viewport, mouse_pos, coords, tile, world, font, bold):
        gx, gy = coords
        if world.crow and world.crow.x == gx and world.crow.y == gy:
            line1 = f"({gx}, {gy})  RAIDER CROW!"
            line2 = "Click the Crow or call api.shoo() for +15g!"
            line3 = f"Steals crop in {max(0, int(world.crow.timer))}s"
        elif tile.crop:
            spec = CROP_CATALOG[tile.crop]
            pct = int(min(100, tile.growth * 100))
            live_p = world.progression.get_price(tile.crop)
            g_tag = " [5x GOLDEN!]" if tile.golden else ""
            line1 = f"({gx}, {gy})  {spec.label}{g_tag}  {'RIPE!' if pct >= 100 else f'{pct}%'}  ({live_p}g)"
            line2 = f"Fertility {tile.fertility:.2f}x  |  Water {int(tile.water * 100)}%"
            line3 = spec.trait_desc
        elif tile.weed:
            line1 = f"({gx}, {gy})  Wild Weed"
            line2 = "Clear with api.harvest() or api.clear() (+2g)"
            line3 = f"Fertility {tile.fertility:.2f}x"
        else:
            line1 = f"({gx}, {gy})  Tilled Soil (Empty)"
            line2 = f"Fertility {tile.fertility:.2f}x  |  Water {int(tile.water * 100)}%"
            line3 = f"Last crop: {tile.last_crop or 'None'} (rotate for +fertility!)"

        s1 = bold.render(line1, True, (255, 228, 118) if tile.golden else (244, 246, 250))
        s2 = font.render(line2, True, (186, 212, 240))
        s3 = font.render(line3, True, (162, 174, 188))
        w = max(s1.get_width(), s2.get_width(), s3.get_width()) + 20
        h = 62
        tx = min(viewport.right - w - 12, mouse_pos[0] + 16)
        ty = max(viewport.top + 12, mouse_pos[1] - h - 10)
        box = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(box, (18, 22, 30, 236), (0, 0, w, h), border_radius=8)
        pygame.draw.rect(box, (92, 118, 152, 220), (0, 0, w, h), 1, border_radius=8)
        box.blit(s1, (10, 7))
        box.blit(s2, (10, 26))
        box.blit(s3, (10, 42))
        screen.blit(box, (tx, ty))

    def _draw_cliff_face(self, screen, p1, p2, depth, base_color, seed):
        rng = random.Random(seed)
        segs = 9
        bottom_pts = []
        for i in range(segs, -1, -1):
            t = i / segs
            x = p1[0] + (p2[0] - p1[0]) * t
            y = p1[1] + (p2[1] - p1[1]) * t + depth
            if 0 < i < segs:
                y += rng.uniform(-4.5, 5.5)
            bottom_pts.append((x, y))
        poly = [p1, p2] + bottom_pts
        pygame.draw.polygon(screen, base_color, poly)

        for i in range(1, segs):
            t = i / segs
            rx = p1[0] + (p2[0] - p1[0]) * t
            ry = p1[1] + (p2[1] - p1[1]) * t + depth * rng.uniform(0.28, 0.72)
            rw = rng.uniform(5, 11)
            rh = rng.uniform(3, 6)
            pygame.draw.ellipse(screen, CLIFF_SPECK, (rx - rw / 2, ry - rh / 2, rw, rh))

        pygame.draw.lines(screen, CLIFF_LINE, False, [p1] + list(reversed(bottom_pts)) + [p2], 2)

    def _draw_farm_tile(self, screen, iso, gx, gy, pad, tile, is_active, is_hover):
        pts = [
            iso(gx + pad, gy + pad),
            iso(gx + 1 - pad, gy + pad),
            iso(gx + 1 - pad, gy + 1 - pad),
            iso(gx + pad, gy + 1 - pad),
        ]
        delta, sx_off, sy_off = self._jitter(gx, gy)
        fert_shift = (1.0 - tile.fertility) * 18.0
        if tile.water > 0.05:
            wet_mix = min(1.0, tile.water * 1.6)
            base = tuple(int(SOIL_DRY[i] + (SOIL_WET[i] - SOIL_DRY[i]) * wet_mix) for i in range(3))
            base = self._clamp_color(base, delta + fert_shift * 0.5)
            edge = SOIL_WET_EDGE
        else:
            base = self._clamp_color(SOIL_DRY, delta + fert_shift)
            edge = SOIL_DRY_EDGE

        pygame.draw.polygon(screen, base, pts)
        pygame.draw.polygon(screen, edge, pts, 1)

        for frac in (0.30, 0.54, 0.78):
            f1 = iso(gx + 0.15, gy + frac)
            f2 = iso(gx + 0.85, gy + frac)
            fcol = SOIL_WET_EDGE if tile.water > 0.05 else SOIL_FURROW
            pygame.draw.line(screen, fcol, f1, f2, 1)

        # Organic soil clod texture + golden loam sparkle on high-fertility soil
        clod = iso(gx + sx_off, gy + sy_off)
        pygame.draw.circle(screen, SOIL_FURROW, (int(clod[0]), int(clod[1])), 1)
        if tile.fertility >= 1.25:
            gl = iso(gx + (1.0 - sx_off), gy + sy_off)
            pygame.draw.circle(screen, (212, 186, 98), (int(gl[0]), int(gl[1])), 1)

        if tile.water > 0.05:
            d1 = iso(gx + 0.34, gy + 0.42)
            d2 = iso(gx + 0.64, gy + 0.62)
            pygame.draw.circle(screen, SOIL_WET_SHEEN, (int(d1[0]), int(d1[1])), 2)
            pygame.draw.circle(screen, SOIL_WET_SHEEN, (int(d2[0]), int(d2[1])), 1)

        if is_hover and not is_active:
            pygame.draw.polygon(screen, (150, 210, 255), pts, 2)
        if is_active:
            pygame.draw.polygon(screen, (255, 224, 118), pts, 2)

    def _draw_crow(self, screen, iso, crow, tile_w):
        cx, cy = iso(crow.x + 0.5, crow.y + 0.5)
        hop = abs(math.sin(crow.hop_phase)) * 6.0
        r = max(6, int(tile_w * 0.14))
        bx, by = int(cx), int(cy - 10 - hop)
        # Crow body + wing + yellow beak
        pygame.draw.ellipse(screen, (28, 30, 38), (bx - r, by - int(r * 0.7), r * 2, int(r * 1.4)))
        pygame.draw.circle(screen, (36, 40, 52), (bx + r // 2, by - r // 2), max(4, int(r * 0.55)))
        pygame.draw.polygon(screen, (242, 186, 56), [(bx + r, by - r // 2), (bx + r + 6, by - r // 3), (bx + r, by - r // 5)])
        pygame.draw.circle(screen, (255, 255, 255), (bx + r // 2 + 1, by - r // 2 - 1), 1)
        # Red alert timer bar above crow
        bw = 26
        ratio = max(0.0, min(1.0, crow.timer / 12.0))
        pygame.draw.rect(screen, (30, 20, 20), (bx - bw // 2, by - r - 10, bw, 4), border_radius=2)
        pygame.draw.rect(screen, (248, 92, 92), (bx - bw // 2, by - r - 10, int(bw * ratio), 4), border_radius=2)

    def _draw_weed(self, screen, pos, r, phase):
        cx, cy = int(pos[0]), int(pos[1])
        r = max(5, int(r))
        sway = math.sin(phase * 2.2) * 1.8
        for dx, dy in ((-r * 0.7, -r * 0.9), (0, -r * 1.15), (r * 0.75, -r * 0.85)):
            pygame.draw.line(screen, (76, 128, 52), (cx, cy + 2), (cx + dx + sway, cy + dy), 2)
        pygame.draw.circle(screen, (108, 166, 68), (cx, cy - r // 3), max(2, r // 3))

    def _draw_crop(self, screen, iso, gx, gy, tile, tile_w, t):
        cx, cy = iso(gx, gy)
        spec = CROP_CATALOG[tile.crop]
        g = tile.growth

        if g < 0.32 and not tile.golden:
            r = max(3, int(tile_w * 0.09))
            pygame.draw.ellipse(screen, (88, 60, 36), (cx - r * 1.4, cy - r * 0.6, r * 2.8, r * 1.3))
            pygame.draw.circle(screen, (124, 192, 82), (int(cx), int(cy - r * 0.4)), max(2, r // 2))
        elif g < 0.68 and not tile.golden:
            s = max(4, int(tile_w * 0.14))
            pygame.draw.ellipse(screen, (52, 38, 24), (cx - s * 0.8, cy - s * 0.2, s * 1.6, s * 0.7))
            pygame.draw.line(screen, (96, 174, 72), (cx, cy), (cx - s * 0.65, cy - s * 0.9), 2)
            pygame.draw.line(screen, (118, 198, 86), (cx, cy), (cx + s * 0.65, cy - s * 0.85), 2)
            pygame.draw.circle(screen, (132, 210, 96), (int(cx - s * 0.65), int(cy - s * 0.9)), max(2, s // 3))
            pygame.draw.circle(screen, (132, 210, 96), (int(cx + s * 0.65), int(cy - s * 0.85)), max(2, s // 3))
        elif g < 1.0 and not tile.golden:
            s = max(6, int(tile_w * 0.20))
            pygame.draw.ellipse(screen, (48, 34, 22), (cx - s * 0.8, cy - s * 0.25, s * 1.6, s * 0.75))
            pygame.draw.line(screen, (84, 162, 66), (cx, cy), (cx - s * 0.55, cy - s * 0.95), 2)
            pygame.draw.line(screen, (98, 178, 74), (cx, cy), (cx + s * 0.55, cy - s * 0.95), 2)
            pygame.draw.circle(screen, spec.accent, (int(cx), int(cy - s * 0.75)), max(3, int(s * 0.42)))
            bw = max(16, int(tile_w * 0.36))
            bx, by = int(cx - bw / 2), int(cy + 6)
            pygame.draw.rect(screen, (36, 32, 28), (bx, by, bw, 3), border_radius=2)
            pygame.draw.rect(screen, (130, 218, 112), (bx, by, int(bw * g), 3), border_radius=2)
        else:
            sprite_h = max(20, int(tile_w * (0.54 if tile.golden else 0.48)))
            sprite = assets.get_crop(tile.crop, sprite_h)
            bob = math.sin(t * (5.2 if tile.golden else 3.2) + gx * 1.7 + gy * 2.3) * (2.6 if tile.golden else 1.6)

            # Pulsing Golden Aura for 5x Jackpot Crops!
            if tile.golden:
                pulse = int(tile_w * (0.38 + 0.06 * math.sin(t * 7.0)))
                aura = pygame.Surface((pulse * 2, pulse * 2), pygame.SRCALPHA)
                pygame.draw.circle(aura, (255, 224, 82, 95), (pulse, pulse), pulse)
                pygame.draw.circle(aura, (255, 245, 168, 145), (pulse, pulse), int(pulse * 0.65), 2)
                screen.blit(aura, (int(cx - pulse), int(cy - sprite_h * 0.45 - pulse)))

            sw = int(tile_w * 0.34)
            sh = max(5, int(tile_w * 0.14))
            shadow = pygame.Surface((sw, sh), pygame.SRCALPHA)
            pygame.draw.ellipse(shadow, (24, 18, 12, 95), (0, 0, sw, sh))
            screen.blit(shadow, (int(cx - sw / 2), int(cy - sh / 2 + 2)))

            if sprite is not None:
                rect = sprite.get_rect(midbottom=(int(cx), int(cy + 5 + bob)))
                screen.blit(sprite, rect)
            else:
                pygame.draw.circle(screen, spec.accent, (int(cx), int(cy - 6 + bob)), max(5, sprite_h // 3))

            sparkle_phase = (t * 2.2 + gx * 0.7 + gy * 1.1) % 2.4
            if tile.golden or sparkle_phase < 0.7:
                sp_r = 4 if tile.golden else (2 + int(math.sin(sparkle_phase / 0.7 * math.pi) * 2))
                sx = int(cx + tile_w * 0.15)
                sy = int(cy - sprite_h * 0.75 + bob)
                pygame.draw.line(screen, (255, 244, 150), (sx - sp_r, sy), (sx + sp_r, sy), 2 if tile.golden else 1)
                pygame.draw.line(screen, (255, 244, 150), (sx, sy - sp_r), (sx, sy + sp_r), 2 if tile.golden else 1)

    def _draw_farmer(self, screen, iso, player, tile_w, t):
        cx, cy = iso(player.vis_x + 0.5, player.vis_y + 0.5)
        moving = (abs(player.x - player.vis_x) + abs(player.y - player.vis_y)) > 0.03
        hop = abs(math.sin(player.walk_phase)) * 4.5 if moving else math.sin(t * 2.4) * 1.0

        pose = player.facing
        if pose == "down" and moving and int(player.walk_phase / 2.2) % 2 == 1:
            pose = "down_step"

        target_h = max(32, int(tile_w * 0.78))
        sprite = assets.get_farmer(pose, target_h)

        action_offset_y = 0.0
        if player.action_timer > 0:
            p = math.sin(player.action_timer / 0.24 * math.pi)
            action_offset_y = -p * 6.5

        sw = max(16, int(tile_w * 0.42))
        sh = max(6, int(tile_w * 0.17))
        shadow = pygame.Surface((sw, sh), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (18, 14, 10, 118), (0, 0, sw, sh))
        screen.blit(shadow, (int(cx - sw / 2), int(cy - sh / 2 + 4)))

        if sprite is not None:
            rect = sprite.get_rect(midbottom=(int(cx), int(cy + 6 - hop + action_offset_y)))
            screen.blit(sprite, rect)
        else:
            pygame.draw.circle(screen, (240, 200, 130), (int(cx), int(cy - 14 - hop)), 10)

    def _draw_drone(self, screen, iso, drone, tile_w, t):
        gx, gy = drone.x + 0.5, drone.y + 0.5
        ground = iso(gx, gy, 0.0)
        hover_z = max(24.0, tile_w * 0.52) + math.sin(t * 4.5 + drone.id * 2.1) * 3.5
        pos = iso(gx, gy, hover_z)
        cx, cy = int(pos[0]), int(pos[1])

        sw = max(12, int(tile_w * 0.28))
        sh = max(5, int(tile_w * 0.11))
        shadow = pygame.Surface((sw, sh), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (16, 22, 32, 90), (0, 0, sw, sh))
        screen.blit(shadow, (int(ground[0] - sw / 2), int(ground[1] - sh / 2)))

        if drone.beam_timer > 0:
            beam = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
            alpha = int(160 * (drone.beam_timer / 0.28))
            pygame.draw.polygon(beam, (*drone.beam_color, alpha), [
                (cx - 2, cy + 4), (cx + 2, cy + 4),
                (int(ground[0] + 10), int(ground[1])),
                (int(ground[0] - 10), int(ground[1])),
            ])
            screen.blit(beam, (0, 0))

        r = max(7, int(tile_w * 0.14))
        pygame.draw.line(screen, (62, 74, 92), (cx - r - 4, cy - 2), (cx + r + 4, cy - 2), 2)
        spin = 3 + int(abs(math.sin(t * 28 + drone.id)) * 3)
        pygame.draw.line(screen, (186, 226, 255), (cx - r - 4 - spin, cy - 4), (cx - r - 4 + spin, cy - 4), 2)
        pygame.draw.line(screen, (186, 226, 255), (cx + r + 4 - spin, cy - 4), (cx + r + 4 + spin, cy - 4), 2)
        pygame.draw.ellipse(screen, (42, 50, 64), (cx - r, cy - r * 0.6, r * 2, int(r * 1.25)))
        pygame.draw.ellipse(screen, (160, 178, 204), (cx - r, cy - r * 0.6, r * 2, int(r * 1.25)), 1)
        pygame.draw.circle(screen, drone.beam_color, (cx, cy), max(3, r // 2))

    # ---- Island Landmarks & Props ----
    def _draw_barn(self, screen, pos, s):
        x, y = int(pos[0]), int(pos[1])
        w, h = max(18, int(s)), max(16, int(s * 0.85))
        # Red wooden walls
        body = pygame.Rect(x - w // 2, y - h, w, h)
        pygame.draw.rect(screen, (166, 54, 48), body, border_radius=2)
        pygame.draw.rect(screen, (88, 30, 26), body, 1, border_radius=2)
        # Pitched roof
        roof = [(x - w // 2 - 4, y - h + 2), (x, y - h - int(h * 0.55)), (x + w // 2 + 4, y - h + 2)]
        pygame.draw.polygon(screen, (96, 62, 42), roof)
        pygame.draw.polygon(screen, (52, 34, 22), roof, 1)
        # Barn door X
        dw, dh = max(7, w // 3), max(8, int(h * 0.55))
        door = pygame.Rect(x - dw // 2, y - dh, dw, dh)
        pygame.draw.rect(screen, (112, 36, 32), door)
        pygame.draw.rect(screen, (236, 226, 210), door, 1)
        pygame.draw.line(screen, (236, 226, 210), door.topleft, door.bottomright, 1)
        pygame.draw.line(screen, (236, 226, 210), door.topright, door.bottomleft, 1)

    def _draw_windmill(self, screen, pos, s, t):
        x, y = int(pos[0]), int(pos[1])
        h = max(24, int(s * 1.25))
        w = max(10, int(s * 0.42))
        tower = [(x - w // 2, y), (x - w // 3, y - h), (x + w // 3, y - h), (x + w // 2, y)]
        pygame.draw.polygon(screen, (192, 178, 152), tower)
        pygame.draw.polygon(screen, (96, 84, 68), tower, 1)
        # Cap
        pygame.draw.polygon(screen, (132, 68, 48), [(x - w // 2, y - h + 2), (x, y - h - 9), (x + w // 2, y - h + 2)])
        # Spinning blades
        hx, hy = x, y - h + 4
        blade_len = max(12, int(s * 0.62))
        for k in range(4):
            ang = t * 1.4 + k * (math.pi / 2.0)
            bx = hx + math.cos(ang) * blade_len
            by = hy + math.sin(ang) * blade_len
            pygame.draw.line(screen, (104, 72, 44), (hx, hy), (bx, by), 2)
            px, py = -math.sin(ang) * 4, math.cos(ang) * 4
            pygame.draw.polygon(screen, (238, 226, 198), [
                (hx + math.cos(ang) * 4, hy + math.sin(ang) * 4),
                (bx, by), (bx + px, by + py),
                (hx + math.cos(ang) * 4 + px, hy + math.sin(ang) * 4 + py),
            ])
        pygame.draw.circle(screen, (72, 48, 30), (hx, hy), 3)

    def _draw_scarecrow(self, screen, pos, s, t):
        x, y = int(pos[0]), int(pos[1])
        h = max(16, int(s))
        sway = math.sin(t * 2.0) * 1.5
        pygame.draw.line(screen, WOOD_DARK, (x, y), (x + sway, y - h), 3)
        pygame.draw.line(screen, WOOD_RAIL, (x - 9 + sway, y - int(h * 0.62)), (x + 9 + sway, y - int(h * 0.62)), 2)
        pygame.draw.circle(screen, (226, 188, 114), (int(x + sway), y - h), 4)
        pygame.draw.polygon(screen, (152, 92, 46), [
            (x - 6 + sway, y - h - 2), (x + sway, y - h - 10), (x + 6 + sway, y - h - 2)
        ])

    def _draw_lantern(self, screen, pos, glow_on, t):
        x, y = int(pos[0]), int(pos[1])
        pygame.draw.line(screen, (62, 56, 52), (x, y), (x, y - 16), 2)
        col = (255, 222, 112) if glow_on else (164, 156, 132)
        pygame.draw.circle(screen, col, (x, y - 17), 3)
        if glow_on:
            r = 18 + int(math.sin(t * 3.0) * 2)
            glow = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
            pygame.draw.circle(glow, (255, 206, 86, 58), (r, r), r)
            screen.blit(glow, (x - r, y - 17 - r))

    def _draw_fence_line(self, screen, iso, x1, y1, x2, y2, posts=5):
        pts = []
        post_h = 14
        for i in range(posts + 1):
            f = i / posts
            px, py = iso(x1 + (x2 - x1) * f, y1 + (y2 - y1) * f)
            pts.append((px, py))
        for rail_z in (5, 11):
            rpts = [(p[0], p[1] - rail_z) for p in pts]
            pygame.draw.lines(screen, WOOD_DARK, False, [(p[0], p[1] + 1) for p in rpts], 3)
            pygame.draw.lines(screen, WOOD_RAIL, False, rpts, 2)
        for px, py in pts:
            pygame.draw.line(screen, WOOD_DARK, (px, py + 1), (px, py - post_h), 4)
            pygame.draw.line(screen, WOOD_POST, (px, py), (px, py - post_h + 1), 2)

    def _draw_bush(self, screen, pos, r, colors):
        x, y = int(pos[0]), int(pos[1])
        r = max(5, int(r))
        pygame.draw.circle(screen, colors[0], (x, y), r)
        pygame.draw.circle(screen, colors[1], (x - r // 3, y - r // 3), int(r * 0.78))
        pygame.draw.circle(screen, colors[2], (x + r // 3, y - r // 4), int(r * 0.65))

    def _draw_rock(self, screen, pos, r):
        x, y = int(pos[0]), int(pos[1])
        r = max(5, int(r))
        pts = [(x - r, y), (x - r * 0.5, y - r * 0.75), (x + r * 0.4, y - r * 0.6), (x + r, y + r * 0.1), (x, y + r * 0.35)]
        pygame.draw.polygon(screen, (124, 126, 130), pts)
        pygame.draw.polygon(screen, (162, 164, 168), pts[:4])
        pygame.draw.polygon(screen, (66, 68, 72), pts, 1)

    def _draw_hay_bale(self, screen, pos, r):
        x, y = int(pos[0]), int(pos[1])
        r = max(7, int(r))
        pts = [(x - r * 0.7, y + r * 0.2), (x - r * 0.4, y - r * 1.0), (x + r * 0.4, y - r * 1.0), (x + r * 0.7, y + r * 0.2)]
        pygame.draw.polygon(screen, (216, 174, 72), pts)
        pygame.draw.line(screen, (148, 108, 42), (x - r * 0.5, y - r * 0.35), (x + r * 0.5, y - r * 0.35), 2)
        pygame.draw.polygon(screen, (112, 82, 34), pts, 1)

    def _draw_cart(self, screen, pos, r):
        x, y = int(pos[0]), int(pos[1])
        r = max(9, int(r))
        pygame.draw.circle(screen, (72, 48, 30), (x - r // 3, y + r // 4), max(4, r // 3), 2)
        body = pygame.Rect(x - r, y - r * 0.6, int(r * 1.8), int(r * 0.85))
        pygame.draw.rect(screen, (132, 92, 54), body, border_radius=2)
        pygame.draw.rect(screen, (72, 48, 30), body, 1, border_radius=2)
        pygame.draw.rect(screen, (226, 184, 78), (body.x + 3, body.y - 3, body.width - 6, 5), border_radius=2)
