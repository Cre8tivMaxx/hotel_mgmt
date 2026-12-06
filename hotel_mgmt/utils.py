import frappe


def set_room_fields(room_name: str, values: dict) -> None:
    frappe.db.set_value("Room", room_name, values)


def create_housekeeping(room: str):
    return frappe.get_doc(
        {
            "doctype": "Housekeeping",
            "room_number": room,
            "housekeeping_status": "Dirty",
            "fo_status": "Vacant",
            "reservation_status": "Departed",
        }
    ).insert(ignore_permissions=True)


def get_reservation_invoice(reservation, *, for_update=False):
    return frappe.db.get_value(
        "Sales Invoice",
        {"custom_hotel_reservation": reservation, "docstatus": ["<", 2], "is_return": 0},
        "name",
        for_update=for_update,
    )
