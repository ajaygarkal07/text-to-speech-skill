#!/usr/bin/env python3
"""Convert text to speech with HeyGen voices through OpenRouter and save a WAV file.

Owner: Ajay Garkal | Date: Dec 15, 2026

Uses only the Python standard library, so it runs with any Python 3.10+.

Examples:
    python3 text_to_speech.py --list-voices
    python3 text_to_speech.py --text "नमस्ते, आप कैसे हैं?" --voice Ritika
    python3 text_to_speech.py --text-file message.txt --voice Kabir --emotion happy
    python3 text_to_speech.py --text-file - --voice Tanvi < message.txt

Existing files are never overwritten unless --overwrite is given.

API key: set OPENROUTER_API_KEY (or OPEN_ROUTER_KEY) in the environment,
or in a .env file in the current folder.
"""

import argparse
import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.request
import wave
from datetime import datetime
from pathlib import Path

TTS_URL = "https://openrouter.ai/api/v1/audio/speech"
MODEL = "heygen/heygen-voice-1-turbo:free"
MAX_CHARS = 10_000
MAX_TEXT_FILE_BYTES = 1_000_000
MAX_AUDIO_BYTES = 200 * 1024 * 1024
KEY_NAMES = ("OPENROUTER_API_KEY", "OPEN_ROUTER_KEY")

# Raw PCM from HeyGen: 44.1 kHz, mono, 16-bit.
SAMPLE_RATE = 44_100
CHANNELS = 1
SAMPLE_WIDTH = 2

VOICES = {
    "Rajan": {
        "id": "5b2aa5d2a0e04e9a97116e44ce47ff1e",
        "description": "Hindi • Mature, Deep, Warm, Clear • Male",
    },
    "Ritika": {
        "id": "ff7586827c784a1b8a3556d28919be83",
        "description": "Hindi • Mature, Bright, Clear, Soft • Female",
    },
    "Suresh": {
        "id": "064280553f994c88b9be42424cfe47a1",
        "description": "Hindi • Mature, Clear, Resonant, Warm • Male",
    },
    "Kabir": {
        "id": "8aa917f2864e4ecd9e2efabcd14234b5",
        "description": "Hindi (India) • Young, Bright, Clear, Crisp • Male",
    },
    "Vandana": {
        "id": "a6c1d74d3de6432db8cfb3c6248dda98",
        "description": "Hindi (India) • Mature, Warm, Smooth, Clear • Female",
    },
    "Tanvi": {
        "id": "efda08c4c9424362b27da25b19d185e8",
        "description": "Hindi (India) • Young, Bright, Clear, Crisp • Female",
    },
}


def fail(message: str) -> None:
    print(f"Error: {message}", file=sys.stderr)
    sys.exit(1)


def find_voice(name: str) -> dict:
    for voice_name, voice in VOICES.items():
        if voice_name.lower() == name.strip().lower():
            return voice
    fail(f"Unknown voice '{name}'. Choose one of: {', '.join(VOICES)}")


def read_env_file(path: Path) -> dict:
    values = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        values[name.strip()] = value.strip().strip('"').strip("'")
    return values


def get_api_key() -> str:
    for name in KEY_NAMES:
        if os.environ.get(name):
            return os.environ[name]
    env_values = read_env_file(Path.cwd() / ".env")
    for name in KEY_NAMES:
        if env_values.get(name):
            return env_values[name]
    fail(
        "No OpenRouter API key found. Set OPENROUTER_API_KEY in your environment "
        "or in a .env file in the current folder."
    )


def read_text_file(source: str) -> str:
    """Read the text from a file, or from standard input when source is '-'."""
    if source == "-":
        data = sys.stdin.buffer.read(MAX_TEXT_FILE_BYTES + 1)
    else:
        path = Path(source).expanduser()
        if not path.is_file():
            fail(f"Text file not found: {path}")
        with path.open("rb") as text_file:
            data = text_file.read(MAX_TEXT_FILE_BYTES + 1)
    if len(data) > MAX_TEXT_FILE_BYTES:
        fail("Text file is too large.")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        fail("Text file must be UTF-8 encoded.")


def build_input(text: str, emotion: str | None) -> str:
    text = text.strip()
    if not text:
        fail("Text is empty.")
    if emotion:
        tag = emotion.strip().strip("[]").lower()
        if not re.fullmatch(r"[a-z ]+", tag):
            fail("Emotion must be an English word such as happy, sad or whispers.")
        text = f"[{tag}] {text}"
    if len(text) > MAX_CHARS:
        fail(f"Text is {len(text)} characters; the limit is {MAX_CHARS}.")
    return text


def ssl_context() -> ssl.SSLContext:
    # Prefer certifi's certificates when installed: python.org builds on macOS
    # often have no system certificates until "Install Certificates.command" is run.
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def check_language(language: str | None) -> str | None:
    if language is None:
        return None
    language = language.strip()
    if not re.fullmatch(r"[a-z]{2,3}(-[A-Za-z]{2})?", language):
        fail("Language must be a code such as hi or en.")
    return language


def request_speech(text: str, voice_id: str, api_key: str, language: str | None) -> bytes:
    payload = {
        "model": MODEL,
        "input": text,
        "voice": voice_id,
        "response_format": "pcm",
        "provider": {"only": ["heygen"]},
    }
    if language:
        payload["provider"]["options"] = {"heygen": {"language": language}}
    request = urllib.request.Request(
        TTS_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "text-to-speech-skill/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=120, context=ssl_context()) as response:
            audio = response.read(MAX_AUDIO_BYTES + 1)
            if len(audio) > MAX_AUDIO_BYTES:
                fail("OpenRouter returned more audio data than expected.")
            return audio
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")
        try:
            body = json.loads(body)["error"]["message"]
        except (ValueError, KeyError, TypeError):
            pass
        fail(f"OpenRouter returned {error.code}: {body}")
    except urllib.error.URLError as error:
        if isinstance(error.reason, ssl.SSLCertVerificationError):
            fail(
                "SSL certificate check failed. On macOS with Python from python.org, run "
                "'Install Certificates.command' in your Python folder under /Applications, "
                "or install certifi with 'pip install certifi'."
            )
        fail(f"Could not reach OpenRouter: {error.reason}")
    except TimeoutError:
        fail("The request timed out.")


def output_path(output: str | None, voice_name: str, overwrite: bool) -> Path:
    if output:
        path = Path(output).expanduser()
        # Always write a .wav file, so no other kind of file can be replaced.
        if path.suffix.lower() != ".wav":
            path = path.with_name(path.name + ".wav")
        if path.exists() and not overwrite:
            fail(f"{path} already exists. Choose another name or pass --overwrite.")
        return path

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    folder = Path.cwd() / "tts_output"
    path = folder / f"speech_{voice_name.lower()}_{stamp}.wav"
    counter = 2
    while path.exists():
        path = folder / f"speech_{voice_name.lower()}_{stamp}_{counter}.wav"
        counter += 1
    return path


def save_wav(audio: bytes, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(CHANNELS)
        wav_file.setsampwidth(SAMPLE_WIDTH)
        wav_file.setframerate(SAMPLE_RATE)
        wav_file.writeframes(audio)
    return path.resolve()


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert text to speech with a HeyGen voice.")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--text", help="Text to speak")
    source.add_argument("--text-file", help="UTF-8 file with the text to speak, or - for standard input")
    parser.add_argument("--voice", help=f"Voice name: {', '.join(VOICES)}")
    parser.add_argument("--emotion", help="Optional delivery tag, e.g. happy, sad, whispers")
    parser.add_argument("--language", help="Language code such as hi, if auto-detection picks the wrong one")
    parser.add_argument("--output", help="Output .wav path (default: ./tts_output/...)")
    parser.add_argument("--overwrite", action="store_true", help="Replace the output file if it exists")
    parser.add_argument("--list-voices", action="store_true", help="Show available voices")
    args = parser.parse_args()

    if args.list_voices:
        for name, voice in VOICES.items():
            print(f"{name}: {voice['description']}")
        return

    if not (args.text or args.text_file) or not args.voice:
        parser.error("--voice and one of --text or --text-file are required")

    voice = find_voice(args.voice)
    raw_text = args.text if args.text else read_text_file(args.text_file)
    text = build_input(raw_text, args.emotion)
    language = check_language(args.language)
    path = output_path(args.output, args.voice.strip(), args.overwrite)
    audio = request_speech(text, voice["id"], get_api_key(), language)
    if not audio:
        fail("OpenRouter returned no audio.")
    print(save_wav(audio, path))


if __name__ == "__main__":
    main()
