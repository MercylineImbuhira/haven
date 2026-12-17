"""Room entity."""
from utils import NotFoundError, ValidationError, require_text, to_date, to_money
from decimal import Decimal

ROOM_STATUSES = ("Available", "Maintenance")
ROOM_TYPES = ("Single", "Double", "Suite", "Deluxe")
BLOCKING_STATUSES = "('Pending', 'Confirmed')"   # reservations that hold a room


class Room:
    def __init__(self, db, room_number="", room_type="", price_per_night=0,
                 capacity=1, status="Available", room_id=None):
        self.db = db
        self.room_id = room_id
        self.room_number, self.room_type = room_number, room_type
        self.price_per_night, self.capacity, self.status = price_per_night, capacity, status

    def __str__(self):
        return f"Room {self.room_number} ({self.room_type}, {self.price_per_night}/night)"

    def validate(self):
        self.room_number = require_text(self.room_number, "Room number", 10)
        self.room_type = require_text(self.room_type, "Room type", 30).title()
        self.price_per_night = to_money(self.price_per_night, "Price per night")
        if self.price_per_night <= Decimal("0"):
            raise ValidationError("Price per night must be greater than zero.")
        try:
            self.capacity = int(self.capacity)
        except (TypeError, ValueError):
            raise ValidationError("Capacity must be a whole number.") from None
        if self.capacity < 1:
            raise ValidationError("Capacity must be at least 1.")
        if self.status not in ROOM_STATUSES:
            raise ValidationError(f"Status must be one of: {', '.join(ROOM_STATUSES)}.")
        taken = self.db.query_one(
            "SELECT room_id FROM rooms WHERE room_number = %s AND room_id <> %s",
            (self.room_number, self.room_id or 0))
        if taken:
            raise ValidationError(f"Room number {self.room_number} already exists.")

    def add_room(self):
        self.validate()
        self.room_id = self.db.execute(
            "INSERT INTO rooms (room_number, room_type, price_per_night, capacity, status) "
            "VALUES (%s, %s, %s, %s, %s)",
            (self.room_number, self.room_type, self.price_per_night, self.capacity, self.status))
        return self.room_id

    def update_room(self):
        if self.room_id is None:
            raise ValidationError("Room has not been added yet.")
        self.validate()
        self.db.execute(
            "UPDATE rooms SET room_number=%s, room_type=%s, price_per_night=%s, capacity=%s, "
            "status=%s WHERE room_id=%s",
            (self.room_number, self.room_type, self.price_per_night, self.capacity,
             self.status, self.room_id))

    def delete_room(self):
        row = self.db.query_one(
            "SELECT COUNT(*) AS n FROM reservations WHERE room_id = %s", (self.room_id,))
        if row and row["n"]:
            raise ValidationError(
                "This room has reservation history and cannot be deleted. "
                "Set its status to Maintenance instead.")
        self.db.execute("DELETE FROM rooms WHERE room_id = %s", (self.room_id,))

    # -- availability -----------------------------------------------------
    def has_conflicting_booking(self, check_in, check_out, exclude_reservation_id=None):
        """True if a Pending/Confirmed reservation overlaps [check_in, check_out).

        Two stays overlap when existing_in < new_out AND existing_out > new_in,
        so a guest may check in on the day another checks out.
        """
        check_in, check_out = to_date(check_in, "Check-in"), to_date(check_out, "Check-out")
        row = self.db.query_one(
            "SELECT COUNT(*) AS n FROM reservations WHERE room_id = %s "
            f"AND status IN {BLOCKING_STATUSES} AND check_in_date < %s AND check_out_date > %s "
            "AND reservation_id <> %s",
            (self.room_id, check_out, check_in, exclude_reservation_id or 0))
        return bool(row and row["n"])

    def is_available(self, check_in, check_out, exclude_reservation_id=None):
        return (self.status == "Available"
                and not self.has_conflicting_booking(check_in, check_out, exclude_reservation_id))

    def to_row(self):
        return {"ID": self.room_id, "Number": self.room_number, "Type": self.room_type,
                "Price/night": self.price_per_night, "Capacity": self.capacity,
                "Status": self.status}

    # -- lookups ----------------------------------------------------------
    @classmethod
    def from_row(cls, db, r):
        return cls(db, r["room_number"], r["room_type"], to_money(r["price_per_night"]),
                   r["capacity"], r["status"], r["room_id"])

    @classmethod
    def get(cls, db, room_id, for_update=False):
        sql = "SELECT * FROM rooms WHERE room_id = %s" + (" FOR UPDATE" if for_update else "")
        row = db.query_one(sql, (room_id,))
        if not row:
            raise NotFoundError(f"Room {room_id} not found.")
        return cls.from_row(db, row)

    @classmethod
    def list_all(cls, db):
        return [cls.from_row(db, r) for r in db.query("SELECT * FROM rooms ORDER BY room_number")]

    @classmethod
    def find_available(cls, db, check_in, check_out, room_type=None):
        check_in, check_out = to_date(check_in, "Check-in"), to_date(check_out, "Check-out")
        if check_out <= check_in:
            raise ValidationError("Check-out date must be after check-in date.")
        sql = ("SELECT r.* FROM rooms r WHERE r.status = 'Available' "
               "AND NOT EXISTS (SELECT 1 FROM reservations v WHERE v.room_id = r.room_id "
               f"AND v.status IN {BLOCKING_STATUSES} "
               "AND v.check_in_date < %s AND v.check_out_date > %s)")
        params = [check_out, check_in]
        if room_type:
            sql += " AND r.room_type = %s"
            params.append(room_type.strip().title())
        sql += " ORDER BY r.room_number"
        return [cls.from_row(db, r) for r in db.query(sql, params)]
