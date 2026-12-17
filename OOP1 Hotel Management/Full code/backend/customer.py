"""Customer entity."""
from utils import EMAIL_RE, PHONE_RE, NotFoundError, ValidationError, require_text


class Customer:
    def __init__(self, db, first_name="", last_name="", email="", phone="",
                 address="", customer_id=None):
        self.db = db
        self.customer_id = customer_id
        self.first_name, self.last_name = first_name, last_name
        self.email, self.phone, self.address = email, phone, address

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    def __str__(self):
        return f"#{self.customer_id} {self.full_name} <{self.email}>"

    # -- validation -------------------------------------------------------
    def validate(self):
        self.first_name = require_text(self.first_name, "First name", 50)
        self.last_name = require_text(self.last_name, "Last name", 50)
        self.email = require_text(self.email, "Email", 100).lower()
        if not EMAIL_RE.match(self.email):
            raise ValidationError("Email address is not valid.")
        self.phone = require_text(self.phone, "Phone", 20)
        if not PHONE_RE.match(self.phone):
            raise ValidationError("Phone must contain 7-19 digits (optional leading +).")
        self.address = require_text(self.address, "Address", 255, required=False)
        taken = self.db.query_one(
            "SELECT customer_id FROM customers WHERE email = %s AND customer_id <> %s",
            (self.email, self.customer_id or 0))
        if taken:
            raise ValidationError("Another customer already uses this email address.")

    # -- CRUD -------------------------------------------------------------
    def register(self):
        self.validate()
        self.customer_id = self.db.execute(
            "INSERT INTO customers (first_name, last_name, email, phone, address) "
            "VALUES (%s, %s, %s, %s, %s)",
            (self.first_name, self.last_name, self.email, self.phone, self.address))
        return self.customer_id

    def update(self):
        if self.customer_id is None:
            raise ValidationError("Customer has not been registered yet.")
        self.validate()
        self.db.execute(
            "UPDATE customers SET first_name=%s, last_name=%s, email=%s, phone=%s, address=%s "
            "WHERE customer_id=%s",
            (self.first_name, self.last_name, self.email, self.phone, self.address,
             self.customer_id))

    def delete(self):
        row = self.db.query_one(
            "SELECT COUNT(*) AS n FROM reservations WHERE customer_id = %s", (self.customer_id,))
        if row and row["n"]:
            raise ValidationError(
                "This customer has reservations and cannot be deleted. Cancel them instead.")
        self.db.execute("DELETE FROM customers WHERE customer_id = %s", (self.customer_id,))

    def to_row(self):
        return {"ID": self.customer_id, "Name": self.full_name, "Email": self.email,
                "Phone": self.phone, "Address": self.address}

    # -- lookups ----------------------------------------------------------
    @classmethod
    def from_row(cls, db, r):
        return cls(db, r["first_name"], r["last_name"], r["email"], r["phone"],
                   r["address"] or "", r["customer_id"])

    @classmethod
    def get(cls, db, customer_id):
        row = db.query_one("SELECT * FROM customers WHERE customer_id = %s", (customer_id,))
        if not row:
            raise NotFoundError(f"Customer {customer_id} not found.")
        return cls.from_row(db, row)

    @classmethod
    def list_all(cls, db):
        return [cls.from_row(db, r) for r in
                db.query("SELECT * FROM customers ORDER BY last_name, first_name")]

    @classmethod
    def search(cls, db, term):
        like = f"%{term.strip()}%"
        rows = db.query(
            "SELECT * FROM customers WHERE first_name LIKE %s OR last_name LIKE %s "
            "OR email LIKE %s OR phone LIKE %s ORDER BY last_name, first_name",
            (like, like, like, like))
        return [cls.from_row(db, r) for r in rows]
