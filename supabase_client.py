from supabase import create_client
from dotenv import load_dotenv
import os
import re

import ssl_fix  # noqa: F401 — must load before create_client

load_dotenv()

client = create_client(
    os.getenv('SUPABASE_URL'),
    os.getenv('SUPABASE_ANON_KEY')
)


def _clean_transcription(text):
    """Normalise common speech-to-text errors before saving."""
    if not text:
        return text
    # 90 MA / 9 MA / 9MA / 90MA -> 9 EMA
    text = re.sub(r'\b90[\s-]*MA\b', '9 EMA', text, flags=re.IGNORECASE)
    text = re.sub(r'\b9[\s-]*MA\b',  '9 EMA', text, flags=re.IGNORECASE)
    return text


def log_entry(et_time, session_phase, text, emotions, trading_day, lesson=None, tags=None):
    result = client.table('intraday_journal').insert({
        'et_time':       et_time,
        'session_phase': session_phase,
        'dictated_text': _clean_transcription(text) or None,
        'emotions':      emotions,
        'trading_day':   str(trading_day),
        'lesson_text':   _clean_transcription(lesson) or None,
        'tags':          tags or [],
    }).execute()
    return result.data[0]['id'] if result.data else None


def update_ai_response(entry_id, ai_response):
    client.table('intraday_journal').update({
        'ai_response': ai_response,
    }).eq('id', entry_id).execute()


def get_today_entries(trading_day):
    result = (
        client.table('intraday_journal')
        .select('et_time, emotions, dictated_text, lesson_text, session_phase')
        .eq('trading_day', str(trading_day))
        .order('created_at')
        .execute()
    )
    return result.data
