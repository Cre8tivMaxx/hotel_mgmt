# Copyright (c) 2025, Sahl and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, getdate, nowdate

from hotel_mgmt.hotel.doctype.reservation.reservation import RESTAURANT_CHARGE_SYNC, reservation_status
from hotel_mgmt.utils import get_reservation_invoice


class RestaurantOrder(Document):
    def validate(self):
        self.service_type = self.service_type or "Restaurant"
        reservation = self._get_reservation()
        self.guest_name = reservation.primary_guest or reservation.guest_profile or reservation.customer
        self._validate_items()

    def on_submit(self):
        reservation = self._get_reservation(for_update=True)
        self._validate_stay(reservation)
        if any(row.restaurant_order == self.name for row in reservation.reservation_charge):
            frappe.throw(_("This room service order is already on the reservation."))

        order_type = _("Restaurant Order") if self.service_type == "Restaurant" else _(self.service_type)
        for item in self.items:
            description = item.description or item.item_code
            reservation.append(
                "reservation_charge",
                {
                    "item_code": item.item_code,
                    "description": _("{0} ({1} {2})").format(description, order_type, self.name),
                    "qty": item.qty,
                    "rate": item.rate,
                    "restaurant_order": self.name,
                },
            )
        reservation.flags.restaurant_charge_sync = RESTAURANT_CHARGE_SYNC
        reservation.save()

    def before_update_after_submit(self):
        if self.reservation:
            frappe.throw(_("Cancel and amend the room service order to change its charges."))

    def on_cancel(self):
        if not self.reservation:
            return

        reservation = self._get_reservation(for_update=True)
        if get_reservation_invoice(reservation.name, for_update=True):
            frappe.throw(_("Cancel or delete the checkout invoice before cancelling this order."))

        charges = [row for row in reservation.reservation_charge if row.restaurant_order != self.name]
        if len(charges) != len(reservation.reservation_charge):
            reservation.set("reservation_charge", charges)
            reservation.flags.restaurant_charge_sync = RESTAURANT_CHARGE_SYNC
            reservation.save()

    def _get_reservation(self, *, for_update=False):
        if not (self.room and self.reservation):
            frappe.throw(_("Select the room and its reservation."))
        reservation = frappe.get_doc("Reservation", self.reservation, for_update=for_update)
        reservation.check_permission("write" if for_update else "read")
        if reservation.room != self.room:
            frappe.throw(_("The reservation belongs to a different room."))
        return reservation

    def _validate_stay(self, reservation):
        if reservation.docstatus != 1 or reservation_status(reservation) != "Checked-in":
            frappe.throw(_("Room service charges require a checked-in reservation."))
        today = getdate(nowdate())
        if not (
            reservation.check_in_date
            and reservation.check_out_date
            and getdate(reservation.check_in_date) <= today <= getdate(reservation.check_out_date)
        ):
            frappe.throw(_("Check the dates of this stay before adding room service charges."))

    def _validate_items(self):
        if not self.items:
            frappe.throw(_("Add at least one room service."))

        for row in self.items:
            if not row.item_code:
                frappe.throw(_("Select an item for each restaurant service."))
            item = frappe.get_cached_doc("Item", row.item_code)
            if cint(item.disabled) or not cint(item.is_sales_item) or cint(item.is_stock_item):
                frappe.throw(_("Item {0} must be an enabled non-stock sales item.").format(row.item_code))
            if flt(row.qty) <= 0 or flt(row.rate) < 0:
                frappe.throw(_("Charges require a positive quantity and a non-negative rate."))
            row.amount = flt(flt(row.qty) * flt(row.rate), row.precision("amount"))
        self.total = sum(row.amount for row in self.items)
