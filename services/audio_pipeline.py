"""
Real-time Audio Pipeline: STT → LLM → TTS
Handles Twilio μ-law 8kHz audio streaming.
"""
import asyncio
import base64
import audioop
import io
import json
import logging
import os
import tempfile
import wave
from typing import Optional
from dataclasses import dataclass

from deepgram import DeepgramClient, LiveTranscriptionEvents, LiveOptions, Microphone
from config import settings, SAMPLE_RATE, CHUNK_SIZE
from services.session import CallSession
from services.persona import ShipAIPersona

# pyttsx3 — open-source, offline TTS using Windows SAPI voices (no API key, no payment)
try:
    import pyttsx3
    _PYTTSX3_AVAILABLE = True
except Exception:  # pragma: no cover
    _PYTTSX3_AVAILABLE = False

logger = logging.getLogger(__name__)


@dataclass
class PipelineConfig:
    stt_language: str = "en"
    stt_model: str = "nova-2"
    tts_voice_id: str = "local"  # pyttsx3 local voice (selected in _get_tts_engine)
    tts_model: str = "pyttsx3"   # local open-source TTS
    silence_threshold_ms: int = 800  # End of speech detection
    min_speech_ms: int = 300  # Minimum speech duration


class AudioPipeline:
    def __init__(self, config: PipelineConfig = None):
        self.config = config or PipelineConfig()
        self.deepgram = DeepgramClient(settings.deepgram_api_key)
        self.persona = ShipAIPersona()

        # Per-session state
        self._stt_connections: dict[str, any] = {}
        self._tts_tasks: dict[str, asyncio.Task] = {}
        # Note: STT uses its own internal buffers, no need to store them here
        self._speech_timers: dict[str, asyncio.Task] = {}

    async def run(self, session: CallSession, websocket, persona: ShipAIPersona):
        """
        Main pipeline loop. Receives caller audio from session queue,
        processes through STT, gets LLM response, sends TTS audio back via WebSocket.
        """
        logger.info(f"🎙️ Pipeline started for {session.call_sid}")

        # Start Deepgram streaming connection
        stt_ws = await self._start_stt(session)
        if not stt_ws:
            logger.error("Failed to start STT")
            return

        self._stt_connections[session.call_sid] = stt_ws

        try:
            # Process audio input queue
            chunks_sent = 0
            while session.is_active:
                try:
                    # Wait for audio with timeout
                    payload = await asyncio.wait_for(
                        session.audio_input_queue.get(),
                        timeout=0.1
                    )
                    # Send to Deepgram (μ-law bytes)
                    await self._send_to_stt(session.call_sid, payload)
                    chunks_sent += 1
                    if chunks_sent % 50 == 0:
                        logger.info(f"📥 Pipeline: sent {chunks_sent} audio chunks to Deepgram")

                except asyncio.TimeoutError:
                    continue
                except Exception as e:
                    logger.error(f"Pipeline input error: {e}")
                    break

        finally:
            await self.cleanup_session(session.call_sid)

    async def _start_stt(self, session: CallSession):
        """Initialize Deepgram live transcription."""
        try:
            # Create live transcription connection
            connection = self.deepgram.listen.asynclive.v("1")

            options = LiveOptions(
                model=self.config.stt_model,
                language=self.config.stt_language,
                encoding="mulaw",
                sample_rate=SAMPLE_RATE,
                channels=1,
                interim_results=True,
                punctuate=True,
                smart_format=True,
                endpointing=self.config.silence_threshold_ms,
                vad_events=True,
            )

            async def on_message(connection, result, **kwargs):
                await self._handle_stt_result(session, result)

            async def on_error(connection, error, **kwargs):
                logger.error(f"Deepgram error: {error}")

            connection.on(LiveTranscriptionEvents.Transcript, on_message)
            connection.on(LiveTranscriptionEvents.Error, on_error)

            await connection.start(options)
            logger.info(f"🎤 Deepgram STT started for {session.call_sid}")
            return connection

        except Exception as e:
            logger.error(f"Failed to start STT: {e}")
            return None

    async def _send_to_stt(self, call_sid: str, mulaw_payload: str):
        """Send base64 μ-law audio to Deepgram."""
        connection = self._stt_connections.get(call_sid)
        if connection:
            try:
                # Decode base64 to bytes
                audio_bytes = base64.b64decode(mulaw_payload)
                await connection.send(audio_bytes)
                logger.debug(f"📤 Sent {len(audio_bytes)} bytes to Deepgram")
            except Exception as e:
                logger.error(f"STT send error: {e}")

    async def _handle_stt_result(self, session: CallSession, result):
        """Process STT result - trigger LLM + TTS on final transcript."""
        if not hasattr(result, 'channel') or not result.channel.alternatives:
            return

        alternative = result.channel.alternatives[0]
        transcript = alternative.transcript.strip()
        is_final = getattr(result, 'is_final', False)
        speech_final = getattr(result, 'speech_final', False)

        if not transcript:
            return

        logger.info(f"🎤 STT: '{transcript}' (is_final={is_final}, speech_final={speech_final})")

        # On is_final (final transcript), process through LLM
        # Using is_final instead of speech_final for better reliability on phone audio
        if is_final and transcript:
            logger.info(f"🗣️ User said: {transcript}")
            logger.info(f"🔄 Triggering LLM → TTS pipeline for {session.call_sid}")
            await self._process_utterance(session, transcript)
            await self._process_utterance(session, transcript)
        elif is_final and transcript:
            logger.info(f"📝 Interim final: {transcript}")

    async def _process_utterance(self, session: CallSession, text: str):
        """Process complete utterance: LLM → TTS → stream audio back."""
        try:
            logger.info(f"🧠 Starting LLM processing for {session.call_sid}")
            # Get streaming LLM response
            full_response = ""
            async for token in self.persona.process_streaming(session, text):
                full_response += token

            if full_response.strip():
                logger.info(f"🤖 AI response: {full_response}")
                logger.info(f"🔊 Starting TTS stream for {session.call_sid}")
                # Stream TTS audio back to Twilio
                await self._stream_tts(session, full_response.strip())
                logger.info(f"✅ TTS stream complete for {session.call_sid}")
            else:
                logger.warning(f"⚠️ Empty LLM response for {session.call_sid}")

        except Exception as e:
            logger.error(f"❌ Utterance processing error: {e}")
            import traceback
            traceback.print_exc()

    def _get_tts_engine(self):
        """Create a fresh pyttsx3 engine (SAPI COM objects are not thread-safe to share)."""
        if not _PYTTSX3_AVAILABLE:
            raise RuntimeError(
                "pyttsx3 not installed. Run: pip install pyttsx3"
            )
        engine = pyttsx3.init()
        voices = engine.getProperty("voices") or []
        # Prefer a female/clear voice if available (Zira/Hazel on Windows)
        for v in voices:
            name = (v.name or "").lower()
            if any(k in name for k in ("zira", "hazel", "female", "susan")):
                engine.setProperty("voice", v.id)
                break
        engine.setProperty("rate", 150)
        return engine

    async def _stream_tts(self, session: CallSession, text: str):
        """Generate TTS audio locally with pyttsx3 and stream μ-law to Twilio."""
        try:
            loop = asyncio.get_running_loop()

            def synthesize():
                engine = self._get_tts_engine()
                tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
                tmp_path = tmp.name
                tmp.close()
                engine.save_to_file(text, tmp_path)
                engine.runAndWait()
                with open(tmp_path, "rb") as f:
                    data = f.read()
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
                return data

            wav_bytes = await loop.run_in_executor(None, synthesize)

            # Parse WAV and convert to μ-law 8kHz mono for Twilio
            with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
                sample_rate = wf.getframerate()
                channels = wf.getnchannels()
                sampwidth = wf.getsampwidth()
                pcm = wf.readframes(wf.getnframes())

            # Downmix to mono
            if channels > 1:
                pcm = audioop.tomono(pcm, sampwidth, 0.5, 0.5)
                sampwidth = 2
            # Ensure 16-bit PCM
            if sampwidth != 2:
                pcm = audioop.lin2lin(pcm, sampwidth, 2)
            # Resample to 8kHz
            if sample_rate != 8000:
                pcm, _ = audioop.ratecv(pcm, 2, 1, sample_rate, 8000, None)

            ulaw = audioop.lin2ulaw(pcm, 2)

            # Stream in 20ms chunks (160 μ-law bytes at 8kHz), paced to real-time
            chunk_size = 160
            mark_counter = 0
            chunks_sent = 0
            for i in range(0, len(ulaw), chunk_size):
                if not session.is_active:
                    break
                payload = base64.b64encode(ulaw[i : i + chunk_size]).decode("ascii")
                media_msg = {
                    "event": "media",
                    "streamSid": session.stream_sid,
                    "media": {"payload": payload},
                }
                await session.audio_output_queue.put(json.dumps(media_msg))
                chunks_sent += 1

                mark_counter += 1
                if mark_counter % 10 == 0:
                    mark_msg = {
                        "event": "mark",
                        "streamSid": session.stream_sid,
                        "mark": {"name": f"mark-{mark_counter}"},
                    }
                    await session.audio_output_queue.put(json.dumps(mark_msg))

                await asyncio.sleep(0.02)  # 20ms pacing

            logger.debug(f"🔊 Local TTS streamed: {len(text)} chars, {chunks_sent} chunks")

        except Exception as e:
            logger.error(f"❌ Local TTS error: {e}")
            import traceback
            traceback.print_exc()

    async def cleanup_session(self, call_sid: str):
        """Clean up session resources."""
        logger.info(f"🧹 Cleaning up pipeline for {call_sid}")

        # Close Deepgram connection
        connection = self._stt_connections.pop(call_sid, None)
        if connection:
            try:
                await connection.finish()
            except:
                pass

        # Cancel TTS task
        task = self._tts_tasks.pop(call_sid, None)
        if task:
            task.cancel()

        # Clear buffers
        # No _stt_buffers to clear anymore

        logger.info(f"✅ Pipeline cleanup complete for {call_sid}")