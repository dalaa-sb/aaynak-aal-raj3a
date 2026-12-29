"""WebSocket manager — handles real-time connections to the dashboard."""
import json
import logging
from typing import Dict
from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages WebSocket connections for real-time dashboard updates."""

    def __init__(self):
        self.active_connections: Dict[WebSocket, dict] = {}  # connection -> session

    async def connect(self, websocket: WebSocket, session: dict):
        await websocket.accept()
        self.active_connections[websocket] = session
        print(f"📡 Client connected. Total: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        self.active_connections.pop(websocket, None)
        print(f"📡 Client disconnected. Total: {len(self.active_connections)}")

    async def broadcast(self, data: dict):
        """Send data to ALL connected clients."""
        message = json.dumps(data, default=str)
        disconnected = []
        for connection in list(self.active_connections):
            try:
                await connection.send_text(message)
            except Exception:
                disconnected.append(connection)
        for conn in disconnected:
            self.active_connections.pop(conn, None)

    async def end_sessions(self, key: str, value: str):
        """Close the live feed of every session where session[key] == value."""
        for connection, session in list(self.active_connections.items()):
            if session[key] == value:
                self.active_connections.pop(connection, None)
                try:
                    await connection.close(code=1008, reason="Session ended")
                except RuntimeError:
                    logger.info("A live feed was already closed")

    async def send_personal(self, websocket: WebSocket, data: dict):
        await websocket.send_text(json.dumps(data, default=str))
