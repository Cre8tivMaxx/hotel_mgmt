"""Create a small, repeatable hotel demonstration on the hotel test site."""

from pathlib import Path

import frappe
from frappe import _
from frappe.model.workflow import apply_workflow, get_workflow_name
from frappe.utils import add_days, getdate, nowdate

from hotel_mgmt.api import check_in, check_out, make_sales_invoice
from hotel_mgmt.utils import get_reservation_invoice

DEMO_SITE = "hotel"
DEMO_PREFIX = "HOTEL-DEMO"
DEMO_ROOM_DESCRIPTION = "Hotel demonstration room created by the hotel demo seed."

# Number, fictional guest, portrait, starting day, nights, rate, workflow target.
STAYS = (
    (101, "عمر السلمي", "guest-01.webp", 0, 2, 325, "Checked-in"),
    (102, "ليلى النجار", "guest-02.webp", 1, 3, 420, "Confirmed"),
    (103, "طارق منصور", "guest-03.webp", 0, 1, 350, "Checked-out"),
    (104, "مريم فؤاد", "guest-04.webp", 2, 2, 385, "Draft"),
)


def run():
    """Run explicitly with bench --site hotel execute. Existing demo stays are left at their current state."""
    if frappe.local.site != DEMO_SITE:
        frappe.throw(_("The hotel demonstration can only be loaded on the hotel test site."))

    with frappe.cache.lock("hotel_mgmt:demo_seed", timeout=180, blocking_timeout=5):
        settings = frappe.get_single("Hotel Settings")
        if not (settings.hotel_company and settings.default_room_item):
            frappe.throw(_("Configure the hotel company and room-night item first."))
        if get_workflow_name("Reservation") != "Reservation":
            frappe.throw(
                _("Enable the standard Reservation workflow before loading the hotel demonstration.")
            )
        defaults = _customer_defaults(settings.walk_in_customer)

        asset_directory = Path(frappe.get_app_path("hotel_mgmt", "public", "images", "hotel-demo"))
        if any(not (asset_directory / stay[2]).is_file() for stay in STAYS):
            frappe.throw(_("The demonstration guest portraits are missing from the app."))

        template = frappe.db.get_value(
            "Room",
            {"active": 1, "room_number": ["not like", f"{DEMO_PREFIX}-%"]},
            ["room_type", "image"],
            as_dict=True,
        )
        if not template or not template.room_type:
            frappe.throw(_("Create an active room with a room type before loading the hotel demonstration."))

        today = getdate(nowdate())
        results = []
        for number, guest, portrait, offset, nights, rate, target in STAYS:
            room = _get_room(number, template)
            customer = _get_customer(number, guest, portrait, defaults)
            reservation = _get_reservation(room, customer, guest, today, offset, nights, rate, target)
            results.append(
                {
                    "guest": guest,
                    "customer": customer,
                    "room": room,
                    "reservation": reservation.name,
                    "status": reservation.status,
                    "invoice": get_reservation_invoice(reservation.name),
                }
            )

        # Commit while the lock is still held, so a concurrent invocation sees all records.
        frappe.db.commit()
        return results


def _get_room(number, template):
    room_number = f"{DEMO_PREFIX}-{number}"
    room = frappe.db.get_value("Room", {"room_number": room_number}, ["name", "description"], as_dict=True)
    if room:
        if room.description != DEMO_ROOM_DESCRIPTION:
            frappe.throw(_("Room number {0} is already in use.").format(room_number))
        return room.name

    return (
        frappe.get_doc(
            {
                "doctype": "Room",
                "room_number": room_number,
                "room_type": template.room_type,
                "building": "A",
                "floor": "1",
                "description": DEMO_ROOM_DESCRIPTION,
                "image": template.image,
                "active": 1,
                "status": "Available",
                "clean_status": "Clean",
            }
        )
        .insert()
        .name
    )


def _customer_defaults(walk_in_customer):
    walk_in = (
        frappe.db.get_value(
            "Customer",
            walk_in_customer,
            ["customer_group", "territory"],
            as_dict=True,
        )
        if walk_in_customer
        else None
    ) or {}
    selling = frappe.get_single("Selling Settings")
    return {
        fieldname: walk_in.get(fieldname)
        or selling.get(fieldname)
        or frappe.db.get_value(doctype, {"is_group": 0}, "name", order_by="name asc")
        for fieldname, doctype in (
            ("customer_group", "Customer Group"),
            ("territory", "Territory"),
        )
    }


def _get_customer(number, guest, portrait, defaults):
    display_name = f"[{DEMO_PREFIX}-{number}] {guest}"
    existing = frappe.db.get_value("Customer", {"customer_name": display_name})
    if existing:
        return existing

    return (
        frappe.get_doc(
            {
                "doctype": "Customer",
                "customer_name": display_name,
                # The app derives Customer Name from its guest name fields during validation.
                "custom_first_name": display_name,
                "customer_type": "Individual",
                **defaults,
                "image": f"/assets/hotel_mgmt/images/hotel-demo/{portrait}",
            }
        )
        .insert()
        .name
    )


def _get_reservation(room, customer, guest, today, offset, nights, rate, target):
    existing = frappe.db.get_value("Reservation", {"room": room, "customer": customer})
    if existing:
        return frappe.get_doc("Reservation", existing)

    arrival = add_days(today, offset)
    reservation = frappe.get_doc(
        {
            "doctype": "Reservation",
            "primary_guest": guest,
            "customer": customer,
            "room": room,
            "check_in_date": arrival,
            "check_out_date": add_days(arrival, nights),
            "nightly_rate": rate,
        }
    ).insert()

    if target != "Draft":
        apply_workflow(reservation.as_dict(), "Confirm")
    if target in ("Checked-in", "Checked-out"):
        check_in(reservation.name)
    if target == "Checked-out":
        check_out(reservation.name)
        make_sales_invoice(reservation.name)

    return reservation.reload()
