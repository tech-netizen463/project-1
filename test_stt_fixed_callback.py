#!/usr/bin/env python3
"""
Deepgram STT test with corrected callback signature.
Deepgram v3.3.0 passes (connection, result, **kwargs) to event handlers.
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
    print("DEEPGRAM STT - CORRECTED CALLBACK TEST")
    print("=" * 60)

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

    test_text = "Hello world this is a test of speech to text"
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

    # Deepgram
    deepgram = DeepgramClient(settings.deepgram_api_key)
    dg_connection = deepgram.listen.asynclive.v("1")

    transcripts = []

    async def on_message(connection, result, **kwargs):
        """Callback receives (connection, result, **kwargs)"""
        print(f"[MSG] result type: {type(result).__name__}")
        if not hasattr(result, 'channel') or not result.channel.alternatives:
            print(f"   No channel/alternatives. Available: {[m for m in dir(result) if not m.startswith('_')]}")
            return
        alt = result.channel.alternatives[0]
        text = alt.transcript.strip()
        is_final = getattr(result, 'is_final', False)
        speech_final = getattr(result, 'speech_final', False)
        transcripts.append(text)
        tag = "FINAL" if is_final else ("SPEECH_END" if speech_final else "interim")
        print(f"[{tag}] '{text}'")

    async def on_error(connection, error, **kwargs):
        print(f"[ERROR] {error}")

    dg_connection.on(LiveTranscriptionEvents.Transcript, on_message)
    dg_connection.on(LiveTranscriptionEvents.Error, on_error)

    options = LiveOptions(
        model="nova-2",
        language="en",
        encoding="mulaw",
        sample_rate=8000,
        channels=1,
        interim_results=True,
        punctuate=True,
        smart_format=True,
        endpointing="500",
        vad_events=True,
    )

    print("[STT] Connecting...")
    await dg_connection.start(options)
    print("[STT] Connected, sending audio...")

    await dg_connection.send(ulaw)
    await asyncio.sleep(2)

    try:
        await dg_connection.finalize()
        print("[STT] Finalized")
    except Exception as e:
        print(f"[STT] Finalize error: {e}")

    await asyncio.sleep(2)
    await dg_connection.finish()

    print("=" * 60)
    print(f"Total transcripts: {len(transcripts)}")
    for t in transcripts:
        print(f"  - '{t}'")
    if transcripts:
        print("\n✅ Deepgram STT IS WORKING! Fix the callbacks in audio_pipeline.py")
    else:
        print("\n❌ Still no transcripts - Deepgram config or API key issue")


if __name__ == "__main__":
    asyncio.run(main())
