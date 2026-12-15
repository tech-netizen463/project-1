#!/usr/bin/env python3
"""
Local voice pipeline test: Mic → Deepgram STT → LLM → pyttsx3 TTS → Speaker
Tests the complete audio pipeline without Twilio.
"""
import asyncio
import audioop
import base64
import io
import os
import pyaudio
import tempfile
import wave
from config import settings
from deepgram import DeepgramClient, LiveTranscriptionEvents, LiveOptions
from services.persona import ShipAIPersona
from services.session import SessionManager, CallSession

# pyttsx3 — open-source local TTS (no API key, no payment)
try:
    import pyttsx3
    _PYTTSX3_AVAILABLE = True
except Exception:
    _PYTTSX3_AVAILABLE = False

# Audio config (matching Twilio: 8kHz μ-law)
SAMPLE_RATE = 8000
CHANNELS = 1
CHUNK_SIZE = 160  # 20ms at 8kHz
FORMAT = pyaudio.paInt16  # We'll convert to μ-law for Deepgram

# For recording test
RECORD_SECONDS = 5
OUTPUT_FILE = "test_recording.wav"


def pcm_to_mulaw(pcm_data: bytes) -> bytes:
    """Convert 16-bit PCM to μ-law."""
    return audioop.lin2ulaw(pcm_data, 2)


def mulaw_to_pcm(mulaw_data: bytes) -> bytes:
    """Convert μ-law to 16-bit PCM."""
    return audioop.ulaw2lin(mulaw_data, 2)


async def test_stt_llm_tts():
    """Test full pipeline with microphone input."""
    print("[MIC] Local Voice Pipeline Test")
    print("=" * 50)
    print(f"Speak into microphone for {RECORD_SECONDS} seconds...")
    print("=" * 50)

    # Initialize clients
    deepgram = DeepgramClient(settings.deepgram_api_key)
    persona = ShipAIPersona()
    session_mgr = SessionManager()
    session = await session_mgr.create_session("local-test", "local-user")

    # Audio capture
    audio = pyaudio.PyAudio()
    stream = audio.open(
        format=FORMAT,
        channels=CHANNELS,
        rate=SAMPLE_RATE,
        input=True,
        frames_per_buffer=CHUNK_SIZE
    )

    # Deepgram connection
    dg_connection = deepgram.listen.asynclive.v("1")
    transcript_parts = []
    final_transcript = ""

    async def on_message(connection, result, **kwargs):
        nonlocal final_transcript
        if not hasattr(result, 'channel') or not result.channel.alternatives:
            return
        alt = result.channel.alternatives[0]
        text = alt.transcript.strip()
        if not text:
            return
        is_final = getattr(result, 'is_final', False)
        speech_final = getattr(result, 'speech_final', False)
        if is_final:
            transcript_parts.append(text)
            print(f"[STT] Interim: {text}")
        if speech_final:
            final_transcript = " ".join(transcript_parts)
            print(f"[STT] Final: {final_transcript}")

    async def on_error(connection, error, **kwargs):
        print(f"[ERR] Deepgram error: {error}")

    dg_connection.on(LiveTranscriptionEvents.Transcript, on_message)
    dg_connection.on(LiveTranscriptionEvents.Error, on_error)

    options = LiveOptions(
        model="nova-2",
        language="en",
        encoding="mulaw",
        sample_rate=SAMPLE_RATE,
        channels=1,
        interim_results=True,
        punctuate=True,
        smart_format=True,
        endpointing=800,
        vad_events=True,
    )

    await dg_connection.start(options)
    print("[STT] Deepgram STT connected")

    # Record and send audio
    print(f"\n[REC] Recording for {RECORD_SECONDS} seconds... Speak now!")
    frames = []
    for _ in range(0, int(SAMPLE_RATE / CHUNK_SIZE * RECORD_SECONDS)):
        pcm_data = stream.read(CHUNK_SIZE, exception_on_overflow=False)
        frames.append(pcm_data)
        # Convert to μ-law and send to Deepgram
        mulaw_data = pcm_to_mulaw(pcm_data)
        await dg_connection.send(mulaw_data)

    print("[REC] Recording complete")
    stream.stop_stream()
    stream.close()
    audio.terminate()

    # Save recording for reference
    wf = wave.open(OUTPUT_FILE, 'wb')
    wf.setnchannels(CHANNELS)
    wf.setsampwidth(audio.get_sample_size(FORMAT))
    wf.setframerate(SAMPLE_RATE)
    wf.writeframes(b''.join(frames))
    wf.close()
    print(f"[FILE] Saved recording to {OUTPUT_FILE}")

    # Signal end of speech to Deepgram
    await dg_connection.finalize()

    # Wait for final transcript
    await asyncio.sleep(2)
    await dg_connection.finish()

    if not final_transcript:
        print("[ERR] No transcript received")
        return

    print(f"\n[YOU] {final_transcript}")

    # Process through LLM
    print("\n[LLM] Sending to LLM (MOTHER)...")
    try:
        ai_response = await persona.process_text(session, final_transcript)
        print(f"[MOTHER] {ai_response}")
    except Exception as e:
        print(f"[ERR] LLM error: {e}")
        return

    # Generate TTS (pyttsx3 local)
    print("\n[TTS] Generating TTS (pyttsx3 local)...")
    try:
        if not _PYTTSX3_AVAILABLE:
            print("[ERR] pyttsx3 not installed. Run: pip install pyttsx3")
            return

        engine = pyttsx3.init()
        voices = engine.getProperty("voices") or []
        for v in voices:
            name = (v.name or "").lower()
            if any(k in name for k in ("zira", "hazel", "female", "susan")):
                engine.setProperty("voice", v.id)
                break
        engine.setProperty("rate", 150)

        tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp_path = tmp.name
        tmp.close()
        engine.save_to_file(ai_response, tmp_path)
        engine.runAndWait()

        with wave.open(tmp_path, "rb") as wf:
            sr = wf.getframerate()
            ch = wf.getnchannels()
            sw = wf.getsampwidth()
            pcm = wf.readframes(wf.getnframes())
        os.unlink(tmp_path)

        if ch > 1:
            pcm = audioop.tomono(pcm, sw, 0.5, 0.5)
            sw = 2
        if sw != 2:
            pcm = audioop.lin2lin(pcm, sw, 2)
        if sr != 8000:
            pcm, _ = audioop.ratecv(pcm, 2, 1, sr, 8000, None)
        ulaw = audioop.lin2ulaw(pcm, 2)

        # Playback
        audio = pyaudio.PyAudio()
        out_stream = audio.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=8000,
            output=True
        )
        print("[TTS] Playing response...")
        for i in range(0, len(ulaw), 160):
            pcm_chunk = audioop.ulaw2lin(ulaw[i:i+160], 2)
            out_stream.write(pcm_chunk)
        out_stream.stop_stream()
        out_stream.close()
        audio.terminate()
        print("[OK] Playback complete")

    except Exception as e:
        print(f"[ERR] TTS error: {e}")

    await session_mgr.end_session(session.call_sid)


async def test_with_file():
    """Test pipeline with a pre-recorded WAV file."""
    print("[FILE] Testing with pre-recorded file...")

    # Load WAV file
    with wave.open(OUTPUT_FILE, 'rb') as wf:
        assert wf.getframerate() == SAMPLE_RATE
        assert wf.getnchannels() == CHANNELS
        pcm_data = wf.readframes(wf.getnframes())

    # Convert to μ-law
    mulaw_data = pcm_to_mulaw(pcm_data)

    # Send to Deepgram
    deepgram = DeepgramClient(settings.deepgram_api_key)
    dg_connection = deepgram.listen.asynclive.v("1")
    transcript = ""

    async def on_msg(connection, result, **kwargs):
        nonlocal transcript
        if hasattr(result, 'channel') and result.channel.alternatives:
            text = result.channel.alternatives[0].transcript.strip()
            if text and getattr(result, 'speech_final', False):
                transcript = text

    dg_connection.on(LiveTranscriptionEvents.Transcript, on_msg)

    options = LiveOptions(
        model="nova-2", language="en", encoding="mulaw",
        sample_rate=SAMPLE_RATE, channels=1,
        interim_results=True, punctuate=True, smart_format=True,
        endpointing=800, vad_events=True,
    )
    await dg_connection.start(options)

    # Send in chunks
    chunk_size = 320  # μ-law bytes
    for i in range(0, len(mulaw_data), chunk_size):
        await dg_connection.send(mulaw_data[i:i+chunk_size])
        await asyncio.sleep(0.02)

    await dg_connection.finalize()

    await asyncio.sleep(2)
    await dg_connection.finish()

    if transcript:
        print(f"[STT] Transcript: {transcript}")
        persona = ShipAIPersona()
        session_mgr = SessionManager()
        session = await session_mgr.create_session("file-test", "local-user")
        response = await persona.process_text(session, transcript)
        print(f"[MOTHER] {response}")
        await session_mgr.end_session(session.call_sid)
    else:
        print("[ERR] No transcript")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--file":
        asyncio.run(test_with_file())
    else:
        asyncio.run(test_stt_llm_tts())