"""Simulate booking events using the hotel's standard Reservation workflow."""

import re

import frappe
from frappe import _
from frappe.model.workflow import apply_workflow, get_workflow_name
from frappe.utils import getdate, nowdate

from hotel_mgmt.demo_data.seed import DEMO_SITE, _get_room
from hotel_mgmt.hotel.doctype.reservation.reservation import (
    CANCEL_RESERVATION_ACTION,
    reservation_status,
)
from hotel_mgmt.utils import get_reservation_invoice

SOURCE = "Booking.com (Demo)"
EVENTS = ("Create", "Modify", "Cancel")


@frappe.whitelist(methods=["GET"])
def is_available() -> bool:
    return frappe.local.site == DEMO_SITE and {"System Manager", "Front Desk"}.issubset(frappe.get_roles())


@frappe.whitelist(methods=["POST"])
def apply_event(
    action: str, reference: str, check_in: str | None = None, check_out: str | None = None
) -> dict[str, str]:
    if not is_available():
        frappe.throw(
            _(
                "The channel simulator requires the System Manager and Front Desk roles on the hotel demo site."
            ),
            frappe.PermissionError,
        )
    if action not in EVENTS or not re.fullmatch(r"DEMO-[A-Z0-9-]{1,40}", reference or ""):
        frappe.throw(_("Select a demo action and enter a valid DEMO- booking reference."))
    if get_workflow_name("Reservation") != "Reservation":
        frappe.throw(_("Enable the standard Reservation workflow to run the demo."))

    lock = frappe.cache.lock("hotel_mgmt:booking_channel_demo", timeout=180)
    if not lock.acquire(blocking=False):
        frappe.throw(_("Another demo event is in progress. Try again in a moment."))
    # Release only after the request transaction so replays see the committed state.
    frappe.db.after_commit.add(lock.release)
    frappe.db.after_rollback.add(lock.release)
    reservation = _apply_event(action, reference, check_in, check_out)
    return {"reservation": reservation.name, "status": reservation_status(reservation)}


def _apply_event(action, reference, check_in, check_out, *, room=None):
    name = frappe.db.get_value(
        "Reservation", {"external_booking_reference": reference}, "name", for_update=True
    )
    if name:
        reservation = frappe.get_doc("Reservation", name, for_update=True)
        reservation.check_permission("read")
        if reservation.booking_source != SOURCE:
            frappe.throw(_("This reference belongs to another booking source."))
        if action == "Create" or (action == "Cancel" and reservation.docstatus == 2):
            return reservation
        if reservation.docstatus != 1 or reservation_status(reservation) != "Confirmed":
            frappe.throw(_("Only confirmed demo bookings awaiting arrival can be changed."))
        if action == "Cancel":
            apply_workflow(reservation.as_dict(), CANCEL_RESERVATION_ACTION)
            return reservation.reload()
    elif action != "Create":
        frappe.throw(_("Create the demo booking before modifying or cancelling it."))

    if not check_in or not check_out:
        frappe.throw(_("Enter arrival and departure dates."))
    arrival, departure = getdate(check_in), getdate(check_out)
    if arrival < getdate(nowdate()) or departure <= arrival:
        frappe.throw(_("Select a current or future stay of at least one night."))

    if not name:
        reservation = frappe.get_doc(
            {
                "doctype": "Reservation",
                "booking_source": SOURCE,
                "external_booking_reference": reference,
                "primary_guest": "Demo Channel Guest",
                "customer": frappe.db.get_single_value("Hotel Settings", "walk_in_customer"),
                "room": room or _demo_room(),
                "check_in_date": arrival,
                "check_out_date": departure,
            }
        ).insert()
        apply_workflow(reservation.as_dict(), "Confirm")
    elif (getdate(reservation.check_in_date), getdate(reservation.check_out_date)) != (
        arrival,
        departure,
    ):
        reservation.check_permission("write")
        if get_reservation_invoice(reservation.name, for_update=True):
            frappe.throw(_("Cancel or delete the existing invoice before changing the stay dates."))
        reservation.check_in_date = arrival
        reservation.check_out_date = departure
        reservation._validate_stay()
        reservation._validate_room()
        # The simulator validates the new dates above. Standard submitted stays keep their field restrictions.
        reservation.flags.ignore_validate_update_after_submit = True
        reservation.save()
    return reservation.reload()


def _demo_room():
    template = frappe.db.get_value(
        "Room",
        {"active": 1, "room_number": ["not like", "HOTEL-DEMO-%"]},
        ["room_type", "image"],
        as_dict=True,
    )
    if not template or not template.room_type:
        frappe.throw(_("Create an active room with a room type before running the demo."))
    return _get_room(901, template)
