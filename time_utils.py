from datetime import datetime
import pytz

NY = pytz.timezone('America/New_York')


def get_et_now():
    return datetime.now(NY)


def get_et_time_str():
    return get_et_now().strftime('%H:%M:%S ET')


def get_session_phase():
    t = get_et_now()
    mins = t.hour * 60 + t.minute
    if mins < 570:  return 'pre-market'
    if mins < 630:  return 'rth-open'
    if mins < 840:  return 'mid-session'
    if mins < 960:  return 'rth-close'
    return 'after-hours'


def get_trading_day():
    return get_et_now().date()


def is_rth():
    t = get_et_now()
    mins = t.hour * 60 + t.minute
    return 570 <= mins < 960  # 09:30 – 16:00 ET
