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

Get a key from OpenRouter, then either export it in your shell profile (`~/.zshrc`):

```bash
export OPENROUTER_API_KEY="your-key"
```

or put `OPENROUTER_API_KEY=your-key` in a `.env` file in the folder where you use Claude. Never commit the key.

## Privacy

The text you convert is sent to OpenRouter and HeyGen to generate the audio. Free model variants can have different data policies from paid ones, so check OpenRouter's and HeyGen's terms before converting anything confidential. Your API key is only read from your environment or `.env` and is sent only to `openrouter.ai` over HTTPS.

## macOS certificate error

If you see "SSL certificate check failed" and your Python is from python.org, run `Install Certificates.command` in your Python folder under `/Applications` once. Installing `certifi` in the Python that runs the script also fixes it.

## Use

In Claude Code, ask for audio, for example "Make a voice clip of 'नमस्ते, आप कैसे हैं?' in Ritika's voice", or type `/text-to-speech`. Claude asks for the text and voice if you leave them out.

You can also run the script directly:

```bash
python3 scripts/text_to_speech.py --list-voices
python3 scripts/text_to_speech.py --text "नमस्ते" --voice Kabir --emotion happy
python3 scripts/text_to_speech.py --text-file message.txt --voice Ritika
```

Audio is saved to `./tts_output/` unless you pass `--output`. Existing files are never overwritten unless you pass `--overwrite`.
