"""gui.py - PyQt6 screens. Layout and wording follow the MeloSing Design canvas."""
import sqlite3
from datetime import date, datetime, time, timedelta
from html import escape
from pathlib import Path

from PyQt6.QtCore import QSize, Qt, QTimer, QUrl
from PyQt6.QtGui import QColor, QDesktopServices, QPageSize, QPdfWriter, QTextDocument
from PyQt6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QFrame, QGraphicsOpacityEffect, QGridLayout, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QMainWindow, QMenu, QPushButton, QScrollArea,
    QStackedWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

import billing
import icons
import theme
from models import PartyRoom
from widgets import (
    AddonsPopover, CalendarPicker, Dlg, Prompt, ReceiptPaper, Stepper, ask, button,
    clock_text, initials, label, notify, rule, short_time)

RECEIPT_DIR = Path(__file__).resolve().parent / "receipts"
SORTS = ["Earliest first", "Latest first", "By status"]
STATUSES = ["All", "Reserved", "Active", "Completed", "Cancelled"]
Align = Qt.AlignmentFlag


def guard(parent, action):
    """Run an action and show any expected error. Return True on success."""
    try:
        action()
        return True
    except (ValueError, OSError, sqlite3.Error) as error:
        notify(parent, "Something went wrong", str(error))
        return False


def load_menu(service):
    with service.db.connect() as conn:
        return [dict(row) for row in conn.execute("SELECT * FROM menu_items ORDER BY id")]


def save_pdf(service, reservation_id):
    RECEIPT_DIR.mkdir(exist_ok=True)
    code = service.get(reservation_id).code
    path = RECEIPT_DIR / f"{code}_{datetime.now():%Y%m%d_%H%M%S}.pdf"
    writer = QPdfWriter(str(path))
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A5))
    document = QTextDocument()
    text = escape(billing.build_receipt(service, reservation_id))
    document.setHtml(f"<pre style='font-family:Courier New; font-size:10pt'>{text}</pre>")
    document.print(writer)
    del writer  # closes the file
    if not path.exists() or path.stat().st_size == 0:
        raise OSError("The receipt PDF could not be created")
    billing.set_receipt_path(service, reservation_id, str(path))
    return path


def parse_time(text):
    text = text.strip().upper().replace(".", "")
    for fmt in ("%I:%M %p", "%I:%M%p", "%I %p", "%I%p", "%H:%M"):
        try:
            return datetime.strptime(text, fmt).time()
        except ValueError:
            continue
    return None


def length_text(minutes):
    hours, rest = divmod(minutes, 60)
    return f"{hours} hr" + (f" {rest} min" if rest else "")


class StatChip(QFrame):
    """Rounded status chip with a colored dot (dashboard header)."""

    def __init__(self, color):
        super().__init__()
        self.setObjectName("statchip")
        self.setFixedHeight(44)
        row = QHBoxLayout(self)
        row.setContentsMargins(16, 0, 18, 0)
        row.setSpacing(8)
        dot = QLabel()
        dot.setFixedSize(9, 9)
        dot.setStyleSheet(f"background: {color}; border: 1px solid {color}; border-radius: 4px;")
        self.text = QLabel()
        self.text.setStyleSheet("font-weight: bold;")
        row.addWidget(dot)
        row.addWidget(self.text)

    def setText(self, text):
        self.text.setText(text)


class RatioTable(QTableWidget):
    """Add-ons and status keep a fixed width; the other columns share the rest."""
    FIXED = {5: 150, 6: 200}  # add-ons, status
    RATIOS = {0: 8, 1: 18, 2: 14, 3: 24, 4: 10, 7: 14}

    def resizeEvent(self, event):
        super().resizeEvent(event)
        rest = self.viewport().width() - sum(self.FIXED.values())
        total = sum(self.RATIOS.values())
        for column, width in self.FIXED.items():
            self.setColumnWidth(column, width)
        for column, part in self.RATIOS.items():
            self.setColumnWidth(column, int(rest * part / total))


# ---------- dialogs ----------
class ItemPicker(Dlg):
    """Pick menu items and quantities. chosen() gives {item_id: qty}."""

    def __init__(self, parent, menu, initial=None):
        super().__init__(parent, "dark", 540)
        initial = initial or {}
        self.header("bag", "Add-ons")
        body = QWidget()
        body.setObjectName("scroll")
        grid = QGridLayout(body)
        grid.setVerticalSpacing(8)
        self.steppers, self.prices, category, row = {}, {}, None, 0
        for item in menu:
            if item["category"] != category:
                category = item["category"]
                grid.addWidget(label(category.upper(), "caption"), row, 0, 1, 3)
                row += 1
            stepper = Stepper(0, 99, 1, initial.get(item["id"], 0), compact=True)
            stepper.setFixedWidth(150)
            stepper.valueChanged.connect(lambda _v: self.update_total())
            grid.addWidget(label(item["name"]), row, 0)
            price = label(f"PHP {item['price']:.2f}", "muted")
            grid.addWidget(price, row, 1)
            grid.addWidget(stepper, row, 2)
            grid.setColumnStretch(0, 1)
            self.steppers[item["id"]] = stepper
            self.prices[item["id"]] = item["price"]
            row += 1
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFixedHeight(360)
        scroll.setWidget(body)
        self.body.addWidget(scroll)
        self.total = label("", "ok")
        self.body.addWidget(self.total)
        buttons = QHBoxLayout()
        buttons.addWidget(button("Back", self.reject, "outline"))
        buttons.addWidget(button("Confirm", self.confirm, "primbtn"))
        self.body.addLayout(buttons)
        self.update_total()

    def chosen(self):
        return {i: s.value() for i, s in self.steppers.items() if s.value()}

    def update_total(self):
        total = sum(self.prices[i] * q for i, q in self.chosen().items())
        self.total.setText(f"Add-ons total: PHP {total:,.2f}")

    def confirm(self):
        self.accept()


class AddOnDialog(ItemPicker):
    """Save the chosen items on an existing reservation."""

    def __init__(self, parent, service, reservation_id):
        super().__init__(parent, load_menu(service))
        self.service, self.reservation_id = service, reservation_id

    def confirm(self):
        chosen = self.chosen()
        if guard(self, lambda: self.service.add_addons(self.reservation_id, chosen)):
            self.accept()


class ExtendDialog(Dlg):
    def __init__(self, parent, service, reservation_id):
        super().__init__(parent, "dark", 420)
        self.service, self.reservation_id = service, reservation_id
        self.r = service.get(reservation_id)
        self.header("extend", "Extend time")
        row = QHBoxLayout()
        self.group = QButtonGroup(self)
        self.minutes = 30
        for text, minutes in (("30 min", 30), ("1 hour", 60)):
            b = button(text, lambda m=minutes: self.choose(m), "chipbtn")
            b.setCheckable(True)
            b.setChecked(minutes == 30)
            self.group.addButton(b)
            row.addWidget(b)
        row.addStretch()
        self.body.addLayout(row)
        self.info = label("", "dlgtext", wrap=True)
        self.body.addWidget(self.info)
        buttons = QHBoxLayout()
        buttons.addWidget(button("Extend", self.confirm, "primbtn"))
        buttons.addWidget(button("Back", self.reject, "outline"))
        self.body.addLayout(buttons)
        self.choose(30)

    def choose(self, minutes):
        self.minutes = minutes
        new_end = self.r.end_time + timedelta(minutes=minutes)
        self.info.setText(f"{self.r.room_name} will now end at {short_time(new_end)}. "
                          "This is checked against the next booking.")

    def confirm(self):
        if guard(self, lambda: self.service.extend(self.reservation_id, self.minutes)):
            self.accept()


def choose_reservation(parent, title, choices):
    """Dialog with one button per reservation. Return the chosen id, or None."""
    dialog = Dlg(parent, "dark", 480)
    dialog.header("list", title)
    dialog.picked = None

    def pick(value):
        dialog.picked = value
        dialog.accept()

    for text, value in choices.items():
        dialog.body.addWidget(button(text, lambda v=value: pick(v), "pickbtn"))
    dialog.body.addWidget(button("Back", dialog.reject, "outline"))
    dialog.exec()
    return dialog.picked


# ---------- main window ----------
class MainWindow(QMainWindow):
    COLUMNS = ["ID", "Customer", "Room", "Date and time", "Guests", "Add-ons", "Status", "Total"]

    def __init__(self, service):
        super().__init__()
        self.service = service
        self.editing = None
        self.alerted = set()
        self.reminded = {}
        self.alerting = False
        self.signature = None
        self.timers = {}
        self.filter_status = "All"
        self.sort_by = SORTS[0]
        self.start_now = False
        self.loading = False
        self.dirty = False
        self.chosen_addons = {}
        self.popover = None
        self.bill_r = None
        self.menu = {m["id"]: m for m in load_menu(service)}
        with service.db.connect() as conn:
            self.room_names = [r[0] for r in conn.execute(
                "SELECT name FROM rooms ORDER BY hourly_rate")]
        self.rooms = {n: service.get_room(n) for n in self.room_names}
        self.setWindowTitle("MeloSing")
        self.resize(1600, 900)
        self.setMinimumSize(1400, 800)

        root = QWidget()
        root.setObjectName("page")
        row = QHBoxLayout(root)
        row.setContentsMargins(16, 16, 16, 16)
        row.setSpacing(16)
        row.addWidget(self.build_sidebar())
        self.pages = QStackedWidget()
        for page in (self.build_dashboard(), self.build_form(), self.build_list(),
                     self.build_billing()):
            self.pages.addWidget(page)
        row.addWidget(self.pages, 1)
        self.setCentralWidget(root)
        self.show_page(0)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1000)

    # ---------- building blocks ----------
    def page(self):
        widget = QWidget()
        widget.setObjectName("page")
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(8, 0, 8, 0)
        layout.setSpacing(18)
        return widget, layout

    def title_block(self, caption, title_widgets):
        box = QVBoxLayout()
        box.setSpacing(0)
        box.addWidget(label(caption, "caption"))
        row = QHBoxLayout()
        for widget in title_widgets:
            row.addWidget(widget, 0, Align.AlignBottom)
        row.addStretch()
        box.addLayout(row)
        return box

    def build_sidebar(self):
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(250)
        menu = QVBoxLayout(side)
        menu.setContentsMargins(16, 24, 16, 16)
        menu.setSpacing(6)
        menu.addWidget(label("MeloSing", "brand"))
        menu.addWidget(label("FRONT DESK", "caption"))
        menu.addSpacing(18)
        self.nav = []
        for name, text, slot in (("grid", "Dashboard", lambda: self.show_page(0)),
                                 ("plus", "New reservation", self.new_form),
                                 ("list", "Reservations", lambda: self.show_page(2)),
                                 ("bag", "Add-ons", self.pick_addons),
                                 ("receipt", "Billing", self.pick_billing)):
            b = button(text, slot, "nav")
            b.setCheckable(True)
            b.setIcon(icons.icon(name, theme.TEXT, theme.INK))
            b.setIconSize(QSize(20, 20))
            menu.addWidget(b)
            self.nav.append(b)
        menu.addStretch()
        box = QFrame()
        box.setObjectName("clockbox")
        inner = QVBoxLayout(box)
        inner.setContentsMargins(18, 16, 18, 16)
        inner.setSpacing(2)
        self.date_label = label("", "caption")
        self.clock_label = label("", "clock")
        inner.addWidget(self.date_label)
        inner.addWidget(self.clock_label)
        inner.addSpacing(8)
        staff = QHBoxLayout()
        staff.setSpacing(12)
        avatar = label("FD", "avatar")
        avatar.setFixedSize(40, 40)
        avatar.setStyleSheet(f"background: {theme.SURFACE3}; border: 1px solid {theme.LINE_HI};"
                             " border-radius: 20px; font-weight: bold;")
        avatar.setAlignment(Align.AlignCenter)
        staff.addWidget(avatar)
        staff.addWidget(label("Front desk staff"), 1)
        inner.addLayout(staff)
        menu.addWidget(box)
        return side

    # ---------- dashboard ----------
    def build_dashboard(self):
        widget, layout = self.page()
        head = QHBoxLayout()
        self.dash_caption = label("", "caption")
        titles = QVBoxLayout()
        titles.setSpacing(0)
        titles.addWidget(self.dash_caption)
        welcome = QLabel(
            f"<span style=\"font-family:'Instrument Serif'; font-size:54px; color:{theme.TEXT};\">"
            "Welcome to </span>"
            f"<span style=\"font-family:'Pinyon Script'; font-size:68px; color:{theme.MINT};\">"
            "MeloSing</span>")
        welcome.setTextFormat(Qt.TextFormat.RichText)
        titles.addWidget(welcome)
        head.addLayout(titles, 1)
        self.chips = {}
        for key, color in (("active", theme.MINT), ("due", theme.AMBER), ("up", theme.RED)):
            self.chips[key] = StatChip(color)
            head.addWidget(self.chips[key], 0, Align.AlignBottom)
        head.addSpacing(8)
        head.addWidget(button("+  New reservation", self.new_form, "big"), 0, Align.AlignBottom)
        layout.addLayout(head)

        body = QHBoxLayout()
        body.setSpacing(18)
        self.grid = QGridLayout()
        self.grid.setSpacing(18)
        body.addLayout(self.grid, 1)
        rail = QVBoxLayout()
        rail.setContentsMargins(0, 0, 0, 0)
        rail.setSpacing(18)
        upnext = QFrame()
        upnext.setObjectName("railcard")
        up_layout = QVBoxLayout(upnext)
        up_layout.setContentsMargins(24, 22, 24, 22)
        up_layout.addWidget(label("UP NEXT", "caption"))
        self.rail_rows = QVBoxLayout()
        self.rail_rows.setSpacing(0)
        up_layout.addLayout(self.rail_rows)
        up_layout.addStretch()
        rail.addWidget(upnext, 1)
        paper = QFrame()
        paper.setObjectName("paperlite")
        paper_layout = QVBoxLayout(paper)
        paper_layout.setContentsMargins(24, 22, 24, 22)
        caption = label("COLLECTED TODAY", "caption")
        caption.setStyleSheet(f"color: {theme.PAPER_MUTED};")
        self.collected = label("PHP 0", "amount")
        self.collected.setStyleSheet("font-size: 40px;")
        self.collected_sub = label("")
        paper_layout.addWidget(caption)
        paper_layout.addWidget(self.collected)
        paper_layout.addWidget(self.collected_sub)
        rail.addWidget(paper)
        rail_box = QWidget()
        rail_box.setFixedWidth(320)
        rail_box.setLayout(rail)
        body.addWidget(rail_box)
        layout.addLayout(body, 1)
        return widget

    def room_states(self):
        now = datetime.now()
        bookings = self.service.list()
        for name in self.room_names:
            mine = [r for r in bookings if r.room_name == name]
            active = next((r for r in mine if r.status == "Active"), None)
            if active:
                yield name, ("ACTIVE" if active.seconds_left(now) else "TIME'S UP"), active
                continue
            nxt = next((r for r in mine if r.status == "Reserved" and r.end_time > now), None)
            if nxt and nxt.start_time <= now:
                state = "START DUE"
            elif nxt and nxt.start_time - now <= timedelta(minutes=60):
                state = "RESERVED"
            else:
                state = "AVAILABLE"
            yield name, state, nxt

    def addon_count(self, r):
        return sum(a["qty"] for a in self.service.get_addons(r.id)) if r else 0

    def draw_dashboard(self):
        now = datetime.now()
        states = list(self.room_states())
        self.date_label.setText(now.strftime("%a, %b %d").upper())
        self.clock_label.setText(short_time(now))
        self.dash_caption.setText(now.strftime("%A, %b %d").upper() + "  -  LIVE ROOMS")
        counts = {"ACTIVE": 0, "START DUE": 0, "TIME'S UP": 0}
        for _, state, _r in states:
            if state in counts:
                counts[state] += 1
        self.chips["active"].setText(f"{counts['ACTIVE']} Active")
        self.chips["due"].setText(f"{counts['START DUE']} Start due")
        self.chips["up"].setText(f"{counts['TIME' + chr(39) + 'S UP']} Time's up")
        signature = [(n, s, r and (r.id, r.total_minutes, r.start_time, self.addon_count(r)))
                     for n, s, r in states]
        if signature != self.signature:
            self.signature = signature
            self.timers = {}
            while self.grid.count():
                old = self.grid.takeAt(0).widget()
                old.hide()
                old.deleteLater()
            for i, (name, state, r) in enumerate(states):
                self.grid.addWidget(self.card(name, state, r), i // 2, i % 2)
            for i in range(2):
                self.grid.setRowStretch(i, 1)
                self.grid.setColumnStretch(i, 1)
            self.refresh_rail()
        for name, state, r in states:
            if name in self.timers:
                big, kind = self.timers[name]
                if kind == "left":
                    big.setText(clock_text(r.seconds_left(now)))
                else:
                    over = int((now - r.end_time).total_seconds())
                    big.setText(f"+{over // 60:02d}:{over % 60:02d}" if over < 3600
                                else "+" + clock_text(over))

    def refresh_rail(self):
        while self.rail_rows.count():
            item = self.rail_rows.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
            elif item.layout():
                self.clear_layout(item.layout())
        now = datetime.now()
        upcoming = [r for r in self.service.list("Reserved") if r.end_time > now][:4]
        if not upcoming:
            self.rail_rows.addWidget(label("No upcoming bookings", "muted"))
        for i, r in enumerate(upcoming):
            if i:
                self.rail_rows.addWidget(rule())
            row = QHBoxLayout()
            row.setContentsMargins(0, 12, 0, 12)
            when = label(short_time(r.start_time))
            when.setFixedWidth(78)
            when.setStyleSheet("font-size: 16px; font-weight: bold;")
            who = QVBoxLayout()
            who.setSpacing(0)
            who.addWidget(label(f"{r.code} - {r.customer}"))
            who.addWidget(label(f"{r.room_name} - {r.pax} guests", "muted"))
            due = r.start_time <= now
            row.addWidget(when)
            row.addLayout(who, 1)
            if due:
                row.addWidget(self.pill("START DUE", theme.AMBER_BG, theme.AMBER))
            holder = QWidget()
            holder.setLayout(row)
            self.rail_rows.addWidget(holder)
        total, count = billing.collected_today(self.service)
        open_bills = len(self.service.list("Active"))
        self.collected.setText(f"PHP {total:,.0f}")
        self.collected_sub.setText(f"{count} receipt(s) - {open_bills} bill(s) open")

    def clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    @staticmethod
    def pill(text, bg, fg):
        pill = QLabel(text)
        pill.setFixedHeight(28)
        pill.setStyleSheet(
            f"background: {bg}; color: {fg}; border: 1px solid {bg}; border-radius: 14px;"
            " padding: 0 12px; font-size: 11px; font-weight: bold; letter-spacing: 1px;")
        return pill

    def card(self, name, state, r):
        now = datetime.now()
        look = theme.CARDS[state]
        room = self.rooms[name]
        frame = QFrame()
        frame.setObjectName("card")
        frame.setStyleSheet(
            f"QFrame#card {{ background: {look['bg']}; border: {look['border']}; border-radius: 30px; }}"
            f"QLabel {{ color: {look['fg']}; background: transparent; }}"
            f"QLabel#room {{ font-family: {theme.SERIF}; font-size: 40px; }}"
            f"QLabel#sub {{ font-size: 13px; }}"
            f"QLabel#big {{ font-size: 46px; font-weight: bold; }}"
            f"QLabel#bigsm {{ font-size: 32px; font-weight: bold; }}"
            f"QLabel#side {{ font-size: 13px; font-weight: bold; }}"
            f"QLabel#avatar {{ background: {look['avatar']}; border: 1px solid {look['avatar']};"
            f" border-radius: 20px; font-weight: bold; font-size: 13px; }}"
            f"QPushButton#primary {{ background: {look['pri_bg']}; color: {look['pri_fg']};"
            f" border: none; border-radius: 12px; padding: 0 18px; min-height: 40px; }}"
            f"QPushButton#cardout {{ background: transparent; color: {look['fg']};"
            f" border: 1px solid {look['out']}; border-radius: 12px; padding: 0 16px;"
            f" min-height: 37px; }}")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSpacing(8)

        kind = "Party room" if isinstance(room, PartyRoom) else "Standard"
        top = QHBoxLayout()
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(label(f"{kind} · {room.min_pax}-{room.max_pax} guests · "
                              f"PHP {room.rate:g}/hr", "sub"))
        names.addWidget(label(name, "room"))
        top.addLayout(names, 1)
        pill = QLabel(f"●  {state}")
        pill.setFixedHeight(28)
        pill.setStyleSheet(
            f"background: {look['pill_bg']}; color: {look['pill_fg']};"
            f" border: 1px solid {look['pill_bg']}; border-radius: 14px; padding: 0 12px;"
            " font-size: 11px; font-weight: bold; letter-spacing: 1px;")
        top.addWidget(pill, 0, Align.AlignTop)
        layout.addLayout(top)
        layout.addStretch()

        primary, secondary, mid_side, who = [], [], None, None
        if state in ("ACTIVE", "TIME'S UP"):
            big = label("", "big")
            self.timers[name] = (big, "left" if state == "ACTIVE" else "over")
            mid_side = ("left\nends " + short_time(r.end_time)) if state == "ACTIVE" \
                else ("over\nended " + short_time(r.end_time))
            primary = [("Bill" if state == "ACTIVE" else "Bill and close", self.bill)]
            secondary = [("Add-ons", self.addons), ("Extend", self.extend)]
            if state == "TIME'S UP":
                primary, secondary = primary, [("Extend", self.extend)]
        elif state in ("START DUE", "RESERVED"):
            big = label(f"{short_time(r.start_time)} - {short_time(r.end_time)}", "bigsm")
            if state == "RESERVED":
                minutes = max(int((r.start_time - now).total_seconds() // 60), 0)
                mid_side = f"starts in\n{minutes} min"
                primary = []
                secondary = [("Add-ons", self.addons), ("Start early", self.start)]
            else:
                primary = [("Start now", self.start)]
                secondary = [("Later", self.snooze)]
        elif r:
            big = QWidget()
            nxt = QVBoxLayout(big)
            nxt.setContentsMargins(0, 0, 0, 0)
            nxt.setSpacing(2)
            nxt.addWidget(label("NEXT BOOKING", "caption"))
            nxt.addWidget(label(short_time(r.start_time), "bigsm"))
            mid_side = r.start_time.strftime("%b %d")
        else:
            big = label("Free", "big")
        if r:
            guests = f"{r.pax} guests"
            extra = f" · {self.addon_count(r)} add-ons" if state in ("ACTIVE", "TIME'S UP") \
                else f" · booked {r.total_minutes / 60:g} hr"
            who = (r.customer, f"{r.code} · {guests}{extra}")
        mid = QHBoxLayout()
        mid.addWidget(big, 1)
        if mid_side:
            side = label(mid_side, "side")
            side.setAlignment(Align.AlignRight | Align.AlignVCenter)
            mid.addWidget(side)
        layout.addLayout(mid)
        if who:
            row = QHBoxLayout()
            avatar = label(initials(who[0]), "avatar")
            avatar.setFixedSize(40, 40)
            avatar.setAlignment(Align.AlignCenter)
            row.addWidget(avatar)
            text = QVBoxLayout()
            text.setSpacing(0)
            bold = label(who[0])
            bold.setStyleSheet("font-weight: bold; font-size: 15px;")
            text.addWidget(bold)
            text.addWidget(label(who[1], "sub"))
            row.addLayout(text, 1)
            layout.addLayout(row)
        else:
            layout.addWidget(label("No upcoming booking", "sub"))
        layout.addStretch()

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        for text, slot in primary:
            buttons.addWidget(button(text, lambda s=slot, i=r.id: s(i), "primary"))
        for text, slot in secondary:
            buttons.addWidget(button(text, lambda s=slot, i=r.id: s(i), "cardout"))
        if state == "AVAILABLE":
            buttons.addWidget(button("Walk-in", lambda n=name: self.new_form(n, True), "primary"))
            buttons.addWidget(button("Reserve", lambda n=name: self.new_form(n), "cardout"))
        elif state == "RESERVED":
            buttons.addWidget(button("Reserve", lambda n=name: self.new_form(n), "cardout"))
        buttons.addStretch()
        layout.addLayout(buttons)
        return frame

    def snooze(self, reservation_id):
        self.reminded[reservation_id] = datetime.now()

    # ---------- reservations list ----------
    def build_list(self):
        widget, layout = self.page()
        head = QHBoxLayout()
        self.list_caption = label("ALL BOOKINGS", "caption")
        titles = QVBoxLayout()
        titles.setSpacing(0)
        titles.addWidget(self.list_caption)
        titles.addWidget(label("Reservations", "title"))
        head.addLayout(titles, 1)
        head.addWidget(button("Back to dashboard", lambda: self.show_page(0), "bigout"),
                       0, Align.AlignBottom)
        head.addWidget(button("+  New reservation", self.new_form, "big"), 0, Align.AlignBottom)
        layout.addLayout(head)

        top = QHBoxLayout()
        top.setSpacing(10)
        self.filter_group = QButtonGroup(self)
        self.filter_buttons = {}
        for status in STATUSES:
            b = button(status, lambda s=status: self.set_filter(s), "chipbtn")
            b.setCheckable(True)
            self.filter_group.addButton(b)
            self.filter_buttons[status] = b
            top.addWidget(b)
        self.filter_buttons["All"].setChecked(True)
        top.addStretch()
        self.sort_button = QPushButton()
        self.sort_button.setObjectName("sortbtn")
        self.sort_button.setIcon(icons.icon("chevron", theme.TEXT))
        self.sort_button.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        menu = QMenu(self.sort_button)
        for text in SORTS:
            action = menu.addAction(text)
            action.triggered.connect(lambda _=False, t=text: self.set_sort(t))
        self.sort_button.setMenu(menu)
        self.set_sort(SORTS[0], refill=False)
        top.addWidget(self.sort_button)
        layout.addLayout(top)

        card = QFrame()
        card.setObjectName("tcard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(10, 10, 10, 10)
        card_layout.setSpacing(0)
        self.table = RatioTable(0, len(self.COLUMNS))
        self.table.setHorizontalHeaderLabels([c.upper() for c in self.COLUMNS])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        header.setDefaultAlignment(Align.AlignLeft | Align.AlignVCenter)
        header.setFixedHeight(44)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(58)
        self.table.setShowGrid(False)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.itemSelectionChanged.connect(self.update_actbar)
        card_layout.addWidget(self.table, 1)

        bar = QFrame()
        bar.setObjectName("actbar")
        bar_layout = QHBoxLayout(bar)
        bar_layout.setContentsMargins(20, 14, 20, 14)
        bar_layout.setSpacing(10)
        who = QVBoxLayout()
        who.setSpacing(0)
        who.addWidget(label("SELECTED", "caption"))
        self.sel_label = label("Select a reservation")
        self.sel_label.setStyleSheet("font-weight: bold; font-size: 15px;")
        who.addWidget(self.sel_label)
        bar_layout.addLayout(who, 1)
        self.act = {}
        for key, text, slot, kind in (
                ("start", "Start", self.start, ""),
                ("edit", "Edit", self.edit, "outline"),
                ("addons", "Add add-ons", self.addons, "outline"),
                ("extend", "Extend", self.extend, "outline"),
                ("cancel", "Cancel booking", self.cancel, "outline"),
                ("bill", "Bill and pay", self.bill, ""),
                ("receipt", "Receipt", self.reprint, "outline"),
                ("delete", "Delete", self.delete, "outline")):
            b = button(text, lambda s=slot: self.on_selected(s), kind)
            self.act[key] = b
            bar_layout.addWidget(b)
        card_layout.addWidget(bar)
        layout.addWidget(card, 1)
        self.update_actbar()
        return widget

    def set_filter(self, status):
        self.filter_status = status
        self.fill_table()

    def set_sort(self, text, refill=True):
        self.sort_by = text
        self.sort_button.setText(f"Sort: {text}")
        if refill:
            self.fill_table()

    def selected_id(self):
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return None
        return self.table.item(rows[0].row(), 0).data(Qt.ItemDataRole.UserRole)

    def update_actbar(self):
        rid = self.selected_id()
        r = self.service.get(rid) if rid else None
        visible = {"Reserved": ("start", "edit", "addons", "extend", "cancel"),
                   "Active": ("addons", "extend", "bill"),
                   "Completed": ("receipt",), "Cancelled": ("delete",)}.get(r.status if r else "", ())
        self.sel_label.setText(f"{r.code} · {r.customer} · {r.room_name}" if r
                               else "Select a reservation")
        for key, b in self.act.items():
            b.setVisible(key in visible)

    def fill_table(self):
        everything = self.service.list()
        for status, b in self.filter_buttons.items():
            count = len(everything) if status == "All" else sum(
                1 for r in everything if r.status == status)
            b.setText(f"{status}   {count}")
        self.list_caption.setText(f"ALL BOOKINGS  -  {len(everything)} TOTAL")
        rows = [r for r in everything
                if self.filter_status == "All" or r.status == self.filter_status]
        if self.sort_by == "Latest first":
            rows.reverse()
        elif self.sort_by == "By status":
            rows.sort(key=lambda r: r.status)
        self.table.setRowCount(0)
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            count = self.addon_count(r)
            total = billing.compute_bill(self.service, r.id)[2]
            values = [r.code, r.customer, r.room_name,
                      f"{r.start_time:%b %d} · {short_time(r.start_time)}-{short_time(r.end_time)}",
                      str(r.pax), "" if count else "None", "", f"PHP {total:,.0f}"]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setData(Qt.ItemDataRole.UserRole, r.id)
                item.setTextAlignment(Align.AlignLeft | Align.AlignVCenter)
                if column == 0:
                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)
                if column == 5 and not count:
                    item.setForeground(QColor(theme.MUTED))
                self.table.setItem(i, column, item)
            if count:
                b = button(f"{count} item(s)", lambda rid=r.id: None, "addbtn")
                b.setIcon(icons.icon("chevron", theme.TEXT, size=14))
                b.setIconSize(QSize(14, 14))
                b.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
                b.clicked.connect(lambda _=False, rid=r.id, w=b: self.show_addons(rid, w))
                holder = QWidget()
                box = QHBoxLayout(holder)
                box.setContentsMargins(4, 0, 0, 0)
                box.addWidget(b)
                box.addStretch()
                self.table.setCellWidget(i, 5, holder)
            bg, fg = theme.STATUS_PILLS[r.status]
            holder = QWidget()
            holder.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            box = QHBoxLayout(holder)
            box.setContentsMargins(4, 0, 0, 0)
            box.addWidget(self.pill(f"●  {r.status.upper()}", bg, fg))
            box.addStretch()
            self.table.setCellWidget(i, 6, holder)
        self.table.clearSelection()
        self.update_actbar()

    def show_addons(self, reservation_id, anchor):
        r = self.service.get(reservation_id)
        addons = self.service.get_addons(reservation_id)
        lines = [(f"{a['name']} × {a['qty']}", f"PHP {a['qty'] * a['unit_price']:,.0f}")
                 for a in addons]
        total = sum(a["qty"] * a["unit_price"] for a in addons)
        self.popover = AddonsPopover(self, r.code, lines, f"PHP {total:,.0f}")
        self.popover.show_under(anchor)

    def on_selected(self, action):
        rid = self.selected_id()
        if rid is None:
            notify(self, "Select a reservation", "Click a row in the table first.", "list")
            return
        action(rid)

    # ---------- reservation form ----------
    def build_form(self):
        widget, layout = self.page()
        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(0)
        titles.addWidget(label("FRONT DESK  -  BOOKING", "caption"))
        self.form_title = label("New reservation", "title")
        titles.addWidget(self.form_title)
        head.addLayout(titles, 1)
        head.addWidget(button("Back to dashboard", self.leave_form, "bigout"), 0, Align.AlignBottom)
        layout.addLayout(head)

        body = QHBoxLayout()
        body.setSpacing(24)
        panel = QFrame()
        panel.setObjectName("panel")
        form = QVBoxLayout(panel)
        form.setContentsMargins(28, 24, 28, 24)
        form.setSpacing(16)

        top = QHBoxLayout()
        top.setSpacing(16)
        col = QVBoxLayout()
        col.addWidget(label("CUSTOMER NAME", "caption"))
        self.name = QLineEdit()
        self.name.setPlaceholderText("Customer name")
        col.addWidget(self.name)
        top.addLayout(col, 1)
        col = QVBoxLayout()
        col.addWidget(label("GUESTS", "caption"))
        self.pax = Stepper(1, 20, 1, 1)
        self.pax.setMinimumWidth(170)
        col.addWidget(self.pax)
        top.addLayout(col)
        col = QVBoxLayout()
        col.addWidget(label("LENGTH", "caption"))
        self.length = Stepper(60, 720, 30, 60, fmt=length_text)
        self.length.setMinimumWidth(210)
        col.addWidget(self.length)
        top.addLayout(col)
        form.addLayout(top)

        self.room_caption = label("ROOM", "caption")
        form.addWidget(self.room_caption)
        tiles = QHBoxLayout()
        tiles.setSpacing(12)
        self.room_group = QButtonGroup(self)
        self.room_buttons = {}
        for name in self.room_names:
            tile = self.make_tile(name, self.rooms[name])
            self.room_group.addButton(tile)
            self.room_buttons[name] = tile
            tiles.addWidget(tile)
        self.room_buttons[self.room_names[0]].setChecked(True)
        form.addLayout(tiles)

        when = QHBoxLayout()
        when.setSpacing(28)
        col = QVBoxLayout()
        col.addWidget(label("DATE", "caption"))
        self.calendar = CalendarPicker()
        col.addWidget(self.calendar)
        col.addStretch()
        when.addLayout(col)
        col = QVBoxLayout()
        col.setSpacing(8)
        col.addWidget(label("START - MINUTES FROM NOW", "caption"))
        chips = QHBoxLayout()
        chips.setSpacing(8)
        for text, minutes in (("Now", 0), ("+15", 15), ("+30", 30), ("+60", 60)):
            chips.addWidget(button(text, lambda m=minutes: self.quick_start(m), "chipbtn"))
        chips.addStretch()
        col.addLayout(chips)
        col.addWidget(label("OR TYPE A TIME", "caption"))
        self.time_edit = QLineEdit()
        self.time_edit.setPlaceholderText("e.g. 5:30 PM")
        self.time_edit.setFixedHeight(46)
        col.addWidget(self.time_edit)
        self.slot_caption = label("OPEN TIMES", "caption")
        col.addWidget(self.slot_caption)
        self.slot_box = QWidget()
        self.slot_box.setMinimumHeight(3 * 44 + 2 * 8)
        self.slot_grid = QGridLayout(self.slot_box)
        self.slot_grid.setContentsMargins(0, 0, 0, 0)
        self.slot_grid.setSpacing(8)
        col.addWidget(self.slot_box)
        col.addStretch()
        when.addLayout(col, 1)
        form.addLayout(when)

        form.addWidget(label("ADD-ONS (OPTIONAL)", "caption"))
        addon_row = QHBoxLayout()
        addon_row.setSpacing(8)
        self.addon_chips = QHBoxLayout()
        self.addon_chips.setSpacing(8)
        addon_row.addLayout(self.addon_chips)
        self.addon_button = button("Add items", self.pick_form_addons, "addbtn")
        self.addon_button.setIcon(icons.icon("plus-sm", theme.TEXT, size=14))
        addon_row.addWidget(self.addon_button)
        addon_row.addStretch()
        self.addon_total_label = label("")
        self.addon_total_label.setStyleSheet("font-weight: bold;")
        addon_row.addWidget(self.addon_total_label)
        form.addLayout(addon_row)
        form.addStretch()
        body.addWidget(panel, 3)

        side = QVBoxLayout()
        side.setSpacing(16)
        paper = ReceiptPaper()
        self.summary = QLabel()
        self.summary.setTextFormat(Qt.TextFormat.RichText)
        self.summary.setWordWrap(True)
        self.summary.setAlignment(Align.AlignTop)
        paper.body.addWidget(self.summary)
        paper.body.addStretch()
        side.addWidget(paper, 1)
        self.save_button = button("Save reservation", self.save_form, "big")
        side.addWidget(self.save_button)
        side.addWidget(button("Cancel", self.leave_form, "bigout"))
        side_box = QWidget()
        side_box.setFixedWidth(380)
        side_box.setLayout(side)
        body.addWidget(side_box)
        layout.addLayout(body, 1)

        self.name.textChanged.connect(lambda _t: self.form_changed())
        self.pax.valueChanged.connect(lambda _v: self.form_changed())
        self.pax.valueChanged.connect(lambda _v: self.update_suggestion())
        self.length.valueChanged.connect(lambda _v: self.form_changed())
        self.room_group.buttonToggled.connect(self.room_changed)
        self.calendar.dateSelected.connect(self.date_picked)
        self.time_edit.editingFinished.connect(self.time_typed)
        return widget

    def make_tile(self, name, room):
        tile = QPushButton()
        tile.setObjectName("tile")
        tile.setCheckable(True)
        tile.setAutoDefault(False)
        tile.setMinimumHeight(80)
        col = QVBoxLayout(tile)
        col.setContentsMargins(16, 12, 16, 12)
        col.setSpacing(2)
        title = QLabel(name)
        title.setStyleSheet("font-size: 17px; font-weight: bold; background: transparent;")
        if isinstance(room, PartyRoom):
            detail = f"Party · up to {room.max_pax} · PHP {room.rate:g}/hr"
        else:
            detail = f"{room.min_pax}-{room.max_pax} guests · PHP {room.rate:g}/hr"
        sub = QLabel(detail)
        sub.setStyleSheet(f"font-size: 12px; color: {theme.MUTED}; background: transparent;")
        for widget in (title, sub):
            widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            col.addWidget(widget)
        return tile

    def room_name(self):
        for name, b in self.room_buttons.items():
            if b.isChecked():
                return name
        return self.room_names[0]

    def set_room(self, name):
        self.room_buttons[name].setChecked(True)

    def start_value(self):
        if self.start_now and not self.editing:
            return datetime.now().replace(second=0, microsecond=0)
        return datetime.combine(self.sel_date, self.sel_time)

    def set_start(self, moment, now_flag=False):
        self.loading = True
        self.sel_date = moment.date()
        self.sel_time = moment.time().replace(second=0, microsecond=0)
        self.calendar.setDate(self.sel_date)
        self.time_edit.setText(short_time(moment))
        self.time_edit.setStyleSheet("")
        self.loading = False
        self.start_now = now_flag
        self.form_changed()

    def quick_start(self, minutes):
        now = datetime.now().replace(second=0, microsecond=0)
        self.set_start(now + timedelta(minutes=minutes), now_flag=minutes == 0)

    def date_picked(self, chosen):
        self.sel_date = chosen
        self.start_now = False
        self.form_changed()

    def time_typed(self):
        if self.loading:
            return
        parsed = parse_time(self.time_edit.text())
        if parsed is None:
            self.time_edit.setStyleSheet(f"border-color: {theme.RED};")
            return
        self.time_edit.setStyleSheet("")
        self.sel_time = parsed
        self.time_edit.setText(short_time(datetime.combine(self.sel_date, parsed)))
        self.start_now = False
        self.form_changed()

    def form_changed(self):
        if self.loading:
            return
        self.dirty = True
        self.refresh_slots()
        self.update_summary()

    def update_suggestion(self):
        pax = self.pax.value()
        fits = [n for n in self.room_names
                if self.rooms[n].min_pax <= pax <= self.rooms[n].max_pax]
        self.room_caption.setText(
            f"ROOM  -  SUGGESTED FOR {pax} GUEST(S): " + (", ".join(fits).upper() if fits
                                                         else "NONE IDEAL, ANY ROOM THAT FITS"))
        # block rooms that are too small for this many guests
        for name, tile in self.room_buttons.items():
            fits_room = pax <= self.rooms[name].max_pax
            tile.setEnabled(fits_room)
            if fits_room:
                tile.setGraphicsEffect(None)
            else:
                dim = QGraphicsOpacityEffect(tile)
                dim.setOpacity(0.35)
                tile.setGraphicsEffect(dim)
        # if the chosen room just got blocked, move to the first room that fits
        if not self.room_buttons[self.room_name()].isEnabled():
            ok = [n for n in self.room_names if pax <= self.rooms[n].max_pax]
            if ok:
                self.set_room(fits[0] if fits else ok[0])
    
    def room_changed(self, _button, checked):
        if checked and self.pax.value() > self.rooms[self.room_name()].max_pax:
            self.update_suggestion()  # a room that is too small was picked: move off it
        self.form_changed()

    def refresh_slots(self):
        while self.slot_grid.count():
            old = self.slot_grid.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        room = self.room_name()
        self.slot_caption.setText(f"OPEN TIMES  -  {room.upper()}")
        starts = self.service.open_starts(room, self.length.value(), self.sel_date,
                                          ignore_id=self.editing)
        if not starts:
            self.slot_grid.addWidget(label("No open times left on this date", "muted"), 0, 0)
            return
        chosen = datetime.combine(self.sel_date, self.sel_time)
        for i, start in enumerate(starts):
            b = button(short_time(start), lambda s=start: self.set_start(s), "slot")
            b.setCheckable(True)
            b.setFixedHeight(44)
            b.setChecked(start == chosen and not self.start_now)
            self.slot_grid.addWidget(b, i // 3, i % 3)

    def pick_form_addons(self):
        picker = ItemPicker(self, list(self.menu.values()), self.chosen_addons)
        if picker.exec():
            self.chosen_addons = picker.chosen()
            self.dirty = True
            self.update_addon_chips()
            self.update_summary()

    def addon_total(self):
        return sum(self.menu[i]["price"] * q for i, q in self.chosen_addons.items())

    def update_addon_chips(self):
        self.clear_layout(self.addon_chips)
        for item_id, qty in self.chosen_addons.items():
            self.addon_chips.addWidget(label(f"{self.menu[item_id]['name']} × {qty}", "fchip"))
        self.addon_total_label.setText(f"PHP {self.addon_total():,.0f}" if self.chosen_addons else "")

    def update_summary(self):
        room = self.rooms[self.room_name()]
        minutes = self.length.value()
        start = self.start_value()
        end = start + timedelta(minutes=minutes)
        fee = room.rate * minutes / 60
        fits = room.min_pax <= self.pax.value() <= room.max_pax
        rows = [("Customer", escape(self.name.text().strip() or "-")),
                ("Guests", f"{self.pax.value()}" + (f" (fits {room.min_pax}-{room.max_pax})" if fits else "")),
                ("Date", f"{start:%a, %b %d}"),
                ("Time", f"{short_time(start)} - {short_time(end)}")]
        html = (f"<div style='font-size:11px; color:{theme.PAPER_MUTED};'>BOOKING SUMMARY</div>"
                f"<div style=\"font-family:'Instrument Serif'; font-size:42px;\">{escape(room.name)}</div>"
                "<table width='100%' cellspacing='7'>")
        for key, value in rows:
            html += f"<tr><td>{key}</td><td align='right'><b>{value}</b></td></tr>"
        html += (f"<tr><td colspan='2'><hr></td></tr>"
                 f"<tr><td>Room fee · {minutes / 60:g} hr × PHP {room.rate:g}</td>"
                 f"<td align='right'><b>PHP {fee:,.0f}</b></td></tr>")
        for item_id, qty in self.chosen_addons.items():
            item = self.menu[item_id]
            html += (f"<tr><td>{escape(item['name'])} × {qty}</td>"
                     f"<td align='right'>PHP {item['price'] * qty:,.0f}</td></tr>")
        html += (f"<tr><td>Estimated total</td><td align='right'>"
                 f"<b style='font-size:24px;'>PHP {fee + self.addon_total():,.0f}</b></td></tr></table>")
        self.summary.setText(html)

    def reset_form(self):
        self.loading = True
        self.name.clear()
        self.pax.setValue(1)
        self.length.setValue(60)
        self.chosen_addons = {}
        self.update_addon_chips()
        self.loading = False

    def new_form(self, room=None, walk_in=False):
        if not isinstance(room, str):  # a button click passes no room
            room = None
        self.editing = None
        self.reset_form()
        self.form_title.setText("New reservation")
        if room:
            self.set_room(room)
        self.addon_button.setEnabled(True)
        self.save_button.setText("Save reservation")
        now = datetime.now().replace(second=0, microsecond=0)
        self.set_start(now if walk_in else now + timedelta(hours=1), now_flag=walk_in)
        self.update_suggestion()
        self.show_page(1)
        self.dirty = False

    def edit(self, reservation_id):
        r = self.service.get(reservation_id)
        if r.status != "Reserved":
            notify(self, "Cannot edit", "Only Reserved bookings can be edited.")
            return
        self.editing = r.id
        self.reset_form()
        self.form_title.setText(f"Edit {r.code}")
        self.name.setText(r.customer)
        self.pax.setValue(r.pax)
        self.length.setValue(r.booked_minutes)
        self.set_room(r.room_name)
        self.addon_button.setEnabled(False)
        self.save_button.setText("Save changes")
        self.set_start(r.start_time)
        self.update_suggestion()
        self.show_page(1)
        self.dirty = False

    def leave_form(self):
        self.show_page(0)

    def save_form(self):
        args = (self.name.text(), self.pax.value(), self.room_name(), self.length.value())
        start = None if (self.start_now and not self.editing) else self.start_value()

        def action():
            if self.editing:
                self.service.update(self.editing, *args, start)
            else:
                self.service.create(*args, start, dict(self.chosen_addons))

        if guard(self, action):
            self.dirty = False
            notify(self, "Reservation saved", "The booking is on the schedule.", "ok")
            self.show_page(2)

    # ---------- billing page ----------
    def build_billing(self):
        widget, layout = self.page()
        head = QHBoxLayout()
        self.bill_caption = label("", "caption")
        titles = QVBoxLayout()
        titles.setSpacing(0)
        titles.addWidget(self.bill_caption)
        titles.addWidget(label("Billing", "title"))
        head.addLayout(titles, 1)
        self.bill_chip = StatChip(theme.MINT)
        head.addWidget(self.bill_chip, 0, Align.AlignBottom)
        layout.addLayout(head)

        body = QHBoxLayout()
        body.setSpacing(24)
        panel = QFrame()
        panel.setObjectName("panel")
        col = QVBoxLayout(panel)
        col.setContentsMargins(30, 26, 30, 26)
        col.setSpacing(14)
        col.addWidget(label("AMOUNT DUE", "caption"))
        self.bill_amount = label("", "amount")
        col.addWidget(self.bill_amount)
        self.bill_desc = label("", "muted")
        col.addWidget(self.bill_desc)
        col.addSpacing(6)
        col.addWidget(label("PAYMENT METHOD", "caption"))
        methods = QHBoxLayout()
        self.method_group = QButtonGroup(self)
        self.method_buttons = {}
        for name in billing.METHODS:
            b = button(name, lambda: None, "chipbtn")
            b.setCheckable(True)
            self.method_group.addButton(b)
            self.method_buttons[name] = b
            methods.addWidget(b)
        methods.addStretch()
        col.addLayout(methods)

        self.cash_block = QWidget()
        cash = QVBoxLayout(self.cash_block)
        cash.setContentsMargins(0, 0, 0, 0)
        cash.setSpacing(10)
        cash.addWidget(label("CASH RECEIVED", "caption"))
        box = QFrame()
        box.setObjectName("cashbox")
        box.setFixedHeight(68)
        box_row = QHBoxLayout(box)
        box_row.setContentsMargins(20, 0, 20, 0)
        prefix = label("PHP", "muted")
        prefix.setStyleSheet("font-weight: bold;")
        box_row.addWidget(prefix)
        self.cash_edit = QLineEdit()
        self.cash_edit.setObjectName("cashedit")
        box_row.addWidget(self.cash_edit, 1)
        cash.addWidget(box)
        quick = QHBoxLayout()
        quick.setSpacing(8)
        for amount in billing.QUICK_AMOUNTS:
            quick.addWidget(button(f"{amount:,}", lambda a=amount: self.cash_edit.setText(str(a)),
                                   "chipbtn"))
        quick.addStretch()
        cash.addLayout(quick)
        col.addWidget(self.cash_block)

        self.ref_block = QWidget()
        ref = QVBoxLayout(self.ref_block)
        ref.setContentsMargins(0, 0, 0, 0)
        ref.setSpacing(10)
        ref.addWidget(label("QR PH REFERENCE NUMBER", "caption"))
        self.ref_edit = QLineEdit()
        self.ref_edit.setPlaceholderText("Reference number from the customer's receipt")
        ref.addWidget(self.ref_edit)
        col.addWidget(self.ref_block)

        col.addSpacing(4)
        col.addWidget(rule(dashed=True))
        change = QHBoxLayout()
        self.change_caption = label("CHANGE TO GIVE", "caption")
        change.addWidget(self.change_caption, 0, Align.AlignVCenter)
        change.addStretch()
        self.change_value = label("-", "bigmint")
        change.addWidget(self.change_value)
        col.addLayout(change)
        col.addWidget(rule(dashed=True))
        col.addStretch()
        actions = QHBoxLayout()
        actions.setSpacing(12)
        actions.addWidget(button("Back", lambda: self.show_page(2), "bigout"))
        actions.addWidget(button("Confirm payment", self.pay, "big"), 1)
        col.addLayout(actions)
        body.addWidget(panel, 1)

        side = QVBoxLayout()
        self.bill_paper = ReceiptPaper()
        self.bill_receipt = QLabel()
        self.bill_receipt.setTextFormat(Qt.TextFormat.RichText)
        self.bill_receipt.setWordWrap(True)
        self.bill_receipt.setAlignment(Align.AlignTop)
        self.bill_paper.body.addWidget(self.bill_receipt)
        self.bill_paper.body.addStretch()
        side.addWidget(self.bill_paper)
        side.addStretch()
        side_box = QWidget()
        side_box.setFixedWidth(380)
        side_box.setLayout(side)
        body.addWidget(side_box)
        layout.addLayout(body, 1)

        self.cash_edit.textChanged.connect(lambda _t: self.update_bill())
        self.ref_edit.textChanged.connect(lambda _t: self.update_bill())
        self.method_group.buttonToggled.connect(lambda *_: self.update_bill())
        return widget

    def bill_method(self):
        return "QR Ph" if self.method_buttons["QR Ph"].isChecked() else "Cash"

    def cash_value(self):
        try:
            return float(self.cash_edit.text().replace(",", ""))
        except ValueError:
            return None

    def open_billing(self, reservation_id):
        r = self.service.get(reservation_id)
        room_fee, addons, total = billing.compute_bill(self.service, reservation_id)
        self.bill_r, self.bill_total = r, total
        self.bill_room_fee, self.bill_addons = room_fee, addons
        self.bill_caption.setText(f"{r.code}  -  {r.customer.upper()}  -  {r.room_name.upper()}")
        self.bill_chip.setText(f"Active · {'ended' if r.end_time <= datetime.now() else 'ends'} "
                               f"{short_time(r.end_time)}")
        self.bill_amount.setText(f"PHP {total:,.2f}")
        count = sum(a["qty"] for a in addons)
        self.bill_desc.setText(f"{r.room_name} {length_text(r.total_minutes)} + {count} add-on item(s)")
        self.cash_edit.clear()
        self.ref_edit.clear()
        self.method_buttons["Cash"].setChecked(True)
        self.update_bill()
        self.show_page(3)

    def update_bill(self):
        qr = self.bill_method() == "QR Ph"
        self.cash_block.setVisible(not qr)
        self.ref_block.setVisible(qr)
        paid = None
        if qr:
            self.change_caption.setText("PAYMENT")
            self.change_value.setText("Exact, no change")
            self.change_value.setStyleSheet("font-size: 26px;")
            paid = self.bill_total
        else:
            self.change_caption.setText("CHANGE TO GIVE")
            cash = self.cash_value()
            if cash is None:
                self.change_value.setText("-")
                self.change_value.setStyleSheet("")
            elif cash < self.bill_total:
                self.change_value.setText(f"Short by PHP {self.bill_total - cash:,.2f}")
                self.change_value.setStyleSheet(f"font-size: 28px; color: {theme.RED};")
            else:
                self.change_value.setText(f"PHP {cash - self.bill_total:,.2f}")
                self.change_value.setStyleSheet("")
                paid = cash
        self.render_receipt(paid)

    def render_receipt(self, paid):
        r = self.bill_r
        if r is None:
            return
        html = ("<div align='center'>"
                f"<div style=\"font-family:'Pinyon Script'; font-size:54px;\">MeloSing</div>"
                f"<div style='font-size:11px; color:{theme.PAPER_MUTED};'>OFFICIAL RECEIPT · {r.code}</div>"
                f"<div style='font-size:12px; color:#2F4F54;'>{datetime.now():%a, %b %d, %Y · %I:%M %p}</div>"
                "</div><table width='100%' cellspacing='6'>"
                "<tr><td colspan='2'><hr></td></tr>"
                f"<tr><td>{escape(r.room_name)} · {length_text(r.total_minutes)} × PHP "
                f"{self.rooms[r.room_name].rate:g}</td><td align='right'><b>PHP {self.bill_room_fee:,.2f}</b></td></tr>")
        for a in self.bill_addons:
            html += (f"<tr><td>{escape(a['name'])} × {a['qty']}</td>"
                     f"<td align='right'>PHP {a['qty'] * a['unit_price']:,.2f}</td></tr>")
        html += (f"<tr><td colspan='2'><hr></td></tr>"
                 f"<tr><td><b>TOTAL</b></td><td align='right'><b style='font-size:26px;'>"
                 f"PHP {self.bill_total:,.2f}</b></td></tr>")
        if paid is not None:
            if self.bill_method() == "QR Ph":
                html += (f"<tr><td>Payment · QR Ph</td><td align='right'>PHP {paid:,.2f}</td></tr>"
                         f"<tr><td>Reference</td><td align='right'>{escape(self.ref_edit.text().strip() or '-')}</td></tr>")
            else:
                html += (f"<tr><td>Payment · Cash</td><td align='right'>PHP {paid:,.2f}</td></tr>"
                         f"<tr><td>Change</td><td align='right'><b>PHP {paid - self.bill_total:,.2f}</b></td></tr>")
        html += "</table><div align='center' style='font-size:12px; color:#2F4F54;'>Thank you for singing with us.</div>"
        self.bill_receipt.setText(html)

    def pay(self):
        r, total, method = self.bill_r, self.bill_total, self.bill_method()
        cash = 0.0
        if method == "Cash":
            cash = self.cash_value()
            if cash is None:
                notify(self, "Cash amount needed", "Enter the cash received in PHP.")
                return
        reference = self.ref_edit.text()
        checked = {}
        if not guard(self, lambda: checked.update(
                values=billing.check_payment(total, cash, method, reference))):
            return
        cash, reference = checked["values"]
        if method == "Cash":
            summary = (f"PHP {total:,.2f} paid in cash. "
                       f"Change to give: PHP {cash - total:,.2f}.")
        else:
            summary = f"PHP {total:,.2f} paid by QR Ph (ref {reference})."
        if not ask(self, "Confirm payment?", summary + " This closes the booking and saves the receipt.",
                   "Confirm payment", "Back", "paper", "paperok", stack=True):
            return
        if not guard(self, lambda: billing.pay(self.service, r.id, cash, method, reference)):
            return
        text, path = "Payment received.", None
        if method == "Cash":
            text += f" Change: PHP {cash - total:,.2f}."
        try:
            path = save_pdf(self.service, r.id)
            text += f" Receipt saved to {path}"
        except (ValueError, OSError, sqlite3.Error) as error:
            text += f" The receipt PDF could not be saved: {error}"
        buttons = [("Done", "darkout", "done")]
        if path:
            buttons.insert(0, ("Open receipt", "inkbtn", "open"))
        choice = Prompt(self, "Payment received", text, buttons, "paper", "paperok",
                        stack=True, width=480).run()
        if choice == "open" and path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
        self.show_page(0)

    # ---------- navigation and refresh ----------
    def show_page(self, index):
        current = self.pages.currentIndex()
        if index != current and current == 1 and self.dirty:
            if not ask(self, "Discard changes?",
                       "The reservation hasn't been saved. What you entered will be lost.",
                       "Discard", "Keep editing", "dark", "warn", ok_kind="amberbtn"):
                self.sync_nav()
                return
            self.dirty = False
        self.pages.setCurrentIndex(index)
        self.sync_nav()
        self.refresh()

    def sync_nav(self):
        selected = {0: 0, 1: 1, 2: 2, 3: 4}.get(self.pages.currentIndex())
        for i, b in enumerate(self.nav):
            b.setChecked(i == selected)

    def refresh(self):
        self.signature = None
        self.draw_dashboard()
        self.fill_table()

    # ---------- actions ----------
    def start(self, reservation_id):
        def action():
            r = self.service.get(reservation_id)
            early = datetime.now() < r.start_time
            if early:
                end = datetime.now() + timedelta(minutes=r.total_minutes)
                if not ask(self, "Start early?",
                           f"{r.customer} is booked for {short_time(r.start_time)}. Start "
                           f"{r.room_name} now at {short_time(datetime.now())}? The booking moves "
                           f"to now and ends at {short_time(end)}.",
                           "Yes, start now", "Not yet", "paper", "paperplay"):
                    return
            self.service.start(reservation_id, allow_early=early)
        guard(self, action)
        self.refresh()

    def addons(self, reservation_id):
        self.open_dialog(AddOnDialog, reservation_id, ("Reserved", "Active"))

    def extend(self, reservation_id):
        self.open_dialog(ExtendDialog, reservation_id, ("Reserved", "Active"))

    def bill(self, reservation_id):
        status = self.service.get(reservation_id).status
        if status != "Active":
            notify(self, "Cannot bill", f"Not available for a {status} reservation.")
            return
        self.open_billing(reservation_id)

    def open_dialog(self, dialog, reservation_id, allowed):
        status = self.service.get(reservation_id).status
        if status not in allowed:
            notify(self, "Not available", f"Not available for a {status} reservation.")
            return
        guard(self, lambda: dialog(self, self.service, reservation_id).exec())
        self.refresh()

    def pick(self, title, statuses, action):
        choices = {f"{r.code}  ·  {r.customer}  ·  {r.room_name}  ·  {r.status}": r.id
                   for r in self.service.list() if r.status in statuses}
        if not choices:
            notify(self, "Nothing to show", "There is no eligible reservation.", "list")
        else:
            chosen = choose_reservation(self, title, choices)
            if chosen is not None:
                action(chosen)
                return
        self.sync_nav()

    def pick_addons(self):
        self.pick("Add add-ons to which booking?", ("Reserved", "Active"), self.addons)

    def pick_billing(self):
        self.pick("Bill which booking?", ("Active",), self.bill)

    def reprint(self, reservation_id):
        if not billing.get_payment(self.service, reservation_id):
            notify(self, "Not paid yet", "This reservation has not been paid.")
            return
        result = {}
        if guard(self, lambda: result.update(path=save_pdf(self.service, reservation_id))):
            choice = Prompt(self, "Receipt saved", f"Saved to {result['path']}",
                            [("Open receipt", "inkbtn", "open"), ("Done", "darkout", "done")],
                            "paper", "paperok", stack=True, width=480).run()
            if choice == "open":
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(result["path"])))

    def cancel(self, reservation_id):
        r = self.service.get(reservation_id)
        if ask(self, "Cancel this booking?",
               f"{r.code} · {r.customer} · {r.room_name} at {short_time(r.start_time)} "
               "will be marked Cancelled.", "Cancel booking", "Keep booking",
               "dark", "bad", ok_kind="dangerbtn"):
            guard(self, lambda: self.service.cancel(reservation_id))
            self.refresh()

    def delete(self, reservation_id):
        r = self.service.get(reservation_id)
        if ask(self, "Delete reservation?", f"{r.code} · {r.customer} will be deleted permanently.",
               "Delete", "Keep", "dark", "bad", ok_kind="dangerbtn"):
            guard(self, lambda: self.service.delete(reservation_id))
            self.refresh()

    # ---------- timer ----------
    def tick(self):
        self.draw_dashboard()
        if self.alerting or QApplication.activeModalWidget():
            return
        self.alerting = True
        try:
            self.check_time_up() or self.check_start_due()
        finally:
            self.alerting = False

    def check_time_up(self):
        for r in self.service.list("Active"):
            key = (r.id, r.total_minutes)
            if r.seconds_left(datetime.now()) or key in self.alerted:
                continue
            self.alerted.add(key)
            QApplication.beep()
            choice = Prompt(
                self, f"{r.room_name} time is up",
                f"{r.customer}'s time for {r.code} ended at {short_time(r.end_time)}. "
                "Bill the room, or extend the time.",
                [("Bill now", "whitebtn", "bill"), ("Extend", "wline", "extend"),
                 ("Dismiss", "wline", "dismiss")], "crimson", "up", width=480).run()
            if choice == "extend":
                self.extend(r.id)
            elif choice == "bill":
                self.bill(r.id)
            return True
        return False

    def check_start_due(self):
        """Ask staff to start a reservation whose time has arrived (repeats every 5 minutes)."""
        now = datetime.now()
        occupied = {o.room_name: o for o in self.service.list("Active")}
        for r in self.service.due_reservations():
            last = self.reminded.get(r.id)
            if last and (now - last).total_seconds() < 300:
                continue
            self.reminded[r.id] = now
            QApplication.beep()
            text = (f"{r.customer} booked {r.room_name} for {short_time(r.start_time)} "
                    f"({length_text(r.total_minutes)}, {r.pax} guests).")
            blocker = occupied.get(r.room_name)
            if blocker:
                notify(self, f"Time to start {r.room_name}",
                       text + f" The room is still occupied by {blocker.code}. "
                       "Bill or extend it first, then start this booking.", "start")
                return True
            choice = Prompt(self, f"Time to start {r.room_name}", text + " Start the session now?",
                            [("Start now", "primbtn", "start"), ("Later", "outline", "later")],
                            "due", "start",
                            note="If you pick Later, this asks again in 5 minutes.").run()
            if choice == "start":
                self.start(r.id)
            return True
        return False
