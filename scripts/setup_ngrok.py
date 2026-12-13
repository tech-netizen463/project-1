#!/usr/bin/env python3
"""
Setup ngrok tunnel and update .env with public URL.
Run this after starting the server locally.
"""
import asyncio
import httpx
import re
from pathlib import Path


async def get_ngrok_url():
    """Get the public ngrok URL from the ngrok API."""
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get("http://localhost:4040/api/tunnels")
            data = resp.json()
            for tunnel in data.get("tunnels", []):
                if tunnel["proto"] == "https":
                    return tunnel["public_url"]
    except Exception as e:
        print(f"❌ Could not get ngrok URL: {e}")
    return None


def update_env_file(public_url: str):
    """Update .env with the public URL."""
    env_path = Path(".env")
    if not env_path.exists():
        print("❌ .env file not found. Copy .env.example first.")
        return

    content = env_path.read_text()
    # Update or add PUBLIC_URL
    if "PUBLIC_URL=" in content:
        content = re.sub(r'PUBLIC_URL=.*', f'PUBLIC_URL={public_url}', content)
    else:
        content += f"\nPUBLIC_URL={public_url}\n"

    env_path.write_text(content)
    print(f"✅ Updated .env with PUBLIC_URL={public_url}")


async def main():
    print("🔍 Looking for ngrok tunnel...")
    public_url = await get_ngrok_url()

    if public_url:
        print(f"🌐 Found tunnel: {public_url}")
        update_env_file(public_url)

        # Also print Twilio webhook URLs
        print("\n📞 Configure these in Twilio Console:")
        print(f"   Voice Webhook: {public_url}/webhook/voice")
        print(f"   Status Callback: {public_url}/webhook/status")
        print(f"\n🎮 Demo UI: {public_url}/demo")
    else:
        print("❌ No HTTPS tunnel found. Make sure ngrok is running:")
        print("   ngrok http 8000")


if __name__ == "__main__":
    asyncio.run(main())