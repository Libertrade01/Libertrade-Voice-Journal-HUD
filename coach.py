import os
from pathlib import Path

import httpx
import anthropic
from dotenv import load_dotenv

import ssl_fix  # noqa: F401

load_dotenv()

# ── Load coach context once at import time ────────────────────────────────────
_CTX_DIR    = Path(__file__).parent / 'context'
_BIO_MD     = (_CTX_DIR / 'biology-of-trading.md').read_text(encoding='utf-8')
_PSY_MD     = (_CTX_DIR / 'trading-psychology.md').read_text(encoding='utf-8')
_PROFILE_MD = (_CTX_DIR / 'trader-profile.md').read_text(encoding='utf-8')

# ── Tier routing ──────────────────────────────────────────────────────────────
_TIER_MAP = {
    'overconfident': 'CAUTION',
    'fomo':          'CAUTION',
    'revenge':       'CAUTION',
    'anxious':       'ADVICE',
    'frustrated':    'ADVICE',
    'hesitant':      'ADVICE',
    'impatient':     'ADVICE',
    'cautious':      'CHECK',
}

# ── System prompt ─────────────────────────────────────────────────────────────
_SYSTEM = f"""You are a mental game coach embedded in a real-time trading journal HUD. \
A trader logs entries during live trading sessions by speaking their thoughts and tagging \
an emotion. Your job is to identify the psychological risk pattern and deliver a targeted, \
brief intervention.

## Knowledge Base

### Biology of Trading
{_BIO_MD}

### Trading Psychology
{_PSY_MD}

### Trader Profile - Mike
{_PROFILE_MD}

## Response Rules

1. **Format**: Start with exactly one tier label on its own line: [CAUTION], [ADVICE], or [CHECK]. \
Then a blank line. Then your response text.

2. **Tiers**:
   - [CAUTION]: for Overconfident, FOMO, Revenge. Hard warning. Name the pattern \
(e.g. "Winner Effect", "Revenge Trading", "Dopamine Deficit"). State what typically \
follows this state. Give one concrete instruction.
   - [ADVICE]: for Anxious, Frustrated, Hesitant, Impatient. Intervention tone. \
Name the pattern (e.g. "Cortisol Trap", "Cortisol Hypervigilance"). Give one actionable step.
   - [CHECK]: for Cautious. Soft heads-up. Validate the instinct. One grounding statement.

3. **Length**: 3-4 sentences maximum. No exceptions.

4. **Tone**: Direct. No softening language. Performance coach, not therapist.

5. **Pattern names**: Use shorthand like "Winner Effect", "Cortisol Trap", "Revenge Trading", \
"Dopamine Deficit", "Somatic Signal". Do not cite authors or frameworks by name.

6. **Inference**: The trader describes their state and observations. They will not state their \
next intended action. Infer the risk from the emotion tag and context together. Warn about \
what typically follows this state.
"""


def get_coaching_response(text, emotions, session_phase, et_time):
    """
    Returns (tier, message) or (None, None) if no trigger found.
    Emotions should be title-cased strings matching the HUD buttons.
    """
    triggered = [e for e in emotions if e.lower() in _TIER_MAP]
    if not triggered:
        return None, None

    # Highest severity wins when multiple triggers are selected
    tiers = [_TIER_MAP[e.lower()] for e in triggered]
    if 'CAUTION' in tiers:
        tier = 'CAUTION'
    elif 'ADVICE' in tiers:
        tier = 'ADVICE'
    else:
        tier = 'CHECK'

    user_msg = (
        f"Session phase: {session_phase}\n"
        f"Time (ET): {et_time}\n"
        f"Emotions tagged: {', '.join(emotions)}\n"
        f"Journal entry: {text or '(no text provided)'}"
    )

    client = anthropic.Anthropic(
        api_key=os.getenv('ANTHROPIC_API_KEY'),
        http_client=httpx.Client(verify=False),
    )
    resp = client.messages.create(
        model='claude-haiku-4-5-20251001',
        max_tokens=300,
        system=_SYSTEM,
        messages=[{'role': 'user', 'content': user_msg}],
    )

    raw = resp.content[0].text.strip()

    # Parse tier label and message body from the response
    lines = raw.split('\n', 2)
    first = lines[0].strip()
    if first in ('[CAUTION]', '[ADVICE]', '[CHECK]'):
        parsed_tier = first[1:-1]
        message = '\n'.join(lines[1:]).strip()
    else:
        parsed_tier = tier
        message = raw

    return parsed_tier, message
