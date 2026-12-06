# Copyright (c) 2025, Sahl and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import add_days, cint, formatdate, getdate, nowdate

from hotel_mgmt.availability import READY, occupied_periods, overdue_rooms, room_is_blocked


def execute(filters=None):
    filters = frappe._dict(filters or {})
    today = getdate(nowdate())
    start = getdate(filters.start_date)
    days = cint(filters.days) if filters.days is not None else 7
    if not 1 <= days <= 31:
        frappe.throw(_("Choose between 1 and 31 nights."))

    nights = [getdate(add_days(start, day)) for day in range(days)]
    end = getdate(add_days(start, days))
    columns = [
        {"label": _("Room"), "fieldname": "room", "fieldtype": "Link", "options": "Room", "width": 160},
        {
            "label": _("Room Type"),
            "fieldname": "room_type",
            "fieldtype": "Link",
            "options": "Room Type",
            "width": 140,
        },
        {"label": _("Room Status Now"), "fieldname": "room_status", "fieldtype": "Data", "width": 135},
        {"label": _("Cleaning Status Now"), "fieldname": "clean_status", "fieldtype": "Data", "width": 145},
    ]
    columns.extend(
        {
            "label": formatdate(night, "dd MMM"),
            "fieldname": nightly_field(night),
            "fieldtype": "Data",
            "width": 100,
        }
        for night in nights
    )

    room_filters = {"active": 1}
    if filters.room_type:
        room_filters["room_type"] = filters.room_type

    rooms = frappe.get_list(
        "Room",
        filters=room_filters,
        fields=[
            "name",
            "room_number",
            "room_type",
            "status",
            "clean_status",
            "active",
            "out_of_service",
            "out_of_order",
        ],
        order_by="building, floor, room_number, name",
        limit_page_length=0,
    )
    room_names = [room.name for room in rooms]
    overdue = overdue_rooms(room_names, today)
    booked = {}
    for stay in occupied_periods(room_names, start, end):
        booked.setdefault(stay.room, set()).update(
            night for night in nights if stay.check_in_date <= night < stay.check_out_date
        )

    rows = []
    for room in rooms:
        blocked = room_is_blocked(room)
        is_overdue = room.name in overdue
        state = desk_status(room, blocked, is_overdue)
        row = {
            "room": room.name,
            "room_number": room.room_number,
            "desk_status": state,
            "room_type": room.room_type,
            "room_status": _(room.status) if room.status else "",
            "clean_status": _(room.clean_status) if room.clean_status else "",
        }
        reserved = booked.get(room.name, set())
        for night in nights:
            status = "Available"
            if blocked:
                status = "Unavailable"
            elif night in reserved:
                status = "Booked"
            elif night == today and state == "overdue":
                status = "Departure overdue"
            elif night == today and state == "cleaning":
                status = "Needs cleaning"
            row[nightly_field(night)] = _(status)
        rows.append(row)
    return columns, rows


def desk_status(room, blocked, is_overdue):
    if blocked:
        return "blocked"
    if is_overdue:
        return "overdue"
    if room.status == "Occupied":
        return "occupied"
    if room.clean_status not in READY or room.status in ("Dirty", "Pickup"):
        return "cleaning"
    return "ready"


def nightly_field(night):
    return f"night_{night:%Y_%m_%d}"
