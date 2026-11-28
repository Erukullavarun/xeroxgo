import logging
from typing import Dict, Set, Any, Optional
from fastapi import WebSocket, WebSocketDisconnect

logger = logging.getLogger("xeroxgo.websocket")

class ConnectionManager:
    def __init__(self):
        # Active connections grouped by channel
        # e.g. "admin", "tv", "order_{order_id}", "agent"
        self.channels: Dict[str, Set[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, channel: str):
        await websocket.accept()
        if channel not in self.channels:
            self.channels[channel] = set()
        self.channels[channel].add(websocket)
        logger.info(f"WebSocket client connected to channel: {channel}")

    def disconnect(self, websocket: WebSocket, channel: str):
        if channel in self.channels:
            self.channels[channel].discard(websocket)
            if not self.channels[channel]:
                del self.channels[channel]
        logger.info(f"WebSocket client disconnected from channel: {channel}")

    async def broadcast_to_channel(self, channel: str, message: Dict[str, Any]):
        """Broadcasts a JSON message to all listeners on a channel."""
        if channel in self.channels:
            dead_connections = set()
            for connection in self.channels[channel]:
                try:
                    await connection.send_json(message)
                except Exception as e:
                    logger.error(f"Error sending to WebSocket on {channel}: {e}")
                    dead_connections.add(connection)
            for dead in dead_connections:
                self.channels[channel].discard(dead)

    async def broadcast_order_update(self, order_id: str, status: str, token_number: str, data: Optional[Dict[str, Any]] = None):
        """Notifies customer tracking screen, admin dashboard, and TV display."""
        payload = {
            "type": "ORDER_STATUS_CHANGED",
            "order_id": order_id,
            "status": status,
            "token_number": token_number,
            "data": data or {}
        }
        # 1. Customer tracking channel
        await self.broadcast_to_channel(f"order_{order_id}", payload)
        # 2. Admin dashboard channel
        await self.broadcast_to_channel("admin", payload)
        # 3. TV Screen channel
        await self.broadcast_to_channel("tv", payload)

ws_manager = ConnectionManager()
