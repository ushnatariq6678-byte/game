import random
import string
from player import Player
from baraf_pani import BarafPani
from chapan_chupai import ChapanChupai
from obstacles import OBSTACLES, get_safe_spawn_point, move_with_collisions


class Room:
    MAX_PLAYERS = 7

    def __init__(self, room_code=None, is_public=False):
        self.__room_code = room_code or self.__generate_code()
        self.__is_public = is_public
        self.__players = {}
        self.__host_id = None
        self.__game_mode = None
        self.__active_game = None
        self.__last_round_result = None

    def __generate_code(self, length=5):
        return "".join(random.choices(string.ascii_uppercase + string.digits, k=length))

    def get_room_code(self):
        return self.__room_code

    def get_host_id(self):
        return self.__host_id

    def is_full(self):
        return len(self.__players) >= self.MAX_PLAYERS

    def add_player(self, player):
        if self.is_full():
            return False, "Room is full (Max 7 players allowed)."

        pid = player.get_id()
        if pid in self.__players:
            return False, "Player already in room."

        if not self.__players:
            self.__host_id = pid

        occupied = [p.get_position() for p in self.__players.values()]
        spawn_x, spawn_y = get_safe_spawn_point(occupied_positions=occupied, player_size=48, obstacles=OBSTACLES)
        if hasattr(player, "set_position"):
            player.set_position(spawn_x, spawn_y)
        else:
            player._x = spawn_x
            player._y = spawn_y

        self.__players[pid] = player
        return True, f"{player.get_username()} joined room {self.__room_code}!"

    def remove_player(self, player_id):
        if player_id in self.__players:
            del self.__players[player_id]
            if self.__host_id == player_id and self.__players:
                self.__host_id = next(iter(self.__players))

    def get_player(self, player_id):
        return self.__players.get(player_id)

    def get_all_players(self):
        return list(self.__players.values())

    def set_game_mode(self, mode):
        if mode in ["baraf_pani", "chupan_chupai"]:
            self.__game_mode = mode

    def start_game(self, mode=None):
        chosen_mode = mode or self.__game_mode or "baraf_pani"
        if chosen_mode not in ["baraf_pani", "chupan_chupai"]:
            return False, "Invalid game mode."

        players_list = self.get_all_players()
        if not players_list:
            return False, "No players in room."

        if len(players_list) < 2:
            return False, "Need at least 2 players (up to 7) to start a round!"

        self.__game_mode = chosen_mode
        self.__last_round_result = None

        if chosen_mode == "baraf_pani":
            game = BarafPani(players_list)
            game.setup_match()
            game.start_countdown()
            self.__active_game = game
            return True, "Baraf Pani started!"

        if chosen_mode == "chupan_chupai":
            spots = [
                {"id": "bush_top_left", "x": 140, "y": 130, "radius": 52},
                {"id": "table_center", "x": 380, "y": 260, "radius": 55},
                {"id": "alley_bottom_right", "x": 610, "y": 390, "radius": 52},
            ]
            game = ChapanChupai(players_list, hiding_spots=spots)
            game.setup_match()
            game.start_hiding_phase()
            self.__active_game = game
            return True, "Chupan Chupai started!"

        return False, "Unknown mode."

    def move_player(self, player_id, direction):
        player = self.get_player(player_id)
        if not player:
            return

        speed = player.get_speed()
        dx, dy = 0, 0
        if direction == "up":
            dy = -speed
        elif direction == "down":
            dy = speed
        elif direction == "left":
            dx = -speed
        elif direction == "right":
            dx = speed
        else:
            return

        cur_x, cur_y = player.get_position()
        next_x, next_y = move_with_collisions(cur_x, cur_y, dx, dy, player_size=48, obstacles=OBSTACLES)

        if hasattr(player, "move"):
            player.move(direction)
        if hasattr(player, "set_position"):
            player.set_position(next_x, next_y)
        else:
            player._x = next_x
            player._y = next_y

    def update_game(self):
        if not self.__active_game:
            return
        self.__active_game.tick()
        if self.__active_game.check_round_end():
            self.__last_round_result = self.__active_game.finish_round()

    def handle_spacebar(self, player_id):
        if not self.__active_game:
            return {"ok": False, "reason": "No active game."}
        return self.__active_game.handle_spacebar(player_id)

    def get_leaderboard(self):
        sorted_players = sorted(
            self.__players.values(),
            key=lambda p: p.get_points(),
            reverse=True,
        )
        return [
            {
                "rank": idx + 1,
                "id": p.get_id(),
                "username": p.get_username(),
                "points": p.get_points(),
            }
            for idx, p in enumerate(sorted_players)
        ]

    def get_state(self):
        return {
            "room_code": self.__room_code,
            "host_id": self.__host_id,
            "player_count": len(self.__players),
            "max_players": self.MAX_PLAYERS,
            "game_mode": self.__game_mode,
            "obstacles": OBSTACLES,
            "players": {pid: p.to_dict() for pid, p in self.__players.items()},
            "leaderboard": self.get_leaderboard(),
            "game_state": self.__active_game.get_game_state() if self.__active_game else None,
            "round_result": self.__last_round_result,
        }