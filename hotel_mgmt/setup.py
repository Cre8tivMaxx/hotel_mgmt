import frappe
from frappe.model.workflow import get_workflow_name

from hotel_mgmt.hotel.doctype.reservation.reservation import CANCEL_RESERVATION_ACTION, WORKFLOW_STATUSES

OBSOLETE_SETTERS = (
    "Reservation-main-autoname",
    "Reservation-main-naming_rule",
    "Reservation-main-field_order",
    "Reservation-main-title_field",
    "Reservation-guest_profile-reqd",
    "Housekeeping-main-field_order",
)


def ensure_workflow_dependencies():
    if not frappe.db.exists("Role", "Front Desk"):
        frappe.get_doc({"doctype": "Role", "role_name": "Front Desk"}).insert(ignore_permissions=True)

    for field, doctype, values in (
        (
            "workflow_state_name",
            "Workflow State",
            (
                "Pending",
                "Confirmed",
                "Checked In",
                "Checked Out",
                "Cancelled",
                "Rejected",
                "Check in",
                "Check out",
                "Reviewed",
                "Approved",
            ),
        ),
        (
            "workflow_action_name",
            "Workflow Action Master",
            (
                "Confirm",
                "Checked In",
                "Check in",
                "Check out",
                CANCEL_RESERVATION_ACTION,
                "Reject",
                "Review",
                "Approve",
            ),
        ),
    ):
        for value in values:
            if not frappe.db.exists(doctype, value):
                frappe.get_doc({"doctype": doctype, field: value}).insert(ignore_permissions=True)


def migrate_reservations():
    for name in OBSOLETE_SETTERS:
        if frappe.db.exists("Property Setter", name):
            frappe.delete_doc("Property Setter", name, ignore_permissions=True)

    if get_workflow_name("Reservation") != "Reservation":
        return

    states_by_status = {
        "Draft": "Pending",
        "Confirmed": "Confirmed",
        "Checked-in": "Checked In",
        "Checked-out": "Checked Out",
        "Cancelled": "Cancelled",
    }
    for row in frappe.get_all("Reservation", fields=["name", "status", "docstatus", "workflow_state"]):
        if row.docstatus == 2:
            status = "Cancelled"
        elif row.status in ("Checked-in", "Checked-out") and row.workflow_state == "Confirmed":
            # Workflow import fills empty states on previously submitted records with Confirmed.
            status = row.status
        else:
            status = WORKFLOW_STATUSES.get(row.workflow_state, row.status)
            if status in ("Draft", None, ""):
                status = "Confirmed" if row.docstatus == 1 else "Draft"
        if status in states_by_status and (
            status != row.status or states_by_status[status] != row.workflow_state
        ):
            frappe.db.set_value(
                "Reservation",
                row.name,
                {
                    "status": status,
                    "workflow_state": states_by_status[status],
                },
                update_modified=False,
            )
