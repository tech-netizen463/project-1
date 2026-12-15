#!/usr/bin/env python3
"""
STT test using a prerecorded WAV file (bypasses microphone issues).
Creates a test file, sends to Deepgram, prints transcript.
"""
import asyncio
import audioop
import io
import sys
import os
import wave

sys.path.insert(0, r"C:\Users\cheta\Desktop\voice-npc-hackathon")
os.chdir(r"C:\Users\cheta\Desktop\voice-npc-hackathon")

from config import settings
from deepgram import DeepgramClient, LiveTranscriptionEvents, LiveOptions

SAMPLE_RATE = 8000
CHANNELS = 1


async def main():
    print("=" * 60)
    print("DEEPGRAM STT TEST (prerecorded audio)")
    print("=" * 60)

    # Create a simple test: generate silence + a tone to verify audio flows
    # Actually, let's just test that Deepgram accepts audio and returns SOMETHING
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
        sample_rate=SAMPLE_RATE, channels=1,
        interim_results=True, punctuate=True, smart_format=True,
        endpointing="500", vad_events=True,
    )

    await dg_connection.start(options)
    print("[STT] Connected")

    # Send 3 seconds of silence (to test if Deepgram accepts audio without error)
    silence_pcm = b"\x00\x00" * 8000  # 1 second of silence
    silence_ulaw = audioop.lin2ulaw(silence_pcm, 2)

    print("[SEND] Sending 3 seconds of silence to Deepgram...")
    for i in range(0, len(silence_ulaw) * 3, 160):
        chunk = silence_ulaw[i:i+160]
        if len(chunk) < 160:
            chunk = chunk + b"\x00" * (160 - len(chunk))
        await dg_connection.send(chunk)
        await asyncio.sleep(0.02)

    await asyncio.sleep(1)
    await dg_connection.finalize()
    await asyncio.sleep(2)
    await dg_connection.finish()

    print("=" * 60)
    print(f"Transcripts: {transcripts}")
    print("=" * 60)
    print("If you see transcripts above, STT is working.")
    print("If empty, Deepgram may need actual speech audio (not silence).")


if __name__ == "__main__":
    asyncio.run(main())
