"""Reservation entity: the heart of the system (overlap prevention lives here)."""
from customer import Customer
from room import Room
from utils import NotFoundError, ValidationError, to_date, to_money

RESERVATION_STATUSES = ("Pending", "Confirmed", "Cancelled", "Completed")
OPEN_STATUSES = ("Pending", "Confirmed")


class Reservation:
    def __init__(self, db, customer_id, room_id, check_in, check_out,
                 status="Pending", total_amount=None, reservation_id=None):
        self.db = db
        self.reservation_id = reservation_id
        self.customer_id, self.room_id = customer_id, room_id
        self.check_in = to_date(check_in, "Check-in date")
        self.check_out = to_date(check_out, "Check-out date")
        self.status, self.total_amount = status, total_amount

    @property
    def nights(self):
        return (self.check_out - self.check_in).days

    def __str__(self):
        return (f"Reservation #{self.reservation_id}: customer {self.customer_id}, "
                f"room {self.room_id}, {self.check_in} -> {self.check_out} [{self.status}]")

    def validate(self):
        if self.check_out <= self.check_in:
            raise ValidationError("Check-out date must be after check-in date.")
        if self.reservation_id is None and self.check_in < self._today():
            raise ValidationError("Check-in date cannot be in the past.")

    @staticmethod
    def _today():
        from datetime import date
        return date.today()

    def calculate_total(self, room=None):
        room = room or Room.get(self.db, self.room_id)
        return room.price_per_night * self.nights

    def has_overlap(self):
        """True if another open reservation already holds this room on these dates."""
        room = Room.get(self.db, self.room_id)
        return room.has_conflicting_booking(self.check_in, self.check_out, self.reservation_id)

    # -- operations -------------------------------------------------------
    def create_reservation(self):
        self.validate()
        with self.db.transaction():
            room = Room.get(self.db, self.room_id, for_update=True)   # lock: no double booking
            Customer.get(self.db, self.customer_id)                   # must exist
            self._check_room_can_be_booked(room)
            self.total_amount = self.calculate_total(room)
            self.status = "Pending"
            self.reservation_id = self.db.execute(
                "INSERT INTO reservations (customer_id, room_id, check_in_date, check_out_date, "
                "status, total_amount) VALUES (%s, %s, %s, %s, %s, %s)",
                (self.customer_id, self.room_id, self.check_in, self.check_out,
                 self.status, self.total_amount))
        return self.reservation_id

    def update_reservation(self):
        """Persist changed dates / room. Re-runs the overlap check, excluding itself."""
        if self.reservation_id is None:
            raise ValidationError("Reservation has not been created yet.")
        if self.status not in OPEN_STATUSES:
            raise ValidationError(f"A {self.status} reservation cannot be changed.")
        self.validate()
        with self.db.transaction():
            room = Room.get(self.db, self.room_id, for_update=True)
            self._check_room_can_be_booked(room)
            self.total_amount = self.calculate_total(room)
            self.db.execute(
                "UPDATE reservations SET room_id=%s, check_in_date=%s, check_out_date=%s, "
                "total_amount=%s WHERE reservation_id=%s",
                (self.room_id, self.check_in, self.check_out, self.total_amount,
                 self.reservation_id))

    def cancel_reservation(self):
        if self.status not in OPEN_STATUSES:
            raise ValidationError(f"A {self.status} reservation cannot be cancelled.")
        self._set_status("Cancelled")

    def confirm(self):
        if self.status != "Pending":
            raise ValidationError("Only Pending reservations can be confirmed.")
        self._set_status("Confirmed")

    def complete(self):
        if self.status != "Confirmed":
            raise ValidationError("Only Confirmed reservations can be completed.")
        self._set_status("Completed")

    def _set_status(self, status):
        self.db.execute("UPDATE reservations SET status=%s WHERE reservation_id=%s",
                        (status, self.reservation_id))
        self.status = status

    def _check_room_can_be_booked(self, room):
        if room.status != "Available":
            raise ValidationError(f"Room {room.room_number} is not available for booking "
                                  f"(status: {room.status}).")
        if room.has_conflicting_booking(self.check_in, self.check_out, self.reservation_id):
            raise ValidationError(
                f"Room {room.room_number} is already booked for some of those dates.")

    def to_row(self):
        return {"ID": self.reservation_id, "Customer": self.customer_id, "Room": self.room_id,
                "Check-in": self.check_in, "Check-out": self.check_out,
                "Nights": self.nights, "Total": self.total_amount, "Status": self.status}

    # -- lookups ----------------------------------------------------------
    @classmethod
    def from_row(cls, db, r):
        return cls(db, r["customer_id"], r["room_id"], r["check_in_date"], r["check_out_date"],
                   r["status"], to_money(r["total_amount"]), r["reservation_id"])

    @classmethod
    def get(cls, db, reservation_id):
        row = db.query_one("SELECT * FROM reservations WHERE reservation_id = %s",
                           (reservation_id,))
        if not row:
            raise NotFoundError(f"Reservation {reservation_id} not found.")
        return cls.from_row(db, row)

    @classmethod
    def list_all(cls, db, status=None):
        if status:
            rows = db.query("SELECT * FROM reservations WHERE status = %s "
                            "ORDER BY check_in_date", (status,))
        else:
            rows = db.query("SELECT * FROM reservations ORDER BY check_in_date")
        return [cls.from_row(db, r) for r in rows]
