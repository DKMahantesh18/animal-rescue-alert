import asyncio
import json
import logging
from typing import Dict, List, Optional, Any
from fastapi import WebSocket

logger = logging.getLogger("rescue_websocket")


class RescueConnectionManager:
    def __init__(self):
        # Map rescue/report_id -> list of active WebSocket connections
        self.active_connections: Dict[int, List[WebSocket]] = {}
        # Dashboard/NGO feed WebSocket connections (receive new reports, claimed alerts, live tracking updates)
        self.feed_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket, report_id: int, initial_snapshot: Optional[Dict[str, Any]] = None):
        await websocket.accept()
        if report_id not in self.active_connections:
            self.active_connections[report_id] = []
        self.active_connections[report_id].append(websocket)
        logger.info(f"WebSocket client connected to rescue #{report_id}. Listeners: {len(self.active_connections[report_id])}")

        # Send latest known tracking snapshot immediately on connect/reconnect
        snapshot = initial_snapshot
        if snapshot:
            try:
                await websocket.send_text(json.dumps(snapshot))
            except Exception as e:
                logger.warning(f"Failed sending initial snapshot for rescue #{report_id}: {e}")

    def disconnect(self, websocket: WebSocket, report_id: int):
        if report_id in self.active_connections:
            if websocket in self.active_connections[report_id]:
                self.active_connections[report_id].remove(websocket)
            if not self.active_connections[report_id]:
                del self.active_connections[report_id]
        logger.info(f"WebSocket client disconnected from rescue #{report_id}")

    async def connect_feed(self, websocket: WebSocket):
        await websocket.accept()
        self.feed_connections.append(websocket)
        logger.info(f"NGO feed WebSocket connected. Total feed listeners: {len(self.feed_connections)}")

    def disconnect_feed(self, websocket: WebSocket):
        if websocket in self.feed_connections:
            self.feed_connections.remove(websocket)
        logger.info("NGO feed WebSocket disconnected")

    async def broadcast_to_report(self, report_id: int, message: dict):
        if report_id not in self.active_connections:
            return

        dead_connections = []
        text_data = json.dumps(message)
        for connection in list(self.active_connections[report_id]):
            try:
                await connection.send_text(text_data)
            except Exception as e:
                logger.warning(f"Error sending to WebSocket on rescue #{report_id}: {e}")
                dead_connections.append(connection)

        for dead in dead_connections:
            self.disconnect(dead, report_id)

    async def broadcast_to_feed(self, message: dict):
        if not self.feed_connections:
            return

        dead_connections = []
        text_data = json.dumps(message)
        for connection in list(self.feed_connections):
            try:
                await connection.send_text(text_data)
            except Exception as e:
                logger.warning(f"Error sending to NGO feed WebSocket: {e}")
                dead_connections.append(connection)

        for dead in dead_connections:
            self.disconnect_feed(dead)

    async def broadcast_location_update(
        self,
        report_id: int,
        rescue_team_id: int,
        rescue_team_name: str,
        rescue_team_phone: Optional[str],
        latitude: float,
        longitude: float,
        distance_km: float,
        eta_minutes: int,
        status: str,
        timestamp: str,
        accuracy: Optional[float] = None,
        is_demo: bool = False,
    ):
        # Sanitized payload: never expose sensitive reporter/citizen information
        payload = {
            "type": "location_update",
            "report_id": report_id,
            "rescue_id": report_id,
            "rescue_team_id": rescue_team_id,
            "rescue_team_name": rescue_team_name,
            "rescue_team_phone": rescue_team_phone,
            "latitude": latitude,
            "longitude": longitude,
            "accuracy": accuracy,
            "is_demo": is_demo,
            "distance_km": distance_km,
            "eta_minutes": eta_minutes,
            "status": status,
            "timestamp": timestamp
        }
        await asyncio.gather(
            self.broadcast_to_report(report_id, payload),
            self.broadcast_to_feed(payload),
        )

    async def broadcast_status_update(
        self,
        report_id: int,
        status: str,
        rescue_team_id: Optional[int] = None,
        rescue_team_name: Optional[str] = None,
        rescue_team_phone: Optional[str] = None,
        timestamp: Optional[str] = None
    ):
        payload = {
            "type": "status_update",
            "report_id": report_id,
            "rescue_id": report_id,
            "status": status,
            "rescue_team_id": rescue_team_id,
            "rescue_team_name": rescue_team_name,
            "rescue_team_phone": rescue_team_phone,
            "timestamp": timestamp
        }
        await self.broadcast_to_report(report_id, payload)
        await self.broadcast_to_feed(payload)

    async def broadcast_new_report(self, report_payload: dict):
        payload = {
            "type": "new_report",
            "report": report_payload
        }
        await self.broadcast_to_feed(payload)

    async def broadcast_request_accepted(self, report_id: int, rescue_team_id: int, rescue_team_name: str, timestamp: str):
        payload = {
            "type": "request_accepted",
            "report_id": report_id,
            "rescue_id": report_id,
            "rescue_team_id": rescue_team_id,
            "rescue_team_name": rescue_team_name,
            "timestamp": timestamp
        }
        await self.broadcast_to_feed(payload)


rescue_ws_manager = RescueConnectionManager()
