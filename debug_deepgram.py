import asyncio, wave, audioop
from deepgram import DeepgramClient, LiveTranscriptionEvents, LiveOptions
from config import settings

async def test():
    deepgram = DeepgramClient(settings.deepgram_api_key)
    connection = deepgram.listen.asynclive.v("1")
    
    events_received = []
    
    async def on_message(connection, result, **kwargs):
        events_received.append(("transcript", result))
        is_final = getattr(result, "is_final", "N/A")
        speech_final = getattr(result, "speech_final", "N/A")
        text = "N/A"
        if hasattr(result, "channel") and result.channel.alternatives:
            text = result.channel.alternatives[0].transcript
        print(f"TRANSCRIPT: is_final={is_final}, speech_final={speech_final}, text='{text}'")
    
    async def on_error(connection, error, **kwargs):
        events_received.append(("error", error))
        print(f"ERROR: {error}")
    
    async def on_speech_started(connection, event, **kwargs):
        events_received.append(("speech_started", event))
        print(f"SPEECH STARTED: {event}")
    
    async def on_utterance_end(connection, event, **kwargs):
        events_received.append(("utterance_end", event))
        print(f"UTTERANCE END: {event}")
    
    async def on_open(connection, event, **kwargs):
        print("Deepgram connection opened")
    
    connection.on(LiveTranscriptionEvents.Transcript, on_message)
    connection.on(LiveTranscriptionEvents.Error, on_error)
    connection.on(LiveTranscriptionEvents.SpeechStarted, on_speech_started)
    connection.on(LiveTranscriptionEvents.UtteranceEnd, on_utterance_end)
    connection.on(LiveTranscriptionEvents.Open, on_open)
    
    options = LiveOptions(
        model="nova-2", language="en", encoding="mulaw",
        sample_rate=8000, channels=1,
        interim_results=True, punctuate=True, smart_format=True,
        endpointing=800, vad_events=True,
    )
    
    await connection.start(options)
    print("Waiting for audio processing...")
    
    with wave.open("test_recording.wav", "rb") as wf:
        pcm = wf.readframes(wf.getnframes())
    
    mulaw = audioop.lin2ulaw(pcm, 2)
    print(f"Sending {len(mulaw)} bytes of mu-law audio...")
    
    chunk_size = 320
    for i in range(0, len(mulaw), chunk_size):
        await connection.send(mulaw[i:i+chunk_size])
        await asyncio.sleep(0.02)
    
    await connection.finalize()
    await asyncio.sleep(3)
    await connection.finish()
    print(f"Total events: {len(events_received)}")
    for evt in events_received:
        print(f"  {evt[0]}")

asyncio.run(test())
