#!/usr/bin/env python3
"""
Generated speech -> Deepgram STT test.
Uses pyttsx3 to create speech audio, sends to Deepgram, checks if it transcribes.
Isolates whether the issue is microphone/audio or Deepgram config.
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
    print("Generated Speech -> Deepgram STT TEST")
    print("=" * 60)

    # Step 1: Generate speech with pyttsx3
    print("[TTS] Generating speech with pyttsx3...")
    engine = pyttsx3.init()
    voices = engine.getProperty("voices") or []
    for v in voices:
        name = (v.name or "").lower()
        if any(k in name for k in ("zira", "hazel", "female", "susan")):
            engine.setProperty("voice", v.id)
            break
    engine.setProperty("rate", 150)

    test_text = "Hello, this is a test of the deepgram speech to text system."
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp_path = tmp.name
    tmp.close()
    engine.save_to_file(test_text, tmp_path)
    engine.runAndWait()

    # Step 2: Read WAV and convert to μ-law 8kHz
    print("[CONVERT] Reading WAV and converting to u-law 8kHz...")
    with wave.open(tmp_path, "rb") as wf:
        orig_rate = wf.getframerate()
        orig_channels = wf.getnchannels()
        orig_sampwidth = wf.getsampwidth()
        pcm = wf.readframes(wf.getnframes())
    os.unlink(tmp_path)

    print(f"   Original: {orig_rate}Hz, {orig_channels}ch, {orig_sampwidth*8}bit")

    # Downmix to mono
    if orig_channels > 1:
        pcm = audioop.tomono(pcm, orig_sampwidth, 0.5, 0.5)
    # Ensure 16-bit
    if orig_sampwidth != 2:
        pcm = audioop.lin2lin(pcm, orig_sampwidth, 2)
    # Resample to 8kHz
    if orig_rate != 8000:
        pcm, _ = audioop.ratecv(pcm, 2, 1, orig_rate, 8000, None)

    # Convert to μ-law
    ulaw = audioop.lin2ulaw(pcm, 2)
    print(f"   Converted: {len(ulaw)} bytes u-law ({len(ulaw)/8000:.1f}s audio)")

    # Step 3: Send to Deepgram
    print("[STT] Sending to Deepgram...")
    deepgram = DeepgramClient(settings.deepgram_api_key)
    dg_connection = deepgram.listen.asynclive.v("1")

    transcripts = []

    async def on_message(*args, **kwargs):
        result = args[0] if args else kwargs.get("result")
        if not hasattr(result, 'channel') or not result.channel.alternatives:
            return
        alt = result.channel.alternatives[0]
        text = alt.transcript.strip()
        if not text:
            return
        is_final = getattr(result, 'is_final', False)
        speech_final = getattr(result, 'speech_final', False)
        transcripts.append(text)
        tag = "FINAL" if is_final else ("SPEECH_END" if speech_final else "interim")
        print(f"[{tag}] {text}")

    async def on_error(*args, **kwargs):
        error = args[0] if args else kwargs.get("error", kwargs.get("message", "Unknown"))
        print(f"[DEEPGRAM ERROR] {error}")

    dg_connection.on(LiveTranscriptionEvents.Transcript, on_message)
    dg_connection.on(LiveTranscriptionEvents.Error, on_error)

    options = LiveOptions(
        model="nova-2", language="en", encoding="mulaw",
        sample_rate=8000, channels=1,
        interim_results=True, punctuate=True, smart_format=True,
        endpointing="500", vad_events=True,
    )

    await dg_connection.start(options)
    print("[STT] Connected")

    # Send in 20ms chunks
    print("[SEND] Sending audio chunks to Deepgram...")
    for i in range(0, len(ulaw), CHUNK_SIZE):
        chunk = ulaw[i:i+CHUNK_SIZE]
        if len(chunk) < CHUNK_SIZE:
            chunk = chunk + b"\x00" * (CHUNK_SIZE - len(chunk))
        await dg_connection.send(chunk)
        await asyncio.sleep(0.02)

    await asyncio.sleep(1)
    await dg_connection.finalize()
    await asyncio.sleep(2)
    await dg_connection.finish()

    print("=" * 60)
    print(f"Total transcripts: {len(transcripts)}")
    for t in transcripts:
        print(f"  - {t}")
    if transcripts:
        print("\n✅ Deepgram CAN transcribe - issue is microphone/VAD sensitivity")
    else:
        print("\n❌ Deepgram returns nothing even with generated speech")
        print("   Possible causes: API key plan, encoding mismatch, or Deepgram config")


if __name__ == "__main__":
    asyncio.run(main())
