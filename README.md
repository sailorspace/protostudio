# protostudio

A personal Python workbench and prototyping lab managed with **[uv](https://docs.astral.sh/uv/)**. Built for quick experiments in Jupyter Notebooks and for turning working prototypes into reusable tools across **AI/LLMs**, **Audio & Media Automation**, and **Networking & Cybersecurity**.

Current main tool: a **text-to-MP3 pipeline** that turns English vocabulary scripts (the *MyDailyTalks* series) into audio files for listening on the go.

> **Lost your settings or something is broken?** Run `uv sync` to rebuild the environment from `uv.lock`.

---

## Project Structure

```text
protostudio/
├── .venv/                # Virtual environment (created by uv, not committed)
├── .vscode/
│   └── launch.json       # VS Code run/debug configuration
├── audiobooks/           # Episode scripts (.txt) and generated audio (.mp3)
│   ├── episodeStory.txt  # Working script: paste the next episode here
│   ├── episode31.mp3
│   ├── episode32.mp3
│   └── ...
├── notebooks/            # Jupyter notebooks and experiments
│   └── lab1.ipynb
├── src/
│   └── protostudio/      # Reusable package code
│       └── __init__.py
├── .gitignore
├── .python-version       # Python version used by uv
├── main.py               # Entry-point script
├── make_audio.py         # Text-to-MP3 converter (edge-tts)
├── pyproject.toml        # Dependencies and project config (managed by uv)
├── uv.lock               # Locked package versions for reproducible installs
└── README.md
```

---

## Setup (New Machine)

No separate Python install is needed. `uv` downloads the right Python version and builds the environment from `uv.lock`.

1. **Install uv:** see the [uv installation guide](https://docs.astral.sh/uv/getting-started/installation/).

2. **Clone the repository:**
   ```powershell
   git clone <your-repository-url>
   cd protostudio
   ```

3. **Install dependencies:**
   ```powershell
   uv sync
   ```

4. **Open in VS Code** and use the integrated terminal (`Ctrl + ``). The prompt should show `(protostudio)`, which means the environment is active.

5. **Optional, only if a script needs API keys:** create a `.env` file in the project root (for example `OPENAI_API_KEY=your-key-here`) and make sure `.env` is listed in `.gitignore`.

---

## Workflow 1: Create an Episode MP3

Use this workflow when you want **text-to-speech only** and need an MP3 file. It does not create a video.
Requires an internet connection because Edge TTS uses Microsoft's online neural voices.

**Step 1.** Paste the episode script into `audiobooks/episodeStory.txt`, replacing the old content.

**Step 2.** From the project root, run:

```powershell
uv run python make_audio.py audiobooks/episodeStory.txt episode36
```

**Step 3.** Find the generated `audiobooks/episode36.mp3` file in the Explorer panel.

### Command reference

```powershell
uv run python make_audio.py <script.txt> [mp3-name]
```

| Argument | Required | Meaning |
| :--- | :--- | :--- |
| `script.txt` | Yes | Path to the episode script |
| `mp3-name` | No | Name for the MP3. `.mp3` is added if you leave it out. With no name, the MP3 uses the script's name |

| You type | Result |
| :--- | :--- |
| `... audiobooks/episodeStory.txt` | `audiobooks/episodeStory.mp3` |
| `... audiobooks/episodeStory.txt episode36` | `audiobooks/episode36.mp3` |
| `... audiobooks/episodeStory.txt "MyDailyTalks Ep 36"` | `audiobooks/MyDailyTalks Ep 36.mp3` (quotes needed for spaces) |
| `... audiobooks/episodeStory.txt C:\Users\you\Music\Ep36.mp3` | Saved in that folder |

If you give only a name (no folder), the MP3 is saved next to the script. Always use `uv run`, so the project environment is used automatically.

### Workflow: Create an Episode MP4

Generate narrated video with Edge TTS and a title/text frame:

```powershell
uv run python make_video.py audiobooks/episodeStory.txt episode36
```

This creates `audiobooks/episode36.mp4`. It uses the same voice and rate settings as `make_audio.py` unless overridden.

```powershell
# Use a custom voice, size, title, or background image
uv run python make_video.py audiobooks/episodeStory.txt episode36 --voice en-GB-RyanNeural --rate "-5%" --resolution 1920x1080 --title "MyDailyTalks Episode 36" --background cover.jpg

# Reuse an existing MP3
uv run python make_video.py audiobooks/episodeStory.txt episode36 --audio audiobooks/episode36.mp3
```

`make_video.py` uses a bundled FFmpeg binary from `imageio-ffmpeg`, so no separate FFmpeg installation is required.

### Writing a script

Write for listening, not reading. Plain text only. Pattern per word: say the word, slow pronunciation, simple meaning, example sentence, say the word again. Finish with a recall quiz (word, 4-second pause, then the meaning).

```text
Word one. Behoove. [pause] Behoove. Say it: be-HOOVE. [pause 2s]
Behoove means it is the right thing to do, or your duty.
It would behoove us to review the risks before the release. [pause]
Behoove. [pause 2s]
```

| In the script | Pause |
| :--- | :--- |
| `[pause]` | about 1 second |
| `[pause 2s]` | about 2 seconds |
| `[pause 4s]` | about 4 seconds |

Pauses are approximate. Markdown symbols (`**`, `#`) are stripped automatically. Keep notes and spelling checks out of the script.

### Customizing the voice

Edit the settings at the top of `make_audio.py`:

```python
VOICE = "en-IN-NeerjaNeural"   # voice
RATE = "-10%"                  # speed: negative is slower
```

| Voice | Accent |
| :--- | :--- |
| `en-IN-NeerjaNeural` (F), `en-IN-PrabhatNeural` (M) | Indian |
| `en-GB-SoniaNeural` (F), `en-GB-RyanNeural` (M) | British |
| `en-US-AriaNeural` (F), `en-US-GuyNeural` (M) | American |

```powershell
# List English voices
uv run edge-tts --list-voices | Select-String "en-"

# Make a short test clip with a voice
uv run edge-tts --voice en-GB-RyanNeural --text "Behoove means it is the right thing to do." --write-media test.mp3
```

### Troubleshooting

| Problem | Fix |
| :--- | :--- |
| `No module named edge_tts` | Use `uv run python make_audio.py ...`, not plain `python`. Or run `uv sync` |
| File not found | Paths are relative to the terminal's folder. Run from the project root |
| Connection or timeout error | Check your internet connection and retry |
| Voice reads symbols aloud | Remove markdown from the script, or check that `clean()` is intact |
| Pauses feel too short | Use larger numbers, for example `[pause 4s]` |
| A voice stops working | Voice names change. Check the list with `--list-voices` |

---

## Workflow 2: Notebooks

* Open any `.ipynb` file in `notebooks/` (for example `lab1.ipynb`) in VS Code.
* Select the project's `.venv` interpreter as the kernel.
* Run cells one at a time with `Shift + Enter`.

---

## Workflow 3: Run Scripts

```powershell
uv run main.py
```

You can also run or debug from VS Code with `F5`, which uses `.vscode/launch.json`.

Reusable code goes in `src/protostudio/` and can be imported as `protostudio`.

## Azure: Sync an App Service IP Allowlist to SQL

`scripts/azure/Sync-AzureSqlFirewallFromWebApp.ps1` is a reusable Azure PowerShell
script for a specific App Service and Azure SQL server. It collects the App
Service's current and additional outbound IPv4 addresses, reports the existing
App Service IP restrictions, and previews SQL firewall changes. It does not
modify App Service, storage, NSG, or other network policies.

Copy `scripts/azure/config.example.json` to `scripts/azure/config.json`, fill in
the Dev/Stage Azure resource identifiers, then follow
[`scripts/azure/README.md`](scripts/azure/README.md) to sign in, preview, and
apply changes.

`-Apply` creates one exact-IP SQL firewall rule per current App Service outbound
address. It removes only stale rules carrying this script's unique
`balbo-<app>-<hash>-` prefix; manually managed rules and Azure's built-in
`0.0.0.0` rule are left untouched. Azure's confirmation prompt is retained,
and `-WhatIf` can be used with `-Apply` to verify the proposed operations.
Run and review the Dev report before repeating against Stage. The script does
not validate SSO, storage workflows, Functions triggers, Databricks jobs, or
network routing.

---

## Common `uv` Commands

| Task | Command |
| :--- | :--- |
| Rebuild / reset the environment | `uv sync` |
| Add a library | `uv add <package>` |
| Add a dev/notebook tool | `uv add --dev <package>` |
| Run a Python script | `uv run <script.py>` |
| Remove a library | `uv remove <package>` |

---

## Git Notes

* The `audiobooks/` folder currently holds `.mp3` files. They are large, so add `*.mp3` to `.gitignore` if you do not want them in the repository.
* Keep `.venv/` and `.env` out of Git as well.

---

## Disclaimer
Any networking or security tools added to this project are strictly for educational study, authorized lab testing, and defensive research.

## voices and languages
 
# Microsoft Edge TTS – English Neural Voices

This document lists the available English neural voices supported by the project, grouped by region, gender, and speaking style.

## 1. Voice Summary

| Attribute | Count |
|---|---:|
| Total voices | 46 |
| Female voices | 23 |
| Male voices | 23 |
| Regions / accents | 14 |

## 2. Voices by Region

### 🇮🇳 Indian English (IN)

| Voice ID | Gender | Style | Characteristics |
|---|---|---|---|
| `en-IN-NeerjaExpressiveNeural` | Female | General | Friendly, Positive |
| `en-IN-NeerjaNeural` | Female | General | Friendly, Positive |
| `en-IN-PrabhatNeural` | Male | General | Friendly, Positive |

### 🇺🇸 US English (US)

| Voice ID | Gender | Style | Characteristics |
|---|---|---|---|
| `en-US-AnaNeural` | Female | Cartoon, Conversation | Cute |
| `en-US-AndrewMultilingualNeural` | Male | Conversation, Copilot | Warm, Confident, Authentic, Honest |
| `en-US-AndrewNeural` | Male | Conversation, Copilot | Warm, Confident, Authentic, Honest |
| `en-US-AriaNeural` | Female | News, Novel | Positive, Confident |
| `en-US-AvaMultilingualNeural` | Female | Conversation, Copilot | Expressive, Caring, Pleasant, Friendly |
| `en-US-AvaNeural` | Female | Conversation, Copilot | Expressive, Caring, Pleasant, Friendly |
| `en-US-BrianMultilingualNeural` | Male | Conversation, Copilot | Approachable, Casual, Sincere |
| `en-US-BrianNeural` | Male | Conversation, Copilot | Approachable, Casual, Sincere |
| `en-US-ChristopherNeural` | Male | News, Novel | Reliable, Authority |
| `en-US-EmmaMultilingualNeural` | Female | Conversation, Copilot | Cheerful, Clear, Conversational |
| `en-US-EmmaNeural` | Female | Conversation, Copilot | Cheerful, Clear, Conversational |
| `en-US-EricNeural` | Male | News, Novel | Rational |
| `en-US-GuyNeural` | Male | News, Novel | Passion |
| `en-US-JennyNeural` | Female | General | Friendly, Considerate, Comfort |
| `en-US-MichelleNeural` | Female | News, Novel | Friendly, Pleasant |
| `en-US-RogerNeural` | Male | News, Novel | Lively |
| `en-US-SteffanNeural` | Male | News, Novel | Rational |

### 🇬🇧 British English (GB)

| Voice ID | Gender | Style | Characteristics |
|---|---|---|---|
| `en-GB-LibbyNeural` | Female | General | Friendly, Positive |
| `en-GB-MaisieNeural` | Female | General | Friendly, Positive |
| `en-GB-RyanNeural` | Male | General | Friendly, Positive |
| `en-GB-SoniaNeural` | Female | General | Friendly, Positive |
| `en-GB-ThomasNeural` | Male | General | Friendly, Positive |

### 🌏 Other English Accents

| Region | Voice ID | Gender | Style / Characteristics |
|---|---|---|---|
| Australia | `en-AU-NatashaNeural` | Female | General – Friendly, Positive |
| Australia | `en-AU-WilliamMultilingualNeural` | Male | General – Friendly, Positive |
| Canada | `en-CA-ClaraNeural` | Female | General – Friendly, Positive |
| Canada | `en-CA-LiamNeural` | Male | General – Friendly, Positive |
| Hong Kong | `en-HK-SamNeural` | Male | General – Friendly, Positive |
| Hong Kong | `en-HK-YanNeural` | Female | General – Friendly, Positive |
| Ireland | `en-IE-ConnorNeural` | Male | General – Friendly, Positive |
| Ireland | `en-IE-EmilyNeural` | Female | General – Friendly, Positive |
| Kenya | `en-KE-AsiliaNeural` | Female | General – Friendly, Positive |
| Kenya | `en-KE-ChilembaNeural` | Male | General – Friendly, Positive |
| Nigeria | `en-NG-AbeoNeural` | Male | General – Friendly, Positive |
| Nigeria | `en-NG-EzinneNeural` | Female | General – Friendly, Positive |
| New Zealand | `en-NZ-MitchellNeural` | Male | General – Friendly, Positive |
| New Zealand | `en-NZ-MollyNeural` | Female | General – Friendly, Positive |
| Philippines | `en-PH-JamesNeural` | Male | General – Friendly, Positive |
| Philippines | `en-PH-RosaNeural` | Female | General – Friendly, Positive |
| Singapore | `en-SG-LunaNeural` | Female | General – Friendly, Positive |
| Singapore | `en-SG-WayneNeural` | Male | General – Friendly, Positive |
| Tanzania | `en-TZ-ElimuNeural` | Male | General – Friendly, Positive |
| Tanzania | `en-TZ-ImaniNeural` | Female | General – Friendly, Positive |
| South Africa | `en-ZA-LeahNeural` | Female | General – Friendly, Positive |
| South Africa | `en-ZA-LukeNeural` | Male | General – Friendly, Positive |

## 3. Recommended Voices for MyDailyTalks

These are suggested voices to audition for spoken vocabulary lessons.

| Voice ID | Why test it? |
|---|---|
| `en-IN-NeerjaExpressiveNeural` | Indian English with expressive delivery |
| `en-US-EmmaNeural` | Cheerful and conversational |
| `en-US-AndrewNeural` | Warm and confident male voice |
| `en-GB-SoniaNeural` | Friendly British English |
| `en-US-BrianNeural` | Approachable and casual male voice |

## 4. Python Usage

Install Edge TTS:

```bash
pip install edge-tts
```

Generate speech:

```bash
edge-tts \
  --voice "en-IN-NeerjaExpressiveNeural" \
  --text "Welcome to MyDailyTalks. Let's improve our vocabulary." \
  --write-media "mydailytalks.mp3"
```

List available English voices:

```bash
edge-tts --list-voices
```

## 5. Voice Selection Guidelines

- **Vocabulary lessons:** Prefer clear, conversational voices.
- **Pronunciation practice:** Choose an accent and retain it consistently across lessons.
- **Narrative episodes:** Prefer expressive, natural-sounding voices.
- **Male / female alternatives:** Keep a small shortlist for comparison.
- **Production:** Test a sample before selecting the default voice.

---

*Note: Voice names and descriptions in this README reflect the supplied voice inventory. Availability and supported styles may change with the Edge TTS service.*


## End
