class Player:
    """Grid-aligned farmer with smooth 60 FPS visual interpolation and directional facing."""

    def __init__(self, x=0, y=0):
        self.start_x = x
        self.start_y = y
        self.x = x
        self.y = y
        self.vis_x = float(x)
        self.vis_y = float(y)
        self.facing = "down"
        self.walk_phase = 0.0
        self.action_timer = 0.0
        self.action_kind = ""

    def reset(self):
        self.x = self.start_x
        self.y = self.start_y
        self.vis_x = float(self.x)
        self.vis_y = float(self.y)
        self.facing = "down"
        self.action_timer = 0.0
        self.action_kind = ""

    def move(self, dx, dy, world):
        nx = max(0, min(world.size - 1, self.x + dx))
        ny = max(0, min(world.size - 1, self.y + dy))
        # Map grid delta to isometric screen facing
        iso_dx = dx - dy
        iso_dy = dx + dy
        if abs(iso_dx) >= abs(iso_dy):
            if iso_dx > 0:
                self.facing = "right"
            elif iso_dx < 0:
                self.facing = "left"
        else:
            if iso_dy > 0:
                self.facing = "down"
            elif iso_dy < 0:
                self.facing = "up"
        self.x = nx
        self.y = ny

    def trigger_action(self, kind="harvest", duration=0.22):
        self.action_kind = kind
        self.action_timer = duration

    def update(self, dt, tick_rate=8):
        # Smooth exponential interpolation that scales with bot speed so movement never lags behind
        lerp_speed = max(10.0, tick_rate * 2.2)
        alpha = min(1.0, dt * lerp_speed)
        dx = self.x - self.vis_x
        dy = self.y - self.vis_y
        dist_sq = dx * dx + dy * dy
        if dist_sq > 0.0004:
            self.vis_x += dx * alpha
            self.vis_y += dy * alpha
            self.walk_phase += dt * max(10.0, tick_rate * 1.4)
        else:
            self.vis_x = float(self.x)
            self.vis_y = float(self.y)
        if self.action_timer > 0:
            self.action_timer = max(0.0, self.action_timer - dt)
