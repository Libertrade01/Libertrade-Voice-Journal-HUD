from supabase import create_client
from dotenv import load_dotenv
import os

load_dotenv()

client = create_client(
    os.getenv('SUPABASE_URL'),
    os.getenv('SUPABASE_ANON_KEY')
)


def log_entry(et_time, session_phase, text, emotions, trading_day, lesson=None):
    client.table('intraday_journal').insert({
        'et_time':       et_time,
        'session_phase': session_phase,
        'dictated_text': text or None,
        'emotions':      emotions,
        'trading_day':   str(trading_day),
        'lesson_text':   lesson or None,
    }).execute()


def get_today_entries(trading_day):
    result = (
        client.table('intraday_journal')
        .select('et_time, emotions, dictated_text, lesson_text, session_phase')
        .eq('trading_day', str(trading_day))
        .order('created_at')
        .execute()
    )
    return result.data
