"""ReportGenerator: SQL reports over reservations, rooms and payments."""
from room import BLOCKING_STATUSES
from utils import ValidationError, to_date


class ReportGenerator:
    def __init__(self, db):
        self.db = db

    def reservation_report(self, status=None, start=None, end=None):
        """Reservations with customer, room, amount paid and balance."""
        sql = ("SELECT v.reservation_id AS ID, CONCAT(c.first_name, ' ', c.last_name) AS Customer, "
               "r.room_number AS Room, r.room_type AS Type, v.check_in_date AS CheckIn, "
               "v.check_out_date AS CheckOut, v.status AS Status, v.total_amount AS Total, "
               "COALESCE((SELECT SUM(p.amount) FROM payments p WHERE p.reservation_id = v.reservation_id "
               "AND p.payment_status = 'Paid'), 0) AS Paid "
               "FROM reservations v JOIN customers c ON c.customer_id = v.customer_id "
               "JOIN rooms r ON r.room_id = v.room_id WHERE 1 = 1")
        params = []
        if status:
            sql += " AND v.status = %s"
            params.append(status)
        if start:
            sql += " AND v.check_in_date >= %s"
            params.append(to_date(start, "Start date"))
        if end:
            sql += " AND v.check_in_date <= %s"
            params.append(to_date(end, "End date"))
        sql += " ORDER BY v.check_in_date, v.reservation_id"
        rows = self.db.query(sql, params)
        for row in rows:
            row["Balance"] = round(float(row["Total"]) - float(row["Paid"]), 2)
        return rows

    def available_rooms_report(self, check_in, check_out, room_type=None):
        check_in, check_out = to_date(check_in, "Check-in"), to_date(check_out, "Check-out")
        if check_out <= check_in:
            raise ValidationError("Check-out date must be after check-in date.")
        sql = ("SELECT r.room_number AS Room, r.room_type AS Type, r.capacity AS Capacity, "
               "r.price_per_night AS PricePerNight FROM rooms r WHERE r.status = 'Available' "
               "AND NOT EXISTS (SELECT 1 FROM reservations v WHERE v.room_id = r.room_id "
               f"AND v.status IN {BLOCKING_STATUSES} "
               "AND v.check_in_date < %s AND v.check_out_date > %s)")
        params = [check_out, check_in]
        if room_type:
            sql += " AND r.room_type = %s"
            params.append(room_type.strip().title())
        return self.db.query(sql + " ORDER BY r.room_number", params)

    def payment_report(self, start=None, end=None):
        sql = ("SELECT p.payment_id AS ID, p.reservation_id AS Reservation, "
               "CONCAT(c.first_name, ' ', c.last_name) AS Customer, p.amount AS Amount, "
               "p.payment_date AS Date, p.method AS Method, p.payment_status AS Status "
               "FROM payments p JOIN reservations v ON v.reservation_id = p.reservation_id "
               "JOIN customers c ON c.customer_id = v.customer_id WHERE 1 = 1")
        params = []
        if start:
            sql += " AND p.payment_date >= %s"
            params.append(to_date(start, "Start date"))
        if end:
            sql += " AND p.payment_date <= %s"
            params.append(to_date(end, "End date"))
        return self.db.query(sql + " ORDER BY p.payment_date, p.payment_id", params)

    def status_summary(self):
        return self.db.query(
            "SELECT status AS Status, COUNT(*) AS Reservations, SUM(total_amount) AS TotalValue "
            "FROM reservations GROUP BY status ORDER BY status")

    def revenue_summary(self):
        return self.db.query(
            "SELECT payment_status AS Status, COUNT(*) AS Payments, SUM(amount) AS Amount "
            "FROM payments GROUP BY payment_status ORDER BY payment_status")
