#!/usr/bin/env python3
"""
Microphone -> Deepgram STT test with VAD DISABLED.
If this returns transcripts, the issue is VAD sensitivity.
"""
import asyncio
import audioop
import pyaudio
import sys
import os

sys.path.insert(0, r"C:\Users\cheta\Desktop\voice-npc-hackathon")
os.chdir(r"C:\Users\cheta\Desktop\voice-npc-hackathon")

from config import settings
from deepgram import DeepgramClient, LiveTranscriptionEvents, LiveOptions

SAMPLE_RATE = 8000
CHANNELS = 1
CHUNK_SIZE = 160
RECORD_SECONDS = 10


async def main():
    print("=" * 60)
    print("MIC -> DEEPGRAM STT (VAD DISABLED)")
    print("=" * 60)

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

    # VAD DISABLED - should return interim results regardless
    options = LiveOptions(
        model="nova-2", language="en", encoding="mulaw",
        sample_rate=SAMPLE_RATE, channels=1,
        interim_results=True, punctuate=True, smart_format=True,
        endpointing="500",
        vad_events=False,  # DISABLED
    )

    await dg_connection.start(options)
    print("[STT] Connected (VAD disabled)")

    audio = pyaudio.PyAudio()
    stream = audio.open(
        format=pyaudio.paInt16,
        channels=CHANNELS,
        rate=SAMPLE_RATE,
        input=True,
        frames_per_buffer=CHUNK_SIZE
    )

    print(f"[REC] Recording for {RECORD_SECONDS} seconds... SPEAK LOUDLY!")
    frames = []
    for i in range(0, int(SAMPLE_RATE / CHUNK_SIZE * RECORD_SECONDS)):
        pcm_data = stream.read(CHUNK_SIZE, exception_on_overflow=False)
        frames.append(pcm_data)
        rms = audioop.rms(pcm_data, 2)
        if i % 25 == 0:
            bar = "#" * min(rms // 50, 40)
            print(f"[AUDIO] level={rms:5d} {bar}")
        mulaw_data = audioop.lin2ulaw(pcm_data, 2)
        await dg_connection.send(mulaw_data)

    print("[REC] Complete. Finalizing...")
    await dg_connection.finalize()
    await asyncio.sleep(2)
    await dg_connection.finish()

    print("=" * 60)
    print(f"Total transcripts: {len(transcripts)}")
    for t in transcripts:
        print(f"  - {t}")
    if transcripts:
        print("\n✅ STT WORKS with VAD disabled - issue was VAD sensitivity")
    else:
        print("\n❌ Still no transcripts - may be audio format or Deepgram config issue")


if __name__ == "__main__":
    asyncio.run(main())
