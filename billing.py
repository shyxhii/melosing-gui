"""billing.py - bill computation, payment and receipt text."""
import math

LINE = "-" * 40
QUICK_AMOUNTS = (500, 1000, 1500, 2000)  # fixed list, shown on the billing screen
METHODS = ("Cash", "QR Ph")


def compute_bill(service, reservation_id):
    """Return (room_fee, add-ons, total)."""
    r = service.get(reservation_id)
    room_fee = service.get_room(r.room_name).rate * r.total_minutes / 60
    addons = service.get_addons(reservation_id)
    total = room_fee + sum(a["qty"] * a["unit_price"] for a in addons)
    return room_fee, addons, round(total, 2)


def check_payment(total, cash, method="Cash", reference=""):
    """Validate a payment. Return (cash, reference) as they will be saved."""
    if method not in METHODS:
        raise ValueError("Choose a payment method")
    reference = reference.strip()
    if method == "QR Ph":
        if not reference:
            raise ValueError("Enter the QR Ph reference number")
        return total, reference  # paid in full, no change
    if not math.isfinite(cash):
        raise ValueError("Enter a valid cash amount")
    if cash < total:
        raise ValueError(f"Insufficient cash: short by PHP {total - cash:.2f}")
    return cash, ""


def pay(service, reservation_id, cash, method="Cash", reference=""):
    """Save the payment and complete the reservation together. Return the change.

    Cash must cover the total. QR Ph is paid in full and needs a reference number.
    """
    if service.get(reservation_id).status != "Active":
        raise ValueError("Only Active reservations can be billed")
    total = compute_bill(service, reservation_id)[2]
    cash, reference = check_payment(total, cash, method, reference)
    change = round(cash - total, 2)
    with service.db.connect() as conn:
        conn.execute(
            "INSERT INTO payments(reservation_id, total, cash, change_amount, paid_at,"
            " method, reference) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (reservation_id, total, cash, change,
             service.clock().isoformat(timespec="seconds"), method, reference or None))
        conn.execute("UPDATE reservations SET status = 'Completed' WHERE id = ?",
                     (reservation_id,))
    return change


def get_payment(service, reservation_id):
    with service.db.connect() as conn:
        row = conn.execute("SELECT * FROM payments WHERE reservation_id = ?",
                           (reservation_id,)).fetchone()
    return dict(row) if row else None


def set_receipt_path(service, reservation_id, path):
    with service.db.connect() as conn:
        conn.execute("UPDATE payments SET receipt_path = ? WHERE reservation_id = ?",
                     (path, reservation_id))


def build_receipt(service, reservation_id):
    r = service.get(reservation_id)
    room_fee, addons, total = compute_bill(service, reservation_id)
    lines = ["MeloSing - RECEIPT", LINE,
             f"Reservation : {r.code}",
             f"Customer    : {r.customer}",
             f"Guests      : {r.pax}",
             f"Booked      : {r.start_time:%b %d, %Y %I:%M %p}",
             LINE,
             f"{r.room_name} room, {r.total_minutes / 60:g} hr: {room_fee:.2f}"]
    lines += [f"{a['name']}: {a['qty']} x {a['unit_price']:.2f} = "
              f"{a['qty'] * a['unit_price']:.2f}" for a in addons]
    lines += [LINE, f"TOTAL  : PHP {total:.2f}"]
    payment = get_payment(service, reservation_id)
    if payment:
        if payment["method"] == "QR Ph":
            lines += [f"PAID VIA QR Ph : PHP {payment['cash']:.2f}",
                      f"Reference      : {payment['reference']}"]
        else:
            lines += [f"CASH   : PHP {payment['cash']:.2f}",
                      f"CHANGE : PHP {payment['change_amount']:.2f}"]
        lines.append(f"Paid   : {payment['paid_at'].replace('T', ' ')}")
    return "\n".join(lines)


def collected_today(service):
    """Return (total collected, number of receipts) for payments made today."""
    today = service.clock().date().isoformat()
    with service.db.connect() as conn:
        row = conn.execute(
            "SELECT COALESCE(SUM(total), 0), COUNT(*) FROM payments WHERE substr(paid_at, 1, 10) = ?",
            (today,)).fetchone()
    return float(row[0]), int(row[1])
