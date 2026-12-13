"""
WebSocket message sender for Twilio Media Streams.
Runs as a background task per session to send audio back to Twilio.
"""
import asyncio
import json
import logging
from services.session import CallSession

logger = logging.getLogger(__name__)


class WebSocketSender:
    """Manages outgoing WebSocket messages to Twilio."""

    def __init__(self):
        self._sender_tasks: dict[str, asyncio.Task] = {}

    async def start_sender(self, session: CallSession, websocket):
        """Start the sender task for a session."""
        task = asyncio.create_task(self._sender_loop(session, websocket))
        self._sender_tasks[session.call_sid] = task
        logger.info(f"📤 WebSocket sender started for {session.call_sid}")

    async def _sender_loop(self, session: CallSession, websocket):
        """Continuously send messages from output queue to Twilio."""
        try:
            while session.is_active:
                try:
                    message = await asyncio.wait_for(
                        session.audio_output_queue.get(),
                        timeout=0.05
                    )
                    try:
                        await websocket.send_text(message)
                    except Exception as e:
                        logger.error(f"WebSocket send error: {e}")
                        break
                except asyncio.TimeoutError:
                    continue
                except Exception as e:
                    logger.error(f"Sender error: {e}")
                    break
        except asyncio.CancelledError:
            pass
        finally:
            logger.info(f"📤 WebSocket sender stopped for {session.call_sid}")

    async def stop_sender(self, call_sid: str):
        """Stop and cleanup sender task."""
        task = self._sender_tasks.pop(call_sid, None)
        if task:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass


# Global sender instance
ws_sender = WebSocketSender()