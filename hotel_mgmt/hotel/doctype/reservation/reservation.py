# Copyright (c) 2025, Sahl and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate, now_datetime, nowdate

from hotel_mgmt.availability import READY, has_in_house_guest, occupied_periods, room_is_blocked
from hotel_mgmt.utils import create_housekeeping, get_reservation_invoice, set_room_fields

CANCEL_RESERVATION_ACTION = "Cancel Reservation"
RESTAURANT_CHARGE_SYNC = object()

WORKFLOW_STATUSES = {
    "Pending": "Draft",
    "Confirmed": "Confirmed",
    "Checked In": "Checked-in",
    "Check in": "Checked-in",
    "Checked Out": "Checked-out",
    "Check out": "Checked-out",
    "Cancelled": "Cancelled",
    "Rejected": "Cancelled",
}


def reservation_status(doc):
    return WORKFLOW_STATUSES.get(doc.workflow_state, doc.status)


class Reservation(Document):
    def validate(self):
        if self._charge_details(restaurant_orders_only=True):
            frappe.throw(_("Use a Room Service Order to add service charges to a reservation."))
        if self.docstatus == 1:
            self.status = WORKFLOW_STATUSES.get(self.workflow_state, "Confirmed")
        self._validate_stay()

    def before_submit(self):
        self._validate_room()

    def before_update_after_submit(self):
        self.status = reservation_status(self)
        old = self.get_doc_before_save()
        old_status = reservation_status(old)
        if old_status != self.status:
            if (old_status, self.status) not in (("Confirmed", "Checked-in"), ("Checked-in", "Checked-out")):
                frappe.throw(_("This change of reservation status is not allowed."))
            self._validate_room()
        if self.flags.restaurant_charge_sync is not RESTAURANT_CHARGE_SYNC and self._charge_details(
            restaurant_orders_only=True
        ) != old._charge_details(restaurant_orders_only=True):
            frappe.throw(_("Change the service charges on their Room Service Order."))
        if self._charge_details() != old._charge_details() and get_reservation_invoice(
            self.name, for_update=True
        ):
            frappe.throw(_("Cancel or delete the existing invoice before changing the reservation charges."))
        self._calculate_totals()

    def on_submit(self):
        self._update_room_status()

    def on_update_after_submit(self):
        self._update_room_status()

    def before_cancel(self):
        old = self.get_doc_before_save()
        if old and reservation_status(old) != "Confirmed":
            frappe.throw(_("Only confirmed reservations awaiting check-in can be cancelled."))
        self.status = "Cancelled"

    def _validate_stay(self):
        if not self.check_in_date or not self.check_out_date:
            frappe.throw(_("Enter the check-in and check-out dates."))

        start, end = getdate(self.check_in_date), getdate(self.check_out_date)
        self.nights = (end - start).days
        if self.nights <= 0:
            frappe.throw(_("Check-out must be after check-in (minimum 1 night)."))

        if self.room:
            room = frappe.db.get_value("Room", self.room, ["room_type", "rate_override"], as_dict=True)
            if room:
                if self.room_type and self.room_type != room.room_type:
                    frappe.throw(_("The selected room does not match the room type."))
                self.room_type = room.room_type
                if not self.nightly_rate:
                    self.nightly_rate = room.rate_override or frappe.db.get_value(
                        "Room Type", room.room_type, "base_rate"
                    )

        self._calculate_totals()

    def _charge_details(self, *, restaurant_orders_only=False):
        return [
            (row.restaurant_order, row.item_code, row.description, flt(row.qty), flt(row.rate))
            for row in self.get("reservation_charge")
            if not restaurant_orders_only or row.restaurant_order
        ]

    def _calculate_totals(self):
        if flt(self.nightly_rate) < 0:
            frappe.throw(_("The nightly rate cannot be negative."))

        for charge in self.get("reservation_charge"):
            if flt(charge.qty) <= 0 or flt(charge.rate) < 0:
                frappe.throw(_("Charges require a positive quantity and a non-negative rate."))
            charge.amount = flt(charge.qty) * flt(charge.rate)
        self.total_amount = flt(self.nightly_rate) * self.nights + sum(
            charge.amount for charge in self.get("reservation_charge")
        )

    def _validate_room(self):
        room = (
            frappe.db.get_value(
                "Room",
                self.room,
                ["name", "active", "status", "clean_status", "out_of_order", "out_of_service"],
                as_dict=True,
                for_update=True,
            )
            if self.room
            else None
        )
        if not room:
            frappe.throw(_("Assign a room before confirming a reservation."))

        if self.status == "Checked-out":
            return
        if not (self.primary_guest or self.guest_profile or self.customer):
            frappe.throw(_("Enter the guest name, guest profile or customer before confirming."))
        if room_is_blocked(room):
            frappe.throw(_("Room {0} is out of service or inactive.").format(self.room))

        conflicts = occupied_periods(
            [self.room], getdate(self.check_in_date), getdate(self.check_out_date), self.name, for_update=True
        )
        if conflicts:
            frappe.throw(_("Room {0} already has a reservation for these dates.").format(self.room))

        if self.status == "Checked-in":
            today = getdate(nowdate())
            if not getdate(self.check_in_date) <= today < getdate(self.check_out_date):
                frappe.throw(_("Check-in is available during the booked stay."))
            if has_in_house_guest(self.room, self.name, for_update=True):
                frappe.throw(_("The previous guest must check out first."))
            if room.clean_status not in READY:
                frappe.throw(_("Room {0} must be cleaned before check-in.").format(self.room))

    def _update_room_status(self):
        old = self.get_doc_before_save()
        if not self.room or (old and reservation_status(old) == self.status):
            return
        if self.status == "Checked-in":
            set_room_fields(self.room, {"status": "Occupied", "last_housekeeping_update": now_datetime()})
        elif self.status == "Checked-out":
            set_room_fields(
                self.room,
                {
                    "status": "Dirty",
                    "clean_status": "Dirty",
                    "last_housekeeping_update": now_datetime(),
                },
            )
            create_housekeeping(self.room)
