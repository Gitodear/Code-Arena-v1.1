PRESETS = [
    {
        "title": "1. Continuous Harvest & Replant",
        "tag": "Starter",
        "desc": "Loops the farm in a snake path, harvesting ripe crops & planting your best seed.",
        "code": """# Starter Loop: Harvest ripe crops & replant!
# Earn Gold -> unlock bigger land, seeds & speed!

while True:
    size = api.get_world_size()
    x, y = api.get_pos()

    # Walk back to (0, 0) at the start of each sweep
    while x > 0:
        api.move(-1, 0)
        x -= 1
    while y > 0:
        api.move(0, -1)
        y -= 1

    direction = 1
    for row in range(size):
        for col in range(size):
            if api.can_harvest():
                api.harvest()
            if api.can_plant():
                api.plant()  # plants your best veggie!
            if col < size - 1:
                api.move(direction, 0)
        if row < size - 1:
            api.move(0, 1)
        direction = -direction

    print("Gold:", api.get_gold(), "| Best:", api.get_best_crop())
""",
    },
    {
        "title": "2. Market Contract Fulfiller",
        "tag": "Smart Logic (Core)",
        "desc": "Reads api.get_order() and plants the exact veggies needed for bonus Gold!",
        "code": """# Smart Contract Bot: Reads active Market Order!
# Plants needed crops to earn huge Order Bonuses!

def next_seed():
    order = api.get_order()
    for crop, need in order["requirements"].items():
        if order["progress"][crop] < need:
            return crop
    return api.get_best_crop()

while True:
    size = api.get_world_size()
    x, y = api.get_pos()
    while x > 0:
        api.move(-1, 0)
        x -= 1
    while y > 0:
        api.move(0, -1)
        y -= 1

    direction = 1
    for row in range(size):
        for col in range(size):
            if api.can_harvest():
                api.harvest()
            if api.can_plant():
                api.plant(next_seed())
            if col < size - 1:
                api.move(direction, 0)
        if row < size - 1:
            api.move(0, 1)
        direction = -direction
""",
    },
    {
        "title": "3. Auto-Grind & Auto-Upgrade",
        "tag": "Progression",
        "desc": "Farms nonstop and automatically buys speed, land & seed upgrades!",
        "code": """# Auto-Grinder: Farms & buys upgrades automatically!
priority = [
    "speed", "expand", "seeds_t2", "smart_sense",
    "irrigation", "auto_nav", "seeds_t3", "area_tools",
    "seeds_t4", "seeds_t5",
]

while True:
    # Auto-buy any affordable upgrade
    for upg in priority:
        if api.can_buy(upg):
            if api.buy_upgrade(upg):
                print("* Bought upgrade:", upg)

    size = api.get_world_size()
    x, y = api.get_pos()
    while x > 0:
        api.move(-1, 0)
        x -= 1
    while y > 0:
        api.move(0, -1)
        y -= 1

    direction = 1
    for row in range(size):
        for col in range(size):
            if api.can_harvest():
                api.harvest()
            if api.can_plant():
                api.plant()
            if col < size - 1:
                api.move(direction, 0)
        if row < size - 1:
            api.move(0, 1)
        direction = -direction
""",
    },
    {
        "title": "4. Smart Pathfinding & Watering",
        "tag": "Needs Auto-Nav + Irrigation",
        "desc": "Jumps directly to ripe crops, plants & waters them for 2.5x growth!",
        "code": """# Smart Farmer (Needs: Auto-Nav + Irrigation)
while True:
    target = api.find_ready()
    if target is not None:
        api.move_to(target[0], target[1])
        api.harvest()
        api.plant()
        api.water()
    else:
        empty = api.find_empty()
        if empty is not None:
            api.move_to(empty[0], empty[1])
            api.plant()
            api.water()
        else:
            # Patrol center while waiting for crops to ripen
            mid = api.get_world_size() // 2
            api.move_to(mid, mid)
""",
    },
    {
        "title": "5. Turbo 3x3 Batch Sweeper",
        "tag": "Needs 3x3 Batch + Auto-Nav",
        "desc": "Covers the entire island in 3x3 blocks with 1-line batch commands!",
        "code": """# Turbo 3x3 Sweeper (Needs: Auto-Nav + 3x3 Batch)
while True:
    size = api.get_world_size()
    for y in range(1, size, 3):
        for x in range(1, size, 3):
            api.move_to(x, y)
            api.harvest_area()
            api.plant_area()
            api.water_area()
    print("Batch sweep! Gold:", api.get_gold())
""",
    },
    {
        "title": "6. Market Sniper & Golden Hunter",
        "tag": "Pro Reactive Bot (Needs Auto-Nav)",
        "desc": "Chases 5x Golden Crops, shoos Crows, skips rain watering & plants 2.2x Hot Crops!",
        "code": """# Pro Reactive Bot (Needs: Auto-Pathfinding)
while True:
    # 1. Chase any raiding Crow (+15g!)
    if api.find_crow() is not None:
        api.shoo()

    # 2. Sprint to any 5x Golden Crop jackpot!
    gold_pos = api.find_golden()
    if gold_pos is not None:
        api.move_to(gold_pos[0], gold_pos[1])
        api.harvest()
        continue

    # 3. Harvest ready crops or plant the 2.2x Hot Crop!
    hot = api.get_hot_crop()
    ready = api.find_ready()
    if ready is not None:
        api.move_to(ready[0], ready[1])
        api.harvest()
        api.plant(hot)
    else:
        empty = api.find_empty()
        if empty is not None:
            api.move_to(empty[0], empty[1])
            api.plant(hot)
""",
    },
]

DEFAULT_CODE = PRESETS[0]["code"]
