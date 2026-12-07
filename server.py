import asyncio
import json
import uuid
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from player import Player
from room import Room

app = FastAPI()
app.mount("/static", StaticFiles(directory="."), name="static")

rooms = {}
connections = {}


@app.on_event("startup")
async def start_game_loop():
    asyncio.create_task(game_loop())


async def game_loop():
    while True:
        await asyncio.sleep(0.1)
        for code, room_obj in list(rooms.items()):
            if room_obj._Room__active_game is not None:
                room_obj.update_game()
                await broadcast_room_state(code)


@app.get("/")
async def get_index():
    return FileResponse("index.html")


def get_or_create_public_room():
    for room_obj in rooms.values():
        if not room_obj.is_full():
            return room_obj
    new_room = Room(is_public=True)
    rooms[new_room.get_room_code()] = new_room
    connections[new_room.get_room_code()] = []
    return new_room


async def broadcast_room_state(room_code):
    if room_code not in rooms or room_code not in connections:
        return
    state_payload = json.dumps({
        "type": "state_update",
        "data": rooms[room_code].get_state(),
    })
    stale = []
    for ws in list(connections[room_code]):
        try:
            await ws.send_text(state_payload)
        except Exception:
            stale.append(ws)
    for ws in stale:
        connections[room_code].remove(ws)


async def broadcast_to_room(room_code, payload_dict):
    if room_code not in connections:
        return
    encoded = json.dumps(payload_dict)
    stale = []
    for ws in list(connections[room_code]):
        try:
            await ws.send_text(encoded)
        except Exception:
            stale.append(ws)
    for ws in stale:
        connections[room_code].remove(ws)


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    player_id = str(uuid.uuid4())[:8]
    current_room_code = None
    current_username = "Player"

    try:
        while True:
            raw_data = await websocket.receive_text()
            msg = json.loads(raw_data)
            action = msg.get("action")

            if action == "create_room":
                username = msg.get("username", "Player")
                current_username = username
                new_room = Room(is_public=False)
                code = new_room.get_room_code()
                rooms[code] = new_room
                connections[code] = [websocket]

                player = Player(player_id, username)
                new_room.add_player(player)
                current_room_code = code

                await websocket.send_text(json.dumps({
                    "type": "joined",
                    "player_id": player_id,
                    "room_code": code,
                }))
                await broadcast_room_state(code)

            elif action == "join_room":
                username = msg.get("username", "Player")
                current_username = username
                code = msg.get("room_code", "").upper().strip()

                if code:
                    room_obj = rooms.get(code)
                    if not room_obj:
                        await websocket.send_text(json.dumps({"type": "error", "message": "Invalid room code!"}))
                        continue
                else:
                    room_obj = get_or_create_public_room()
                    code = room_obj.get_room_code()

                player = Player(player_id, username)
                success, status_msg = room_obj.add_player(player)
                if not success:
                    await websocket.send_text(json.dumps({"type": "error", "message": status_msg}))
                    continue

                current_room_code = code
                connections.setdefault(code, []).append(websocket)

                await websocket.send_text(json.dumps({
                    "type": "joined",
                    "player_id": player_id,
                    "room_code": code,
                }))
                await broadcast_room_state(code)

            elif action == "select_mode" and current_room_code in rooms:
                mode = msg.get("mode")
                rooms[current_room_code].set_game_mode(mode)
                await broadcast_room_state(current_room_code)

            elif action == "start_game" and current_room_code in rooms:
                mode = msg.get("mode") or rooms[current_room_code]._Room__game_mode or "baraf_pani"
                ok, info = rooms[current_room_code].start_game(mode)
                if not ok:
                    await websocket.send_text(json.dumps({"type": "error", "message": info}))
                else:
                    await broadcast_room_state(current_room_code)

            elif action == "move" and current_room_code in rooms:
                direction = msg.get("direction")
                room_obj = rooms[current_room_code]
                pgs = (
                    room_obj._Room__active_game.get_game_state()["players_game_state"].get(player_id, {})
                    if room_obj._Room__active_game
                    else {}
                )
                if pgs.get("status") not in ("frozen", "dead", "caught"):
                    room_obj.move_player(player_id, direction)
                    await broadcast_room_state(current_room_code)

            elif action == "spacebar" and current_room_code in rooms:
                res = rooms[current_room_code].handle_spacebar(player_id)
                await websocket.send_text(json.dumps({"type": "action_result", "data": res}))
                await broadcast_room_state(current_room_code)

            elif action == "chat" and current_room_code in rooms:
                text = (msg.get("text") or "").strip()
                if text:
                    room_obj = rooms[current_room_code]
                    p_obj = room_obj.get_player(player_id)
                    sender = p_obj.get_username() if p_obj else current_username
                    await broadcast_to_room(current_room_code, {
                        "type": "chat_message",
                        "sender": sender,
                        "text": text[:200],
                    })

    except WebSocketDisconnect:
        if current_room_code and current_room_code in rooms:
            rooms[current_room_code].remove_player(player_id)
            if websocket in connections.get(current_room_code, []):
                connections[current_room_code].remove(websocket)
            await broadcast_room_state(current_room_code)