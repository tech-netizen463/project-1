#!/usr/bin/env python3
"""
Microphone -> Deepgram STT test.
Records your voice, sends to Deepgram, prints every transcript.
Run this to check if your voice is being captured and transcribed.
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
CHUNK_SIZE = 160   # 20ms at 8kHz
RECORD_SECONDS = 10


async def main():
    print("=" * 60)
    print("MICROPHONE -> DEEPGRAM STT TEST")
    print("=" * 60)
    print("Speak into your microphone when recording starts.")
    print("=" * 60)

    deepgram = DeepgramClient(settings.deepgram_api_key)
    dg_connection = deepgram.listen.asynclive.v("1")

    transcripts = []
    audio_levels = []

    async def on_message(connection, result, **kwargs):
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

    async def on_error(connection, error, **kwargs):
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
    print("[STT] Connected to Deepgram")

    audio = pyaudio.PyAudio()
    stream = audio.open(
        format=pyaudio.paInt16,
        channels=CHANNELS,
        rate=SAMPLE_RATE,
        input=True,
        frames_per_buffer=CHUNK_SIZE
    )

    print(f"[REC] Recording for {RECORD_SECONDS} seconds... SPEAK NOW!")
    frames = []
    max_rms = 0
    for i in range(0, int(SAMPLE_RATE / CHUNK_SIZE * RECORD_SECONDS)):
        pcm_data = stream.read(CHUNK_SIZE, exception_on_overflow=False)
        frames.append(pcm_data)
        rms = audioop.rms(pcm_data, 2)
        max_rms = max(max_rms, rms)
        audio_levels.append(rms)
        # Show a simple level bar every 25 chunks (~0.5 second)
        if i % 25 == 0:
            bar = "#" * min(rms // 50, 40)
            print(f"[AUDIO] level={rms:5d} max={max_rms:5d} {bar}")
        mulaw_data = audioop.lin2ulaw(pcm_data, 2)
        await dg_connection.send(mulaw_data)

    print("[REC] Recording complete")
    stream.stop_stream()
    stream.close()
    audio.terminate()

    # Signal end of speech
    await dg_connection.finalize()
    await asyncio.sleep(2)
    await dg_connection.finish()

    print("=" * 60)
    print(f"Max audio level: {max_rms}")
    print(f"Total transcripts: {len(transcripts)}")
    for t in transcripts:
        print(f"  - {t}")
    print("=" * 60)

    if max_rms < 100:
        print("WARNING: Audio level is very low. Speak closer to the mic.")
    if len(transcripts) == 0:
        print("RESULT: No transcripts received. Deepgram did not detect speech.")
    else:
        print("RESULT: STT IS WORKING - your speech was transcribed!")


if __name__ == "__main__":
    asyncio.run(main())
