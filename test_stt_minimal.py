#!/usr/bin/env python3
"""
Minimal Deepgram streaming test.
Tests if Deepgram returns ANY transcripts with minimal options.
"""
import asyncio
import audioop
import io
import sys
import os
import wave
import tempfile

sys.path.insert(0, r"C:\Users\cheta\Desktop\voice-npc-hackathon")
os.chdir(r"C:\Users\cheta\Desktop\voice-npc-hackathon")

from config import settings
from deepgram import DeepgramClient, LiveTranscriptionEvents, LiveOptions
import pyttsx3

SAMPLE_RATE = 8000
CHANNELS = 1
CHUNK_SIZE = 160


async def main():
    print("=" * 60)
    print("DEEPGRAM MINIMAL STREAMING TEST")
    print("=" * 60)
    print(f"API Key: {settings.deepgram_api_key[:10]}...")

    # Generate speech
    print("[TTS] Generating speech...")
    engine = pyttsx3.init()
    voices = engine.getProperty("voices") or []
    for v in voices:
        name = (v.name or "").lower()
        if any(k in name for k in ("zira", "hazel", "female", "susan")):
            engine.setProperty("voice", v.id)
            break
    engine.setProperty("rate", 150)

    test_text = "Hello world this is a test"
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp_path = tmp.name
    tmp.close()
    engine.save_to_file(test_text, tmp_path)
    engine.runAndWait()

    # Convert to u-law 8kHz
    with wave.open(tmp_path, "rb") as wf:
        orig_rate = wf.getframerate()
        orig_channels = wf.getnchannels()
        orig_sampwidth = wf.getsampwidth()
        pcm = wf.readframes(wf.getnframes())
    os.unlink(tmp_path)

    if orig_channels > 1:
        pcm = audioop.tomono(pcm, orig_sampwidth, 0.5, 0.5)
    if orig_sampwidth != 2:
        pcm = audioop.lin2lin(pcm, orig_sampwidth, 2)
    if orig_rate != 8000:
        pcm, _ = audioop.ratecv(pcm, 2, 1, orig_rate, 8000, None)

    ulaw = audioop.lin2ulaw(pcm, 2)
    print(f"   Audio: {len(ulaw)} bytes u-law ({len(ulaw)/8000:.1f}s)")

    # Deepgram - MINIMAL options
    deepgram = DeepgramClient(settings.deepgram_api_key)
    dg_connection = deepgram.listen.asynclive.v("1")

    all_messages = []
    transcripts = []

    async def on_message(*args, **kwargs):
        result = args[0] if args else kwargs.get("result")
        all_messages.append(result)
        # Print raw result type
        print(f"[MSG] type={type(result).__name__}")
        if hasattr(result, 'channel') and result.channel.alternatives:
            alt = result.channel.alternatives[0]
            text = alt.transcript.strip()
            is_final = getattr(result, 'is_final', False)
            speech_final = getattr(result, 'speech_final', False)
            transcripts.append(text)
            print(f"   transcript='{text}' final={is_final} speech_final={speech_final}")
        else:
            print(f"   No channel/alternatives. dir={[m for m in dir(result) if not m.startswith('_')]}")

    async def on_error(*args, **kwargs):
        error = args[0] if args else kwargs.get("error", kwargs.get("message", "Unknown"))
        print(f"[ERROR] {error}")

    async def on_open(*args, **kwargs):
        print("[OPEN] Deepgram connection opened")

    async def on_close(*args, **kwargs):
        print("[CLOSE] Deepgram connection closed")

    dg_connection.on(LiveTranscriptionEvents.Transcript, on_message)
    dg_connection.on(LiveTranscriptionEvents.Error, on_error)

    # MINIMAL options - just encoding and sample_rate
    options = LiveOptions(
        model="nova-2",
        language="en",
        encoding="mulaw",
        sample_rate=8000,
        channels=1,
    )

    print("[STT] Connecting with minimal options...")
    await dg_connection.start(options)
    print("[STT] Connected, sending audio...")

    # Send all audio at once
    await dg_connection.send(ulaw)
    await asyncio.sleep(2)

    # Try finalize
    try:
        await dg_connection.finalize()
        print("[STT] Finalized")
    except Exception as e:
        print(f"[STT] Finalize error: {e}")

    await asyncio.sleep(2)
    await dg_connection.finish()

    print("=" * 60)
    print(f"Total messages: {len(all_messages)}")
    print(f"Total transcripts: {len(transcripts)}")
    for t in transcripts:
        print(f"  - '{t}'")
    if len(all_messages) == 0:
        print("No messages received at all - Deepgram may not be processing")
    elif len(transcripts) == 0:
        print("Messages received but no transcripts - check audio format")


if __name__ == "__main__":
    asyncio.run(main())
