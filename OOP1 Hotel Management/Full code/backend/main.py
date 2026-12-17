"""Hotel Room Reservation Management System -- console user interface.

Run:  python main.py
"""
import getpass
import sys
from datetime import date

import config
from customer import Customer
from database import DatabaseManager
from payment import PAYMENT_METHODS, PAYMENT_STATUSES, Payment
from report import ReportGenerator
from reservation import RESERVATION_STATUSES, Reservation
from room import ROOM_STATUSES, ROOM_TYPES, Room
from user import ROLES, User
from utils import HotelError, ValidationError, export_csv, format_table, to_date


# ----------------------------------------------------------------- input helpers
def ask(prompt, default=None):
    suffix = f" [{default}]" if default not in (None, "") else ""
    value = input(f"{prompt}{suffix}: ").strip()
    return value if value else (default if default is not None else "")


def ask_int(prompt, default=None):
    raw = ask(prompt, default)
    try:
        return int(raw)
    except (TypeError, ValueError):
        raise ValidationError(f"{prompt} must be a whole number.") from None


def ask_choice(prompt, options, default=None):
    value = ask(f"{prompt} ({'/'.join(options)})", default)
    match = next((o for o in options if o.lower() == value.lower()), None)
    if not match:
        raise ValidationError(f"Please choose one of: {', '.join(options)}.")
    return match


def menu(title, items):
    print(f"\n=== {title} ===")
    for key, label in items:
        print(f"  {key}. {label}")
    return input("Choose: ").strip()


def show(rows, columns=None):
    print(format_table(rows, columns))


# ----------------------------------------------------------------- application
class App:
    def __init__(self, db):
        self.db = db
        self.user = None
        self.reports = ReportGenerator(db)

    # -- start-up / login --------------------------------------------------
    def first_run_setup(self):
        if User.count(self.db):
            return
        print("No staff accounts exist yet. Create the first administrator.")
        while True:
            try:
                name = ask("Admin username", "admin")
                pw = getpass.getpass("Admin password (min 6 chars): ")
                User.create(self.db, name, pw, "Admin")
                print("Administrator created.")
                return
            except HotelError as exc:
                print(f"Error: {exc}")

    def login(self):
        for _ in range(3):
            try:
                user = User.find(self.db, input("Username: "))
                if user.login(getpass.getpass("Password: ")):
                    self.user = user
                    print(f"Welcome, {user.username} ({user.role}).")
                    return True
            except HotelError:
                pass
            print("Invalid username or password.")
        return False

    def need(self, permission):
        if not self.user.authorize(permission):
            raise ValidationError("You are not authorised to do that.")

    def run(self):
        self.first_run_setup()
        if not self.login():
            print("Too many failed attempts.")
            return
        handlers = {"1": self.customers_menu, "2": self.rooms_menu, "3": self.reservations_menu,
                    "4": self.payments_menu, "5": self.reports_menu, "6": self.users_menu}
        while True:
            choice = menu("MAIN MENU", [("1", "Customers"), ("2", "Rooms"), ("3", "Reservations"),
                                        ("4", "Payments"), ("5", "Reports"),
                                        ("6", "Staff users (admin)"), ("0", "Logout / Exit")])
            if choice == "0":
                self.user.logout()
                print("Goodbye.")
                return
            handler = handlers.get(choice)
            if not handler:
                print("Invalid choice.")
                continue
            try:
                handler()
            except HotelError as exc:
                print(f"Error: {exc}")
            except (KeyboardInterrupt, EOFError):
                print("\nCancelled.")

    # -- customers ---------------------------------------------------------
    def customers_menu(self):
        while True:
            c = menu("CUSTOMERS", [("1", "Register customer"), ("2", "List all"),
                                   ("3", "Search"), ("4", "Update"), ("5", "Delete"),
                                   ("0", "Back")])
            try:
                if c == "0":
                    return
                elif c == "1":
                    self.register_customer()
                elif c == "2":
                    show([x.to_row() for x in Customer.list_all(self.db)])
                elif c == "3":
                    show([x.to_row() for x in Customer.search(self.db, ask("Search term"))])
                elif c == "4":
                    self.update_customer()
                elif c == "5":
                    self.need("delete")
                    cust = Customer.get(self.db, ask_int("Customer ID"))
                    if ask(f"Delete {cust.full_name}? (yes/no)", "no").lower() == "yes":
                        cust.delete()
                        print("Customer deleted.")
            except HotelError as exc:
                print(f"Error: {exc}")

    def register_customer(self):
        self.need("write")
        cust = Customer(self.db, ask("First name"), ask("Last name"), ask("Email"),
                        ask("Phone"), ask("Address (optional)"))
        cust.register()
        print(f"Registered: {cust}")
        return cust

    def update_customer(self):
        self.need("write")
        cust = Customer.get(self.db, ask_int("Customer ID"))
        cust.first_name = ask("First name", cust.first_name)
        cust.last_name = ask("Last name", cust.last_name)
        cust.email = ask("Email", cust.email)
        cust.phone = ask("Phone", cust.phone)
        cust.address = ask("Address", cust.address)
        cust.update()
        print("Customer updated.")

    # -- rooms -------------------------------------------------------------
    def rooms_menu(self):
        while True:
            c = menu("ROOMS", [("1", "Add room"), ("2", "List all"),
                               ("3", "Check availability for dates"), ("4", "Update room"),
                               ("5", "Delete room"), ("0", "Back")])
            try:
                if c == "0":
                    return
                elif c == "1":
                    self.need("write")
                    room = Room(self.db, ask("Room number"),
                                ask(f"Room type, e.g. {', '.join(ROOM_TYPES)}"),
                                ask("Price per night"), ask("Capacity", "1"))
                    room.add_room()
                    print(f"Added: {room}")
                elif c == "2":
                    show([r.to_row() for r in Room.list_all(self.db)])
                elif c == "3":
                    cin, cout = self.ask_dates()
                    rtype = ask("Room type (blank = any)")
                    show([r.to_row() for r in Room.find_available(self.db, cin, cout, rtype)])
                elif c == "4":
                    self.need("write")
                    room = Room.get(self.db, ask_int("Room ID"))
                    room.room_number = ask("Room number", room.room_number)
                    room.room_type = ask("Room type", room.room_type)
                    room.price_per_night = ask("Price per night", room.price_per_night)
                    room.capacity = ask("Capacity", room.capacity)
                    room.status = ask_choice("Status", ROOM_STATUSES, room.status)
                    room.update_room()
                    print("Room updated.")
                elif c == "5":
                    self.need("delete")
                    room = Room.get(self.db, ask_int("Room ID"))
                    if ask(f"Delete room {room.room_number}? (yes/no)", "no").lower() == "yes":
                        room.delete_room()
                        print("Room deleted.")
            except HotelError as exc:
                print(f"Error: {exc}")

    @staticmethod
    def ask_dates():
        """Ask for a valid stay; loops until check-out is after check-in."""
        while True:
            try:
                cin = to_date(ask("Check-in date (YYYY-MM-DD)"), "Check-in date")
                cout = to_date(ask("Check-out date (YYYY-MM-DD)"), "Check-out date")
                if cout <= cin:
                    raise ValidationError("Check-out date must be after check-in date.")
                return cin, cout
            except ValidationError as exc:
                print(f"Error: {exc}")

    # -- reservations ------------------------------------------------------
    def reservations_menu(self):
        while True:
            c = menu("RESERVATIONS", [("1", "Create reservation"), ("2", "List (optionally by status)"),
                                      ("3", "View details"), ("4", "Update dates / room"),
                                      ("5", "Cancel reservation"), ("6", "Mark completed (check-out)"),
                                      ("0", "Back")])
            try:
                if c == "0":
                    return
                elif c == "1":
                    self.create_reservation_flow()
                elif c == "2":
                    status = ask(f"Status filter ({'/'.join(RESERVATION_STATUSES)}, blank = all)")
                    if status:
                        status = ask_choice("Confirm status", RESERVATION_STATUSES, status)
                    show([r.to_row() for r in Reservation.list_all(self.db, status or None)])
                elif c == "3":
                    self.view_reservation()
                elif c == "4":
                    self.update_reservation()
                elif c == "5":
                    self.need("write")
                    res = Reservation.get(self.db, ask_int("Reservation ID"))
                    if ask(f"Cancel reservation #{res.reservation_id}? (yes/no)", "no").lower() == "yes":
                        res.cancel_reservation()
                        print("Reservation cancelled. Refund any payments via the Payments menu.")
                elif c == "6":
                    self.need("write")
                    res = Reservation.get(self.db, ask_int("Reservation ID"))
                    res.complete()
                    print("Reservation marked Completed.")
            except HotelError as exc:
                print(f"Error: {exc}")

    def create_reservation_flow(self):
        """Follows Flowchart 2: customer -> dates -> available rooms -> save -> payment."""
        self.need("write")
        # 1. customer
        raw = ask("Customer ID (or 'n' to register a new customer)")
        if raw.lower() == "n":
            customer = self.register_customer()
        else:
            try:
                customer = Customer.get(self.db, int(raw))
            except ValueError:
                raise ValidationError("Customer ID must be a number.") from None
        # 2-5. dates, availability, selection, save (loops back if the room was just taken)
        while True:
            cin, cout = self.ask_dates()
            if cin < date.today():
                print("Error: Check-in date cannot be in the past.")
                continue
            rooms = Room.find_available(self.db, cin, cout, ask("Room type (blank = any)"))
            if not rooms:
                print("No rooms available for those dates.")
                return
            show([r.to_row() for r in rooms])
            room_id = ask_int("Room ID to book")
            room = next((r for r in rooms if r.room_id == room_id), None)
            if room is None:
                print("Error: choose a room from the list above.")
                continue
            res = Reservation(self.db, customer.customer_id, room.room_id, cin, cout)
            print(f"{res.nights} night(s) x {room.price_per_night} = {res.calculate_total(room)}")
            if ask("Confirm booking? (yes/no)", "yes").lower() != "yes":
                print("Booking abandoned.")
                return
            try:
                res.create_reservation()
                break
            except ValidationError as exc:       # e.g. someone else booked it meanwhile
                print(f"Error: {exc} Let's search again.")
        print(f"Reservation #{res.reservation_id} saved (Pending). Total: {res.total_amount}")
        # 6. optional payment
        if ask("Record a payment now? (yes/no)", "no").lower() == "yes":
            self.record_payment(res.reservation_id)
            res = Reservation.get(self.db, res.reservation_id)
        print(f"Reservation #{res.reservation_id} is {res.status}.")

    def view_reservation(self):
        res = Reservation.get(self.db, ask_int("Reservation ID"))
        cust, room = Customer.get(self.db, res.customer_id), Room.get(self.db, res.room_id)
        paid = Payment.total_paid(self.db, res.reservation_id)
        print(f"\nReservation #{res.reservation_id} [{res.status}]")
        print(f"  Customer : {cust}")
        print(f"  Room     : {room}")
        print(f"  Stay     : {res.check_in} -> {res.check_out} ({res.nights} nights)")
        print(f"  Total    : {res.total_amount}   Paid: {paid}   Balance: {res.total_amount - paid}")
        show([p.to_row() for p in Payment.list_for_reservation(self.db, res.reservation_id)])

    def update_reservation(self):
        self.need("write")
        res = Reservation.get(self.db, ask_int("Reservation ID"))
        res.check_in = to_date(ask("Check-in date", res.check_in), "Check-in date")
        res.check_out = to_date(ask("Check-out date", res.check_out), "Check-out date")
        res.room_id = ask_int("Room ID", res.room_id)
        res.update_reservation()
        print(f"Updated. New total: {res.total_amount}")

    # -- payments ----------------------------------------------------------
    def payments_menu(self):
        while True:
            c = menu("PAYMENTS", [("1", "Record payment"), ("2", "View payments for a reservation"),
                                  ("3", "Change payment status (e.g. refund)"), ("0", "Back")])
            try:
                if c == "0":
                    return
                elif c == "1":
                    self.need("write")
                    self.record_payment(ask_int("Reservation ID"))
                elif c == "2":
                    rid = ask_int("Reservation ID")
                    show([p.to_row() for p in Payment.list_for_reservation(self.db, rid)])
                elif c == "3":
                    self.need("write")
                    pay = Payment.get_payment(self.db, ask_int("Payment ID"))
                    pay.update_status(ask_choice("New status", PAYMENT_STATUSES, pay.payment_status))
                    print("Payment status updated.")
            except HotelError as exc:
                print(f"Error: {exc}")

    def record_payment(self, reservation_id):
        res = Reservation.get(self.db, reservation_id)
        balance = Payment.balance_due(self.db, res)
        print(f"Outstanding balance: {balance}")
        pay = Payment(self.db, reservation_id, ask("Amount", balance),
                      ask_choice("Method", PAYMENT_METHODS, "Cash"))
        pay.record_payment()
        print(f"Payment #{pay.payment_id} recorded.")

    # -- reports -----------------------------------------------------------
    def reports_menu(self):
        self.need("reports")
        while True:
            c = menu("REPORTS", [("1", "Reservations"), ("2", "Available rooms for dates"),
                                 ("3", "Payments"), ("4", "Reservation status summary"),
                                 ("5", "Payment summary"), ("0", "Back")])
            try:
                if c == "0":
                    return
                elif c == "1":
                    status = ask("Status filter (blank = all)")
                    rows = self.reports.reservation_report(
                        status.title() or None, ask("From check-in date (blank = any)") or None,
                        ask("To check-in date (blank = any)") or None)
                elif c == "2":
                    cin, cout = self.ask_dates()
                    rows = self.reports.available_rooms_report(cin, cout, ask("Room type (blank = any)"))
                elif c == "3":
                    rows = self.reports.payment_report(ask("From date (blank = any)") or None,
                                                       ask("To date (blank = any)") or None)
                elif c == "4":
                    rows = self.reports.status_summary()
                elif c == "5":
                    rows = self.reports.revenue_summary()
                else:
                    print("Invalid choice.")
                    continue
                show(rows)
                if rows and ask("Export to CSV? (yes/no)", "no").lower() == "yes":
                    path = ask("File name", "report.csv")
                    export_csv(rows, path)
                    print(f"Saved {path}")
            except HotelError as exc:
                print(f"Error: {exc}")

    # -- users -------------------------------------------------------------
    def users_menu(self):
        self.need("manage_users")
        name = ask("New staff username")
        pw = getpass.getpass("Password (min 6 chars): ")
        role = ask_choice("Role", ROLES, "Receptionist")
        User.create(self.db, name, pw, role)
        print("Staff user created.")


def main():
    db = DatabaseManager(**config.DB_CONFIG)
    try:
        db.connect()
    except HotelError as exc:
        print(f"Error: {exc}\nCheck config.py / HOTEL_DB_* settings and that schema.sql was loaded.")
        return 1
    try:
        App(db).run()
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
