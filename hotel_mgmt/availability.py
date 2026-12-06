import frappe
from frappe.utils import cint

CONFIRMED = ("Confirmed",)
CHECKED_IN = ("Checked-in", "Checked In", "Check in")
OUT_OF_SERVICE = ("Out of Order", "Out of Service")
READY = ("Clean", "Inspected")


def room_is_blocked(room):
    return (
        not cint(room.active)
        or cint(room.out_of_order)
        or cint(room.out_of_service)
        or room.status in OUT_OF_SERVICE
        or room.clean_status in OUT_OF_SERVICE
    )


def occupied_periods(rooms, start, end, exclude="", *, for_update=False):
    if not rooms:
        return []
    return frappe.db.sql(
        """
        SELECT name, room, check_in_date, check_out_date
        FROM `tabReservation`
        WHERE room IN %(rooms)s AND docstatus = 1 AND name != %(exclude)s
          AND (
            status IN %(states)s OR workflow_state IN %(states)s
          )
          AND check_in_date < %(end)s AND check_out_date > %(start)s
        ORDER BY check_in_date, name
        """
        + (" FOR UPDATE" if for_update else ""),
        {
            "rooms": tuple(rooms),
            "exclude": exclude,
            "states": CONFIRMED + CHECKED_IN,
            "start": start,
            "end": end,
        },
        as_dict=True,
    )


def has_in_house_guest(room, exclude="", *, for_update=False):
    return bool(
        frappe.db.sql(
            """
        SELECT name FROM `tabReservation`
        WHERE room = %(room)s AND docstatus = 1 AND name != %(exclude)s
          AND (status IN %(states)s OR workflow_state IN %(states)s)
        LIMIT 1
        """
            + (" FOR UPDATE" if for_update else ""),
            {"room": room, "exclude": exclude, "states": CHECKED_IN},
        )
    )


def overdue_rooms(rooms, today):
    if not rooms:
        return set()
    records = frappe.db.sql(
        """
        SELECT DISTINCT room
        FROM `tabReservation`
        WHERE room IN %(rooms)s AND docstatus = 1
          AND (status IN %(states)s OR workflow_state IN %(states)s)
          AND check_out_date < %(today)s
        """,
        {"rooms": tuple(rooms), "states": CHECKED_IN, "today": today},
    )
    return {room for (room,) in records}
