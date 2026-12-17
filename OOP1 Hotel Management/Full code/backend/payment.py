"""Payment entity."""
from datetime import date
from decimal import Decimal

from reservation import Reservation
from utils import NotFoundError, ValidationError, to_date, to_money

PAYMENT_METHODS = ("Cash", "Card", "Mobile Money", "Bank Transfer")
PAYMENT_STATUSES = ("Paid", "Refunded")


class Payment:
    def __init__(self, db, reservation_id, amount, method="Cash", payment_date=None,
                 payment_status="Paid", payment_id=None):
        self.db = db
        self.payment_id, self.reservation_id = payment_id, reservation_id
        self.amount = to_money(amount)
        self.method = method
        self.payment_date = to_date(payment_date or date.today(), "Payment date")
        self.payment_status = payment_status

    def validate(self):
        if self.amount <= Decimal("0"):
            raise ValidationError("Payment amount must be greater than zero.")
        if self.method not in PAYMENT_METHODS:
            raise ValidationError(f"Method must be one of: {', '.join(PAYMENT_METHODS)}.")
        if self.payment_status not in PAYMENT_STATUSES:
            raise ValidationError(f"Status must be one of: {', '.join(PAYMENT_STATUSES)}.")

    def record_payment(self):
        """Save a payment; a first payment confirms a Pending reservation."""
        self.validate()
        with self.db.transaction():
            res = Reservation.get(self.db, self.reservation_id)
            if res.status == "Cancelled":
                raise ValidationError("Cannot take a payment for a cancelled reservation.")
            balance = self.balance_due(self.db, res)
            if self.payment_status == "Paid" and self.amount > balance:
                raise ValidationError(f"Payment exceeds the outstanding balance of {balance}.")
            self.payment_id = self.db.execute(
                "INSERT INTO payments (reservation_id, amount, payment_date, method, payment_status) "
                "VALUES (%s, %s, %s, %s, %s)",
                (self.reservation_id, self.amount, self.payment_date, self.method,
                 self.payment_status))
            if res.status == "Pending" and self.payment_status == "Paid":
                res.confirm()
        return self.payment_id

    def update_status(self, new_status):
        if new_status not in PAYMENT_STATUSES:
            raise ValidationError(f"Status must be one of: {', '.join(PAYMENT_STATUSES)}.")
        self.db.execute("UPDATE payments SET payment_status=%s WHERE payment_id=%s",
                        (new_status, self.payment_id))
        self.payment_status = new_status

    def to_row(self):
        return {"ID": self.payment_id, "Reservation": self.reservation_id, "Amount": self.amount,
                "Date": self.payment_date, "Method": self.method, "Status": self.payment_status}

    # -- lookups ----------------------------------------------------------
    @staticmethod
    def total_paid(db, reservation_id):
        row = db.query_one(
            "SELECT COALESCE(SUM(amount), 0) AS total FROM payments "
            "WHERE reservation_id = %s AND payment_status = 'Paid'", (reservation_id,))
        return to_money(row["total"])

    @classmethod
    def balance_due(cls, db, reservation):
        return reservation.total_amount - cls.total_paid(db, reservation.reservation_id)

    @classmethod
    def from_row(cls, db, r):
        return cls(db, r["reservation_id"], r["amount"], r["method"], r["payment_date"],
                   r["payment_status"], r["payment_id"])

    @classmethod
    def get_payment(cls, db, payment_id):
        row = db.query_one("SELECT * FROM payments WHERE payment_id = %s", (payment_id,))
        if not row:
            raise NotFoundError(f"Payment {payment_id} not found.")
        return cls.from_row(db, row)

    @classmethod
    def list_for_reservation(cls, db, reservation_id):
        return [cls.from_row(db, r) for r in db.query(
            "SELECT * FROM payments WHERE reservation_id = %s ORDER BY payment_date, payment_id",
            (reservation_id,))]
