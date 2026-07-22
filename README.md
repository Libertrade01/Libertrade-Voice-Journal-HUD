# SENTINEL Mental-Game Agent

A desktop mental-game copilot for live trading sessions.

SENTINEL is an always-on-top PyQt6 HUD. In tense market moments, capture is click-and-speak via [Willow](https://willowvoice.com) dictation into the journal field. Tag the emotion, and when a risky state appears, Claude returns a short tiered intervention grounded in private coaching context. Entries land in Supabase with timestamps for later review against trade times and outcomes.

## What this repo is

- Always-on-top desktop HUD (`hud.py`)
- Deterministic emotion → tier routing + Claude coach (`coach.py`)
- Supabase journal persistence (`supabase_client.py`)
- Windows launch helpers (`launch.vbs`, `setup_shortcut.py`)

## What this repo is not

- Built-in speech recognition (Willow is the speak layer)
- The private trader-profile / psychology knowledge base (`context/` is local and gitignored)
- A trade analytics dashboard (timestamps enable later pattern review)

## Architecture

```text
Willow click-to-speak
  -> SENTINEL HUD journal field
  -> emotion tags
  -> Supabase intraday_journal entry
  -> deterministic tier routing (CAUTION / ADVICE / CHECK)
  -> Claude Haiku coach with private context
  -> tiered overlay + saved ai_response
```

Routing happens before the model runs. The model coaches inside a fixed severity tier and must stay within 3-4 sentences.

## Emotion → tier map

| Emotions | Tier |
|----------|------|
| Overconfident, FOMO, Revenge | CAUTION |
| Anxious, Frustrated, Hesitant, Impatient | ADVICE |
| Cautious | CHECK |

## Stack

- Python
- PyQt6
- Anthropic Claude Haiku
- Willow Dictation (external capture layer)
- Supabase
- pynput / python-dotenv / pytz

## Quick start

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Fill SUPABASE_URL, SUPABASE_ANON_KEY, ANTHROPIC_API_KEY
```

Create a local `context/` folder next to the app with:

- `biology-of-trading.md`
- `trading-psychology.md`
- `trader-profile.md`

These files are required at import time and are intentionally not public.

```bash
python main.py
```

Optional Windows helpers:

```bash
python setup_shortcut.py
# or double-click launch.vbs / launch_debug.bat
```

## Environment

| Variable | Purpose |
|----------|---------|
| `SUPABASE_URL` | Supabase project URL |
| `SUPABASE_ANON_KEY` | Client key for journal writes |
| `ANTHROPIC_API_KEY` | Claude API key for the coach |

Keep coaching notes and personal profile material in local `context/` only.

## Notes

- `ssl_fix.py` is a Windows SSL trust workaround for Anthropic/Supabase httpx calls. It is an operational patch for desk use, not a product feature.
- Journal rows store ET time, session phase, trading day, emotions, dictated text, and AI response so later review can compare emotional state with trade timing and outcomes.
