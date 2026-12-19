"""Reads the export file back in."""
import datetime


def parse_day(value):
    """The day a cell names. Accepts the ISO form and, until the next release, the old one."""
    for form in ("%Y-%m-%d", "%m/%d/%Y"):
        try:
            return datetime.datetime.strptime(value, form).date()
        except ValueError:
            continue
    raise ValueError("not a date: %r" % value)
