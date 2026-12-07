MAP_WIDTH = 760
MAP_HEIGHT = 520

# Streamlined, slightly inset hitboxes (single file fix, fewer checks, wide-open gali & lanes)
OBSTACLES = [
    # --- Top row: PAAN shop, bin & houses (ends at y=110 so upper gali is wide open) ---
    {"x": 12, "y": 42, "w": 80, "h": 68, "label": "paan_shop"},
    {"x": 106, "y": 98, "w": 18, "h": 22, "label": "top_left_bin"},
    {"x": 134, "y": 20, "w": 616, "h": 90, "label": "top_houses_row"},

    # --- Left side: houses & trimmed stalls (room around & behind stalls) ---
    {"x": 10, "y": 202, "w": 74, "h": 98, "label": "mid_left_house_orange"},
    {"x": 102, "y": 202, "w": 74, "h": 98, "label": "mid_left_house_purple"},
    {"x": 10, "y": 360, "w": 78, "h": 38, "label": "left_stall_1"},
    {"x": 12, "y": 478, "w": 20, "h": 28, "label": "bottom_left_bin"},
    {"x": 212, "y": 406, "w": 68, "h": 96, "label": "bottom_yellow_stall"},

    # --- Right side: upper & lower house pairs ---
    {"x": 632, "y": 192, "w": 56, "h": 98, "label": "right_top_house_1"},
    {"x": 700, "y": 208, "w": 50, "h": 98, "label": "right_top_house_2"},
    {"x": 632, "y": 360, "w": 56, "h": 98, "label": "right_bot_house_1"},
    {"x": 700, "y": 374, "w": 50, "h": 98, "label": "right_bot_house_2"},

    # --- Park: trimmed trunks/props/fountain/bushes ---
    {"x": 308, "y": 168, "w": 32, "h": 40, "label": "park_tree_top_left"},
    {"x": 354, "y": 164, "w": 32, "h": 42, "label": "park_tree_top_mid"},
    {"x": 306, "y": 228, "w": 32, "h": 40, "label": "park_tree_mid_left"},
    {"x": 316, "y": 284, "w": 14, "h": 44, "label": "park_bushes_left_upper"},
    {"x": 316, "y": 420, "w": 14, "h": 88, "label": "park_bushes_left_lower"},
    {"x": 404, "y": 186, "w": 46, "h": 28, "label": "park_swings"},
    {"x": 476, "y": 192, "w": 52, "h": 14, "label": "park_benches"},
    {"x": 360, "y": 284, "w": 36, "h": 14, "label": "park_seesaw_1"},
    {"x": 428, "y": 314, "w": 56, "h": 52, "label": "park_fountain"},
    {"x": 564, "y": 242, "w": 14, "h": 148, "label": "park_bushes_right_wall"},
    {"x": 564, "y": 412, "w": 30, "h": 44, "label": "park_tree_bottom_right"},
    {"x": 568, "y": 472, "w": 14, "h": 38, "label": "park_bush_bottom_right"},
]

SAFE_SPAWN_POINTS = [
    (215.0, 132.0),
    (530.0, 132.0),
    (250.0, 225.0),
    (360.0, 345.0),
    (495.0, 385.0),
    (365.0, 445.0),
    (505.0, 445.0),
]


def _rects_overlap(ax, ay, aw, ah, bx, by, bw, bh):
    return ax < bx + bw and ax + aw > bx and ay < by + bh and ay + ah > by


def is_position_clear(x, y, player_size=48, obstacles=OBSTACLES):
    if x < 0 or y < 0 or x + player_size > MAP_WIDTH or y + player_size > MAP_HEIGHT:
        return False
    for obs in obstacles:
        if _rects_overlap(x, y, player_size, player_size, obs["x"], obs["y"], obs["w"], obs["h"]):
            return False
    return True


def get_safe_spawn_point(occupied_positions=None, player_size=48, obstacles=OBSTACLES):
    occupied = occupied_positions or []

    for sx, sy in SAFE_SPAWN_POINTS:
        if not is_position_clear(sx, sy, player_size=player_size, obstacles=obstacles):
            continue
        too_close = any(abs(sx - ox) < 54 and abs(sy - oy) < 54 for ox, oy in occupied)
        if not too_close:
            return sx, sy

    for sx, sy in SAFE_SPAWN_POINTS:
        if is_position_clear(sx, sy, player_size=player_size, obstacles=obstacles):
            return sx, sy

    return 360.0, 345.0


def move_with_collisions(x, y, dx, dy, player_size=48, obstacles=OBSTACLES):
    new_x = max(0.0, min(MAP_WIDTH - player_size, float(x) + float(dx)))
    for obs in obstacles:
        if _rects_overlap(new_x, y, player_size, player_size, obs["x"], obs["y"], obs["w"], obs["h"]):
            new_x = float(x)
            break

    new_y = max(0.0, min(MAP_HEIGHT - player_size, float(y) + float(dy)))
    for obs in obstacles:
        if _rects_overlap(new_x, new_y, player_size, player_size, obs["x"], obs["y"], obs["w"], obs["h"]):
            new_y = float(y)
            break

    return round(new_x, 2), round(new_y, 2)