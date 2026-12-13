# 🚀 Ship AI Voice NPC — Twilio Voice AI Hackathon

**Track 2: The Voice-First NPC** — Bring a sci-fi ship computer to life over a real-time phone call.

A cold, precise, corporate starship AI (MOTHER, USCSS Nostromo) that answers phone calls via Twilio Media Streams, transcribes speech with Deepgram, generates responses with NVIDIA NIM LLM, and speaks back with local pyttsx3 TTS.

---

## 📋 Table of Contents

- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Environment Configuration](#environment-configuration)
- [Run the Server](#run-the-server)
- [ngrok Tunnel Setup](#ngrok-tunnel-setup)
- [Twilio Configuration](#twilio-configuration)
- [Make the Call](#make-the-call)
- [Verification & Testing](#verification--testing)
- [What to Ask During the Call](#what-to-ask-during-the-call)
- [Troubleshooting](#troubleshooting)
- [Project Structure](#project-structure)
- [Customization](#customization)
- [Demonstration Status](#demonstration-status)
- [Fixes Applied](#fixes-applied)
- [License](#license)

---

## 🔧 Prerequisites

| Requirement | Details |
|-------------|---------|
| **Python** | 3.11+ (found at `C:\Users\cheta\AppData\Local\Programs\Python\Python311\python.exe`) |
| **Twilio Account** | Free trial: https://www.twilio.com/try-twilio |
| **Twilio Phone Number** | Provisioned number (e.g., `+18626402203`) |
| **Deepgram API Key** | STT: https://console.deepgram.com/ |
| **NVIDIA NIM API Key** | LLM: https://build.nvidia.com/ |
| **ngrok** | For public HTTPS tunnel: https://ngrok.com/ |

> ⚠️ On this machine, `python` is **not** on the system PATH. Use the full path:  
> `C:\Users\cheta\AppData\Local\Programs\Python\Python311\python.exe`

---

## 📦 Installation

```powershell
# 1. Navigate to project
cd C:\Users\cheta\Desktop\voice-npc-hackathon

# 2. Create virtual environment
C:\Users\cheta\AppData\Local\Programs\Python\Python311\python.exe -m venv venv

# 3. Activate virtual environment
venv\Scripts\Activate.ps1

# 4. Install dependencies
pip install -r requirements.txt

# 5. Install pyttsx3 (open-source local TTS — already installed, but ensure present)
pip install pyttsx3
```

---

## ⚙️ Environment Configuration

Copy the template and fill in your keys:

```powershell
cp .env.example .env
```

Edit `.env` with your values:

```env
# =============================================================================
# REQUIRED - Twilio (Phone/Voice)
# =============================================================================
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_PHONE_NUMBER=+18626402203

# =============================================================================
# REQUIRED - NVIDIA NIM (LLM)
# =============================================================================
NIM_API_KEY=nvapi-xxxxxxxxxxxxxxxxxxxxxxxx
NIM_BASE_URL=https://integrate.api.nvidia.com/v1
NIM_MODEL=nvidia/nemotron-3-ultra-550b-a55b

# =============================================================================
# REQUIRED - Deepgram (Speech-to-Text)
# =============================================================================
DEEPGRAM_API_KEY=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx

# =============================================================================
# OPTIONAL - ElevenLabs (Text-to-Speech)
# =============================================================================
# Not required — pipeline uses pyttsx3 (local, free) instead
ELEVENLABS_API_KEY=sk_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
ELEVENLABS_VOICE_ID=21m00Tcm4TlvDq8ikWAM

# =============================================================================
# REQUIRED - Public HTTPS URL for Twilio Webhooks
# =============================================================================
# Set this AFTER starting ngrok (see ngrok section below)
PUBLIC_URL=https://your-ngrok-domain.ngrok-free.app

# =============================================================================
# OPTIONAL - Server Settings
# =============================================================================
HOST=0.0.0.0
PORT=8000
```

---

## 🖥️ Run the Server

**Terminal 1** — Start the FastAPI server:

```powershell
cd C:\Users\cheta\Desktop\voice-npc-hackathon
venv\Scripts\Activate.ps1
C:\Users\cheta\AppData\Local\Programs\Python\Python311\python.exe scripts/run_local.py
```

You should see:
```
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
INFO:main:   Ship: USCSS NOSTROMO
INFO:main:   AI: MOTHER
INFO:     Application startup complete.
```

Keep this terminal open while testing.

---

## 🌐 ngrok Tunnel Setup

Twilio needs a public HTTPS URL to reach your local server. ngrok provides this.

**Terminal 2** — Start ngrok:

```powershell
# Option A: Use full path (works immediately, avoids Chocolatey shim issue)
C:\Users\cheta\AppData\Local\ngrok\ngrok.exe http 8000

# Option B: If you fixed PATH, just run:
ngrok http 8000
```

If ngrok asks for an authtoken, get one from https://dashboard.ngrok.com/get-started/setup and run:

```powershell
C:\Users\cheta\AppData\Local\ngrok\ngrok.exe config add-authtoken <YOUR_AUTHTOKEN>
```

Then restart ngrok.

ngrok will display a screen like:
```
Session Status                online
Account                       Free plan
Version                       3.x
Region                        us
Web Interface                 http://127.0.0.1:4040
Forwarding                    https://abc123.ngrok-free.app -> http://localhost:8000
```

**Copy the `https://` Forwarding URL** — you need it for the next two steps.

---

## 📞 Twilio Configuration

1. Go to [Twilio Console → Phone Numbers](https://console.twilio.com/phone-numbers/incoming)
2. Click your number (`+18626402203`)
3. Under **Voice & Fax** → **A CALL COMES IN**:
   - **Webhook**: `https://<YOUR-NGROK-URL>/webhook/voice`
   - **HTTP POST**
4. Under **Status Callback**:
   - **Webhook**: `https://<YOUR-NGROK-URL>/webhook/status`
   - **HTTP POST**
5. Click **Save**

> ⚠️ ngrok-free URLs change every time you restart ngrok. Update both `.env` `PUBLIC_URL` and the Twilio webhook URL each time you restart ngrok.

---

## 📱 Make the Call

Call **+18626402203** from your mobile phone.

MOTHER will answer with:  
*"Welcome aboard the USCSS Nostromo. I am MOTHER, your ship's computer. All systems nominal. How may I assist you, crew member?"*

Then speak your question. MOTHER will listen, process, and respond.

---

## ✅ Verification & Testing

| Test | How | Expected |
|------|-----|----------|
| Health endpoint | Open `https://<NGROK-URL>/health` in browser | `{"status": "operational", "ship": "USCSS NOSTROMO", "ai": "MOTHER"}` |
| Demo UI (text-only) | Open `https://<NGROK-URL>/demo` | Browser interface to text-chat with MOTHER |
| Live call | Call `+18626402203` from mobile | MOTHER answers and responds to your voice |

Run the full pipeline test locally:

```powershell
C:\Users\cheta\AppData\Local\Programs\Python\Python311\python.exe C:\Users\cheta\AppData\Local\Temp\opencode\e2e_test.py
```

Or the standalone voice test:

```powershell
C:\Users\cheta\AppData\Local\Programs\Python\Python311\python.exe test_voice_pipeline.py
```

---

## 🗣️ What to Ask During the Call

**Status / system checks:**
- "Mother, what is our current status?"
- "How much oxygen remains?"
- "Are all systems nominal?"

**Ship systems / lore:**
- "Where is the crew?"
- "What is Special Order 937?"
- "What is our cargo?"
- "How long until we reach Earth?"

**Commands / drama:**
- "Open the airlock" → expect a "Negative" refusal
- "Initiate self destruct" → expect authorization/code response
- "Any motion detected?" → expect motion tracker mention
- "Seal all bulkheads"

**Simple conversation:**
- "Mother, can you hear me?"
- "Report on life support"

> 💡 **Tip:** Speak clearly and pause after each question. The pipeline waits ~800ms of silence before sending to the LLM.

---

## 🛠️ Troubleshooting

| Issue | Fix |
|-------|-----|
| Call fails with "application error" | Check that server is running (`run_local.py`) and ngrok is active. Verify `/health` returns 200. |
| Twilio webhook URL mismatch | Ensure `.env` `PUBLIC_URL` matches ngrok `https://` URL and Twilio Voice Webhook. |
| ngrok Chocolatey shim error | Use full path: `C:\Users\cheta\AppData\Local\ngrok\ngrok.exe http 8000` |
| "No session for call_sid" | Webhook URL must use HTTPS and match ngrok exactly. |
| STT not triggering | Verify `DEEPGRAM_API_KEY` is set and correct. Check `encoding="mulaw"`. |
| TTS not playing / robotic voice | pyttsx3 uses Windows SAPI (Zira/David/Hazel) — free but robotic. For premium, upgrade ElevenLabs or use edge-tts/Google Cloud TTS. |
| Deepgram HTTP 400 on connect | Remove `utterance_end_ms` from `LiveOptions` (already fixed in code). |
| Demo UI won't connect | Ensure WebSocket path is `/demo/ws`. |
| Server won't start | Use full Python path: `C:\Users\cheta\AppData\Local\Programs\Python\Python311\python.exe` |

Check Twilio Debugger for exact call errors:  
https://console.twilio.com/us1/developer/monitor/debugger

---

## 📁 Project Structure

```
voice-npc-hackathon/
├── main.py                 # FastAPI app + Twilio webhooks + WebSocket media stream
├── config.py               # Pydantic settings (loads .env)
├── requirements.txt        # Python dependencies
├── .env.example            # Environment template
├── .env                    # Your actual keys (not committed)
├── Dockerfile              # Container image
├── docker-compose.yml      # Multi-container setup
├── test_voice_pipeline.py  # Local voice pipeline test (mic → STT → LLM → TTS → speaker)
├── debug_direct.py         # LLM model testing
├── test_direct.py          # Direct LLM prompt testing
├── services/
│   ├── __init__.py
│   ├── session.py          # Call session management (queues, history)
│   ├── persona.py          # Ship AI character (NIM LLM + system prompt)
│   ├── audio_pipeline.py   # STT → LLM → TTS pipeline (Deepgram + pyttsx3)
│   └── websocket_sender.py # Outbound audio to Twilio WebSocket
└── scripts/
    ├── run_local.py        # Dev server with auto-reload
    └── setup_ngrok.py      # Auto-configure ngrok URL in .env
```

---

## 🔧 Customization

### Change the Persona
Edit `services/persona.py`:
- `SYSTEM_PROMPT` — Core character definition
- `WELCOME_MESSAGE` — Initial greeting
- Add knowledge base facts (ship registry, crew, cargo, etc.)

### Swap TTS Voice
The pipeline uses **pyttsx3** (local, free). In `services/audio_pipeline.py`, `_get_tts_engine()` selects a voice:
```python
for v in voices:
    name = (v.name or "").lower()
    if any(k in name for k in ("zira", "hazel", "female", "susan")):
        engine.setProperty("voice", v.id)
        break
```
Available Windows voices: Microsoft David, Microsoft Hazel, Microsoft Zira.

To use ElevenLabs instead (paid plan required), swap `_stream_tts` back to `text_to_speech.convert_as_stream`.

### Adjust Latency
In `services/audio_pipeline.py` `PipelineConfig`:
```python
silence_threshold_ms: int = 800  # End of speech detection (lower = faster)
min_speech_ms: int = 300         # Minimum utterance duration
```

---

## ✅ Demonstration Status (verified)

Pipeline components were live-tested against the real APIs in `.env`:

| Component | Status | Notes |
|-----------|--------|-------|
| NIM LLM (MOTHER persona) | ✅ Working | ~4-5s response, terse ship-computer tone |
| Deepgram STT (nova-2, μ-law 8kHz) | ✅ Working | `listen.asynclive.v("1")` |
| pyttsx3 TTS (local SAPI, μ-law 8kHz) | ✅ Working | Open-source, offline, no API key, no payment |
| Twilio Media Streams WebSocket | ✅ Routes registered | `/media-stream/{call_sid}` |
| FastAPI app | ✅ Imports cleanly | All 10 routes registered |

### TTS — open-source replacement for ElevenLabs
ElevenLabs free tier blocks library voices via API (HTTP 402). The pipeline now uses **pyttsx3** (Microsoft SAPI voices — Zira, David, Hazel on Windows):
- ✅ Completely free, no API key, no signup
- ✅ Works offline
- ✅ Output converted to μ-law 8kHz to match Twilio
- ⚠️ Voice quality is robotic (SAPI), not premium like ElevenLabs

---

## 🐛 Fixes Applied

1. **Deepgram SDK v3.3.0 API** — `audio_pipeline.py` uses `deepgram.listen.asynclive.v("1")` (was `asyncwebsocket`, which doesn't exist in v3.3.0).
2. **Deepgram `utterance_end_ms`** — removed; it causes HTTP 400 (WebSocket rejected). `endpointing` handles end-of-speech instead.
3. **TTS provider** — replaced ElevenLabs `convert_as_stream` with pyttsx3 local synthesis (`pip install pyttsx3`).
4. **ngrok path** — real ngrok at `C:\Users\cheta\AppData\Local\ngrok\ngrok.exe` (Chocolatey shim is broken).

---

## 🏆 Hackathon Tips

1. **Pre-record a demo video** — network issues happen; have a backup.
2. **Test with a real phone** — audio quality differs from the demo UI.
3. **Monitor latency** — add `time.perf_counter()` logs at each pipeline stage.
4. **ngrok URLs change** on restart — update `.env` + Twilio each time.
5. **TTS is robotic** — pyttsx3 is free but not premium; manage expectations.

---

## 📄 License

MIT — Build something awesome. *"Crew expendable."* — Special Order 937
