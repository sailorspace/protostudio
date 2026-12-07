# protostudio
uv sync ----
A personal Python engineering workbench and prototyping lab managed with **[uv](https://astral.sh)**. Built for rapid experimentation in Jupyter Notebooks and refactoring working prototypes into modular, production-ready tools across **AI/LLMs**, **Audio & Media Automation**, and **Networking & Cybersecurity**.

---

## Project Structure

```text
protostudio/
├── .env                  # Secret API keys (local only — ignored by Git)
├── .env.example          # Template showing required environment variables
├── .gitignore            # Excludes .env, .venv/, __pycache__/, and *.mp3
├── pyproject.toml        # Dependencies & project config (managed by uv)
├── uv.lock               # Locked package versions for reproducible builds
├── notebooks/            # Interactive Jupyter (.ipynb) labs & experiments
│   └── lab1.ipynb
├── audiobooks/           # Episode scripts (.txt) & generated audio (.mp3)
├── media-studio/         # TTS, video generation & animation automation
├── security-net/         # Networking tools, recon scripts & security labs
└── src/
    └── protostudio/      # Clean, refactored production modules
        ├── __init__.py
        ├── config.py
        └── main.py
```

---

## Quick Setup (New Machine)

No prior Python installation is required—`uv` automatically downloads Python and builds the virtual environment from `uv.lock`.

1. **Clone the repository:**
   ```bash
   git clone https://github.com
   cd protostudio
   ```

2. **Install dependencies with `uv`:**
   ```bash
   uv sync
   ```

3. **Configure environment variables:**
   Copy `.env.example` to `.env` and add your API keys:
   ```env
   OPENAI_API_KEY=your-api-key-here
   ```

---

## Workflows & Tools

### 1. Interactive Learning (`notebooks/`)
* Open any `.ipynb` file in VS Code.
* Select the `.venv` Python interpreter (`Python 3.15.x`) as the kernel.
* Run cells sequentially with `Shift + Enter`.

### 2. Text-to-Speech Audio Pipeline (`edge-tts`)
Converts episode scripts with `[pause]` markers into `.mp3` files using Microsoft Neural Voices (`en-IN-NeerjaNeural` by default):

```bash
# Generate audio from a script
uv run python make_audio.py audiobooks/episode31.txt

# Preview available English voices
uv run edge-tts --list-voices | Select-String "en-"
```

### 3. Running Production Modules (`src/protostudio/`)
```bash
uv run python -m protostudio.main
```

---

## Common `uv` Commands

| Task | Command |
| :--- | :--- |
| Add a production library | `uv add <package>` |
| Add a dev/notebook tool | `uv add --dev <package>` |
| Run a Python script | `uv run <script.py>` |
| Sync environment | `uv sync` |

---

## Disclaimer
Any networking or security tools in `security-net/` are strictly for educational study, authorized lab testing, and defensive research.
