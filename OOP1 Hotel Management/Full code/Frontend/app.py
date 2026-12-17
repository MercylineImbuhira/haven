import os
import sys
from datetime import date

from flask import Flask, flash, g, redirect, render_template, request, url_for

# ==================================================
# 1. PROJECT FOLDER LOCATIONS (Case-safe)
# ==================================================
FRONTEND_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(FRONTEND_DIR)
BACKEND_DIR = os.path.join(BASE_DIR, "backend")
if not os.path.isdir(BACKEND_DIR):
    BACKEND_DIR = os.path.join(BASE_DIR, "Backend")

if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

# ==================================================
# 2. IMPORT EXISTING OOP BACKEND CLASSES
# ==================================================
import config
from customer import Customer
from database import DatabaseManager
from payment import PAYMENT_METHODS, PAYMENT_STATUSES, Payment
from report import ReportGenerator
from reservation import RESERVATION_STATUSES, Reservation
from room import ROOM_STATUSES, ROOM_TYPES, Room
from user import ROLES, User
from utils import HotelError

# ==================================================
# 3. FLASK CONFIGURATION
# ==================================================
app = Flask(
    __name__,
    template_folder=FRONTEND_DIR,
    static_folder=FRONTEND_DIR,
    static_url_path="/static",
)
app.secret_key = os.environ.get("SECRET_KEY", "hotel-management-development-key")


# ==================================================
# 4. DATABASE CONNECTION MANAGEMENT
# ==================================================
def get_db():
    if "db" not in g:
        db = DatabaseManager(**config.DB_CONFIG)
        db.connect()
        g.db = db
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


# ==================================================
# 5. PUBLIC ONLINE CUSTOMER REGISTRATION PORTAL
# ==================================================
@app.route("/register", methods=["GET", "POST"])
def register_online():
    db = get_db()
    available_rooms = [r for r in Room.list_all(db) if r.status == "Available"]

    if request.method == "POST":
        try:
            cust = Customer(
                db,
                first_name=request.form.get("first_name", ""),
                last_name=request.form.get("last_name", ""),
                email=request.form.get("email", ""),
                phone=request.form.get("phone", ""),
                address=request.form.get("address", ""),
            )
            cust_id = cust.register()

            # Optional instant room reservation during online registration
            room_id = request.form.get("room_id", "").strip()
            check_in = request.form.get("check_in", "").strip()
            check_out = request.form.get("check_out", "").strip()

            if room_id and check_in and check_out:
                res = Reservation(db, cust_id, int(room_id), check_in, check_out)
                res_id = res.create_reservation()
                flash(
                    f"Welcome, {cust.full_name}! Your customer account (#{cust_id}) and "
                    f"reservation (#{res_id}) have been saved.",
                    "success",
                )
            else:
                flash(
                    f"Registration successful! Welcome, {cust.full_name} (Customer ID #{cust_id}).",
                    "success",
                )
            return redirect(url_for("register_online"))
        except (HotelError, ValueError) as exc:
            flash(str(exc), "error")

    return render_template(
        "register.html",
        rooms=available_rooms,
        today=date.today().isoformat(),
        form_data=request.form,
    )


# ==================================================
# 6. DASHBOARD / HOME PAGE
# ==================================================
@app.route("/")
def index():
    db = get_db()
    all_rooms = Room.list_all(db)
    available_rooms = [r for r in all_rooms if r.status == "Available"]
    all_reservations = Reservation.list_all(db)
    all_customers = Customer.list_all(db)

    reports = ReportGenerator(db)
    recent_reservations = reports.reservation_report()[:5]

    return render_template(
        "index.html",
        total_rooms=len(all_rooms),
        available_rooms=len(available_rooms),
        total_reservations=len(all_reservations),
        total_customers=len(all_customers),
        recent_reservations=recent_reservations,
    )


# ==================================================
# 7. CUSTOMERS PAGE (List, Search, Add, Edit, Delete)
# ==================================================
@app.route("/customers", methods=["GET", "POST"])
def customers():
    db = get_db()

    if request.method == "POST":
        action = request.form.get("action")
        try:
            if action == "add":
                cust = Customer(
                    db,
                    first_name=request.form.get("first_name", ""),
                    last_name=request.form.get("last_name", ""),
                    email=request.form.get("email", ""),
                    phone=request.form.get("phone", ""),
                    address=request.form.get("address", ""),
                )
                cust.register()
                flash(f"Customer {cust.full_name} registered successfully.", "success")

            elif action == "edit":
                cust = Customer.get(db, int(request.form.get("customer_id")))
                cust.first_name = request.form.get("first_name", "")
                cust.last_name = request.form.get("last_name", "")
                cust.email = request.form.get("email", "")
                cust.phone = request.form.get("phone", "")
                cust.address = request.form.get("address", "")
                cust.update()
                flash(f"Customer #{cust.customer_id} updated.", "success")

            elif action == "delete":
                cust = Customer.get(db, int(request.form.get("customer_id")))
                cust.delete()
                flash(f"Customer {cust.full_name} deleted.", "success")

        except (HotelError, ValueError) as exc:
            flash(str(exc), "error")
        return redirect(url_for("customers"))

    search_term = request.args.get("q", "").strip()
    customer_list = Customer.search(db, search_term) if search_term else Customer.list_all(db)
    return render_template("customers.html", customers=customer_list, search_term=search_term)


# ==================================================
# 8. ROOMS PAGE (List, Add, Edit, Delete)
# ==================================================
@app.route("/rooms", methods=["GET", "POST"])
def rooms():
    db = get_db()

    if request.method == "POST":
        action = request.form.get("action")
        try:
            if action == "add":
                room = Room(
                    db,
                    room_number=request.form.get("room_number", ""),
                    room_type=request.form.get("room_type", ""),
                    price_per_night=request.form.get("price_per_night", 0),
                    capacity=request.form.get("capacity", 1),
                    status=request.form.get("status", "Available"),
                )
                room.add_room()
                flash(f"Room {room.room_number} added.", "success")

            elif action == "edit":
                room = Room.get(db, int(request.form.get("room_id")))
                room.room_number = request.form.get("room_number", "")
                room.room_type = request.form.get("room_type", "")
                room.price_per_night = request.form.get("price_per_night", 0)
                room.capacity = request.form.get("capacity", 1)
                room.status = request.form.get("status", "Available")
                room.update_room()
                flash(f"Room {room.room_number} updated.", "success")

            elif action == "delete":
                room = Room.get(db, int(request.form.get("room_id")))
                room.delete_room()
                flash(f"Room {room.room_number} deleted.", "success")

        except (HotelError, ValueError) as exc:
            flash(str(exc), "error")
        return redirect(url_for("rooms"))

    return render_template(
        "rooms.html",
        rooms=Room.list_all(db),
        room_types=ROOM_TYPES,
        room_statuses=ROOM_STATUSES,
    )


# ==================================================
# 9. RESERVATIONS PAGE (List, Create, Status Actions)
# ==================================================
@app.route("/reservations", methods=["GET", "POST"])
def reservations():
    db = get_db()

    if request.method == "POST":
        action = request.form.get("action")
        try:
            if action == "create":
                res = Reservation(
                    db,
                    customer_id=int(request.form.get("customer_id")),
                    room_id=int(request.form.get("room_id")),
                    check_in=request.form.get("check_in", ""),
                    check_out=request.form.get("check_out", ""),
                )
                res.create_reservation()
                flash(
                    f"Reservation #{res.reservation_id} created (Total: ${res.total_amount}).",
                    "success",
                )

            elif action == "confirm":
                res = Reservation.get(db, int(request.form.get("reservation_id")))
                res.confirm()
                flash(f"Reservation #{res.reservation_id} confirmed.", "success")

            elif action == "complete":
                res = Reservation.get(db, int(request.form.get("reservation_id")))
                res.complete()
                flash(f"Reservation #{res.reservation_id} marked Completed.", "success")

            elif action == "cancel":
                res = Reservation.get(db, int(request.form.get("reservation_id")))
                res.cancel_reservation()
                flash(f"Reservation #{res.reservation_id} cancelled.", "success")
        except (HotelError, ValueError) as exc:
            flash(str(exc), "error")
            return redirect(url_for("reservations"))
    reports = ReportGenerator(db)
    res_rows = reports.reservation_report()
    customers_list = Customer.list_all(db)
    rooms_list = [r for r in Room.list_all(db) if r.status == "Available"]
    return render_template(
        "reservations.html",
        reservations=res_rows,
        customers=customers_list,
        rooms=rooms_list,
        today=date.today().isoformat(),
    )

# ==================================================
# 10. PAYMENTS PAGE (List, Record, Refund)
# ==================================================

@app.route("/payments", methods=["GET", "POST"])
def payments():
    db = get_db()
    if request.method == "POST":
        action = request.form.get("action")
        try:
            if action == "record":
                pay = Payment(
                    db,
                    reservation_id=int(request.form.get("reservation_id")),
                    amount=request.form.get("amount", 0),
                    method=request.form.get("method", "Cash"),
                    payment_date=request.form.get("payment_date") or date.today().isoformat(),
                )
                pay.record_payment()
                flash(f"Payment #{pay.payment_id} recorded (${pay.amount}).", "success")
            elif action == "refund":
                pay = Payment.get_payment(db, int(request.form.get("payment_id")))
                pay.update_status("Refunded")
                flash(f"Payment #{pay.payment_id} marked Refunded.", "success")
        except (HotelError, ValueError) as exc:
            flash(str(exc), "error")
        return redirect(url_for("payments"))

    reports = ReportGenerator(db)
    payment_rows = reports.payment_report()
    open_reservations = [
        r
        for r in reports.reservation_report()
        if r["Status"] in ("Pending", "Confirmed") and r["Balance"] > 0
    ]
    return render_template(
        "payments.html",
        payments=payment_rows,
        open_reservations=open_reservations,
        methods=PAYMENT_METHODS,
        today=date.today().isoformat(),
    )


# ==================================================
# 11. REPORTS PAGE
# ==================================================

@app.route("/reports")
def reports():
    db = get_db()
    rep = ReportGenerator(db)
    report_type = request.args.get("type", "reservations")
    res_rows = rep.reservation_report()
    pay_rows = rep.payment_report()
    status_summary = rep.status_summary()
    revenue_summary = rep.revenue_summary()
    check_in = request.args.get("check_in", "")
    check_out = request.args.get("check_out", "")
    avail_rooms = []
    if check_in and check_out:
        try:
            avail_rooms = rep.available_rooms_report(check_in, check_out)
        except HotelError as exc:
            flash(str(exc), "error")
    return render_template(
        "reports.html",
        report_type=report_type,
        res_rows=res_rows,
        pay_rows=pay_rows,
        status_summary=status_summary,
        revenue_summary=revenue_summary,
        avail_rooms=avail_rooms,
        check_in=check_in,
        check_out=check_out,
    )


# ==================================================
# 12. USERS PAGE (Staff Accounts)
# ==================================================

@app.route("/users", methods=["GET", "POST"])
def users():
    db = get_db()
    if request.method == "POST":
        action = request.form.get("action")
        try:
            if action == "create":
                User.create(
                    db,
                    username=request.form.get("username", ""),
                    password=request.form.get("password", ""),
                    role=request.form.get("role", "Receptionist"),
                )
                flash("Staff user created successfully.", "success")
            elif action == "delete":
                uid = int(request.form.get("user_id"))
                if User.count(db) <= 1:
                    flash("Cannot delete the last remaining staff account.", "error")
                else:
                    db.execute("DELETE FROM users WHERE user_id = %s", (uid,))
                    flash("Staff user deleted.", "success")
        except (HotelError, ValueError) as exc:
            flash(str(exc), "error")
        return redirect(url_for("users"))
    staff_users = db.query("SELECT user_id, username, role FROM users ORDER BY user_id")
    return render_template("users.html", users=staff_users, roles=ROLES)


# ==================================================
# 13. DATABASE CONNECTION TEST
# ==================================================

@app.route("/test-db")
def test_db():
    try:
        db = get_db()
        db.query("SELECT 1")
        return "Successfully connected to the Hotel Management Database!"
    except Exception:
        app.logger.exception("Database connection failed")
        return "Database connection failed. Check the Flask terminal for details.", 500


@app.errorhandler(404)
def page_not_found(error):
    return render_template(
        "index.html",
        total_rooms="—",
        available_rooms="—",
        total_reservations="—",
        total_customers="—",
        recent_reservations=[],
    ), 404


if __name__ == "__main__":
    print("==========================================")
    print(" HOTEL ROOM RESERVATION MANAGEMENT SYSTEM")
    print("==========================================")
    print("Admin Portal : 127.0.0.1:5000")
    print("Guest Signup : 127.0.0.1:5000/register")
    app.run(host="127.0.0.1", port=5000, debug=True, use_reloader=False)