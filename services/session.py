"""
Session management for concurrent calls.
"""
import asyncio
from dataclasses import dataclass, field
from typing import Dict, Optional
import base64
import audioop


@dataclass
class CallSession:
    call_sid: str
    from_number: str
    stream_sid: Optional[str] = None
    audio_input_queue: asyncio.Queue = field(default_factory=asyncio.Queue)
    audio_output_queue: asyncio.Queue = field(default_factory=asyncio.Queue)
    conversation_history: list = field(default_factory=list)
    is_active: bool = True
    bytes_buffer: bytes = b""

    def add_user_message(self, text: str):
        self.conversation_history.append({"role": "user", "content": text})

    def add_ai_message(self, text: str):
        self.conversation_history.append({"role": "assistant", "content": text})

    def get_recent_history(self, max_turns: int = 6) -> list:
        """Get recent conversation for context."""
        return self.conversation_history[-max_turns*2:]


class SessionManager:
    def __init__(self):
        self._sessions: Dict[str, CallSession] = {}
        self._lock = asyncio.Lock()

    async def create_session(self, call_sid: str, from_number: str) -> CallSession:
        async with self._lock:
            session = CallSession(call_sid=call_sid, from_number=from_number)
            self._sessions[call_sid] = session
            return session

    async def get_session(self, call_sid: str) -> Optional[CallSession]:
        async with self._lock:
            return self._sessions.get(call_sid)

    async def end_session(self, call_sid: str):
        async with self._lock:
            session = self._sessions.pop(call_sid, None)
            if session:
                session.is_active = False
                # Drain queues
                while not session.audio_input_queue.empty():
                    try: session.audio_input_queue.get_nowait()
                    except: break
                while not session.audio_output_queue.empty():
                    try: session.audio_output_queue.get_nowait()
                    except: break

    async def get_all_sessions(self) -> list:
        async with self._lock:
            return list(self._sessions.values())