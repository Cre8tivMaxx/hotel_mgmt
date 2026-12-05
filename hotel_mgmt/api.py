import frappe
from frappe import _
from frappe.model.workflow import apply_workflow, get_transitions, get_workflow_name
from frappe.utils import add_days, flt, getdate, nowdate

from hotel_mgmt.hotel.doctype.reservation.reservation import CANCEL_RESERVATION_ACTION, reservation_status
from hotel_mgmt.utils import get_reservation_invoice


@frappe.whitelist(methods=["POST"])
def check_in(reservation: str):
    res = frappe.get_doc("Reservation", reservation, for_update=True)
    res.check_permission("write")
    if res.docstatus != 1 or reservation_status(res) != "Confirmed":
        frappe.throw(_("Only a confirmed reservation can be checked in."))

    if get_workflow_name("Reservation"):
        apply_workflow(res.as_dict(), "Checked In")
    else:
        res.status = "Checked-in"
        res.save()
    return "Checked-in"


@frappe.whitelist(methods=["POST"])
def check_out(reservation: str):
    res = frappe.get_doc("Reservation", reservation, for_update=True)
    res.check_permission("write")
    if res.docstatus != 1 or reservation_status(res) != "Checked-in":
        frappe.throw(_("Only a checked-in reservation can be checked out."))

    if get_workflow_name("Reservation"):
        apply_workflow(res.as_dict(), "Check out")
    else:
        res.status = "Checked-out"
        res.save()
    return "Checked-out"


@frappe.whitelist(methods=["POST"])
def make_sales_invoice(reservation: str):
    res = frappe.get_doc("Reservation", reservation, for_update=True)
    res.check_permission("read")
    if res.docstatus != 1 or reservation_status(res) != "Checked-out":
        frappe.throw(_("Check out the reservation before preparing its invoice."))

    existing_invoice = get_reservation_invoice(res.name, for_update=True)
    if existing_invoice:
        frappe.get_doc("Sales Invoice", existing_invoice).check_permission("read")
        return existing_invoice

    frappe.has_permission("Sales Invoice", "create", throw=True)
    settings = frappe.get_cached_doc("Hotel Settings")
    customer = res.customer
    if not customer and res.guest_profile:
        customer = frappe.db.get_value("Guest Profile", res.guest_profile, "erpnext_customer")
    customer = customer or settings.walk_in_customer
    if not customer or not settings.hotel_company:
        frappe.throw(_("Set the hotel company and select a customer or configure a walk-in customer."))

    invoice = frappe.new_doc("Sales Invoice")
    invoice.company = settings.hotel_company
    invoice.currency = frappe.get_cached_value("Company", settings.hotel_company, "default_currency")
    invoice.customer = customer
    invoice.custom_hotel_reservation = res.name

    if flt(res.nightly_rate) and res.nights:
        if not settings.default_room_item:
            frappe.throw(_("Configure the room-night service item in Hotel Settings."))
        invoice.append(
            "items",
            {
                "item_code": settings.default_room_item,
                "description": _("Room Nights for {0}").format(res.name),
                "qty": res.nights,
                "rate": res.nightly_rate,
            },
        )

    for charge in res.get("reservation_charge"):
        invoice.append(
            "items",
            {
                "item_code": charge.item_code,
                "description": charge.description,
                "qty": charge.qty,
                "rate": charge.rate,
                "warehouse": settings.hotel_warehouse,
            },
        )

    if not invoice.items:
        frappe.throw(_("There are no charges to invoice."))
    return invoice.insert().name


# ---------- Allotment Release ----------
def release_allotments():
    """Release allotment rooms past release period back to Available."""
    if not frappe.get_meta("Reservation").has_field("custom_contract"):
        return
    today = getdate(nowdate())

    contracts = frappe.get_all(
        "Hotel Contract",
        filters={"contract_type": "Allotment", "docstatus": 1},
        fields=["name", "release_period", "start_date", "end_date"],
    )

    for c in contracts:
        release_period = c.get("release_period") or 0
        start_date = c.get("start_date")

        if not start_date:
            continue

        release_date = add_days(start_date, -release_period)
        if today < release_date:
            continue

        reservations = frappe.get_all(
            "Reservation",
            filters={
                "custom_contract": c["name"],
                "status": "Confirmed",
                "docstatus": 1,
                "check_in_date": [">=", today],
            },
            fields=["name"],
        )

        for r in reservations:
            res = frappe.get_doc("Reservation", r.name, for_update=True)
            if res.status == "Confirmed" and res.docstatus == 1:
                actions = {transition["action"] for transition in get_transitions(res)}
                action = CANCEL_RESERVATION_ACTION if CANCEL_RESERVATION_ACTION in actions else "Reject"
                apply_workflow(res.as_dict(), action)


# ---------- Auto Expire Hotel Contracts ----------
def expire_hotel_contracts():
    """Expire contracts past their end date."""
    today = getdate(nowdate())

    contracts = frappe.get_all(
        "Hotel Contract",
        filters={"workflow_state": "Active", "docstatus": 1},
        fields=["name", "end_date"],
    )

    for c in contracts:
        if c.get("end_date") and getdate(c["end_date"]) <= today:
            frappe.db.set_value(
                "Hotel Contract",
                c["name"],
                {
                    "workflow_state": "Expired",
                    "status": "Expired",
                },
            )
