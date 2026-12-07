class Player:
    def __init__(self, player_id: str, username: str, avatar_file: str = "avatar.png"):
        # Core identity (Private attributes for OOP encapsulation)
        self.__player_id = player_id
        self.__username = username
        self.__avatar_file = avatar_file
        
        # Shared stats across all games
        self.__points = 0
        self.__speed = 5
        
        # Position & movement state
        self.__x = 100
        self.__y = 100
        self.__direction = "down"  # "up", "down", "left", "right"
        self.__is_moving = False
        self.__current_frame = 0
        
        # Sprite animation frame slots (Drop your sprite frame paths/indices here!)
        self.__animation_frames = {
            "up": ["up0.png","up1.png","up2.png","up3.png"],     
            "down": ["down0 .png","down1.png","down2.png","down3.png"],   
            "left": ["left0.png","left1.png","left2.png","left3.png"],   
            "right": ["right0.png","right1.png","right2.png","right3.png"]  
        }
    # --- Getters & Setters (Paper 4 Style) ---
    def get_id(self) -> str:
        return self.__player_id

    def get_username(self) -> str:
        return self.__username

    def set_username(self, new_name: str):
        if new_name.strip():
            self.__username = new_name.strip()

    def get_points(self) -> int:
        return self.__points

    def update_points(self, delta: int):
        # Handles both earning points (+delta) and redacting points (-delta)
        self.__points = max(0, self.__points + delta)

    def get_speed(self) -> int:
        return self.__speed

    def set_speed(self, speed: int):
        self.__speed = speed

    def get_position(self) -> tuple:
        return (self.__x, self.__y)

    def set_position(self, x: int, y: int):
        self.__x = x
        self.__y = y

    def get_direction(self) -> str:
        return self.__direction

    # --- Animation Frame Setup ---
    def set_animation_frames(self, direction: str, frames: list):
        if direction in self.__animation_frames:
            self.__animation_frames[direction] = frames

    def get_current_sprite_frame(self):
        frames = self.__animation_frames.get(self.__direction, [])
        if not frames:
            return self.__avatar_file  # Fallback to default avatar.png
        return frames[self.__current_frame % len(frames)]

    def advance_frame(self):
        frames = self.__animation_frames.get(self.__direction, [])
        if self.__is_moving and frames:
            self.__current_frame = (self.__current_frame + 1) % len(frames)
        else:
            self.__current_frame = 0

    # --- Movement Logic ---
    def move(self, direction: str):
        direction = direction.lower()
        if direction not in ["up", "down", "left", "right"]:
            return

        self.__direction = direction
        self.__is_moving = True

        if direction == "up":
            self.__y -= self.__speed
        elif direction == "down":
            self.__y += self.__speed
        elif direction == "left":
            self.__x -= self.__speed
        elif direction == "right":
            self.__x += self.__speed

        self.advance_frame()

    def stop_moving(self):
        self.__is_moving = False
        self.__current_frame = 0

    # --- Serialization for Multiplayer Pipeline ---
    def to_dict(self) -> dict:
        return {
            "id": self.__player_id,
            "username": self.__username,
            "avatar": self.__avatar_file,
            "points": self.__points,
            "x": self.__x,
            "y": self.__y,
            "direction": self.__direction,
            "is_moving": self.__is_moving,
            "frame_index": self.__current_frame,
            "sprite": self.get_current_sprite_frame()
        }