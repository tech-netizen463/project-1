"""
Voice-First NPC: Sci-Fi Ship AI
Twilio Media Streams + Custom LLM + TTS Pipeline
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import Response, HTMLResponse
from twilio.twiml.voice_response import VoiceResponse, Connect, Stream
from twilio.rest import Client
import json
import logging
import asyncio

from config import settings
from services.audio_pipeline import AudioPipeline
from services.persona import ShipAIPersona
from services.session import SessionManager
from services.websocket_sender import ws_sender

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global managers
session_manager = SessionManager()
audio_pipeline = AudioPipeline()
persona = ShipAIPersona()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🚀 Starting Ship AI Voice NPC Server")
    logger.info(f"   Ship: {settings.ship_name}")
    logger.info(f"   AI: {settings.ai_designation}")
    logger.info(f"   Mission: {settings.mission_classification}")
    yield
    logger.info("🛑 Shutting down...")


app = FastAPI(title="Ship AI Voice NPC", lifespan=lifespan)


@app.get("/health")
async def health():
    return {"status": "operational", "ship": settings.ship_name, "ai": settings.ai_designation}


@app.get("/v1/models")
async def models():
    """Silence OpenAI client model probing (harmless internal request)."""
    return {"data": []}


@app.get("/favicon.ico")
async def favicon():
    """Silence browser favicon requests for clean demo logs."""
    from fastapi.responses import Response
    return Response(content="", status_code=204)


@app.post("/webhook/voice")
async def voice_webhook(request: Request):
    """
    Twilio calls this when someone dials the Twilio number.
    Returns TwiML to start a Media Stream WebSocket.
    """
    form = await request.form()
    call_sid = form.get("CallSid", "unknown")
    from_number = form.get("From", "unknown")
    to_number = form.get("To", "unknown")

    logger.info(f"📞 Incoming call: {call_sid} from {from_number} to {to_number}")

    # Create session for this call
    session = await session_manager.create_session(call_sid, from_number)

    # Build TwiML response with Media Stream
    response = VoiceResponse()
    response.say(
        f"Welcome aboard the {settings.ship_name}. "
        f"I am {settings.ai_designation}, your ship's computer. "
        f"All systems nominal. How may I assist you, crew member?",
        voice="Polly.Amy",
        language="en-GB"
    )

    connect = Connect()
    stream = Stream(
        url=f"wss://{settings.public_url.replace('https://', '')}/media-stream/{call_sid}",
        track="inbound_track"
    )
    connect.append(stream)
    response.append(connect)

    # Keep connection alive
    response.pause(length=3600)

    return Response(content=str(response), media_type="application/xml")


@app.websocket("/media-stream/{call_sid}")
async def media_stream(websocket: WebSocket, call_sid: str):
    """
    WebSocket endpoint for Twilio Media Streams.
    Receives caller audio (μ-law 8kHz), sends AI audio response.
    """
    await websocket.accept()
    logger.info(f"🔌 Media Stream connected: {call_sid}")

    session = await session_manager.get_session(call_sid)
    if not session:
        logger.error(f"❌ No session for {call_sid}")
        await websocket.close()
        return

    # Start WebSocket sender for outgoing audio
    sender_task = asyncio.create_task(ws_sender.start_sender(session, websocket))

    # Start audio pipeline for this session
    pipeline_task = asyncio.create_task(
        audio_pipeline.run(session, websocket, persona)
    )

    try:
        async for message in websocket.iter_text():
            data = json.loads(message)
            await handle_twilio_message(session, data, websocket)
    except WebSocketDisconnect:
        logger.info(f"🔌 Media Stream disconnected: {call_sid}")
    except Exception as e:
        logger.error(f"❌ WebSocket error: {e}")
    finally:
        pipeline_task.cancel()
        sender_task.cancel()
        await ws_sender.stop_sender(call_sid)
        await session_manager.end_session(call_sid)
        await audio_pipeline.cleanup_session(call_sid)


async def handle_twilio_message(session, data: dict, websocket: WebSocket):
    """Process incoming Twilio Media Stream messages."""
    event = data.get("event")

    if event == "start":
        logger.info(f"🎵 Stream started: {data.get('start', {}).get('streamSid')}")
        session.stream_sid = data["start"]["streamSid"]

    elif event == "media":
        # Caller audio payload (μ-law base64)
        payload = data["media"]["payload"]
        logger.debug(f"📥 Received media from Twilio: {len(payload)} bytes")
        await session.audio_input_queue.put(payload)

    elif event == "mark":
        # Our sent audio has been played
        logger.debug(f"✅ Mark: {data['mark']['name']}")

    elif event == "stop":
        logger.info(f"🛑 Stream stopped: {data.get('stop', {})}")


@app.post("/webhook/status")
async def call_status(request: Request):
    """Track call status changes."""
    form = await request.form()
    call_sid = form.get("CallSid")
    status = form.get("CallStatus")
    logger.info(f"📊 Call {call_sid} status: {status}")
    return Response(content="", status_code=200)


# ──────────────────────────────────────────────────────────────
# Demo UI for testing without a phone
# ──────────────────────────────────────────────────────────────

@app.get("/demo", response_class=HTMLResponse)
async def demo_page():
    return """
<!DOCTYPE html>
<html>
<head>
    <title>Ship AI Voice NPC - Demo</title>
    <style>
        body { font-family: 'Courier New', monospace; background: #0a0a0f; color: #00ff88; padding: 2rem; }
        .container { max-width: 800px; margin: 0 auto; }
        .header { border: 1px solid #00ff88; padding: 1rem; margin-bottom: 2rem; }
        .title { font-size: 1.5rem; text-shadow: 0 0 10px #00ff88; }
        .subtitle { color: #88ffaa; }
        .log { background: #050508; border: 1px solid #003311; padding: 1rem; height: 300px; overflow-y: auto; font-size: 0.9rem; }
        .log-entry { margin: 0.25rem 0; }
        .log-user { color: #ffaa00; }
        .log-ai { color: #00ff88; }
        .log-system { color: #666; }
        .status { display: inline-block; padding: 0.25rem 0.5rem; border: 1px solid #00ff88; margin: 0.5rem 0; }
        .status.connected { background: #003311; }
        .status.disconnected { background: #330000; border-color: #ff0044; color: #ff0044; }
        input { background: #050508; border: 1px solid #00ff88; color: #00ff88; padding: 0.5rem; width: 70%; }
        button { background: #00ff88; border: none; color: #000; padding: 0.5rem 1rem; cursor: pointer; font-family: inherit; }
        button:hover { background: #00cc66; }
        button:disabled { background: #333; color: #666; cursor: not-allowed; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <div class="title">🚀 USCSS NOSTROMO - SHIP COMPUTER INTERFACE</div>
            <div class="subtitle">AI DESIGNATION: MOTHER | MISSION: COMMERCIAL TOWING VEHICLE</div>
            <div class="subtitle">SYSTEMS NOMINAL | CREW STATUS: CRYOSLEEP | CARGO: 20M TONS REFINED ORE</div>
        </div>

        <div class="status disconnected" id="status">● DISCONNECTED</div>

        <div style="margin: 1rem 0;">
            <input type="text" id="input" placeholder="TYPE MESSAGE TO SHIP COMPUTER..." disabled>
            <button id="sendBtn" disabled>TRANSMIT</button>
        </div>

        <div class="log" id="log"></div>

        <div style="margin-top: 1rem; color: #444; font-size: 0.8rem;">
            DEMO MODE: Text-only simulation. For voice, configure Twilio + ngrok and call your Twilio number.
        </div>
    </div>

    <script>
        const log = document.getElementById('log');
        const status = document.getElementById('status');
        const input = document.getElementById('input');
        const sendBtn = document.getElementById('sendBtn');
        let ws = null;

        function addLog(text, className = '') {
            const div = document.createElement('div');
            div.className = `log-entry ${className}`;
            div.textContent = `[${new Date().toLocaleTimeString()}] ${text}`;
            log.appendChild(div);
            log.scrollTop = log.scrollHeight;
        }

        function connect() {
            const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
            ws = new WebSocket(`${protocol}//${window.location.host}/demo/ws`);

            ws.onopen = () => {
                status.textContent = '● CONNECTED';
                status.className = 'status connected';
                input.disabled = false;
                sendBtn.disabled = false;
                addLog('CONNECTION ESTABLISHED - SHIP COMPUTER ONLINE', 'log-system');
            };

            ws.onmessage = (event) => {
                const data = JSON.parse(event.data);
                if (data.type === 'ai') addLog(`MOTHER: ${data.text}`, 'log-ai');
                else if (data.type === 'system') addLog(data.text, 'log-system');
            };

            ws.onclose = () => {
                status.textContent = '● DISCONNECTED';
                status.className = 'status disconnected';
                input.disabled = true;
                sendBtn.disabled = true;
                addLog('CONNECTION LOST - SHIP COMPUTER OFFLINE', 'log-system');
            };
        }

        function send() {
            const text = input.value.trim();
            if (!text || !ws || ws.readyState !== WebSocket.OPEN) return;
            addLog(`CREW: ${text}`, 'log-user');
            ws.send(JSON.stringify({ type: 'user', text }));
            input.value = '';
        }

        sendBtn.onclick = send;
        input.onkeypress = (e) => { if (e.key === 'Enter') send(); };

        connect();
    </script>
</body>
</html>
    """


@app.websocket("/demo/ws")
async def demo_websocket(websocket: WebSocket):
    """Text-only demo WebSocket for browser testing."""
    await websocket.accept()
    session = await session_manager.create_session("demo-" + str(id(websocket)), "demo-user")

    try:
        # Send welcome
        welcome = persona.get_welcome_message()
        await websocket.send_json({"type": "ai", "text": welcome})

        async for message in websocket.iter_text():
            data = json.loads(message)
            if data.get("type") == "user":
                user_text = data.get("text", "")
                response = await persona.process_text(session, user_text)
                await websocket.send_json({"type": "ai", "text": response})
    except WebSocketDisconnect:
        pass
    finally:
        await session_manager.end_session(session.call_sid)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.host, port=settings.port)