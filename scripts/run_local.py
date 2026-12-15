#!/usr/bin/env python3
"""
Local development runner with auto-reload.
"""
import subprocess
import sys
from pathlib import Path


def main():
    # Check .env exists
    env_path = Path(".env")
    if not env_path.exists():
        print("❌ .env not found. Copy .env.example and fill in your keys:")
        print("   cp .env.example .env")
        print("   # Then edit .env with your API keys")
        sys.exit(1)

    print("🚀 Starting Ship AI Voice NPC (development mode)")
    print("   Press Ctrl+C to stop\n")

    # Run with auto-reload
    subprocess.run([
        sys.executable, "-m", "uvicorn",
        "main:app",
        "--host", "0.0.0.0",
        "--port", "8000",
        "--reload",
        "--reload-dir", "."
    ])


if __name__ == "__main__":
    main()