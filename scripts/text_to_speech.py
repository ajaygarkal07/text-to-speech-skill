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

API key: looked up in this order:
    1. OPENROUTER_API_KEY (or OPEN_ROUTER_KEY) in the environment
    2. a .env file in the current folder
    3. the user's key file, ~/.config/text-to-speech/.env

Key setup (the key itself is never printed):
    python3 text_to_speech.py --check-key             # exit 0 if a key is found, 3 if not
    python3 text_to_speech.py --save-key              # type the key at a hidden prompt
    python3 text_to_speech.py --save-key-file key.txt # read the key from a file
"""

import argparse
import getpass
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
# Per-user key file: outside any project, so it works from every folder and
# can't be committed to a repository by accident.
USER_KEY_FILE = Path.home() / ".config" / "text-to-speech" / ".env"
KEY_PATTERN = re.compile(r"sk-or-[A-Za-z0-9_-]{10,200}")
NO_KEY_EXIT = 3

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


def find_api_key() -> tuple[str, str] | None:
    """Return (key, where it was found), or None."""
    for name in KEY_NAMES:
        if os.environ.get(name):
            return os.environ[name], f"environment variable {name}"
    for path in (Path.cwd() / ".env", USER_KEY_FILE):
        env_values = read_env_file(path)
        for name in KEY_NAMES:
            if env_values.get(name):
                return env_values[name], str(path)
    return None


def get_api_key() -> str:
    found = find_api_key()
    if found:
        return found[0]
    print(
        "Error: No OpenRouter API key found. Run with --save-key to store one, or set "
        "OPENROUTER_API_KEY in your environment.",
        file=sys.stderr,
    )
    sys.exit(NO_KEY_EXIT)


def check_key() -> None:
    found = find_api_key()
    if not found:
        print("No OpenRouter API key found.")
        sys.exit(NO_KEY_EXIT)
    print(f"API key found in {found[1]}.")


def clean_key(raw: str) -> str:
    """Accept the key alone, quoted, or as a NAME=value line; never echo it back."""
    key = raw.strip()
    if "=" in key and not key.startswith("sk-"):
        key = key.split("=", 1)[1].strip()
    key = key.strip("'\"").strip()
    if not KEY_PATTERN.fullmatch(key):
        fail(
            "That doesn't look like an OpenRouter API key. Keys start with 'sk-or-' "
            "and have no spaces."
        )
    return key


def save_key(key: str) -> None:
    USER_KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(USER_KEY_FILE.parent, 0o700)
    # Created readable by the user only (0600), and the mode is reset if it existed.
    fd = os.open(USER_KEY_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as key_file:
        key_file.write(f"OPENROUTER_API_KEY={key}\n")
    os.chmod(USER_KEY_FILE, 0o600)
    print(f"API key saved to {USER_KEY_FILE} (readable only by you).")


def read_key_file(source: str) -> str:
    path = Path(source).expanduser()
    if not path.is_file():
        fail(f"Key file not found: {path}")
    with path.open("rb") as key_file:
        data = key_file.read(4097)
    if len(data) > 4096:
        fail("Key file is too large to hold just an API key.")
    return data.decode("utf-8", errors="replace")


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


# Standard certificate files shipped by operating systems, used only when Python
# itself has no certificates (as with python.org builds on macOS until
# "Install Certificates.command" is run). Windows uses its own certificate store.
SYSTEM_CA_FILES = (
    "/etc/ssl/cert.pem",                    # macOS, Alpine, Arch
    "/etc/ssl/certs/ca-certificates.crt",   # Debian, Ubuntu
    "/etc/pki/tls/certs/ca-bundle.crt",     # Fedora, RHEL, CentOS
    "/etc/ssl/ca-bundle.pem",               # openSUSE
)


def ssl_context() -> ssl.SSLContext:
    # 1. certifi's certificates, when installed.
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        pass

    # 2. Python's own defaults; this also honors SSL_CERT_FILE and SSL_CERT_DIR.
    context = ssl.create_default_context()
    if (
        context.cert_store_stats()["x509_ca"]
        or os.environ.get("SSL_CERT_FILE")
        or os.environ.get("SSL_CERT_DIR")
        or sys.platform == "win32"
    ):
        return context

    # 3. Python found no certificates: use the operating system's certificate file.
    for path in SYSTEM_CA_FILES:
        if os.path.isfile(path):
            try:
                return ssl.create_default_context(cafile=path)
            except (ssl.SSLError, OSError):
                continue
    return context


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
        if error.code == 401:
            fail(
                f"OpenRouter rejected the API key (401: {body}). It may be wrong, disabled "
                "or deleted. Save a new key with --save-key."
            )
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
    key_setup = parser.add_mutually_exclusive_group()
    key_setup.add_argument(
        "--check-key", action="store_true",
        help=f"Say whether an API key is set up (exit {NO_KEY_EXIT} if not); never prints the key",
    )
    key_setup.add_argument(
        "--save-key", action="store_true",
        help=f"Type your OpenRouter API key at a hidden prompt and save it to {USER_KEY_FILE}",
    )
    key_setup.add_argument(
        "--save-key-file", metavar="PATH",
        help=f"Read your OpenRouter API key from a file and save it to {USER_KEY_FILE}",
    )
    args = parser.parse_args()

    if args.check_key:
        check_key()
        return
    if args.save_key:
        save_key(clean_key(getpass.getpass("Paste your OpenRouter API key (hidden): ")))
        return
    if args.save_key_file:
        save_key(clean_key(read_key_file(args.save_key_file)))
        return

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
