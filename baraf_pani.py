import math
import random
import time
from base_game import BaseGame


class BarafPani(BaseGame):
    def __init__(
        self,
        players,
        map_center=(380.0, 260.0),
        max_radius=340.0,
        min_radius=75.0,
        round_duration=90,
        countdown_duration=4,
        freeze_death_time=12.0,
        baraf_radius=65.0,
        unbaraf_radius=60.0,
        stamina_max_run_time=3.0,
        stamina_slow_duration=2.0,
    ):
        super().__init__(players, round_duration=round_duration, countdown_duration=countdown_duration)

        # Map & shrinking red zone settings
        self._map_center = map_center
        self._max_radius = max_radius
        self._min_radius = min_radius
        self._current_radius = max_radius

        # Gameplay radii & timers
        self._baraf_radius = baraf_radius
        self._unbaraf_radius = unbaraf_radius
        self._freeze_death_time = freeze_death_time

        # Stamina / speed dip settings
        self._stamina_max_run_time = stamina_max_run_time
        self._stamina_slow_duration = stamina_slow_duration

        # Per-player states: "alive", "frozen", "dead"
        self._status = {}
        self._frozen_at = {}
        self._continuous_run_time = {}
        self._slow_until = {}
        self._last_tick_time = None

        # One-shot animation frame lists (4 frames each)
        self._baraf_action_frames = [
            "baraf0.png",
            "baraf1.png",
            "baraf2.png",
            "baraf3.png",
        ]
        self._frozen_victim_frames = [
            "vict0.png",
            "vict1.png",
            "vict2.png",
            "vict3.png",
        ]
        # {player_id: {"type": "baraf_attack" | "getting_barafed", "started_at": float, "duration": float}}
        self._active_anim = {}

        # Points & round outcome tracking
        self._win_points = 25
        self._lose_penalty = 10
        self._points_applied = False
        self._player_outcomes = {}  # {player_id: "won" | "lost"}

    def set_baraf_action_frames(self, frames):
        self._baraf_action_frames = frames

    def set_frozen_victim_frames(self, frames):
        self._frozen_victim_frames = frames

    def setup_match(self, voted_player_id=None):
        now = time.time()
        self._last_tick_time = now
        self._winner_side = None
        self._points_applied = False
        self._player_outcomes = {}
        self._active_anim = {}
        self._current_radius = self._max_radius

        valid_ids = [p.get_id() for p in self._players]
        if voted_player_id in valid_ids:
            catcher_id = voted_player_id
        else:
            catcher_id = random.choice(valid_ids)

        self._it_player_id = catcher_id
        self._roles = {}

        for p in self._players:
            pid = p.get_id()
            self._roles[pid] = "catcher" if pid == catcher_id else "survivor"
            self._status[pid] = "alive"
            self._frozen_at[pid] = None
            self._continuous_run_time[pid] = 0.0
            self._slow_until[pid] = 0.0
            p.set_speed(5)

        catcher_player = self.get_it_player()
        return {
            "catcher_player_id": catcher_id,
            "catcher_username": catcher_player.get_username() if catcher_player else "Unknown",
            "roles": dict(self._roles),
        }

    def _distance(self, p1, p2):
        x1, y1 = p1.get_position()
        x2, y2 = p2.get_position()
        return math.hypot(x2 - x1, y2 - y1)

    def _distance_to_center(self, p):
        x, y = p.get_position()
        cx, cy = self._map_center
        return math.hypot(x - cx, y - cy)

    def update_red_zone(self):
        if self._phase != "active" or self._round_duration <= 0:
            self._current_radius = self._max_radius
            return
        remaining = self.get_time_remaining()
        progress = 1.0 - (remaining / self._round_duration)
        progress = max(0.0, min(1.0, progress))
        self._current_radius = self._max_radius - (self._max_radius - self._min_radius) * progress

    def _trigger_one_shot_anim(self, pid, anim_type, now, duration=0.56):
        self._active_anim[pid] = {
            "type": anim_type,
            "started_at": now,
            "ends_at": now + duration,
            "duration": duration,
        }

    def tick(self):
        now = time.time()
        dt = 0.05 if self._last_tick_time is None else max(0.0, now - self._last_tick_time)
        self._last_tick_time = now

        if self._phase == "countdown" and self.get_countdown_remaining() <= 0:
            self.start_round()

        if self._phase != "active":
            return

        self.update_red_zone()

        for p in self._players:
            pid = p.get_id()
            status = self._status.get(pid, "alive")

            # Remove finished one-shot attack animations, while keeping frozen victim anim until unfrozen/dead
            anim = self._active_anim.get(pid)
            if anim and anim.get("type") != "getting_barafed" and now >= anim["ends_at"]:
                del self._active_anim[pid]

            # Frozen players cannot move; if freeze timer runs out, they die
            if status == "frozen":
                p.stop_moving()
                frozen_start = self._frozen_at.get(pid)
                if frozen_start is not None and (now - frozen_start) >= self._freeze_death_time:
                    self._status[pid] = "dead"
                    self._player_outcomes[pid] = "lost"
                    if pid in self._active_anim:
                        del self._active_anim[pid]
                continue

            if status == "dead":
                p.stop_moving()
                self._player_outcomes[pid] = "lost"
                if pid in self._active_anim:
                    del self._active_anim[pid]
                continue

            # Stamina speed dip when running continuously, then back to normal speed
            is_moving = p.to_dict().get("is_moving", False)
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

            if self._distance_to_center(p) > self._current_radius:
                p.set_speed(3)

    def handle_spacebar(self, actor_id):
        if self._phase != "active":
            return {"ok": False, "reason": "Round is not active."}

        actor = next((p for p in self._players if p.get_id() == actor_id), None)
        if not actor:
            return {"ok": False, "reason": "Player not found."}

        actor_status = self._status.get(actor_id)
        if actor_status in ("frozen", "dead"):
            return {"ok": False, "reason": "You cannot act while frozen or dead."}

        now = time.time()
        role = self.get_role(actor_id)

        # Catcher / Baraf player: plays baraf animation ONCE per Spacebar press
        if role == "catcher":
            self._trigger_one_shot_anim(actor_id, "baraf_attack", now, duration=0.56)

            froze_any = []
            for target in self._players:
                tid = target.get_id()
                if tid == actor_id:
                    continue
                if self._status.get(tid) == "alive" and self._distance(actor, target) <= self._baraf_radius:
                    self._status[tid] = "frozen"
                    self._frozen_at[tid] = now
                    target.stop_moving()
                    froze_any.append(tid)
                    self._trigger_one_shot_anim(tid, "getting_barafed", now, duration=0.56)

            if froze_any:
                return {"ok": True, "action": "baraf", "targets": froze_any}
            return {"ok": True, "action": "baraf_anim_once", "targets": []}

        # Survivors: unbaraf frozen teammates within radius (never themselves) before freeze timer expires
        if role == "survivor":
            unfroze_any = []
            for target in self._players:
                tid = target.get_id()
                if tid == actor_id:
                    continue
                if self._status.get(tid) == "frozen" and self._distance(actor, target) <= self._unbaraf_radius:
                    self._status[tid] = "alive"
                    self._frozen_at[tid] = None
                    if tid in self._active_anim:
                        del self._active_anim[tid]
                    unfroze_any.append(tid)

            if unfroze_any:
                return {"ok": True, "action": "paani", "targets": unfroze_any}
            return {"ok": False, "reason": "No frozen teammate in unbaraf radius."}

        return {"ok": False, "reason": "Invalid role."}

    def check_round_end(self):
        if self._phase == "finished":
            return True

        survivors = [p for p in self._players if self.get_role(p.get_id()) == "survivor"]
        if not survivors:
            return False

        all_survivors_dead = all(self._status.get(s.get_id()) == "dead" for s in survivors)
        if all_survivors_dead:
            self._winner_side = "catcher_wins"
            self._phase = "finished"
            return True

        if self.is_time_up():
            any_survivor_not_dead = any(self._status.get(s.get_id()) != "dead" for s in survivors)
            self._winner_side = "survivors_win" if any_survivor_not_dead else "catcher_wins"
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
                    is_dead = self._status.get(pid) == "dead"
                    self._player_outcomes[pid] = "lost" if is_dead else "won"
                    if not self._points_applied:
                        deltas[pid] = -self._lose_penalty if is_dead else self._win_points

        if not self._points_applied:
            self.apply_leaderboard_changes(deltas)
            self._points_applied = True

        winner_label = (
            "Catcher Wins!" if self._winner_side == "catcher_wins" else "Survivors Win!"
        )
        return {
            "winner_side": self._winner_side,
            "winner_text": winner_label,
            "point_changes": deltas,
            "player_outcomes": dict(self._player_outcomes),
        }

    def get_game_state(self):
        now = time.time()
        catcher_player = self.get_it_player()
        players_state = {}

        for p in self._players:
            pid = p.get_id()
            status = self._status.get(pid, "alive")
            frozen_start = self._frozen_at.get(pid)
            freeze_left = None
            if status == "frozen" and frozen_start is not None:
                freeze_left = max(0.0, round(self._freeze_death_time - (now - frozen_start), 1))

            anim_info = self._active_anim.get(pid)
            active_frame = None

            if status == "frozen" and self._frozen_victim_frames:
                # Play vict0 -> vict3 once when frozen, then stay on the final frame (vict3.png) while frozen
                if anim_info and anim_info.get("type") == "getting_barafed":
                    elapsed = max(0.0, now - anim_info["started_at"])
                    duration = max(0.01, anim_info.get("duration", 0.56))
                    progress = min(1.0, elapsed / duration)
                    idx = min(len(self._frozen_victim_frames) - 1, int(progress * len(self._frozen_victim_frames)))
                    active_frame = self._frozen_victim_frames[idx]
                else:
                    active_frame = self._frozen_victim_frames[-1]

            elif anim_info and now < anim_info["ends_at"]:
                elapsed = max(0.0, now - anim_info["started_at"])
                duration = max(0.01, anim_info.get("duration", 0.56))
                progress = min(0.999, elapsed / duration)
                if anim_info["type"] == "baraf_attack" and self._baraf_action_frames:
                    idx = min(len(self._baraf_action_frames) - 1, int(progress * len(self._baraf_action_frames)))
                    active_frame = self._baraf_action_frames[idx]

            players_state[pid] = {
                "role": self.get_role(pid),
                "status": status,
                "freeze_time_left": freeze_left,
                "is_slowed": now < self._slow_until.get(pid, 0.0),
                "active_animation": anim_info["type"] if active_frame else None,
                "anim_frame": active_frame,
                "outcome": self._player_outcomes.get(pid),
            }

        return {
            "mode": "baraf_pani",
            "phase": self._phase,
            "countdown_remaining": self.get_countdown_remaining(),
            "time_remaining": self.get_time_remaining(),
            "catcher_player_id": self._it_player_id,
            "catcher_username": catcher_player.get_username() if catcher_player else None,
            "red_zone": {
                "center_x": self._map_center[0],
                "center_y": self._map_center[1],
                "current_radius": round(self._current_radius, 1),
                "max_radius": self._max_radius,
                "min_radius": self._min_radius,
            },
            "winner_side": self._winner_side,
            "players_game_state": players_state,
        }