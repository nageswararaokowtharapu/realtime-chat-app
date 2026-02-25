import asyncio
import json
import websockets
from datetime import datetime
from collections import defaultdict

# ─── In-memory store (simulates Redis pub/sub) ──────────────────────────────
connected_clients = defaultdict(set)  # room -> set of websockets
message_history = defaultdict(list)   # room -> list of messages

# ─── Broadcast to all clients in a room ─────────────────────────────────────
async def broadcast(room, message, sender=None):
    if room in connected_clients:
        disconnected = set()
        for client in connected_clients[room]:
            try:
                await client.send(json.dumps(message))
            except websockets.exceptions.ConnectionClosed:
                disconnected.add(client)
        connected_clients[room] -= disconnected

# ─── Handle each WebSocket connection ───────────────────────────────────────
async def handle_connection(websocket):
    room = None
    username = None

    try:
        async for raw_message in websocket:
            data = json.loads(raw_message)
            msg_type = data.get("type")

            # ── Join a room ──────────────────────────────────────────────
            if msg_type == "join":
                room = data.get("room", "general")
                username = data.get("username", "Anonymous")
                connected_clients[room].add(websocket)

                # Send message history to new user
                for hist_msg in message_history[room][-50:]:
                    await websocket.send(json.dumps(hist_msg))

                # Notify everyone
                join_msg = {
                    "type": "system",
                    "text": f"{username} joined the room",
                    "room": room,
                    "timestamp": datetime.now().strftime("%H:%M:%S"),
                    "users": len(connected_clients[room])
                }
                await broadcast(room, join_msg)

            # ── Send a chat message ──────────────────────────────────────
            elif msg_type == "message":
                chat_msg = {
                    "type": "message",
                    "username": username,
                    "text": data.get("text", ""),
                    "room": room,
                    "timestamp": datetime.now().strftime("%H:%M:%S")
                }
                message_history[room].append(chat_msg)
                await broadcast(room, chat_msg)

    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        if room and websocket in connected_clients[room]:
            connected_clients[room].discard(websocket)
            if username:
                leave_msg = {
                    "type": "system",
                    "text": f"{username} left the room",
                    "room": room,
                    "timestamp": datetime.now().strftime("%H:%M:%S"),
                    "users": len(connected_clients[room])
                }
                await broadcast(room, leave_msg)

# ─── Start WebSocket server ──────────────────────────────────────────────────
async def main():
    print("🚀 Chat server running on ws://localhost:8765")
    async with websockets.serve(handle_connection, "localhost", 8765):
        await asyncio.Future()

if __name__ == "__main__":
    asyncio.run(main())
