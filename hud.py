import sys
from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QTextEdit,
    QHBoxLayout, QVBoxLayout, QScrollArea, QFrame
)
from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal

from time_utils import get_et_time_str, get_session_phase, get_trading_day, is_rth
from supabase_client import log_entry, get_today_entries, update_ai_response
from coach import get_coaching_response

# ── Colour palette (matches LibertradeDeck) ───────────────────────────────────
BG     = '#0f0f0f'
BG2    = '#1a1a1a'
BG3    = '#141414'
BORDER = '#2a2a2a'
TEXT   = '#ffffff'
MUTED  = '#606060'
TEAL   = '#2dd4bf'
PURPLE = '#a78bfa'
GREEN  = '#22c55e'
AMBER  = '#f59e0b'
RED    = '#ef4444'

# ── Emotions: rows and colour mapping ─────────────────────────────────────────
EMO_ROWS = [
    ['Neutral', 'Focused', 'Confident', 'Calm', 'Patient'],   # green
    ['Overconfident', 'FOMO', 'Revenge'],                      # red
    ['Anxious', 'Frustrated', 'Hesitant', 'Impatient', 'Cautious'],  # amber / teal
]
EMOTIONS = [e for row in EMO_ROWS for e in row]

EMO_COLOR = {
    'Neutral': GREEN, 'Focused': GREEN, 'Confident': GREEN,
    'Calm': GREEN,    'Patient': GREEN,
    'Overconfident': RED, 'FOMO': RED, 'Revenge': RED,
    'Anxious': AMBER, 'Frustrated': AMBER, 'Hesitant': AMBER, 'Impatient': AMBER,
    'Cautious': TEAL,
}


def _hex_to_rgb(color):
    h = color.lstrip('#')
    return f"{int(h[0:2], 16)}, {int(h[2:4], 16)}, {int(h[4:6], 16)}"


# ── Mental game coach trigger set ────────────────────────────────────────────
TRIGGER_EMOTIONS = {
    'Overconfident', 'FOMO', 'Revenge',
    'Anxious', 'Frustrated', 'Hesitant', 'Impatient',
    'Cautious',
}


# ── Mental game coach thread ──────────────────────────────────────────────────
class CoachThread(QThread):
    response_ready = pyqtSignal(str, str)  # tier, message

    def __init__(self, text, emotions, session_phase, et_time, entry_id):
        super().__init__()
        self.text          = text
        self.emotions      = emotions
        self.session_phase = session_phase
        self.et_time       = et_time
        self.entry_id      = entry_id

    def run(self):
        try:
            tier, message = get_coaching_response(
                self.text, self.emotions, self.session_phase, self.et_time
            )
            if tier and message:
                self.response_ready.emit(tier, message)
        except Exception as e:
            print(f'[coach] {e}')


# ── Mental game coach overlay ─────────────────────────────────────────────────
class CoachOverlay(QWidget):

    _TIER_COLORS = {'CAUTION': RED, 'ADVICE': AMBER, 'CHECK': TEAL}

    def __init__(self, tier, message):
        super().__init__()
        color = self._TIER_COLORS.get(tier, TEAL)
        rgb   = _hex_to_rgb(color)

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint  |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        card = QFrame()
        card.setFixedWidth(500)
        card.setStyleSheet(f'''
            QFrame {{
                background: {BG};
                border: 1px solid {color};
                border-radius: 14px;
            }}
            QLabel {{ background: transparent; border: none; }}
        ''')

        cl = QVBoxLayout(card)
        cl.setContentsMargins(22, 18, 22, 22)
        cl.setSpacing(12)

        # Tier label + dismiss hint
        hrow = QHBoxLayout()
        tier_lbl = QLabel(tier)
        tier_lbl.setStyleSheet(
            f'color: {color}; font-size: 10px; font-weight: 700; '
            f'letter-spacing: 3px; font-family: "JetBrains Mono", monospace;'
        )
        hrow.addWidget(tier_lbl)
        hrow.addStretch()
        dim_lbl = QLabel('esc or click to dismiss')
        dim_lbl.setStyleSheet(f'color: {MUTED}; font-size: 10px;')
        hrow.addWidget(dim_lbl)
        cl.addLayout(hrow)

        # Accent line
        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f'background: rgba({rgb}, 0.3); border: none;')
        cl.addWidget(sep)

        # Message
        msg_lbl = QLabel(message)
        msg_lbl.setWordWrap(True)
        msg_lbl.setFixedWidth(456)
        msg_lbl.setStyleSheet(f'color: {TEXT}; font-size: 13px;')
        cl.addWidget(msg_lbl)

        outer.addWidget(card)

        self.adjustSize()
        scr = QApplication.primaryScreen().availableGeometry()
        self.move(
            scr.x() + (scr.width()  - self.width())  // 2,
            scr.y() + (scr.height() - self.height()) // 2,
        )
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, event):
        self.close()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()

    def showEvent(self, event):
        super().showEvent(event)
        self.activateWindow()
        self.raise_()
        self.setFocus()


# ── Global hotkey thread ──────────────────────────────────────────────────────
class HotkeyThread(QThread):
    triggered = pyqtSignal()

    def run(self):
        try:
            from pynput import keyboard

            def on_activate():
                self.triggered.emit()

            with keyboard.GlobalHotKeys({'<ctrl>+<shift>+j': on_activate}) as h:
                h.join()
        except Exception as e:
            print(f'[hotkey] {e}')


# ── Custom QTextEdit that fires submit on bare Enter ─────────────────────────
class JournalTextEdit(QTextEdit):
    submit_requested = pyqtSignal()

    def keyPressEvent(self, event):
        bare_enter = event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
        shift_held  = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        if bare_enter and not shift_held:
            self.submit_requested.emit()
        else:
            super().keyPressEvent(event)


# ── Main HUD widget ───────────────────────────────────────────────────────────
class JournalHUD(QWidget):

    def __init__(self):
        super().__init__()
        self.is_minimised  = True
        self.selected_emotions = set()
        self.morning_checkin   = False
        self.drag_pos      = None
        self._pulse_on     = True
        self._pill_pos     = None  # remembered position across expand/collapse

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint  |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        self._screen = QApplication.primaryScreen().availableGeometry()  # initial default only
        self._build_ui()
        self._enter_pill()

        # Clock refreshes every second
        t = QTimer(self)
        t.timeout.connect(self._tick_clock)
        t.start(1_000)

        # Dot pulse every 1.2 s
        p = QTimer(self)
        p.timeout.connect(self._pulse)
        p.start(1_200)

        # Global hotkey
        self._hotkey = HotkeyThread()
        self._hotkey.triggered.connect(self.toggle)
        self._hotkey.start()

    # ── UI construction ───────────────────────────────────────────────────────

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── PILL ──────────────────────────────────────────────────────────────
        self.pill = QFrame()
        self.pill.setFixedSize(230, 36)
        self.pill.setStyleSheet(f'''
            QFrame {{
                background: {BG};
                border: 1px solid {BORDER};
                border-radius: 18px;
            }}
            QLabel {{
                background: transparent;
                border: none;
            }}
        ''')
        pl = QHBoxLayout(self.pill)
        pl.setContentsMargins(12, 0, 14, 0)
        pl.setSpacing(8)

        self.pill_dot  = QLabel('●')
        self.pill_dot.setStyleSheet(f'color: {GREEN}; font-size: 8px;')
        pl.addWidget(self.pill_dot)

        self.pill_time = QLabel(get_et_time_str())
        self.pill_time.setStyleSheet(
            f'color: {TEXT}; font-family: "JetBrains Mono", monospace; font-size: 12px; font-weight: 500;'
        )
        pl.addWidget(self.pill_time)

        lbl = QLabel('JOURNAL')
        lbl.setStyleSheet(f'color: {MUTED}; font-size: 10px; letter-spacing: 2px;')
        pl.addWidget(lbl)

        pl.addSpacing(6)
        arr = QLabel('→')
        arr.setStyleSheet(f'color: rgba(255,255,255,0.35); font-size: 11px;')
        pl.addWidget(arr)

        # Click to expand, drag to move (distinguished by movement threshold)
        self.pill.mousePressEvent   = self._pill_press
        self.pill.mouseMoveEvent    = self._pill_move
        self.pill.mouseReleaseEvent = self._pill_release
        self.pill.setCursor(Qt.CursorShape.PointingHandCursor)
        root.addWidget(self.pill)


        # ── HUD ───────────────────────────────────────────────────────────────
        self.hud = QFrame()
        self.hud.setFixedWidth(380)
        self.hud.setObjectName('hud')
        self.hud.setStyleSheet(f'''
            QFrame#hud {{
                background: {BG};
                border: 1px solid {BORDER};
                border-radius: 12px;
            }}
        ''')
        hl = QVBoxLayout(self.hud)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(0)

        hl.addWidget(self._build_header())
        hl.addWidget(self._build_body())
        hl.addWidget(self._build_log_strip())

        root.addWidget(self.hud)

    def _build_header(self):
        hdr = QFrame()
        hdr.setFixedHeight(40)
        hdr.setStyleSheet(f'background: transparent; border-bottom: 1px solid {BORDER};')
        h = QHBoxLayout(hdr)
        h.setContentsMargins(14, 0, 14, 0)
        h.setSpacing(8)

        self.hud_dot  = QLabel('●')
        self.hud_dot.setStyleSheet(f'color: {GREEN}; font-size: 8px;')
        h.addWidget(self.hud_dot)

        self.hud_time = QLabel(get_et_time_str())
        self.hud_time.setStyleSheet(
            f'color: {TEXT}; font-family: "JetBrains Mono", monospace; font-size: 12px; font-weight: 500;'
        )
        h.addWidget(self.hud_time)
        h.addStretch()

        # Drag window by header bar
        hdr.mousePressEvent   = lambda e: setattr(self, 'drag_pos', e.globalPosition().toPoint() - self.frameGeometry().topLeft()) if e.button() == Qt.MouseButton.LeftButton else None
        hdr.mouseMoveEvent    = lambda e: self.move(e.globalPosition().toPoint() - self.drag_pos) if self.drag_pos and e.buttons() == Qt.MouseButton.LeftButton else None
        hdr.mouseReleaseEvent = lambda e: setattr(self, 'drag_pos', None)
        hdr.setCursor(Qt.CursorShape.SizeAllCursor)

        min_lbl = QLabel('minimise ↓')
        min_lbl.setStyleSheet(f'color: {MUTED}; font-size: 10px;')
        min_lbl.setCursor(Qt.CursorShape.PointingHandCursor)
        min_lbl.mousePressEvent = lambda _: self.collapse()
        h.addWidget(min_lbl)

        dim = QLabel('●')
        dim.setStyleSheet(f'color: {BORDER}; font-size: 9px;')
        h.addWidget(dim)

        return hdr

    def _build_body(self):
        body = QFrame()
        body.setStyleSheet('background: transparent; border: none;')
        b = QVBoxLayout(body)
        b.setContentsMargins(14, 12, 14, 10)
        b.setSpacing(8)

        # Thought textarea
        b.addWidget(self._section_label('THOUGHT'))
        self.textarea = JournalTextEdit()
        self.textarea.setPlaceholderText('Speak your thought...')
        self.textarea.setMinimumHeight(60)
        self.textarea.setFixedHeight(60)
        self.textarea.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.textarea.setStyleSheet(self._textarea_style())
        self.textarea.submit_requested.connect(self.submit_entry)
        self.textarea.document().contentsChanged.connect(
            lambda: self._auto_resize(self.textarea, 60)
        )
        b.addWidget(self.textarea)

        # Emotion buttons
        b.addWidget(self._section_label('EMOTION'))
        self.emotion_btns = {}
        for row_emos in EMO_ROWS:
            b.addWidget(self._build_emotion_row(row_emos))

        # Lesson textarea
        b.addWidget(self._section_label('LESSONS & REFLECTIONS', color=PURPLE))
        self.lesson_box = QTextEdit()
        self.lesson_box.setPlaceholderText('Capture a lesson or observation...')
        self.lesson_box.setMinimumHeight(48)
        self.lesson_box.setFixedHeight(48)
        self.lesson_box.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.lesson_box.setStyleSheet(self._textarea_style(accent=PURPLE))
        self.lesson_box.document().contentsChanged.connect(
            lambda: self._auto_resize(self.lesson_box, 48)
        )
        b.addWidget(self.lesson_box)

        # Quick tags
        tag_row = QFrame()
        tag_row.setStyleSheet('background: transparent; border: none;')
        tl = QHBoxLayout(tag_row)
        tl.setContentsMargins(0, 4, 0, 0)
        tl.setSpacing(6)
        self.morning_btn = QPushButton('☀  Morning Check-in')
        self.morning_btn.setFixedHeight(26)
        self.morning_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.morning_btn.setStyleSheet(self._tag_btn_style(False))
        self.morning_btn.clicked.connect(self._toggle_morning)
        tl.addWidget(self.morning_btn)
        tl.addStretch()
        b.addWidget(tag_row)

        # Submit row
        sub_row = QFrame()
        sub_row.setStyleSheet('background: transparent; border: none;')
        sl = QHBoxLayout(sub_row)
        sl.setContentsMargins(0, 4, 0, 0)
        sl.addStretch()
        sub_btn = QPushButton('Submit →')
        sub_btn.setFixedHeight(30)
        sub_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        sub_btn.setStyleSheet(f'''
            QPushButton {{
                background: #f0f0f0; color: #0a0a0a;
                border: none; border-radius: 8px;
                padding: 0 18px; font-size: 12px; font-weight: 700;
            }}
            QPushButton:hover   {{ background: #ffffff; }}
            QPushButton:pressed {{ background: #d0d0d0; }}
        ''')
        sub_btn.clicked.connect(self.submit_entry)
        sl.addWidget(sub_btn)
        b.addWidget(sub_row)

        return body

    def _build_emotion_row(self, emotions):
        row = QFrame()
        row.setStyleSheet('background: transparent; border: none;')
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(5)
        for emo in emotions:
            btn = QPushButton(emo)
            btn.setFixedHeight(24)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(self._emo_style(False, emo))
            btn.clicked.connect(lambda _, e=emo: self._toggle_emotion(e))
            self.emotion_btns[emo] = btn
            rl.addWidget(btn)
        rl.addStretch()
        return row

    def _build_log_strip(self):
        self.log_area = QScrollArea()
        self.log_area.setFixedHeight(34)
        self.log_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.log_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.log_area.setStyleSheet(f'''
            QScrollArea {{
                background: {BG2};
                border: none;
                border-top: 1px solid {BORDER};
                border-bottom-left-radius: 12px;
                border-bottom-right-radius: 12px;
            }}
        ''')
        self.log_inner = QFrame()
        self.log_inner.setStyleSheet('background: transparent; border: none;')
        self.log_layout = QHBoxLayout(self.log_inner)
        self.log_layout.setContentsMargins(10, 0, 10, 0)
        self.log_layout.setSpacing(6)
        self.log_layout.addStretch()
        self.log_area.setWidget(self.log_inner)
        self.log_area.setWidgetResizable(True)
        return self.log_area

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _section_label(self, text, color=None):
        lbl = QLabel(text)
        lbl.setStyleSheet(
            f'color: {color or MUTED}; font-size: 9px; letter-spacing: 3px; '
            f'font-family: "JetBrains Mono", monospace; background: transparent; border: none;'
        )
        return lbl

    def _sep(self):
        s = QLabel('|')
        s.setStyleSheet(f'color: {BORDER};')
        return s

    def _textarea_style(self, accent=None):
        ac = accent or TEAL
        return f'''
            QTextEdit {{
                background: {BG2};
                color: {TEXT};
                border: 1px solid {BORDER};
                border-radius: 8px;
                padding: 7px 10px;
                font-size: 13px;
                font-family: system-ui, -apple-system, sans-serif;
            }}
            QTextEdit:focus {{
                border-color: #3a3a3a;
            }}
        '''

    def _tag_btn_style(self, active):
        if active:
            return f'''
                QPushButton {{
                    background: rgba(250,204,21,0.12);
                    color: #facc15;
                    border: 1px solid #facc15;
                    border-radius: 999px;
                    padding: 0 12px; font-size: 11px; font-weight: 600;
                }}
            '''
        return f'''
            QPushButton {{
                background: transparent;
                color: {MUTED};
                border: 1px solid {BORDER};
                border-radius: 999px;
                padding: 0 12px; font-size: 11px;
            }}
            QPushButton:hover {{
                color: {TEXT};
                border-color: rgba(255,255,255,0.2);
            }}
        '''

    def _emo_style(self, selected, emo='Neutral'):
        color = EMO_COLOR.get(emo, TEAL)
        rgb   = _hex_to_rgb(color)
        if selected:
            return f'''
                QPushButton {{
                    background: rgba({rgb}, 0.15);
                    color: {color};
                    border: 1px solid {color};
                    border-radius: 999px;
                    padding: 0 10px; font-size: 11px;
                }}
            '''
        return f'''
            QPushButton {{
                background: rgba({rgb}, 0.05);
                color: rgba({rgb}, 0.7);
                border: 1px solid rgba({rgb}, 0.18);
                border-radius: 999px;
                padding: 0 10px; font-size: 11px;
            }}
            QPushButton:hover {{
                color: {color};
                border-color: rgba({rgb}, 0.4);
            }}
        '''

    # ── Helpers ── screen detection ───────────────────────────────────────────

    def _active_screen(self):
        """Return the available geometry of whichever screen the window is on.
        Uses top-left corner so a resize can't shift the detected screen."""
        screen = QApplication.screenAt(self.frameGeometry().topLeft())
        if screen is None:
            screen = QApplication.primaryScreen()
        return screen.availableGeometry()

    # ── State management ──────────────────────────────────────────────────────

    def _enter_pill(self):
        self.hud.hide()
        self.pill.show()
        self.setFixedSize(230, 36)
        if self._pill_pos is not None:
            # Return to wherever the user last had it
            scr = self._active_screen()
            x = max(scr.left(), min(self._pill_pos.x(), scr.right() - 230))
            y = max(scr.top(),  min(self._pill_pos.y(), scr.bottom() - 36))
            self.move(x, y)
        else:
            # First launch default: top-right of primary screen
            scr = self._screen
            self.move(scr.x() + int(scr.width() * 0.75) - 115, scr.top() + 16)

    def _enter_hud(self):
        pill_pos = self.pos()
        scr = self._active_screen()  # detect screen BEFORE any resize
        self.pill.hide()
        self._refresh_log()
        self.hud.show()
        self._fit_window()
        x = max(scr.left(), min(pill_pos.x(), scr.right() - 380))
        y = max(scr.top(),  min(pill_pos.y(), scr.bottom() - self.height()))
        self.move(x, y)
        QTimer.singleShot(50, lambda: self.textarea.setFocus())

    def _auto_resize(self, widget, min_h):
        doc_h = int(widget.document().size().height()) + 20
        widget.setFixedHeight(max(min_h, min(doc_h, 300)))
        if not self.is_minimised:
            self._fit_window()

    def _fit_window(self):
        if self.is_minimised:
            return
        self.setMinimumSize(0, 0)
        scr = self._active_screen()
        self.setMaximumSize(380, scr.height() - 48)
        # Sum known fixed heights rather than relying on sizeHint
        # header=40, body_margins=22, thought_lbl=16, emotion_lbl=16,
        # 3 emotion rows=72, lessons_lbl=16, submit_row=34, 8 gaps of 8px=64, log=34
        fixed = 40 + 22 + 16 + 16 + 72 + 16 + 34 + 64 + 34
        h = fixed + self.textarea.height() + self.lesson_box.height()
        self.setFixedSize(380, max(320, h))

    def toggle(self):
        if self.is_minimised:
            self.expand()
        else:
            self.collapse()

    def expand(self):
        self._pill_pos = self.pos()  # save pill position before anything moves
        self.is_minimised = False
        self._enter_hud()

    def collapse(self):
        self.is_minimised = True
        self.selected_emotions.clear()
        for emo, btn in self.emotion_btns.items():
            btn.setStyleSheet(self._emo_style(False, emo))
        self.morning_checkin = False
        self.morning_btn.setStyleSheet(self._tag_btn_style(False))
        self.textarea.clear()
        self.lesson_box.clear()
        self._enter_pill()

    # ── Actions ───────────────────────────────────────────────────────────────

    def _toggle_morning(self):
        self.morning_checkin = not self.morning_checkin
        self.morning_btn.setStyleSheet(self._tag_btn_style(self.morning_checkin))

    def _toggle_emotion(self, emo):
        btn = self.emotion_btns[emo]
        if emo in self.selected_emotions:
            self.selected_emotions.discard(emo)
            btn.setStyleSheet(self._emo_style(False, emo))
        else:
            self.selected_emotions.add(emo)
            btn.setStyleSheet(self._emo_style(True, emo))

    def submit_entry(self):
        text     = self.textarea.toPlainText().strip()
        lesson   = self.lesson_box.toPlainText().strip()
        emotions = [e.lower() for e in self.selected_emotions]
        tags     = ['morning-check-in'] if self.morning_checkin else []

        entry_id = None
        try:
            entry_id = log_entry(
                et_time=get_et_time_str(),
                session_phase=get_session_phase(),
                text=text,
                emotions=emotions,
                trading_day=get_trading_day(),
                lesson=lesson,
                tags=tags,
            )
        except Exception as e:
            print(f'[submit] error: {e}')

        triggered = self.selected_emotions & TRIGGER_EMOTIONS
        if triggered and entry_id:
            self._fire_coach(text, list(self.selected_emotions), entry_id)

        self.collapse()

    def _fire_coach(self, text, emotions, entry_id):
        self._coach_thread = CoachThread(
            text=text,
            emotions=emotions,
            session_phase=get_session_phase(),
            et_time=get_et_time_str(),
            entry_id=entry_id,
        )
        self._coach_thread.response_ready.connect(self._on_coach_response)
        self._coach_thread.start()

    def _on_coach_response(self, tier, message):
        self._overlay = CoachOverlay(tier, message)
        self._overlay.show()
        try:
            update_ai_response(self._coach_thread.entry_id, f'[{tier}] {message}')
        except Exception as e:
            print(f'[coach] save error: {e}')

    # ── Log strip ─────────────────────────────────────────────────────────────

    def _refresh_log(self):
        while self.log_layout.count() > 1:
            item = self.log_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        try:
            entries = get_today_entries(get_trading_day())
            for entry in entries[-12:]:
                emos = entry.get('emotions') or []
                t    = entry.get('et_time', '')
                txt  = ','.join(emos[:2]) if emos else ('✎' if entry.get('lesson_text') else '—')
                pill = QLabel(f'{t} · {txt}')
                pill.setStyleSheet(f'''
                    color: {MUTED};
                    background: rgba(255,255,255,0.03);
                    border: 1px solid {BORDER};
                    border-radius: 999px;
                    padding: 2px 8px;
                    font-size: 10px;
                    font-family: "JetBrains Mono", monospace;
                ''')
                self.log_layout.insertWidget(self.log_layout.count() - 1, pill)
        except Exception:
            pass

    # ── Clock & pulse ─────────────────────────────────────────────────────────

    def _tick_clock(self):
        t = get_et_time_str()
        self.pill_time.setText(t)
        self.hud_time.setText(t)

    def _pulse(self):
        self._pulse_on = not self._pulse_on
        if is_rth():
            c = GREEN if self._pulse_on else 'rgba(34,197,94,0.25)'
        else:
            c = '#333'
        s = f'color: {c}; font-size: 8px;'
        self.pill_dot.setStyleSheet(s)
        self.hud_dot.setStyleSheet(s)

    # ── Pill click vs drag ────────────────────────────────────────────────────

    def _pill_press(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._pill_drag_origin = e.globalPosition().toPoint()
            self._pill_drag_offset = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self._pill_dragging    = False

    def _pill_move(self, e):
        if e.buttons() == Qt.MouseButton.LeftButton and hasattr(self, '_pill_drag_origin'):
            if (e.globalPosition().toPoint() - self._pill_drag_origin).manhattanLength() > 6:
                self._pill_dragging = True
            if self._pill_dragging:
                self.move(e.globalPosition().toPoint() - self._pill_drag_offset)

    def _pill_release(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            if not getattr(self, '_pill_dragging', False):
                self.expand()
            self._pill_dragging = False

    # ── Right-click quit ──────────────────────────────────────────────────────

    def contextMenuEvent(self, event):
        from PyQt6.QtWidgets import QMenu
        menu = QMenu(self)
        menu.setStyleSheet(f'''
            QMenu {{ background: {BG}; color: {TEXT}; border: 1px solid {BORDER}; padding: 4px; }}
            QMenu::item {{ padding: 6px 16px; font-size: 12px; }}
            QMenu::item:selected {{ background: {BG2}; }}
        ''')
        quit_act = menu.addAction('Quit Journal HUD')
        if menu.exec(event.globalPos()) == quit_act:
            self._hotkey.terminate()
            QApplication.quit()
