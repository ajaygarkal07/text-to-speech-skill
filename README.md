# Text to speech skill

A Claude Code skill that turns text into Hindi speech with HeyGen voices (via OpenRouter's `heygen/heygen-voice-1-turbo:free` model) and saves it as a WAV file.

## Files

- `SKILL.md`: instructions Claude follows
- `scripts/text_to_speech.py`: the script that calls the API (standard library only, Python 3.10+)

## Install

Link this folder into your personal skills folder, using the skill's name:

```bash
mkdir -p ~/.claude/skills && ln -s "$(pwd)" ~/.claude/skills/text-to-speech
```

Run it from this folder. Start a new Claude Code session afterwards so the skill is picked up.

## API key

The skill needs your own OpenRouter API key. Create one at https://openrouter.ai/settings/keys. The model is free, so no credits are needed to start.

The first time you use the skill, Claude checks for a key. If there is none, Claude walks you through creating one and asks you to paste it. The key is saved to `~/.config/text-to-speech/.env`, readable only by your user account, and works from any folder.

To keep the key out of the chat, save it yourself at a hidden prompt:

```bash
python3 scripts/text_to_speech.py --save-key
```

The script looks for the key in this order:

1. The `OPENROUTER_API_KEY` environment variable, for example exported in `~/.zshrc`.
2. A `.env` file in the current folder.
3. `~/.config/text-to-speech/.env`

`python3 scripts/text_to_speech.py --check-key` tells you whether a key is set up, without printing it. Never commit the key.

## Privacy

The text you convert is sent to OpenRouter and HeyGen to generate the audio. Free model variants can have different data policies from paid ones, so check OpenRouter's and HeyGen's terms before converting anything confidential. Your API key is only read from your environment or the `.env` files above, and is sent only to `openrouter.ai` over HTTPS. If you paste the key into Claude's chat, it stays in that conversation's history. Use `--save-key` if you'd rather avoid that, and consider setting a credit limit on the key.

## macOS certificate error

Python from python.org on macOS comes with no certificates until you run `Install Certificates.command`. The script handles this itself: it uses `certifi` if installed, then Python's own certificates, then the operating system's certificate file (`/etc/ssl/cert.pem` on macOS, or the standard file on Linux), so nothing needs to be installed.

If you still see "SSL certificate check failed", run `Install Certificates.command` in your Python folder under `/Applications` once, or install `certifi` in the Python that runs the script.

## Use

In Claude Code, ask for audio, for example "Make a voice clip of 'नमस्ते, आप कैसे हैं?' in Ritika's voice", or type `/text-to-speech`. Claude asks for the text and voice if you leave them out.

You can also run the script directly:

```bash
python3 scripts/text_to_speech.py --list-voices
python3 scripts/text_to_speech.py --text "नमस्ते" --voice Kabir --emotion happy
python3 scripts/text_to_speech.py --text-file message.txt --voice Ritika
```

Audio is saved to `./tts_output/` unless you pass `--output`. Existing files are never overwritten unless you pass `--overwrite`.
