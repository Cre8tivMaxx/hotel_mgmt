"""Run an isolated front-desk demonstration from an ERPNext bench.

bench --site hotel.cre8tiv-maxx.com execute hotel_mgmt.demo_cycle.run \
    --kwargs '{"demo_site": "hotel.cre8tiv-maxx.com"}'
"""

from io import BytesIO

import frappe
from frappe.model.workflow import apply_workflow, get_workflow_name
from frappe.utils import add_days, getdate, nowdate
from frappe.utils.file_manager import save_file
from PIL import Image, ImageDraw

from hotel_mgmt.api import check_in, check_out, make_sales_invoice
from hotel_mgmt.hotel.report.availability.availability import execute, nightly_field

SCENARIOS = (
    ("Yousef", "Occupied", "#D5E9E7", "#245255", "#BA8265"),
    ("Noura", "Clean", "#F4DDCA", "#604576", "#DBA17D"),
    ("Omar", "Cancelled", "#DCE5FB", "#42607A", "#A56C54"),
    ("Lina", "Future", "#DBEACF", "#535E42", "#CC9274"),
    ("Karim", "Dirty", "#E9E1F2", "#533D61", "#E0AE8B"),
)


def run(demo_site):
    """Create one dated batch. Running it again returns the existing records."""
    if demo_site != frappe.local.site or frappe.session.user != "Administrator":
        frappe.throw("Run from the bench as Administrator and specify the current demo site.")
    if not get_workflow_name("Reservation"):
        frappe.throw("Install and activate the Reservation workflow before running the demo.")

    start = getdate(nowdate())
    batch = start.strftime("%Y%m%d")
    keys = [f"Hotel QA {batch} {first} {scenario}" for first, scenario, *_ in SCENARIOS]
    existing = [frappe.db.get_value("Reservation", {"primary_guest": key}) for key in keys]
    if any(existing):
        if not all(existing):
            frappe.throw(f"Demo batch {batch} is incomplete. Review its existing records before retrying.")
        return {"batch": batch, "existing_reservations": dict(zip(keys, existing))}

    settings = frappe.get_cached_doc("Hotel Settings")
    if not (settings.hotel_company and settings.default_room_item):
        frappe.throw("Configure Hotel Company and Default Room Item before running the demo.")
    room_type = frappe.db.get_value("Room Type", {}, "name")
    if not room_type:
        frappe.throw("Create at least one Room Type before running the demo.")

    results = {}
    for index, (first, scenario, background, shirt, skin) in enumerate(SCENARIOS, start=1):
        key = keys[index - 1]
        guest, customer = _guest_and_customer(first, index, batch, key, background, shirt, skin)
        room = frappe.get_doc({
            "doctype": "Room",
            "room_number": f"QA-{batch}-{index}",
            "building": "A",
            "floor": "1",
            "room_type": room_type,
            "status": "Available",
            "clean_status": "Clean",
            "active": 1,
        }).insert()
        arrival = add_days(start, 3) if scenario == "Future" else start
        reservation = _reservation(key, guest, customer, room.name, arrival, add_days(arrival, 2))
        apply_workflow(reservation.as_dict(), "Confirm")
        reservation.reload()
        record = {"guest": guest, "customer": customer, "room": room.name, "reservation": reservation.name}

        if scenario == "Cancelled":
            apply_workflow(reservation.as_dict(), "Reject")
            reservation.reload()
            _require(reservation.docstatus == 2 and reservation.status == "Cancelled", "Cancellation failed.")
        if scenario in ("Occupied", "Clean", "Dirty"):
            check_in(reservation.name)
            _require(frappe.db.get_value("Room", room.name, "status") == "Occupied", "Check-in did not occupy the room.")
        if scenario in ("Clean", "Dirty"):
            check_out(reservation.name)
            _require(frappe.db.get_value("Room", room.name, "clean_status") == "Dirty", "Check-out did not mark the room dirty.")
            housekeeping = frappe.get_doc("Housekeeping", frappe.db.get_value(
                "Housekeeping", {"room_number": room.name, "docstatus": 0}, "name"
            ))
            record["housekeeping"] = housekeeping.name
            if scenario == "Clean":
                housekeeping.return_status = "Clean"
                housekeeping.submit()
                invoice = make_sales_invoice(reservation.name)
                issued = frappe.db.get_value("Sales Invoice", invoice, ["customer", "docstatus"], as_dict=True)
                _require(issued and issued.customer == customer and issued.docstatus == 0, "Incorrect draft invoice.")
                _require(make_sales_invoice(reservation.name) == invoice, "Invoice action created a duplicate.")
                record["invoice"] = invoice

        record["reservation_status"] = reservation.reload().status
        record["room_status"], record["clean_status"] = frappe.db.get_value(
            "Room", room.name, ["status", "clean_status"]
        )
        results[scenario] = record

    _check_overlap(results["Occupied"], batch, start)
    _, availability = execute({"start_date": start, "days": 6, "room_type": room_type})
    by_room = {row["room"]: row for row in availability}
    for scenario, record in results.items():
        row = by_room[record["room"]]
        booked_on = add_days(start, 3) if scenario == "Future" else start
        expected = "Booked" if scenario in ("Occupied", "Future") else "Available"
        _require(row[nightly_field(getdate(booked_on))] == frappe._(expected), f"Incorrect availability for {scenario}.")
    _require(results["Clean"]["room_status"] == "Available" and results["Clean"]["clean_status"] == "Clean",
             "The inspected housekeeping outcome did not make the room available and clean.")
    return {"batch": batch, "scenarios": results, "overlap_rejected": True}


def _guest_and_customer(first, index, batch, key, background, shirt, skin):
    customer = frappe.get_doc({
        "doctype": "Customer",
        "customer_name": key,
        "customer_type": "Individual",
    }).insert()
    guest = frappe.get_doc({
        "doctype": "Guest Profile",
        "first_name": first,
        "last_name": f"QA{batch[2:]}{index}",
        "full_name": key,
        "date_of_birth": "1990-06-15",
        "erpnext_customer": customer.name,
        "note": f"Synthetic hotel demonstration batch {batch}",
    }).insert()

    avatar = Image.new("RGB", (160, 160), background)
    draw = ImageDraw.Draw(avatar)
    draw.ellipse((13, 13, 147, 147), fill="#FFFFFF")
    draw.ellipse((30, 108, 130, 185), fill=shirt)
    draw.rounded_rectangle((70, 87, 90, 122), radius=6, fill=skin)
    draw.ellipse((46, 32, 114, 101), fill="#382C2B")
    draw.ellipse((54, 48, 106, 109), fill=skin)
    draw.pieslice((46, 32, 114, 76), 180, 350, fill="#382C2B")
    for x in (67, 90):
        draw.ellipse((x, 73, x + 3, 76), fill="#382C2B")
    draw.arc((71, 79, 89, 96), 12, 168, fill="#382C2B", width=2)
    output = BytesIO()
    avatar.save(output, "PNG")
    photo = save_file(f"hotel-qa-{batch}-{index}.png", output.getvalue(), guest.doctype, guest.name,
                      df="photo", is_private=1)
    guest.photo = photo.file_url
    guest.save()
    return guest.name, customer.name


def _reservation(label, guest, customer, room, arrival, departure):
    return frappe.get_doc({
        "doctype": "Reservation",
        "primary_guest": label,
        "guest_profile": guest,
        "customer": customer,
        "room": room,
        "check_in_date": arrival,
        "check_out_date": departure,
        "nightly_rate": 280,
    }).insert()


def _check_overlap(occupied, batch, start):
    frappe.db.savepoint("hotel_demo_overlap")
    try:
        conflict = _reservation(
            f"Hotel QA {batch} overlap", occupied["guest"], occupied["customer"],
            occupied["room"], start, add_days(start, 1),
        )
        apply_workflow(conflict.as_dict(), "Confirm")
    except frappe.ValidationError as error:
        if frappe._("Room {0} already has a reservation for these dates.").format(occupied["room"]) not in str(error):
            raise
    else:
        frappe.throw("An overlapping reservation was unexpectedly confirmed.")
    finally:
        frappe.db.rollback(save_point="hotel_demo_overlap")


def _require(condition, message):
    if not condition:
        frappe.throw(message)
