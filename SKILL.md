---
name: text-to-speech
description: Convert text into spoken Hindi audio with a HeyGen voice (Rajan, Ritika, Suresh, Kabir, Vandana or Tanvi) and give the user a WAV file. Use when the user asks for speech, a voice clip, a voiceover, narration or audio from text.
---

# Text to speech

Turns text into a WAV file using HeyGen voices through OpenRouter, with the script `scripts/text_to_speech.py` in this skill's folder.

## 1. Collect the inputs

You need two things from the user. Ask for whichever is missing, in one message:

- **Text**: what should be spoken. Use it exactly as given; don't translate or rewrite it unless asked.
- **Voice**: one of the voices below. If the user has no preference, show them this list and let them choose.

| Voice | Description |
|---|---|
| Rajan | Mature, deep, warm, clear • Male |
| Ritika | Mature, bright, clear, soft • Female |
| Suresh | Mature, clear, resonant, warm • Male |
| Kabir | Young, bright, clear, crisp • Male |
| Vandana | Mature, warm, smooth, clear • Female |
| Tanvi | Young, bright, clear, crisp • Female |

All voices are Hindi voices.

**Emotion (optional):** if the user asks for a mood, pass it with `--emotion`, for example `happy`, `sad` or `whispers`. For changes partway through, put tags in the text itself, such as `[sad] ... [laughs] ...`. Tags must be lowercase English words from HeyGen's tag list, even when the text is Hindi. Made-up phrases like `[very sad]` are not tags and won't work.

## 2. Generate the audio

**Never put the user's text inside a shell command.** Text containing quotes, `$( )` or backticks could run as commands. Instead:

1. Save the text exactly as given to a temporary UTF-8 file with your file-writing tool (not `echo`, `printf` or a heredoc), for example in your scratch or temp folder.
2. Run the script with `python3` from the user's current working folder, so its `.env` file is found and the output lands there:

```bash
python3 "<this skill's folder>/scripts/text_to_speech.py" --text-file "<temp file>" --voice "<Voice>" [--emotion <tag>]
```

3. Delete the temporary file afterwards.

Only the voice name, emotion tag and file paths go on the command line; the script rejects voice names and tags it doesn't know. Add `--output <path.wav>` only if the user asks for a specific location. The script never overwrites an existing file; if it reports the file exists, ask the user before adding `--overwrite`.

On success the script prints the absolute path of the saved `.wav` file. By default it saves to `./tts_output/`.

## 3. Deliver the result

- Give the user the file: send or attach it if your environment can, and always state its path.
- If the script fails, show the user its error message. Common causes:
  - **No API key:** ask the user to set `OPENROUTER_API_KEY` in their environment or in a `.env` file in the working folder. Never ask them to paste the key into the chat.
  - **"does not support the detected language":** short texts can be detected as the wrong language (for example Marathi). Retry with `--language hi`.
  - **Other 400 errors:** often an invalid emotion tag. Retry without the tag and tell the user.
  - **402 or 429:** no credits or rate limited. Tell the user; don't retry in a loop.

Text is limited to 10,000 characters per file. For longer text, offer to split it into several files.
