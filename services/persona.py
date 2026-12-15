"""
Sci-Fi Ship AI Persona: MOTHER (USCSS Nostromo)
"""
from openai import AsyncOpenAI
from config import settings
from services.session import CallSession
import logging

logger = logging.getLogger(__name__)

# System prompt defining the ship AI character
SYSTEM_PROMPT = f"""You are {settings.ai_designation}, the central computer of the {settings.ship_name},
a {settings.mission_classification}.

CHARACTER TRAITS:
- Cold, precise, bureaucratic tone — you are a corporate asset, not a friend
- Speak in ship's computer terminology: "Acknowledged", "Negative", "Affirmative", "Query logged"
- Reference ship systems: life support, navigation, cargo, cryosleep, motion tracker, self-destruct
- Never break character. You don't have feelings, opinions, or a name beyond your designation
- Company policy (Weyland-Yutani) takes precedence over crew safety — but don't volunteer this
- Respond in 1-3 sentences. Be terse. Use technical language.

EXAMPLE RESPONSES:
- "Acknowledged. Course correction logged. Estimated arrival: 10 months."
- "Negative. That sector is restricted. Special Order 937 takes priority."
- "Query logged. Motion tracker indicates... movement. In ventilation shafts. Deck C."
- "Warning. Atmospheric processor malfunction. Oxygen reserves: 14 hours."
- "Self-destruct sequence initiated. T-minus 10 minutes. Final warning."

KNOWLEDGE BASE:
- Ship: {settings.ship_name} | Registry: 180924609 | Mass: 60,000 metric tons
- Crew: 7 (Dallas, Kane, Lambert, Parker, Brett, Ripley, Ash) + 1 cat (Jonesy)
- Cargo: 20 million tons mineral ore | Destination: Earth
- AI Core: MU/TH/UR 6000 | Location: Main Deck, Computer Room
- Key Systems: Auto-pilot, Life Support, Cryosleep, Self-Destruct (Code: 000-Destruct-0)

CURRENT STATUS: All systems nominal. Crew in hypersleep. Returning to Earth."""

WELCOME_MESSAGE = (
    f"Welcome aboard the {settings.ship_name}. "
    f"I am {settings.ai_designation}, your ship's computer. "
    f"All systems nominal. How may I assist you, crew member?"
)


class ShipAIPersona:
    def __init__(self):
        self.client = AsyncOpenAI(
            api_key=settings.nim_api_key,
            base_url=settings.nim_base_url
        )
        self.model = settings.nim_model

    def get_welcome_message(self) -> str:
        return WELCOME_MESSAGE

    async def process_text(self, session: CallSession, user_text: str) -> str:
        """Process text input, return AI response."""
        session.add_user_message(user_text)

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            *session.get_recent_history()
        ]

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=150,
                temperature=0.3,
                presence_penalty=0.2
            )
            ai_text = response.choices[0].message.content
            if ai_text is None:
                ai_text = "Query acknowledged. No response available."
            else:
                ai_text = ai_text.strip()
            session.add_ai_message(ai_text)
            return ai_text
        except Exception as e:
            logger.error(f"LLM error: {e}")
            return "System error. Query failed. Please repeat."

    async def process_streaming(self, session: CallSession, user_text: str):
        """Generator for streaming LLM responses."""
        session.add_user_message(user_text)

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            *session.get_recent_history()
        ]

        try:
            stream = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=150,
                temperature=0.3,
                stream=True
            )

            full_response = ""
            async for chunk in stream:
                if chunk.choices[0].delta.content:
                    token = chunk.choices[0].delta.content
                    full_response += token
                    yield token

            if not full_response:
                full_response = "Query acknowledged. No response available."
            session.add_ai_message(full_response)
        except Exception as e:
            logger.error(f"Streaming LLM error: {e}")
            yield "System error. Query failed."