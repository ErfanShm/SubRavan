# SubRavan

Turn episode subtitles into **casual, watchable Persian (Farsi) ASS** softsubs.

Drop a project folder under `input/`, run one command (or `run.bat`), and get styled Farsi `.ass` files in a matching `output/` folder. Timings stay from the source; only dialogue is translated via an OpenAI-compatible LLM API (e.g. [AvalAI](https://avalai.ir)).

**Repo:** [github.com/ErfanShm/SubRavan](https://github.com/ErfanShm/SubRavan)

## Features

- **Project folders** — organize by show/movie (`input/X-Men S02/…` → `output/X-Men S02/…`)
- **Formats** — `.srt`, `.ass`, `.ssa`, `.vtt`, plus `.zip` packs of those
- **Zip flow** — extract subtitle files into the project folder, then delete the zip
- **Idempotent** — skips work when `*.fa.ass` already exists
- **Casual Farsi tone** — colloquial prompts; swearing kept when present in the source
- **Standards pass** — soft line length / 2-line / reading-speed checks
- **ASS style** — Vazirmatn + `Encoding=-1` / `Language: fa` for libass RTL
- **Parallel batches** — configurable chunk size and concurrency
- **Windows menu** — `run.bat` with numbered actions

## Requirements

- Python **3.10+**
- An OpenAI-compatible API key (`LLM_API_KEY`)
- A **libass**-based player for correct RTL (mpv, VLC, or PotPlayer with libass — not classic VSFilter)
- [Vazirmatn](https://github.com/rastikerdar/vazirmatn) installed on the system for the default font

## Quick start

### Windows (easiest)

1. Copy `.env.example` → `.env` and set `LLM_API_KEY`
2. Double-click **`run.bat`**
3. Choose **1** to process all projects

`run.bat` creates `.venv` and installs the package if needed.

### CLI

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate

pip install -e ".[dev]"
cp .env.example .env   # then edit LLM_API_KEY
```

```bash
# Translate everything under input/<project>/
subravan process

# Verbose
subravan process -v

# Specific files inside a project folder
subravan process "input/X-Men S02/episode.srt"
subravan process "input/X-Men S02/pack.zip"

# Re-apply RTL / ASS header fixes (no LLM)
subravan fix-rtl
```

## Folder layout

```
input/
  My Show/                 # required: files must live in a project folder
    episode01.srt
    pack.zip               # extracted here, then removed
output/
  My Show/
    episode01.fa.ass
```

Files sitting **directly** in `input/` (not inside a subfolder) are ignored on purpose.

## Configuration

Environment variables (via `.env`):

| Variable | Default | Meaning |
|----------|---------|---------|
| `LLM_API_KEY` | _(required)_ | API key |
| `LLM_BASE_URL` | `https://api.avalai.ir/v1` | OpenAI-compatible base URL |
| `LLM_MODEL` | `gemini-3.6-flash` | Model id |
| `INPUT_DIR` | `input` | Source root |
| `OUTPUT_DIR` | `output` | Destination root |
| `CHUNK_SIZE` | `80` | Cues per LLM request |
| `CONCURRENCY` | `4` | Parallel LLM / file workers |

Never commit `.env`. Use `.env.example` as the template.

## Output ASS style

```
Style: Default,Vazirmatn,24,&H00FFFFFF,&H000000FF,&H001C1C1C,&H70000000,...
Encoding: -1
Language: fa
```

`Encoding=-1` enables libass auto RTL/BIDI for mixed Persian + English names.

## How it works

1. Discover project folders under `input/`
2. Expand zips → subtitle files in that folder → delete zip
3. Skip if matching `output/<project>/<stem>.fa.ass` already exists
4. Parse cues → translate text in parallel chunks → standards pass → write ASS

## Development

```bash
pip install -e ".[dev]"
pytest
```

Package code lives in `src/subravan/`.

## Roadmap

- Video / audio → Farsi ASS (speech-to-text), reusing the same Cue → ASS path

## License

Add a license when you publish the repo (e.g. MIT).
