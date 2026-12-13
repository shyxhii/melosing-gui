"""models.py - MeloSing classes."""
from datetime import datetime, timedelta


class Room:
    def __init__(self, name, min_pax, max_pax, rate):
        self.name = name
        self.min_pax = min_pax  # recommended only, not enforced
        self.max_pax = max_pax
        self.rate = rate

    def get_details(self):
        return (f"{self.name}: ideal {self.min_pax}-{self.max_pax} guests, "
                f"max {self.max_pax}, PHP {self.rate}/hr")


class StandardRoom(Room):
    """Inherits everything from Room."""


class PartyRoom(Room):
    def get_details(self):  # polymorphism
        return "Party room - " + super().get_details()


class Reservation:
    def __init__(self, id, customer, pax, room_name, start_time, booked_minutes,
                 extended_minutes=0, status="Reserved", actual_start=None, created_at=None):
        self.id = id
        self.customer = customer
        self.pax = pax
        self.room_name = room_name
        self.start_time = datetime.fromisoformat(start_time)
        self.booked_minutes = booked_minutes
        self.extended_minutes = extended_minutes
        self.__status = status  # encapsulation
        self.actual_start = actual_start
        self.created_at = created_at

    @property
    def code(self):
        return f"R{self.id:03d}"

    @property
    def status(self):
        return self.__status

    @property
    def total_minutes(self):
        return self.booked_minutes + self.extended_minutes

    @property
    def end_time(self):
        return self.start_time + timedelta(minutes=self.total_minutes)

    def seconds_left(self, now):
        return max(0, int((self.end_time - now).total_seconds()))
