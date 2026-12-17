"""Automated tests. They run against an in-memory SQLite database through a tiny
adapter, so no MySQL server is needed:   python -m unittest discover -s tests -v
"""
import os
import sqlite3
import sys
import unittest
from datetime import date, timedelta
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from customer import Customer          # noqa: E402
from database import DatabaseManager   # noqa: E402
from payment import Payment            # noqa: E402
from report import ReportGenerator     # noqa: E402
from reservation import Reservation    # noqa: E402
from room import Room                  # noqa: E402
from user import User                  # noqa: E402
from utils import NotFoundError, ValidationError, format_table  # noqa: E402

sqlite3.register_adapter(Decimal, str)
sqlite3.register_adapter(date, lambda d: d.isoformat())

SQLITE_SCHEMA = """
CREATE TABLE users (user_id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL, salt TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'Receptionist');
CREATE TABLE customers (customer_id INTEGER PRIMARY KEY AUTOINCREMENT, first_name TEXT NOT NULL,
  last_name TEXT NOT NULL, email TEXT UNIQUE NOT NULL, phone TEXT NOT NULL, address TEXT);
CREATE TABLE rooms (room_id INTEGER PRIMARY KEY AUTOINCREMENT, room_number TEXT UNIQUE NOT NULL,
  room_type TEXT NOT NULL, price_per_night NUMERIC NOT NULL CHECK (price_per_night > 0),
  capacity INTEGER NOT NULL CHECK (capacity > 0), status TEXT NOT NULL DEFAULT 'Available');
CREATE TABLE reservations (reservation_id INTEGER PRIMARY KEY AUTOINCREMENT,
  customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
  room_id INTEGER NOT NULL REFERENCES rooms(room_id),
  check_in_date TEXT NOT NULL, check_out_date TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'Pending', total_amount NUMERIC NOT NULL,
  CHECK (check_out_date > check_in_date));
CREATE TABLE payments (payment_id INTEGER PRIMARY KEY AUTOINCREMENT,
  reservation_id INTEGER NOT NULL REFERENCES reservations(reservation_id),
  amount NUMERIC NOT NULL CHECK (amount > 0), payment_date TEXT NOT NULL,
  method TEXT NOT NULL, payment_status TEXT NOT NULL DEFAULT 'Paid');
"""


class _Cursor:
    def __init__(self, cur): self._c = cur
    def execute(self, sql, params=()):
        self._c.execute(sql.replace("%s", "?").replace(" FOR UPDATE", ""), params)
    def fetchall(self): return self._c.fetchall()
    def close(self): self._c.close()
    @property
    def description(self): return self._c.description
    @property
    def lastrowid(self): return self._c.lastrowid


class SqliteAdapter:
    """Makes sqlite3 look like the bits of mysql.connector that DatabaseManager uses."""
    def __init__(self):
        self._c = sqlite3.connect(":memory:", isolation_level=None)   # autocommit
        self._c.execute("PRAGMA foreign_keys = ON")
        self._c.create_function("CONCAT", -1, lambda *a: "".join(str(x) for x in a))
        self._c.executescript(SQLITE_SCHEMA)
    def cursor(self): return _Cursor(self._c.cursor())
    def start_transaction(self): self._c.execute("BEGIN")
    def commit(self): self._c.execute("COMMIT")
    def rollback(self): self._c.execute("ROLLBACK")
    def close(self): self._c.close()


def day(offset):
    return date.today() + timedelta(days=offset)


class HotelTestCase(unittest.TestCase):
    def setUp(self):
        self.db = DatabaseManager(connection=SqliteAdapter(), error_types=(sqlite3.Error,))
        self.cust = self.make_customer("Ann", "Lee", "ann@example.com")
        self.room = self.make_room("101", "Single", "80.00")

    def make_customer(self, first, last, email, phone="+15550100001"):
        c = Customer(self.db, first, last, email, phone, "1 Main St")
        c.register()
        return c

    def make_room(self, number, rtype="Double", price="100.00", cap=2):
        r = Room(self.db, number, rtype, price, cap)
        r.add_room()
        return r

    def book(self, start, end, room=None, customer=None):
        res = Reservation(self.db, (customer or self.cust).customer_id,
                          (room or self.room).room_id, day(start), day(end))
        res.create_reservation()
        return res


class CustomerTests(HotelTestCase):
    def test_register_and_lookup(self):
        self.assertEqual(Customer.get(self.db, self.cust.customer_id).email, "ann@example.com")

    def test_email_normalised_and_unique(self):
        with self.assertRaises(ValidationError):
            self.make_customer("Bob", "Ray", "ANN@example.com")

    def test_validation(self):
        for bad in (Customer(self.db, "", "X", "x@example.com", "+15550100009"),
                    Customer(self.db, "A", "B", "not-an-email", "+15550100009"),
                    Customer(self.db, "A", "B", "ok@example.com", "abc")):
            with self.assertRaises(ValidationError):
                bad.register()

    def test_update_and_search(self):
        self.cust.last_name = "Smith"
        self.cust.update()
        self.assertEqual(Customer.search(self.db, "smi")[0].customer_id, self.cust.customer_id)

    def test_delete_blocked_when_reservations_exist(self):
        self.book(1, 3)
        with self.assertRaises(ValidationError):
            self.cust.delete()

    def test_delete_without_reservations(self):
        other = self.make_customer("Cy", "Dee", "cy@example.com")
        other.delete()
        with self.assertRaises(NotFoundError):
            Customer.get(self.db, other.customer_id)


class RoomTests(HotelTestCase):
    def test_validation(self):
        with self.assertRaises(ValidationError):
            Room(self.db, "102", "Single", "-5", 1).add_room()
        with self.assertRaises(ValidationError):
            Room(self.db, "101", "Single", "50", 1).add_room()      # duplicate number
        with self.assertRaises(ValidationError):
            Room(self.db, "103", "Single", "50", 0).add_room()

    def test_delete_blocked_with_history(self):
        self.book(1, 3)
        with self.assertRaises(ValidationError):
            self.room.delete_room()

    def test_maintenance_room_not_listed(self):
        self.room.status = "Maintenance"
        self.room.update_room()
        self.assertEqual(Room.find_available(self.db, day(1), day(2)), [])


class ReservationTests(HotelTestCase):
    def test_total_is_nights_times_price(self):
        res = self.book(2, 5)
        self.assertEqual(res.total_amount, Decimal("240.00"))
        self.assertEqual(res.status, "Pending")

    def test_overlapping_booking_rejected(self):
        self.book(2, 6)
        for start, end in ((3, 5), (1, 3), (5, 8), (1, 9), (2, 6)):
            with self.assertRaises(ValidationError, msg=f"{start}->{end}"):
                self.book(start, end)

    def test_back_to_back_stays_allowed(self):
        self.book(2, 4)
        self.book(4, 6)          # check-in on the previous guest's check-out day
        self.book(0 + 1, 2)      # ends the day the first one starts

    def test_cancelled_booking_frees_room(self):
        res = self.book(2, 6)
        res.cancel_reservation()
        self.book(2, 6)

    def test_bad_dates(self):
        with self.assertRaises(ValidationError):
            self.book(5, 5)
        with self.assertRaises(ValidationError):
            self.book(5, 3)
        with self.assertRaises(ValidationError):
            self.book(-3, 2)     # check-in in the past

    def test_unknown_customer_or_room(self):
        with self.assertRaises(NotFoundError):
            Reservation(self.db, 999, self.room.room_id, day(1), day(2)).create_reservation()
        with self.assertRaises(NotFoundError):
            Reservation(self.db, self.cust.customer_id, 999, day(1), day(2)).create_reservation()

    def test_update_excludes_itself_and_recalculates(self):
        res = self.book(2, 5)
        res.check_out = day(6)                  # extend: overlaps only with itself
        res.update_reservation()
        self.assertEqual(Reservation.get(self.db, res.reservation_id).total_amount,
                         Decimal("320.00"))

    def test_update_cannot_move_into_booked_dates(self):
        self.book(5, 8)
        res = self.book(1, 3)
        res.check_out = day(6)
        with self.assertRaises(ValidationError):
            res.update_reservation()

    def test_failed_create_leaves_no_row(self):
        self.book(2, 4)
        with self.assertRaises(ValidationError):
            self.book(3, 5)
        self.assertEqual(len(Reservation.list_all(self.db)), 1)

    def test_status_rules(self):
        res = self.book(2, 4)
        with self.assertRaises(ValidationError):
            res.complete()                      # still Pending
        res.cancel_reservation()
        with self.assertRaises(ValidationError):
            res.cancel_reservation()
        with self.assertRaises(ValidationError):
            res.update_reservation()

    def test_has_overlap_helper(self):
        self.book(2, 5)
        probe = Reservation(self.db, self.cust.customer_id, self.room.room_id, day(4), day(7))
        self.assertTrue(probe.has_overlap())


class PaymentTests(HotelTestCase):
    def test_payment_confirms_pending_reservation(self):
        res = self.book(2, 4)                   # total 160
        Payment(self.db, res.reservation_id, "50", "Cash").record_payment()
        self.assertEqual(Reservation.get(self.db, res.reservation_id).status, "Confirmed")
        self.assertEqual(Payment.total_paid(self.db, res.reservation_id), Decimal("50.00"))

    def test_overpayment_and_bad_amounts_rejected(self):
        res = self.book(2, 4)
        for amount in ("160.01", "0", "-5", "abc"):
            with self.assertRaises(ValidationError, msg=amount):
                Payment(self.db, res.reservation_id, amount, "Card").record_payment()

    def test_full_payment_then_balance_zero(self):
        res = self.book(2, 4)
        Payment(self.db, res.reservation_id, "100", "Card").record_payment()
        Payment(self.db, res.reservation_id, "60", "Cash").record_payment()
        res = Reservation.get(self.db, res.reservation_id)
        self.assertEqual(Payment.balance_due(self.db, res), Decimal("0.00"))

    def test_no_payment_on_cancelled_and_refund_status(self):
        res = self.book(2, 4)
        pay = Payment(self.db, res.reservation_id, "40", "Cash")
        pay.record_payment()
        res.cancel_reservation()
        pay.update_status("Refunded")
        self.assertEqual(Payment.total_paid(self.db, res.reservation_id), Decimal("0.00"))
        with self.assertRaises(ValidationError):
            Payment(self.db, res.reservation_id, "10", "Cash").record_payment()

    def test_unknown_reservation(self):
        with self.assertRaises(NotFoundError):
            Payment(self.db, 999, "10", "Cash").record_payment()

    def test_invalid_method(self):
        res = self.book(2, 4)
        with self.assertRaises(ValidationError):
            Payment(self.db, res.reservation_id, "10", "Bitcoin").record_payment()


class AvailabilityAndReportTests(HotelTestCase):
    def test_find_available_and_type_filter(self):
        double = self.make_room("201", "Double", "120.00")
        self.book(2, 5)                         # takes the single
        free = Room.find_available(self.db, day(3), day(4))
        self.assertEqual([r.room_number for r in free], ["201"])
        self.assertEqual(Room.find_available(self.db, day(3), day(4), "single"), [])
        self.assertEqual(len(Room.find_available(self.db, day(5), day(7))), 2)
        self.assertEqual(double.status, "Available")

    def test_find_available_rejects_bad_range(self):
        with self.assertRaises(ValidationError):
            Room.find_available(self.db, day(4), day(2))

    def test_reports(self):
        res = self.book(2, 4)
        Payment(self.db, res.reservation_id, "60", "Cash").record_payment()
        rep = ReportGenerator(self.db)
        row = rep.reservation_report()[0]
        self.assertEqual((row["Customer"], row["Room"], float(row["Paid"]), row["Balance"]),
                         ("Ann Lee", "101", 60.0, 100.0))
        self.assertEqual(len(rep.reservation_report(status="Confirmed")), 1)
        self.assertEqual(rep.reservation_report(status="Cancelled"), [])
        self.assertEqual(rep.available_rooms_report(day(2), day(4)), [])
        self.assertEqual(len(rep.available_rooms_report(day(4), day(6))), 1)
        self.assertEqual(len(rep.payment_report(start=day(0), end=day(1))), 1)
        self.assertEqual(rep.status_summary()[0]["Status"], "Confirmed")
        self.assertEqual(rep.revenue_summary()[0]["Status"], "Paid")
        self.assertIn("Ann Lee", format_table(rep.reservation_report()))


class UserTests(HotelTestCase):
    def test_login_and_roles(self):
        User.create(self.db, "boss", "secret1", "Admin")
        User.create(self.db, "desk", "secret2", "Receptionist")
        boss, desk = User.find(self.db, "boss"), User.find(self.db, "desk")
        self.assertFalse(boss.login("wrong"))
        self.assertFalse(boss.authorize("delete"))          # not logged in yet
        self.assertTrue(boss.login("secret1"))
        self.assertTrue(boss.authorize("delete") and boss.authorize("manage_users"))
        self.assertTrue(desk.login("secret2"))
        self.assertTrue(desk.authorize("write"))
        self.assertFalse(desk.authorize("delete"))
        desk.logout()
        self.assertFalse(desk.authorize("write"))

    def test_user_validation(self):
        with self.assertRaises(ValidationError):
            User.create(self.db, "x", "123", "Admin")
        User.create(self.db, "dup", "secret1")
        with self.assertRaises(ValidationError):
            User.create(self.db, "dup", "secret1")
        with self.assertRaises(NotFoundError):
            User.find(self.db, "ghost")

    def test_password_is_not_stored_in_plain_text(self):
        User.create(self.db, "hash", "secret1")
        row = self.db.query_one("SELECT * FROM users WHERE username = 'hash'")
        self.assertNotIn("secret1", row.values())
        self.assertEqual(len(row["password_hash"]), 64)


if __name__ == "__main__":
    unittest.main()
