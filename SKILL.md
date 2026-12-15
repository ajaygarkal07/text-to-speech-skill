---
name: text-to-speech
description: Convert text into spoken Hindi audio with a HeyGen voice (Rajan, Ritika, Suresh, Kabir, Vandana or Tanvi) and give the user a WAV file. Use when the user asks for speech, a voice clip, a voiceover, narration or audio from text.
---

# Text to speech

Turns text into a WAV file using HeyGen voices through OpenRouter, with the script `scripts/text_to_speech.py` in this skill's folder.

## 1. Check the API key first

Before anything else, check whether an OpenRouter API key is set up. Run this from the user's current working folder:

```bash
python3 "<this skill's folder>/scripts/text_to_speech.py" --check-key
```

It never prints the key. It looks in the `OPENROUTER_API_KEY` environment variable, then a `.env` file in the current folder, then the user's key file `~/.config/text-to-speech/.env`.

- **Exit 0 ("API key found"):** go on to step 2.
- **Exit 3 ("No OpenRouter API key found"):** set one up as below, then carry on with the user's original request. Don't make them ask again.

### Setting up a key

Tell the user that this skill needs a free OpenRouter API key, and walk them through making one:

1. Go to https://openrouter.ai and sign in, or sign up with Google, GitHub or email.
2. Open **Keys** at https://openrouter.ai/settings/keys and click **Create API Key**.
3. Give it a name such as `text-to-speech`. Optionally set a **credit limit**, which caps what the key can spend if it ever leaks.
4. Click **Create** and copy the key right away. It starts with `sk-or-` and is shown only once.

The skill uses a free HeyGen model, so no credits are needed to start.

Then ask them to paste the key into the chat. In the same message, tell them:

- The key will be saved on their computer, readable only by their user account, in `~/.config/text-to-speech/.env`. It works from any folder, and they won't be asked again.
- Anything pasted into the chat stays in the conversation history. If they'd rather keep the key out of the chat, they can run this in their own terminal instead and paste the key at its hidden prompt (give them the full path of this skill's folder):

  ```bash
  python3 "<this skill's folder>/scripts/text_to_speech.py" --save-key
  ```

  Then they tell you when it's done, and you run `--check-key` again.

**When the user pastes the key in chat:**

1. Write it to a temporary file in your scratch or temp folder with your file-writing tool. Never put the key on a command line (no `echo`, `printf`, heredoc or argument): commands show up in process lists and logs.
2. Save it with the script, then delete the temporary file at once, even if saving failed:

   ```bash
   python3 "<this skill's folder>/scripts/text_to_speech.py" --save-key-file "<temp file>"
   ```

3. Confirm only where it was saved. Never repeat the key, or any part of it, in your replies. Don't write it anywhere else: not a project `.env`, a memory file, a commit or a log.
4. If the script says the key doesn't look valid (it must start with `sk-or-`), ask the user to copy it again from OpenRouter.

## 2. Collect the inputs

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

## 3. Generate the audio

**Never put the user's text inside a shell command.** Text containing quotes, `$( )` or backticks could run as commands. Instead:

1. Save the text exactly as given to a temporary UTF-8 file with your file-writing tool (not `echo`, `printf` or a heredoc), for example in your scratch or temp folder.
2. Run the script with `python3` from the user's current working folder, so its `.env` file is found and the output lands there:

```bash
python3 "<this skill's folder>/scripts/text_to_speech.py" --text-file "<temp file>" --voice "<Voice>" [--emotion <tag>]
```

3. Delete the temporary file afterwards.

Only the voice name, emotion tag and file paths go on the command line; the script rejects voice names and tags it doesn't know. Add `--output <path.wav>` only if the user asks for a specific location. The script never overwrites an existing file; if it reports the file exists, ask the user before adding `--overwrite`.

On success the script prints the absolute path of the saved `.wav` file. By default it saves to `./tts_output/`.

## 4. Deliver the result

- Give the user the file: send or attach it if your environment can, and always state its path.
- If the script fails, show the user its error message. Common causes:
  - **No API key (exit 3):** follow "Setting up a key" in step 1.
  - **401, key rejected:** the key is wrong, disabled or deleted. Tell the user, and offer to set up a new key as in step 1. Saving a new key replaces the old one.
  - **"SSL certificate check failed":** the script already tries `certifi`, then Python's own certificates, then the operating system's certificate file, so this is rare. Don't work around it yourself: no installing packages, changing the user's Python, or setting certificate variables. Show the error and tell the user the fix: on macOS with Python from python.org, run `Install Certificates.command` in their Python folder under `/Applications` once, or `pip install certifi`.
  - **"does not support the detected language":** short texts can be detected as the wrong language (for example Marathi). Retry with `--language hi`.
  - **Other 400 errors:** often an invalid emotion tag. Retry without the tag and tell the user.
  - **402 or 429:** no credits or rate limited. Tell the user; don't retry in a loop.

Text is limited to 10,000 characters per file. For longer text, offer to split it into several files.
