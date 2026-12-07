import math
import random
import time
from base_game import BaseGame


class ChapanChupai(BaseGame):
    def __init__(
        self,
        players,
        hide_duration: int = 12,
        catch_duration: int = 75,
        catch_radius: float = 65.0,
        proximity_max_dist: float = 240.0,
        footstep_hear_radius: float = 210.0,
        stamina_max_run_time: float = 3.0,
        stamina_slow_duration: float = 2.0,
        hiding_spots: list[dict] = None,
    ):
        # Use hide_duration as the pre-hunt countdown/hide window and catch_duration as the round timer
        super().__init__(players, round_duration=catch_duration, countdown_duration=hide_duration)

        self._hide_duration = hide_duration
        self._catch_duration = catch_duration
        self._catch_radius = catch_radius
        self._proximity_max_dist = proximity_max_dist
        self._footstep_hear_radius = footstep_hear_radius

        # Optional hiding elements/spots on the map: [{"id": "bush1", "x": 150, "y": 200, "radius": 45}]
        self._hiding_spots = hiding_spots or []

        # Stamina / speed dip settings
        self._stamina_max_run_time = stamina_max_run_time
        self._stamina_slow_duration = stamina_slow_duration

        # Per-player states: "hiding", "free", "caught"
        self._status = {}
        self._continuous_run_time = {}
        self._slow_until = {}
        self._last_positions = {}
        self._footstep_cues = []
        self._last_tick_time = None

        # Points & outcome tracking
        self._win_points = 25
        self._lose_penalty = 10
        self._points_applied = False
        self._player_outcomes = {}

    def setup_match(self, voted_player_id=None):
        now = time.time()
        self._last_tick_time = now
        self._winner_side = None
        self._points_applied = False
        self._player_outcomes = {}
        self._footstep_cues = []

        valid_ids = [p.get_id() for p in self._players]
        if voted_player_id in valid_ids:
            catcher_id = voted_player_id
        else:
            catcher_id = random.choice(valid_ids)

        self._it_player_id = catcher_id
        self._roles = {}

        for p in self._players:
            pid = p.get_id()
            is_catcher = pid == catcher_id
            self._roles[pid] = "catcher" if is_catcher else "hider"
            self._status[pid] = "catcher" if is_catcher else "hiding"
            self._continuous_run_time[pid] = 0.0
            self._slow_until[pid] = 0.0
            self._last_positions[pid] = p.get_position()
            p.set_speed(5)

        catcher_player = self.get_it_player()
        return {
            "catcher_player_id": catcher_id,
            "catcher_username": catcher_player.get_username() if catcher_player else "Unknown",
            "roles": dict(self._roles),
        }

    def start_hiding_phase(self):
        # Uses BaseGame's countdown phase as the hiding timer before the hunt starts
        self.start_countdown()

    def _distance(self, p1, p2):
        x1, y1 = p1.get_position()
        x2, y2 = p2.get_position()
        return math.hypot(x2 - x1, y2 - y1)

    def _get_hiding_spot_for_player(self, p):
        px, py = p.get_position()
        for spot in self._hiding_spots:
            r = spot.get("radius", 45.0)
            if math.hypot(px - spot.get("x", 0.0), py - spot.get("y", 0.0)) <= r:
                return spot.get("id")
        return None

    def tick(self):
        now = time.time()
        dt = 0.05 if self._last_tick_time is None else max(0.0, now - self._last_tick_time)
        self._last_tick_time = now

        # Transition from hiding timer to active catching timer
        if self._phase == "countdown" and self.get_countdown_remaining() <= 0:
            for p in self._players:
                pid = p.get_id()
                if self._status.get(pid) == "hiding":
                    self._status[pid] = "free"
            self.start_round()

        if self._phase != "active":
            return

        # Keep only recent footstep cues (last 1.2s)
        self._footstep_cues = [c for c in self._footstep_cues if (now - c["time"]) <= 1.2]

        catcher = self.get_it_player()

        for p in self._players:
            pid = p.get_id()
            status = self._status.get(pid, "free")

            if status == "caught":
                p.stop_moving()
                self._player_outcomes[pid] = "lost"
                continue

            # Detect movement for footstep hearing
            prev_pos = self._last_positions.get(pid, p.get_position())
            curr_pos = p.get_position()
            moved_dist = math.hypot(curr_pos[0] - prev_pos[0], curr_pos[1] - prev_pos[1])
            self._last_positions[pid] = curr_pos

            is_moving = p.to_dict().get("is_moving", False) or moved_dist > 0.1
            if is_moving and self.get_role(pid) == "hider" and catcher:
                dist_to_catcher = math.hypot(curr_pos[0] - catcher.get_position()[0], curr_pos[1] - catcher.get_position()[1])
                if dist_to_catcher <= self._footstep_hear_radius:
                    intensity = round(max(0.1, 1.0 - (dist_to_catcher / self._footstep_hear_radius)), 2)
                    self._footstep_cues.append({
                        "x": curr_pos[0],
                        "y": curr_pos[1],
                        "intensity": intensity,
                        "time": now,
                    })

            # Stamina speed dip when running for too long, restoring after a while
            if is_moving and now >= self._slow_until.get(pid, 0.0):
                self._continuous_run_time[pid] = self._continuous_run_time.get(pid, 0.0) + dt
                if self._continuous_run_time[pid] >= self._stamina_max_run_time:
                    self._slow_until[pid] = now + self._stamina_slow_duration
                    self._continuous_run_time[pid] = 0.0
                    p.set_speed(2)
            else:
                self._continuous_run_time[pid] = max(0.0, self._continuous_run_time.get(pid, 0.0) - dt * 1.5)

            if now >= self._slow_until.get(pid, 0.0) and p.get_speed() != 5:
                p.set_speed(5)

    def handle_spacebar(self, actor_id):
        if self._phase != "active":
            return {"ok": False, "reason": "Catching phase is not active yet."}

        if self.get_role(actor_id) != "catcher":
            return {"ok": False, "reason": "Only the catcher catches using SPACE."}

        catcher = next((p for p in self._players if p.get_id() == actor_id), None)
        if not catcher:
            return {"ok": False, "reason": "Catcher not found."}

        caught_ids = []
        for target in self._players:
            tid = target.get_id()
            if tid == actor_id:
                continue
            if self._status.get(tid) in ("free", "hiding") and self._distance(catcher, target) <= self._catch_radius:
                self._status[tid] = "caught"
                self._player_outcomes[tid] = "lost"
                target.stop_moving()
                caught_ids.append(tid)

        if caught_ids:
            return {"ok": True, "action": "catch", "targets": caught_ids}
        return {"ok": False, "reason": "No hider within catch radius."}

    def check_round_end(self):
        if self._phase == "finished":
            return True

        hiders = [p for p in self._players if self.get_role(p.get_id()) == "hider"]
        if not hiders:
            return False

        # Catcher wins if every hider is caught before time runs out
        all_caught = all(self._status.get(h.get_id()) == "caught" for h in hiders)
        if all_caught:
            self._winner_side = "catcher_wins"
            self._phase = "finished"
            return True

        # Timer runs out: hiders who were not caught win; catcher loses
        if self.is_time_up():
            any_uncaught = any(self._status.get(h.get_id()) != "caught" for h in hiders)
            self._winner_side = "hiders_win" if any_uncaught else "catcher_wins"
            self._phase = "finished"
            return True

        return False

    def finish_round(self):
        if not self._winner_side:
            self.check_round_end()

        deltas = {}
        catcher_id = self._it_player_id

        for p in self._players:
            pid = p.get_id()
            is_catcher = pid == catcher_id

            if self._winner_side == "catcher_wins":
                self._player_outcomes[pid] = "won" if is_catcher else "lost"
                if not self._points_applied:
                    deltas[pid] = self._win_points if is_catcher else -self._lose_penalty
            else:
                if is_catcher:
                    self._player_outcomes[pid] = "lost"
                    if not self._points_applied:
                        deltas[pid] = -self._lose_penalty
                else:
                    was_caught = self._status.get(pid) == "caught"
                    self._player_outcomes[pid] = "lost" if was_caught else "won"
                    if not self._points_applied:
                        deltas[pid] = -self._lose_penalty if was_caught else self._win_points

        if not self._points_applied:
            self.apply_leaderboard_changes(deltas)
            self._points_applied = True

        winner_label = (
            "Catcher Wins!" if self._winner_side == "catcher_wins" else "Hiders Win!"
        )
        return {
            "winner_side": self._winner_side,
            "winner_text": winner_label,
            "point_changes": deltas,
            "player_outcomes": dict(self._player_outcomes),
        }

    def get_game_state(self):
        now = time.time()
        catcher = self.get_it_player()
        players_state = {}

        for p in self._players:
            pid = p.get_id()
            status = self._status.get(pid, "free")

            # Proximity volume (0.0 to 1.0): rises as catcher gets closer, fades as catcher leaves
            proximity_volume = 0.0
            if catcher and pid != self._it_player_id and status != "caught":
                dist = self._distance(catcher, p)
                if dist < self._proximity_max_dist:
                    proximity_volume = round(max(0.0, 1.0 - (dist / self._proximity_max_dist)), 2)

            players_state[pid] = {
                "role": self.get_role(pid),
                "status": status,
                "hiding_spot": self._get_hiding_spot_for_player(p),
                "proximity_volume": proximity_volume,
                "is_slowed": now < self._slow_until.get(pid, 0.0),
                "outcome": self._player_outcomes.get(pid),
            }

        return {
            "mode": "chupan_chupai",
            "phase": self._phase,
            "hide_time_remaining": self.get_countdown_remaining(),
            "catch_time_remaining": self.get_time_remaining(),
            "catcher_player_id": self._it_player_id,
            "catcher_username": catcher.get_username() if catcher else None,
            "catcher_blindfolded": self._phase == "countdown",
            "hiding_spots": self._hiding_spots,
            "footstep_cues": list(self._footstep_cues),
            "winner_side": self._winner_side,
            "players_game_state": players_state,
        }