"""service.py - booking rules and CRUD."""
from datetime import datetime, timedelta

from models import StandardRoom, PartyRoom, Reservation

EXTENSIONS = (30, 60)


class ReservationService:
    def __init__(self, db, clock=datetime.now):
        self.db = db
        self.clock = clock

    def get_room(self, name):
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM rooms WHERE name = ?", (name,)).fetchone()
        if row is None:
            raise ValueError(f"Room '{name}' not found")
        cls = PartyRoom if row["room_type"] == "Party" else StandardRoom
        return cls(row["name"], row["min_pax"], row["max_pax"], row["hourly_rate"])

    def get(self, reservation_id):
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM reservations WHERE id = ?",
                               (reservation_id,)).fetchone()
        if row is None:
            raise ValueError("Reservation not found")
        return Reservation(**dict(row))

    def list(self, status=None):
        sql, args = "SELECT * FROM reservations", ()
        if status:
            sql, args = sql + " WHERE status = ?", (status,)
        with self.db.connect() as conn:
            rows = conn.execute(sql + " ORDER BY start_time", args).fetchall()
        return [Reservation(**dict(r)) for r in rows]

    def _check(self, name, pax, room_name, start, minutes, ignore_id=None):
        room = self.get_room(room_name)
        if not name.strip():
            raise ValueError("Customer name is required")
        if pax < 1 or pax > room.max_pax:
            raise ValueError(f"{room.name} fits 1 to {room.max_pax} guests")
        end = start + timedelta(minutes=minutes)
        for other in self.list():
            if (other.id == ignore_id or other.room_name != room_name
                    or other.status not in ("Reserved", "Active")):
                continue
            other_end = other.end_time
            if other.status == "Active":  # occupied until billed
                other_end = max(other_end, self.clock() + timedelta(minutes=1))
            if start < other_end and other.start_time < end:
                raise ValueError(f"Time overlaps with {other.code}")

    @staticmethod
    def _check_minutes(minutes):
        if minutes < 60:
            raise ValueError("Minimum booking is 1 hour")
        if minutes % 30:
            raise ValueError("Length must be in 30-minute steps")

    def create(self, name, pax, room_name, minutes, start=None, addons=None):
        """Save a booking, and its add-ons ({item_id: qty}) if any. All or nothing."""
        now = self.clock().replace(second=0, microsecond=0)
        start = (start or now).replace(second=0, microsecond=0)
        self._check_minutes(minutes)
        if start < now:
            raise ValueError("Start time cannot be in the past")
        self._check(name, pax, room_name, start, minutes)
        with self.db.connect() as conn:
            cur = conn.execute(
                "INSERT INTO reservations(customer, pax, room_name, start_time,"
                " booked_minutes, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (name.strip(), pax, room_name, start.isoformat(), minutes, now.isoformat()))
            if addons:
                self._insert_addons(conn, cur.lastrowid, addons)
            return cur.lastrowid

    def update(self, reservation_id, name, pax, room_name, minutes, start):
        r = self.get(reservation_id)
        if r.status != "Reserved":
            raise ValueError("Only Reserved bookings can be edited")
        self._check_minutes(minutes)
        start = start.replace(second=0, microsecond=0)
        if start != r.start_time and start < self.clock().replace(second=0, microsecond=0):
            raise ValueError("Start time cannot be in the past")
        self._check(name, pax, room_name, start, minutes + r.extended_minutes, r.id)
        self._set(r.id, customer=name.strip(), pax=pax, room_name=room_name,
                  start_time=start.isoformat(), booked_minutes=minutes)

    def open_starts(self, room_name, minutes, day, count=9, ignore_id=None):
        """Start times (30-minute steps) on `day` where the room is free for `minutes`."""
        now = self.clock().replace(second=0, microsecond=0)
        step = datetime(day.year, day.month, day.day)
        found = []
        while step < datetime(day.year, day.month, day.day) + timedelta(days=1):
            if step >= now:
                try:
                    self._check("x", 1, room_name, step, minutes, ignore_id)
                    found.append(step)
                except ValueError:
                    pass
            if len(found) == count:
                break
            step += timedelta(minutes=30)
        return found

    def due_reservations(self):
        """Reserved bookings whose start time has arrived and whose time has not ended."""
        now = self.clock()
        return [r for r in self.list("Reserved") if r.start_time <= now < r.end_time]

    def start(self, reservation_id, allow_early=False):
        """Start the timer. Before the booked time it only works with allow_early=True,
        and then the booking moves to now (same length) if the room is free."""
        r, now = self.get(reservation_id), self.clock().replace(microsecond=0)
        if r.status != "Reserved":
            raise ValueError("Only Reserved bookings can be started")
        if now >= r.end_time:
            raise ValueError("The booked time has already ended")
        if any(o.room_name == r.room_name for o in self.list("Active")):
            raise ValueError("The room is still occupied")
        fields = {"status": "Active", "actual_start": now.isoformat(timespec="seconds")}
        if now < r.start_time:
            if not allow_early:
                raise ValueError("It is not yet the booked start time")
            try:
                self._check(r.customer, r.pax, r.room_name, now, r.total_minutes, r.id)
            except ValueError as error:
                raise ValueError(f"Cannot start early: {error}")
            fields["start_time"] = now.isoformat()
        self._set(r.id, **fields)

    def extend(self, reservation_id, minutes):
        r = self.get(reservation_id)
        if minutes not in EXTENSIONS:
            raise ValueError("Extension must be 30 or 60 minutes")
        if r.status not in ("Reserved", "Active"):
            raise ValueError(f"Cannot extend a {r.status} reservation")
        self._check(r.customer, r.pax, r.room_name, r.start_time,
                    r.total_minutes + minutes, r.id)
        self._set(r.id, extended_minutes=r.extended_minutes + minutes)

    def add_addons(self, reservation_id, items):
        """items: {item_id: qty}. All are saved, or none."""
        if self.get(reservation_id).status not in ("Reserved", "Active"):
            raise ValueError("Add-ons are closed for this reservation")
        with self.db.connect() as conn:
            self._insert_addons(conn, reservation_id, items)

    @staticmethod
    def _insert_addons(conn, reservation_id, items):
        if not items:
            raise ValueError("Select at least one item")
        for item_id, qty in items.items():
            row = conn.execute("SELECT price FROM menu_items WHERE id = ?",
                               (item_id,)).fetchone()
            if row is None or qty < 1:
                raise ValueError("Invalid item or quantity")
            conn.execute(
                "INSERT INTO reservation_addons(reservation_id, item_id, qty, unit_price)"
                " VALUES (?, ?, ?, ?)", (reservation_id, item_id, qty, row["price"]))

    def get_addons(self, reservation_id):
        with self.db.connect() as conn:
            return [dict(r) for r in conn.execute(
                "SELECT m.name, a.qty, a.unit_price FROM reservation_addons a"
                " JOIN menu_items m ON m.id = a.item_id WHERE a.reservation_id = ?",
                (reservation_id,))]

    def cancel(self, reservation_id):
        if self.get(reservation_id).status != "Reserved":
            raise ValueError("Only Reserved bookings can be cancelled")
        self._set(reservation_id, status="Cancelled")

    def delete(self, reservation_id):
        if self.get(reservation_id).status != "Cancelled":
            raise ValueError("Only Cancelled reservations can be deleted")
        with self.db.connect() as conn:
            conn.execute("DELETE FROM reservations WHERE id = ?", (reservation_id,))

    def _set(self, reservation_id, **fields):
        # column names come only from this file; values are parameterized
        columns = ", ".join(f"{k} = ?" for k in fields)
        with self.db.connect() as conn:
            conn.execute(f"UPDATE reservations SET {columns} WHERE id = ?",
                         (*fields.values(), reservation_id))
