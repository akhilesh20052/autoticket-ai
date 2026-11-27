from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from app.core.websocket_manager import ws_manager
import logging

logger = logging.getLogger(__name__)

router = APIRouter(tags=["WebSocket"])

@router.websocket("/ws/tickets")
async def websocket_ticket_updates(websocket: WebSocket):
    """WebSocket connection for real-time live ticket events and notifications."""
    await ws_manager.connect(websocket)
    try:
        while True:
            # Keep connection alive, listen for client heartbeats or pings
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text('{"type": "pong"}')
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception as e:
        logger.warning(f"WebSocket error: {e}")
        ws_manager.disconnect(websocket)
