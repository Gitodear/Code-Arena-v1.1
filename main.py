import sys
import pygame

from game.assets import assets
from game.audio import sfx
from game.storage import save_game, load_game, delete_save
from game.progression import (
    Progression, CROP_CATALOG, CROP_ORDER, TECH_BRANCHES, BIOMES, medal_for_score,
)
from game.world import World
from game.player import Player
from game.api import GameAPI
from game.runtime import ScriptRuntime
from game.editor import CodeEditor
from game.button import Button
from game.render_farm import IsometricFarmRenderer
from game.presets import PRESETS, DEFAULT_CODE

WIDTH, HEIGHT = 1280, 760
STUDIO_W = 540
FARM_WIDTH = WIDTH - STUDIO_W
STUDIO_X = FARM_WIDTH
RENDER_FPS = 60
MAX_LOG_LINES = 6

PANEL_BG = (19, 22, 28)
PANEL_BORDER = (44, 50, 62)
CARD_BG = (28, 32, 40)
CARD_HOVER = (36, 42, 52)
TEXT_MAIN = (232, 236, 244)
TEXT_MUTED = (146, 156, 172)
GOLD_COLOR = (252, 214, 92)
GREEN_ACCENT = (74, 194, 118)
BLUE_ACCENT = (86, 158, 236)

API_DOC_ITEMS = [
    ("Core & Reactive World (Unlocked)", None, [
        ("api.move(dx, dy)", "Move 1 tile (-1, 0, or 1)."),
        ("api.harvest()", "Harvest ripe/golden crop or clear weed!"),
        ("api.plant()", "Plant seed (default: best price, or pass name)."),
        ("api.can_harvest()", "True if current tile has ripe crop or weed."),
        ("api.can_plant()", "True if current tile is empty & weed-free."),
        ("api.get_hot_crop()", "Currently surging 2.2x Market Boom crop!"),
        ("api.get_price(crop)", "Live market Gold price for a crop."),
        ("api.get_weather()", "Returns 'sunny', 'rain', 'dusk', 'heatwave', 'storm'."),
        ("api.get_server_task()", "Shared Server Task dict (crop, progress, target)."),
        ("api.find_golden()", "(x, y) of active 5x Golden Crop or None."),
        ("api.find_crow()", "(x, y) of raiding Crow or None."),
        ("api.shoo()", "Scare away raiding Crow (+15g bonus!)."),
        ("api.get_order()", "Active Market Order dict (requirements/progress)."),
        ("api.get_pos()", "Current (x, y) tuple."),
        ("api.get_world_size()", "Current island width (4 to 12)."),
        ("api.get_gold()", "Current Gold balance."),
        ("api.get_gpm()", "Live Gold-per-minute efficiency rate."),
        ("api.can_buy(id)", "True if Tech Tree node is affordable."),
        ("api.buy_upgrade(id)", "Auto-buy Tech Tree upgrade from code!"),
    ]),
    ("Smart Sensors (Tech Tree)", "smart_sense", [
        ("api.get_crop()", "Crop name on current tile or None."),
        ("api.get_growth()", "Growth progress 0.0 to 1.0."),
        ("api.get_fertility()", "Soil fertility 0.5..1.5 (rotate crops!)."),
        ("api.get_last_crop()", "Previous crop on this tile (for rotation)."),
        ("api.is_watered()", "True if current tile is watered."),
        ("api.scan_farm()", "List of tile dicts for smart logic."),
    ]),
    ("Irrigation Logic (Tech Tree)", "irrigation", [
        ("api.water()", "Water tile: 2.5x-3x growth + Thirsty bonus!"),
    ]),
    ("Auto-Pathfinding (Tech Tree)", "auto_nav", [
        ("api.move_to(x, y)", "Walk directly to (x, y) in 1 line."),
        ("api.find_ready()", "Nearest ripe crop (x, y) or None."),
        ("api.find_empty()", "Nearest empty tile (x, y) or None."),
    ]),
    ("3x3 Batch Commands (Tech Tree)", "area_tools", [
        ("api.harvest_area()", "Harvest 3x3 patch in 1 action!"),
        ("api.plant_area()", "Plant 3x3 patch in 1 action!"),
        ("api.water_area()", "Water 3x3 patch in 1 action!"),
    ]),
]


def draw_hud_pill(screen, rect, bg=(20, 24, 31, 222), border=(56, 64, 78)):
    surf = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(surf, bg, (0, 0, rect.width, rect.height), border_radius=10)
    pygame.draw.rect(surf, border, (0, 0, rect.width, rect.height), 1, border_radius=10)
    screen.blit(surf, rect.topleft)


def main():
    pygame.init()
    win_w, win_h = WIDTH, HEIGHT
    fullscreen = False
    screen = pygame.display.set_mode((win_w, win_h), pygame.RESIZABLE)
    pygame.display.set_caption("Code Arena — 3D Isometric Farm Studio")
    pygame.key.start_text_input()
    pygame.key.set_repeat(320, 32)
    clock = pygame.time.Clock()

    code_font = pygame.font.SysFont("consolas,menlo,dejavusansmono,monospace", 14)
    ui_font = pygame.font.SysFont("segoeui,arial,sans-serif", 14)
    ui_bold = pygame.font.SysFont("segoeui,arial,sans-serif", 14, bold=True)
    title_font = pygame.font.SysFont("segoeui,arial,sans-serif", 17, bold=True)
    hero_font = pygame.font.SysFont("segoeui,arial,sans-serif", 42, bold=True)
    small_font = pygame.font.SysFont("segoeui,arial,sans-serif", 12)
    mono_small = pygame.font.SysFont("consolas,menlo,dejavusansmono,monospace", 12)

    assets.load()

    progression = Progression()
    world = World(progression)
    saved_code = load_game(progression, world)
    player = Player(0, 0)
    api = GameAPI(world, player)
    runtime = ScriptRuntime(api)
    renderer = IsometricFarmRenderer()

    tabs = [("code", "Code"), ("upgrades", "Shop"), ("api", "API Docs"), ("presets", "Presets")]
    active_tab = "code"
    shop_subtab = "seeds"  # "seeds" or "tech"

    editor = CodeEditor(STUDIO_X + 16, 104, STUDIO_W - 32, 502, code_font, saved_code or DEFAULT_CODE)
    run_btn = Button(0, 0, 92, 34, "Run (F5)", (42, 146, 82))
    pause_btn = Button(0, 0, 82, 34, "Pause", (166, 126, 44))
    step_btn = Button(0, 0, 92, 34, "Step F10", (64, 114, 178))
    stop_btn = Button(0, 0, 84, 34, "Stop Esc", (164, 62, 62))
    speed_btn = Button(0, 0, 58, 34, "1x", (52, 62, 82))
    reset_btn = Button(0, 0, 70, 34, "Reset", (56, 64, 78))
    clear_log_btn = Button(0, 0, 60, 22, "Clear", (44, 50, 62))

    sfx_btn = Button(0, 0, 66, 26, "SFX", (38, 66, 56))
    bgm_btn = Button(0, 0, 66, 26, "BGM", (38, 66, 56))
    sprint_btn = Button(0, 0, 94, 26, "60s Sprint", (134, 86, 38))
    cam_reset_btn = Button(0, 0, 80, 26, "Reset Cam", (44, 54, 70))

    show_title = True
    demo_mode = False
    demo_timer = 0.0
    play_btn = Button(0, 0, 250, 46, "Continue Farming" if saved_code else "Play & Watch Demo", (44, 152, 86))
    demo_replay_btn = Button(0, 0, 180, 34, "Watch Intro Demo", (56, 98, 152))
    new_save_btn = Button(0, 0, 180, 34, "Start Fresh Farm", (54, 62, 78))
    skip_demo_btn = Button(0, 0, 130, 34, "Skip Demo ->", (56, 72, 98))

    tab_rects = {}

    def compute_layout(w, h):
        studio_w = min(560, max(480, int(w * 0.42)))
        farm_w = max(420, w - studio_w)
        sx = farm_w
        tab_w = (studio_w - 32 - 18) // 4
        for idx, (tid, _lbl) in enumerate(tabs):
            tab_rects[tid] = pygame.Rect(sx + 16 + idx * (tab_w + 6), 14, tab_w, 34)

        by = 60
        run_btn.rect.topleft = (sx + 16, by)
        pause_btn.rect.topleft = (sx + 114, by)
        step_btn.rect.topleft = (sx + 202, by)
        stop_btn.rect.topleft = (sx + 300, by)
        speed_btn.rect.topleft = (sx + 390, by)
        reset_btn.rect.topleft = (sx + 454, by)

        con_h = 134
        editor.rect = pygame.Rect(sx + 16, 104, studio_w - 32, max(200, h - 104 - con_h - 22))
        clear_log_btn.rect.topleft = (sx + studio_w - 76, editor.rect.bottom + 14)

        sfx_btn.rect.topleft = (farm_w - 84, 80)
        bgm_btn.rect.topleft = (farm_w - 156, 80)
        sprint_btn.rect.topleft = (farm_w - 256, 80)
        cam_reset_btn.rect.topleft = (farm_w - 342, 80)

        play_btn.rect.topleft = (w // 2 - 125, h // 2 + 34)
        demo_replay_btn.rect.topleft = (w // 2 - 190, h // 2 + 92)
        new_save_btn.rect.topleft = (w // 2 + 10, h // 2 + 92)
        skip_demo_btn.rect.topleft = (w - 156, h - 56)
        return farm_w, sx, studio_w

    farm_w, studio_x, studio_w = compute_layout(win_w, win_h)

    log_lines = [
        "> Loaded saved farm & code!" if saved_code else "> Welcome to Code Arena! Everything runs 100% by YOUR code.",
        "> Tip: Harvest 5 crops via code to open the Seed Shop!",
    ]
    upgrade_scroll = 0
    api_scroll = 0
    preset_scroll = 0
    action_timer = 0.0
    paused = False
    speed_mult = 1.0
    last_orders_completed = progression.orders_completed
    dragging_cam = False
    last_drag_pos = (0, 0)

    def add_log(msg):
        for part in str(msg).splitlines() or [""]:
            log_lines.append(part)
        del log_lines[:-MAX_LOG_LINES]

    def do_save():
        save_game(progression, world, editor.get_code())

    def run_code():
        nonlocal paused
        paused = False
        pause_btn.text = "Pause"
        runtime.stop()
        if runtime.start(editor.get_code()):
            add_log("> Bot started.")

    def toggle_pause():
        nonlocal paused
        if not runtime.running:
            return
        paused = not paused
        pause_btn.text = "Resume" if paused else "Pause"
        add_log("> Paused (press F10 to Step)." if paused else "> Resumed.")

    def step_once():
        nonlocal paused
        if not runtime.running:
            if runtime.start(editor.get_code()):
                paused = True
                pause_btn.text = "Resume"
                add_log("> Started in Step Mode (F10).")
            return
        paused = True
        pause_btn.text = "Resume"
        api.process_pending()

    def stop_code():
        nonlocal paused
        paused = False
        pause_btn.text = "Pause"
        if runtime.stop():
            add_log("> Bot stopped.")

    def cycle_speed():
        nonlocal speed_mult
        speed_mult = 2.0 if speed_mult == 1.0 else (4.0 if speed_mult == 2.0 else 1.0)
        speed_btn.text = f"{int(speed_mult)}x"

    def reset_farm_progress():
        stop_code()
        delete_save()
        progression.reset()
        world.reset_tiles()
        player.reset()
        renderer.reset_camera()
        add_log("> Fresh farm started! Progress reset.")

    upgrade_buy_rects = []
    seed_buy_rects = []
    merchant_buy_rects = []
    shop_sub_rects = {}
    biome_rects = []
    preset_load_rects = []
    api_insert_rects = []

    def start_demo():
        nonlocal show_title, demo_mode, demo_timer
        show_title = False
        demo_mode = True
        demo_timer = 0.0
        renderer.target_zoom = 1.28
        renderer.pan_x = -40.0
        renderer.pan_y = -20.0
        runtime.start(DEFAULT_CODE)

    def end_demo():
        nonlocal demo_mode
        demo_mode = False
        progression.seen_demo = True
        runtime.stop()
        renderer.reset_camera()
        add_log("> Demo finished! It's all yours now — edit your code & press F5!")
        do_save()

    running = True
    while running:
        dt = min(0.05, clock.tick(RENDER_FPS) / 1000.0)
        mouse_pos = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.VIDEORESIZE and not fullscreen:
                win_w, win_h = max(1080, event.w), max(680, event.h)
                screen = pygame.display.set_mode((win_w, win_h), pygame.RESIZABLE)
                farm_w, studio_x, studio_w = compute_layout(win_w, win_h)
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
                fullscreen = not fullscreen
                if fullscreen:
                    screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
                else:
                    screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)
                win_w, win_h = screen.get_size()
                farm_w, studio_x, studio_w = compute_layout(win_w, win_h)
            elif show_title:
                if event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    if not progression.seen_demo:
                        start_demo()
                    else:
                        show_title = False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if play_btn.is_clicked(event.pos):
                        if not progression.seen_demo:
                            start_demo()
                        else:
                            show_title = False
                    elif demo_replay_btn.is_clicked(event.pos):
                        start_demo()
                    elif saved_code and new_save_btn.is_clicked(event.pos):
                        reset_farm_progress()
                        editor.set_code(DEFAULT_CODE)
                        start_demo()
                continue
            elif demo_mode:
                if (event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_SPACE, pygame.K_RETURN)) or (
                    event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and skip_demo_btn.is_clicked(event.pos)
                ):
                    end_demo()
                continue
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_F5:
                run_code()
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_F6:
                toggle_pause()
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_F10:
                step_once()
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                stop_code()
            elif event.type == pygame.MOUSEWHEEL:
                if mouse_pos[0] < farm_w:
                    renderer.adjust_zoom(event.y * 0.12)
                elif active_tab == "code":
                    editor.handle_event(event)
                elif active_tab == "upgrades":
                    upgrade_scroll = max(0, min(900, upgrade_scroll - event.y * 36))
                elif active_tab == "api":
                    api_scroll = max(0, min(800, api_scroll - event.y * 36))
                elif active_tab == "presets":
                    preset_scroll = max(0, min(320, preset_scroll - event.y * 36))
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button in (2, 3) and mouse_pos[0] < farm_w:
                dragging_cam = True
                last_drag_pos = event.pos
            elif event.type == pygame.MOUSEBUTTONUP and event.button in (2, 3):
                dragging_cam = False
            elif event.type == pygame.MOUSEMOTION and dragging_cam:
                renderer.pan(event.pos[0] - last_drag_pos[0], event.pos[1] - last_drag_pos[1])
                last_drag_pos = event.pos
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if sfx_btn.is_clicked(event.pos):
                    on = sfx.toggle()
                    sfx_btn.color = (38, 66, 56) if on else (52, 54, 62)
                    continue
                if bgm_btn.is_clicked(event.pos):
                    on = sfx.toggle_bgm()
                    bgm_btn.color = (38, 66, 56) if on else (52, 54, 62)
                    continue
                if sprint_btn.is_clicked(event.pos) and not progression._sprint_active:
                    progression.start_sprint(60.0)
                    add_log("* 60s Efficiency Sprint started! Optimize your code!")
                    continue
                if (abs(renderer.target_zoom - 1.0) > 0.02 or abs(renderer.pan_x) > 1 or abs(renderer.pan_y) > 1) and cam_reset_btn.is_clicked(event.pos):
                    renderer.reset_camera()
                    continue

                # 100% Code-Only mode: farming actions happen strictly via code (no manual crop clicking!)
                clicked_tab = False
                for tid, rect in tab_rects.items():
                    if rect.collidepoint(event.pos):
                        if tid == "upgrades" and not progression.shop_unlocked:
                            add_log("! Shop unlocks after your bot harvests 5 crops!")
                            sfx.play("error")
                            clicked_tab = True
                            break
                        active_tab = tid
                        editor.focused = (tid == "code")
                        clicked_tab = True
                        break
                if clicked_tab:
                    continue

                if active_tab == "code":
                    if run_btn.is_clicked(event.pos):
                        run_code()
                    elif pause_btn.is_clicked(event.pos):
                        toggle_pause()
                    elif step_btn.is_clicked(event.pos):
                        step_once()
                    elif stop_btn.is_clicked(event.pos):
                        stop_code()
                    elif speed_btn.is_clicked(event.pos):
                        cycle_speed()
                    elif reset_btn.is_clicked(event.pos):
                        reset_farm_progress()
                    elif clear_log_btn.is_clicked(event.pos):
                        log_lines.clear()
                    else:
                        editor.handle_event(event)
                elif active_tab == "upgrades":
                    switched_sub = False
                    for sid, rect in shop_sub_rects.items():
                        if rect.collidepoint(event.pos):
                            shop_subtab = sid
                            upgrade_scroll = 0
                            switched_sub = True
                            break
                    if switched_sub:
                        continue
                    hit_biome = False
                    for bid, rect in biome_rects:
                        if rect.collidepoint(event.pos) and progression.biome_unlocked(bid):
                            progression.biome = bid
                            add_log(f"> Switched biome to {bid.title()}!")
                            do_save()
                            hit_biome = True
                            break
                    if hit_biome:
                        continue
                    for cid, rect in seed_buy_rects:
                        if rect.collidepoint(event.pos):
                            ok, msg = progression.buy_seed(cid)
                            add_log(("* " if ok else "! ") + msg)
                            if ok:
                                do_save()
                            else:
                                sfx.play("error")
                            break
                    for m_id, rect in merchant_buy_rects:
                        if rect.collidepoint(event.pos):
                            if m_id == "elixir" and progression.gold >= 90:
                                progression.gold -= 90
                                progression.overclock_elixir = 60.0
                                sfx.play("upgrade")
                                add_log("* Merchant Deal: 2x Overclock Elixir active for 60s!")
                            elif m_id == "festival" and progression.gold >= 120:
                                progression.gold -= 120
                                progression.festival_timer = 35.0
                                sfx.play("order")
                                add_log("* Merchant Deal: 2x Harvest Festival triggered!")
                            else:
                                sfx.play("error")
                            break
                    for upg_id, rect in upgrade_buy_rects:
                        if rect.collidepoint(event.pos):
                            ok, msg = progression.buy(upg_id, world)
                            add_log(("* " if ok else "! ") + msg)
                            if ok:
                                do_save()
                            else:
                                sfx.play("error")
                            break
                elif active_tab == "api":
                    for snippet, rect in api_insert_rects:
                        if rect.collidepoint(event.pos):
                            editor._insert(snippet)
                            active_tab = "code"
                            editor.focused = True
                            add_log(f"> Inserted {snippet}")
                            break
                elif active_tab == "presets":
                    for preset, rect in preset_load_rects:
                        if rect.collidepoint(event.pos):
                            editor.set_code(preset["code"])
                            active_tab = "code"
                            editor.focused = True
                            add_log(f"> Loaded preset: {preset['title']}")
                            break
            else:
                if active_tab == "code":
                    editor.handle_event(event)

        # --- Simulation step ---
        effective_rate = progression.tick_rate * speed_mult
        sim_dt = dt * (speed_mult if not paused else 0.0)
        world.update(sim_dt)
        player.update(dt, effective_rate)

        if not paused:
            action_interval = 1.0 / effective_rate
            action_timer += dt
            steps_this_frame = 0
            while action_timer >= action_interval and steps_this_frame < 5:
                action_timer -= action_interval
                api.process_pending()
                steps_this_frame += 1
            if action_timer > action_interval:
                action_timer = 0.0

        if progression.orders_completed > last_orders_completed:
            last_orders_completed = progression.orders_completed
            add_log(f"* Market Order completed! Total orders: {last_orders_completed}")
            do_save()

        for m_title, m_reward in progression.check_missions():
            add_log(f"* Mission Complete: {m_title} (+{m_reward}g!)")
            do_save()

        sprint_res = progression.update_sprint(dt if not paused else 0.0)
        if sprint_res is not None:
            sc, medal, is_rec = sprint_res
            rec_tag = " NEW RECORD!" if is_rec else ""
            add_log(f"* 60s Sprint Done: {sc}g — {medal} MEDAL!{rec_tag}")
            do_save()

        editor.update(dt)

        for kind, text in runtime.poll_messages():
            if kind == "err":
                sfx.play("error")
            prefix = {"err": "! ", "info": "> "}.get(kind, "")
            add_log(prefix + text)

        if demo_mode:
            demo_timer += dt
            # Smooth cinematic pan across mountains -> lake -> island
            renderer.pan_x = -40.0 + min(40.0, demo_timer * 4.0)
            renderer.pan_y = -20.0 + min(20.0, demo_timer * 2.0)
            renderer.target_zoom = 1.28 - min(0.28, demo_timer * 0.025)
            if demo_timer >= 14.0:
                end_demo()

        # ==================== DRAW ====================
        if show_title:
            full_vp = pygame.Rect(0, 0, win_w, win_h)
            renderer.draw(screen, full_vp, world, player, dt)
            dim = pygame.Surface((win_w, win_h), pygame.SRCALPHA)
            dim.fill((12, 16, 24, 130))
            screen.blit(dim, (0, 0))

            card = pygame.Rect(win_w // 2 - 270, win_h // 2 - 155, 540, 325)
            draw_hud_pill(screen, card, bg=(18, 24, 34, 238), border=(84, 122, 168))

            t_surf = hero_font.render("CODE ARENA", True, (246, 248, 252))
            screen.blit(t_surf, t_surf.get_rect(center=(win_w // 2, card.y + 48)))
            sub = ui_font.render("Alpine Lake 3D Farm  •  100% Code-Driven Automation", True, (168, 206, 246))
            screen.blit(sub, sub.get_rect(center=(win_w // 2, card.y + 88)))

            if saved_code:
                best_medal, _ = medal_for_score(progression.best_sprint)
                stats_str = f"Island {world.size}x{world.size}  |  {progression.gold}g  |  Best GPM: {progression.best_gpm}g/m  |  Sprint: {best_medal}"
            else:
                stats_str = "5 Weathers  |  10 Veggie Milestones  |  Server Tasks  |  Helper Drones"
            st_surf = small_font.render(stats_str, True, GOLD_COLOR if saved_code else TEXT_MUTED)
            screen.blit(st_surf, st_surf.get_rect(center=(win_w // 2, card.y + 124)))

            play_btn.draw(screen, title_font, mouse_pos)
            demo_replay_btn.draw(screen, small_font, mouse_pos)
            if saved_code:
                new_save_btn.draw(screen, small_font, mouse_pos)

            tip = small_font.render("No manual farming — write Python to control your farmer!  •  F11 Fullscreen", True, (132, 144, 162))
            screen.blit(tip, tip.get_rect(center=(win_w // 2, card.bottom - 22)))
            pygame.display.flip()
            continue

        if demo_mode:
            full_vp = pygame.Rect(0, 0, win_w, win_h)
            renderer.draw(screen, full_vp, world, player, dt)
            # Cinematic bottom narration card
            if demo_timer < 4.0:
                cap = "1/3  Welcome to Alpine Lake! Your 3D Farm Island, Farmhouse & Mountain Valley await."
            elif demo_timer < 9.0:
                cap = "2/3  100% CODE-DRIVEN: Watch the demo bot harvest, plant & react to 5 Weathers automatically!"
            else:
                cap = "3/3  Fulfill Server Tasks, unlock all 10 Veggies in the Shop & deploy Drones — it's all yours!"
            c_rect = pygame.Rect(win_w // 2 - 380, win_h - 84, 760, 56)
            draw_hud_pill(screen, c_rect, bg=(16, 22, 32, 236), border=GOLD_COLOR)
            csurf = ui_bold.render(cap, True, (248, 244, 220))
            screen.blit(csurf, csurf.get_rect(center=(c_rect.centerx, c_rect.y + 20)))
            bar_w = int((c_rect.width - 40) * min(1.0, demo_timer / 14.0))
            pygame.draw.rect(screen, (42, 50, 66), (c_rect.x + 20, c_rect.y + 39, c_rect.width - 40, 6), border_radius=3)
            pygame.draw.rect(screen, GOLD_COLOR, (c_rect.x + 20, c_rect.y + 39, bar_w, 6), border_radius=3)
            skip_demo_btn.draw(screen, small_font, mouse_pos)
            pygame.display.flip()
            continue

        farm_vp = pygame.Rect(0, 0, farm_w, win_h)
        hover_tile = renderer.screen_to_grid(mouse_pos[0], mouse_pos[1]) if (mouse_pos[0] < farm_w and not dragging_cam) else None
        renderer.draw(screen, farm_vp, world, player, dt, hover_tile=hover_tile, mouse_pos=mouse_pos)

        # Top HUD Pill
        hud_rect = pygame.Rect(18, 14, farm_w - 36, 56)
        draw_hud_pill(screen, hud_rect)

        gpm = progression.get_gpm()
        gold_txt = title_font.render(f"Gold: {progression.gold}g", True, GOLD_COLOR)
        gpm_txt = ui_bold.render(f"{gpm}g/min", True, (132, 224, 168))
        screen.blit(gold_txt, (hud_rect.x + 16, hud_rect.y + 7))
        screen.blit(gpm_txt, (hud_rect.x + 16 + gold_txt.get_width() + 14, hud_rect.y + 10))
        w_lbl = {
            "sunny": "SUNNY", "rain": "RAIN (Auto-Water)", "dusk": "DUSK (2x Gold)",
            "heatwave": "HEATWAVE", "storm": "STORM (Lightning!)"
        }.get(world.weather, "SUNNY")
        sub_txt = small_font.render(
            f"Harvested: {progression.total_harvested}  |  Orders: {progression.orders_completed}  |  Drones: {progression.drone_count}  |  {w_lbl}",
            True, TEXT_MUTED
        )
        screen.blit(sub_txt, (hud_rect.x + 16, hud_rect.y + 32))

        island_txt = ui_bold.render(f"Island {world.size}x{world.size}", True, (156, 224, 134))
        speed_txt = small_font.render(f"{int(effective_rate)} ops/s", True, BLUE_ACCENT)
        screen.blit(island_txt, (hud_rect.right - 204, hud_rect.y + 8))
        screen.blit(speed_txt, (hud_rect.right - 204, hud_rect.y + 30))

        if runtime.running and paused:
            st_text, st_bg, st_fg = "PAUSED", (98, 76, 30), (252, 214, 92)
        elif runtime.running:
            st_text, st_bg, st_fg = "RUNNING", (34, 96, 58), (138, 242, 174)
        else:
            st_text, st_bg, st_fg = "IDLE", (46, 52, 64), (176, 184, 198)
        st_rect = pygame.Rect(hud_rect.right - 96, hud_rect.y + 14, 82, 28)
        pygame.draw.rect(screen, st_bg, st_rect, border_radius=14)
        st_surf = small_font.render(st_text, True, st_fg)
        screen.blit(st_surf, st_surf.get_rect(center=st_rect.center))

        # Market Order + Hot Crop Ticker Row
        order = progression.active_order
        order_rect = pygame.Rect(18, 78, 300, 34)
        draw_hud_pill(screen, order_rect, bg=(22, 28, 38, 224), border=(72, 92, 122))
        ox = order_rect.x + 10
        otitle = small_font.render(f"ORD #{order['id']}:", True, GOLD_COLOR)
        screen.blit(otitle, (ox, order_rect.y + 9))
        ox += otitle.get_width() + 8
        for cid, need in order["requirements"].items():
            cur = order["progress"].get(cid, 0)
            icon = assets.get_crop(cid, 20)
            if icon:
                screen.blit(icon, (ox, order_rect.y + 7))
                ox += icon.get_width() + 3
            pcol = GREEN_ACCENT if cur >= need else TEXT_MAIN
            ptxt = small_font.render(f"{cur}/{need}", True, pcol)
            screen.blit(ptxt, (ox, order_rect.y + 9))
            ox += ptxt.get_width() + 10
        rew_txt = small_font.render(f"+{order['reward']}g", True, GOLD_COLOR)
        screen.blit(rew_txt, (order_rect.right - rew_txt.get_width() - 10, order_rect.y + 9))

        # Live Hot Crop 2.2x Ticker Pill
        hot_id = progression.hot_crop
        hot_price = progression.get_price(hot_id)
        hot_rect = pygame.Rect(326, 78, 174, 34)
        draw_hud_pill(screen, hot_rect, bg=(54, 32, 22, 228), border=(218, 134, 62))
        hicon = assets.get_crop(hot_id, 20)
        hx = hot_rect.x + 10
        if hicon:
            screen.blit(hicon, (hx, hot_rect.y + 7))
            hx += hicon.get_width() + 6
        htxt = small_font.render(f"HOT 2.2x: {hot_price}g ({int(progression.market_timer)}s)", True, (255, 208, 118))
        screen.blit(htxt, (hx, hot_rect.y + 9))

        # Utility buttons (right of HUD)
        sfx_btn.draw(screen, small_font, mouse_pos)
        bgm_btn.draw(screen, small_font, mouse_pos)
        if progression._sprint_active:
            sp_rect = pygame.Rect(farm_w - 296, 114, 140, 26)
            draw_hud_pill(screen, sp_rect, bg=(88, 54, 22, 232), border=GOLD_COLOR)
            sp_txt = small_font.render(f"SPRINT {int(progression._sprint_left)}s | {progression._sprint_gold}g", True, GOLD_COLOR)
            screen.blit(sp_txt, sp_txt.get_rect(center=sp_rect.center))
        else:
            sprint_btn.draw(screen, small_font, mouse_pos)
        if abs(renderer.target_zoom - 1.0) > 0.02 or abs(renderer.pan_x) > 1 or abs(renderer.pan_y) > 1:
            cam_reset_btn.draw(screen, small_font, mouse_pos)

        # Active Mission Pill + Shared Server Task Pill
        mission = progression.current_mission()
        if mission is not None:
            m_rect = pygame.Rect(18, 118, 390, 26)
            draw_hud_pill(screen, m_rect, bg=(22, 34, 30, 212), border=(66, 124, 90))
            m_txt = small_font.render(f"MISSION: {mission['title']} — {mission['desc']} (+{mission['reward']}g)", True, (166, 236, 188))
            screen.blit(m_txt, (m_rect.x + 10, m_rect.y + 5))

        stask = progression.server_task
        st_rect2 = pygame.Rect(18, 148 if mission else 118, 320, 26)
        draw_hud_pill(screen, st_rect2, bg=(26, 24, 42, 218), border=(114, 96, 184))
        st_lbl = f"SERVER TASK #{stask['id']}: {CROP_CATALOG[stask['crop']].label} {stask['progress']}/{stask['target']} -> 2x Festival!"
        screen.blit(small_font.render(st_lbl, True, (206, 188, 255)), (st_rect2.x + 10, st_rect2.y + 5))

        # Live World Event Toast Banner (above inventory bar)
        if world.event_banner_timer > 0 and world.event_banner:
            eb_surf = ui_bold.render(world.event_banner, True, (255, 236, 150))
            eb_w = eb_surf.get_width() + 28
            eb_rect = pygame.Rect(farm_w // 2 - eb_w // 2, win_h - 104, eb_w, 30)
            draw_hud_pill(screen, eb_rect, bg=(34, 28, 18, 234), border=GOLD_COLOR)
            screen.blit(eb_surf, eb_surf.get_rect(center=eb_rect.center))

        # Bottom Crop Inventory Bar
        bar_rect = pygame.Rect(18, win_h - 66, farm_w - 36, 52)
        draw_hud_pill(screen, bar_rect)
        slot_w = (bar_rect.width - 20) // len(CROP_ORDER)
        for idx, cid in enumerate(CROP_ORDER):
            unlocked = cid in progression.unlocked_crops
            cx = bar_rect.x + 10 + idx * slot_w + slot_w // 2
            if cid == progression.hot_crop and unlocked:
                pygame.draw.rect(screen, (96, 56, 24), (cx - slot_w // 2 + 2, bar_rect.y + 3, slot_w - 4, 46), border_radius=6)
            icon = assets.get_crop(cid, 25)
            if icon is not None:
                if not unlocked:
                    dim = icon.copy()
                    dim.set_alpha(52)
                    screen.blit(dim, dim.get_rect(center=(cx, bar_rect.y + 20)))
                else:
                    screen.blit(icon, icon.get_rect(center=(cx, bar_rect.y + 20)))
            cnt = progression.inventory.get(cid, 0)
            lbl = f"{cnt}" if unlocked else "lock"
            lcol = GOLD_COLOR if (cid == progression.hot_crop and unlocked) else (TEXT_MAIN if unlocked else (88, 96, 110))
            lsurf = small_font.render(lbl, True, lcol)
            screen.blit(lsurf, lsurf.get_rect(center=(cx, bar_rect.y + 41)))

        # ==================== RIGHT STUDIO PANEL ====================
        pygame.draw.rect(screen, PANEL_BG, (studio_x, 0, studio_w, win_h))
        pygame.draw.line(screen, PANEL_BORDER, (studio_x, 0), (studio_x, win_h), 2)

        affordable_count = sum(1 for u in progression.list_upgrades() if progression.can_buy(u["id"]))

        for tid, label in tabs:
            rect = tab_rects[tid]
            is_active = (tid == active_tab)
            bg = (36, 44, 58) if is_active else (24, 28, 36)
            border = BLUE_ACCENT if is_active else (44, 50, 62)
            pygame.draw.rect(screen, bg, rect, border_radius=7)
            pygame.draw.rect(screen, border, rect, 1, border_radius=7)
            tsurf = ui_bold.render(label, True, TEXT_MAIN if is_active else TEXT_MUTED)
            screen.blit(tsurf, tsurf.get_rect(center=rect.center))
            if tid == "upgrades" and affordable_count > 0:
                pygame.draw.circle(screen, GOLD_COLOR, (rect.right - 10, rect.y + 10), 5)

        # ---- TAB: CODE ----
        if active_tab == "code":
            pause_btn.enabled = runtime.running
            run_btn.draw(screen, ui_bold, mouse_pos)
            pause_btn.draw(screen, ui_font, mouse_pos)
            step_btn.draw(screen, ui_font, mouse_pos)
            stop_btn.draw(screen, ui_bold, mouse_pos)
            speed_btn.draw(screen, ui_bold, mouse_pos)
            reset_btn.draw(screen, small_font, mouse_pos)

            editor.draw(screen, executing_line=runtime.current_line if runtime.running else None)

            con_rect = pygame.Rect(studio_x + 16, editor.rect.bottom + 10, studio_w - 32, win_h - editor.rect.bottom - 22)
            pygame.draw.rect(screen, (15, 18, 23), con_rect, border_radius=8)
            pygame.draw.rect(screen, PANEL_BORDER, con_rect, 1, border_radius=8)
            screen.blit(small_font.render("CONSOLE OUTPUT  (F11 Fullscreen | Scroll Zoom | Click Crow/Golden!)", True, TEXT_MUTED), (con_rect.x + 12, con_rect.y + 6))
            clear_log_btn.draw(screen, small_font, mouse_pos)

            ly = con_rect.y + 26
            for line in log_lines:
                if line.startswith("!"):
                    lcol = (248, 124, 124)
                elif line.startswith("*"):
                    lcol = GOLD_COLOR
                elif line.startswith(">"):
                    lcol = (126, 212, 160)
                else:
                    lcol = (205, 212, 224)
                txt = line if len(line) <= 64 else line[:61] + "..."
                screen.blit(mono_small.render(txt, True, lcol), (con_rect.x + 12, ly))
                ly += 17

        # ---- TAB: PROGRESSIVE SHOP (SEED MARKET + 3-BRANCH TECH TREE + MERCHANT BOAT) ----
        elif active_tab == "upgrades":
            upgrade_buy_rects = []
            seed_buy_rects = []
            merchant_buy_rects = []
            biome_rects = []
            area = pygame.Rect(studio_x + 16, 60, studio_w - 32, win_h - 76)

            # Sub-tabs: Seed Market | Tech Tree
            sub_w = (area.width - 8) // 2
            shop_sub_rects = {
                "seeds": pygame.Rect(area.x, area.y, sub_w, 30),
                "tech":  pygame.Rect(area.x + sub_w + 8, area.y, sub_w, 30),
            }
            for sid, slbl in (("seeds", "Seed Market (10 Veggies)"), ("tech", "Tech Tree & Biomes")):
                sr = shop_sub_rects[sid]
                is_s = (shop_subtab == sid)
                pygame.draw.rect(screen, (42, 62, 86) if is_s else (26, 30, 38), sr, border_radius=6)
                pygame.draw.rect(screen, GOLD_COLOR if is_s else (48, 54, 66), sr, 1, border_radius=6)
                ss = small_font.render(slbl, True, TEXT_MAIN if is_s else TEXT_MUTED)
                screen.blit(ss, ss.get_rect(center=sr.center))

            list_rect = pygame.Rect(area.x, area.y + 38, area.width, area.height - 38)
            clip_prev = screen.get_clip()
            screen.set_clip(list_rect)
            cy = list_rect.y - upgrade_scroll

            # Travelling Merchant Boat flash deals when docked!
            if world.merchant_timer > 0:
                mcard = pygame.Rect(list_rect.x, cy, list_rect.width - 4, 58)
                pygame.draw.rect(screen, (52, 38, 22), mcard, border_radius=8)
                pygame.draw.rect(screen, GOLD_COLOR, mcard, 1, border_radius=8)
                screen.blit(ui_bold.render(f"MERCHANT BOAT ({int(world.merchant_timer)}s left!)", True, GOLD_COLOR), (mcard.x + 10, mcard.y + 6))
                b1 = pygame.Rect(mcard.x + 10, mcard.y + 28, 185, 24)
                b2 = pygame.Rect(mcard.x + 205, mcard.y + 28, 195, 24)
                pygame.draw.rect(screen, (44, 128, 86) if progression.gold >= 90 else (44, 48, 56), b1, border_radius=5)
                pygame.draw.rect(screen, (146, 92, 38) if progression.gold >= 120 else (44, 48, 56), b2, border_radius=5)
                screen.blit(small_font.render("2x Speed Elixir (90g)", True, TEXT_MAIN), b1.move(10, 4))
                screen.blit(small_font.render("2x Festival Boost (120g)", True, TEXT_MAIN), b2.move(10, 4))
                if list_rect.colliderect(b1):
                    merchant_buy_rects.append(("elixir", b1))
                if list_rect.colliderect(b2):
                    merchant_buy_rects.append(("festival", b2))
                cy += 66

            if shop_subtab == "seeds":
                for cid in CROP_ORDER:
                    spec = CROP_CATALOG[cid]
                    owned = cid in progression.unlocked_crops
                    met, m_prog = progression.seed_milestone_status(cid)
                    card = pygame.Rect(list_rect.x, cy, list_rect.width - 4, 68)
                    pygame.draw.rect(screen, CARD_BG, card, border_radius=8)
                    pygame.draw.rect(screen, GREEN_ACCENT if owned else (GOLD_COLOR if met else (48, 54, 66)), card, 1, border_radius=8)

                    icon = assets.get_crop(cid, 38)
                    if icon:
                        screen.blit(icon, icon.get_rect(center=(card.x + 28, card.centery)))
                    live_p = progression.get_price(cid)
                    screen.blit(ui_bold.render(f"T{spec.tier} {spec.label}  ({live_p}g)", True, TEXT_MAIN), (card.x + 56, card.y + 8))
                    screen.blit(small_font.render(spec.trait_desc, True, TEXT_MUTED), (card.x + 56, card.y + 28))
                    m_col = GREEN_ACCENT if (owned or met) else (228, 174, 102)
                    screen.blit(small_font.render(f"Milestone: {m_prog}", True, m_col), (card.x + 56, card.y + 46))

                    btn_rect = pygame.Rect(card.right - 96, card.y + 17, 84, 34)
                    if owned:
                        pygame.draw.rect(screen, (36, 62, 46), btn_rect, border_radius=6)
                        lbl = small_font.render("UNLOCKED", True, (132, 224, 162))
                    elif met and progression.gold >= spec.unlock_cost:
                        pygame.draw.rect(screen, (44, 148, 84), btn_rect, border_radius=6)
                        lbl = ui_bold.render(f"{spec.unlock_cost}g", True, (255, 255, 255))
                        if list_rect.colliderect(btn_rect):
                            seed_buy_rects.append((cid, btn_rect))
                    else:
                        pygame.draw.rect(screen, (44, 48, 58), btn_rect, border_radius=6)
                        lbl = small_font.render(f"{spec.unlock_cost}g" if met else "LOCKED", True, (130, 136, 148))
                    screen.blit(lbl, lbl.get_rect(center=btn_rect.center))
                    cy += 76
            else:
                # Biome switcher bar
                bw = (list_rect.width - 16) // 3
                for idx, (bid, blabel, bdesc, _) in enumerate(BIOMES):
                    br = pygame.Rect(list_rect.x + idx * (bw + 6), cy, bw, 36)
                    unlocked_b = progression.biome_unlocked(bid)
                    is_cur = (progression.biome == bid)
                    bg = (42, 68, 56) if is_cur else ((30, 36, 46) if unlocked_b else (22, 25, 31))
                    bd = GREEN_ACCENT if is_cur else ((66, 78, 96) if unlocked_b else (40, 44, 52))
                    pygame.draw.rect(screen, bg, br, border_radius=7)
                    pygame.draw.rect(screen, bd, br, 1, border_radius=7)
                    screen.blit(small_font.render(blabel, True, TEXT_MAIN if unlocked_b else (92, 98, 110)), (br.x + 8, br.y + 3))
                    screen.blit(small_font.render("ACTIVE" if is_cur else ("Select" if unlocked_b else bdesc[:18]), True, GOLD_COLOR if is_cur else TEXT_MUTED), (br.x + 8, br.y + 18))
                    if list_rect.colliderect(br):
                        biome_rects.append((bid, br))
                cy += 46

                cat_colors = {"land": GREEN_ACCENT, "code": BLUE_ACCENT, "seeds": GOLD_COLOR}
                for branch_name, branch_cat, node_ids in TECH_BRANCHES:
                    accent = cat_colors[branch_cat]
                    screen.blit(ui_bold.render(f"=== {branch_name.upper()} ===", True, accent), (list_rect.x + 4, cy))
                    cy += 24
                    for idx, uid in enumerate(node_ids):
                        upg = progression.get_upgrade_info(uid)
                        card = pygame.Rect(list_rect.x + 18, cy, list_rect.width - 22, 68)
                        dot_x, dot_y = list_rect.x + 8, card.centery
                        if idx > 0:
                            pygame.draw.line(screen, accent if upg["maxed"] else (58, 66, 80), (dot_x, dot_y - 76), (dot_x, dot_y), 2)
                        pygame.draw.circle(screen, accent if upg["maxed"] else (72, 82, 98), (dot_x, dot_y), 5)
                        pygame.draw.line(screen, accent if upg["maxed"] else (58, 66, 80), (dot_x + 4, dot_y), (card.x, dot_y), 2)

                        hovered = card.collidepoint(mouse_pos) and list_rect.collidepoint(mouse_pos)
                        pygame.draw.rect(screen, CARD_HOVER if hovered else CARD_BG, card, border_radius=8)
                        pygame.draw.rect(screen, accent if upg["maxed"] else (48, 55, 68), card, 1, border_radius=8)

                        screen.blit(ui_bold.render(upg["title"], True, TEXT_MAIN), (card.x + 12, card.y + 8))
                        screen.blit(small_font.render(upg["desc"], True, TEXT_MUTED), (card.x + 12, card.y + 29))
                        screen.blit(mono_small.render(f"api.buy_upgrade(\"{upg['id']}\")", True, (112, 134, 162)), (card.x + 12, card.y + 47))

                        btn_rect = pygame.Rect(card.right - 96, card.y + 17, 84, 34)
                        if upg["maxed"]:
                            pygame.draw.rect(screen, (36, 62, 46), btn_rect, border_radius=6)
                            lbl = small_font.render("OWNED", True, (132, 224, 162))
                        elif progression.gold >= upg["cost"]:
                            pygame.draw.rect(screen, (44, 148, 84), btn_rect, border_radius=6)
                            lbl = ui_bold.render(f"{upg['cost']}g", True, (255, 255, 255))
                            if list_rect.colliderect(btn_rect):
                                upgrade_buy_rects.append((upg["id"], btn_rect))
                        else:
                            pygame.draw.rect(screen, (44, 48, 58), btn_rect, border_radius=6)
                            lbl = ui_font.render(f"{upg['cost']}g", True, (130, 136, 148))
                        screen.blit(lbl, lbl.get_rect(center=btn_rect.center))
                        cy += 76
                    cy += 12

            screen.set_clip(clip_prev)

        # ---- TAB: API DOCS ----
        elif active_tab == "api":
            api_insert_rects = []
            area = pygame.Rect(studio_x + 16, 60, studio_w - 32, win_h - 76)
            screen.blit(small_font.render("Click any unlocked command to insert it into your code!", True, TEXT_MUTED), (area.x, area.y))
            list_rect = pygame.Rect(area.x, area.y + 22, area.width, area.height - 22)
            clip_prev = screen.get_clip()
            screen.set_clip(list_rect)

            cy = list_rect.y - api_scroll
            for section_title, req_ability, items in API_DOC_ITEMS:
                unlocked = (req_ability is None) or progression.has_ability(req_ability)
                badge = "UNLOCKED" if unlocked else "LOCKED"
                scol = GREEN_ACCENT if unlocked else (168, 120, 108)
                screen.blit(ui_bold.render(f"{section_title}  [{badge}]", True, scol), (list_rect.x, cy))
                cy += 24
                for sig, desc in items:
                    row = pygame.Rect(list_rect.x, cy, list_rect.width - 4, 34)
                    hovered = unlocked and row.collidepoint(mouse_pos) and list_rect.collidepoint(mouse_pos)
                    pygame.draw.rect(screen, CARD_HOVER if hovered else CARD_BG, row, border_radius=6)
                    sig_col = BLUE_ACCENT if unlocked else (98, 106, 118)
                    desc_col = TEXT_MUTED if unlocked else (82, 88, 98)
                    screen.blit(mono_small.render(sig, True, sig_col), (row.x + 10, row.y + 3))
                    screen.blit(small_font.render(desc, True, desc_col), (row.x + 10, row.y + 17))
                    if unlocked and list_rect.colliderect(row):
                        api_insert_rects.append((sig, row))
                    cy += 38
                cy += 10

            screen.set_clip(clip_prev)

        # ---- TAB: PRESETS ----
        elif active_tab == "presets":
            preset_load_rects = []
            area = pygame.Rect(studio_x + 16, 60, studio_w - 32, win_h - 76)
            screen.blit(ui_bold.render("Click Load to try a script template:", True, TEXT_MAIN), (area.x, area.y))
            list_rect = pygame.Rect(area.x, area.y + 28, area.width, area.height - 28)
            clip_prev = screen.get_clip()
            screen.set_clip(list_rect)

            cy = list_rect.y - preset_scroll
            for preset in PRESETS:
                card = pygame.Rect(list_rect.x, cy, list_rect.width - 4, 94)
                hovered = card.collidepoint(mouse_pos) and list_rect.collidepoint(mouse_pos)
                pygame.draw.rect(screen, CARD_HOVER if hovered else CARD_BG, card, border_radius=8)
                pygame.draw.rect(screen, (52, 60, 74), card, 1, border_radius=8)

                screen.blit(ui_bold.render(preset["title"], True, TEXT_MAIN), (card.x + 14, card.y + 10))
                screen.blit(small_font.render(preset["tag"], True, GOLD_COLOR), (card.x + 14, card.y + 32))
                screen.blit(small_font.render(preset["desc"], True, TEXT_MUTED), (card.x + 14, card.y + 52))

                load_rect = pygame.Rect(card.right - 96, card.y + 29, 82, 34)
                pygame.draw.rect(screen, (52, 118, 194), load_rect, border_radius=6)
                lsurf = ui_bold.render("Load", True, (255, 255, 255))
                screen.blit(lsurf, lsurf.get_rect(center=load_rect.center))
                if list_rect.colliderect(load_rect):
                    preset_load_rects.append((preset, load_rect))
                cy += 104

            screen.set_clip(clip_prev)

        pygame.display.flip()

    runtime.stop()
    do_save()
    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
