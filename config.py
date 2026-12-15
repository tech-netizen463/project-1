from pydantic_settings import BaseSettings
from typing import Optional
import os


class Settings(BaseSettings):
    # Twilio
    twilio_account_sid: str
    twilio_auth_token: str
    twilio_phone_number: str

    # APIs
    # NVIDIA NIM (replaces OpenAI)
    nim_api_key: str
    nim_base_url: str = "https://integrate.api.nvidia.com/v1"
    nim_model: str = "nvidia/nemotron-3-ultra-550b-a55b"

    deepgram_api_key: str
    elevenlabs_api_key: str
    elevenlabs_voice_id: str = "21m00Tcm4TlvDq8ikWAM"

    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    public_url: str

    # Ship AI Persona
    ship_name: str = "USCSS NOSTROMO"
    ai_designation: str = "MOTHER"
    mission_classification: str = "COMMERCIAL TOWING VEHICLE"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


settings = Settings()

# Audio constants
SAMPLE_RATE = 8000  # Twilio uses 8kHz μ-law
CHUNK_SIZE = 160    # 20ms at 8kHz = 160 samples
BYTES_PER_SAMPLE = 1  # μ-law is 8-bit