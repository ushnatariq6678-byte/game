from abc import ABC, abstractmethod
import random
import time
from player import Player


class BaseGame(ABC):
    def __init__(self, players: list[Player], round_duration: int = 60, countdown_duration: int = 5):
        self._players = players                      # List of Player objects in the round
        self._round_duration = round_duration        # Total seconds for the round
        self._countdown_duration = countdown_duration

        self._roles = {}                             # {player_id: role_string}
        self._it_player_id = None                    # Catcher in Chupan Chupai / Baraf player in Baraf Pani
        self._phase = "waiting"                      # "waiting", "countdown", "active", "finished"
        self._start_time = None
        self._countdown_start_time = None
        self._winner_side = None                     # e.g. "it_player" or "hiders_runners"

    # --- Shared Role & Countdown Logic ---
    def assign_special_role(self, special_role_name: str, normal_role_name: str, voted_player_id: str = None):
        if not self._players:
            return None

        # Choose via vote if provided, otherwise pick randomly
        valid_ids = [p.get_id() for p in self._players]
        if voted_player_id in valid_ids:
            chosen_id = voted_player_id
        else:
            chosen_id = random.choice(valid_ids)

        self._it_player_id = chosen_id
        self._roles = {}

        for p in self._players:
            pid = p.get_id()
            if pid == chosen_id:
                self._roles[pid] = special_role_name
            else:
                self._roles[pid] = normal_role_name

        return self._it_player_id

    def get_it_player(self) -> Player | None:
        for p in self._players:
            if p.get_id() == self._it_player_id:
                return p
        return None

    def get_role(self, player_id: str) -> str:
        return self._roles.get(player_id, "spectator")

    def start_countdown(self):
        self._phase = "countdown"
        self._countdown_start_time = time.time()

    def start_round(self):
        self._phase = "active"
        self._start_time = time.time()

    def get_countdown_remaining(self) -> int:
        if self._phase != "countdown" or self._countdown_start_time is None:
            return 0
        elapsed = time.time() - self._countdown_start_time
        return max(0, int(self._countdown_duration - elapsed) + 1)

    def get_time_remaining(self) -> int:
        if self._phase != "active" or self._start_time is None:
            return self._round_duration
        elapsed = time.time() - self._start_time
        return max(0, int(self._round_duration - elapsed))

    def is_time_up(self) -> bool:
        return self._phase == "active" and self.get_time_remaining() <= 0

    def apply_leaderboard_changes(self, point_deltas: dict[str, int]):
        # Positive delta = points earned; negative delta = points redacted
        for p in self._players:
            pid = p.get_id()
            if pid in point_deltas:
                p.update_points(point_deltas[pid])

    # --- Methods Child Classes Must Customize ---
    @abstractmethod
    def check_round_end(self) -> bool:
        pass

    @abstractmethod
    def finish_round(self) -> dict:
        pass

    @abstractmethod
    def get_game_state(self) -> dict:
        pass