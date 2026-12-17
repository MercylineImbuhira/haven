"""Shared exceptions, validation helpers and text-table formatting."""
import csv
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation


class HotelError(Exception):
    """Base class for every error the system raises on purpose."""


class ValidationError(HotelError):
    """Input or business-rule violation (bad date, overlapping booking, ...)."""


class NotFoundError(HotelError):
    """A record that was asked for does not exist."""


class DatabaseError(HotelError):
    """Problem talking to the database."""


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\+?[0-9][0-9\s\-]{6,18}$")


def require_text(value, field, max_len, required=True):
    text = (value or "").strip()
    if required and not text:
        raise ValidationError(f"{field} is required.")
    if len(text) > max_len:
        raise ValidationError(f"{field} must be at most {max_len} characters.")
    return text


def to_date(value, field="Date"):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return datetime.strptime(value.strip(), "%Y-%m-%d").date()
        except ValueError:
            raise ValidationError(f"{field} must be in YYYY-MM-DD format.") from None
    raise ValidationError(f"{field} is not a valid date.")


def to_money(value, field="Amount"):
    try:
        return Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        raise ValidationError(f"{field} must be a number.") from None


def format_table(rows, columns=None):
    """Render a list of dicts as a plain-text table."""
    if not rows:
        return "(no records)"
    columns = columns or list(rows[0].keys())
    cells = [[("" if r.get(c) is None else str(r.get(c))) for c in columns] for r in rows]
    widths = [max(len(c), *(len(row[i]) for row in cells)) for i, c in enumerate(columns)]
    line = "-+-".join("-" * w for w in widths)
    out = [" | ".join(c.ljust(w) for c, w in zip(columns, widths)), line]
    out += [" | ".join(v.ljust(w) for v, w in zip(row, widths)) for row in cells]
    return "\n".join(out)


def export_csv(rows, path):
    if not rows:
        raise ValidationError("Nothing to export.")
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
