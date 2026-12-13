"""widgets.py - custom widgets and dialogs shared by the screens."""
import calendar
from datetime import date

from PyQt6.QtCore import QPoint, QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPainterPath
from PyQt6.QtWidgets import (
    QDialog, QFrame, QGraphicsDropShadowEffect, QGridLayout, QHBoxLayout, QLabel,
    QPushButton, QVBoxLayout, QWidget)

import icons
import theme


# ---------- small helpers ----------
def button(text, slot, kind=""):
    """kind: "" = filled mint, or an objectName from theme.py such as "outline"."""
    b = QPushButton(text)
    b.setAutoDefault(False)
    if kind:
        b.setObjectName(kind)
    b.clicked.connect(lambda _=False: slot())
    return b


def label(text, name="", wrap=False):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    if name:
        widget.setObjectName(name)
    if wrap:
        widget.setWordWrap(True)
    return widget


def rule(dashed=False):
    line = QFrame()
    line.setObjectName("dashline" if dashed else "rule")
    line.setFixedHeight(2 if dashed else 1)
    return line


def clock_text(seconds):
    return f"{seconds // 3600:02d}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"


def short_time(moment):
    return moment.strftime("%I:%M %p").lstrip("0")


def initials(name):
    parts = name.split()
    return "".join(p[0] for p in parts[:2]).upper() or "?"


# ---------- stepper:  [-]  value  [+] ----------
class Stepper(QFrame):
    valueChanged = pyqtSignal(int)

    def __init__(self, low, high, step=1, value=None, fmt=str, compact=False):
        super().__init__()
        self.setObjectName("stepper")
        self.low, self.high, self.step, self.fmt = low, high, step, fmt
        self._value = low if value is None else value
        row = QHBoxLayout(self)
        row.setContentsMargins(6, 0, 6, 0)
        self.minus, self.plus = QPushButton("-"), QPushButton("+")
        for b in (self.minus, self.plus):
            b.setObjectName("stepbtn")
            b.setAutoDefault(False)
            b.setFixedSize(34 if compact else 38, 34 if compact else 38)
        self.text = QLabel()
        self.text.setObjectName("stepval")
        self.text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row.addWidget(self.minus)
        row.addWidget(self.text, 1)
        row.addWidget(self.plus)
        self.setFixedHeight(44 if compact else 52)
        self.minus.clicked.connect(lambda _=False: self.setValue(self._value - self.step))
        self.plus.clicked.connect(lambda _=False: self.setValue(self._value + self.step))
        self.setValue(self._value)

    def value(self):
        return self._value

    def setValue(self, value):
        value = max(self.low, min(self.high, value))
        changed = value != self._value
        self._value = value
        self.text.setText(self.fmt(value))
        self.minus.setEnabled(value > self.low)
        self.plus.setEnabled(value < self.high)
        if changed:
            self.valueChanged.emit(value)


# ---------- month calendar ----------
class CalendarPicker(QWidget):
    dateSelected = pyqtSignal(object)

    def __init__(self):
        super().__init__()
        self.setFixedWidth(308)
        today = date.today()
        self.selected, self.month = today, today.replace(day=1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        head = QHBoxLayout()
        self.prev, self.next = QPushButton("<"), QPushButton(">")
        for b in (self.prev, self.next):
            b.setObjectName("daybtn")
            b.setAutoDefault(False)
            b.setFixedSize(36, 36)
        self.title = QLabel()
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title.setStyleSheet("font-weight: bold; font-size: 15px;")
        head.addWidget(self.prev)
        head.addWidget(self.title, 1)
        head.addWidget(self.next)
        layout.addLayout(head)
        grid = QGridLayout()
        grid.setSpacing(4)
        for c, letter in enumerate("SMTWTFS"):
            day = QLabel(letter)
            day.setAlignment(Qt.AlignmentFlag.AlignCenter)
            day.setStyleSheet(f"color: {theme.MUTED}; font-size: 11px; font-weight: bold;")
            grid.addWidget(day, 0, c)
        self.cells = [[QPushButton() for _ in range(7)] for _ in range(6)]
        self.dates = [[None] * 7 for _ in range(6)]
        for r in range(6):
            for c in range(7):
                b = self.cells[r][c]
                b.setAutoDefault(False)
                b.setFixedHeight(34)
                b.clicked.connect(lambda _=False, rr=r, cc=c: self.pick(rr, cc))
                grid.addWidget(b, r + 1, c)
        layout.addLayout(grid)
        self.prev.clicked.connect(lambda _=False: self.shift(-1))
        self.next.clicked.connect(lambda _=False: self.shift(1))
        self.render()

    def shift(self, months):
        year, month = self.month.year, self.month.month + months
        year, month = year + (month - 1) // 12, (month - 1) % 12 + 1
        self.month = date(year, month, 1)
        self.render()

    def setDate(self, value):
        self.selected, self.month = value, value.replace(day=1)
        self.render()

    def pick(self, r, c):
        chosen = self.dates[r][c]
        if chosen:
            self.setDate(chosen)
            self.dateSelected.emit(chosen)

    def render(self):
        today = date.today()
        self.title.setText(f"{calendar.month_name[self.month.month]} {self.month.year}")
        self.prev.setEnabled(self.month > today.replace(day=1))
        weeks = calendar.Calendar(firstweekday=6).monthdatescalendar(
            self.month.year, self.month.month)
        base = ("QPushButton {background: transparent; border-radius: 12px; padding: 0;"
                " font-weight: 600; color: %s; %s}")
        for r in range(6):
            for c in range(7):
                b = self.cells[r][c]
                day = weeks[r][c] if r < len(weeks) else None
                if day is None or day.month != self.month.month:
                    self.dates[r][c] = None
                    b.setText("")
                    b.setEnabled(False)
                    b.setStyleSheet(base % ("transparent", ""))
                    continue
                self.dates[r][c] = day
                b.setText(str(day.day))
                if day == self.selected:
                    b.setEnabled(True)
                    b.setStyleSheet(f"QPushButton {{background: {theme.MINT}; color: {theme.INK};"
                                    " border-radius: 12px; padding: 0; font-weight: bold;}")
                elif day < today:
                    b.setEnabled(False)
                    b.setStyleSheet(base % ("#587E85", ""))
                else:
                    b.setEnabled(True)
                    ring = f"border: 1.5px solid {theme.MINT};" if day == today else "border: none;"
                    b.setStyleSheet(base % (theme.TEXT, ring))


# ---------- paper receipt with a zigzag bottom edge ----------
class ReceiptPaper(QWidget):
    TOOTH = 14

    def __init__(self):
        super().__init__()
        self.setObjectName("receipt")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(26, 24, 26, 24 + self.TOOTH)
        self.body.setSpacing(2)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h, t, r = self.width(), self.height(), self.TOOTH, 26
        path = QPainterPath()
        path.moveTo(0, r)
        path.arcTo(QRectF(0, 0, 2 * r, 2 * r), 180, -90)
        path.lineTo(w - r, 0)
        path.arcTo(QRectF(w - 2 * r, 0, 2 * r, 2 * r), 90, -90)
        path.lineTo(w, h - t)
        x = float(w)
        while x > 0:
            path.lineTo(max(x - t / 2, 0), h)
            path.lineTo(max(x - t, 0), h - t)
            x -= t
        path.closeSubpath()
        painter.fillPath(path, QColor(theme.PAPER))


# ---------- dialogs that match the Design canvas ----------
ICONS = {  # name -> (svg icon, icon color, circle background)
    "ok": ("check", theme.MINT, theme.MINT_BG),
    "warn": ("warn", theme.AMBER, theme.AMBER_BG),
    "bad": ("x", theme.RED, theme.RED_BG),
    "start": ("clock", theme.AMBER, theme.AMBER_BG),
    "extend": ("clock", theme.AZURE, theme.AZURE_BG),
    "list": ("list", theme.MINT, theme.MINT_BG),
    "bag": ("bag", theme.MINT, theme.MINT_BG),
    "up": ("warn", "#FFFFFF", theme.WHITE_BG),
    "paperok": ("check", theme.MINT, theme.INK),
    "paperplay": ("play", theme.MINT, theme.INK),
}


class Dlg(QDialog):
    """Rounded, frameless dialog. tone: dark, due, crimson or paper."""

    def __init__(self, parent, tone="dark", width=420):
        super().__init__(parent)
        self.setObjectName("dlgroot")
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 24, 24, 30)
        self.box = QFrame()
        self.box.setObjectName("dlg_" + tone)
        self.box.setFixedWidth(width)
        shadow = QGraphicsDropShadowEffect(self.box)
        shadow.setBlurRadius(44)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(0, 0, 0, 150))
        self.box.setGraphicsEffect(shadow)
        outer.addWidget(self.box)
        self.body = QVBoxLayout(self.box)
        self.body.setContentsMargins(28, 28, 28, 28)
        self.body.setSpacing(14)

    def header(self, preset, title, text=None):
        name, color, bg = ICONS[preset]
        circle = QLabel()
        circle.setFixedSize(52, 52)
        circle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        circle.setPixmap(icons.pixmap(name, color, 26))
        circle.setStyleSheet(f"background: {bg}; border: 1px solid {bg}; border-radius: 26px;")
        self.body.addWidget(circle, 0, Qt.AlignmentFlag.AlignLeft)
        self.body.addWidget(label(title, "dlgtitle", wrap=True))
        if text:
            self.body.addWidget(label(text, "dlgtext", wrap=True))


class Prompt(Dlg):
    """A message with buttons. run() returns the value of the button that was clicked."""

    def __init__(self, parent, title, text, buttons, tone="dark", preset="ok",
                 stack=False, note=None, width=420):
        super().__init__(parent, tone, width)
        self.choice = None
        self.header(preset, title, text)
        if note:
            self.body.addWidget(label(note, "dlgnote", wrap=True))
        row = QVBoxLayout() if stack else QHBoxLayout()
        row.setSpacing(10)
        for text_, kind, value in buttons:
            b = QPushButton(text_)
            b.setAutoDefault(False)
            if kind:
                b.setObjectName(kind)
            b.clicked.connect(lambda _=False, v=value: self.finish(v))
            row.addWidget(b)
        self.body.addLayout(row)

    def finish(self, value):
        self.choice = value
        self.accept()

    def run(self):
        self.exec()
        return self.choice


TONE_BUTTONS = {  # tone -> (confirm button style, cancel button style)
    "paper": ("inkbtn", "darkout"), "dark": ("primbtn", "outline"),
    "crimson": ("whitebtn", "wline"), "due": ("primbtn", "outline")}


def ask(parent, title, text, ok, cancel="Back", tone="paper", preset="paperok",
        ok_kind=None, stack=True, note=None):
    """Confirmation. Return True if the person chose `ok`."""
    ok_style, cancel_style = TONE_BUTTONS[tone]
    prompt = Prompt(parent, title, text,
                    [(ok, ok_kind or ok_style, True), (cancel, cancel_style, False)],
                    tone, preset, stack, note)
    return bool(prompt.run())


def notify(parent, title, text, preset="warn", button_text="OK"):
    Prompt(parent, title, text, [(button_text, "primbtn", True)], "dark", preset).run()


class AddonsPopover(QWidget):
    """Small paper list of a reservation's add-ons, shown under a button."""

    def __init__(self, parent, code, lines, total):
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 10, 16, 22)
        box = QFrame()
        box.setObjectName("pop")
        box.setFixedWidth(310)
        shadow = QGraphicsDropShadowEffect(box)
        shadow.setBlurRadius(36)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 140))
        box.setGraphicsEffect(shadow)
        outer.addWidget(box)
        col = QVBoxLayout(box)
        col.setContentsMargins(20, 18, 20, 18)
        col.setSpacing(6)
        caption = label(f"{code} - ADD-ONS", "caption")
        caption.setStyleSheet(f"color: {theme.PAPER_MUTED};")
        col.addWidget(caption)
        for text, price in lines:
            row = QHBoxLayout()
            row.addWidget(label(text))
            row.addWidget(label(price), 0, Qt.AlignmentFlag.AlignRight)
            col.addLayout(row)
        col.addWidget(rule(dashed=True))
        row = QHBoxLayout()
        bold = label("Add-ons total")
        bold.setStyleSheet("font-weight: bold;")
        amount = label(total)
        amount.setStyleSheet("font-weight: bold;")
        row.addWidget(bold)
        row.addWidget(amount, 0, Qt.AlignmentFlag.AlignRight)
        col.addLayout(row)

    def show_under(self, widget):
        self.move(widget.mapToGlobal(QPoint(-12, widget.height() - 6)))
        self.show()
